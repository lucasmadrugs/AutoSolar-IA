"""Pacote modular do Grupo CPFL Energia — GED 15303 v13.0 / GED 13 v46.0 (tab. conf. v44.0)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

VERSION = "cpfl-gd/1"
ASSETS_DIR = Path(__file__).resolve().parents[4] / "assets" / "modelos_oficiais" / "cpfl" / "ged15303-v13"
MANIFEST_PATH = ASSETS_DIR / "manifesto.json"

FILES: dict[str, str] = {
    "anexo_e": "Formul_rio__Anexo_E_-_GED_15303.docx",
    "anexo_f": "Formul_rio_Anexo_F_-_GED_15303.xlsx",
    "anexo_g1": "Anexo_G.1_-_Formulário_de_Cadastro_de_Beneficiárias_participantes_do_SCEE.xlsx",
    "anexo_g2": "GED15303_Anexo_G.2.docx",
}

HASHES: dict[str, str] = {
    "anexo_e": "0d1f814c18c5cbb15d695d14b8d9b0b2679b46470e4115bb1b42285ba397a9f5",
    "anexo_f": "87a64e7fd3bf00c23eee86f6bf89ae37f8554eb06d025efcdb0d87d0bf83fb32",
    "anexo_g1": "4e32a575a57cab60327560f8b84d65cd8943dfc61d65bd74c6aa87d6b43a5377",
    "anexo_g2": "eb00515c7703c01d0786b3eea20cd77412982f5fe8fe5512ee23d6f5d7648767",
}

PORTAL_MIRROR_PDF = "08_Espelho_Portal_Servico60_CPFL.pdf"

SP_CODES = frozenset({"CPFL-P", "CPFL-PIR", "CPFL-SC"})
RGE_CODE = "RGE"

CPFL_UPLOADS: dict[str, str] = {
    "cpfl_certidao_rt": "Certidão de Registro Profissional e Anotações (CREA/CFT)",
    "cpfl_certificado_inversor": "Certificado / declaração do inversor (NBR 16149/16150/62116 para > 10 kW)",
    "cpfl_contrato_social_pj": "Contrato ou Estatuto Social + ata/doc. do representante (PJ)",
}

CPFL_ENQUADRAMENTO_OPTIONS: tuple[tuple[str, str], ...] = (
    ("bt_micro_padrao", "Microgeração BT existente ≤ 75 kW, medição direta, 1 inversor string"),
    ("mt_minigeracao", "MT / minigeração (> 75 kW ou Grupo A)"),
    ("zero_grid_scrpi", "Zero Grid / SCRPI"),
    ("lpi", "LPI (Limitação de Potência Injetável)"),
    ("emuc", "EMUC / medição coletiva ou agrupada"),
    ("expansao_aumento", "Expansão / aumento de potência"),
    ("medicao_indireta", "Medição indireta (TCs / chave de aferição)"),
    ("ligacao_nova_reforma", "Ligação nova / reforma de padrão"),
    ("multiplos_inversores", "Múltiplos inversores"),
    ("microinversor", "Microinversores"),
    ("bess", "Armazenamento de energia (SAE / baterias)"),
)


def installed_power_kw(project: Any) -> float:
    """Potência instalada canônica CPFL: menor valor entre soma dos módulos (kWp) e soma dos inversores (kW)."""
    mod_kwp = float(getattr(project, "system_power_kwp", 0.0) or 0.0)
    inv_kw = float(getattr(project, "inverter_power_kw", 0.0) or 0.0)
    if mod_kwp > 0 and inv_kw > 0:
        return round(min(mod_kwp, inv_kw), 3)
    return round(max(mod_kwp, inv_kw, 0.0), 3)
