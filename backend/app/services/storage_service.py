from __future__ import annotations

import base64
import io
import mimetypes
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

import boto3
import httpx
import jwt
from fastapi import HTTPException, UploadFile
from PIL import Image

from app.core.config import settings
from app.core.security_crypto import get_fernet

FILE_PREFIX = b"autosolar:fernet:v1:"


def _open_file(data: bytes) -> bytes:
    if data.startswith(FILE_PREFIX):
        return get_fernet().decrypt(data[len(FILE_PREFIX):])
    return data  # Objetos anteriores à criptografia de arquivos.


MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB

ALLOWED_EXTENSIONS_BY_CATEGORY: dict[str, set[str]] = {
    "logo": {".png", ".jpg", ".jpeg", ".webp", ".svg"},
    "signature": {".png"},
    "invoice": {".pdf", ".jpg", ".jpeg", ".png"},
    "complementary": {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".doc", ".docx"},
    "entrance_photo": {".jpg", ".jpeg", ".png", ".webp"},
    "breaker_photo": {".jpg", ".jpeg", ".png", ".webp"},
    "equipment_datasheet": {".pdf"},
    "equipment_inmetro": {".pdf"},
    "procuracao_assinada": {".pdf", ".jpg", ".jpeg", ".png", ".webp"},
    "art_assinada": {".pdf", ".jpg", ".jpeg", ".png", ".webp"},
    "identificacao_titular": {".pdf", ".jpg", ".jpeg", ".png", ".webp"},
    "vista_frontal_padrao": {".pdf", ".jpg", ".jpeg", ".png", ".webp"},
    "planta_situacao": {".pdf", ".jpg", ".jpeg", ".png", ".webp"},
}


def build_tenant_storage_key(
    *,
    integrador_id: str,
    tipo_documento: str,
    stored_filename: str,
    projeto_id: str | None = None,
) -> str:
    """
    Padroniza o caminho no bucket privado:
      - Arquivos de projeto: tenants/{integrador_id}/projetos/{projeto_id}/{tipo_documento}/{arquivo}
      - Arquivos de perfil:  tenants/{integrador_id}/perfil/{tipo_documento}/{arquivo}
    """
    safe_tenant = Path(integrador_id).name
    safe_tipo = Path(tipo_documento).name
    safe_file = Path(stored_filename).name
    if projeto_id is not None:
        safe_proj = Path(projeto_id).name
        return f"tenants/{safe_tenant}/projetos/{safe_proj}/{safe_tipo}/{safe_file}"
    return f"tenants/{safe_tenant}/perfil/{safe_tipo}/{safe_file}"


def extract_storage_key_from_ref(ref: str | None) -> str | None:
    """Extrai a chave privada `tenants/...` ou `global/normas/...` a partir de uma referência de URL ou chave direta."""
    if not ref:
        return None
    if ref.startswith("tenants/") or ref.startswith("global/normas/"):
        return ref
    if "/storage/asset" in ref and "key=" in ref:
        parsed = urlparse(ref)
        keys = parse_qs(parsed.query).get("key")
        if keys and (keys[0].startswith("tenants/") or keys[0].startswith("global/normas/")):
            return keys[0]
    return None


def _get_s3_client():
    kwargs: dict[str, Any] = {
        "aws_access_key_id": settings.s3_access_key_id,
        "aws_secret_access_key": settings.s3_secret_access_key,
        "region_name": settings.s3_region or "sa-east-1",
    }
    if settings.s3_endpoint_url:
        kwargs["endpoint_url"] = settings.s3_endpoint_url
    return boto3.client("s3", **kwargs)


def _resolve_local_private_path(storage_key: str) -> Path:
    base = settings.private_storage_path.resolve()
    target = (base / storage_key).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Caminho de arquivo inválido.") from exc
    return target


def _supabase_encoded_key(storage_key: str) -> str:
    return quote(storage_key.lstrip("/"), safe="/")


