"""Cofre do titular. Nunca use um caminho fornecido no pedido de exclusão."""
from contextlib import contextmanager
import io
import os
import re
import stat
from uuid import UUID

from fastapi import HTTPException
from PIL import Image

from app.core.config import settings
from app.core.file_security import validate_tenant_storage_key
from app.services import storage_service as storage

UNAVAILABLE = ("Não foi possível confirmar a operação no cofre privado. "
               "Em uma exclusão, alguns arquivos podem já ter sido removidos. Tente novamente.")


def _prefix(company):
    if str(UUID(company)) != company:
        raise ValueError("Identificador inválido")
    return f"tenants/{company}"


@contextmanager
def _directory(relative):
    # Cada componente é aberto a partir do descritor anterior. Uma troca de
    # symlink entre o inventário e unlink não pode redirecionar a operação.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(settings.private_storage_path, flags)
    try:
        for part in relative.split("/"):
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _walk(fd, prefix):
    for name in os.listdir(fd):
        mode = os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode
        key = f"{prefix}/{name}"
        if stat.S_ISDIR(mode):
            child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            try:
                yield from _walk(child, key)
            finally:
                os.close(child)
        elif stat.S_ISREG(mode):
            yield key
        else:
            raise ValueError("Objeto inesperado")


def inventory(company):
    prefix = _prefix(company)
    if settings.storage_backend == "local_private":
        try:
            with _directory(prefix) as fd:
                keys = list(_walk(fd, prefix))
        except FileNotFoundError:
            return []
    else:
        keys = [key for key, _ in storage.remote_inventory(prefix)]
    return [validate_tenant_storage_key(key, company) for key in keys]


def remove(key):
    if settings.storage_backend != "local_private":
        return storage.delete_private_file(key, missing_ok=True)
    folder, name = key.rsplit("/", 1)
    with _directory(folder) as fd:
        os.unlink(name, dir_fd=fd)
    return True


def purge(company):
    try:
        for key in inventory(company):
            if not remove(key):
                raise OSError
        if inventory(company):
            raise OSError
    except Exception:
        raise HTTPException(503, UNAVAILABLE) from None


def profile_image(company, kind, ref):
    """Só imagens vigentes de perfil. Reencode sem EXIF, nome original ou outros metadados."""
    try:
        key = validate_tenant_storage_key(storage.extract_storage_key_from_ref(ref), company)
        if not re.fullmatch(rf"{_prefix(company)}/perfil/{kind}/[a-f0-9]{{32}}\.(png|jpe?g|webp)", key):
            raise ValueError
        if settings.storage_backend == "local_private":
            folder, name = key.rsplit("/", 1)
            with _directory(folder) as fd:
                with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd), "rb") as src:
                    info = os.fstat(src.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 22 * 1024**2:
                        raise ValueError
                    raw = storage._open_file(src.read())
        else:
            raw = storage.read_private_file_bytes(key)
        if not raw or len(raw) > storage.MAX_FILE_SIZE_BYTES:
            raise ValueError
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as image:
            if image.width * image.height > 16_000_000:
                raise ValueError
            pixels = image.convert("RGBA")
            pixels.info.clear()
            result = io.BytesIO()
            pixels.save(result, format="PNG")
            return result.getvalue()
    except Exception:
        raise HTTPException(503, "Não foi possível verificar a imagem do perfil.") from None
