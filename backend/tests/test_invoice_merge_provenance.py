"""Testes TDD da Tarefa 3 — proveniência por campo, estimativas, diff e merge sem sobrescrita."""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import settings
from app.main import app
from app.schemas.extraction import ExtractedInvoiceData
from app.schemas.sizing import MonthlyConsumptionItem
from app.services.equipment_library import ensure_default_equipment_library
from app.services.invoice_extractor import generate_sample_invoice_pdf
from app.services.invoice_merge import build_extraction_provenance
from _project_version import url_version_headers

CREATE_HEADERS = {"X-Declaracao": "dados-cliente-v1"}
EXTRACT_HEADERS = {"X-Declaracao": "dados-cliente-v1+leitura-automatica-v1"}


@pytest.fixture
def env(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path}/merge_test.db", connect_args={"check_same_thread": False})
    database.Base.metadata.create_all(engine)

    def get_session():
        with Session(engine, autoflush=False) as db:
            yield db

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "private_storage_dir", str(tmp_path / "private"))
        patch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
        patch.setitem(app.dependency_overrides, database.get_db, get_session)
        with Session(engine) as db:
            ensure_default_equipment_library(db)

        c1 = TestClient(app)
        assert c1.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Solar Tenant A",
                "nome_usuario": "Eng. A",
                "email": f"a-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        ).status_code == 201

        c2 = TestClient(app)
        assert c2.post(
            "/api/v1/auth/register",
            headers={"X-Declaracao": "privacidade-v1"},
            json={
                "nome_empresa": "Solar Tenant B",
                "nome_usuario": "Eng. B",
                "email": f"b-{uuid4().hex[:6]}@example.org",
                "password": "SolarPassword123!",
            },
        ).status_code == 201

        yield c1, c2
        c1.close()
        c2.close()
    engine.dispose()


def _create_project(client: TestClient, **overrides) -> dict:
    payload = {
        "client_name": "Titular Manual Confirmado",
        "client_document": "390.533.447-05",
        "installation_address": "Rua Manual, 10 - Centro, Presidente Prudente - SP",
        "utility_company": "Energisa Sul-Sudeste",
        "connection_type": "Bifásico",
        "tariff_brl_kwh": 0.91,
        "consumption_history": [{"month": "JAN/26", "kwh": 500}],
        "module_count_override": 8,
    }
    payload.update(overrides)
    res = client.post("/api/v1/projects", headers=CREATE_HEADERS, json=payload)
    assert res.status_code == 201, res.text
    return res.json()


def test_provenance_marks_defaults_and_estimates_honestly():
    extracted = ExtractedInvoiceData(
        utility_company="Energisa Sul-Sudeste",
        uc_number="",
        consumer_class="",
        subgroup="",
        nominal_voltage="",
        connection_type=None,
        connection_type_is_default=True,
        tariff_brl_kwh=0.92,
        tariff_type="padrao",
        consumption_history=[
            MonthlyConsumptionItem(month="JAN/26", kwh=450.0, origin="estimado")
        ],
        manual_reading_required=True,
    )
    prov = build_extraction_provenance(extracted, method="manual_fallback", attachment_id="att-1")
    assert prov["connection_type"].origem == "padrao"
    assert prov["connection_type"].estado == "estimado"
    assert prov["connection_type"].confianca == 0.0
    assert prov["tariff_brl_kwh"].origem == "padrao"
    assert prov["tariff_brl_kwh"].estado == "estimado"
    assert prov["tariff_brl_kwh"].confianca == 0.0
    assert prov["consumption_history"].origem == "padrao"
    assert prov["consumption_history"].estado == "estimado"
    assert prov["uc_number"].estado == "estimado"
    assert prov["utility_company"].anexo_id == "att-1"
    assert prov["utility_company"].versao_extrator == "invoice_parser_v2"


