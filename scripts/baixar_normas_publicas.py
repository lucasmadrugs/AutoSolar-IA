#!/usr/bin/env python3
"""
Download e validação local de normas públicas e modelos oficiais das 66 concessionárias do AutoSolar IA.

Características:
- Lê EXCLUSIVAMENTE URLs reais já cadastradas no seed/regras do projeto (proibido inventar URLs).
- Salva binários fora do Git em `storage/normas_brutas/{slug_concessionaria}/`.
- Valida assinatura binária real (%PDF-, PK zip/docx/xlsx/xlsm/odt, PNG, DWG, DXF), rejeita HTML/403/404/Cloudflare/CAPTCHA/login
  e valida cada PDF abrindo com PyMuPDF (`pymupdf`) para contar páginas e detectar camada de texto.
- Calcula SHA-256 para marcar duplicatas entre distribuidoras do mesmo grupo econômico (`duplicado_de`).
- Suporta `--apenas-escanear` para reindexar arquivos adicionados manualmente sem efetuar downloads.
- Gera `docs/auditoria_unifilar/download_manifest.json` e `docs/auditoria_unifilar/fila_download_manual.md`.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import time
import unicodedata
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

# Garante acesso aos módulos do backend (executando com backend/.venv/bin/python)
REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import httpx
import pymupdf
from PIL import Image
from sqlalchemy import select

from app.core.database import SessionLocal, init_db
from app.models.normas import Concessionaria, NormaConcessionariaDocumento
from app.services.concessionarias_rules import (
    CONCESSIONARIAS_CAD_RULES,
    get_official_documents_for_rule,
)
from app.services.normas_seed import _build_profile_for_rule, ensure_normas_concessionarias_seeded

STORAGE_ROOT = REPO_ROOT / "storage" / "normas_brutas"
AUDIT_DIR = REPO_ROOT / "docs" / "auditoria_unifilar"
MANIFEST_PATH = AUDIT_DIR / "download_manifest.json"
MANUAL_QUEUE_PATH = AUDIT_DIR / "fila_download_manual.md"

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".odt", ".xlsx", ".xlsm", ".xls", ".dwg", ".dxf", ".png", ".zip"}

HTML_SIGNATURES = (
    b"<!doctype html",
    b"<html",
    b"<head",
    b"<body",
    b"<?xml version",
)

CAPTCHA_CF_MARKERS = (
    "cloudflare",
    "cf-browser-verification",
    "just a moment",
    "attention required",
    "checking your browser",
    "g-recaptcha",
    "hcaptcha",
    "turnstile",
    "captcha",
    "verify you are human",
)

LOGIN_MARKERS = (
    "login",
    "entrar",
    "autenticacao",
    "autenticação",
    "senha",
    "sign in",
    "acesso restrito",
    "pepweb",
    "conecte.celesc",
)

CATEGORY_LABELS = {
    "norma_mmgd": "Norma MMGD",
    "padrao_entrada": "Padrão de Entrada",
    "memorial": "Memorial Descritivo",
    "formularios": "Formulários",
    "procuracao": "Procuração",
    "cad_unifilar": "CAD / Unifilar",
    "termos_vistoria": "Termos & Vistoria",
    "portal_canal": "Portal & Canal",
}

LOTE_1 = ("cpfl-paulista", "cpfl-piratininga", "cpfl-santa-cruz", "rge-sul",
          "cemig-d", "copel-dis", "celesc-dis")

REASON_LABELS = {
    "proxy_403": "Proxy do ambiente recusou CONNECT (403 Forbidden). Portal não alcançado.",
    "sem_url_cadastrada": "Sem URL cadastrada (upload manual obrigatório)",
    "apenas_link_portal_sem_pdf": "Apenas página/portal oficial (sem link direto do arquivo)",
    "bloqueio_403_ou_waf": "Bloqueio HTTP 403 / WAF no servidor da concessionária",
    "bloqueio_cloudflare_captcha": "Bloqueio Cloudflare / CAPTCHA / anti-bot",
    "pagina_login": "Redirecionado para tela de login / acesso autenticado",
    "link_quebrado_404": "Link quebrado (HTTP 404 / 410)",
    "erro_http": "Erro HTTP do servidor remoto",
    "pagina_html_nao_binario": "Resposta HTML disfarçada de arquivo (não é binário válido)",
    "pdf_corrompido_ou_vazio": "Arquivo vazio ou PDF corrompido (rejeitado pelo PyMuPDF)",
    "formato_invalido": "Assinatura binária não reconhecida / formato inválido",
    "erro_rede_timeout": "Timeout ou falha de rede/DNS/conexão",
    "erro_ssl": "Erro de certificado SSL/TLS no servidor da concessionária",
}


def _slugify_filename(text: str, max_len: int = 72) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", ascii_only).strip("._-")
    cleaned = re.sub(r"_+", "_", cleaned)
    return (cleaned[:max_len].strip("._-")) or "documento"


def _infer_filename_for_item(
    categoria: str,
    codigo_norma: str,
    url: str,
    formato_hint: str,
) -> str:
    parsed = urlparse(url)
    raw_base = unquote(Path(parsed.path).name or "")
    # Limpa query-based endpoints sem extensão clara (ex.: downloads/515 ou dis-nor-031-pdf)
    ext = Path(raw_base).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        fmt_up = (formato_hint or "PDF").upper()
        if fmt_up == "PDF":
            ext = ".pdf"
        elif fmt_up == "DOCX":
            ext = ".docx"
        elif fmt_up == "XLSX":
            ext = ".xlsx"
        elif fmt_up == "XLSM":
            ext = ".xlsm"
        elif fmt_up == "ODT":
            ext = ".odt"
        elif fmt_up == "PNG":
            ext = ".png"
        elif fmt_up == "ZIP":
            ext = ".zip"
        else:
            ext = ".pdf"
        stem = raw_base or codigo_norma or categoria
    else:
        stem = Path(raw_base).stem

    if not stem or stem.isdigit() or len(stem) < 4:
        stem = f"{codigo_norma}_{stem}" if codigo_norma else f"{categoria}_{stem}"

    safe_stem = _slugify_filename(stem, max_len=68)
    safe_cat = _slugify_filename(categoria, max_len=24)
    return f"{safe_cat}__{safe_stem}{ext}"


def _classify_html_rejection(raw_bytes: bytes, final_url: str) -> str:
    sample = raw_bytes[:8192].decode("utf-8", errors="ignore").lower()
    url_low = (final_url or "").lower()
    if any(m in sample for m in CAPTCHA_CF_MARKERS):
        return "bloqueio_cloudflare_captcha"
    if any(m in url_low for m in ("login", "signin", "auth", "conecte.celesc", "pepweb")):
        return "pagina_login"
    if ("<form" in sample or "password" in sample) and any(m in sample for m in LOGIN_MARKERS):
        return "pagina_login"
    if "403 forbidden" in sample or "access denied" in sample or "acesso negado" in sample:
        return "bloqueio_403_ou_waf"
    if "404 not found" in sample or "página não encontrada" in sample or "pagina nao encontrada" in sample:
        return "link_quebrado_404"
    return "pagina_html_nao_binario"


def validate_binary_payload(
    raw_bytes: bytes,
    *,
    filename_hint: str = "",
    content_type: str = "",
    final_url: str = "",
) -> dict[str, Any]:
    """
    Valida rigorosamente os bytes de um arquivo antes de aceitar no disco/manifesto.
    Retorna dict com `valid: bool`, `ext`, `qtd_paginas`, `texto_pesquisavel`, `motivo_erro`, `detalhe`.
    """
    if not raw_bytes or len(raw_bytes) < 64:
        return {
            "valid": False,
            "motivo_erro": "pdf_corrompido_ou_vazio",
            "detalhe": f"Arquivo vazio ou truncado ({len(raw_bytes)} bytes).",
        }

    head_stripped = raw_bytes[:512].lstrip()
    head_low = head_stripped.lower()
    ct_low = (content_type or "").split(";")[0].strip().lower()

    # 1. Rejeição imediata de respostas HTML / XML de erro / Cloudflare / Login
    if ct_low in {"text/html", "application/xhtml+xml"} or any(
        head_low.startswith(sig) for sig in HTML_SIGNATURES
    ):
        # Exceção: DXF nunca começa com <!doctype/<html
        motivo = _classify_html_rejection(raw_bytes, final_url)
        return {
            "valid": False,
            "motivo_erro": motivo,
            "detalhe": f"Servidor retornou HTML ({ct_low or 'html'}) em vez de arquivo binário.",
        }

    # 2. PDF (%PDF-) — pode haver pequenos bytes de BOM/espaço antes de %PDF- em alguns servidores
    pdf_offset = raw_bytes[:1024].find(b"%PDF-")
    if pdf_offset != -1 and not raw_bytes[:pdf_offset].strip(b" \t\r\n"):
        pdf_bytes = raw_bytes[pdf_offset:] if pdf_offset > 0 else raw_bytes
        try:
            with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
                page_count = doc.page_count
                if page_count <= 0:
                    return {
                        "valid": False,
                        "motivo_erro": "pdf_corrompido_ou_vazio",
                        "detalhe": "PDF aberto com 0 páginas.",
                    }
                # Amostra até 5 páginas para detectar se o PDF possui camada de texto pesquisável
                text_chars = 0
                sample_pages = min(page_count, 5)
                for p_idx in range(sample_pages):
                    text_chars += len((doc[p_idx].get_text("text") or "").strip())
                return {
                    "valid": True,
                    "ext": ".pdf",
                    "qtd_paginas": page_count,
                    "texto_pesquisavel": text_chars >= 40,
                    "amostra_chars_texto": text_chars,
                }
        except Exception as exc:
            return {
                "valid": False,
                "motivo_erro": "pdf_corrompido_ou_vazio",
                "detalhe": f"Falha ao validar PDF com PyMuPDF: {type(exc).__name__}: {str(exc)[:180]}",
            }

    # 3. PNG (\x89PNG\r\n\x1a\n)
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                img.verify()
            return {
                "valid": True,
                "ext": ".png",
                "qtd_paginas": 1,
                "texto_pesquisavel": False,
                "amostra_chars_texto": 0,
            }
        except Exception as exc:
            return {
                "valid": False,
                "motivo_erro": "formato_invalido",
                "detalhe": f"PNG corrompido: {exc}",
            }

    # 4. Containers Office / OpenDocument / ZIP (PK\x03\x04 ...)
    if raw_bytes.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                names = set(zf.namelist())
                if not names:
                    return {
                        "valid": False,
                        "motivo_erro": "formato_invalido",
                        "detalhe": "Arquivo ZIP/Office vazio.",
                    }
                hint_ext = Path(filename_hint).suffix.lower()
                if "word/document.xml" in names:
                    detected_ext = ".docx"
                elif "xl/workbook.xml" in names:
                    if "xl/vbaProject.bin" in names or hint_ext == ".xlsm":
                        detected_ext = ".xlsm"
                    else:
                        detected_ext = ".xlsx"
                elif ("content.xml" in names and "mimetype" in names
                      and zf.getinfo("mimetype").file_size < 128
                      and zf.read("mimetype") == b"application/vnd.oasis.opendocument.text"):
                    detected_ext = ".odt"
                else:
                    detected_ext = ".zip"
                return {
                    "valid": True,
                    "ext": detected_ext,
                    "qtd_paginas": None,
                    "texto_pesquisavel": True if detected_ext in {".docx", ".odt", ".xlsx", ".xlsm"} else None,
                    "amostra_chars_texto": None,
                }
        except Exception as exc:
            return {
                "valid": False,
                "motivo_erro": "formato_invalido",
                "detalhe": f"Container Office/ZIP corrompido: {exc}",
            }

    # 4b. Office Legado OLE2 (.doc / .xls)
    if raw_bytes.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        hint_ext = Path(filename_hint).suffix.lower()
        detected_ext = hint_ext if hint_ext in {".doc", ".xls"} else (
            ".xls" if b"W\x00o\x00r\x00k\x00b\x00o\x00o\x00k" in raw_bytes[:8192] else ".doc"
        )
        return {
            "valid": True,
            "ext": detected_ext,
            "qtd_paginas": None,
            "texto_pesquisavel": True,
            "amostra_chars_texto": None,
        }

    # 5. AutoCAD DWG (AC10xx)
    if re.match(rb"AC10[0-9]{2}", raw_bytes):
        return {
            "valid": True,
            "ext": ".dwg",
            "qtd_paginas": None,
            "texto_pesquisavel": None,
            "amostra_chars_texto": None,
        }

    # 6. AutoCAD DXF ASCII
    dxf_head = raw_bytes[:512].decode("latin-1", errors="ignore").upper()
    if raw_bytes.startswith(b"AutoCAD Binary DXF\r\n\x1a\x00") or re.match(r"\s*0\s+SECTION\s+2\s+(HEADER|ENTITIES|TABLES|CLASSES)", dxf_head):
        return {
            "valid": True,
            "ext": ".dxf",
            "qtd_paginas": None,
            "texto_pesquisavel": True,
            "amostra_chars_texto": None,
        }

    return {
        "valid": False,
        "motivo_erro": "formato_invalido",
        "detalhe": f"Assinatura binária não aceita (content-type='{ct_low}', primeiros bytes={raw_bytes[:16]!r}).",
    }


def consultar_portal(client: httpx.Client, url: str) -> dict:
    """Registra acesso à página pública sem confundir uma resposta HTML com um PDF."""
    info = {"slugs": [], "data_verificacao": datetime.now(timezone.utc).date().isoformat()}
    try:
        resp = client.get(url)
        info.update(http_status=resp.status_code, detalhe=f"HTTP {resp.status_code}")
        if resp.status_code != 200:
            info["motivo"] = "erro_http"
    except httpx.ProxyError as exc:
        blocked = "403" in str(exc)
        info.update(http_status=403 if blocked else None, detalhe=f"ProxyError: {str(exc)[:150]} (CONNECT)",
                    motivo="proxy_403" if blocked else "erro_proxy")
    except httpx.HTTPError as exc:
        info.update(http_status=None, detalhe=type(exc).__name__, motivo="erro_rede_timeout")
    return info


def download_url_with_retry(
    client: httpx.Client,
    url: str,
    *,
    filename_hint: str,
    max_attempts: int = 3,
) -> dict[str, Any]:
    """Baixa uma URL pública sem seguir redirecionamentos não verificados."""
    last_error: dict[str, Any] = {}
    for attempt in range(1, max_attempts + 1):
        try:
            with client.stream("GET", url) as resp:
                payload = bytearray()
                for chunk in resp.iter_bytes():
                    payload.extend(chunk)
                    if len(payload) > 100 * 1024 * 1024:
                        return {"ok": False, "http_status": resp.status_code,
                                "motivo": "arquivo_grande", "detalhe": "Resposta acima de 100 MiB."}
            content = bytes(payload)
            status_code = resp.status_code
            final_url = str(resp.url)
            ct = resp.headers.get("content-type", "")

            if status_code == 200 and urlparse(url).scheme != "https":
                return {"ok": False, "http_status": status_code, "motivo": "http_sem_tls",
                        "detalhe": "URL HTTP sem TLS. Não utilizada como fonte oficial."}
            if status_code == 200:
                val = validate_binary_payload(
                    content,
                    filename_hint=filename_hint,
                    content_type=ct,
                    final_url=final_url,
                )
                if val["valid"]:
                    return {
                        "ok": True,
                        "bytes": content,
                        "http_status": status_code,
                        "final_url": final_url,
                        "content_type": ct,
                        "validation": val,
                    }
                return {
                    "ok": False,
                    "http_status": status_code,
                    "final_url": final_url,
                    "motivo": val["motivo_erro"],
                    "detalhe": val["detalhe"],
                }

            if status_code in {401, 403}:
                # Verifica se o corpo denuncia Cloudflare/CAPTCHA ou bloqueio WAF simples
                html_reason = _classify_html_rejection(content, final_url)
                motivo = (
                    "bloqueio_cloudflare_captcha"
                    if html_reason == "bloqueio_cloudflare_captcha"
                    else ("pagina_login" if status_code == 401 else "bloqueio_403_ou_waf")
                )
                return {
                    "ok": False,
                    "http_status": status_code,
                    "final_url": final_url,
                    "motivo": motivo,
                    "detalhe": f"HTTP {status_code} ao acessar {url}.",
                }

            if status_code in {404, 410}:
                return {
                    "ok": False,
                    "http_status": status_code,
                    "final_url": final_url,
                    "motivo": "link_quebrado_404",
                    "detalhe": f"HTTP {status_code} (arquivo não encontrado na URL cadastrada).",
                }

            last_error = {
                "ok": False,
                "http_status": status_code,
                "final_url": final_url,
                "motivo": "erro_http",
                "detalhe": f"HTTP {status_code} na tentativa {attempt}/{max_attempts}.",
            }
            if status_code in {429, 500, 502, 503, 504} and attempt < max_attempts:
                time.sleep(1.2 * (2 ** (attempt - 1)))
                continue
            return last_error

        except httpx.ProxyError as exc:
            blocked = "403" in str(exc)
            return {
                "ok": False, "http_status": 403 if blocked else None, "final_url": url,
                "motivo": "proxy_403" if blocked else "erro_proxy",
                "detalhe": f"ProxyError: {str(exc)[:150]} (CONNECT)",
            }
        except httpx.TimeoutException as exc:
            last_error = {
                "ok": False,
                "http_status": None,
                "final_url": url,
                "motivo": "erro_rede_timeout",
                "detalhe": f"Timeout ({type(exc).__name__}) após {attempt} tentativa(s).",
            }
            if attempt < max_attempts:
                time.sleep(1.2 * (2 ** (attempt - 1)))
                continue
            return last_error

        except httpx.ConnectError as exc:
            msg = str(exc)
            is_ssl = "ssl" in msg.lower() or "certificate" in msg.lower()
            last_error = {
                "ok": False,
                "http_status": None,
                "final_url": url,
                "motivo": "erro_ssl" if is_ssl else "erro_rede_timeout",
                "detalhe": f"Erro de conexão: {msg[:200]}",
            }
            if not is_ssl and attempt < max_attempts:
                time.sleep(1.2 * (2 ** (attempt - 1)))
                continue
            return last_error

        except Exception as exc:
            last_error = {
                "ok": False,
                "http_status": None,
                "final_url": url,
                "motivo": "erro_rede_timeout",
                "detalhe": f"{type(exc).__name__}: {str(exc)[:200]}",
            }
            if attempt < max_attempts:
                time.sleep(1.0 * attempt)
                continue
            return last_error

    return last_error


def load_registered_catalog() -> tuple[list[Concessionaria], dict[str, list[dict[str, Any]]]]:
    """Monta o catálogo público do seed sem abrir sessão, inicializar ou alterar o banco."""
    from app.services.normas_seed import utility_key_to_slug

    concs = []
    docs_by_conc = {}
    for rule in CONCESSIONARIAS_CAD_RULES.values():
        profile = _build_profile_for_rule(rule)
        slug = utility_key_to_slug(rule.utility_key)
        concs.append(Concessionaria(
            id=slug, utility_key=rule.utility_key, nome_oficial=rule.display_name,
            sigla=rule.short_name, grupo_economico=rule.group_name, ufs=list(rule.states),
            url_pagina_normas=profile["url_pagina_normas"], url_portal_gd=profile["url_portal_gd"],
            canal_tecnico=profile["canal_tecnico"],
        ))
        docs_by_conc[slug] = [
            NormaConcessionariaDocumento(**{k: v for k, v in doc.items() if k != "key_suffix"})
            for doc in profile["documentos"]
        ]

    catalog_by_slug: dict[str, list[dict[str, Any]]] = {}
    for conc in concs:
        items: list[dict[str, Any]] = []
        seen_direct_urls: dict[str, dict[str, Any]] = {}

        # 1. Itens da tabela normas_concessionaria_documentos (exclui portal_canal que é apenas link/e-mail)
        for d in docs_by_conc.get(conc.id, []):
            if d.categoria == "portal_canal":
                continue
            url = (d.url_oficial or "").strip() or None
            is_direct = bool(
                url
                and (d.formato or "").upper() != "PORTAL"
                and d.status_verificacao != "link_portal_sem_pdf"
            )
            if is_direct and url:
                if url in seen_direct_urls:
                    entry = seen_direct_urls[url]
                    if d.categoria not in entry["categorias"]:
                        entry["categorias"].append(d.categoria)
                    continue
                entry = {
                    "kind": "direct_url",
                    "url_origem": url,
                    "categorias": [d.categoria],
                    "titulo": d.titulo,
                    "codigo_norma": d.codigo_norma or "",
                    "revisao": d.revisao or "",
                    "formato_esperado": (d.formato or "PDF").upper(),
                    "status_banco": d.status_verificacao,
                    "pagina_oficial": conc.url_pagina_normas or conc.url_portal_gd or "",
                    "observacao": d.observacao_verificacao or "",
                    "fonte_registro": "normas_concessionaria_documentos",
                }
                seen_direct_urls[url] = entry
                items.append(entry)
            else:
                motivo = "apenas_link_portal_sem_pdf" if url else "sem_url_cadastrada"
                items.append(
                    {
                        "kind": "manual_no_direct_url",
                        "url_origem": None,
                        "categorias": [d.categoria],
                        "titulo": d.titulo,
                        "codigo_norma": d.codigo_norma or "",
                        "revisao": d.revisao or "",
                        "formato_esperado": (d.formato or "PDF").upper(),
                        "status_banco": d.status_verificacao,
                        "motivo_sem_url": motivo,
                        "pagina_oficial": url or conc.url_pagina_normas or conc.url_portal_gd or "",
                        "observacao": d.observacao_verificacao or "",
                        "fonte_registro": "normas_concessionaria_documentos",
                    }
                )

        # 2. Complemento com links diretos de arquivos oficiais em concessionarias_rules.py (ex.: ND-5.31, NDU-015, etc.)
        cad_rule = CONCESSIONARIAS_CAD_RULES.get(conc.utility_key)
        if cad_rule is not None:
            for od in get_official_documents_for_rule(cad_rule):
                od_url = (od.url or "").strip()
                if not od_url or od.file_format.upper() == "PORTAL":
                    continue
                if od_url in seen_direct_urls:
                    continue
                cat_inferred = "cad_unifilar" if od.doc_type == "diagram_template" else "norma_mmgd"
                entry = {
                    "kind": "direct_url",
                    "url_origem": od_url,
                    "categorias": [cat_inferred],
                    "titulo": od.title,
                    "codigo_norma": od.norm_ref,
                    "revisao": od.verified_year,
                    "formato_esperado": od.file_format.upper(),
                    "status_banco": "oficial_verificado",
                    "pagina_oficial": conc.url_pagina_normas or conc.url_portal_gd or "",
                    "observacao": od.includes_drawings,
                    "fonte_registro": f"concessionarias_rules.py::{od.doc_id}",
                }
                seen_direct_urls[od_url] = entry
                items.append(entry)

        catalog_by_slug[conc.id] = items

    return concs, catalog_by_slug


def load_previous_manifest() -> tuple[dict[str, dict[str, Any]], dict[tuple[str, str], dict[str, Any]]]:
    """Carrega metadados de arquivos válidos e falhas de execuções anteriores."""
    if not MANIFEST_PATH.is_file():
        return {}, {}
    try:
        payload = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        prev_valid: dict[str, dict[str, Any]] = {}
        for item in payload.get("arquivos_validos", []):
            rel = item.get("arquivo_relativo")
            if rel:
                prev_valid[rel] = item
        prev_fail: dict[tuple[str, str], dict[str, Any]] = {}
        for fail in payload.get("falhas_download", []):
            slug = fail.get("concessionaria_slug")
            url = fail.get("url_origem")
            if slug and url:
                prev_fail[(slug, url)] = fail
        return prev_valid, prev_fail
    except Exception:
        return {}, {}


def write_manual_queue_markdown(
    concs: list[Concessionaria],
    manual_items_by_slug: dict[str, list[dict[str, Any]]],
    valid_files_by_slug: dict[str, list[dict[str, Any]]],
    resumo: dict[str, Any],
    lote_1: bool = False,
) -> None:
    """Gera docs/auditoria_unifilar/fila_download_manual.md agrupada por concessionária."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    total_queue = sum(len(v) for v in manual_items_by_slug.values())
    concs_with_queue = sum(1 for c in concs if manual_items_by_slug.get(c.id))

    reason_counts = Counter(
        item["motivo"]
        for lst in manual_items_by_slug.values()
        for item in lst
    )

    lines: list[str] = [
        "# Fila de download manual — " + ("Lote 1" if lote_1 else "Catálogo"),
        "",
        "Os títulos e códigos abaixo são pistas do cadastro. A revisão, a vigência e a existência de anexos separados ainda precisam de confirmação.",
        "Obter a norma de MMGD, padrão de entrada BT/MT, anexos de unifilar, blocos e carimbo, memorial, formulários e procuração quando aplicáveis.",
        "",
        f"**Atualizado em:** `{now_str}`",
        "**Como usar:** Baixe o arquivo oficial no portal da concessionária e solte-o na pasta exata indicada (`storage/normas_brutas/{slug}/`). Depois execute:",
        "",
        "```bash",
        "backend/.venv/bin/python scripts/baixar_normas_publicas.py --apenas-escanear" + (" --lote-1" if lote_1 else ""),
        "```",
        "",
        "---",
        "",
        "## Resumo da Fila Manual",
        "",
        "| Indicador | Quantidade |",
        "| --- | ---: |",
        f"| Concessionárias com pelo menos 1 item pendente na fila manual | **{concs_with_queue} / {len(concs)}** |",
        f"| Total de itens na fila manual | **{total_queue}** |",
        f"| Concessionárias com >= 1 PDF válido já salvo no disco | **{resumo['concessionarias_com_pelo_menos_1_pdf_valido']} / {len(concs)}** |",
        f"| Arquivos válidos no disco (total / únicos por SHA-256) | **{resumo['total_arquivos_validos_no_disco']}** / **{resumo['arquivos_unicos_sha256']}** |",
        "",
        "### Distribuição por Motivo",
        "",
        "| Código do Motivo | Descrição | Itens |",
        "| --- | --- | ---: |",
    ]

    for motivo, cnt in reason_counts.most_common():
        lines.append(f"| `{motivo}` | {REASON_LABELS.get(motivo, motivo)} | **{cnt}** |")

    lines.extend(["", "---", ""])

    # Ordena: primeiro concessionárias sem NENHUM PDF local ainda (prioridade máxima!), depois alfabética
    ordered_concs = sorted(
        concs,
        key=lambda c: (
            1 if any(f["extensao"] == ".pdf" for f in valid_files_by_slug.get(c.id, [])) else 0,
            c.grupo_economico.lower(),
            c.sigla.lower(),
        ),
    )

    for conc in ordered_concs:
        q_items = manual_items_by_slug.get(conc.id) or []
        if not q_items:
            continue
        valid_pdfs = sum(1 for f in valid_files_by_slug.get(conc.id, []) if f["extensao"] == ".pdf")
        folder_rel = f"storage/normas_brutas/{conc.id}/"
        portal_url = conc.url_pagina_normas or conc.url_portal_gd or ""
        priority_tag = "PRIORIDADE ALTA (0 PDFs no disco)" if valid_pdfs == 0 else f"{valid_pdfs} PDF(s) válido(s) já no disco"

        lines.append(f"## {conc.sigla} — {conc.nome_oficial} (`{', '.join(conc.ufs)}`)")
        lines.append("")
        lines.append(f"- **Grupo:** {conc.grupo_economico} · **Status local:** {priority_tag}")
        lines.append(f"- **Pasta para soltar os arquivos:** `{folder_rel}`")
        if portal_url:
            lines.append(f"- **Página oficial / Portal:** {portal_url}")

        lines.append("")
        lines.append("| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |")
        lines.append("| --- | --- | --- | --- |")

        for it in q_items:
            cats_str = ", ".join(CATEGORY_LABELS.get(cat, cat) for cat in it.get("categorias", []))
            title_clean = (it.get("titulo") or "").replace("|", "/").replace("\n", " ")
            code_str = f" (`{it['codigo_norma']}`)" if it.get("codigo_norma") else ""
            motivo_code = it["motivo"]
            http_part = f" (HTTP {it['http_status']})" if it.get("http_status") else ""
            motivo_desc = f"`{motivo_code}`{http_part}"
            link_url = it.get("url_origem") or it.get("pagina_oficial") or ""
            link_cell = f"[Abrir página/link]({link_url})" if link_url else "— (sem URL pública cadastrada)"
            lines.append(f"| {cats_str} | {title_clean}{code_str} | {motivo_desc} | {link_cell} |")

        lines.append("")

    MANUAL_QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANUAL_QUEUE_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(
    apenas_escanear: bool = False,
    forcar: bool = False,
    publicar_biblioteca: bool = False,
    lote_1: bool = False,
) -> dict[str, Any]:
    concs, catalog_by_slug = load_registered_catalog()
    prev_by_rel, prev_fail_by_key = load_previous_manifest()

    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)

    # Garante a pasta de cada uma das 66 concessionárias fora do Git
    for conc in concs:
        folder = STORAGE_ROOT / conc.id
        if folder.resolve() != folder:
            raise ValueError("Diretório de normas não pode ser link simbólico")
        folder.mkdir(parents=True, exist_ok=True)

    now_iso = datetime.now(timezone.utc).isoformat()
    valid_records: list[dict[str, Any]] = []
    download_failures: list[dict[str, Any]] = []
    manual_items_by_slug: dict[str, list[dict[str, Any]]] = defaultdict(list)

    # Cache por URL única durante esta execução (evita baixar o mesmo PDF 10x para o mesmo grupo)
    url_fetch_cache: dict[str, dict[str, Any]] = {}
    urls_tested: set[str] = set()
    urls_succeeded: set[str] = set()
    urls_failed: set[str] = set()

    http_headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 AutoSolarIA-NormasAudit/1.0"
        ),
        "Accept": "application/pdf,application/octet-stream,application/vnd.openxmlformats-officedocument.wordprocessingml.document,*/*;q=0.8",
        "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.5",
    }

    portals = {}
    if apenas_escanear and MANIFEST_PATH.is_file():
        portals = json.loads(MANIFEST_PATH.read_text(encoding="utf-8")).get("portais_lote_1", {})
    if not apenas_escanear:
        with httpx.Client(
            headers=http_headers,
            follow_redirects=False,
            timeout=httpx.Timeout(30.0, connect=15.0),
        ) as client:
            for conc in concs:
                slug = conc.id
                conc_dir = STORAGE_ROOT / slug
                items = catalog_by_slug.get(slug, [])

                for item in items:
                    if item["kind"] != "direct_url":
                        manual_items_by_slug[slug].append(
                            {
                                "concessionaria_slug": slug,
                                "utility_key": conc.utility_key,
                                "categorias": item["categorias"],
                                "titulo": item["titulo"],
                                "codigo_norma": item["codigo_norma"],
                                "motivo": item["motivo_sem_url"],
                                "http_status": None,
                                "detalhe": item.get("observacao") or REASON_LABELS.get(item["motivo_sem_url"], ""),
                                "url_origem": None,
                                "pagina_oficial": item["pagina_oficial"],
                                "pasta_destino": f"storage/normas_brutas/{slug}/",
                            }
                        )
                        continue

                    url = item["url_origem"]
                    primary_cat = item["categorias"][0]
                    target_name = _infer_filename_for_item(
                        primary_cat,
                        item["codigo_norma"],
                        url,
                        item["formato_esperado"],
                    )
                    target_path = conc_dir / target_name
                    rel_path = f"storage/normas_brutas/{slug}/{target_name}"

                    # Idempotência: se o arquivo já existe localmente e é válido, reaproveita sem re-baixar
                    if not forcar and target_path.is_file() and not target_path.is_symlink():
                        existing_bytes = target_path.read_bytes()
                        val_existing = validate_binary_payload(
                            existing_bytes,
                            filename_hint=target_name,
                            final_url=url,
                        )
                        if (val_existing["valid"] and prev_by_rel.get(rel_path, {}).get("url_origem") == url
                                and prev_by_rel[rel_path].get("sha256") == hashlib.sha256(existing_bytes).hexdigest()):
                            urls_tested.add(url)
                            urls_succeeded.add(url)
                            prev_meta = prev_by_rel.get(rel_path, {})
                            valid_records.append(
                                {
                                    "concessionaria_slug": slug,
                                    "utility_key": conc.utility_key,
                                    "grupo_economico": conc.grupo_economico,
                                    "ufs": list(conc.ufs),
                                    "arquivo_relativo": rel_path,
                                    "nome_arquivo": target_name,
                                    "extensao": val_existing["ext"],
                                    "categorias": item["categorias"],
                                    "titulo": item["titulo"],
                                    "codigo_norma": item["codigo_norma"],
                                    "revisao": item["revisao"],
                                    "origem": "download_publico_existente",
                                    "url_origem": url,
                                    "data_download": prev_meta.get("data_download")
                                    or datetime.fromtimestamp(
                                        target_path.stat().st_mtime, tz=timezone.utc
                                    ).isoformat(),
                                    "tamanho_bytes": len(existing_bytes),
                                    "qtd_paginas": val_existing["qtd_paginas"],
                                    "texto_pesquisavel": val_existing["texto_pesquisavel"],
                                    "sha256": hashlib.sha256(existing_bytes).hexdigest(),
                                    "duplicado_de": None,
                                    "status": "valido",
                                }
                            )
                            continue

                    # Consulta cache de rede para URLs compartilhadas pelo grupo econômico
                    urls_tested.add(url)
                    if url not in url_fetch_cache:
                        url_fetch_cache[url] = download_url_with_retry(
                            client,
                            url,
                            filename_hint=target_name,
                        )
                    fetched = url_fetch_cache[url]

                    if fetched.get("ok"):
                        urls_succeeded.add(url)
                        raw_bytes: bytes = fetched["bytes"]
                        val_ok = fetched["validation"]
                        detected_ext = val_ok["ext"]
                        # Ajusta extensão final se a assinatura real diferir do palpite inicial
                        if Path(target_name).suffix.lower() != detected_ext:
                            target_name = f"{Path(target_name).stem}{detected_ext}"
                            target_path = conc_dir / target_name
                            rel_path = f"storage/normas_brutas/{slug}/{target_name}"

                        if target_path.exists() or target_path.is_symlink():
                            target_name = f"{Path(target_name).stem}_{hashlib.sha256(raw_bytes).hexdigest()}{detected_ext}"
                            target_path = conc_dir / target_name
                            rel_path = str(target_path.relative_to(REPO_ROOT))
                        if not target_path.exists():
                            with target_path.open("xb") as out:
                                out.write(raw_bytes)
                        elif target_path.is_symlink() or target_path.read_bytes() != raw_bytes:
                            raise ValueError(f"Conflito no destino {rel_path}")
                        valid_records.append(
                            {
                                "concessionaria_slug": slug,
                                "utility_key": conc.utility_key,
                                "grupo_economico": conc.grupo_economico,
                                "ufs": list(conc.ufs),
                                "arquivo_relativo": rel_path,
                                "nome_arquivo": target_name,
                                "extensao": detected_ext,
                                "categorias": item["categorias"],
                                "titulo": item["titulo"],
                                "codigo_norma": item["codigo_norma"],
                                "revisao": item["revisao"],
                                "origem": "download_publico",
                                "url_origem": url,
                                "data_download": now_iso,
                                "tamanho_bytes": len(raw_bytes),
                                "qtd_paginas": val_ok["qtd_paginas"],
                                "texto_pesquisavel": val_ok["texto_pesquisavel"],
                                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                                "duplicado_de": None,
                                "status": "valido",
                            }
                        )
                    else:
                        urls_failed.add(url)
                        fail_entry = {
                            "concessionaria_slug": slug,
                            "utility_key": conc.utility_key,
                            "categorias": item["categorias"],
                            "titulo": item["titulo"],
                            "codigo_norma": item["codigo_norma"],
                            "motivo": fetched.get("motivo", "erro_http"),
                            "http_status": fetched.get("http_status"),
                            "detalhe": fetched.get("detalhe", ""),
                            "url_origem": url,
                            "pagina_oficial": item["pagina_oficial"],
                            "pasta_destino": f"storage/normas_brutas/{slug}/",
                        }
                        download_failures.append(fail_entry)
                        manual_items_by_slug[slug].append(fail_entry)

            if lote_1:
                for conc in concs:
                    if conc.id not in LOTE_1:
                        continue
                    rule = CONCESSIONARIAS_CAD_RULES[conc.utility_key]
                    pages = [conc.url_pagina_normas, conc.url_portal_gd, rule.portal_url]
                    pages.extend(d["url_oficial"] for d in _build_profile_for_rule(rule)["documentos"]
                                 if d["categoria"] == "portal_canal")
                    pages.extend(i["pagina_oficial"] for i in catalog_by_slug[conc.id]
                                 if i["kind"] != "direct_url")
                    for url in dict.fromkeys(pages):
                        if not url or not url.startswith("https://"):
                            continue
                        if url not in portals:
                            portals[url] = consultar_portal(client, url)
                        portals[url]["slugs"].append(conc.id)

    # Varredura complementar do disco (sempre executada: captura arquivos manuais em ambos os modos;
    # em `--apenas-escanear` é a única fonte de arquivos válidos!)
    recorded_rels = {r["arquivo_relativo"] for r in valid_records}

    if apenas_escanear:
        curated_meta = _load_curated_metadata()
        # Em modo --apenas-escanear, reavalia a fila manual a partir do catálogo menos os arquivos já presentes no disco
        for conc in concs:
            slug = conc.id
            conc_dir = STORAGE_ROOT / slug
            existing_valid_urls_for_slug: set[str] = set()
            existing_valid_cats_for_slug: set[str] = set()

            for path in sorted(conc_dir.glob("*")):
                if path.is_symlink() or not path.is_file() or path.name.startswith("."):
                    continue
                rel_path = f"storage/normas_brutas/{slug}/{path.name}"
                raw_bytes = path.read_bytes()
                val = validate_binary_payload(raw_bytes, filename_hint=path.name)
                if not val["valid"]:
                    # Rejeita arquivos HTML/corrompidos também no scan local
                    download_failures.append(
                        {
                            "concessionaria_slug": slug,
                            "utility_key": conc.utility_key,
                            "categorias": ["manual"],
                            "titulo": path.name,
                            "codigo_norma": "",
                            "motivo": val["motivo_erro"],
                            "http_status": None,
                            "detalhe": f"Arquivo local inválido ({path.name}): {val['detalhe']}",
                            "url_origem": None,
                            "pagina_oficial": conc.url_pagina_normas or conc.url_portal_gd or "",
                            "pasta_destino": f"storage/normas_brutas/{slug}/",
                        }
                    )
                    continue

                prev_meta = prev_by_rel.get(rel_path)
                cmeta = curated_meta.get(rel_path)
                digest = hashlib.sha256(raw_bytes).hexdigest()
                if prev_meta and prev_meta.get("sha256") != digest:
                    prev_meta = None
                if cmeta and cmeta.get("sha256") != digest:
                    cmeta = None
                url_orig = (cmeta.get("url_oficial") if cmeta else None) or (
                    prev_meta.get("url_origem") if prev_meta else None
                )
                cats = (
                    cmeta.get("categorias")
                    if (cmeta and cmeta.get("categorias"))
                    else (prev_meta.get("categorias") if prev_meta else ["manual_local"])
                )
                if url_orig:
                    existing_valid_urls_for_slug.add(url_orig)
                for cat in cats:
                    existing_valid_cats_for_slug.add(cat)
                if cmeta and cmeta.get("target_seed_categories"):
                    for cat in cmeta["target_seed_categories"]:
                        existing_valid_cats_for_slug.add(cat)

                valid_records.append(
                    {
                        "concessionaria_slug": slug,
                        "utility_key": conc.utility_key,
                        "grupo_economico": conc.grupo_economico,
                        "ufs": list(conc.ufs),
                        "arquivo_relativo": rel_path,
                        "nome_arquivo": path.name,
                        "extensao": val["ext"],
                        "categorias": cats,
                        "titulo": (
                            (cmeta.get("titulo") if cmeta else None)
                            or (prev_meta.get("titulo") if prev_meta else path.stem)
                        ),
                        "codigo_norma": (
                            (cmeta.get("codigo_norma") if cmeta else None)
                            or (prev_meta.get("codigo_norma") if prev_meta else "")
                        ),
                        "revisao": (
                            (cmeta.get("revisao") if cmeta else None)
                            or (prev_meta.get("revisao") if prev_meta else "")
                        ),
                        "origem": (
                            "google_drive_importado"
                            if cmeta
                            else (prev_meta.get("origem") if prev_meta else "manual_local")
                        ),
                        "url_origem": url_orig,
                        "data_download": (
                            prev_meta.get("data_download")
                            if prev_meta
                            else datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
                        ),
                        "tamanho_bytes": len(raw_bytes),
                        "qtd_paginas": val["qtd_paginas"],
                        "texto_pesquisavel": val["texto_pesquisavel"],
                        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                        "duplicado_de": None,
                        "status": "valido" if (prev_meta or cmeta) else "valido_manual",
                    }
                )
                recorded_rels.add(rel_path)

            # Mantém na fila manual somente itens do catálogo que ainda não foram baixados/adicionados
            for item in catalog_by_slug.get(slug, []):
                if item["kind"] == "direct_url" and item["url_origem"] in existing_valid_urls_for_slug:
                    continue
                if item["kind"] != "direct_url" and all(c in existing_valid_cats_for_slug for c in item["categorias"]):
                    continue
                prev_fail = (
                    prev_fail_by_key.get((slug, item["url_origem"]))
                    if item["kind"] == "direct_url" and item.get("url_origem")
                    else None
                )
                entry_manual = {
                    "concessionaria_slug": slug,
                    "utility_key": conc.utility_key,
                    "categorias": item["categorias"],
                    "titulo": item["titulo"],
                    "codigo_norma": item["codigo_norma"],
                    "motivo": (
                        item.get("motivo_sem_url")
                        if item["kind"] != "direct_url"
                        else (prev_fail.get("motivo") if prev_fail else "pendente_download_ou_upload_manual")
                    ),
                    "http_status": prev_fail.get("http_status") if prev_fail else None,
                    "detalhe": (prev_fail.get("detalhe") if prev_fail else (item.get("observacao") or "")),
                    "url_origem": item.get("url_origem"),
                    "pagina_oficial": item["pagina_oficial"],
                    "pasta_destino": f"storage/normas_brutas/{slug}/",
                }
                if prev_fail:
                    download_failures.append(dict(prev_fail))
                manual_items_by_slug[slug].append(entry_manual)
    else:
        # Mesmo em modo download, inclui eventuais arquivos que o usuário já tenha soltado manualmente na pasta
        for conc in concs:
            slug = conc.id
            conc_dir = STORAGE_ROOT / slug
            for path in sorted(conc_dir.glob("*")):
                if path.is_symlink() or not path.is_file() or path.name.startswith("."):
                    continue
                rel_path = f"storage/normas_brutas/{slug}/{path.name}"
                if rel_path in recorded_rels:
                    continue
                raw_bytes = path.read_bytes()
                val = validate_binary_payload(raw_bytes, filename_hint=path.name)
                if not val["valid"]:
                    continue
                valid_records.append(
                    {
                        "concessionaria_slug": slug,
                        "utility_key": conc.utility_key,
                        "grupo_economico": conc.grupo_economico,
                        "ufs": list(conc.ufs),
                        "arquivo_relativo": rel_path,
                        "nome_arquivo": path.name,
                        "extensao": val["ext"],
                        "categorias": ["manual_local"],
                        "titulo": path.stem,
                        "codigo_norma": "",
                        "revisao": "",
                        "origem": "manual_local",
                        "url_origem": None,
                        "data_download": datetime.fromtimestamp(
                            path.stat().st_mtime, tz=timezone.utc
                        ).isoformat(),
                        "tamanho_bytes": len(raw_bytes),
                        "qtd_paginas": val["qtd_paginas"],
                        "texto_pesquisavel": val["texto_pesquisavel"],
                        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                        "duplicado_de": None,
                        "status": "valido_manual",
                    }
                )
                recorded_rels.add(rel_path)

    for item in valid_records + download_failures:
        prev = prev_by_rel.get(item.get("arquivo_relativo"), {})
        if not item.get("sha256") or prev.get("sha256") != item["sha256"]:
            prev = {}
        if prev.get("origem_documento") == "supabase":
            # Conserva a procedência do anexo somente se o conteúdo é idêntico.
            for field in ("origem", "url_origem", "codigo_norma", "categorias", "titulo",
                          "data_documento", "tipo_data", "uso", "vigencia_confirmada", "url_confirmada_por_sha256"):
                if field in prev:
                    item[field] = prev[field]
        origem = "url_projeto" if item.get("origem") == "download_publico" else "disco_local"
        if not item.get("sha256") and item.get("url_origem"):
            origem = "url_projeto"
        item.update(
            origem_documento=prev.get("origem_documento", origem),
            url_oficial=item.get("url_origem"), data_verificacao=item.get("data_verificacao", now_iso[:10]),
            revisao_identificada=prev.get("revisao_identificada"),
        )
        if not item.get("sha256"):
            item.update(status="pendente_documento", tamanho_bytes=None, qtd_paginas=None, sha256=None)

    if lote_1:
        manual_items_by_slug = {k: v for k, v in manual_items_by_slug.items() if k in LOTE_1}
        for slug, entries in manual_items_by_slug.items():
            for entry in entries:
                portal = portals.get(entry["pagina_oficial"], {})
                if not entry.get("url_origem") and portal.get("motivo"):
                    for key in ("motivo", "http_status", "detalhe"):
                        entry[key] = portal[key]
    # Ordenação determinística e marcação de duplicatas exatas por SHA-256
    valid_records.sort(key=lambda r: (r["concessionaria_slug"], r["nome_arquivo"]))
    canonical_by_sha: dict[str, str] = {}
    unique_sha_all: set[str] = set()
    unique_sha_pdf: set[str] = set()
    duplicates_count = 0

    for rec in valid_records:
        sha = rec["sha256"]
        unique_sha_all.add(sha)
        if rec["extensao"] == ".pdf":
            unique_sha_pdf.add(sha)
        if sha in canonical_by_sha:
            rec["duplicado_de"] = canonical_by_sha[sha]
            duplicates_count += 1
        else:
            canonical_by_sha[sha] = rec["arquivo_relativo"]
            rec["duplicado_de"] = None

    valid_files_by_slug: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in valid_records:
        valid_files_by_slug[rec["concessionaria_slug"]].append(rec)

    concs_with_pdf = sum(
        1
        for c in concs
        if any(f["extensao"] == ".pdf" for f in valid_files_by_slug.get(c.id, []))
    )
    concs_with_any_file = sum(1 for c in concs if len(valid_files_by_slug.get(c.id, [])) > 0)
    total_pdfs = sum(1 for r in valid_records if r["extensao"] == ".pdf")
    total_manual_items = sum(len(v) for v in manual_items_by_slug.values())

    resumo = {
        "total_concessionarias": len(concs),
        "concessionarias_com_pelo_menos_1_pdf_valido": concs_with_pdf,
        "concessionarias_com_pelo_menos_1_arquivo_valido": concs_with_any_file,
        "concessionarias_sem_nenhum_pdf_no_disco": len(concs) - concs_with_pdf,
        "total_arquivos_validos_no_disco": len(valid_records),
        "total_pdfs_validos_no_disco": total_pdfs,
        "arquivos_unicos_sha256": len(unique_sha_all),
        "pdfs_unicos_sha256": len(unique_sha_pdf),
        "duplicatas_sha256": duplicates_count,
        "urls_diretas_unicas_testadas": len(urls_tested),
        "urls_diretas_unicas_sucesso": len(urls_succeeded),
        "urls_diretas_unicas_falha": len(urls_failed),
        "total_falhas_download": len(download_failures),
        "total_itens_fila_manual": total_manual_items,
        "arquivos_por_extensao": dict(Counter(r["extensao"] for r in valid_records)),
        "falhas_por_motivo": dict(Counter(f["motivo"] for f in download_failures)),
    }

    por_concessionaria = []
    for conc in concs:
        c_files = valid_files_by_slug.get(conc.id, [])
        c_pdfs = [f for f in c_files if f["extensao"] == ".pdf"]
        c_manual = manual_items_by_slug.get(conc.id, [])
        por_concessionaria.append(
            {
                "concessionaria_slug": conc.id,
                "utility_key": conc.utility_key,
                "sigla": conc.sigla,
                "grupo_economico": conc.grupo_economico,
                "ufs": list(conc.ufs),
                "pasta_local": f"storage/normas_brutas/{conc.id}/",
                "qtd_arquivos_validos": len(c_files),
                "qtd_pdfs_validos": len(c_pdfs),
                "qtd_unicos_proprios": sum(1 for f in c_files if f["duplicado_de"] is None),
                "qtd_duplicados_grupo": sum(1 for f in c_files if f["duplicado_de"] is not None),
                "qtd_itens_fila_manual": len(c_manual),
                "pagina_oficial": conc.url_pagina_normas or conc.url_portal_gd or "",
            }
        )

    manifest = {
        "versao_schema": "1.1",
        "gerado_em": now_iso,
        "modo": "apenas_escanear" if apenas_escanear else "download_e_validacao",
        "pasta_armazenamento": "storage/normas_brutas/",
        "resumo": resumo,
        "portais_lote_1": portals,
        "escopo_fila": list(LOTE_1) if lote_1 else "catalogo",
        "por_concessionaria": por_concessionaria,
        "arquivos_validos": valid_records,
        "falhas_download": download_failures,
        "fila_manual": [
            item
            for slug in sorted(manual_items_by_slug.keys())
            for item in manual_items_by_slug[slug]
        ],
    }

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_manual_queue_markdown(concs, manual_items_by_slug, valid_files_by_slug, resumo, lote_1)
    if publicar_biblioteca:
        resumo["publicacao_biblioteca"] = publish_valid_files_to_biblioteca(manifest)
    return resumo


