import io
from types import SimpleNamespace

import ezdxf
import pytest
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.addons.drawing.layout import Margins, Page, Units
from ezdxf.addons.drawing.svg import SVGBackend
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from app.core.auth import get_current_integrador
from app.core.database import Base, get_db
from app.main import app
from app.models.diagram_revision import DiagramRevision
from app.schemas.cad import UnifilarRequest
from app.schemas.diagram_editor import EditorRequest
from app.services.cad_reference import reference_project
from app.services.cad_service import generate_unifilar_bundle
from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES
from engine.unifilar.editor_manifest import ZoneRegistry
from _project_version import url_version_headers


@pytest.fixture
def api(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/editor.db", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    from app.models.integrador import Integrador, Usuario
    from _entitlement_test_helper import DEFAULT_TEST_CNPJ, grant_test_access_window

    with sessions.begin() as db:
        db.add(Integrador(id="biblioteca-modelo-ref", nome_empresa="Referência", cnpj=DEFAULT_TEST_CNPJ))
        db.flush()
        db.add(
            Usuario(
                id="usuario-modelo-ref",
                integrador_id="biblioteca-modelo-ref",
                nome="Eng. Referência",
                email="ref-editor@autosolar.test",
                password_hash="x",
            )
        )
        db.add(reference_project("CPFL Paulista", "Trifásico", 20, 585, 1300))
    grant_test_access_window(engine, "biblioteca-modelo-ref")

    def database():
        with sessions() as session:
            yield session

    scope = SimpleNamespace(
        plano="free_dev",
        integrador_id="biblioteca-modelo-ref",
        usuario_id="usuario-modelo-ref",
        client_ip="test",
    )
    app.dependency_overrides[get_db] = database
    app.dependency_overrides[get_current_integrador] = lambda: scope
    try:
        yield TestClient(app), scope, sessions
    finally:
        del app.dependency_overrides[get_db], app.dependency_overrides[get_current_integrador]
        engine.dispose()


ROOT = "/api/projetos/biblioteca-modelo-ref/diagrama/editor"
CAD = "/api/v1/projects/biblioteca-modelo-ref/cad/unifilar"


def test_preview_save_download_reset_and_isolation(api):
    client, scope, sessions = api
    before = client.get(ROOT).json()
    assert not before["personalizado"] and before["revisao"] == 0
    change = dict(variante=before["variante"], revisao=0, overrides_ativos={
        "carimbo": {"values": {"texto_1": "Cliente da revisão"}},
        "trafo": {"ativo": True, "values": {"descricao": "20 kVA"}},
    })
    draft = client.post(ROOT+"/preview", json=change).json()
    assert draft["personalizado"] and draft["preview"] != before["preview"]
    assert client.get(ROOT).json() == before
    original = {z["zone_id"]: z for z in before["zones"]}
    updated = {z["zone_id"]: z for z in draft["zones"]}
    assert original["medicao"]["bbox"] != updated["medicao"]["bbox"]
    assert updated["trafo"]["removable"]
    assert "trafo" not in [x["zone_type"] for x in draft["insert_slots"]]
    saved = client.put(ROOT, headers=url_version_headers(client, ROOT), json=change).json()
    assert saved["revisao"] == 1 and saved == client.get(ROOT).json()
    assert client.put(ROOT, headers=url_version_headers(client, ROOT), json=change).status_code == 409
    assert client.get(ROOT, params={"mode": "simplified"}).json()["revisao"] == 0
    preview = client.post(CAD+"/preview", json={}).json()
    assert preview["svg_preview"] == draft["preview"]["data"]
    assert preview["campos_carimbo"][0][1] == "Cliente da revisão"
    assert client.post(CAD+"/svg", json={}).text == draft["preview"]["data"]
    doc = ezdxf.read(io.StringIO(client.post(CAD+"/dxf", json={}).content.decode()))
    assert len(doc.modelspace()) == draft["canvas"]["entity_count"]
    assert {"20 kVA", "Cliente da revisão"} <= {e.dxf.text for e in doc.modelspace().query("TEXT")}
    # Reabrir o arquivo entregue ao usuário e renderizar as entidades serializadas.
    backend = SVGBackend()
    config = Configuration(background_policy=BackgroundPolicy.CUSTOM, custom_bg_color="#FFFFFF",
                           color_policy=ColorPolicy.COLOR, min_lineweight=0.18)
    Frontend(RenderContext(doc), backend, config=config).draw_layout(doc.modelspace(), finalize=True)
    canvas = draft["canvas"]
    page = Page(canvas["width_mm"], canvas["height_mm"], Units.mm, margins=Margins.all(2))
    assert backend.get_string(page) == draft["preview"]["data"]
    assert not doc.audit().errors
    reset = client.put(ROOT, headers=url_version_headers(client, ROOT), json=dict(change, revisao=1, overrides_ativos={})).json()
    assert reset["revisao"] == 2 and reset["preview"] == before["preview"]
    with sessions() as db:
        assert len(db.scalars(select(DiagramRevision)).all()) == 2
        assert "Cliente da revisão" not in db.scalar(text("SELECT overrides FROM projeto_diagrama_overrides"))
    revision = ROOT+"/revisoes/1"
    assert client.get(revision, params={"variante": saved["variante"]}).json() == saved["overrides_ativos"]
    assert client.get(revision, params={"variante": "inexistente"}).status_code == 404
    scope.integrador_id = "outra"
    assert client.get(revision, params={"variante": saved["variante"]}).status_code == 403
    assert client.get(ROOT).status_code == 403
    assert client.put(ROOT, headers={"X-Project-Version": "1"}, json=change).status_code == 403


def test_validate_against_selected_model(api):
    client, _, _ = api
    query = {"utility_override": "Energisa MT"}
    model = client.get(ROOT, params=query).json()
    assert model["canvas"]["formato"] == "A1"
    assert model["capabilities"]["permite_trafo"] is False
    payload = dict(query, variante=model["variante"], revisao=0)
    for invalid in [
        {"trafo": {"ativo": True}}, {"carimbo": {"ativo": False}}, {"inventado": {}},
        {"placa": {"values": {"texto_1": "PERIGO"}}},
        {"medicao": {"values": {"texto_1": "A\nB"}}},
        {"medicao": {"values": {"chave_inexistente": "x"}}},
        {"dr_idr_ddr": {"ativo": True, "values": {"posicao": "fora"}}},
    ]:
        res = client.put(ROOT, headers=url_version_headers(client, ROOT), json=dict(payload, overrides_ativos=invalid))
        assert res.status_code == 422, res.text[:300]
    unlocked = {"placa": {"desbloqueado": True, "values": {"texto_1": "PERIGO"}}}
    assert client.post(ROOT+"/preview", json=dict(payload, overrides_ativos=unlocked)).json()["alertas_normativos"]


@pytest.mark.parametrize("utility", [*CONCESSIONARIAS_CAD_RULES, "UNIVERSAL_ABNT"])
def test_registry_on_every_model(utility):
    project = reference_project(utility, "Trifásico", 20, 585, 1300)
    req = UnifilarRequest()
    editor = ZoneRegistry()
    _, preview = generate_unifilar_bundle(project, None, req, editor=editor)
    m = editor.result
    assert m.preview.data == preview.svg_preview
    assert len({z.zone_id for z in m.zones}) == len(m.zones)
    assert {"medicao", "inversor", "carimbo", "disjuntor_geral"} <= {z.zone_id for z in m.zones}
    assert all(0 < z.bbox.w <= 1-z.bbox.x+1e-10 and 0 < z.bbox.h <= 1-z.bbox.y+1e-10 for z in m.zones)
    active = {s.zone_type: {"ativo": True} for s in m.insert_slots}
    assert active
    changed = ZoneRegistry(EditorRequest(variante=m.variante, revisao=0, overrides_ativos=active))
    data, _ = generate_unifilar_bundle(project, None, req, editor=changed)
    doc = ezdxf.read(io.StringIO(data.decode()))
    audit = doc.audit()
    assert not audit.errors and not audit.fixes
    assert active.keys() <= {z.zone_id for z in changed.result.zones if z.removable}


@pytest.mark.parametrize("mode,sheet", [("simplified", "A4"), ("complete", "A2"), ("multifilar", "A1")])
def test_universal_projection_and_compatibility(mode, sheet):
    project = reference_project("UNIVERSAL_ABNT", "Trifásico", 20, 585, 1300)
    req = UnifilarRequest(mode=mode, sheet_format=sheet)
    data, preview = generate_unifilar_bundle(project, None, req)
    editor = ZoneRegistry()
    registered, same = generate_unifilar_bundle(project, None, req, editor=editor)
    assert registered.split(b"\nENTITIES\n")[1].split(b"\nENDSEC")[0] == data.split(b"\nENTITIES\n")[1].split(b"\nENDSEC")[0]
    assert preview == same
    landscape = {z.zone_id: z for z in editor.result.zones}
    assert landscape["placa"].z_index > landscape["quadro_notas"].z_index
    assert landscape["cabecalho"].bbox.y < landscape["carimbo"].bbox.y
    portrait = ZoneRegistry()
    generate_unifilar_bundle(project, None, req.model_copy(update={"orientacao": "retrato"}), editor=portrait)
    assert portrait.result.canvas.aspect_ratio < 1
    box = next(z.bbox for z in portrait.result.zones if z.zone_id == "carimbo")
    assert box.y == pytest.approx(1-landscape["carimbo"].bbox.x-landscape["carimbo"].bbox.w, abs=.001)

@pytest.mark.parametrize("mode", ["complete", "multifilar"])
def test_native_blocks_and_transformer_positions(api, mode):
    client, _, _ = api
    query = dict(mode=mode, utility_override="UNIVERSAL_ABNT", sheet_format="A4")
    first = client.get(ROOT, params=query).json()
    payload = dict(query, variante=first["variante"], revisao=0)
    edit = {"string_box_cc": {"ativo": False}, "chave_seccionadora_ca": {"ativo": True}}
    draft = client.post(ROOT+"/preview", json=dict(payload, overrides_ativos=edit)).json()
    assert "string_box_cc" in {s["zone_type"] for s in draft["insert_slots"]}
    assert "chave_seccionadora_ca" in {z["zone_id"] for z in draft["zones"] if z["removable"]}
    if mode == "complete":
        anchors = []
        for option in next(s["allowed_positions"] for s in first["insert_slots"] if s["zone_type"] == "trafo"):
            edit["trafo"] = {"ativo": True, "values": {"posicao": option}}
            preview = client.post(ROOT+"/preview", json=dict(payload, overrides_ativos=edit)).json()
            anchors.append(next(z["bbox"]["x"] for z in preview["zones"] if z["zone_id"] == "trafo"))
        assert len(set(anchors)) > 1


@pytest.mark.parametrize("utility,slug,native", [
    ("Energisa Sul-Sudeste", "energisa-sul-sudeste", "A1"),
    ("Neoenergia Elektro", "neoenergia-elektro", "A3"),
    ("CPFL Paulista", "cpfl-paulista", "A3"),
])
@pytest.mark.parametrize("sheet", ["A1", "A2", "A3", "A4"])
@pytest.mark.parametrize("orientation", ["paisagem", "retrato"])
def test_sheet_zones_match_actual_render(utility, slug, native, sheet, orientation):
    project = reference_project(utility, "Trifásico", 20, 585, 1300)
    variants = set()
    for mode in ("simplified", "complete", "multifilar"):
        registry = ZoneRegistry()
        request = UnifilarRequest(mode=mode, sheet_format=sheet, orientacao=orientation)
        _, preview = generate_unifilar_bundle(project, None, request, editor=registry,
                                             config_override={"ac_spd_side": "rede"})
        manifest = registry.result
        variants.add(manifest.variante)
        assert manifest.concessionaria_slug == slug
        assert manifest.modelo_id == preview.diagram_model_id
        # Bug 1 (2026-12-29): Energisa só tem renderer nativo em A1; pedir outro
        # formato na tela força A1 em vez de cair na base universal em silêncio.
        effective = "A1" if slug == "energisa-sul-sudeste" and mode in ("complete", "multifilar") else sheet
        assert manifest.canvas.formato == effective and manifest.canvas.orientacao == orientation
        assert manifest.preview.data == preview.svg_preview
        specific = effective == native and (mode == "complete" or (mode == "multifilar" and native == "A1"))
        assert (manifest.origem_layout != "universal_fallback") == specific
        assert manifest.zones
        for zone in manifest.zones:
            box = zone.bbox
            assert 0 < box.w <= 1 - box.x + 1e-10 and 0 < box.h <= 1 - box.y + 1e-10
    assert len(variants) == 3


def test_preview_includes_only_its_own_geometry(api):
    client, _, _ = api
    options = dict(mode="complete", sheet_format="A3", orientacao="retrato")
    data = client.post(CAD + "/preview", json=options).json()
    editor = client.get(ROOT, params=options).json()
    manifest = data["manifest"]
    assert manifest["mode"] == data["mode"]
    assert manifest["variante"] == editor["variante"]
    assert manifest["canvas"] == editor["canvas"]
    assert manifest["zones"] == [
        {k: zone[k] for k in ("zone_id", "bbox", "state", "label", "z_index")} for zone in editor["zones"]
    ]
    assert "preview" not in manifest and "overrides_ativos" not in manifest
