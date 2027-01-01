"""Testes do padrão visual inspirado na ABNT (margens, paginação e tabelas sóbrias) e escape CSS dos PDFs gerados pela AutoSolar IA."""

from __future__ import annotations

import io
import re
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from weasyprint.text.fonts import FontConfiguration

from app.core.config import settings
from app.core.database import Base
from app.models.integrador import Integrador
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.services.abnt_document_style import ABNT_MARGINS, _css_string, abnt_page_css
from app.services.bom_documents import appendix
from app.services.equipment_library import ensure_default_equipment_library
from app.services.homologation_service import (
    evaluate_homologation_dossier,
    generate_access_form_pdf,
    generate_power_of_attorney_pdf,
    generate_technical_memorial_pdf,
    generate_unified_dossier_pdf,
)
from app.services.utility_modules import documents

FORBIDDEN_AI_MARKERS = (
    "#0F172A",
    "#0f172a",
    "#11182B",
    "#11182b",
    "#F59E0B",
    "#f59e0b",
    "#F5A114",
    "#f5a114",
    "#FFFBEB",
    "#fff3cd",
    "border-radius",
    "Assinatura Digitalizada RT",
)


def _seed_synthetic_project(tmp_path: Path):
    settings.private_storage_dir = str(tmp_path / "private")
    settings.upload_dir = str(tmp_path / "uploads")
    Path(settings.private_storage_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    ensure_default_equipment_library(db)
    integ = Integrador(
        id="integ-abnt-test",
        nome_empresa="SolNorte Engenharia Teste Ltda",
        cnpj="11222333000181",
    )
    db.add(integ)
    db.flush()
    profile = TechnicalProfile(
        integrador_id=integ.id,
        company_name="SolNorte Engenharia Teste Ltda",
        cnpj="11.222.333/0001-81",
        phone="(11) 90000-0000",
        address="Av. Exemplo, 1000 — São Paulo/SP",
        engineer_name="Eng. Maria Exemplo",
        professional_title="Engenheira Eletricista",
        registration_number="CREA-SP 0000000000",
        rnp="0000000000",
    )
    db.add(profile)
    project = Project(
        id="proj-abnt-test",
        integrador_id=integ.id,
        code="AS-2026-ABNT",
        client_name="Cliente Residencial Teste",
        client_document="000.000.000-00",
        installation_address="Rua Modelo, 250 — São Paulo/SP",
        utility_company="Enel SP",
        connection_type="Bifásico",
        tariff_brl_kwh=0.92,
        consumption_history=[
            {"month": m, "kwh": 540 + (i % 4) * 35}
            for i, m in enumerate(
                ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
            )
        ],
        average_consumption_kwh=592.5,
        module_power_wp=550,
        system_power_kwp=5.5,
        module_count=10,
        inverter_model="Growatt MIN 5000TL-X",
        inverter_power_kw=5.0,
        breaker_rating_a=32,
        ac_cable_section_mm2=6.0,
        dc_cable_section_mm2=4.0,
        estimated_monthly_generation_kwh=620.0,
        estimated_monthly_savings_brl=500.0,
        estimated_annual_savings_brl=6000.0,
        sizing_details={
            "module_brand": "Canadian Solar",
            "module_model": "CS6W-550MS",
            "module_power_wp": 550,
            "module_count": 10,
            "inverter_brand": "Growatt",
            "inverter_model": "MIN 5000TL-X",
            "inverter_power_kw": 5.0,
            "inverter_unit_power_kw": 5.0,
            "inverter_quantity": 1,
            "inverter_phase": "Bifásico",
            "inverter_mppt_count": 2,
            "inverter_max_dc_v": 550.0,
            "system_power_kwp": 5.5,
            "module_voc_v": 49.8,
            "module_vmpp_v": 41.9,
            "module_isc_a": 13.98,
            "module_impp_a": 13.13,
            "module_beta_voc_pct_c": -0.26,
            "min_ambient_temp_c": 10.0,
            "ac_cable_section_mm2": 6.0,
            "dc_cable_section_mm2": 4.0,
            "ac_cable_distance_m": 15.0,
            "dc_cable_distance_m": 12.0,
            "breaker_rating_a": 32,
            "hsp_kwh_m2_day": 4.65,
            "fdi_percent": 110.0,
            "estimated_roof_area_m2": 26.0,
            "string_configuration": "2 strings × 5 módulos (1 por MPPT)",
        },
        homologation_config={
            "uc_number": "987654321",
            "consumer_class": "Residencial",
            "subgroup": "B1",
            "entrance_breaker_a": 63,
            "latitude": "-23.550520",
            "longitude": "-46.633308",
            "remote_self_consumption": True,
            "applicant_is_holder": False,
            "credit_allocations": [
                {
                    "uc_number": "987654322",
                    "holder_name": "Cliente Residencial Teste",
                    "address": "Av. Secundária, 80 — São Paulo/SP",
                    "percentage": 60.0,
                },
                {
                    "uc_number": "987654323",
                    "holder_name": "Cliente Residencial Teste",
                    "address": "Rua Terceira, 45 — São Paulo/SP",
                    "percentage": 40.0,
                },
            ],
        },
    )
    db.add(project)
    db.commit()
    return db, project, profile, engine


def test_abnt_page_css_contract() -> None:
    css = abnt_page_css(
        running_header="Memorial Teste",
        footer_left="Empresa Teste",
        footer_right="AS-2026-ABNT",
        hide_first_header=True,
    )
    assert f"margin: {ABNT_MARGINS};" in css
    assert "size: A4 portrait;" in css
    assert "counter(page)" in css
    assert "counter(pages)" in css
    assert "@page :first" in css
    assert "background: #FFFFFF;" in css
    assert "color: #111111;" in css
    for marker in FORBIDDEN_AI_MARKERS:
        assert marker not in css, f"Marcador visual não-ABNT encontrado em CSS: {marker}"


def test_central_pdfs_abnt_margins_pages_and_no_ai_styling(tmp_path: Path) -> None:
    captured_html: dict[str, str] = {}
    import weasyprint

    real_html = weasyprint.HTML

    def spy_html(string=None, **kwargs):
        if isinstance(string, str):
            for key in (
                "Memorial Descritivo Técnico —",
                "Formulário de Solicitação de Acesso —",
                "Procuração para Homologação —",
                "Dossiê Unificado de Homologação —",
                "Anexo III — Sistema de Compensação —",
            ):
                if key in string:
                    captured_html[key] = string
        return real_html(string=string, **kwargs)

    db, project, profile, engine = _seed_synthetic_project(tmp_path)
    try:
        fc = FontConfiguration()
        dossier = evaluate_homologation_dossier(db, project, profile)
        with (
            patch("app.services.homologation_service.HTML", side_effect=spy_html),
            patch("app.services.utility_modules.documents.HTML", side_effect=spy_html),
        ):
            mem_pdf = generate_technical_memorial_pdf(db, project, profile, dossier, font_config=fc)
            form_pdf = generate_access_form_pdf(project, profile, dossier, font_config=fc)
            proc_pdf = generate_power_of_attorney_pdf(project, profile, dossier, font_config=fc)
            comp_pdf = documents.compensation_pdf(project, dossier, fc)
            uni_pdf, _ = generate_unified_dossier_pdf(db, project, profile, export_mode="estudo")

        assert len(PdfReader(io.BytesIO(mem_pdf)).pages) == 4
        assert len(PdfReader(io.BytesIO(form_pdf)).pages) == 1
        assert len(PdfReader(io.BytesIO(proc_pdf)).pages) == 1
        assert len(PdfReader(io.BytesIO(comp_pdf)).pages) == 1

        uni_reader = PdfReader(io.BytesIO(uni_pdf))
        cover_text = uni_reader.pages[0].extract_text() or ""
        assert "DOSSIÊ CONSOLIDADO VIA AUTOSOLAR IA" in cover_text.upper()
        assert "ÍNDICE PAGINADO" in cover_text.upper()
        assert f"Total: {len(uni_reader.pages)} páginas" in cover_text

        mem_text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(mem_pdf)).pages)
        assert "MEMORIAL DESCRITIVO" in mem_text.upper()
        assert "Assinatura Digitalizada RT" not in mem_text
        assert "Página 1 de 4" in mem_text
        assert "Página 4 de 4" in mem_text
        memorial = captured_html["Memorial Descritivo Técnico —"]
        section = memorial.split("<h2>8 Certificação INMETRO", 1)[1].split("</table>", 1)[0]
        assert '<table class="abnt-kv">' in section
        module_row, inverter_row, _ = section.split("</tr>")
        assert "Módulo fotovoltaico" in module_row and "INMETRO:" not in module_row
        assert "Inversor interativo" in inverter_row and 'INMETRO: <span class="mono">' in inverter_row

        # Sem logo/assinatura no perfil: não inventar imagem nem texto fictício de assinatura
        for key, html_str in captured_html.items():
            assert f"margin: {ABNT_MARGINS};" in html_str, key
            assert "counter(page)" in html_str, key
            assert "color: #111111;" in html_str, key
            assert "background: #FFFFFF;" in html_str, key
            for marker in FORBIDDEN_AI_MARKERS:
                assert marker not in html_str, f"{key} contém marcador visual proibido: {marker}"
            assert 'alt="Logotipo da empresa"' not in html_str, f"{key} inventou logotipo"
            assert 'alt="Assinatura RT"' not in html_str, f"{key} inventou assinatura"

        # Verifica HTML da capa sem header no topo da página 1
        assert "@page :first" in captured_html["Dossiê Unificado de Homologação —"]
        assert len(captured_html) == 5

        # Verifica banner monocromático de estudo (sem fundo amarelo)
        banner_html = documents.banner(dossier, "Anexo II")
        assert "#fff3cd" not in banner_html
        assert "#713f12" not in banner_html
    finally:
        db.close()
        engine.dispose()


