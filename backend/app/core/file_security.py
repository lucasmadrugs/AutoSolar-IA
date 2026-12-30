from __future__ import annotations

import io
import os
import re
import stat
import unicodedata
import zipfile
import zlib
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


MIME_BY_SUFFIX = {
    ".pdf": {"application/pdf"},
    ".jpg": {"image/jpeg"}, ".jpeg": {"image/jpeg"},
    ".png": {"image/png"}, ".webp": {"image/webp"},
    ".doc": {"application/msword"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    ".xls": {"application/vnd.ms-excel"},
    ".xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
    ".odt": {"application/vnd.oasis.opendocument.text"},
    ".dwg": {"application/acad", "image/vnd.dwg", "application/dwg", "application/x-dwg"},
    ".dxf": {"application/dxf", "image/vnd.dxf", "text/plain"},
    ".zip": {"application/zip", "application/x-zip-compressed"},
}


def upload_error(code: str, message: str, status: int = 400) -> HTTPException:
    return HTTPException(status, message, headers={"X-Upload-Error": code})


def safe_upload_name(name: str | None) -> str:
    name = unicodedata.normalize("NFKC", name or "")
    if (not name or len(name) > 180 or name != name.strip(". ")
            or any(ch in '/\\:<>"|?*' or unicodedata.category(ch).startswith("C") for ch in name)):
        raise upload_error("unsafe_filename", "Nome de arquivo inválido. Use até 180 caracteres, sem caminhos.")
    return name


def upload_metadata(upload: UploadFile, allowed: set[str]) -> tuple[str, str]:
    name = safe_upload_name(upload.filename)
    ext = Path(name).suffix.lower()
    if ext == ".xlsm":
        raise upload_error("office_active", "Não envie planilhas com macros. Use XLSX.")
    if ext not in allowed or ext not in MIME_BY_SUFFIX:
        raise upload_error("extension_not_allowed", "Formato não permitido para este envio.")
    declared = (upload.content_type or "").partition(";")[0].strip().lower()
    if declared not in MIME_BY_SUFFIX[ext]:
        raise upload_error("mime_mismatch", "O tipo MIME declarado não corresponde ao formato do arquivo.", 415)
    return name, ext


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
            raise upload_error("file_too_large", f"O arquivo excede o limite máximo de {limit_mb} MB.")
        chunks.append(chunk)
    raw = b"".join(chunks)
    if not raw:
        raise upload_error("empty_file", "O arquivo enviado está vazio.")
    from app.services.upload_scan import require_clean
    await require_clean(raw)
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
    try:
        return validate_image_bytes(raw, allowed_formats=set(_IMAGE_MIME_BY_FORMAT))
    except HTTPException:
        return None


def _check_passive_pdf(reader: PdfReader) -> None:
    # Percorre objetos alcançáveis, inclusive referências indiretas e dicionários de ações.
    forbidden = {"/JS", "/JavaScript", "/AA", "/EmbeddedFiles", "/EF", "/RichMediaContent", "/XFA"}
    actions = {"/JavaScript", "/Launch", "/GoToR", "/GoToE", "/URI", "/SubmitForm",
               "/ImportData", "/Rendition", "/Movie", "/Sound", "/RichMediaExecute",
               "/ResetForm", "/Hide", "/Named", "/SetOCGState", "/Trans", "/GoTo3DView"}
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
            # Recusar ações, sem regravar ou invalidar assinaturas. Destino interno
            # de navegação (página/zoom) não executa código.
            action = value["/S"] if "/S" in value else None
            if (value.keys() & forbidden or (isinstance(action, str) and action in actions)
                    or ("/OpenAction" in value and isinstance(value["/OpenAction"], dict))
                    or (value.get("/Type") == "/Action" and action != "/GoTo")):
                raise upload_error("pdf_active", "PDF com ação ou conteúdo incorporado não permitido.")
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
    try:
        if not raw.rstrip().endswith(b"%%EOF"):
            raise upload_error("pdf_truncated", "Arquivo PDF truncado ou com dados após o fim.")
        reader = PdfReader(io.BytesIO(raw), strict=True)
        if reader.is_encrypted:
            raise upload_error("pdf_encrypted", "O PDF está protegido por senha ou criptografia.")
        page_count = len(reader.pages)
        if 0 < page_count <= max_pages:
            _check_passive_pdf(reader)
    except HTTPException:
        raise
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
        # verify() sozinho não decodifica os pixels JPEG.
        with Image.open(io.BytesIO(raw)) as img:
            if getattr(img, "is_animated", False):
                raise upload_error("animated_image", "Envie uma imagem estática.")
            img.load()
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
    except (zipfile.BadZipFile, ValueError, UnicodeError) as exc:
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
        normalized_names = set()
        for info in infos:
            if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise upload_error("zip_method", "Método de compressão ZIP não permitido.")
            name = info.filename
            normalized = unicodedata.normalize("NFKC", name).casefold()
            if (info.orig_filename != name or info.flag_bits & 1 or not name or
                    any(part in ("", ".", "..") for part in normalized.rstrip("/").split("/"))
                    or normalized in normalized_names):
                raise upload_error("zip_entry", "Arquivo ZIP com caminho inválido, duplicado ou criptografado.")
            normalized_names.add(normalized)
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

        try:
            if not any(not part.is_dir() for part in infos) or zf.testzip() is not None:
                raise zipfile.BadZipFile
        except (zipfile.BadZipFile, RuntimeError, ValueError, OSError, EOFError, zlib.error):
            raise upload_error("zip_integrity", "Arquivo ZIP vazio ou com dados corrompidos.") from None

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


def _check_office_parts(raw: bytes, ext: str) -> None:
    main, expected = {
        ".docx": ("word/document.xml", "document"),
        ".xlsx": ("xl/workbook.xml", "workbook"),
        ".odt": ("content.xml", "document-content"),
    }[ext]
    namespace = {
        ".docx": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        ".xlsx": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        ".odt": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    }[ext]
    declared = ext == ".odt"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if ext == ".odt" and archive.read("mimetype") != b"application/vnd.oasis.opendocument.text":
            raise upload_error("office_structure", "Documento Office com tipo ODT inválido.")
        for part in archive.infolist():
            name = part.filename.lower()
            if ("vbaproject" in name or "/externallinks/" in name or "/activex/" in name
                    or name.startswith(("basic/", "scripts/")) or "/embeddings/" in name):
                raise upload_error("office_active", "Macros e objetos ativos não são permitidos.")
            if name.endswith(".rels") or name in ("[content_types].xml", main):
                if part.file_size > 16 * 1024 * 1024:
                    raise upload_error("office_size", "XML interno do documento Office excede 16 MB.")
                xml = archive.read(part)
                if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml or b"\x00" in xml:
                    raise upload_error("office_structure", "Metadados Office inválidos.")
                try:
                    elements = ElementTree.fromstring(xml)
                except ElementTree.ParseError as exc:
                    raise upload_error("office_structure", "Metadados Office inválidos.") from exc
                if name == main and elements.tag != f"{{{namespace}}}{expected}":
                    raise upload_error("office_structure", "Parte principal do documento Office inválida.")
                for item in elements.iter():
                    if name == "[content_types].xml" and item.get("PartName") == "/" + main:
                        if item.get("ContentType") not in {t + ".main+xml" for t in MIME_BY_SUFFIX[ext]}:
                            raise upload_error("office_structure", "Tipo da parte principal Office divergente.")
                        declared = True
                    if (item.get("TargetMode", "").lower() == "external"
                            or "macroenabled" in item.get("ContentType", "").lower()
                            or item.tag.split("}")[-1] in ("scripts", "event-listeners")):
                        raise upload_error("office_active", "Macros e vínculos externos não são permitidos.")

    if not declared:
        raise upload_error("office_structure", "Tipo da parte principal Office ausente.")


def _validate_legacy_office(raw: bytes, ext: str) -> str:
    # Conferir cabeçalho CFB e entradas de diretório, sem abrir o Office.
    if (len(raw) < 1024 or raw[:8] != bytes.fromhex("d0cf11e0a1b11ae1")
            or raw[28:30] != b"\xfe\xff" or raw[30:32] not in (b"\x09\x00", b"\x0c\x00")):
        raise upload_error("office_structure", "Cabeçalho Office OLE inválido.")
    size = 1 << raw[30]
    start = (int.from_bytes(raw[48:52], "little") + 1) * size
    if start + size > len(raw) or len(raw) % size or raw[start + 66] != 5:
        raise upload_error("office_structure", "Diretório Office OLE inválido.")
    names = set()
    for pos in range(size, len(raw), 128):
        length = int.from_bytes(raw[pos + 64:pos + 66], "little")
        if raw[pos + 66] in (1, 2) and 2 <= length <= 64:
            names.add(raw[pos:pos + length - 2].decode("utf-16-le", errors="replace").lower())
    if names & {"vba", "_vba_project", "macros"}:
        raise upload_error("office_active", "Documento com macros não permitido.")
    if ext == ".doc" and "worddocument" in names and names & {"0table", "1table"}:
        return "application/msword"
    if ext == ".xls" and names & {"workbook", "book"}:
        return "application/vnd.ms-excel"
    raise upload_error("office_structure", "Conteúdo OLE incompatível com a extensão Office.")


def _validate_uploaded_file_content(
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
        _check_office_parts(raw, ext_norm)
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    if ext_norm == ".xlsx":
        validate_safe_zip_bytes(raw, required_entries={"[Content_Types].xml", "xl/workbook.xml"})
        _check_office_parts(raw, ext_norm)
        return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if ext_norm == ".xlsm":
        validate_safe_zip_bytes(raw, required_entries={"[Content_Types].xml", "xl/workbook.xml"})
        raise HTTPException(400, "Não envie planilhas com macros. Use XLSX.")
    if ext_norm == ".odt":
        validate_safe_zip_bytes(raw, required_entries={"mimetype", "content.xml"})
        _check_office_parts(raw, ext_norm)
        return "application/vnd.oasis.opendocument.text"
    if ext_norm == ".zip":
        validate_safe_zip_bytes(raw)
        return "application/zip"
    if ext_norm in (".doc", ".xls"):
        return _validate_legacy_office(raw, ext_norm)
    if ext_norm == ".dwg":
        if len(raw) < 128 or not re.match(rb"AC10[0-9]{2}\x00{5}", raw):
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: cabeçalho AutoCAD DWG (AC10xx) não reconhecido.",
            )
        return "application/acad"
    if ext_norm == ".dxf":
        sample = raw[:1024].decode("latin-1", errors="ignore").upper()
        if "<SCRIPT" in sample or "<HTML" in sample:
            raise HTTPException(status_code=400, detail="Arquivo DXF contém marcação HTML/script proibida.")
        if (not re.search(r"(?m)^ *0\s+SECTION\s+2\s+[A-Z]+", sample)
                or not re.search(rb"0\s+ENDSEC\s+0\s+EOF\s*$", raw[-1024:])):
            raise HTTPException(
                status_code=400,
                detail="Arquivo inválido: estrutura textual CAD DXF não reconhecida.",
            )
        return "application/dxf"

    raise HTTPException(
        status_code=400,
        detail=f"Tipo de arquivo não suportado para validação segura ({ext_norm or 'sem extensão'}).",
    )


def validate_uploaded_file_content(ext: str, raw: bytes, *, max_pdf_pages: int = MAX_PDF_PAGES_STANDARD) -> str:
    try:
        return _validate_uploaded_file_content(ext, raw, max_pdf_pages=max_pdf_pages)
    except HTTPException as exc:
        if not exc.headers:
            exc.headers = {"X-Upload-Error": "invalid_content"}
        raise
    except (ValueError, RuntimeError, LookupError, OSError, EOFError, zipfile.BadZipFile) as exc:
        raise upload_error("invalid_archive", "Documento Office ou ZIP corrompido.") from exc
