"""Anexo III · medidas em pontos, referidas ao canto superior esquerdo do PDF."""

import re
from decimal import Decimal
from io import BytesIO

from fastapi import HTTPException
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from . import template

BOX = {"Cadastro": 181, "Descadastramento": 337, "Alteração": 463}
ROWS = (255.89, 284.21, 312.65, 341.09, 369.41, 397.85, 426.31)
COLS = (48, 114, 238.61, 336.43, 512.86, 554.86)
MONTHS = [
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
]


def digits(text):
    return re.sub(r"[ ./()\-]", "", text or "")


def valid_id(doc):
    if not re.fullmatch(r"[0-9]{11}|[0-9]{14}", doc) or len(set(doc)) == 1:
        return False
    for n in (len(doc) - 2, len(doc) - 1):
        total = sum(
            int(ch) * (2 + (n - i - 1) % (10 if len(doc) == 11 else 8)) for i, ch in enumerate(doc[:n])
        )
        if int(doc[n]) != (11 - total % 11) % 10:
            return False
    return True


def allocation_summary(percentages):
    """Anexo III · mesmo critério exato para folha oficial e estudo ESS."""
    total = Decimal(0)
    errors = []
    for i, value in enumerate(percentages, 1):
        pct = Decimal(str(value))
        if pct <= 0 or pct != pct.quantize(Decimal("0.01")):
            errors.append(f"Beneficiária {i} · use percentual positivo com até duas casas decimais.")
        total += pct
    if total > 100:
        errors.append("A soma dos percentuais supera 100%.")
    return 100 - total, errors


def checks(project, cfg):
    f = cfg.official_forms
    items = cfg.credit_allocations
    errors = []
    if not items:
        if cfg.remote_self_consumption or f.modality != "local":
            errors.append("Informe as beneficiárias ou selecione compensação local.")
        return errors
    if not cfg.remote_self_consumption or f.modality not in ("remoto", "compartilhada", "multiplas"):
        errors.append("Ative o rateio e confira a modalidade de compensação.")
    if not f.same_area:
        errors.append("Confirme que todas as UCs estão na mesma área de concessão.")
    if f.modality in ("compartilhada", "multiplas") and not f.solidarity:
        errors.append("Confirme o instrumento jurídico de solidariedade.")
    if f.request not in BOX:
        errors.append("Selecione cadastro, descadastramento ou alteração.")
    if not f.signing_city or not f.signing_date:
        errors.append("Preencha cidade e data de assinatura.")
    owner = digits(project.client_document)
    if not valid_id(owner) or not project.client_name.strip():
        errors.append("Confira titular e CPF/CNPJ da UC geradora.")
    if not re.fullmatch(r"[0-9]+", cfg.uc_number.strip()):
        errors.append("Informe o código numérico da UC geradora.")
    if not re.fullmatch(r"[0-9]{10,11}", digits(f.phone)) or (
        f.business_phone and not re.fullmatch(r"[0-9]{10,11}", digits(f.business_phone))
    ):
        errors.append("Confira o telefone residencial e, se houver, o comercial.")
    seen = {cfg.uc_number.strip().lstrip("0")}
    for i, row in enumerate(items, 1):
        doc = digits(row.document)
        where = f"Beneficiária {i} · "
        uc = row.uc_number.strip().lstrip("0")
        if not re.fullmatch(r"[0-9]+", uc) or uc in seen:
            errors.append(where + "UC inválida ou repetida.")
        seen.add(uc)
        if not valid_id(doc) or not row.holder_name.strip() or not row.address.strip():
            errors.append(where + "confira titular, CPF/CNPJ e endereço completo.")
        elif (
            f.modality == "remoto"
            and doc != owner
            and not (len(owner) == len(doc) == 14 and owner[:8] == doc[:8])
        ):
            errors.append(where + "titularidade incompatível com autoconsumo remoto.")
    _, percentage_errors = allocation_summary(row.percentage for row in items)
    return errors + percentage_errors