def _supabase_request(
    method: str,
    url: str,
    *,
    extra_headers: dict[str, str] | None = None,
    timeout: float = 30.0,
    **kwargs: Any,
) -> httpx.Response:
    """
    Executa chamada autenticada ao Supabase Storage compatível tanto com chaves legadas
    `service_role` (JWT `eyJ...`) quanto com as novas Secret API Keys (`sb_secret_...`,
    que exigem envio apenas no header `apikey`, sem `Authorization: Bearer`).
    """
    key = (settings.supabase_service_role_key or "").strip()
    base_extra = dict(extra_headers or {})
    if key.startswith("sb_secret_"):
        header_variants = [
            {"apikey": key, **base_extra},
        ]
    else:
        header_variants = [
            {"Authorization": f"Bearer {key}", "apikey": key, **base_extra},
            {"apikey": key, **base_extra},
        ]

    last_resp: httpx.Response | None = None
    for hdrs in header_variants:
        resp = httpx.request(method, url, headers=hdrs, timeout=timeout, **kwargs)
        last_resp = resp
        if resp.status_code not in (400, 401):
            return resp
    assert last_resp is not None
    return last_resp


def ensure_supabase_storage_bucket(
    *,
    bucket_name: str | None = None,
    file_size_limit: int = 52_428_800,
) -> dict[str, Any]:
    """
    Garante que o bucket privado no Supabase Storage exista (cria com `public=False` caso ainda não exista).
    """
    base = settings.supabase_base_url
    if not base or not settings.supabase_service_role_key:
        raise RuntimeError("SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY são obrigatórios.")

    target_bucket = bucket_name or settings.supabase_storage_bucket

    get_resp = _supabase_request(
        "GET",
        f"{base}/storage/v1/bucket/{quote(target_bucket, safe='')}",
        extra_headers={"Content-Type": "application/json"},
        timeout=20.0,
    )
    if get_resp.status_code == 200:
        data = get_resp.json()
        return {"bucket": target_bucket, "created": False, "public": bool(data.get("public", False))}

    create_resp = _supabase_request(
        "POST",
        f"{base}/storage/v1/bucket",
        extra_headers={"Content-Type": "application/json"},
        json={
            "id": target_bucket,
            "name": target_bucket,
            "public": False,
            "file_size_limit": file_size_limit,
        },
        timeout=20.0,
    )
    if create_resp.status_code in (200, 201):
        return {"bucket": target_bucket, "created": True, "public": False}

    # Concorrência/bucket já existente em algumas versões do Supabase retorna 400/409
    if create_resp.status_code == 409 or "already exists" in create_resp.text.lower():
        return {"bucket": target_bucket, "created": False, "public": False}

    raise RuntimeError(
        f"Falha ao criar/verificar bucket privado '{target_bucket}' no Supabase Storage "
        f"(HTTP {create_resp.status_code})."
    )


def put_private_bytes(
    *,
    storage_key: str,
    raw_bytes: bytes,
    content_type: str = "application/octet-stream",
) -> str:
    """Armazena bytes em bucket 100% privado (local_private gratuito, S3/Cloudflare R2 ou Supabase Storage)."""
    backend = settings.storage_backend
    if storage_key.startswith("tenants/"):
        raw_bytes = FILE_PREFIX + get_fernet().encrypt(raw_bytes)
        content_type = "application/octet-stream"

    if backend == "s3" and settings.s3_bucket_name and settings.s3_access_key_id:
        client = _get_s3_client()
        put_kwargs: dict[str, Any] = {
            "Bucket": settings.s3_bucket_name,
            "Key": storage_key,
            "Body": raw_bytes,
            "ContentType": content_type,
        }
        # AES-256 server-side encryption para AWS S3 padrão
        if not settings.s3_endpoint_url:
            put_kwargs["ServerSideEncryption"] = "AES256"
        client.put_object(**put_kwargs)
        return "s3"

    supa_base = settings.supabase_base_url
    if backend == "supabase":
        if not supa_base or not settings.supabase_service_role_key or not settings.supabase_storage_bucket:
            raise HTTPException(503, "O armazenamento privado não está configurado.")
        url = (
            f"{supa_base}/storage/v1/object/"
            f"{settings.supabase_storage_bucket}/{_supabase_encoded_key(storage_key)}"
        )
        resp = _supabase_request(
            "POST",
            url,
            content=raw_bytes,
            extra_headers={"Content-Type": content_type, "x-upsert": "true"},
            timeout=90.0,
        )
        if resp.status_code not in (200, 201):
            raise HTTPException(
                status_code=502,
                detail=f"Falha ao gravar arquivo no Supabase Storage privado (HTTP {resp.status_code}).",
            )
        return "supabase"

    # Modo gratuito padrão: cofre privado fora de diretórios públicos
    target = _resolve_local_private_path(storage_key)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw_bytes)
    return "local_private"


