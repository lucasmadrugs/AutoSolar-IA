"""Compatibilidade de importação direta a partir de /backend/services/storage_service.py."""

from app.services.storage_service import (
    ALLOWED_EXTENSIONS_BY_CATEGORY,
    MAX_FILE_SIZE_BYTES,
    build_tenant_storage_key,
    delete_private_file,
    extract_storage_key_from_ref,
    generate_signed_download_url,
    load_private_asset_as_data_uri,
    promote_draft_storage_key,
    put_private_bytes,
    read_private_file_bytes,
    save_uploaded_file,
    verify_signed_download_token,
)

__all__ = [
    "ALLOWED_EXTENSIONS_BY_CATEGORY",
    "MAX_FILE_SIZE_BYTES",
    "build_tenant_storage_key",
    "delete_private_file",
    "extract_storage_key_from_ref",
    "generate_signed_download_url",
    "load_private_asset_as_data_uri",
    "promote_draft_storage_key",
    "put_private_bytes",
    "read_private_file_bytes",
    "save_uploaded_file",
    "verify_signed_download_token",
]
