"""Operações exclusivas do processo isolado, sem OCR e sem acesso à rede."""

import io

import pypdfium2 as pdf
from pypdf import PdfReader, PdfWriter
from fastapi import HTTPException

from app.core.file_security import validate_pdf_bytes

MAX_PAGES = 15
MAX_BYTES = 15 << 20
MAX_IMAGES = 64
MAX_IMAGE_BYTES = 64 << 20
MAX_OBJECTS = 30000
MAX_DEPTH = 12
MAX_OUTPUT = 48 << 20


def inspect(data, native):
    if not data.startswith(b"%PDF-") or len(data) > MAX_BYTES:
        return {"error": "invalid"}
    try:
        return _inspect(data, native)
    except HTTPException as exc:
        reason = (exc.headers or {}).get("X-Upload-Error")
        return {"error": reason if reason in ("pdf_active", "pdf_encrypted") else "invalid"}
    except MemoryError:
        raise
    except Exception:
        # PDF truncado/corrompido é "invalid", não "ocr_unavailable":
        # preservar o reason real sem vazar detalhe interno (bug 6).
        return {"error": "invalid"}


def _inspect(data, native):
    with pdf.PdfDocument(data) as doc:
        if not 1 <= len(doc) <= MAX_PAGES:
            return {"error": "pages"}
        # Mesmo filtro de conteúdo ativo da aplicação, agora sob os limites do worker.
        validate_pdf_bytes(data, max_pages=MAX_PAGES)
        pages = []
        images = decoded = objects = words = 0
        for page in doc:
            w, h = page.get_size()
            if not (1 <= w <= 5000 and 1 <= h <= 5000 and w * h * 4 <= 25000000):
                return {"error": "dimensions"}
            # Conta cada ocorrência, inclusive imagens inline e formulários aninhados.
            # Não materializa pixels. Orça a expansão em RGBA antes de qualquer leitura.
            for obj in page.get_objects(max_depth=MAX_DEPTH):
                objects += 1
                if objects > MAX_OBJECTS or (
                    obj.type == pdf.raw.FPDF_PAGEOBJ_FORM and obj.level >= MAX_DEPTH - 1
                ):
                    return {"error": "complexity"}
                if obj.type != pdf.raw.FPDF_PAGEOBJ_IMAGE:
                    continue
                images += 1
                if images > MAX_IMAGES:
                    return {"error": "images"}
                width, height = obj.get_px_size()
                decoded += width * height * 4
                if min(width, height) < 1 or max(width, height) > 16000 or decoded > MAX_IMAGE_BYTES:
                    return {"error": "decoded_limit"}
            boxes = native(page)
            words += len(boxes)
            if words > 20000:
                return {"error": "complexity"}
            pages.append(boxes)
            page.close()
        if not images and not words:
            return {"error": "empty"}
        return {"pages": pages, "images": images}


def insert(data, position):
    """O pai fornece um PDF já montado, sem a ART. Somente o filho abre o anexo."""
    length = int.from_bytes(data[:4], "big")
    if not 0 < length <= MAX_BYTES or len(data) > MAX_OUTPUT:
        raise ValueError
    raw = data[4 : 4 + length]
    validate_pdf_bytes(raw, max_pages=MAX_PAGES)
    original = PdfReader(io.BytesIO(raw), strict=True)
    writer = PdfWriter(clone_from=io.BytesIO(data[4 + length :]))
    for index, page in enumerate(original.pages):
        writer.insert_page(page, position + index)
    out = io.BytesIO()
    writer.write(out)
    if out.tell() > MAX_OUTPUT:
        raise ValueError
    return out.getvalue()