def _download_supabase_object(key: str) -> httpx.Response:
    base = settings.supabase_base_url
    bucket = settings.supabase_storage_bucket
    if not base or not settings.supabase_service_role_key or not bucket:
        raise HTTPException(503, "O armazenamento privado não está configurado.")
    url = f"{base}/storage/v1/object/authenticated/{quote(bucket, safe='')}/{_supabase_encoded_key(key)}"
    try:
        return _supabase_request("GET", url, timeout=60.0)
    except httpx.TimeoutException:
        raise HTTPException(504, "O armazenamento demorou a responder. Tente novamente.") from None
    except httpx.RequestError:
        raise HTTPException(503, "Não foi possível conectar ao armazenamento privado.") from None


def read_norma_file_bytes(storage_key: str, *, tenant_id: str | None) -> bytes | None:
    """Lê somente a chave da norma autorizada. Anexos privados nunca mudam de provedor."""
    key = extract_storage_key_from_ref(storage_key)
    prefix = "global/normas/" if tenant_id is None else f"tenants/{tenant_id}/normas/"
    if (
        not key or not key.startswith(prefix) or "\\" in key
        or any(part in ("", ".", "..") for part in key.split("/"))
    ):
        raise HTTPException(403, "Referência de arquivo incompatível com esta norma.")

    if settings.storage_backend != "supabase":
        data = read_private_file_bytes(key)
        # Instalações antigas do Render usavam disco efêmero para um catálogo global
        # importado no Supabase. Preservar arquivos locais e o provedor de cada integradora.
        if data is not None or tenant_id is not None or settings.storage_backend != "local_private":
            return data
        if not (settings.supabase_base_url and settings.supabase_service_role_key):
            return data

    response = _download_supabase_object(key)
    if response.status_code == 200:
        return _open_file(response.content)
    # Algumas versões do Storage respondem 400 com código lógico 404.
    if response.status_code in (400, 404):
        try:
            error = response.json()
        except ValueError:
            error = {}
        if not isinstance(error, dict):
            error = {}
        code = error.get("code") or error.get("error")
        if code in ("NoSuchBucket", "Bucket not found"):
            raise HTTPException(503, "O cofre de documentos não está configurado corretamente.")
        if response.status_code == 404 or code in ("NoSuchKey", "Object not found", "not_found") or (
            str(error.get("statusCode")) == "404" and error.get("message") == "Object not found"
        ):
            return None
    if response.status_code in (401, 403):
        raise HTTPException(503, "O cofre recusou o acesso do servidor. Avise o administrador.")
    raise HTTPException(503, "Não foi possível consultar o cofre de documentos. Tente novamente.")


