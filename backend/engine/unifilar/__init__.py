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
    # Fallback nunca silencioso: condição exata que impediu a prancha específica.
    motivo_fallback: str | None = None


def select_layout(slug: str, mode: str, sheet: str, connection: str) -> Layout:
    from .overrides import LAYOUTS, LIGHT, NOVA_PALMA

    if not re.fullmatch(r"[a-z0-9-]+", slug):
        raise ValueError("Identificador de concessionária inválido")
    path = SPECS / f"{slug}.json"
    if not path.is_file():
        return Layout(slug, "base_universal_pendente", motivo_fallback=(
            f"Sem ficha de prancha registrada para {slug} "
            f"(modo {mode}, folha {sheet}, ligação {connection})."
        ))
    spec = json.loads(path.read_text(encoding="utf-8"))
    if spec["concessionaria_slug"] != slug:
        raise ValueError("Especificação de outra concessionária")
    evidence = spec["tipo_evidencia"]
    if evidence in ("pendente_documento", "base_universal_pendente"):
        motivo = spec.get("pendencia_normativa") or (
            f"Ficha de {slug} com evidência '{evidence}': sem desenho específico validado "
            f"para modo {mode}, folha {sheet}, ligação {connection}."
        )
        return Layout(slug, evidence, spec, motivo_fallback=motivo)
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
    falhas: list[str] = []
    if not renderer:
        combos = sorted({(m, f, c) for (s, _d, m, f, c) in LAYOUTS if s == slug})
        registradas = "; ".join(
            f"{m} {f} {'/'.join(sorted({c for (mm, ff, c) in combos if (mm, ff) == (m, f)}))}"
            for (m, f) in sorted({(m, f) for (m, f, _c) in combos})
        ) or "nenhuma"
        if any((m, f, c) == (mode, sheet, connection) for (m, f, c) in combos):
            falhas.append(
                f"sha256 da ficha de {slug} diverge do renderer registrado para "
                f"modo {mode}, folha {sheet}, ligação {connection}"
            )
        else:
            falhas.append(
                f"sem renderer registrado para {slug} · modo {mode} · folha {sheet} · "
                f"ligação {connection} (combinações registradas: {registradas})"
            )
    if evidence != "conforme_texto_norma":
        falhas.append(f"evidência da ficha é '{evidence}', não 'conforme_texto_norma'")
    if not re.fullmatch("[0-9a-f]{64}", digest):
        falhas.append("sha256_fonte da ficha ausente ou inválido")
    if spec.get("revisao_visual_humana") is not False:
        falhas.append("revisao_visual_humana da ficha não é false")
    if spec.get("origem_documento") not in ("supabase", "disco_local", "url_projeto", "busca_web_oficial"):
        falhas.append(f"origem_documento não aceita: {spec.get('origem_documento')!r}")
    faltando = [k for k in ("norma_base", "revisao", "data_verificacao") if not spec.get(k)]
    if faltando:
        falhas.append("ficha sem " + ", ".join(faltando))
    if not (archived_light or archived_np or str(spec.get("url_oficial") or "").startswith("https://")):
        falhas.append("url_oficial da ficha ausente ou não-HTTPS")
    if not (pages and all(type(n) is int and n > 0 for n in pages)):
        falhas.append("paginas_anexo_modelo da ficha ausentes ou inválidas")
    if not falhas:
        return Layout(slug, evidence, spec, renderer)
    return Layout(slug, "base_universal_pendente", spec, motivo_fallback=(
        f"Prancha específica de {slug} não aplicada: " + "; ".join(falhas) + "."
    ))
