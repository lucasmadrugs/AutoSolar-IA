"""Evidência privada do conselho. O texto auxilia a revisão humana, sem consulta externa."""

from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal
from typing import get_args

from fastapi import HTTPException

from app.core.resource_guards import guarded_operation
from app.schemas.art import Attestation
from app.services.concessionarias_rules import get_concessionaria_rule
from app.services.invoice_pipeline import execute, layout, supervised
from app.services.storage_service import read_private_file_bytes

KIND = "art_assinada"
LABELS = {
    "document_type": "Documento",
    "protocol_number": "Número",
    "validation_code": "Código de validação",
    "client_name": "Contratante",
    "client_document": "CPF/CNPJ",
    "uc_number": "UC",
    "installation_address": "Endereço da obra",
    "city": "Cidade",
    "engineer_name": "Responsável técnico",
    "registration_number": "Registro",
    "system_power_kwp": "Gerador (kWp)",
    "inverter_power_kw": "Inversor (kW)",
    "module_model": "Modelo do módulo",
    "module_count": "Módulos",
    "inverter_model": "Modelo do inversor",
    "inverter_quantity": "Inversores",
}
ALIASES = {
    "protocol_number": r"(?:numero|n[º°o.]*) (?:da |do )?(?:art|trt)|art|trt",
    "validation_code": r"(?:codigo|chave) de (?:validacao|autenticidade)",
    "client_name": r"(?:nome do )?(?:titular|contratante|proprietario)",
    "client_document": r"(?:cpf|cnpj|cpf/cnpj)(?: do contratante)?",
    "uc_number": r"uc|unidade consumidora",
    "installation_address": r"endereco (?:da |de )?(?:obra|instalacao|servico)|local da obra",
    "city": r"(?:cidade|municipio)(?: da obra)?",
    "engineer_name": r"(?:nome do )?(?:responsavel tecnico|rt|profissional)",
    "registration_number": r"registro(?: profissional| crea| cft| crt)?|crea|crt|cft",
    "system_power_kwp": r"potencia (?:instalada|do gerador|cc)(?: \(kwp\))?",
    "inverter_power_kw": r"potencia (?:do inversor|ca)(?: \(kw\))?",
    "module_model": r"modelo (?:do modulo|dos modulos)|modulo",
    "module_count": r"(?:quantidade|numero) de modulos",
    "inverter_model": r"modelo (?:do inversor|dos inversores)|inversor",
    "inverter_quantity": r"(?:quantidade|numero) de inversores",
}


def fold(value):
    text = unicodedata.normalize("NFKD", str(value).lower())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def normalized(key, value):
    text = fold(value)
    if key in ("system_power_kwp", "inverter_power_kw"):
        unit = "kwp" if key == "system_power_kwp" else "kw"
        match = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(?:" + unit + r")?", text)
        if not match:
            return None
        return Decimal(match[1].replace(",", "."))
    if key in ("client_document", "uc_number", "registration_number"):
        if "*" in text or not re.search(r"\d", text):
            return None
        if key == "registration_number":
            text = re.sub(r"^(crea|cft|crt)[ /-]*", "", text)
        return re.sub(r"[^a-z0-9]", "", text)
    if key in ("installation_address", "client_name"):
        return " ".join(re.findall(r"[a-z0-9]+", text))
    return text


def parse_fields(text):
    plain = fold(text)
    if re.search(
        r"(?:espelho|rascunho|dados para emissao).{0,90}autosolar|autosolar.{0,90}(?:espelho|rascunho|dados para emissao)|nao e (?:uma )?(?:art|trt)\b",
        plain,
    ):
        raise HTTPException(
            422,
            "Anexe o documento emitido no conselho, sem rascunhos ou espelhos.",
            headers={"X-Art-Error": "art_pdf_mirror"},
        )
    types = set(re.findall(r"\b(art|trt)\b", plain))
    primary = set(re.findall(r"\b(?:numero da |n[o°] da )(art|trt)\b", plain))
    if "anotacao de responsabilidade tecnica" in plain:
        primary.add("art")
    if "termo de responsabilidade tecnica" in plain:
        primary.add("trt")
    types = primary or types
    if text.strip() and (not types or not re.search(r"\b(crea|cft|crt)\b|responsabilidade tecnica", plain)):
        raise HTTPException(
            422,
            "O PDF não foi reconhecido como ART ou TRT. Confira o arquivo emitido no conselho.",
            headers={"X-Art-Error": "art_pdf_unrecognized"},
        )
    result = {"document_type": [next(iter(types)).upper()]} if len(types) == 1 else {}
    for line in text.splitlines():
        label, sep, value = line.partition(":")
        if not sep or not value.strip():
            continue
        for key, pattern in ALIASES.items():
            if re.fullmatch(pattern, fold(label)):
                values = result.setdefault(key, [])
                candidate = value.strip()[:300]
                if candidate not in values and len(values) < 2:
                    values.append(candidate)
                break
    return result


