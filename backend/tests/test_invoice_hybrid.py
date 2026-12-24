"""Somente dados fictícios. Nenhuma imagem de cliente."""

import asyncio
import io
import time

import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from app.services.invoice_extractor import extract_invoice_data


@pytest.fixture(autouse=True)
def kvm_profile(monkeypatch):
    from app.services import invoice_pipeline

    monkeypatch.setattr(invoice_pipeline, "enabled", lambda: True)


LINES = [
    "NEOENERGIA ELEKTRO",
    "CLASSIFICACAO: B1 - RESIDENCIAL BAIXA RENDA",
    "TIPO DE FORNECIMENTO: BIFASICO",
    "NOME DO CLIENTE: TITULAR SINTETICO",
    "CPF: ***.***.***-**",
    "NUMERO DA UNIDADE CONSUMIDORA",
    "9.000.000.000-00",
    "ENDERECO: RUA FICTICIA, 0 - TESTE, CIDADE TESTE - SP",
    "REF.: MES / ANO: 03/2026",
    "VENCIMENTO: 15/04/2026",
    "HISTORICO DE CONSUMO",
    "MAR.26    321     31",
    "FEV.26    234     28",
    "JAN.26    456     30",
]
ENERGISA_LINES = [
    "ENERGISA SUL-SUDESTE",
    "UC: 900000000000",
    "TITULAR: TITULAR SINTETICO",
    "CPF: ***.***.***-**",
    "ENDERECO DA INSTALACAO: RUA FICTICIA, 0 - TESTE, CIDADE TESTE - SP",
    "CLASSE: B1 RESIDENCIAL",
    "TIPO DE LIGACAO: BIFASICO",
    "VENCIMENTO: 15/04/2026",
    "REFERENCIA: 03/2026",
    "CONSUMO DO MES: 321 kWh",
    "HISTORICO DE CONSUMO",
    "JAN/2026 456 kWh",
    "FEV/2026 234 kWh",
    "MAR/2026 321 kWh",
]
EXPECTED = dict(
    utility_company="Neoenergia Elektro",
    uc_number="900000000000",
    client_name="TITULAR SINTETICO",
    consumer_class="Residencial",
    subgroup="B1",
    client_document="***.***.***-**",
    connection_type="Bifásico",
    installation_address=LINES[7].split(": ")[1],
    reference_month="MAR/26",
    due_date="15/04/2026",
    current_consumption_kwh=321,
    consumption_history={"JAN/26": 456, "FEV/26": 234, "MAR/26": 321},
)


