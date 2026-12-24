"""Testes TDD da Tarefa 2 — extração de UC, dados tarifários, endereços estruturados e origem de histórico/tarifa."""
from __future__ import annotations

import asyncio
import io
import pytest
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.services.invoice_extractor import extract_invoice_data, generate_sample_invoice_pdf
from app.services.invoice_parser import (
    detect_class_and_subgroup,
    detect_consumption_history_with_origins,
    detect_nominal_voltage,
    detect_reference_month,
    detect_tariff_with_type,
    detect_uc_number,
    parse_structured_address,
    validate_uc_format,
)


def _pdf_from_lines(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    pdf.setFont("Helvetica", 10)
    y = A4[1] - 60
    for line in lines:
        pdf.drawString(45, y, line)
        y -= 18
    pdf.showPage()
    pdf.save()
    return buf.getvalue()


def test_extract_energisa_ess_sample_pdf_complete():
    pdf_bytes, filename = generate_sample_invoice_pdf("energisa_ess_bifasico")
    extracted, status, method, confidence, warnings, _preview = asyncio.run(
        extract_invoice_data(
            raw_bytes=pdf_bytes,
            filename=filename,
            content_type="application/pdf",
            local_only=True,
        )
    )
    assert status == "success"
    assert method == "pdf_text"
    assert confidence >= 75
    assert extracted.utility_company == "Energisa Sul-Sudeste"
    assert extracted.uc_number == "102938475"
    assert extracted.uc_valid is True
    assert extracted.consumer_class == "B1 — Residencial"
    assert extracted.subgroup == "B1"
    assert extracted.nominal_voltage == "127/220"
    assert extracted.connection_type == "Bifásico"
    assert extracted.connection_type_is_default is False
    assert extracted.reference_month == "DEZ/26"
    assert extracted.tariff_type == "lida"
    assert extracted.tariff_brl_kwh == pytest.approx(0.94, abs=0.01)

    assert extracted.installation_address_structured is not None
    inst = extracted.installation_address_structured
    assert "Washington Luiz" in inst.street
    assert inst.number == "1234"
    assert inst.district == "Centro"
    assert inst.city == "Presidente Prudente"
    assert inst.state == "SP"
    assert inst.postal_code == "19010090"

    assert extracted.mailing_address_structured is not None
    mail = extracted.mailing_address_structured
    assert "XV de Novembro" in mail.street
    assert mail.city != ""
    assert mail.state == "SP"
    assert extracted.mailing_address != extracted.installation_address

    assert len(extracted.consumption_history) == 12
    assert all(item.origin == "lido" for item in extracted.consumption_history)
    assert extracted.manual_reading_required is False
    assert any("Correspondência diferente" in w for w in warnings)


def test_missing_fields_never_pretend_real_class_connection_or_tariff():
    pdf_bytes = _pdf_from_lines([
        "ENERGISA SUL-SUDESTE S.A.",
        "CONTA DE ENERGIA",
        "TITULAR: JOAO SEM CLASSE",
    ])
    extracted, status, _method, _conf, warnings, _preview = asyncio.run(
        extract_invoice_data(
            raw_bytes=pdf_bytes,
            filename="incompleta.pdf",
            content_type="application/pdf",
            local_only=True,
        )
    )
    assert status == "partial"
    assert extracted.utility_company == "Energisa Sul-Sudeste"
    assert extracted.consumer_class == ""
    assert extracted.subgroup == ""
    assert extracted.nominal_voltage == ""
    assert extracted.connection_type is None
    assert extracted.connection_type_is_default is True
    assert extracted.tariff_type == "padrao"
    assert all(item.origin == "estimado" for item in extracted.consumption_history)
    assert any("estimada" in w.lower() or "padrão" in w.lower() for w in warnings)


def test_partial_history_marks_read_vs_estimated_per_month():
    pdf_bytes = _pdf_from_lines([
        "ENERGISA SUL-SUDESTE",
        "UC: 44556677",
        "JAN/26  400 kWh",
        "FEV/26  500 kWh",
        "MAR/26  600 kWh",
    ])
    extracted, _status, _method, _conf, _warnings, _preview = asyncio.run(
        extract_invoice_data(
            raw_bytes=pdf_bytes,
            filename="parcial.pdf",
            content_type="application/pdf",
            local_only=True,
        )
    )
    assert len(extracted.consumption_history) == 12
    by_month = {m.month: m for m in extracted.consumption_history}
    assert by_month["JAN/26"].origin == "lido"
    assert by_month["JAN/26"].kwh == 400.0
    assert by_month["FEV/26"].origin == "lido"
    assert by_month["MAR/26"].origin == "lido"
    estimated_months = [m for m in extracted.consumption_history if m.origin == "estimado"]
    assert len(estimated_months) == 9


def test_tariff_calculated_when_value_and_kwh_present_without_unit_tariff():
    tariff, ttype = detect_tariff_with_type(
        "VALOR TOTAL A PAGAR: R$ 475,00\nCONSUMO FATURADO: 500 kWh\n"
    )
    assert ttype == "calculada"
    assert tariff == pytest.approx(0.95, abs=0.005)


def test_scanned_blank_pdf_flags_manual_reading_required_without_fake_extraction():
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    pdf.drawString(10, 10, "")
    pdf.showPage()
    pdf.save()
    extracted, status, method, _conf, warnings, _preview = asyncio.run(
        extract_invoice_data(
            raw_bytes=buf.getvalue(),
            filename="escaneada_ilegivel.pdf",
            content_type="application/pdf",
            local_only=True,
        )
    )
    assert status == "fallback"
    assert method == "manual_fallback"
    assert extracted.manual_reading_required is True
    assert extracted.uc_number == ""
    assert extracted.connection_type is None
    assert extracted.tariff_type == "padrao"
    assert all(item.origin == "estimado" for item in extracted.consumption_history)
    assert any("leitura manual" in w.lower() for w in warnings)


def test_png_ocr_extracts_energisa_fields_when_legible():
    img = Image.new("RGB", (1200, 420), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    lines = [
        "ENERGISA SUL-SUDESTE",
        "UNIDADE CONSUMIDORA: 99887766",
        "CLASSE: B3 COMERCIAL",
        "TENSAO NOMINAL: 127/220 V",
        "LIGACAO: TRIFASICO",
        "REFERENCIA: 11/2026",
        "TARIFA APLICADA: R$ 0,96/kWh",
        "JAN/26 820 kWh",
    ]
    for idx, line in enumerate(lines):
        draw.text((30, 30 + idx * 42), line, fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    extracted, _status, method, _conf, _warnings, _preview = asyncio.run(
        extract_invoice_data(
            raw_bytes=buf.getvalue(),
            filename="energisa_ocr.png",
            content_type="image/png",
            local_only=True,
        )
    )
    assert method in ("ocr_tesseract", "manual_fallback")
    if method == "ocr_tesseract":
        assert extracted.utility_company == "Energisa Sul-Sudeste"
        assert extracted.connection_type == "Trifásico"


def test_parsers_uc_class_voltage_reference_and_structured_address():
    uc, valid, msg = detect_uc_number("UNIDADE CONSUMIDORA (UC): 001.234.567-8\n", "Energisa Sul-Sudeste")
    assert uc == "0012345678"
    assert valid is True
    assert msg is None

    ok_bad, err_bad = validate_uc_format("12", "Energisa Sul-Sudeste")
    assert ok_bad is False
    assert err_bad

    cls_res, sub_res = detect_class_and_subgroup("TODAS AS TARIFAS\nCLASSE: RESIDENCIAL\nSUBGRUPO: B1")
    assert cls_res == "B1 — Residencial"
    assert sub_res == "B1"

    uc_trail, valid_trail, _ = detect_uc_number("UC: 12345678 12/2026", "Energisa Sul-Sudeste")
    assert uc_trail == "12345678"
    assert valid_trail is True

    cls_rur, sub_rur = detect_class_and_subgroup("CLASSIFICACAO: B2 RURAL AGROPECUARIO")
    assert cls_rur == "B2 — Rural"
    assert sub_rur == "B2"

    cls_ind, sub_ind = detect_class_and_subgroup("CLASSE: INDUSTRIAL   SUBGRUPO: B3")
    assert cls_ind == "B3 — Industrial BT"
    assert sub_ind == "B3"

    cls_none, sub_none = detect_class_and_subgroup("FATURA SEM CLASSIFICACAO INFORMADA")
    assert cls_none == ""
    assert sub_none == ""

    assert detect_nominal_voltage("TENSAO NOMINAL: 220/127 V") == "127/220"
    assert detect_nominal_voltage("REDE: 220/380 V") == "220/380"
    assert detect_nominal_voltage("FORNECIMENTO 127/254V") == "127/254"
    assert detect_nominal_voltage("SEM TENSAO DECLARADA") == ""

    assert detect_reference_month("MES DE REFERENCIA: 12/2026") == "DEZ/26"
    assert detect_reference_month("REF.: NOV/2026") == "NOV/26"
    assert detect_reference_month("SEM DATA") == ""

    addr = parse_structured_address(
        "Av. Washington Luiz, 1234, Bloco B - Centro, Presidente Prudente - SP, CEP 19010-090"
    )
    assert addr is not None
    assert addr.street == "Av. Washington Luiz"
    assert addr.number == "1234"
    assert addr.complement == "Bloco B"
    assert addr.district == "Centro"
    assert addr.city == "Presidente Prudente"
    assert addr.state == "SP"
    assert addr.postal_code == "19010090"

    hist_empty, hist_found = detect_consumption_history_with_origins("SEM CONSUMO")
    assert hist_found is False
    assert hist_empty == []


def test_no_inferred_subgroup_and_prioritize_valid_uc():
    assert detect_class_and_subgroup("Classe: Comercial") == ("Comercial", "")
    assert detect_uc_number("Código cliente: 987654321\nUC: 00000\nInstalação: 102938475")[0] == "102938475"
    assert not detect_uc_number("Código cliente: 987654321")[0]


def test_oversized_scan_not_rendered(monkeypatch):
    from types import SimpleNamespace
    from contextlib import nullcontext
    from app.services import invoice_parser
    calls = []
    page = SimpleNamespace(rect=SimpleNamespace(width=50000, height=50000),
                           get_pixmap=lambda **kw: calls.append(kw))
    monkeypatch.setattr(invoice_parser, "pymupdf", SimpleNamespace(open=lambda **kw: nullcontext([page])))
    assert invoice_parser.extract_text_from_scanned_pdf(b"pdf") == ""
    assert not calls