def checked_result(result):
    error = result.get("error")
    if error:
        # Allowlist: reason do worker é preservado só se conhecido/sanitizado;
        # qualquer outro valor interno vira "invalid" sem vazar para o cliente.
        reason = {
            "ocr_timeout": "timeout",
            "memory_limit": "memory_limit",
            "ocr_unavailable": "unavailable",
        }.get(error, error)
        if reason in ("pdf_active", "pdf_encrypted"):
            message = ("PDF com ação ou conteúdo incorporado não permitido." if reason == "pdf_active"
                       else "O PDF está protegido por senha ou criptografia.")
            raise HTTPException(422, message, headers={"X-Art-Error": "art_" + reason, "X-Upload-Error": reason})
        if reason not in {
            "images",
            "pages",
            "decoded_limit",
            "dimensions",
            "complexity",
            "empty",
            "timeout",
            "memory_limit",
            "unavailable",
        }:
            reason = "invalid"
        message = {
            "pages": "O PDF deve ter de 1 a 15 páginas.",
            "images": "O PDF tem mais de 64 imagens. Envie uma versão simplificada.",
            "decoded_limit": "As imagens excedem o limite de leitura. Reduza a resolução do PDF.",
            "dimensions": "As dimensões das páginas do PDF excedem o limite de leitura. Envie uma versão simplificada.",
            "complexity": "O PDF é complexo demais para leitura segura. Envie uma versão simplificada.",
            "empty": "PDF vazio. Anexe o documento emitido no conselho.",
            "timeout": "A leitura demorou demais. Confira o arquivo ou envie uma versão menor.",
            "memory_limit": "O PDF excedeu o limite de leitura. Envie uma versão menor ou simplificada.",
            "unavailable": "A leitura do PDF está indisponível no momento. Tente novamente em alguns minutos; se persistir, envie uma versão menor ou simplificada.",
        }.get(reason, "Não foi possível abrir o PDF com segurança. Confira o documento emitido no conselho.")
        raise HTTPException(422, message, headers={"X-Art-Error": "art_pdf_" + reason})
    return result


async def inspect_passive_pdf(raw, tenant):
    with guarded_operation("invoice_native", tenant=tenant, timeout=0):
        return checked_result(await supervised(raw, "art", 0, time.monotonic() + 10))


async def inspect_pdf(raw, tenant):
    pages = (await inspect_passive_pdf(raw, tenant))["pages"]
    return parse_fields("\n".join(layout(boxes) for boxes in pages)), len(pages)


def inspect_stored(raw, tenant):
    with guarded_operation("invoice_native", tenant=tenant, timeout=0):
        return checked_result(execute(raw, "art", 0, time.monotonic() + 10))


def insert_reading_copy(assembled, raw, position, tenant):
    with guarded_operation("invoice_native", tenant=tenant, timeout=0):
        payload = len(raw).to_bytes(4, "big") + raw + assembled
        result = checked_result(execute(payload, "art_insert", position, time.monotonic() + 10))
        return result["pdf"]


def attachment(project):
    gf = (getattr(project, "homologation_config", None) or {}).get("guided_flow") or {}
    return (gf.get("uploads") or {}).get(KIND) or {}


_cache = ContextVar("art_verified", default=None)


@contextmanager
def reuse_verified_pdf():
    """Só durante a operação síncrona. Nenhum byte é reaproveitado entre requisições."""
    token = _cache.set({})
    try:
        yield
    finally:
        _cache.reset(token)


def has_verified_metadata(project, meta=None):
    """Confirma integridade estrutural de metadados/hash sem ler os bytes do arquivo."""
    meta = attachment(project) if meta is None else meta
    if not isinstance(meta, dict):
        return False
    key = meta.get("storage_key", "")
    prefix = f"tenants/{project.integrador_id}/projetos/{project.id}/{KIND}/"
    digest = meta.get("sha256")
    size = meta.get("file_size")
    return bool(
        isinstance(key, str)
        and re.fullmatch(re.escape(prefix) + r"[a-f0-9]{32}\.pdf", key)
        and isinstance(digest, str)
        and re.fullmatch(r"[a-f0-9]{64}", digest)
        and isinstance(size, int)
        and size > 0
    )


def verified_bytes(project):
    meta = attachment(project)
    if not has_verified_metadata(project, meta):
        return None
    key = meta.get("storage_key", "")
    cache = _cache.get()
    pair = key, meta["sha256"]
    if cache is not None and pair in cache:
        return cache[pair]
    try:
        raw = read_private_file_bytes(key)
    except (HTTPException, OSError, ValueError):
        return None
    if raw and hashlib.sha256(raw).hexdigest() == meta["sha256"]:
        if cache is not None:
            cache[pair] = raw
        return raw
    return None


