from app.services.invoice_extractor import _parse, _assess
from app.services.invoice_pipeline import Reading
from app.services.invoice_merge import build_extraction_provenance
import pytest


def parse(text):
    data = _parse("ELEKTRO\n" + text)[0]
    _assess(data, None, "pdf_text", Reading())
    return data


@pytest.mark.parametrize("number", ["***.***.***-**", "000.000.000-00", "00000000000000"])
def test_invalid_or_masked_unusable(number):
    data = parse("CPF/CNPJ: " + number)
    assert data.fields["client_document"].state != "lido"
    assert build_extraction_provenance(data)["client_document"].estado == "bloqueado"


def test_mail_not_site():
    data = parse("ENDERECO DE CORRESPONDENCIA: RUA FICTICIA, 0")
    assert data.mailing_address and not data.installation_address
    assert "correspondência" in data.fields["installation_address"].reason


def test_conflicting_pair():
    data = parse("CLASSE: B3 - RESIDENCIAL")
    for key in ("consumer_class", "subgroup"):
        assert data.fields[key].state == "revisar"
        assert build_extraction_provenance(data)[key].estado == "bloqueado"


def test_history_window():
    rows = ["MAR.23 999 31", "FEV.23 1.234 28", "JAN.23 500 31"] + [
        f"{m}.22 200 30" for m in "DEZ NOV OUT SET AGO JUL JUN MAI ABR MAR FEV JAN".split()
    ]
    data = parse("REFERENCIA: 02/2023\nHISTORICO DE CONSUMO\n" + "\n".join(rows))
    hist = data.consumption_history
    assert len(hist) == 12 and hist[0].month == "FEV/23" and hist[0].kwh == 1234
    assert hist[-1].month == "MAR/22" and all(m.origin == "lido" for m in hist)


def test_days_are_not_consumption():
    data = parse(
        "REFERENCIA: 02/2023\nJAN.23 31\nHISTORICO DE CONSUMO\nFEV.23 330 28\nTRIBUTOS\nDEZ.22 444 30"
    )
    assert [(m.month, m.kwh) for m in data.consumption_history if m.origin == "lido"] == [("FEV/23", 330)]
    assert data.consumption_history[-1].month == "MAR/22"


def test_different_values_are_offered():
    a, b = parse("UC: 90000000"), parse("UC: 80000000")
    _assess(a, b, "ocr_hybrid", Reading(engines=["pp", "tess"]))
    assert a.fields["uc_number"].alternative == "80000000"
