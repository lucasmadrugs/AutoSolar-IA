from __future__ import annotations

import io
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image

from app.core.config import settings

MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB

ALLOWED_EXTENSIONS_BY_CATEGORY: dict[str, set[str]] = {
    "logo": {".png", ".jpg", ".jpeg", ".webp", ".svg"},
    "signature": {".png"},
    "invoice": {".pdf", ".jpg", ".jpeg", ".png"},
    "complementary": {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".doc", ".docx"},
    "entrance_photo": {".jpg", ".jpeg", ".png", ".webp"},
    "breaker_photo": {".jpg", ".jpeg", ".png", ".webp"},
}


async def save_uploaded_file(
    upload: UploadFile,
    category: str,
) -> dict[str, str | int | bool | None]:
    """Valida e armazena um upload local retornando metadados e URL pública."""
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

    # Verificação de imagem e canal alfa para assinatura digitalizada (PNG transparente)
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

    target_dir = settings.upload_path / category
    target_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    target_file = target_dir / stored_name
    target_file.write_bytes(raw_bytes)

    return {
        "category": category,
        "original_filename": original_name,
        "stored_filename": stored_name,
        "content_type": upload.content_type or "application/octet-stream",
        "file_size": len(raw_bytes),
        "file_url": f"/uploads/{category}/{stored_name}",
        "has_transparency": has_transparency,
        "warning": warning,
        "raw_bytes": raw_bytes,
    }