def test_extraction_endpoint_returns_field_provenance(env):
    c1, _ = env
    pdf_bytes, filename = generate_sample_invoice_pdf("energisa_ess_bifasico")
    res = c1.post(
        "/api/v1/extraction/invoice",
        headers=EXTRACT_HEADERS,
        files={"file": (filename, pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert "field_provenance" in body
    prov = body["field_provenance"]
    assert prov["uc_number"]["valor"] == "102938475"
    assert prov["uc_number"]["origem"] == "fatura"
    assert prov["uc_number"]["confianca"] >= 0.75
    assert prov["consumer_class"]["valor"] == "B1 — Residencial"
    assert prov["tariff_brl_kwh"]["origem"] == "fatura"
    assert prov["tariff_brl_kwh"]["estado"] == "candidato"


def test_preview_and_apply_merge_protects_manual_confirmed_and_fills_empty(env):
    c1, _ = env
    proj = _create_project(c1)
    pid = proj["id"]

    # Usuário já confirmou endereço manualmente -> não deve ser sobrescrito silenciosamente
    pdf_bytes, filename = generate_sample_invoice_pdf("energisa_ess_bifasico")
    prev_res = c1.post(
        f"/api/v1/projects/{pid}/invoice/preview-merge",
        headers=EXTRACT_HEADERS,
        files={"file": (filename, pdf_bytes, "application/pdf")},
    )
    assert prev_res.status_code == 200, prev_res.text
    preview = prev_res.json()
    assert preview["wrong_bill_alerts"] == []
    diffs = {d["campo"]: d for d in preview["diffs"]}
    # Campos vazios na ficha do projeto são preenchíveis como candidato
    assert diffs["uc_number"]["acao_sugerida"] == "preencher_candidato"
    assert diffs["consumer_class"]["acao_sugerida"] == "preencher_candidato"
    assert diffs["nominal_voltage"]["acao_sugerida"] == "preencher_candidato"
    # Nome/endereço já existentes exigem escolha (não sobrescreve silenciosamente)
    assert diffs["client_name"]["acao_sugerida"] == "exigir_escolha"
    assert diffs["installation_address"]["acao_sugerida"] == "exigir_escolha"

    # Aplica sem escolher sobrescrever nome/endereço -> mantém nome/endereço e preenche UC/classe/tensão/tarifa/histórico
    apply_res = c1.post(
        f"/api/v1/projects/{pid}/invoice/apply-merge", headers=url_version_headers(c1, f"/api/v1/projects/{pid}/invoice/apply-merge"),
        json={
            "extracted": preview["extracted"],
            "field_provenance": preview["field_provenance"],
            "attachment": preview["attachment"],
            "decisions": [{"campo": "client_name", "escolha": "manter_atual"}],
        },
    )
    assert apply_res.status_code == 200, apply_res.text
    applied = apply_res.json()
    assert "uc_number" in applied["updated_fields"]
    assert "consumer_class" in applied["updated_fields"]
    assert "client_name" in applied["kept_fields"]
    assert "installation_address" in applied["pending_divergences"]

    refetched = c1.get(f"/api/v1/projects/{pid}").json()
    assert refetched["client_name"] == "Titular Manual Confirmado"
    assert refetched["installation_address"] == "Rua Manual, 10 - Centro, Presidente Prudente - SP"
    assert refetched["homologation_config"]["uc_number"] == "102938475"
    assert refetched["homologation_config"]["consumer_class"] == "B1 — Residencial"
    assert refetched["homologation_config"]["grid_voltage"] == "127/220"


def test_wrong_bill_alerts_for_uc_document_and_utility_mismatch(env):
    c1, _ = env
    proj = _create_project(
        c1,
        client_document="529.982.247-25",
        utility_company="CPFL Paulista",
    )
    pid = proj["id"]
    assert c1.put(
        f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(c1, f"/api/v1/projects/{pid}/homologation/config"),
        json={"uc_number": "999888777"},
    ).status_code == 200

    pdf_bytes, filename = generate_sample_invoice_pdf("energisa_ess_bifasico")
    prev_res = c1.post(
        f"/api/v1/projects/{pid}/invoice/preview-merge",
        headers=EXTRACT_HEADERS,
        files={"file": (filename, pdf_bytes, "application/pdf")},
    )
    assert prev_res.status_code == 200
    alerts = {a["codigo"]: a for a in prev_res.json()["wrong_bill_alerts"]}
    assert "UC_DIVERGENTE" in alerts
    assert "DOCUMENTO_DIVERGENTE" in alerts
    assert "DISTRIBUIDORA_DIVERGENTE" in alerts

    # Sem confirmar fatura divergente, apply-merge recusa com 422
    preview = prev_res.json()
    blocked = c1.post(
        f"/api/v1/projects/{pid}/invoice/apply-merge", headers=url_version_headers(c1, f"/api/v1/projects/{pid}/invoice/apply-merge"),
        json={
            "extracted": preview["extracted"],
            "field_provenance": preview["field_provenance"],
            "decisions": [{"campo": "uc_number", "escolha": "usar_lido"}],
            "confirmar_fatura_divergente": False,
        },
    )
    assert blocked.status_code == 422


def test_estimate_never_replaces_existing_real_data(env):
    c1, _ = env
    proj = _create_project(c1, tariff_brl_kwh=0.89, connection_type="Trifásico")
    pid = proj["id"]

    # Fatura ilegível/incompleta só traz estimativas -> não substitui tarifa nem ligação
    extracted = ExtractedInvoiceData(
        utility_company="Energisa Sul-Sudeste",
        connection_type=None,
        connection_type_is_default=True,
        tariff_brl_kwh=0.92,
        tariff_type="padrao",
        consumption_history=[MonthlyConsumptionItem(month="JAN/26", kwh=450.0, origin="estimado")],
        manual_reading_required=True,
    )
    prov = build_extraction_provenance(extracted, method="manual_fallback")
    res = c1.post(
        f"/api/v1/projects/{pid}/invoice/apply-merge", headers=url_version_headers(c1, f"/api/v1/projects/{pid}/invoice/apply-merge"),
        json={
            "extracted": extracted.model_dump(),
            "field_provenance": {k: v.model_dump() for k, v in prov.items()},
            "decisions": [
                {"campo": "tariff_brl_kwh", "escolha": "usar_lido"},
                {"campo": "connection_type", "escolha": "usar_lido"},
            ],
        },
    )
    assert res.status_code == 200
    after = c1.get(f"/api/v1/projects/{pid}").json()
    assert after["tariff_brl_kwh"] == 0.89
    assert after["connection_type"] == "Trifásico"


def test_invoice_merge_enforces_tenant_isolation(env):
    c1, c2 = env
    proj = _create_project(c1)
    pid = proj["id"]
    pdf_bytes, filename = generate_sample_invoice_pdf("energisa_ess_bifasico")
    prev = c2.post(
        f"/api/v1/projects/{pid}/invoice/preview-merge",
        headers=EXTRACT_HEADERS,
        files={"file": (filename, pdf_bytes, "application/pdf")},
    )
    assert prev.status_code == 403
    app_res = c2.post(
        f"/api/v1/projects/{pid}/invoice/apply-merge", headers={"X-Project-Version": "1"},
        json={"extracted": {}, "decisions": []},
    )
    assert app_res.status_code == 403


def test_preview_tampering_and_manual_patch(env):
    c, _ = env
    p = _create_project(c, uc_number="111222333")
    url = "/api/v1/projects/" + p["id"]
    result = c.patch(url, headers=url_version_headers(c, url), json={"uc_number": "102938475", "client_name": "Novo Titular"})
    assert result.status_code == 200, result.text
    meta = result.json()["homologation_config"]["provenance_v1"]["uc_number"]
    assert (meta["valor_anterior"], meta["valor"], meta["origem"], meta["estado"]) == (
        "111222333", "102938475", "manual", "confirmado")
    assert meta["confirmado_por"] and meta["confirmado_em"]
    pdf, name = generate_sample_invoice_pdf("energisa_ess_bifasico")
    preview = c.post(url+"/invoice/preview-merge", headers=EXTRACT_HEADERS,
                     files={"file": (name, pdf, "application/pdf")}).json()
    assert preview["field_provenance"]["uc_number"]["valor"] == "102938475"
    preview["field_provenance"]["client_name"].update(estado="confirmado", confianca=1, origem="manual")
    preview["decisions"] = [{"campo":"client_name","escolha":"usar_lido"}]
    assert c.post(url+"/invoice/apply-merge", headers=url_version_headers(c, url+"/invoice/apply-merge"), json=preview).status_code == 422
    assert c.get(url).json()["client_name"] == "Novo Titular"


def test_invalid_creation_provenance(env):
    c, _ = env
    for invalid in ({"estado": "confirmado"}, {"confianca": 3}, "invalido"):
        payload = dict(client_name="Teste", installation_address="Rua Manual, 123, Centro",
                       utility_company="Energisa Sul-Sudeste", connection_type="Bifásico",
                       tariff_brl_kwh=.9, consumption_history=[{"month":"JAN/26","kwh":500}],
                       field_provenance={"uc_number": invalid})
        assert c.post("/api/v1/projects", headers=CREATE_HEADERS, json=payload).status_code == 422


def test_native_pdf_does_not_reserve_ocr_and_denial_leaves_no_file(env, monkeypatch):
    from fastapi import HTTPException
    from app.services import quota_service
    from io import BytesIO
    from PIL import Image

    client, _ = env
    pid = _create_project(client)["id"]
    monkeypatch.setattr("app.services.invoice_pipeline.enabled",lambda:True)
    def deny(*args, **kwargs):
        raise HTTPException(429, "OCR indisponível")
    monkeypatch.setattr(quota_service, "enforce_operation_quota", deny)
    url = f"/api/v1/projects/{pid}/invoice/preview-merge"
    pdf, name = generate_sample_invoice_pdf("energisa_ess_bifasico")
    assert client.post(url, headers=EXTRACT_HEADERS, files={"file":(name,pdf,"application/pdf")}).status_code == 200
    root = Path(settings.private_storage_dir)
    files = {f for f in root.rglob("*") if f.is_file()}
    img = BytesIO()
    Image.new("RGB", (25,25)).save(img, "PNG")
    assert client.post(url, headers=EXTRACT_HEADERS, files={"file":("f.png",img.getvalue(),"image/png")}).status_code == 429
    assert files == {f for f in root.rglob("*") if f.is_file()}


def test_signed_create_roundtrip_browser_numbers(env):
    import json
    c, _ = env
    pdf, name = generate_sample_invoice_pdf("energisa_ess_bifasico")
    response = c.post("/api/v1/extraction/invoice", headers=EXTRACT_HEADERS,
                      files={"file": (name, pdf, "application/pdf")})
    preview = json.loads(response.content, parse_float=lambda n: int(float(n)) if float(n).is_integer() else float(n))
    project = _create_project(c, uc_number=preview["extracted"]["uc_number"],
                              field_provenance=preview["field_provenance"], attachments=[preview["attachment"]])
    assert project["homologation_config"]["provenance_v1"]["uc_number"]["origem"] == "fatura"


def test_empty_voltage_is_absent_not_invalid_config(env):
    c, _ = env
    project = _create_project(c, grid_voltage="")
    assert c.get("/api/v1/projects/" + project["id"] + "/homologation").status_code == 200


def test_preview_bound_to_tenant_project_attachment_and_expiration(monkeypatch):
    from fastapi import HTTPException
    from app.schemas.extraction import UploadedFileRef
    from app.services import invoice_merge as merge
    from types import SimpleNamespace

    ref = UploadedFileRef(original_filename="conta.pdf", stored_filename="arquivo.pdf",
                          content_type="application/pdf", file_size=10, file_url="", storage_key="rascunho")
    clock = SimpleNamespace(time=lambda: 500)
    monkeypatch.setattr(merge, "time", clock)
    merge.sign_preview("a", "p", ref, {}, "pdf_text")
    assert merge.verify_preview("a", "p", ref, {}) == "pdf_text"
    other = ref.model_copy(update={"storage_key": "outro"})
    for tenant, project, attachment in (("b", "p", ref), ("a", "q", ref), ("a", "p", other)):
        with pytest.raises(HTTPException) as exc:
            merge.verify_preview(tenant, project, attachment, {})
        assert exc.value.status_code == 422
    clock.time = lambda: 2300
    with pytest.raises(HTTPException) as exc:
        merge.verify_preview("a", "p", ref, {})
    assert exc.value.status_code == 422


def test_timeout_refunded(env, monkeypatch):
    from app.services import invoice_pipeline
    from PIL import Image
    import io

    client, _ = env
    monkeypatch.setattr(invoice_pipeline, "enabled", lambda: True)
    monkeypatch.setattr(invoice_pipeline, "execute", lambda *a: {"error": "ocr_timeout"})
    monkeypatch.setattr(settings, "quota_free_ocr_daily", 1)
    buf = io.BytesIO()
    Image.new("RGB", (40, 40)).save(buf, "PNG")
    for _ in range(2):
        response = client.post(
            "/api/v1/extraction/invoice",
            headers=EXTRACT_HEADERS,
            files={"file": ("test.png", buf.getvalue(), "image/png")},
        )
        assert response.status_code == 200
        assert "ocr_timeout" in response.json()["extracted"]["codes"]


def test_signed_creation_requires_review_and_rejects_mask(env):
    from test_invoice_hybrid import fixture

    client, _ = env
    bill = client.post(
        "/api/v1/extraction/invoice",
        headers=EXTRACT_HEADERS,
        files={"file": ("teste.pdf", fixture("digital")[0], "application/pdf")},
    ).json()
    values = bill["extracted"]
    assert values["fields"]["consumption_history"]["state"] == "revisar"
    payload = {
        k: values[k]
        for k in (
            "client_name",
            "installation_address",
            "utility_company",
            "connection_type",
            "consumption_history",
        )
    }
    payload.update(
        attachments=[bill["attachment"]], field_provenance=bill["field_provenance"], tariff_brl_kwh=0.83
    )

    def create(**changes):
        return client.post("/api/v1/projects", headers=CREATE_HEADERS, json={**payload, **changes})

    assert create().status_code == 422
    payload["invoice_acceptances"] = ["consumption_history", "client_document"]
    assert create(client_document=values["client_document"]).status_code == 422
    assert create(tariff_brl_kwh=values["tariff_brl_kwh"]).status_code == 422
    assert (
        create(
            consumption_history=[dict(m, origin="lido") for m in values["consumption_history"]]
        ).status_code
        == 422
    )
    assert create().status_code == 201


def test_merge_rejects_split_pair_and_keeps_estimated_months(env):
    from test_invoice_hybrid import fixture

    client, _ = env
    pid = _create_project(client)["id"]
    url = f"/api/v1/projects/{pid}/invoice/"
    preview = client.post(
        url + "preview-merge",
        headers=EXTRACT_HEADERS,
        files={"file": ("teste.pdf", fixture("digital")[0], "application/pdf")},
    ).json()
    assert "client_document" not in {d["campo"] for d in preview["diffs"]}
    payload = {k: preview[k] for k in ("extracted", "attachment", "field_provenance")}

    def apply(**choices):
        return client.post(
            url + "apply-merge",
            headers=url_version_headers(client, url + "apply-merge"),
            json={
                **payload,
                "confirmar_fatura_divergente": True,
                "decisions": [{"campo": key, "escolha": choice} for key, choice in choices.items()],
            },
        )

    assert apply(consumer_class="usar_lido", subgroup="manter_atual").status_code == 422
    response = apply(client_document="usar_lido", consumption_history="confirmar_candidato")
    assert response.status_code == 200
    assert "client_document" not in response.json()["updated_fields"]
    proj = client.get(f"/api/v1/projects/{pid}").json()
    assert proj["homologation_config"]["provenance_v1"]["consumption_history"]["estado"] != "confirmado"
    assert sum(m["origin"] == "estimado" for m in proj["consumption_history"]) == 9