def read_private_file_bytes(storage_key_or_ref: str | None) -> bytes | None:
    """Lê bytes de um arquivo privado (ou referência legada /uploads/) apenas para uso interno autorizado."""
    if not storage_key_or_ref:
        return None

    key = extract_storage_key_from_ref(storage_key_or_ref)
    if key:
        backend = settings.storage_backend
        if backend == "s3" and settings.s3_bucket_name and settings.s3_access_key_id:
            try:
                client = _get_s3_client()
                obj = client.get_object(Bucket=settings.s3_bucket_name, Key=key)
                raw = obj["Body"].read()
            except Exception:
                return None
            return _open_file(raw)

        if backend == "supabase":
            resp = _download_supabase_object(key)
            return _open_file(resp.content) if resp.status_code == 200 else None

        target = _resolve_local_private_path(key)
        return _open_file(target.read_bytes()) if target.is_file() else None

    # Compatibilidade graciosa com arquivos legados em /uploads/...
    if storage_key_or_ref.startswith("/uploads/"):
        rel = storage_key_or_ref.removeprefix("/uploads/")
        legacy = (settings.upload_path / rel).resolve()
        try:
            legacy.relative_to(settings.upload_path.resolve())
        except ValueError:
            return None
        return legacy.read_bytes() if legacy.is_file() else None

    return None


def delete_private_file(storage_key_or_ref: str | None, *, missing_ok: bool = False) -> bool:
    """Exclui permanentemente um arquivo do bucket privado (usado no Direito ao Esquecimento LGPD)."""
    if not storage_key_or_ref:
        return False

    key = extract_storage_key_from_ref(storage_key_or_ref)
    if key:
        backend = settings.storage_backend
        if backend == "s3" and settings.s3_bucket_name and settings.s3_access_key_id:
            try:
                _get_s3_client().delete_object(Bucket=settings.s3_bucket_name, Key=key)
                return True
            except Exception:
                return False

        supa_base = settings.supabase_base_url
        if backend == "supabase" and supa_base and settings.supabase_service_role_key:
            url = (
                f"{supa_base}/storage/v1/object/"
                f"{settings.supabase_storage_bucket}/{_supabase_encoded_key(key)}"
            )
            resp = _supabase_request("DELETE", url, timeout=20.0)
            return resp.status_code in (200, 204)

        if backend in ("s3", "supabase"):
            return False  # Sem configuração remota, não confirme uma exclusão local.
        target = _resolve_local_private_path(key)
        if target.is_file():
            target.unlink()
            return True
        return missing_ok and not target.exists()

    if storage_key_or_ref.startswith("/uploads/"):
        rel = storage_key_or_ref.removeprefix("/uploads/")
        legacy = (settings.upload_path / rel).resolve()
        try:
            legacy.relative_to(settings.upload_path.resolve())
        except ValueError:
            return False
        if legacy.is_file():
            legacy.unlink()
            return True
        return missing_ok and not legacy.exists()

    return False


def promote_draft_storage_key(
    *,
    current_key: str,
    integrador_id: str,
    projeto_id: str,
    tipo_documento: str,
    stored_filename: str,
    content_type: str = "application/octet-stream",
) -> str:
    """
    Promove um anexo enviado no Wizard (tenants/{tid}/projetos/rascunho/...) para o caminho
    definitivo tenants/{tid}/projetos/{projeto_id}/{tipo_documento}/{arquivo}.
    """
    target_key = build_tenant_storage_key(
        integrador_id=integrador_id,
        projeto_id=projeto_id,
        tipo_documento=tipo_documento,
        stored_filename=stored_filename,
    )
    if not current_key or current_key == target_key:
        return target_key

    # Garante que o rascunho pertence ao mesmo integrador antes de mover
    if current_key.startswith("tenants/") and not current_key.startswith(f"tenants/{integrador_id}/"):
        raise HTTPException(
            status_code=403,
            detail="Acesso negado: anexo de rascunho pertence a outro integrador.",
        )

    raw = read_private_file_bytes(current_key)
    if raw is not None:
        put_private_bytes(storage_key=target_key, raw_bytes=raw, content_type=content_type)
        delete_private_file(current_key)
    return target_key