def _write(c, value, left, right, center, lines=1):
    words = value.split()
    try:
        value.encode("cp1252")
    except UnicodeError:
        raise HTTPException(422, "Anexo III · caractere não suportado na impressão.") from None
    width = right - left - 5
    for size in (9, 8.5, 8, 7.5, 7, 6.5, 6):
        rows = [""]
        for word in words:
            line = (rows[-1] + " " + word).strip()
            if stringWidth(line, "Helvetica", size) > width:
                rows.append(word)
            else:
                rows[-1] = line
        if len(rows) <= lines and all(stringWidth(r, "Helvetica", size) <= width for r in rows):
            c.setFont("Helvetica", size)
            for i, line in enumerate(rows):
                y = 842.04 - center - size * 0.34 + ((len(rows) - 1) / 2 - i) * size * 1.12
                c.drawCentredString((left + right) / 2, y, line)
            return
    raise HTTPException(422, "Anexo III · reduza o texto que excede a largura da célula.")


def generate(project, cfg):
    from app.services.canonical_source import resolve_energisa_effective_forms

    cfg = resolve_energisa_effective_forms(project, cfg)
    problems = checks(project, cfg)
    if problems:
        raise HTTPException(422, "Anexo III · " + " ".join(problems))
    items = cfg.credit_allocations
    if not items:
        return None
    f = cfg.official_forms
    raw = template("pdf")
    output = PdfWriter()

    def overlay(idx, paint, partial=False):
        page = PdfReader(BytesIO(raw)).pages[idx]
        buf = BytesIO()
        c = Canvas(buf, pagesize=(595.32, 842.04))
        paint(c)
        c.save()
        if partial:
            # O recorte sozinho deixa as declarações ocultas na extração de texto.
            # Este modelo usa matrizes de texto absolutas em pontos (operador Tm).
            stream = page.get_contents()
            kept = []
            visible = True
            for args, op in stream.operations:
                if op == b"Tm":
                    visible = float(args[5]) >= 842.04 - 434
                if visible or op not in (b"Tj", b"TJ"):
                    kept.append((args, op))
            stream.operations = kept
            page[NameObject("/Contents")] = stream
            page.cropbox.lower_left = (0, 842.04 - 434)
            base = output.add_blank_page(595.32, 842.04)
            base.merge_page(page)
        else:
            base = output.add_page(page)
        base.merge_page(PdfReader(BytesIO(buf.getvalue())).pages[0])

    for start in range(0, len(items), 6):

        def table(c, start=start):
            x = BOX[f.request]
            _write(c, "X", x - 10, x + 10, 112)
            _write(c, cfg.uc_number.strip(), 412, 482, 153)
            for i, row in enumerate(items[start : start + 6]):
                values = (
                    row.uc_number,
                    row.holder_name,
                    digits(row.document),
                    row.address,
                    f"{row.percentage:.2f}".replace(".", ",") + "%",
                )
                for j, value in enumerate(values):
                    _write(
                        c, value, COLS[j], COLS[j + 1], (ROWS[i] + ROWS[i + 1]) / 2, 3 if j in (1, 3) else 1
                    )

        overlay(0, table, start + 6 < len(items))

    def holder(c):
        doc = digits(project.client_document)
        _write(c, project.client_name, 76, 519, 422, 2)
        _write(c, doc, 76 if len(doc) == 11 else 290, 289 if len(doc) == 11 else 519, 457)
        _write(c, f.phone, 76, 289, 493)
        if f.business_phone:
            _write(c, f.business_phone, 290, 519, 493)
        dt = f.signing_date
        for left, right, value in (
            (167, 250, f.signing_city),
            (254, 276, str(dt.day)),
            (291, 356, MONTHS[dt.month - 1]),
            (371, 404, str(dt.year)),
        ):
            _write(c, value, left, right, 546)

    overlay(1, holder)
    buf = BytesIO()
    output.write(buf)
    return buf.getvalue()