def project_fingerprint(draft, eng):
    values = [
        draft.client_site.model_dump(),
        draft.responsible.model_dump(),
        draft.quantification.model_dump(),
        draft.document_type,
        eng.input_fingerprint,
    ]
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def display(key, value):
    text = str(value or "")
    if key == "client_document" and text:
        return "***" + text[-2:]
    if key == "validation_code" and text:
        return "••••"
    return text


def review_attachment(project, draft, eng, *, check_file):
    meta = attachment(project)
    rule = get_concessionaria_rule(project.utility_company, preserve_legacy_key=False)
    required = any(
        r.code == "art_trt" and r.requirement_level == "obrigatorio" for r in rule.delivery_requirements
    )
    project_fp = project_fingerprint(draft, eng)
    # O aceite também identifica os metadados lidos pela aba. A chegada do PDF
    # registra só a versão do projeto, pois a identificação pode vir depois.
    fp = hashlib.sha256(
        json.dumps([project_fp, draft.protocol_number, draft.validation_code]).encode()
    ).hexdigest()
    current = {
        **draft.client_site.model_dump(),
        **draft.responsible.model_dump(),
        **draft.quantification.model_dump(),
        "document_type": draft.document_type,
        "protocol_number": draft.protocol_number,
        "validation_code": draft.validation_code,
    }
    fields = meta.get("fields") or {}
    attestations = list(get_args(Attestation)) if meta and not fields.get("document_type") else []
    rows = []
    for key, label in LABELS.items():
        values = fields.get(key, [])
        expected = current.get(key)
        state = "nao_verificado"
        if values and expected:
            left = normalized(key, expected)
            right = normalized(key, values[0])
            if left and right:
                state = "confere" if left == right and len(values) == 1 else "divergente"
        rows.append(
            dict(
                key=key,
                label=label,
                state=state,
                project=display(key, expected),
                document=" / ".join(display(key, v) for v in values),
            )
        )
    check = (project.art_config or {}).get("review") or {}
    digest = meta.get("sha256")
    changed = check.get("fingerprint") != fp if check else meta.get("fingerprint") != project_fp
    missing = [
        LABELS[k]
        for k in (
            "document_type",
            "client_name",
            "installation_address",
            "engineer_name",
            "registration_number",
            "system_power_kwp",
        )
        if not current[k]
    ]
    if not meta:
        state, message = (
            "ausente",
            "Anexe a ART/TRT emitida no conselho."
            if required
            else "Sem exigência de anexo no checklist atual.",
        )
    elif not digest or not has_verified_metadata(project, meta) or (check_file and verified_bytes(project) is None):
        state, message = "indisponivel", "Arquivo antigo, ausente ou alterado. Anexe novamente o PDF emitido."
    elif any(r["state"] == "divergente" for r in rows):
        state, message = (
            "divergente",
            "Há divergência entre a ART/TRT e o projeto. Corrija a origem ou substitua o PDF.",
        )
    elif missing:
        state, message = (
            "manual",
            "Complete os dados de origem do projeto. Faltam " + ", ".join(missing) + ".",
        )
    elif not (draft.protocol_number or draft.validation_code):
        state, message = "manual", "ART/TRT anexada. Informe o número ou código e confira o PDF manualmente."
    elif (
        check.get("fingerprint") == fp
        and check.get("sha256") == digest
        and check.get("user_id")
        and check.get("at")
        and set(attestations).issubset(check.get("attested_items", []))
    ):
        state, message = (
            "conferido",
            "Conferência manual registrada. Autenticidade e assinatura não verificadas pelo AutoSolar.",
        )
    elif changed:
        state, message = "revisar", "O projeto mudou. Confira a ART/TRT novamente ou substitua o PDF."
    else:
        state, message = "manual", "ART/TRT anexada, conferência manual necessária."
    return {
        **{
            k: meta.get(k)
            for k in ("sha256", "original_filename", "uploaded_at", "uploaded_by", "file_size", "file_url")
        },
        "state": state,
        "message": message,
        "rows": rows,
        "required_attestations": attestations,
        "attested_items": check.get("attested_items", []) if state == "conferido" else [],
        "required": required,
        "fingerprint": fp,
        "project_fingerprint": project_fp,
        "blocked": state != "conferido" and (required or bool(meta)),
        "can_confirm": bool(
            (check_file or has_verified_metadata(project, meta))
            and state in ("manual", "revisar")
            and not missing
            and (draft.protocol_number or draft.validation_code)
        ),
        "reviewed_at": check.get("at") if state == "conferido" else None,
    }


def public_summary(review):
    summary = {
        k: review.get(k)
        for k in ("state", "message", "required", "blocked", "sha256", "file_size", "reviewed_at")
    }
    summary["attested_items"] = review["attested_items"]
    summary["fields"] = {row["key"]: row["state"] for row in review["rows"]}
    return summary
