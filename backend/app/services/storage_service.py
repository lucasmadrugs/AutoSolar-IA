from __future__ import annotations

import base64
import hashlib
import io
import logging
import mimetypes
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

import boto3
import httpx
import jwt
from botocore.exceptions import BotoCoreError, ClientError
from cryptography.fernet import InvalidToken
from fastapi import HTTPException, UploadFile
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.file_security import (
    MAX_PDF_PAGES_NORMA,
    MAX_PDF_PAGES_STANDARD,
    read_upload_limited,
    safe_upload_name,
    upload_error,
    MIME_BY_SUFFIX,
    upload_metadata,
    sniff_safe_inline_mime,
    validate_tenant_storage_key,
    validate_uploaded_file_content,
)
from app.core.security_crypto import get_fernet
from app.services.utility_modules.cpfl_gd import CPFL_UPLOADS

logger = logging.getLogger("autosolar.storage")
FILE_PREFIX = b"autosolar:fernet:v1:"


def _open_file(data: bytes) -> bytes:
    if data.startswith(FILE_PREFIX):
        return get_fernet().decrypt(data[len(FILE_PREFIX):])
    return data  # Objetos anteriores à criptografia de arquivos.


MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB

ALLOWED_EXTENSIONS_BY_CATEGORY: dict[str, set[str]] = {
    "logo": {".png", ".jpg", ".jpeg", ".webp"},
    "signature": {".png"},
    "invoice": {".pdf", ".jpg", ".jpeg", ".png"},
    "complementary": {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".doc", ".docx"},
    "entrance_photo": {".jpg", ".jpeg", ".png", ".webp"},
    "breaker_photo": {".jpg", ".jpeg", ".png", ".webp"},
    "equipment_datasheet": {".pdf"},
    "equipment_inmetro": {".pdf"},
    "procuracao_assinada": {".pdf", ".jpg", ".jpeg", ".png", ".webp"},
    "art_assinada": {".pdf"},
    "ess_ensaio": {".pdf"},
    "ess_certificado": {".pdf"},
    "ess_prancha": {".pdf"},
    "ess_assinatura": {".pdf"},
    "neo_formulario": {".pdf"},
    "neo_memorial": {".pdf"},
    "neo_simplificado": {".pdf"},
    "neo_lista": {".pdf"},
    "neo_contrato": {".pdf"},
    "neo_ficha_modulo": {".pdf"},
    "neo_ficha_inversor": {".pdf"},
    "neo_registro_modulo": {".pdf"},
    "neo_registro_inversor": {".pdf"},

    # Mesma política dos documentos comuns para as finalidades já declaradas.
    **{kind: {".pdf", ".jpg", ".jpeg", ".png", ".webp"} for kind in CPFL_UPLOADS},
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
    if target != base / storage_key:
        raise HTTPException(403, "Caminho de arquivo inválido.")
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


def _object_sizes(prefix: str):
    """Inventário físico inclui rascunhos, órfãos e o custo da criptografia."""
    if settings.storage_backend == "local_private":
        for path in _resolve_local_private_path(prefix).rglob("*"):
            if path.is_file():
                yield path.stat().st_size
        return
    for _, size in remote_inventory(prefix):
        yield size


def remote_inventory(prefix: str):
    """Mesma paginação para o inventário e para a exclusão do cofre remoto."""
    if settings.storage_backend == "s3":
        pages = _get_s3_client().get_paginator("list_objects_v2")
        for page in pages.paginate(Bucket=settings.s3_bucket_name, Prefix=prefix + "/"):
            for entry in page.get("Contents", []):
                yield entry.get("Key"), int(entry["Size"])
        return
    url = f"{settings.supabase_base_url}/storage/v1/object/list/{settings.supabase_storage_bucket}"
    folders = [prefix]
    while folders:
        folder = folders.pop()
        offset = 0
        while True:
            response = _supabase_request("POST", url, json={
                "prefix": folder + "/", "limit": 100, "offset": offset,
                "sortBy": {"column": "name", "order": "asc"},
            }, timeout=10)
            response.raise_for_status()
            entries = response.json()
            if not isinstance(entries, list):
                raise ValueError("Inventário inválido")
            for entry in entries:
                if entry.get("id") is None and entry.get("metadata") is None:
                    name = entry["name"]
                    if not name or name in (".", "..") or "/" in name:
                        raise ValueError("Pasta inválida")
                    folders.append(f"{folder}/{name}")
                else:
                    name = entry.get("name")
                    # Inventário de tamanho pode não trazer a chave. Exclusão exige chave íntegra.
                    key = f"{folder}/{name}" if isinstance(name, str) and name and "/" not in name else None
                    yield key, int(entry["metadata"]["size"])
            if len(entries) < 100:
                break
            offset += len(entries)


def _storage_totals(prefix: str) -> tuple[int, int]:
    count = size = 0
    try:
        for length in _object_sizes(prefix):
            count += 1
            size += length
    except Exception as exc:
        raise upload_error("storage_inventory", "Não foi possível confirmar a cota de armazenamento.", 503) from exc
    return count, size


def tenant_storage_totals(tenant: str) -> tuple[int, int]:
    return _storage_totals(f"tenants/{tenant}")


def _check_project_budget(key: str, *, incoming_bytes: int | None = None) -> None:
    parts = key.split("/")
    if len(parts) < 6 or parts[2] != "projetos" or parts[3] == "rascunho":
        return
    count, size = _storage_totals("/".join(parts[:4]))
    if incoming_bytes is not None:
        count += 1
        size += incoming_bytes
    if count > settings.project_upload_max_files:
        raise upload_error("project_file_count", "Limite de arquivos do projeto excedido.", 429)
    if size > settings.project_upload_max_bytes:
        raise upload_error("project_storage_bytes", "Limite de armazenamento do projeto excedido.", 429)


def _collision() -> HTTPException:
    return upload_error("file_conflict", "Já existe um arquivo neste destino.", 409)


def _move_local(source: Path, target: Path) -> None:
    target.parent.mkdir(exist_ok=True, parents=True)
    try:
        target.hardlink_to(source)
    except FileExistsError:
        raise _collision() from None
    except FileNotFoundError:
        raise upload_error("draft_missing", "Rascunho não encontrado.", 404) from None
    try:
        source.unlink()
    except OSError:
        target.unlink()
        raise upload_error("draft_move", "Não foi possível mover o rascunho.", 502) from None


def put_private_bytes(
    *,
    db: Session | None = None,
    storage_key: str,
    raw_bytes: bytes,
    content_type: str = "application/octet-stream",
) -> str:
    """Armazena bytes em bucket 100% privado (local_private gratuito, S3/Cloudflare R2 ou Supabase Storage)."""
    if storage_key.startswith("tenants/"):
        from app.models.integrador import Integrador
        from app.services.quota_service import enforce_storage_quota

        tenant = storage_key.split("/")[1]
        validate_tenant_storage_key(storage_key, tenant)
        if db is None or not (company := db.get(Integrador, tenant)):
            raise HTTPException(403, "Tenant necessário para reservar armazenamento.")
        raw_bytes = FILE_PREFIX + get_fernet().encrypt(raw_bytes)
        content_type = "application/octet-stream"
        enforce_storage_quota(db, integrador_id=tenant, plano=company.plano,
                              incoming_bytes=len(raw_bytes))
        _check_project_budget(storage_key, incoming_bytes=len(raw_bytes))

    try:
        provider = _write_new_object(storage_key, raw_bytes, content_type)
    except (httpx.HTTPError, BotoCoreError, OSError):
        raise upload_error("storage_write", "Não foi possível gravar no armazenamento privado.", 503) from None
    try:
        # A promoção de um rascunho pode ocorrer sem o lock de escrita do tenant.
        _check_project_budget(storage_key)
    except HTTPException:
        if not delete_private_file(storage_key, missing_ok=True):
            raise upload_error("storage_cleanup", "Falha ao remover arquivo excedente.", 503) from None
        raise
    return provider


def _write_new_object(storage_key: str, raw_bytes: bytes, content_type: str) -> str:
    backend = settings.storage_backend
    if backend == "s3":
        if not settings.s3_bucket_name or not settings.s3_access_key_id:
            raise upload_error("storage_unconfigured", "O armazenamento privado não está configurado.", 503)
        client = _get_s3_client()
        put_kwargs: dict[str, Any] = {
            "Bucket": settings.s3_bucket_name,
            "Key": storage_key,
            "Body": raw_bytes,
            "IfNoneMatch": "*",
            "ContentType": content_type,
        }
        # AES-256 server-side encryption para AWS S3 padrão
        if not settings.s3_endpoint_url:
            put_kwargs["ServerSideEncryption"] = "AES256"
        try:
            client.put_object(**put_kwargs)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in {"PreconditionFailed", "ConditionalRequestConflict"}:
                raise _collision() from None
            raise upload_error("storage_write", "Falha ao gravar arquivo no S3.", 502) from None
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
            extra_headers={"Content-Type": content_type, "x-upsert": "false"},
            timeout=90.0,
        )
        if resp.status_code == 409:
            raise _collision()
        if resp.status_code not in (200, 201):
            raise upload_error("storage_write", "Falha ao gravar arquivo no Supabase Storage privado.", 502)
        return "supabase"

    # Modo gratuito padrão: cofre privado fora de diretórios públicos
    target = _resolve_local_private_path(storage_key)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise _collision() from None
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(raw_bytes)
    except OSError:
        target.unlink(missing_ok=True)
        raise upload_error("storage_write", "Falha ao gravar arquivo privado.", 503) from None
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
            if resp.status_code in (200, 204):
                return True
            if missing_ok and (
                resp.status_code == 404
                or (resp.status_code == 400 and "not found" in (resp.text or "").lower())
            ):
                return True
            return False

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
    db: Session | None = None,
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
    Nunca segura lock de banco nem lock de cota durante o I/O de storage.
    """
    del db  # Mantido apenas por compatibilidade de assinatura; promoções não seguram lock de DB.
    target_key = build_tenant_storage_key(
        integrador_id=integrador_id,
        projeto_id=projeto_id,
        tipo_documento=tipo_documento,
        stored_filename=stored_filename,
    )
    safe_current = validate_tenant_storage_key(current_key, integrador_id)
    validate_tenant_storage_key(target_key, integrador_id)
    expected = build_tenant_storage_key(
        integrador_id=integrador_id, projeto_id="rascunho",
        tipo_documento=safe_upload_name(tipo_documento), stored_filename=safe_upload_name(stored_filename),
    )
    if safe_current != expected or target_key == expected:
        raise upload_error("draft_mismatch", "Este arquivo não pertence ao rascunho indicado.", 403)

    if settings.storage_backend == "local_private":
        _move_local(_resolve_local_private_path(safe_current), _resolve_local_private_path(target_key))
    elif settings.storage_backend == "supabase":
        result = _supabase_request(
            "POST",
            f"{settings.supabase_base_url}/storage/v1/object/move",
            json={
                "bucketId": settings.supabase_storage_bucket,
                "sourceKey": safe_current,
                "destinationKey": target_key,
            },
        )
        if result.status_code == 409:
            raise _collision()
        if not result.is_success:
            raise upload_error("draft_move", "Não foi possível promover o rascunho.", 502)
    else:
        bucket = settings.s3_bucket_name
        try:
            _get_s3_client().copy_object(
                Bucket=bucket,
                CopySource={"Bucket": bucket, "Key": safe_current},
                Key=target_key,
                IfNoneMatch="*",
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in {"PreconditionFailed", "ConditionalRequestConflict"}:
                raise _collision() from None
            raise upload_error("draft_move", "Não foi possível promover o rascunho.", 502) from None
        except BotoCoreError:
            raise upload_error("draft_move", "Não foi possível promover o rascunho.", 502) from None
        if not delete_private_file(safe_current):
            delete_private_file(target_key, missing_ok=True)
            raise HTTPException(502, "Falha ao mover o rascunho.")
    # O movimento não aumenta a cota do tenant. Confira os bytes físicos no
    # destino antes de permitir o vínculo, sem segurar lock de banco durante I/O.
    try:
        _check_project_budget(target_key)
    except HTTPException:
        if not revert_promoted_storage_key(
            promoted_key=target_key, draft_key=safe_current, integrador_id=integrador_id,
        ):
            raise upload_error("draft_revert", "Falha ao devolver arquivo ao rascunho.", 503) from None
        raise
    return target_key


def revert_promoted_storage_key(
    *,
    promoted_key: str,
    draft_key: str,
    integrador_id: str,
) -> bool:
    """Reverte em melhor esforço um arquivo já promovido de volta à chave de rascunho após falha no commit."""
    if not promoted_key or not draft_key or promoted_key == draft_key:
        return True
    try:
        safe_promoted = validate_tenant_storage_key(promoted_key, integrador_id)
        safe_draft = validate_tenant_storage_key(draft_key, integrador_id)
        if settings.storage_backend == "local_private":
            source = _resolve_local_private_path(safe_promoted)
            if source.is_file():
                target = _resolve_local_private_path(safe_draft)
                _move_local(source, target)
            return True
        if settings.storage_backend == "supabase":
            result = _supabase_request(
                "POST",
                f"{settings.supabase_base_url}/storage/v1/object/move",
                json={
                    "bucketId": settings.supabase_storage_bucket,
                    "sourceKey": safe_promoted,
                    "destinationKey": safe_draft,
                },
            )
            return bool(result.is_success)
        bucket = settings.s3_bucket_name
        _get_s3_client().copy_object(
            Bucket=bucket,
            CopySource={"Bucket": bucket, "Key": safe_promoted},
            Key=safe_draft,
            IfNoneMatch="*",
        )
        return bool(delete_private_file(safe_promoted, missing_ok=True))
    except Exception:
        logger.warning(
            "Falha ao reverter promoção de rascunho %s -> %s (integrador=%s).",
            promoted_key,
            draft_key,
            integrador_id,
        )
        return False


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
    validate_tenant_storage_key(storage_key, integrador_id)
    suffix = Path(storage_key).suffix.lower()
    try:
        original_filename = safe_upload_name(original_filename)
    except HTTPException:
        original_filename = ""
    if suffix not in MIME_BY_SUFFIX or Path(original_filename).suffix.lower() != suffix:
        original_filename = "documento" + (suffix if suffix in MIME_BY_SUFFIX else ".bin")
    ttl = max(1, min(expires_in_seconds or 600, settings.signed_url_ttl_seconds, 600))
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)
    # Todos os provedores entregam anexos pelo backend para decifrar o conteúdo.
    token = jwt.encode(
        {
            "type": "signed_download",
            "iss": settings.jwt_issuer,
            "aud": "autosolar-download",
            "jti": uuid.uuid4().hex,
            "key": get_fernet().encrypt(storage_key.encode()).decode(),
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
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"],
                             issuer=settings.jwt_issuer, audience="autosolar-download",
                             options={"require": ["exp", "iss", "aud", "jti", "integrador_id", "key"]})
        if payload.get("type") != "signed_download" or not payload.get("key"):
            raise HTTPException(status_code=403, detail="URL assinada inválida.")
        filename = str(payload.get("filename") or "documento")
        if payload.get("encrypted_filename"):
            filename = get_fernet().decrypt(filename.encode()).decode()
        return {
            "key": get_fernet().decrypt(payload["key"].encode()).decode(),
            "integrador_id": str(payload.get("integrador_id") or ""),
            "filename": filename,
            "content_type": str(payload.get("content_type") or "application/octet-stream"),
        }
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=403,
            detail="URL assinada expirada (validade de 10 minutos). Solicite um novo link.",
        ) from exc
    except (jwt.PyJWTError, InvalidToken, UnicodeError) as exc:
        raise HTTPException(status_code=403, detail="Assinatura da URL inválida.") from exc


def load_private_asset_as_data_uri(
    file_ref: str | None,
    *,
    expected_integrador_id: str,
) -> str | None:
    """
    Converte uma imagem raster validada armazenada no cofre privado em Data URI base64
    para embutir em PDFs. Recusa SVG/HTML e valida posse de tenant antes da leitura.
    """
    if not file_ref:
        return None
    key = extract_storage_key_from_ref(file_ref)
    if not key:
        return None
    validate_tenant_storage_key(key, expected_integrador_id)
    raw = read_private_file_bytes(key)
    if not raw or raw.startswith(b"%PDF-"):
        return None
    verified_mime = sniff_safe_inline_mime(raw)
    if verified_mime not in {"image/png", "image/jpeg", "image/webp"}:
        return None
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{verified_mime};base64,{b64}"


async def save_uploaded_file(
    upload: UploadFile,
    category: str,
    *,
    db: Session,
    integrador_id: str,
    projeto_id: str | None = None,
) -> dict[str, Any]:
    """
    Valida magic bytes + estrutura real e grava um upload no bucket privado isolado por tenant:
      tenants/{integrador_id}/projetos/{projeto_id}/{tipo_documento}/{arquivo}
    Exige coerência entre tipo declarado e conteúdo comprovado.
    """
    try:
        original_name, ext = upload_metadata(upload, ALLOWED_EXTENSIONS_BY_CATEGORY.get(category, set()))
    except HTTPException as exc:
        if category == "invoice" and exc.headers["X-Upload-Error"] == "extension_not_allowed":
            exc.detail = "Para faturas, envie PDF, JPG ou PNG. Converta HEIC ou WebP antes de enviar."
            exc.headers["X-Invoice-Error"] = "invalid_file"
        raise

    try:
        raw_bytes = await read_upload_limited(upload, MAX_FILE_SIZE_BYTES)
        art_fields, art_pages = None, None
        if category.startswith("ess_") and category in ALLOWED_EXTENSIONS_BY_CATEGORY:
            from app.services.art_evidence import inspect_passive_pdf
            await inspect_passive_pdf(raw_bytes, integrador_id)
            verified_mime = "application/pdf"
        elif category == "art_assinada":
            from app.services.art_evidence import inspect_pdf
            art_fields, art_pages = await inspect_pdf(raw_bytes, integrador_id)
            verified_mime = "application/pdf"
        else:
            verified_mime = validate_uploaded_file_content(
                ext, raw_bytes, max_pdf_pages=15 if category=="invoice" else MAX_PDF_PAGES_STANDARD,
            )
    except HTTPException as exc:
        headers = dict(exc.headers or {})
        headers.setdefault("X-Upload-Error", headers.get("X-Art-Error", "invalid_content"))
        exc.headers = headers
        if category == "art_assinada" and exc.status_code == 400:
            exc.status_code = 422
            headers["X-Art-Error"] = "art_pdf_size"
        if category == "invoice" and exc.status_code == 400:
            reason = str(exc.detail)
            code = "image_too_large" if "pixels" in reason else "pdf_pages" if "páginas" in reason else "invalid_file"
            headers["X-Invoice-Error"] = code
            exc.detail = f"{code}: {reason}"
        raise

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
    # Nunca confiar no MIME declarado pelo cliente; gravar sempre o MIME derivado da validação.
    content_type = verified_mime
    provider = put_private_bytes(
        db=db,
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
        "art_fields": art_fields,
        "art_pages": art_pages,
        "has_transparency": has_transparency,
        "warning": warning,
        "raw_bytes": raw_bytes,
    }


NORMA_MAX_FILE_SIZE_BYTES = 30 * 1024 * 1024  # 30 MB

NORMA_FORMATS = {
    ".pdf": "PDF", ".docx": "DOCX", ".doc": "DOC", ".odt": "ODT", ".xlsx": "XLSX",
    ".xls": "XLS", ".dwg": "DWG/DXF", ".dxf": "DWG/DXF", ".zip": "ZIP",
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


async def save_norma_uploaded_file(
    upload: UploadFile,
    *,
    db: Session,
    scope: str,
    tenant_id: str | None,
    concessionaria_slug: str,
) -> dict[str, Any]:
    """
    Valida extensão, magic bytes, estrutura real (incluindo proteção zip-slip/zip-bomb)
    e tamanho (<= 30 MB), gravando com MIME derivado exclusivamente da validação.
    """
    original_name, ext = upload_metadata(upload, set(NORMA_FORMATS))
    formato_label = NORMA_FORMATS[ext]
    raw_bytes = await read_upload_limited(upload, NORMA_MAX_FILE_SIZE_BYTES)
    resolved_mime = validate_uploaded_file_content(
        ext,
        raw_bytes,
        max_pdf_pages=MAX_PDF_PAGES_NORMA,
    )

    stored_name = f"{uuid.uuid4().hex}{ext}"
    storage_key = build_norma_storage_key(
        scope=scope,
        tenant_id=tenant_id,
        concessionaria_slug=concessionaria_slug,
        stored_filename=stored_name,
    )

    provider = put_private_bytes(
        db=db,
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
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "storage_provider": provider,
        "storage_key": storage_key,
    }