def test_bom_appendix_uses_abnt_tabular_html() -> None:
    from app.schemas.bom import FIELDS

    defaults = {k: field["default"] for k, field in FIELDS.items()}
    defaults.update(
        {
            "roof": "Carport",
            "material": "Alumínio",
            "battery": "Não",
            "entrance": "Padrão BT",
            "topology": "Sem string box",
            "fuse": "Sem fusível",
            "dc_breaker": 0,
            "dr": "Sem DR",
            "disconnect": "Não",
            "relay": False,
            "meter": False,
            "smart": False,
            "zero": False,
            "earth": "TN-S",
            "pe": 10,
            "bep": True,
            "rods": 0,
            "fire": "Padrão",
            "afci": "Não",
            "rsd": "Não",
            "location": "Inversor",
        }
    )

    class DummyProject:
        sizing_details = {
            "string_configuration": "2x5 módulos",
            "bom": {
                "values": defaults,
                "alerts": [],
                "totals": {"unpriced": 0},
                "items": [
                    {
                        "quantidade": 10,
                        "unidade": "un",
                        "descricao": "Módulo FV 550 Wp",
                        "fabricante": "Canadian Solar",
                        "modelo": "CS6W-550MS",
                        "incluir_na_proposta": True,
                        "especificacoes_json": {},
                    }
                ],
            },
        }

    html_out = appendix(DummyProject(), technical=True)
    assert "Escopo técnico do projeto" in html_out
    assert "Carport" in html_out
    assert "<table" in html_out
    assert "Relação de materiais" in html_out
    assert "#111111" in html_out
    assert "border-radius" not in html_out


