from __future__ import annotations

import io
from pathlib import Path

import ezdxf
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from _project_version import url_version_headers


def test_all_brazilian_utilities_diagram_library_multifilar_and_delivery_checklist(tmp_path: Path):
    test_db_path = tmp_path / "test_concessionarias.db"
    test_engine = create_engine(
        f"sqlite:///{test_db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)

    original_upload_dir = settings.upload_dir
    original_private_dir = settings.private_storage_dir
    settings.upload_dir = str(tmp_path / "uploads")
    settings.private_storage_dir = str(tmp_path / "private_storage")

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            # 1. Catálogo sincronizado com todas as concessionárias do Brasil (27 UFs)
            all_res = client.get("/api/v1/concessionarias")
            assert all_res.status_code == 200
            all_body = all_res.json()
            assert all_body["total"] >= 55
            assert all_body["states_covered"] == 27
            assert len(all_body["states"]) == 27

            # Pesquisa por nome, estado (UF) e norma técnica
            q_light = client.get("/api/v1/concessionarias", params={"q": "Light"})
            assert q_light.status_code == 200
            assert any(u["utility_key"] == "Light" for u in q_light.json()["items"])

            q_uf_rs = client.get("/api/v1/concessionarias", params={"uf": "RS"})
            assert q_uf_rs.status_code == 200
            rs_keys = {u["utility_key"] for u in q_uf_rs.json()["items"]}
            assert {"RGE Sul", "CEEE Equatorial", "Eletrocar", "CERTEL"}.issubset(rs_keys)

            q_norm = client.get("/api/v1/concessionarias", params={"q": "ND 5.30"})
            assert q_norm.status_code == 200
            assert any(u["utility_key"] == "Cemig-D" for u in q_norm.json()["items"])

            # Detalhe da concessionária inclui modelos Unifilar + Multifilar e requisitos de entrega
            detail_enel = client.get("/api/v1/concessionarias/Enel SP")
            assert detail_enel.status_code == 200
            enel_body = detail_enel.json()
            assert enel_body["requires_visible_ac_disconnect"] is False
            assert len(enel_body["diagram_models"]) == 3
            assert {m["diagram_type"] for m in enel_body["diagram_models"]} == {"simplified", "complete", "multifilar"}
            assert not any(r["code"] == "seccionamento_visivel_dsv" for r in enel_body["delivery_requirements"])

            # 2. Biblioteca de Modelos de Diagramas (Unifilar & Multifilar + Normas ABNT)
            lib_res = client.get("/api/v1/concessionarias/diagram-library/all")
            assert lib_res.status_code == 200
            lib_body = lib_res.json()
            assert lib_body["total_utilities"] == all_body["total"]
            assert lib_body["total_models"] == all_body["total"] * 3
            assert any("NBR 16690" in s["code"] for s in lib_body["abnt_reference_standards"])
            assert any("NBR 5410" in s["code"] for s in lib_body["abnt_reference_standards"])

            lib_multi = client.get(
                "/api/v1/concessionarias/diagram-library/all",
                params={"utility": "Equatorial PA", "diagram_type": "multifilar"},
            )
            assert lib_multi.status_code == 200
            assert len(lib_multi.json()["models"]) == 1
            assert "NT.00020.EQTL" in lib_multi.json()["models"][0]["norm_reference"]

            # 3. Fluxo autenticado: cria projeto com concessionária específica (Light — RJ)
            _reg = client.post(
                    "/api/v1/auth/register",
                    headers={"X-Declaracao": "privacidade-v1"},
                    json={
                        "nome_empresa": "Carioca Solar Engenharia Ltda",
                        "cnpj": "33.111.222/0001-99",
                        "nome_usuario": "Eng. Mariana Souza",
                        "email": "engenharia@cariocasolar.com.br",
                        "password": "Solar@2026",
                    },
            )
            assert _reg.status_code == 201
            from _entitlement_test_helper import grant_test_access_window
            grant_test_access_window(test_engine, _reg.json()["user"]["integrador_id"])

            proj_res = client.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": "Condomínio Atlântico Sul",
                    "client_document": "12.345.678/0001-90",
                    "installation_address": "Av. Atlântica, 1500 - Copacabana, Rio de Janeiro - RJ",
                    "utility_company": "Light",
                    "connection_type": "Trifásico",
                    "tariff_brl_kwh": 1.05,
                    "consumption_history": [{"month": f"M{i:02d}/26", "kwh": 1200} for i in range(1, 13)],
                    "module_power_wp": 555,
                },
            )
            assert proj_res.status_code == 201
            pid = proj_res.json()["id"]
            assert proj_res.json()["utility_company"] == "Light"

            # 4. Gera Diagrama MULTIFILAR Completo (.SVG e .DXF) no padrão Light (RECON-BT)
            prev_multi = client.post(
                f"/api/v1/projects/{pid}/cad/unifilar/preview",
                json={"mode": "multifilar", "sheet_format": "A3", "include_string_box": True},
            )
            assert prev_multi.status_code == 200
            pm = prev_multi.json()
            assert pm["mode"] == "multifilar"
            assert pm["utility_company"] == "Light"
            assert "RECON-BT" in pm["norm_code"]
            assert pm["dxf_filename"].startswith("Multifilar_Completo_Light_")
            assert "<svg" in pm["svg_preview"]
            assert pm["dxf_entity_count"] > 120
            assert "ABNT NBR 5410" in pm["abnt_norms"]

            dxf_multi = client.post(
                f"/api/v1/projects/{pid}/cad/unifilar/dxf",
                json={"mode": "multifilar", "sheet_format": "A3", "include_string_box": True},
            )
            assert dxf_multi.status_code == 200
            dxf_doc = ezdxf.read(io.StringIO(dxf_multi.content.decode("utf-8")))
            assert dxf_doc.dxfversion == "AC1024"
            texts = [e.dxf.text for e in dxf_doc.modelspace() if e.dxftype() == "TEXT"]
            assert any("MULTIFILAR" in t.upper() for t in texts)
            assert any("L1" == t or "BARR. N" in t for t in texts)
            assert any("BEP" in t for t in texts)

            # 5. Valida Checklist Lateral de Entregas da Concessionária + Persistência manual
            chk_res = client.get(f"/api/v1/projects/{pid}/delivery-checklist")
            assert chk_res.status_code == 200
            chk = chk_res.json()
            assert chk["utility_key"] == "Light"
            assert "RECON-BT" in chk["norm_code"]
            assert chk["mandatory_total"] >= 9
            assert any("Light" in item["title"] for item in chk["items"])

            path = f"/api/v1/projects/{pid}/delivery-checklist"
            attempt = client.put(path, headers=url_version_headers(client, path),
                                 json={"toggle_code": "certificados_inmetro", "checked": True})
            assert attempt.status_code == 200
            cert = next(i for i in attempt.json()["items"] if i["code"] == "certificados_inmetro")
            assert not cert["completed"] and not cert["manual_checked"]

            # Marca item manual (protocolo_portal) e salva nº de protocolo
            upd_res = client.put(
                f"/api/v1/projects/{pid}/delivery-checklist", headers=url_version_headers(client, f"/api/v1/projects/{pid}/delivery-checklist"),
                json={
                    "toggle_code": "protocolo_portal",
                    "checked": True,
                    "protocol_number": "LIGHT-GD-2026-9981",
                },
            )
            assert upd_res.status_code == 200
            upd = upd_res.json()
            assert upd["protocol_number"] == "LIGHT-GD-2026-9981"
            proto_item = next(i for i in upd["items"] if i["code"] == "protocolo_portal")
            assert proto_item["manual_checked"] is True
            assert proto_item["completed"] is True

            # 6. Troca concessionária do projeto para Enel SP e confirma checklist atualizado (forma 1, com inversor, sem DSV obrigatório)
            patch_res = client.patch(f"/api/v1/projects/{pid}", headers=url_version_headers(client, f"/api/v1/projects/{pid}"), json={"utility_company": "Enel SP"})
            assert patch_res.status_code == 200
            assert patch_res.json()["utility_company"] == "Enel SP"

            chk_enel = client.get(f"/api/v1/projects/{pid}/delivery-checklist").json()
            assert chk_enel["utility_key"] == "Enel SP"
            assert chk_enel["requires_visible_ac_disconnect"] is False
            assert not any(i["code"] == "seccionamento_visivel_dsv" for i in chk_enel["items"])

            # 7. Regressão: salvar Homologação NÃO pode apagar marcações manuais nem protocolo do Checklist Lateral
            save_hom = client.put(
                f"/api/v1/projects/{pid}/homologation/config", headers=url_version_headers(client, f"/api/v1/projects/{pid}/homologation/config"),
                json={
                    "uc_number": "900123456",
                    "consumer_class": "B3 — Comercial / Serviços",
                    "subgroup": "Grupo B3 — Comercial BT",
                    "dc_cable_distance_m": 15.0,
                    "ac_cable_distance_m": 18.0,
                    "min_ambient_temp_c": 5.0,
                },
            )
            assert save_hom.status_code == 200
            chk_after_hom = client.get(f"/api/v1/projects/{pid}/delivery-checklist").json()
            assert chk_after_hom["protocol_number"] == "LIGHT-GD-2026-9981"
            proto_after = next(i for i in chk_after_hom["items"] if i["code"] == "protocolo_portal")
            assert proto_after["manual_checked"] is True
            assert proto_after["completed"] is True

            # 8. Regressão: usina comercial grande (69,54 kWp / 114 módulos) respeita Voc_max <= 1000V e gera CAD limpo
            big_res = client.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": "Indústria Metalúrgica Atlas",
                    "client_document": "44.555.666/0001-77",
                    "installation_address": "Av. Industrial, 800 - Joinville - SC",
                    "utility_company": "Celesc-DIS",
                    "connection_type": "Trifásico",
                    "tariff_brl_kwh": 0.92,
                    "consumption_history": [{"month": f"M{i:02d}/26", "kwh": 7500} for i in range(1, 13)],
                    "module_power_wp": 610,
                },
            )
            assert big_res.status_code == 201
            big_id = big_res.json()["id"]
            assert big_res.json()["system_power_kwp"] > 50.0
            big_hom = client.get(f"/api/v1/projects/{big_id}/homologation").json()
            # O inversor admite 1.100 V, mas a seccionadora e o DPS CC são de 1.000 V.
            big_sizing = big_res.json()["sizing_details"]
            assert big_sizing["inverter_max_dc_v"] == big_hom["calculations"]["inverter_max_dc_v"] == 1100
            assert big_sizing["dc_voltage_limit_v"] == big_hom["calculations"]["dc_voltage_limit_v"] == 1000
            assert big_sizing["voc_max_corrected_v"] == big_hom["calculations"]["voc_max_corrected_v"]
            assert big_hom["calculations"]["voc_within_limit"] is True
            assert big_hom["calculations"]["voc_max_corrected_v"] <= 1000.0
            big_cad = client.post(
                f"/api/v1/projects/{big_id}/cad/unifilar/preview",
                json={"mode": "multifilar", "sheet_format": "A3", "include_string_box": True},
            )
            assert big_cad.status_code == 200
            strings = big_cad.json()["strings"]
            assert len(strings) == 7
            assert max(s["modules_in_series"] for s in strings) == big_hom["calculations"]["max_modules_in_series"] == 17
            for mppt in range(1, big_sizing["inverter_mppt_count"] + 1):
                # Strings ligadas em paralelo a um MPPT têm o mesmo número de módulos.
                assert len({s["modules_in_series"] for s in strings if s["mppt_index"] == mppt}) == 1
            assert sum(s["modules_in_series"] for s in strings) == big_res.json()["module_count"]

            # A Voc está dentro do limite, mas a soma de duas strings ultrapassa 26 A.
            parallel = client.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": "Teste de corrente MPPT",
                    "installation_address": "Unidade de teste em Campinas",
                    "utility_company": "CPFL Paulista",
                    "connection_type": "Trifásico",
                    "consumption_history": [{"month": "JAN/26", "kwh": 3800}],
                    "module_power_wp": 610,
                    "module_count_override": 53,
                    "min_ambient_temp_c": 0,
                },
            )
            assert parallel.status_code == 201
            parallel_id = parallel.json()["id"]
            assert parallel.json()["sizing_details"]["mppt_current_compatible"] is False
            dossier = client.get(f"/api/v1/projects/{parallel_id}/homologation").json()
            assert dossier["calculations"]["voc_within_limit"] is True
            assert any(c["code"] == "MPPT_CURRENT" and c["status"] == "warning" for c in dossier["checklist"])
            updated = client.patch(f"/api/v1/projects/{parallel_id}", headers=url_version_headers(client, f"/api/v1/projects/{parallel_id}"), json={"module_count_override": 53})
            assert updated.status_code == 200
            assert updated.json()["sizing_details"]["min_ambient_temp_c"] == 0

            # 9. Regressão: Bifásico > 12.8 kWp em concessionária 380V (Celesc-DIS) sobe para inversor Trifásico 380V + Voc <= 1000V
            up_res = client.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": "Mercado Central Catarinense",
                    "client_document": "55.666.777/0001-88",
                    "installation_address": "Rua XV de Novembro, 400 - Blumenau - SC",
                    "utility_company": "Celesc-DIS",
                    "connection_type": "Bifásico",
                    "tariff_brl_kwh": 0.94,
                    "consumption_history": [{"month": f"M{i:02d}/26", "kwh": 1800} for i in range(1, 13)],
                    "module_power_wp": 610,
                },
            )
            assert up_res.status_code == 201
            up_body = up_res.json()
            assert up_body["sizing_details"]["nominal_voltage_v"] == 380
            assert "Trifásico 380V" in up_body["sizing_details"]["inverter_phase"]
            up_hom = client.get(f"/api/v1/projects/{up_body['id']}/homologation").json()
            assert up_hom["calculations"]["inverter_max_dc_v"] == up_body["sizing_details"]["inverter_max_dc_v"] == 1100
            assert up_hom["calculations"]["dc_voltage_limit_v"] == 1000
            assert up_hom["calculations"]["voc_max_corrected_v"] <= 1000
            assert up_hom["calculations"]["voc_within_limit"] is True
            assert "√3" in up_hom["calculations"]["ac_formula_text"]

            # 10. Regressão: o grupo não identifica uma distribuidora, mas a seleção explícita continua filtrável.
            leg_res = client.post(
                "/api/v1/projects",
                headers={"X-Declaracao": "dados-cliente-v1"},
                json={
                    "client_name": "Residência Legado CPFL",
                    "client_document": "111.222.333-44",
                    "installation_address": "Rua Barão de Jaguara, 200 - Campinas - SP",
                    "utility_company": "CPFL",
                    "connection_type": "Bifásico",
                    "tariff_brl_kwh": 0.95,
                    "consumption_history": [{"month": f"M{i:02d}/26", "kwh": 450} for i in range(1, 13)],
                    "module_power_wp": 555,
                },
            )
            assert leg_res.status_code == 422
            assert "Selecione a distribuidora" in leg_res.text
            filtered = client.get("/api/v1/projects", params={"utility": "CPFL Paulista"})
            assert filtered.status_code == 200
            assert any(p["id"] == parallel_id for p in filtered.json())
    finally:
        app.dependency_overrides.clear()
        settings.upload_dir = original_upload_dir
        settings.private_storage_dir = original_private_dir