def fixture(kind):
    buf = io.BytesIO()
    img = Image.new("RGB", (1200, 1540), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype("DejaVuSans.ttf", 34)
    for i, line in enumerate(LINES):
        draw.text((40, 60 + i * 98), line, font=font, fill="black")
    if kind in ("digital", "scan", "weak", "wrong", "energisa"):
        pdf = canvas.Canvas(buf, pagesize=(600, 770))
        if kind in ("scan", "weak"):
            pdf.drawImage(ImageReader(img), 0, 0, 600, 770)
            if kind == "weak":
                pdf.drawString(20, 10, "pagina")
        else:
            lines = {"wrong": ["RECEITA DE BOLO"], "energisa": ENERGISA_LINES}.get(kind, LINES)
            for i, line in enumerate(lines):
                pdf.drawString(20, 740 - i * 49, line)
        pdf.save()
        return buf.getvalue(), "pdf"
    if kind == "jpg":
        surface = Image.new("RGB", (1440, 1800), "#554936")
        shade = Image.linear_gradient("L").resize(img.size).point(lambda x: 245 - x // 4)
        surface.paste(img, (120, 100), shade)
        surface.rotate(2, fillcolor="#554936").save(buf, "JPEG", quality=48)
        return buf.getvalue(), "jpg"
    if kind == "exif":
        exif = Image.Exif()
        exif[274] = 6
        img.transpose(Image.Transpose.ROTATE_90).save(buf, "JPEG", exif=exif)
        return buf.getvalue(), "jpg"
    if kind == "dark":
        img = img.filter(ImageFilter.GaussianBlur(35)).point(lambda x: x // 20)
    img.save(buf, "PNG")
    return buf.getvalue(), "png"


@pytest.mark.parametrize(
    "kind", ["digital", "energisa", "scan", "weak", "jpg", "png", "exif", "wrong", "dark", "invalid"]
)
def test_invoice(kind):
    data, ext = fixture(kind) if kind != "invalid" else (b"invalid", "jpg")
    calls = []
    start = time.monotonic()
    result = asyncio.run(extract_invoice_data(data, "test." + ext, "", before_ocr=lambda: calls.append(1)))[0]
    fields = result.fields
    correct = 0
    for key, expected in EXPECTED.items():
        value = getattr(result, key)
        if key == "consumption_history":
            value = {v.month: v.kwh for v in value if v.origin == "lido"}
        if kind == "energisa":
            if key == "utility_company":
                expected = "Energisa Sul-Sudeste"
            if key == "consumer_class":
                expected = "B1 — Residencial"
        if kind not in ("wrong", "dark", "invalid"):
            if key == "client_document":
                assert fields[key].state in {"revisar", "nao_localizado"} and fields[key].reason
            elif key == "consumption_history":
                assert fields[key].state == "revisar" and fields[key].reason
                assert value == expected, key
            elif key == "installation_address" and value != expected:
                assert fields[key].state == "revisar" and fields[key].reason
            else:
                assert value == expected, key
                assert fields[key].state == "lido" or (fields[key].state == "revisar" and fields[key].reason)
        if value == expected:
            correct += 1
        elif fields[key].state == "lido":
            pytest.fail(f"{key} incorreto sem aviso")
        else:
            assert fields[key].reason
    print(
        kind,
        correct,
        sum(fields[k].state == "revisar" for k in EXPECTED),
        round(time.monotonic() - start, 2),
        result.peak_kib,
        result.codes,
    )
    if kind in ("invalid", "dark", "wrong"):
        assert result.codes and not result.uc_number
    elif kind in ("digital", "energisa"):
        assert correct == 12 and not calls
    else:
        assert calls == [1] and result.utility_company == "Neoenergia Elektro"
        assert "ocr_unavailable" not in result.codes
    assert fields["tariff_brl_kwh"].state == "estimado"


def test_disagreement_and_missing_engine(monkeypatch):
    from app.services import invoice_pipeline as pipeline
    from app.services.invoice_merge import build_extraction_provenance

    def execute(data, mode, page, deadline):
        number = "90000000" if mode == "pp" else "80000000"
        return dict(count=1, boxes=[[0, 0, 500, 15, "ELEKTRO UC: " + number, 0.96]])

    monkeypatch.setattr(pipeline, "execute", execute)
    data, _, method, *_ = asyncio.run(extract_invoice_data(b"\xff\xd8\xff", "test.jpg", ""))
    assert data.fields["uc_number"].state == "revisar"
    assert build_extraction_provenance(data, method=method)["uc_number"].estado == "divergente"
    monkeypatch.setattr(pipeline, "execute", lambda *a: {"error": "ocr_unavailable"})
    failed = asyncio.run(extract_invoice_data(b"\xff\xd8\xff", "test.jpg", ""))[0]
    assert "ocr_unavailable" in failed.codes


def test_limits_and_weak_anchors():
    from app.services.invoice_pipeline import useful, execute

    assert not useful("ELEKTRO UC " + "x" * 80)
    assert execute(b"", "pp", 0, 0)["error"] == "ocr_timeout"


def test_no_wrong_identity_or_history():
    from app.services.invoice_extractor import _parse

    data = _parse(
        "NEOENERGIA ELEKTRO\nNOTA: 123.456.789-00\nMEDIDOR: 00000001\nCLASSE: COMERCIAL\nVENCIMENTO: 31/02/2026\nMAR.26  330 30\nMAR.26  120 30"
    )[0]
    assert data.client_document == data.uc_number == data.due_date == data.subgroup == ""
    assert data.consumer_class == "Comercial"
    assert not [m for m in data.consumption_history if m.origin == "lido"]


def test_weak_pdf_keeps_partial_when_ocr_fails(monkeypatch):
    from app.services import invoice_pipeline as pipeline

    def execute(data, mode, page, deadline):
        if mode == "native":
            return dict(count=1, boxes=[[0, 0, 300, 20, "UC: 90000000", 1]])
        return {"error": "ocr_timeout"}

    monkeypatch.setattr(pipeline, "execute", execute)
    result = asyncio.run(extract_invoice_data(b"%PDF-", "test.pdf", ""))[0]
    assert result.uc_number == "90000000"
    assert result.fields["uc_number"].state == "revisar"
    assert "ocr_timeout" in result.codes


def test_conflicting_uc_and_elektro_columns():
    from app.services.invoice_pipeline import layout
    from app.services.invoice_extractor import _parse
    from app.services.invoice_parser import detect_uc_number

    assert detect_uc_number("UC: 90000000\nUC: 80000000")[1] is False
    columns = layout(
        [
            [400, 0, 580, 15, "VENCIMENTO", 1],
            [10, 30, 110, 45, "03/2026", 1],
            [400, 30, 500, 45, "15/04/2026", 1],
            [10, 0, 170, 15, "REF.: MES / ANO", 1],
        ]
    )
    data = _parse("ELEKTRO\n" + columns)[0]
    assert (data.due_date, data.reference_month) == ("15/04/2026", "MAR/26")


def test_elektro_tariff_and_reference():
    from app.services.invoice_extractor import _parse

    data = _parse("NEOENERGIA ELEKTRO\nTARIFA FINAL: 0,823456 R$/kWh\nCLASSE: RESIDENCIAL")[0]
    assert data.tariff_type == "lida" and data.tariff_brl_kwh == 0.823456
    assert not data.subgroup
    assert (
        _parse("NEOENERGIA ELEKTRO\nTARIFA UNIT. (R$)\nTE 0,399998\nTUSD 0,451231")[0].tariff_type == "padrao"
    )


def test_mixed_pages_reserve_per_scan_and_preserve_native(monkeypatch):
    from app.services import invoice_pipeline as pipeline

    calls = []

    def execute(data, mode, page, deadline):
        if page == 0:
            assert mode == "native"
            text = "NEOENERGIA ELEKTRO\nNOME DO CLIENTE: TITULAR SINTETICO\nUC: 90000000"
        elif mode == "native":
            text = ""
        else:
            assert calls == [1] * page
            text = "CLASSE: RESIDENCIAL"
        return dict(count=3, boxes=[[0, 0, 350, 10, text, 1]] if text else [])

    monkeypatch.setattr(pipeline, "execute", execute)
    result = asyncio.run(extract_invoice_data(b"%PDF-", "multi.pdf", "", before_ocr=lambda: calls.append(1)))[
        0
    ]
    assert result.uc_number == "90000000" and result.consumer_class == "Residencial"
    assert result.fields["uc_number"].engine == "PDF"


def test_poor_pdf_requires_real_values():
    from app.services.invoice_pipeline import useful

    assert not useful("ELEKTRO CLASSE CLIENTE UC PAGINA VENCIMENTO " + "00000000")


def test_workers_cannot_open_network():
    import subprocess, sys
    from app.services.invoice_pipeline import WORKER

    if sys.platform != "linux":
        pytest.skip("O isolamento de rede do contêiner usa seccomp no Linux")
    cmd = """import runpy,sys,socket
runpy.run_path(sys.argv[1])['isolate']()
try:
    socket.socket()
except PermissionError:
    sys.exit(0)
sys.exit(1)"""
    subprocess.run([sys.executable, "-I", "-c", cmd, str(WORKER)], check=True)


def test_elektro_labels_split_between_columns():
    from app.services.invoice_pipeline import layout
    from app.services.invoice_extractor import _parse

    # A faixa da UC ocupa duas linhas ao lado do bloco do titular.
    boxes = [
        (0, 0, 155, 12, "NEOENERGIA ELEKTRO", 1),
        (0, 20, 130, 32, "CLASSIFICACAO:", 1),
        (450, 20, 600, 32, "TIPO DE FORNECIMENTO:", 1),
        (0, 40, 260, 52, "B1 - RESIDENCIAL BAIXA RENDA", 1),
        (450, 40, 540, 52, "BIFASICO", 1),
        (0, 60, 160, 72, "NOME DO CLIENTE:", 1),
        (0, 80, 170, 92, "TITULAR SINTETICO", 1),
        (350, 80, 570, 92, "NUMERO DA UNIDADE", 1),
        (380, 100, 540, 112, "CONSUMIDORA", 1),
        (0, 120, 150, 132, "CPF: ***.***.***-**", 1),
        (360, 120, 548, 132, "9.000.000.000-00", 1),
        (0, 140, 130, 152, "ENDERECO:", 1),
        (0, 160, 475, 172, "TR FICTICIA, 0 - TESTE - CIDADE TESTE - SP", 1),
    ]
    data = _parse(layout(boxes))[0]
    assert data.uc_number == EXPECTED["uc_number"]
    assert data.client_name == EXPECTED["client_name"]
    assert data.client_document == EXPECTED["client_document"]
    assert data.connection_type == "Bifásico" and data.subgroup == "B1"
    assert data.installation_address_structured.city == "CIDADE TESTE"


def test_no_invented_class_or_title():
    from app.services.invoice_extractor import _parse

    data = _parse("ELEKTRO\nCODIGO DO CLIENTE: 0000000\nSUBGRUPO: B1")[0]
    assert data.client_name == "" and data.consumer_class == "" and data.subgroup == "B1"


def test_low_score_tesseract_is_not_confirmation():
    from app.services.invoice_pipeline import Reading
    from app.services.invoice_extractor import _parse, _assess

    text = "ELEKTRO\nUC: 90000000"
    data = _parse(text)[0]
    read = Reading(attempted=True, engines=["pp", "tess"], scores=[("9.000.000-0", 0.32)])
    _assess(data, _parse(text)[0], "ocr_hybrid", read)
    assert data.fields["uc_number"].state == "revisar"
    assert data.fields["uc_number"].confidence == 0.32