def test_css_string_escapes_style_breakout_in_company_and_rt(tmp_path: Path) -> None:
    payload_company = "Solar </style><div class='pwn'>INJECTED</div> Ltda"
    payload_rt = "Eng. </STYLE><b>EVIL</b>"
    payload_code = "AS-</style>99"
    payload_uc = "123</style>456"

    escaped = _css_string("</style><script>alert(1)</script>")
    assert "<" not in escaped
    assert ">" not in escaped
    assert "</style" not in escaped.lower()
    assert "\\3c " in escaped
    assert "\\3e " in escaped

    css = abnt_page_css(
        running_header=f"Memorial · {payload_code}",
        footer_left=f"{payload_company} · {payload_rt}",
        footer_right=f"UC {payload_uc}",
    )
    assert "<" not in css
    assert ">" not in css
    assert "</style" not in css.lower()
    assert "<script" not in css.lower()

    captured_html: dict[str, str] = {}
    import weasyprint

    real_html = weasyprint.HTML

    def spy_html(string=None, **kwargs):
        if isinstance(string, str):
            for key in (
                "Memorial Descritivo Técnico —",
                "Formulário de Solicitação de Acesso —",
                "Procuração para Homologação —",
                "Dossiê Unificado de Homologação —",
                "Anexo III — Sistema de Compensação —",
            ):
                if key in string:
                    captured_html[key] = string
        return real_html(string=string, **kwargs)

    db, project, profile, engine = _seed_synthetic_project(tmp_path)
    try:
        profile.company_name = payload_company
        profile.engineer_name = payload_rt
        project.code = payload_code
        project.homologation_config = {
            **(project.homologation_config or {}),
            "uc_number": payload_uc,
        }
        db.commit()

        fc = FontConfiguration()
        dossier = evaluate_homologation_dossier(db, project, profile)
        with (
            patch("app.services.homologation_service.HTML", side_effect=spy_html),
            patch("app.services.utility_modules.documents.HTML", side_effect=spy_html),
        ):
            mem_pdf = generate_technical_memorial_pdf(db, project, profile, dossier, font_config=fc)
            form_pdf = generate_access_form_pdf(project, profile, dossier, font_config=fc)
            proc_pdf = generate_power_of_attorney_pdf(project, profile, dossier, font_config=fc)
            comp_pdf = documents.compensation_pdf(project, dossier, fc)
            uni_pdf, _ = generate_unified_dossier_pdf(db, project, profile, export_mode="estudo")

        assert len(captured_html) == 5
        for key, html_str in captured_html.items():
            assert html_str.lower().count("</style>") == 1, f"{key}: múltiplas tags </style>"
            style_match = re.search(r"<style[^>]*>(.*?)</style>", html_str, flags=re.IGNORECASE | re.DOTALL)
            assert style_match is not None, f"{key}: bloco <style> ausente"
            style_body = style_match.group(1)
            assert "<" not in style_body, f"{key}: '<' escapou para dentro de <style>"
            assert ">" not in style_body, f"{key}: '>' escapou para dentro de <style>"
            assert "<div class='pwn'>" not in html_str, f"{key}: payload HTML injetado (empresa)"
            assert "<b>EVIL</b>" not in html_str, f"{key}: payload HTML injetado (RT)"

        assert len(PdfReader(io.BytesIO(mem_pdf)).pages) == 4
        assert len(PdfReader(io.BytesIO(form_pdf)).pages) == 1
        assert len(PdfReader(io.BytesIO(proc_pdf)).pages) == 1
        assert len(PdfReader(io.BytesIO(comp_pdf)).pages) == 1
        assert len(PdfReader(io.BytesIO(uni_pdf)).pages) >= 5
    finally:
        db.close()
        engine.dispose()