def generate_signed_download_url(
    *,
    storage_key: str,
    integrador_id: str,
    original_filename: str,
    content_type: str = "application/octet-stream",
    expires_in_seconds: int | None = None,
) -> tuple[str, int, datetime]:
    """
    Gera uma Signed URL temporária (padrão: 10 minutos / 600s) para download seguro
    a partir do bucket privado (S3/R2, Supabase Storage ou Cofre Privado Local HMAC).
    """
    ttl = expires_in_seconds or settings.signed_url_ttl_seconds
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)
    # Todos os provedores entregam anexos pelo backend para decifrar o conteúdo.
    token = jwt.encode(
        {
            "type": "signed_download",
            "key": storage_key,
            "integrador_id": integrador_id,
            "filename": get_fernet().encrypt(original_filename.encode()).decode(),
            "encrypted_filename": True,
            "content_type": content_type,
            "exp": int(expires_at.timestamp()),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    return f"/api/v1/storage/signed?token={quote(token, safe='')}", ttl, expires_at


def verify_signed_download_token(token: str) -> dict[str, str]:
    """Valida a assinatura HMAC e expiração de uma Signed URL do cofre privado local."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
        if payload.get("type") != "signed_download" or not payload.get("key"):
            raise HTTPException(status_code=403, detail="URL assinada inválida.")
        filename = str(payload.get("filename") or "documento")
        if payload.get("encrypted_filename"):
            filename = get_fernet().decrypt(filename.encode()).decode()
        return {
            "key": str(payload["key"]),
            "integrador_id": str(payload.get("integrador_id") or ""),
            "filename": filename,
            "content_type": str(payload.get("content_type") or "application/octet-stream"),
        }
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=403,
            detail="URL assinada expirada (validade de 10 minutos). Solicite um novo link.",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=403, detail="Assinatura da URL inválida.") from exc


def load_private_asset_as_data_uri(file_ref: str | None) -> str | None:
    """Converte uma imagem armazenada no cofre privado em Data URI base64 para embutir em PDFs."""
    raw = read_private_file_bytes(file_ref)
    if not raw:
        return None
    key = extract_storage_key_from_ref(file_ref) or (file_ref or "")
    mime, _ = mimetypes.guess_type(key)
    mime = mime or "image/png"
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


async def save_uploaded_file(
    upload: UploadFile,
    category: str,
    *,
    integrador_id: str,
    projeto_id: str | None = None,
) -> dict[str, Any]:
    """
    Valida e grava um upload no bucket privado isolado por tenant:
      tenants/{integrador_id}/projetos/{projeto_id}/{tipo_documento}/{arquivo}
    """
    original_name = Path(upload.filename or "arquivo").name
    ext = Path(original_name).suffix.lower()

    allowed_exts = ALLOWED_EXTENSIONS_BY_CATEGORY.get(category)
    if allowed_exts and ext not in allowed_exts:
        allowed_str = ", ".join(sorted(allowed_exts))
        raise HTTPException(
            status_code=400,
            detail=f"Formato inválido ({ext or 'sem extensão'}). Formatos aceitos: {allowed_str}.",
        )

    raw_bytes = await upload.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="O arquivo enviado está vazio.")
    if len(raw_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="O arquivo excede o limite máximo de 15 MB.")

    has_transparency: bool | None = None
    warning: str | None = None

    if category == "signature":
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                if img.format != "PNG":
                    raise HTTPException(
                        status_code=400,
                        detail="A assinatura digitalizada deve ser uma imagem PNG válida.",
                    )
                if img.mode in ("RGBA", "LA") or "transparency" in img.info:
                    rgba = img.convert("RGBA")
                    alpha_min, _ = rgba.getchannel("A").getextrema()
                    has_transparency = alpha_min < 255
                    if not has_transparency:
                        warning = (
                            "O PNG enviado possui fundo opaco. Recomendamos PNG com fundo transparente "
                            "para sobreposição limpa nos documentos técnicos."
                        )
                else:
                    has_transparency = False
                    warning = (
                        "O PNG enviado não possui canal de transparência (alpha). "
                        "Recomendamos utilizar uma assinatura com fundo transparente."
                    )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Não foi possível ler a imagem PNG enviada.") from exc

    stored_name = f"{uuid.uuid4().hex}{ext}"
    storage_key = build_tenant_storage_key(
        integrador_id=integrador_id,
        projeto_id=projeto_id,
        tipo_documento=category,
        stored_filename=stored_name,
    )
    content_type = upload.content_type or mimetypes.guess_type(original_name)[0] or "application/octet-stream"
    provider = put_private_bytes(
        storage_key=storage_key,
        raw_bytes=raw_bytes,
        content_type=content_type,
    )

    # URL autenticada interna para preview de assets (nunca bucket público!)
    asset_preview_url = f"/api/v1/storage/asset?key={quote(storage_key, safe='')}"

    return {
        "category": category,
        "original_filename": original_name,
        "stored_filename": stored_name,
        "content_type": content_type,
        "file_size": len(raw_bytes),
        "storage_provider": provider,
        "storage_key": storage_key,
        "file_url": asset_preview_url,
        "has_transparency": has_transparency,
        "warning": warning,
        "raw_bytes": raw_bytes,
    }


NORMA_MAX_FILE_SIZE_BYTES = 30 * 1024 * 1024  # 30 MB

NORMA_ALLOWED_EXTENSIONS: dict[str, tuple[str, set[str]]] = {
    ".pdf": ("PDF", {"application/pdf"}),
    ".docx": (
        "DOCX",
        {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/zip",
            "application/octet-stream",
        },
    ),
    ".doc": (
        "DOC",
        {
            "application/msword",
            "application/octet-stream",
        },
    ),
    ".odt": (
        "ODT",
        {
            "application/vnd.oasis.opendocument.text",
            "application/zip",
            "application/octet-stream",
        },
    ),
    ".xlsx": (
        "XLSX",
        {
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/zip",
            "application/octet-stream",
        },
    ),
    ".xlsm": (
        "XLSM",
        {
            "application/vnd.ms-excel.sheet.macroenabled.12",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/zip",
            "application/octet-stream",
        },
    ),
    ".xls": (
        "XLS",
        {
            "application/vnd.ms-excel",
            "application/octet-stream",
        },
    ),
    ".dwg": (
        "DWG/DXF",
        {
            "application/acad",
            "image/vnd.dwg",
            "application/dwg",
            "application/x-dwg",
            "application/octet-stream",
        },
    ),
    ".dxf": (
        "DWG/DXF",
        {
            "application/dxf",
            "image/vnd.dxf",
            "text/plain",
            "application/octet-stream",
        },
    ),
    ".zip": (
        "ZIP",
        {
            "application/zip",
            "application/x-zip-compressed",
            "application/octet-stream",
        },
    ),
}


def _sanitize_slug(raw: str) -> str:
    cleaned = "".join(ch if (ch.isalnum() or ch in ("-", "_")) else "-" for ch in raw.strip().lower())
    cleaned = "-".join(part for part in cleaned.split("-") if part)
    return cleaned[:64] or "nacional"


def build_norma_storage_key(
    *,
    scope: str,
    tenant_id: str | None,
    concessionaria_slug: str,
    stored_filename: str,
) -> str:
    """
    Particiona uploads normativos por escopo com proteção estrita contra path traversal:
      - Global:  global/normas/{slug}/{uuid}.{ext}
      - Privado: tenants/{tenant_id}/normas/{slug}/{uuid}.{ext}
    """
    safe_slug = _sanitize_slug(concessionaria_slug)
    safe_file = Path(stored_filename).name
    if ".." in safe_file or "/" in safe_file or "\\" in safe_file:
        raise HTTPException(status_code=400, detail="Nome de arquivo inválido.")
    if scope == "global":
        return f"global/normas/{safe_slug}/{safe_file}"
    if not tenant_id:
        raise HTTPException(status_code=403, detail="Tenant obrigatório para upload privado.")
    safe_tenant = Path(tenant_id).name
    return f"tenants/{safe_tenant}/normas/{safe_slug}/{safe_file}"


def _validate_norma_magic_bytes(ext: str, raw_bytes: bytes) -> None:
    """Valida a assinatura binária (magic bytes) real do arquivo para evitar spoofing de extensão."""
    head = raw_bytes[:16]
    if ext == ".pdf":
        if not head.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: o conteúdo não corresponde a um documento PDF válido (%PDF).",
            )
    elif ext in {".docx", ".odt", ".xlsx", ".xlsm", ".zip"}:
        if not head.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
            raise HTTPException(
                status_code=400,
                detail=f"Arquivo inválido: o conteúdo não possui assinatura estrutural válida para {ext.upper()}.",
            )
    elif ext in {".doc", ".xls"}:
        if not head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
            raise HTTPException(
                status_code=400,
                detail=f"Arquivo inválido: o conteúdo não possui assinatura OLE2 válida para {ext.upper()}.",
            )
    elif ext == ".dwg":
        if not head.startswith(b"AC10"):
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: cabeçalho AutoCAD DWG (AC10xx) não reconhecido.",
            )
    elif ext == ".dxf":
        sample = raw_bytes[:512].decode("latin-1", errors="ignore").upper()
        if "SECTION" not in sample and "EOF" not in sample and "ENTITIES" not in sample and "HEADER" not in sample:
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: estrutura textual CAD DXF (SECTION/HEADER/ENTITIES) não reconhecida.",
            )


async def save_norma_uploaded_file(
    upload: UploadFile,
    *,
    scope: str,
    tenant_id: str | None,
    concessionaria_slug: str,
) -> dict[str, Any]:
    """Valida extensão, MIME real, magic bytes e tamanho (<= 30 MB) e grava no cofre privado particionado."""
    original_name = Path(upload.filename or "documento").name
    ext = Path(original_name).suffix.lower()

    if ext not in NORMA_ALLOWED_EXTENSIONS:
        allowed_str = ", ".join(sorted(NORMA_ALLOWED_EXTENSIONS.keys()))
        raise HTTPException(
            status_code=400,
            detail=f"Extensão não permitida ({ext or 'sem extensão'}). Aceitos: {allowed_str}.",
        )

    formato_label, allowed_mimes = NORMA_ALLOWED_EXTENSIONS[ext]
    declared_mime = (upload.content_type or "").split(";")[0].strip().lower()
    if declared_mime and declared_mime not in allowed_mimes and declared_mime != "application/octet-stream":
        raise HTTPException(
            status_code=400,
            detail=f"MIME type incompatível ({declared_mime}) para a extensão {ext}.",
        )

    raw_bytes = await upload.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="O arquivo enviado está vazio.")
    if len(raw_bytes) > NORMA_MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail="O arquivo excede o limite máximo de 30 MB para normas e modelos.",
        )

    _validate_norma_magic_bytes(ext, raw_bytes)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    storage_key = build_norma_storage_key(
        scope=scope,
        tenant_id=tenant_id,
        concessionaria_slug=concessionaria_slug,
        stored_filename=stored_name,
    )
    resolved_mime = (
        declared_mime
        if declared_mime and declared_mime != "application/octet-stream"
        else (mimetypes.guess_type(original_name)[0] or "application/octet-stream")
    )
    if ext == ".pdf":
        resolved_mime = "application/pdf"

    provider = put_private_bytes(
        storage_key=storage_key,
        raw_bytes=raw_bytes,
        content_type=resolved_mime,
    )

    return {
        "original_filename": original_name,
        "stored_filename": stored_name,
        "formato": formato_label,
        "content_type": resolved_mime,
        "file_size": len(raw_bytes),
        "storage_provider": provider,
        "storage_key": storage_key,
    }
