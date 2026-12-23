from __future__ import annotations

import io
import os
import re
import stat
import unicodedata
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, quote, urlparse

from fastapi import HTTPException, UploadFile
from PIL import Image
from pypdf import PdfReader
from pypdf.generic import IndirectObject
from xml.etree import ElementTree

MAX_IMAGE_PIXELS = 25_000_000  # 25 megapixels (previne decompression bomb)
MAX_IMAGE_DIMENSION = 8_000
MAX_PDF_PAGES_STANDARD = 120
MAX_PDF_PAGES_NORMA = 500
MAX_ZIP_ENTRIES = 500
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB
MAX_ZIP_COMPRESSION_RATIO = 100.0

SAFE_INLINE_MIMES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/webp",
    }
)

NESTED_ARCHIVE_EXTENSIONS: frozenset[str] = frozenset(
    {".zip", ".jar", ".war", ".ear", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".iso"}
)

_IMAGE_MIME_BY_FORMAT: dict[str, str] = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "WEBP": "image/webp",
}


async def read_upload_limited(upload: UploadFile, max_bytes: int, *, chunk_size: int = 65_536) -> bytes:
    """Lê o upload em streaming aplicando limite estrito antes de alocar arquivos gigantes na memória."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            limit_mb = max(1, round(max_bytes / (1024 * 1024)))
            raise HTTPException(
                status_code=400,
                detail=f"O arquivo excede o limite máximo de {limit_mb} MB.",
            )
        chunks.append(chunk)
    raw = b"".join(chunks)
    if not raw:
        raise HTTPException(status_code=400, detail="O arquivo enviado está vazio.")
    return raw


def sanitize_download_filename(filename: str | None, default: str = "documento") -> str:
    """Remove caracteres de controle, quebras de linha (CRLF) e separadores de caminho."""
    raw = (filename or "").replace("\\", "/").split("/")[-1]
    cleaned = "".join(ch for ch in raw if ord(ch) >= 32 and ch not in {'"', "'", ";", "\r", "\n", "\x00"})
    cleaned = cleaned.strip(". ")
    return (cleaned[:180] or default)


def build_safe_content_disposition(disposition: str, filename: str | None) -> str:
    """Gera cabeçalho Content-Disposition resistente a CRLF/header injection (RFC 5987)."""
    mode = "inline" if disposition == "inline" else "attachment"
    safe_utf8 = sanitize_download_filename(filename)
    ascii_name = (
        unicodedata.normalize("NFKD", safe_utf8)
        .encode("ascii", "ignore")
        .decode("ascii")
        .replace('"', "")
        .strip()
        or "documento"
    )
    return f'{mode}; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(safe_utf8)}'


def validate_tenant_storage_key(key: str | None, integrador_id: str) -> str:
    """
    Garante que uma storage_key pertença exclusivamente ao tenant informado,
    bloqueando `..`, barras invertidas, bytes nulos e segmentos vazios.
    """
    if not key or not integrador_id:
        raise HTTPException(status_code=403, detail="Chave de arquivo privada inválida.")
    if "\x00" in key or "\\" in key or key.startswith("/"):
        raise HTTPException(status_code=403, detail="Caminho de arquivo privado inválido.")
    parts = key.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise HTTPException(status_code=403, detail="Travessia de diretório bloqueada.")
    expected_prefix = f"tenants/{integrador_id}/"
    if not key.startswith(expected_prefix):
        raise HTTPException(
            status_code=403,
            detail="Acesso negado: este recurso privado pertence a outro integrador.",
        )
    return key


def validate_tenant_asset_ref(ref: str | None, integrador_id: str) -> str | None:
    """
    Valida referências de imagem/documento salvas em perfil ou configuração de projeto,
    impedindo que um integrador referencie ativos privados de outro integrador ou URLs externas.
    """
    if ref is None:
        return None
    cleaned = ref.strip()
    if not cleaned:
        return ""
    if cleaned.startswith("tenants/"):
        validate_tenant_storage_key(cleaned, integrador_id)
        return cleaned
    if cleaned.startswith("/api/v1/storage/asset") and "key=" in cleaned:
        parsed = urlparse(cleaned)
        if parsed.scheme or parsed.netloc or parsed.path != "/api/v1/storage/asset":
            raise HTTPException(status_code=400, detail="Referência de ativo privado inválida.")
        keys = parse_qs(parsed.query).get("key") or []
        if len(keys) != 1:
            raise HTTPException(status_code=400, detail="Referência de ativo privado inválida.")
        validate_tenant_storage_key(keys[0], integrador_id)
        return f"/api/v1/storage/asset?key={quote(keys[0], safe='')}"
    raise HTTPException(
        status_code=403,
        detail="Referência de arquivo inválida ou fora do escopo do integrador autenticado.",
    )


def sniff_safe_inline_mime(raw: bytes) -> str | None:
    """Identifica MIME seguro para visualização inline com validação estrutural dos PDFs."""
    if not raw or len(raw) < 8:
        return None
    if raw.startswith(b"%PDF-") and b"%%EOF" in raw[-2048:]:
        try:
            return validate_pdf_bytes(raw, max_pages=MAX_PDF_PAGES_NORMA)
        except HTTPException:
            return None
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


def _check_passive_pdf(reader: PdfReader) -> None:
    # Percorre objetos alcançáveis, inclusive referências indiretas e dicionários de ações.
    pending = [reader.root_object]
    seen = set()
    while pending:
        value = pending.pop()
        if isinstance(value, IndirectObject):
            key = (value.idnum, value.generation)
            if key in seen:
                continue
            seen.add(key)
            if len(seen) > 50000:
                raise ValueError("PDF complexo demais")
            value = value.get_object()
        if isinstance(value, dict):
            if value.keys() & {"/JS", "/JavaScript", "/AA", "/EmbeddedFiles", "/RichMediaContent", "/XFA"}:
                raise ValueError("Conteúdo ativo no PDF")
            if value.get("/S") in ("/JavaScript", "/Launch", "/GoToR", "/SubmitForm", "/ImportData", "/Rendition"):
                raise ValueError("Ação não permitida no PDF")
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)


def validate_pdf_bytes(raw: bytes, *, max_pages: int = MAX_PDF_PAGES_STANDARD) -> str:
    """Valida magic bytes, estrutura PDF real e limite de páginas."""
    if not raw.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Arquivo inválido: o conteúdo não corresponde a um documento PDF válido.",
        )
    lowered_head = raw[:512].lstrip().lower()
    if lowered_head.startswith((b"<html", b"<!doctype", b"<script", b"<svg")):
        raise HTTPException(
            status_code=400,
            detail="Arquivo inválido: conteúdo HTML/script mascarado como PDF foi recusado.",
        )
    try:
        if not raw.rstrip().endswith(b"%%EOF"):
            raise ValueError("PDF truncado")
        reader = PdfReader(io.BytesIO(raw), strict=True)
        if reader.is_encrypted:
            raise ValueError("PDF protegido")
        page_count = len(reader.pages)
        if 0 < page_count <= max_pages:
            _check_passive_pdf(reader)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail="Arquivo inválido: estrutura PDF corrompida ou não reconhecida.",
        ) from exc
    if page_count < 1:
        raise HTTPException(status_code=400, detail="Arquivo PDF sem páginas válidas.")
    if page_count > max_pages:
        raise HTTPException(
            status_code=400,
            detail=f"O PDF excede o limite de {max_pages} páginas permitido para processamento seguro.",
        )
    return "application/pdf"


def validate_image_bytes(
    raw: bytes,
    *,
    allowed_formats: set[str],
    max_pixels: int = MAX_IMAGE_PIXELS,
    max_dimension: int = MAX_IMAGE_DIMENSION,
) -> str:
    """Valida magic bytes, integridade, formato real e dimensões máximas de imagens raster (PNG/JPG/WebP)."""
    expected_magic = {
        "PNG": raw.startswith(b"\x89PNG\r\n\x1a\n"),
        "JPEG": raw.startswith(b"\xff\xd8\xff"),
        "WEBP": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP",
    }
    if not any(expected_magic.get(fmt, False) for fmt in allowed_formats):
        raise HTTPException(
            status_code=400,
            detail="Arquivo inválido: o conteúdo binário não corresponde ao formato de imagem permitido.",
        )

    previous_limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with Image.open(io.BytesIO(raw)) as img:
            fmt = (img.format or "").upper()
            if fmt not in allowed_formats or fmt not in _IMAGE_MIME_BY_FORMAT:
                raise HTTPException(
                    status_code=400,
                    detail="Formato real da imagem incompatível com a categoria enviada.",
                )
            width, height = img.size
            if width <= 0 or height <= 0:
                raise HTTPException(status_code=400, detail="Imagem inválida com dimensões nulas.")
            if width > max_dimension or height > max_dimension or (width * height) > max_pixels:
                raise HTTPException(
                    status_code=400,
                    detail=f"Imagem excede os limites máximos de dimensões ({max_dimension}px) ou pixels.",
                )
            img.verify()
        return _IMAGE_MIME_BY_FORMAT[fmt]
    except HTTPException:
        raise
    except Image.DecompressionBombError as exc:
        raise HTTPException(
            status_code=400,
            detail="Imagem rejeitada por exceder o limite seguro de pixels (proteção anti-bomb).",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail="Não foi possível validar a integridade da imagem enviada.",
        ) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = previous_limit


def validate_safe_zip_bytes(
    raw: bytes,
    *,
    max_entries: int = MAX_ZIP_ENTRIES,
    max_uncompressed_bytes: int = MAX_ZIP_UNCOMPRESSED_BYTES,
    max_ratio: float = MAX_ZIP_COMPRESSION_RATIO,
    allow_nested_archives: bool = False,
    required_entries: set[str] | None = None,
) -> None:
    """
    Valida arquivos baseados em ZIP (ZIP, DOCX, XLSX, XLSM, ODT) contra:
    - zip-slip (`..`, caminho absoluto, barra invertida, byte nulo)
    - symlinks em entradas ZIP
    - arquivos compactados aninhados
    - zip-bomb (quantidade excessiva de arquivos, tamanho expandido e razão de compressão)
    - ausência de entradas estruturais obrigatórias (OOXML/ODF)
    """
    if not raw.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        raise HTTPException(
            status_code=400,
            detail="Arquivo inválido: assinatura estrutural ZIP/OOXML não reconhecida.",
        )
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise HTTPException(
            status_code=400,
            detail="Arquivo compactado ou documento Office corrompido.",
        ) from exc

    with zf:
        infos = zf.infolist()
        if len(infos) > max_entries:
            raise HTTPException(
                status_code=400,
                detail=f"Arquivo rejeitado: excede o limite de {max_entries} entradas internas.",
            )

        total_uncompressed = 0
        present_names: set[str] = set()
        for info in infos:
            name = info.filename
            if "\x00" in name or "\\" in name or name.startswith("/"):
                raise HTTPException(
                    status_code=400,
                    detail="Arquivo rejeitado: caminho interno inseguro detectado (proteção zip-slip).",
                )
            if re.match(r"^[A-Za-z]:", name):
                raise HTTPException(
                    status_code=400,
                    detail="Arquivo rejeitado: caminho absoluto detectado (proteção zip-slip).",
                )
            posix_parts = PurePosixPath(name).parts
            if any(part == ".." for part in posix_parts):
                raise HTTPException(
                    status_code=400,
                    detail="Arquivo rejeitado: travessia de diretório detectada (proteção zip-slip).",
                )

            unix_mode = (info.external_attr >> 16) & 0o170000
            if stat.S_ISLNK(unix_mode):
                raise HTTPException(
                    status_code=400,
                    detail="Arquivo rejeitado: links simbólicos não são permitidos em arquivos compactados.",
                )

            lower_ext = Path(name).suffix.lower()
            if not allow_nested_archives and lower_ext in NESTED_ARCHIVE_EXTENSIONS:
                raise HTTPException(
                    status_code=400,
                    detail="Arquivo rejeitado: arquivos compactados aninhados não são permitidos.",
                )

            if info.file_size < 0:
                raise HTTPException(status_code=400, detail="Entrada ZIP com tamanho inválido.")
            total_uncompressed += info.file_size
            if total_uncompressed > max_uncompressed_bytes:
                raise HTTPException(
                    status_code=400,
                    detail="Arquivo rejeitado: tamanho expandido excede o limite seguro (proteção zip-bomb).",
                )
            if info.file_size > 1_048_576:
                ratio = info.file_size / max(info.compress_size, 1)
                if ratio > max_ratio:
                    raise HTTPException(
                        status_code=400,
                        detail="Arquivo rejeitado: taxa de compressão suspeita (proteção zip-bomb).",
                    )
            present_names.add(name)

        if required_entries and not required_entries.issubset(present_names):
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: estrutura interna do documento Office está incompleta.",
            )


def safe_extract_zip_bytes(
    raw: bytes,
    dest_dir: Path,
    *,
    max_entries: int = MAX_ZIP_ENTRIES,
    max_uncompressed_bytes: int = MAX_ZIP_UNCOMPRESSED_BYTES,
) -> list[Path]:
    """Extrai arquivo ZIP com validação completa de zip-slip, symlink, aninhamento e tamanho real expandido."""
    validate_safe_zip_bytes(
        raw,
        max_entries=max_entries,
        max_uncompressed_bytes=max_uncompressed_bytes,
    )
    resolved_dest = dest_dir.resolve()
    resolved_dest.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    written_total = 0

    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            target = (resolved_dest / info.filename).resolve()
            try:
                target.relative_to(resolved_dest)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Extração bloqueada (zip-slip).") from exc
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, open(target, "wb") as dst:
                while True:
                    buf = src.read(65_536)
                    if not buf:
                        break
                    written_total += len(buf)
                    if written_total > max_uncompressed_bytes:
                        dst.close()
                        os.unlink(target)
                        raise HTTPException(status_code=400, detail="Tamanho real expandido excedeu o limite.")
                    dst.write(buf)
            extracted.append(target)
    return extracted


def _check_office_parts(raw: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for part in archive.infolist():
            name = part.filename.lower()
            if "vbaproject" in name or "/externallinks/" in name or "/activex/" in name:
                raise HTTPException(400, "Macros e vínculos externos não são permitidos.")
            if name.endswith(".rels") or name == "[content_types].xml":
                xml = archive.read(part)
                if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                    raise HTTPException(400, "Metadados Office inválidos.")
                try:
                    elements = ElementTree.fromstring(xml)
                except ElementTree.ParseError as exc:
                    raise HTTPException(400, "Metadados Office inválidos.") from exc
                for item in elements.iter():
                    if (item.get("TargetMode", "").lower() == "external"
                            or "macroenabled" in item.get("ContentType", "").lower()):
                        raise HTTPException(400, "Macros e vínculos externos não são permitidos.")


def validate_uploaded_file_content(
    ext: str,
    raw: bytes,
    *,
    max_pdf_pages: int = MAX_PDF_PAGES_STANDARD,
) -> str:
    """
    Valida magic bytes + estrutura mínima conforme extensão permitida e
    retorna SEMPRE o MIME canônico derivado no servidor (ignorando MIME do cliente).
    """
    ext_norm = (ext or "").lower()
    if ext_norm == ".pdf":
        return validate_pdf_bytes(raw, max_pages=max_pdf_pages)
    if ext_norm == ".png":
        return validate_image_bytes(raw, allowed_formats={"PNG"})
    if ext_norm in {".jpg", ".jpeg"}:
        return validate_image_bytes(raw, allowed_formats={"JPEG"})
    if ext_norm == ".webp":
        return validate_image_bytes(raw, allowed_formats={"WEBP"})
    if ext_norm == ".docx":
        validate_safe_zip_bytes(raw, required_entries={"[Content_Types].xml", "word/document.xml"})
        _check_office_parts(raw)
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    if ext_norm == ".xlsx":
        validate_safe_zip_bytes(raw, required_entries={"[Content_Types].xml", "xl/workbook.xml"})
        _check_office_parts(raw)
        return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if ext_norm == ".xlsm":
        validate_safe_zip_bytes(raw, required_entries={"[Content_Types].xml", "xl/workbook.xml"})
        raise HTTPException(400, "Não envie planilhas com macros. Use XLSX.")
    if ext_norm == ".odt":
        validate_safe_zip_bytes(raw, required_entries={"mimetype", "content.xml"})
        return "application/vnd.oasis.opendocument.text"
    if ext_norm == ".zip":
        validate_safe_zip_bytes(raw)
        return "application/zip"
    if ext_norm == ".doc":
        if len(raw) < 512 or not raw.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: assinatura OLE2 não reconhecida para .DOC.",
            )
        return "application/msword"
    if ext_norm == ".xls":
        if len(raw) < 512 or not raw.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: assinatura OLE2 não reconhecida para .XLS.",
            )
        return "application/vnd.ms-excel"
    if ext_norm == ".dwg":
        if not raw.startswith(b"AC10"):
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: cabeçalho AutoCAD DWG (AC10xx) não reconhecido.",
            )
        return "application/acad"
    if ext_norm == ".dxf":
        sample = raw[:1024].decode("latin-1", errors="ignore").upper()
        if "<SCRIPT" in sample or "<HTML" in sample:
            raise HTTPException(status_code=400, detail="Arquivo DXF contém marcação HTML/script proibida.")
        if "SECTION" not in sample and "EOF" not in sample and "ENTITIES" not in sample and "HEADER" not in sample:
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: estrutura textual CAD DXF não reconhecida.",
            )
        return "application/dxf"

    raise HTTPException(
        status_code=400,
        detail=f"Tipo de arquivo não suportado para validação segura ({ext_norm or 'sem extensão'}).",
    )
