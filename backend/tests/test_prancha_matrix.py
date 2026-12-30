"""Combinações de projeto, sem o atalho status=modelo da biblioteca."""
from itertools import product
from typing import get_args

import pytest

from app.schemas.cad import SheetFormat, UnifilarMode, UnifilarRequest
from app.schemas.homologation import EntryData
from app.schemas.sizing import ConnectionType
from app.services import cad_service
from app.services.cad_reference import reference_project
from app.services.cad_service import generate_unifilar_bundle
from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES
from app.services.normas_seed import utility_key_to_slug
from engine.unifilar import select_layout

GRIDS = tuple(EntryData.model_json_schema()["properties"]["grid_voltage"]["anyOf"][0]["enum"])
SHEETS = get_args(SheetFormat)
MODES = get_args(UnifilarMode)
PHASES = get_args(ConnectionType)


def dimensioned(key, phase):
    project = reference_project(key, phase, 8, 555, 500)
    project.status = "dimensionado"
    return project


def generate(project, mode, sheet, grid):
    request = UnifilarRequest(mode=mode, sheet_format=sheet)
    config = {"grid_voltage": grid}
    if project.utility_company.startswith("Energisa"):
        config["ac_spd_side"] = "rede"
    return generate_unifilar_bundle(project, None, request, config_override=config)


def render(project, mode, sheet, grid):
    data, preview = generate(project, mode, sheet, grid)
    assert b"SECTION" in data[:1000]
    assert preview.mode == mode and preview.concessionaria_slug == utility_key_to_slug(project.utility_company)
    assert preview.svg_preview
    if preview.usa_base_universal:
        assert preview.motivo_base_universal and preview.motivo_base_universal.strip()
        assert any(preview.motivo_base_universal in note for note in preview.mandatory_notes)
        assert preview.tipo_evidencia != "conforme_texto_norma"
    else:
        assert preview.tipo_evidencia == "conforme_texto_norma"
        assert preview.motivo_base_universal is None
    return preview


# Retrato do renderizador nesta fixture, não uma tabela de tensões autorizadas.
# Uma prévia nativa ainda pode ter bloqueios de entrada e de protocolo.
MONO, BI, TRI = "Monofásico", "Bifásico", "Trifásico"
A3_127 = {
    "enel-sp", "enel-rj", "equatorial-pa", "equatorial-ap", "ceee-equatorial",
    "neoenergia-elektro", "light", "edp-sp",
}
A3_220 = {
    "enel-ce", "equatorial-ma", "equatorial-pi", "equatorial-al", "equatorial-go",
    "neoenergia-celpe", "neoenergia-cosern", "neoenergia-brasilia", "edp-es",
}
A1_127 = {"energisa-minas-rio", "energisa-mt", "energisa-ms", "energisa-se", "energisa-sul-sudeste"}
A1_220 = {"energisa-pb", "energisa-to"}


def expected_native(slug, phase, mode, sheet, grid):
    if slug in A1_127 | A1_220:
        if grid != ("127/220" if slug in A1_127 else "220/380"):
            return False
        if mode == "multifilar":
            return phase == TRI
        return mode == "complete" and phase in (TRI, BI if slug in A1_127 else MONO)
    if mode != "complete" or sheet != "A3":
        return False
    if slug in A3_127:
        return phase in (BI, TRI) and grid == "127/220"
    if slug in A3_220:
        return phase in (MONO, TRI) and grid == "220/380"
    if slug == "neoenergia-coelba":
        return phase in (BI, TRI)
    return slug in {"cpfl-paulista", "cpfl-piratininga", "cpfl-santa-cruz", "rge-sul"}


class BeforeDrawing(Exception):
    """Ponto de observação das notas definidas antes da criação do DXF."""


def check_rejected_grids(monkeypatch, project, mode, sheet, reason):
    # O seletor não recebe tensão. Passe as seis pela preparação real da prancha
    # e pare só na fronteira do desenho, sem gerar milhares de DXFs equivalentes.
    def capture_notes(rule):
        raise BeforeDrawing(rule.mandatory_notes)

    with monkeypatch.context() as patch:
        patch.setattr(cad_service, "get_utility_diagram_models", capture_notes)
        for grid in GRIDS:
            with pytest.raises(BeforeDrawing) as result:
                generate(project, mode, sheet, grid)
            notes = result.value.args[0]
            assert f"BASE UNIVERSAL DE ESTUDO — {reason}" in notes, (project.utility_company, mode, sheet, grid)


@pytest.mark.parametrize("key", CONCESSIONARIAS_CAD_RULES)
def test_sheet_choices(key, monkeypatch):
    slug = utility_key_to_slug(key)
    for phase in PHASES:
        project = dimensioned(key, phase)
        for mode, sheet in product(MODES, SHEETS):
            a1 = slug.startswith("energisa-") and mode in ("complete", "multifilar")
            effective = "A1" if a1 else sheet
            layout = select_layout(slug, mode, effective, phase)
            elektro_mono = slug == "neoenergia-elektro" and phase == MONO
            if layout.render is None:
                reason = layout.motivo_fallback
                assert reason and reason.strip()
                assert not any(expected_native(slug, phase, mode, sheet, grid) for grid in GRIDS)
                if not elektro_mono:
                    check_rejected_grids(monkeypatch, project, mode, sheet, reason)
                    # Prova adicional até a resposta visível, por modo e distribuidora.
                    if phase == BI and sheet == "A3":
                        preview = render(project, mode, sheet, "127/220")
                        assert preview.usa_base_universal and preview.motivo_base_universal == reason
                    continue

            # Todas as solicitações com desenho registrado passam pelas travas de
            # dimensionamento e tensão, inclusive quando a folha é forçada para A1.
            for grid in GRIDS:
                case = slug, phase, mode, sheet, grid
                preview = render(project, mode, sheet, grid)
                assert preview.sheet_format == effective, case
                assert preview.usa_base_universal is not expected_native(*case), (case, preview.motivo_base_universal)
                if elektro_mono:
                    reason = preview.motivo_base_universal
                    assert reason and "Monofásico" in reason and slug in reason, case
                    assert "sem renderer registrado" in reason and "Bifásico" in reason, case
