"""ESS — fronteiras de segurança e separação de prática/decisão humana."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from test_dossier_crosscheck_manifest import EXPORT_HEADERS, _create_ess_project, env
from test_energisa_electrical_validations import _base_eng, _base_project, _codes

from app.schemas.guided_flow import EssConfirmation
from app.services.dossier_manifest import readiness_reasons
from app.services.engineering_validations import evaluate_electrical_validations
from app.services.ess_review import build_ess_review, confirmation, effective_pronto
from app.services.guided_flow_service import compute_base_fingerprint
from app.services.utility_modules import energisa_anexos, manifest_for
from _project_version import url_version_headers


@pytest.mark.parametrize(
    "grid,connection,limit",
    [
        ("127/220", "Monofásico", 8.8),
        ("127/220", "Bifásico", 17.7),
        ("127/220", "Trifásico", 75),
        ("127/254", "Monofásico", 23),
        ("127/254", "Bifásico", 23),
    ],
)
def test_limites_ess(grid, connection, limit):
    def codes(power, available):
        eng = _base_eng(inverter_power_kw=power, ac_circuit={"available_power_kw": available})
        return _codes(
            evaluate_electrical_validations(
                _base_project(connection_type=connection), eng, {"grid_voltage": grid}
            )[0]
        )

    code = "LIMITE_TABELA8_ESS" if grid == "127/254" else "LIMITE_TABELA5_ESS"
    assert code not in codes(limit, limit)
    assert code in codes(limit + 0.01, 30)
    assert "POTENCIA_DISPONIVEL_EXCEDIDA" in codes(limit, limit - 0.01)


@pytest.mark.parametrize(
    "rating,pending,hard",
    [(13, True, False), (14, True, False), (15, False, False), (24, False, False), (25, False, True)],
)
def test_gpv(rating, pending, hard):
    string = _base_eng().strings[0].model_copy(update={"fuse_spec": f"Fusível gPV {rating}A"})
    eng = _base_eng(equipment={"module_isc_a": 10, "module_max_fuse_a": 30}, strings=[string] * 3)
    blockers, pronto, _ = evaluate_electrical_validations(_base_project(), eng, {})
    assert ("FUSIVEL_GPV_COORDENACAO" in _codes(blockers)) == hard
    assert ("FUSIVEL_GPV_INSUFICIENTE" in _codes(pronto)) == pending


def test_prazos_ess():
    assert any("120 dias" in x for x in manifest_for("ESS").protocolo.prazos_criticos)
    assert manifest_for("ESS").protocolo.prazos_criticos != manifest_for("EMT").protocolo.prazos_criticos


def test_receipt_api(env, monkeypatch):
    from app.services.utility_modules import energisa

    c, engine = env
    root = "/api/v1/projects/" + _create_ess_project(c)["id"]
    url = root + "/guided-flow"

    def report():
        return c.get(url).json()["ess_review"]

    initial = report()
    post = url + "/ess-confirmations"
    data = dict(item="portal", choice="confirmar", fingerprint=initial["fingerprint"])
    assert c.post(post, headers=url_version_headers(c, post), json={**data, "by": "falso"}).status_code == 422
    assert c.post(post, headers=url_version_headers(c, post), json={**data, "fingerprint": "0" * 64}).status_code == 409
    assert c.post(post, headers=url_version_headers(c, post), json={**data, "item": "inexistente"}).status_code == 422
    assert c.post(post, headers=url_version_headers(c, post), json=data).status_code == 200
    portal = next(i for i in report()["items"] if i["id"] == "portal")
    assert portal["confirmed"] and portal["at"] and portal["by"]
    manifest = c.get(root + "/homologation/manifest").json()
    assert "fingerprint" not in manifest["ess_review"]
    assert initial["fingerprint"] not in str(manifest)
    assert report()["fingerprint"] == initial["fingerprint"]
    assert all("by" not in i for i in manifest["ess_review"]["items"])
    reasons = manifest["readiness_reasons"]
    assert any("ESS_PLACA" in r for r in reasons) and not any("ESS_PORTAL" in r for r in reasons)
    refused = c.post(root + "/homologation/dossier/zip?export_mode=pronto", headers=EXPORT_HEADERS)
    assert refused.status_code == 422 and "ESS_PLACA" in refused.text
    monkeypatch.setitem(energisa.MANIFEST, "sha256_ndu013", "a" * 64)
    changed = report()
    assert changed["revision_changed"] and changed["fingerprint"] != initial["fingerprint"]
    assert not any(i["confirmed"] for i in changed["items"])


def project(**cfg):
    return _base_project(
        homologation_config=cfg,
        art_config={},
        client_name="Teste",
        client_document="",
        installation_address="",
        sizing_details={"bom": {"values": {"ac_class": "II", "dc_class": "II"}}},
    )


def items(p, eng):
    return {i["id"]: i for i in build_ess_review(p, None, eng)["items"]}


def accept(p, eng, key, choice="confirmar", ref=None):
    report = build_ess_review(p, None, eng)
    payload = EssConfirmation(item=key, choice=choice, reference=ref, fingerprint=report["fingerprint"])
    receipt = confirmation(report, payload, "integrador-teste", "admin", "Conta de teste")
    p.homologation_config.setdefault("guided_flow", {}).setdefault("ess_confirmations", {})[key] = receipt
    return receipt


def reasons(p, eng):
    dossier = SimpleNamespace(art_review={"blocked": False}, apto_para_protocolo=True)
    cross = SimpleNamespace(passed=True, checked_fields_count=4, divergences=[])
    return readiness_reasons(p, None, dossier, eng, cross, [])


def test_somente_ess_e_faixa_tri():
    p = project(grid_voltage="127/220")
    p.connection_type = "Trifásico"
    assert "faixa_tri" not in items(p, _base_eng(inverter_power_kw=17.7))
    eng = _base_eng(inverter_power_kw=17.71)
    assert "faixa_tri" not in items(p, eng)
    assert "rede_254" in items(project(grid_voltage="127/254"), eng)
    assert "LIGACAO_ESS_254" in _codes(
        evaluate_electrical_validations(p, eng, {"grid_voltage": "127/254"})[0]
    )
    for utility in ("EMT", "CPFL Paulista", "Energisa Sergipe", ""):
        p.utility_company = utility
        assert build_ess_review(p, None, eng) is None


def test_dps_por_variante_distancia_e_ausencia():
    p = project()

    def dps(length=10, uc=275):
        return _base_eng(
            ac_circuit={"ac_spd_in_ka": 10, "ac_spd_imax_ka": 20, "ac_spd_uc_v": uc},
            dc_circuit={"dc_cable_distance_m": length},
        )

    assert "dps" not in items(p, dps())
    assert "segundo DPS" in items(p, dps(10.01))["dps"]["text"]
    eng = dps(uc=320)
    assert any("ESS_DPS" in r for r in reasons(p, eng))
    accept(p, eng, "dps")
    assert not any("ESS_DPS" in r for r in reasons(p, eng))
    missing = dps(uc=None)
    _, missing.pronto_blockers, _ = evaluate_electrical_validations(p, missing, {})
    accept(p, missing, "dps")
    assert any("DPS_PARAMETROS_AUSENTES" in r for r in reasons(p, missing))


def test_aceite_gpv_nao_remove_sobrecorrente():
    p = project()
    base = _base_eng().strings[0]
    eng = _base_eng(
        equipment={"module_isc_a": 10},
        strings=[base.model_copy(update={"fuse_spec": f"{a}A"}) for a in (14, 14, 25)],
    )
    eng.blockers, eng.pronto_blockers, _ = evaluate_electrical_validations(p, eng, {})
    assert "Entre 1,4 e 1,5" in items(p, eng)["gpv"]["text"]
    accept(p, eng, "gpv")
    assert "FUSIVEL_GPV_INSUFICIENTE" not in _codes(effective_pronto(eng, build_ess_review(p, None, eng)))
    assert any("FUSIVEL_GPV_COORDENACAO" in r for r in reasons(p, eng))


def test_assinatura_e_procuracao(monkeypatch):
    p = project(guided_flow={"applicant_is_holder": False})
    assert "assinatura" not in items(p, _base_eng(inverter_power_kw=10))
    eng = _base_eng(inverter_power_kw=10.01)
    assert {"prancha", "assinatura", "procuracao"} <= items(p, eng).keys()
    for choice in ("confirmar", "gov_br", "gov_br_aceite"):
        with pytest.raises(HTTPException) as e:
            accept(p, eng, "assinatura", choice)
        assert e.value.status_code == 422
    assert any("ESS_ASSINATURA" in r for r in reasons(p, eng))
    with pytest.raises(HTTPException):
        accept(p, eng, "assinatura", "gov_br_aceite", "protocolo-teste")
    monkeypatch.setattr(
        "app.services.ess_review.evidence_for",
        lambda p, kind, uploads, **kwargs: {"kind": kind, "sha256": "a" * 64, "present": True},
    )
    with pytest.raises(HTTPException):
        accept(p, eng, "assinatura", "gov_br_aceite")
    accept(p, eng, "assinatura", "gov_br_aceite", "protocolo-teste")
    assert items(p, eng)["assinatura"]["choice"] == "gov_br_aceite"
    accept(p, eng, "assinatura", "icp_brasil")
    assert items(p, eng)["assinatura"]["choice"] == "icp_brasil"
    assert not any("ESS_ASSINATURA" in r for r in reasons(p, eng))


def test_placa_e_versao_template_invalidam_aceite(monkeypatch):
    p, eng = project(), _base_eng()
    text = items(p, eng)["placa"]["text"]
    for term in (
        "CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA",
        "PVC",
        "acrílico",
        "1 mm",
        "sem adesivo",
        "padrão ou caixa",
        "apenas referência",
    ):
        assert term in text
    fp = compute_base_fingerprint(p, None)
    accept(p, eng, "placa")
    assert items(p, eng)["placa"]["confirmed"]
    assert compute_base_fingerprint(p, None) == fp
    p.client_name = "Outro titular"
    assert items(p, eng)["placa"]["stale"]
    accept(p, eng, "placa")
    fp = compute_base_fingerprint(p, None)
    monkeypatch.setitem(energisa_anexos.MANIFEST["xlsm"], "versao_informada", "próxima")
    assert compute_base_fingerprint(p, None) != fp
    assert items(p, eng)["placa"]["stale"]
    assert build_ess_review(p, None, eng)["revision_changed"]


def test_anexo_iii_saldo_e_continuacao():
    from test_energisa_forms import fixture

    from app.services.utility_modules.energisa_anexos.compensation import checks

    source, cfg = fixture(n=7)
    assert not checks(source, cfg)
    eng = _base_eng()
    p = project(credit_allocations=cfg.model_dump()["credit_allocations"])
    assert "49,25%" in str(build_ess_review(p, None, eng)["notices"])
    assert any("ENERGISA_ANEXO_III_CONTINUACAO" in r for r in reasons(p, eng))
    accept(p, eng, "continuacao")
    assert not any("ENERGISA_ANEXO_III_CONTINUACAO" in r for r in reasons(p, eng))
    p.homologation_config["credit_allocations"].pop()
    assert "continuacao" not in items(p, eng)
    cfg.credit_allocations[0].percentage = 56.50
    assert not checks(source, cfg)
    for value in (56.51, 56.499):
        cfg.credit_allocations[0].percentage = value
        assert checks(source, cfg)


def test_rateio_estudo_sem_tolerancia_e_sem_pendencia_duplicada(env):
    from sqlalchemy.orm import Session
    from test_energisa_forms import fixture

    from app.models.audit_log import AuditLog
    from app.models.project import Project

    c, engine = env
    pid = _create_ess_project(c)["id"]
    url = f"/api/v1/projects/{pid}"
    _, cfg = fixture(n=7)
    for value, status in [(56.51, "error"), (56.499, "error"), (56.49, "ok")]:
        cfg.credit_allocations[0].percentage = value
        with Session(engine) as db:
            p = db.get(Project, pid)
            p.homologation_config = dict(
                p.homologation_config,
                remote_self_consumption=True,
                official_forms=None,
                credit_allocations=cfg.model_dump()["credit_allocations"],
            )
            db.commit()
        result = c.get(url + "/homologation").json()
        check = next(x for x in result["checklist"] if x["code"] == "CREDIT_ALLOCATION")
        assert check["status"] == status
    assert "0,01%" in check["detail"]
    flow = c.get(url + "/guided-flow").json()
    codes = [i["codigo"] for i in flow["revisao_final"]["pendencias"] if "CONTINUACAO" in i["codigo"]]
    assert codes == ["ENERGISA_ANEXO_III_CONTINUACAO"]
    response = c.post(
        url + "/guided-flow/ess-confirmations", headers=url_version_headers(c, url + "/guided-flow/ess-confirmations"),
        json={"item": "continuacao", "choice": "confirmar", "fingerprint": flow["ess_review"]["fingerprint"]},
    )
    assert response.status_code == 200
    assert not any("CONTINUACAO" in i["codigo"] for i in response.json()["revisao_final"]["pendencias"])
    with Session(engine) as db:
        log = db.query(AuditLog).filter_by(acao="CONFIRM_ESS_ITEM", entidade_id=pid).one()
        receipt = db.get(Project, pid).homologation_config["guided_flow"]["ess_confirmations"]["continuacao"]
        assert log.usuario_id == receipt["by"] and log.detalhes["text"] == receipt["text"]
        assert receipt["fingerprint"] == log.detalhes["fingerprint"]
        assert "reference" not in log.detalhes


def test_bom_ess_sinaliza_faixa_e_teto_antes_de_aplicar(env):
    from test_bom import preview

    c, _ = env
    pid = _create_ess_project(c)["id"]
    bom = preview(c, pid)
    config = bom["config"]
    isc = bom["values"]["isc"] * (1 + bom["values"]["gain"] / 100)
    for ratio, level in [(1.45, "warning"), (2.5, "error")]:
        config["values"].update(fuse="Ambos os polos", fuse_a=round(isc * ratio, 2), max_fuse=60)
        result = preview(c, pid, config)
        assert any(x["code"] == "ess_gpv" and x["level"] == level for x in result["alerts"])


def test_tabela5_contra_recorte_ess_e_placa_da_prancha():
    from hashlib import sha256
    from pathlib import Path
    import json
    from pypdf import PdfReader

    root = Path(__file__).resolve().parents[2]
    spec = json.loads((root / "specs/unifilar/energisa-sul-sudeste.json").read_text())
    report = build_ess_review(project(), None, _base_eng())
    pdf = root / "backend/assets/modelos_norma/modelo_diagrama_norma_energisa_sul_sudeste.pdf"
    text = " ".join(PdfReader(pdf).pages[23].extract_text().split())
    assert "Até 17,7 Bifásico ou Trifásico" in text and ">17,7 Trifásico" in text
    assert sha256(pdf.read_bytes()).hexdigest() == report["sources"]["excerpt_sha256"]
    assert spec["sha256_fonte"] == report["sources"]["sha256"]
    plate = spec["topologia"]["placa_gd"]
    assert " ".join(plate["linhas"]) == "CUIDADO RISCO DE CHOQUE ELÉTRICO GERAÇÃO PRÓPRIA"
    assert all(
        term in plate["instalacao"] for term in ("medição", "PVC ou acrílico", "1 mm ou mais", "sem adesivo")
    )