_MIME_BY_EXT: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xlsm": "application/vnd.ms-excel.sheet.macroEnabled.12",
    ".xls": "application/vnd.ms-excel",
    ".dwg": "application/acad",
    ".dxf": "application/dxf",
    ".zip": "application/zip",
}

_FORMATO_BY_EXT: dict[str, str] = {
    ".pdf": "PDF",
    ".png": "PNG",
    ".jpg": "PNG",
    ".jpeg": "PNG",
    ".docx": "DOCX",
    ".doc": "DOC",
    ".odt": "ODT",
    ".xlsx": "XLSX",
    ".xlsm": "XLSM",
    ".xls": "XLS",
    ".dwg": "DWG/DXF",
    ".dxf": "DWG/DXF",
    ".zip": "ZIP",
}


def _load_curated_metadata() -> dict[str, dict[str, Any]]:
    """Carrega metadados curados de importações verificadas (ex.: Google Drive), indexados por arquivo_relativo."""
    meta_path = AUDIT_DIR / "curadoria_arquivos_meta.json"
    if not meta_path.is_file():
        return {}
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def publish_valid_files_to_biblioteca(manifest: dict[str, Any]) -> dict[str, Any]:
    """
    Publica os arquivos válidos do manifesto no cofre privado (`global/normas/{slug}/...`)
    e vincula cada arquivo aos registros globais de `normas_concessionaria_documentos`
    (incluindo Base Regulatória Nacional em `storage/normas_brutas/nacional/`),
    tornando-os imediatamente visualizáveis e baixáveis em `/biblioteca` -> Normas & Concessionárias.
    """
    import uuid
    from app.services.storage_service import build_norma_storage_key, put_private_bytes

    publish_ns = uuid.UUID("c4d5e6f7-8899-4111-9222-aabbccddeeff")
    now = datetime.now(timezone.utc)
    curated_meta = _load_curated_metadata()

    init_db()
    db = SessionLocal()
    try:
        ensure_normas_concessionarias_seeded(db)
        existing_docs = db.execute(
            select(NormaConcessionariaDocumento).where(
                NormaConcessionariaDocumento.tenant_id.is_(None),
            )
        ).scalars().all()

        docs_by_slug_url: dict[tuple[str, str], list[NormaConcessionariaDocumento]] = defaultdict(list)
        docs_by_slug_cat: dict[tuple[str, str], list[NormaConcessionariaDocumento]] = defaultdict(list)
        docs_by_id: dict[str, NormaConcessionariaDocumento] = {}
        for d in existing_docs:
            docs_by_id[d.id] = d
            slug_key = d.concessionaria_id or "nacional"
            docs_by_slug_cat[(slug_key, d.categoria)].append(d)
            if d.url_oficial:
                docs_by_slug_url[(slug_key, d.url_oficial.strip())].append(d)

        stored_files_count = 0
        updated_db_rows = 0
        created_db_rows = 0
        concs_published: set[str] = set()

        # Combina arquivos válidos de concessionárias + Base Regulatória Nacional (nacional/)
        records_to_publish: list[dict[str, Any]] = list(manifest.get("arquivos_validos", []))
        nacional_dir = STORAGE_ROOT / "nacional"
        if nacional_dir.is_dir():
            for npath in sorted(nacional_dir.glob("*")):
                if not npath.is_file() or npath.name.startswith("."):
                    continue
                nrel = f"storage/normas_brutas/nacional/{npath.name}"
                nraw = npath.read_bytes()
                nval = validate_binary_payload(nraw, filename_hint=npath.name)
                if not nval["valid"]:
                    continue
                cmeta = curated_meta.get(nrel, {})
                records_to_publish.append(
                    {
                        "concessionaria_slug": "nacional",
                        "arquivo_relativo": nrel,
                        "nome_arquivo": npath.name,
                        "extensao": nval["ext"],
                        "categorias": cmeta.get("categorias") or ["norma_mmgd"],
                        "titulo": cmeta.get("titulo") or npath.stem,
                        "codigo_norma": cmeta.get("codigo_norma") or "",
                        "revisao": cmeta.get("revisao") or "",
                        "data_publicacao": cmeta.get("data_publicacao") or "",
                        "resumo_exigencias": cmeta.get("resumo_exigencias") or "",
                        "url_origem": cmeta.get("url_oficial") or "",
                        "qtd_paginas": nval["qtd_paginas"],
                        "sha256": hashlib.sha256(nraw).hexdigest(),
                        "target_doc_ids": cmeta.get("target_doc_ids") or [],
                        "status_verificacao": cmeta.get("status_verificacao") or "oficial_verificado",
                    }
                )

        for rec in records_to_publish:
            slug = rec["concessionaria_slug"]
            is_nacional = slug == "nacional"
            rel_path = rec["arquivo_relativo"]
            disk_path = REPO_ROOT / rel_path
            if not disk_path.is_file():
                continue

            cmeta = curated_meta.get(rel_path, {})
            raw_bytes = disk_path.read_bytes()
            ext = rec.get("extensao", disk_path.suffix.lower()).lower()
            content_type = _MIME_BY_EXT.get(ext, "application/octet-stream")
            formato = _FORMATO_BY_EXT.get(ext, "PDF")
            nome_arquivo = rec["nome_arquivo"]

            storage_key = build_norma_storage_key(
                scope="global",
                tenant_id=None,
                concessionaria_slug=slug,
                stored_filename=nome_arquivo,
            )
            put_private_bytes(
                storage_key=storage_key,
                raw_bytes=raw_bytes,
                content_type=content_type,
            )
            stored_files_count += 1
            if not is_nacional:
                concs_published.add(slug)

            url_orig = (cmeta.get("url_oficial") or rec.get("url_origem") or "").strip()
            pages = rec.get("qtd_paginas")
            sha_short = (rec.get("sha256") or "")[:12]
            pages_note = f"{pages} págs. · " if pages else ""
            source_note = cmeta.get("origem_label") or "Validado no cofre local"
            vault_tag = f"{source_note} ({pages_note}SHA-256 {sha_short})."

            # 1) Vinculação explícita por target_doc_ids (curadoria verificada, ex.: seed oficial de Base Nacional ou concessionária)
            matched: list[NormaConcessionariaDocumento] = []
            explicit_ids = cmeta.get("target_doc_ids") or rec.get("target_doc_ids") or []
            for tid in explicit_ids:
                if tid in docs_by_id:
                    matched.append(docs_by_id[tid])

            # 2) Vinculação por target_seed_categories (atualiza os cards oficiais do seed sem criar duplicatas)
            if not matched and cmeta.get("target_seed_categories"):
                for cat_key in cmeta["target_seed_categories"]:
                    for candidate in docs_by_slug_cat.get((slug, cat_key), []):
                        # Prioriza o card principal do seed (sem sobrescrever outro arquivo diferente já vinculado por outro doc)
                        if not candidate.storage_key or candidate.storage_key == storage_key:
                            matched.append(candidate)

            # 3) Vinculação por (slug, url_oficial)
            if not matched and url_orig:
                matched = list(docs_by_slug_url.get((slug, url_orig), []))

            if matched:
                for doc in matched:
                    doc.storage_key = storage_key
                    doc.original_filename = nome_arquivo
                    doc.content_type = content_type
                    doc.file_size = len(raw_bytes)
                    doc.formato = formato
                    doc.ultima_verificacao_em = now
                    if cmeta.get("revisao"):
                        doc.revisao = cmeta["revisao"][:80]
                    if cmeta.get("data_publicacao"):
                        doc.data_publicacao = cmeta["data_publicacao"][:40]
                    if cmeta.get("codigo_norma") and not doc.codigo_norma:
                        doc.codigo_norma = cmeta["codigo_norma"][:120]
                    if doc.status_verificacao in {"pendente_upload_manual", "link_portal_sem_pdf"}:
                        doc.status_verificacao = cmeta.get("status_verificacao") or "oficial_verificado"
                    if "SHA-256" not in (doc.observacao_verificacao or ""):
                        base_obs = (doc.observacao_verificacao or "").strip()
                        doc.observacao_verificacao = f"{base_obs} {vault_tag}".strip()
                    updated_db_rows += 1
            else:
                # Documento oficial complementar (ex.: ND-5.2, ND-5.3, GED-19397 BESS, NDU-015, Anexos E/F/G.1, etc.)
                doc_id = str(uuid.uuid5(publish_ns, f"vault:{slug}:{nome_arquivo}"))
                cats = cmeta.get("categorias") or rec.get("categorias") or ["norma_mmgd"]
                primary_cat = cats[0] if cats[0] in CATEGORY_LABELS else "norma_mmgd"
                titulo = (cmeta.get("titulo") or rec.get("titulo") or disk_path.stem)[:240]
                codigo_norma = (cmeta.get("codigo_norma") or rec.get("codigo_norma") or "")[:120]
                revisao = (cmeta.get("revisao") or rec.get("revisao") or "")[:80]
                data_pub = (cmeta.get("data_publicacao") or rec.get("data_publicacao") or "")[:40]
                resumo_txt = (
                    cmeta.get("resumo_exigencias")
                    or rec.get("resumo_exigencias")
                    or "Norma técnica ou modelo oficial complementar validado e disponibilizado no cofre da Biblioteca."
                )
                target_status = cmeta.get("status_verificacao") or (
                    "oficial_verificado" if (url_orig or cmeta) else "arquivo_proprio"
                )
                existing_extra = docs_by_id.get(doc_id)
                if existing_extra is None:
                    new_doc = NormaConcessionariaDocumento(
                        id=doc_id,
                        tenant_id=None,
                        concessionaria_id=None if is_nacional else slug,
                        categoria=primary_cat,
                        titulo=titulo,
                        codigo_norma=codigo_norma,
                        revisao=revisao,
                        data_publicacao=data_pub,
                        formato=formato,
                        url_oficial=url_orig or None,
                        storage_key=storage_key,
                        original_filename=nome_arquivo,
                        content_type=content_type,
                        file_size=len(raw_bytes),
                        resumo_exigencias=resumo_txt,
                        status_verificacao=target_status,
                        ultima_verificacao_em=now,
                        observacao_verificacao=vault_tag,
                    )
                    db.add(new_doc)
                    docs_by_id[doc_id] = new_doc
                    created_db_rows += 1
                else:
                    existing_extra.categoria = primary_cat
                    existing_extra.titulo = titulo
                    existing_extra.codigo_norma = codigo_norma
                    existing_extra.revisao = revisao
                    existing_extra.data_publicacao = data_pub
                    existing_extra.resumo_exigencias = resumo_txt
                    existing_extra.storage_key = storage_key
                    existing_extra.original_filename = nome_arquivo
                    existing_extra.content_type = content_type
                    existing_extra.file_size = len(raw_bytes)
                    existing_extra.formato = formato
                    existing_extra.status_verificacao = target_status
                    existing_extra.ultima_verificacao_em = now
                    existing_extra.observacao_verificacao = vault_tag
                    updated_db_rows += 1

        db.commit()
    finally:
        db.close()

    return {
        "arquivos_gravados_no_cofre": stored_files_count,
        "concessionarias_publicadas": len(concs_published),
        "registros_biblioteca_atualizados": updated_db_rows,
        "registros_biblioteca_complementares_criados": created_db_rows,
        "total_cards_com_arquivo_local": updated_db_rows + created_db_rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Baixa e valida localmente PDFs/modelos públicos das 66 concessionárias do AutoSolar IA."
    )
    parser.add_argument(
        "--apenas-escanear",
        action="store_true",
        help="Não realiza downloads HTTP; apenas reescaneia e valida storage/normas_brutas/ e atualiza o manifesto.",
    )
    parser.add_argument(
        "--forcar",
        action="store_true",
        help="Força o re-download de arquivos já existentes no disco.",
    )
    parser.add_argument(
        "--publicar-biblioteca",
        action="store_true",
        help="Publica os arquivos válidos no cofre privado (`global/normas/`) e vincula na Biblioteca Técnica.",
    )
    parser.add_argument("--lote-1", action="store_true",
                        help="Consulta também os portais do lote 1 e limita a fila manual ao lote.")
    args = parser.parse_args()
    resumo = run(
        apenas_escanear=args.apenas_escanear,
        forcar=args.forcar,
        lote_1=args.lote_1,
        publicar_biblioteca=args.publicar_biblioteca,
    )
    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
