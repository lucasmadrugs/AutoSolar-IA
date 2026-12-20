"""Seleção de pranchas por evidência. Uma ficha sozinha não aprova um desenho."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal


# DIS-NOR-030 rev. 07, tabela 2, p. 62. Ligações M/T em 380/220 V.
NEO_TABELA_2 = ("neoenergia-celpe", "neoenergia-cosern", "neoenergia-brasilia")
# NT.00001.EQTL rev. 09, tabelas 1 e 2. RS limitado à rede 127/220 V da tabela 8.
EQ_TABELA_1 = ("equatorial-go", "equatorial-ma", "equatorial-pi", "equatorial-al")
EQ_TABELA_2 = ("equatorial-pa", "ceee-equatorial", "equatorial-ap")
EQUATORIAL_BT = EQ_TABELA_1 + EQ_TABELA_2
FECOERGS_BT = ("certel", "coprel", "cerfox", "cermissoes", "creral")
REGIONAIS_FN = ("hidropan", "dcelt", "nova-palma-uhenpal", "cerbranorte", *FECOERGS_BT)
REGIONAIS_BT = ("elfsm", "cerim", *REGIONAIS_FN)
SPECS = Path(__file__).resolve().parents[3] / "specs" / "unifilar"
Evidence = Literal["pendente_documento", "base_universal_pendente", "conforme_texto_norma",
                   "modelo_oficial_reproduzido"]


@dataclass(frozen=True)
class Layout:
    slug: str
    evidence: Evidence
    spec: dict | None = None
    render: Callable | None = None


def select_layout(slug: str, mode: str, sheet: str, connection: str) -> Layout:
    from .overrides import LAYOUTS, LIGHT, NOVA_PALMA

    if not re.fullmatch(r"[a-z0-9-]+", slug):
        raise ValueError("Identificador de concessionária inválido")
    path = SPECS / f"{slug}.json"
    if not path.is_file():
        return Layout(slug, "base_universal_pendente")
    spec = json.loads(path.read_text(encoding="utf-8"))
    if spec["concessionaria_slug"] != slug:
        raise ValueError("Especificação de outra concessionária")
    evidence = spec["tipo_evidencia"]
    if evidence in ("pendente_documento", "base_universal_pendente"):
        return Layout(slug, evidence, spec)
    digest = spec.get("sha256_fonte") or ""
    pages = spec.get("paginas_anexo_modelo")
    renderer = LAYOUTS.get((slug, digest, mode, sheet, connection))
    # A edição da Light no acervo não possui link direto. Aceitar só o PDF auditado.
    archived_light = (slug == "light" and digest == LIGHT and spec.get("origem_documento") == "supabase"
                      and spec.get("url_oficial") is None)
    # O endereço histórico é só proveniência. Nunca requisitar a URL HTTP.
    archived_np = (slug == "nova-palma-uhenpal" and digest == NOVA_PALMA
                   and spec.get("origem_documento") == "supabase"
                   and spec.get("url_oficial") == "http://www.novapalmaenergia.com.br/GD3.pdf")
    if archived_np:
        pages = spec.get("paginas_requisitos")
    if (renderer and evidence == "conforme_texto_norma"
            and re.fullmatch("[0-9a-f]{64}", digest)
            and spec.get("revisao_visual_humana") is False
            and spec.get("origem_documento") in ("supabase", "disco_local", "url_projeto", "busca_web_oficial")
            and all(spec.get(k) for k in ("norma_base", "revisao", "data_verificacao"))
            and (archived_light or archived_np or str(spec.get("url_oficial") or "").startswith("https://"))
            and pages and all(type(n) is int and n > 0 for n in pages)):
        return Layout(slug, evidence, spec, renderer)
    return Layout(slug, "base_universal_pendente", spec)
