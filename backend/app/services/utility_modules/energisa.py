"""Grupo Energisa • NDU 013 v9.0. Redes internas em ordem FN/FF, salvo tensão única."""

import re
from dataclasses import replace
from app.services.canonical_source import is_grupo_b_subgroup as _is_grupo_b
from .energisa_anexos import (
    COMPENSATION as COMPENSATION_FILE,
    MANIFEST as OFFICIAL_MANIFEST,
    PRINT as PRINT_FILE,
    SHEET,
    service as forms,
    survey,
)

FORCE_STUDY_ONLY = True
ID = "energisa/NDU013-v9"
ENTRY_REFERENCE = "NDU 013 v9.0 §8.2"
CODES = {
    "Energisa AC": "EAC",
    "Energisa RO": "ERO",
    "Energisa MT": "EMT",
    "Energisa MS": "EMS",
    "Energisa TO": "ETO",
    "Energisa PB": "EPB",
    "Energisa SE": "ESE",
    "Energisa Minas Rio": "EMR",
    "Energisa Sul-Sudeste": "ESS",
}
BY_SLUG = {name.lower().replace(" ", "-"): code for name, code in CODES.items()}
RETIRED = re.compile(
    r"\b(?:emg|enf|cflo|borborema|celb|nova friburgo|energisa (?:minas gerais|mg|nf))\b", re.IGNORECASE
)
DSV = "DSV externo não verificado na NDU 013 v9. Confirmar com a distribuidora. Ver elemento de desconexão na Tabela 11."
ICP = "aguardando assinatura ICP-Brasil pelo RT"
PROXY = "Procuração de terceiro em cartório ou ICP-Brasil. Confirmar no portal, item não localizado no recorte da NDU 013."
PLATE = "NDU 013.13 · junto ao padrão ou caixa de medição (25 × 18 cm como referência). PVC ou acrílico ≥ 1 mm, tinta anticorrosiva, sem adesivo."
ALERTS = {
    "placa": "O item 7.2.6(c) cita o item 10.8 para a placa. A sinalização aparece no item 11.9, p. 66.",
    "vigencia_001": "NDU 001 v7.0 · vigência informada de 01/11/2024 e histórico da p. 161 de 01/07/2024. Revalidar.",
    "vigencia_015": "NDU 015 v8.0 · início em 25/04/2026 e histórico da p. 104 de 26/10/2026. Revalidar.",
    "vigencia_003": "NDU 003 v8.1 · tabela de 01/11/2024 e capa informada de fevereiro/2025. Capa indisponível para conferência.",
    "vigencia_013": "NDU 013 v9.0 · início em 01/04/2026 e histórico da p. 69 registrado como 26/10/2026. Revalidar.",
    "ess_254": "A síntese cita apenas MRT monofásico. A Tabela 8 admite 254 V mono ou bifásico até 23 kW.",
    "ess_230": "A Tabela 4 marca 230/115 V na ESS, sem previsão correspondente na Tabela 7. Confirmar.",
    "enf": "A Tabela 6 cita ENF. A Tabela 3 cita EMR. Não presumir equivalência.",
    "ac_ro": "EAC/ERO nas tabelas 3 e 5 · rede 220/127 V sem limite de geração correspondente na Tabela 5.",
    "redes": "As Tabelas 4 e 8 divergem em 254 V para EMS/ESE. Confirmar atendimento.",
}
SCOPE = {
    "estudo": "Microgeração BT até 75 kW, um inversor string, medição direta, sem transformador. ESS em 220/127 V, inclusive monofásica a 127 V até 8,8 kW.",
    "pendente": {
        "mono_ess": "ESS monofásica · selecione ficha de inversor monofásico 127 V, redimensione e confirme fase-neutro e proteção FV 1P com o RT (Tabela 5).",
        "ess_254": "ESS em 254 V · Tabela 8. Confirmar rede, categoria, tensão de placa e padrão específico com a distribuidora.",
        "bess": "Híbrido ou bateria · desenhos NDU 013.21–013.24 sem implementação",
        "zero_grid": "Grid Zero / geração sem injeção · NDU 013 item 8.9",
        "power_reduction": "Redução de potência",
        "micro": "Microinversor · levantar os ramais CA por unidade, proteções e certificados. Conferir §11.8.",
        "multi": "Múltiplos inversores · fornecer ramais, MPPTs e proteções individuais e o diagrama de paralelismo.",
        "existing": "GD existente · anexar projeto aprovado e discriminar a ampliação (013.20, p. 90).",
        "transformer": "Transformador de acoplamento · informar relação, potência, ligação e proteções (013.01 e 013.05).",
        "indirect": "Medição indireta · confirmar TC/TP, relação de transformação e esquema da medição.",
        "island": "Operação isolada · verificar separação da rede, intertravamento e comutação com o RT.",
        "emuc": "Agrupamento / EMUC · NDU 003",
        "group_a": "Grupo A / MT ou minigeração · NDU 015",
        "phase": "Inversor mono em ligação trifásica · regra não verificada",
        "other": "Medição indireta, transformador ou topologia sem desenho conferido",
    },
}
NORMS = [
    "NDU 013 v9.0 · 01/04/2026",
    "NDU 015 v8.0 · 25/04/2026",
    "NDU 001 v7.0 · 01/11/2024",
    "NDU 003 v8.1 · vigência em conferência",
    "ABNT NBR 17193",
    "NBR IEC 62116",
    "Portaria Inmetro 515/2023 (altera a 140/2022)",
]
MANIFEST = {
    "id": ID,
    "normas": NORMS,
    "siglas": CODES,
    "escopo": SCOPE,
    "area": {
        "EPB": "Inclui a antiga Borborema",
        "ESS": "SP/MG/PR · 82 municípios, sede Presidente Prudente (informação do solicitante)",
    },
    "fontes": [
        "https://www.energisa.com.br/normas-tecnicas",
        "https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida",
        "https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao",
        "backend/assets/modelos_norma/modelo_diagrama_norma_energisa_ac.pdf",
        "backend/assets/modelos_norma/modelo_diagrama_norma_energisa_sul_sudeste.pdf",
        "docs/auditoria_unifilar/05_energisa_a.md",
        "specs/unifilar/energisa-sul-sudeste.json",
    ],
    "sha256_ndu013": "ed15ddaa396f4e469f37974ca8d689cee192d858ca9da927f1015daeb5363b38",
    "conferencia": "Recortes da NDU 013, pp. 21, 39–40, 44–46, 57–58, 66, 83, 98. Demais vigências informadas, sem revalidação online.",
    "divergencias": ALERTS,
    "placa": PLATE,
    "dsv": DSV,
    "procuracao": PROXY,
    "projeto": "NDU 013 §7.2.6, notas I a IV · acima de 10 kW, A1, PDF, ICP e declaração de instalação.",
    "campos": [
        "UC",
        "fases",
        "tensão",
        "disjuntor geral",
        "ambiente",
        "geração instalada",
        "modalidade",
        "coordenadas",
    ],
}
CHECKLIST = {
    "uc_and_form_ready": "Anexo I genérico. Conferir UC e substituir pelo modelo oficial.",
    "memorial_power_ok": "Anexo II genérico. Conferir PDF e Excel e preservar os nomes do modelo oficial.",
    "cad_ready": "Revisão visual pendente. Conferir o escopo e as pendências em Diagramas.",
    "plaque_ready": "Confirmar a instalação da placa. " + PLATE,
    "art_profile_ready": ICP,
    "client_doc_ready": PROXY,
    "coords_ready": "Validar coordenadas da UC. Acima de 10 kW, conferir planta UTM e vista frontal.",
    "credit_allocation_if_remote": "Anexo III genérico. Validar a modalidade de compensação e o rateio.",
}
DELIVERABLES = {
    "Anexo I · Solicitação de Orçamento de Conexão v9.0": "genérico com warning",
    "Anexo II · Memorial PDF + Excel": "genérico com warning",
    "Anexo III · Formulário de Sistema de Compensação": "genérico com warning",
    "Termo de Responsabilidade para paralelismo permanente": "ausente",
    "Orçamento de Conexão / Orçamento Estimado": "ausente",
    "Declaração de Conformidade — Redução de Potência": "ausente",
    "Declaração de Conformidade — GRID Zero": "ausente",
}
# (tabela, siglas, FN/FF, polos -> (tensão de conexão, kW mínimo, máximo))
TABLES = (
    (
        5,
        ("EMR", "ESE", "EMT", "EMS", "ESS"),
        "127/220",
        {1: (127, 0, 8.8), 2: (220, 0, 17.7), 3: (220, 0, 75)},
    ),
    (5, ("EAC", "ERO"), "120/240", {1: (120, 0, 7.5), 2: (240, 7.5, 37.5)}),
    (6, ("EPB", "ETO", "ESE", "EMT"), "220/380", {1: (220, 0, 15.4), 2: (380, 0, 26.3), 3: (380, 0, 75)}),
    (7, ("EMR", "ESE"), "115/230", {1: (115, 0, 8.05), 2: (230, 0, 23)}),
    (8, ("EMT", "ESS", "ESE"), "127/254", {1: (254, 0, 23), 2: (254, 0, 23)}),
    (8, ("ETO",), "220/440", {2: (440, 0, 23)}),
)


def deliveries(items):
    updates = {
        "formulario_acesso": {
            "title": "Anexo I · Solicitação de Orçamento de Conexão",
            "description": CHECKLIST["uc_and_form_ready"],
        },
        "diagrama_unifilar": {"description": "Prancha A1 de estudo. Desenhos 013.01 e 013.09. " + DSV},
        "diagrama_multifilar": {
            "description": "Trifilar de estudo 013.04 para BT trifásica sem transformador. O §7.2.6(b) admite unifilar ou trifilar."
        },
        "memorial_descritivo": {
            "title": "Anexo II · Memorial descritivo",
            "description": CHECKLIST["memorial_power_ok"],
        },
        "procuracao_cliente": {
            "title": "Procuração de terceiro",
            "description": PROXY,
            "requirement_level": "condicional",
        },
        "placa_advertencia": {
            "description": PLATE,
            "norm_ref": "NDU 013 §7.2.6(c), remissão a 10.8 · ver §11.9",
        },
        "croqui_localizacao": {
            "title": "Planta UTM e vista frontal acima de 10 kW",
            "requirement_level": "condicional",
            "norm_ref": "NDU 013 §7.2.6",
            "description": "Planta 013.11 e vista frontal 013.13 com levantamento real, em A1 e PDF.",
        },
        "lista_rateio": {"title": "Anexo III · Compensação e rateio"},
        "certificados_inmetro": {"norm_ref": "Portarias Inmetro 140/2022 e 515/2023 · NBR IEC 62116"},
        "protocolo_portal": {
            "description": "Conferir os modelos oficiais e as assinaturas antes de qualquer envio ao portal."
        },
    }
    return tuple(replace(item, **updates[item.code]) if item.code in updates else item for item in items)


def available_grids(code):
    return [g for _, codes, g, _ in TABLES if code in codes] + (
        ["127/220"] if code in ("EAC", "ERO") else []
    )


def connection(code, grid, poles):
    for table, codes, network, row in TABLES:
        if grid == network and code in codes and poles in row:
            return table, *row[poles]
    return None


def entry_voltage(code, grid, poles):
    if not grid:
        grid = "220/380" if code in ("EPB", "ETO") else "127/220"
    match = connection(code, grid, poles)
    return match[1] if match else int(grid.split("/")[int(poles != 1)])


def review_entry(project, code, config, poles, warnings, errors):

    grid = config.get("grid_voltage")
    power = project.inverter_power_kw
    match = connection(code, grid, poles)
    if grid == "127/220" and code in ("EAC", "ERO"):
        warnings.insert(0, ALERTS["ac_ro"])
    elif grid and not match:
        errors.append(
            f"NDU 013 §8.2, Tabelas 5–8 · {code} sem combinação validada para {grid} V e {poles} polo(s)."
        )
    elif match:
        table, _, low, high = match
        if not 0 < power <= high or power < low:
            errors.append(
                f"NDU 013 §8.2, Tabela {table} e Nota II · {power:g} kW fora de {low:g} a {high:g} kW. Rever o padrão."
            )
    if not grid and code in ("EAC", "ERO"):
        warnings.append("NDU 013 Tabela 5 · declarar a rede para verificar os limites de 120 e 240 V.")
    if power > 75:
        errors.append("Acima de 75 kW. Ver NDU 015 para minigeração.")
    if grid == "220/380" and code in ("EMT", "ESE"):
        warnings.append(
            "Rede residual 380/220 V no interior de MT e SE. Confirmar aprovação prévia (Tabela 1, Nota I)."
        )
    warnings.extend([DSV, "Conferir ramal, ligação e disjuntor pela NDU 001 (NDU 013 p. 46, Nota I)."])
    demo = project.status == "modelo"
    spd = entrance_spd("urbano_sem_pda" if demo else config.get("entrance_environment"))
    state = False if demo else config.get("generation_installed")
    if state is None:
        warnings.append("Informar se a microgeração já está instalada (NDU 013 §7.2.6, Nota IV).")
    return spd, "Pendente" if state is None else "Sim" if state else "Não"


def scope_errors(project, code, cfg):
    s = project.sizing_details or {}
    v = (s.get("bom") or {}).get("values", {})
    kind = s.get("inverter_type")
    grid = cfg.get("grid_voltage")
    cases = {
        "mono_ess": code == "ESS"
        and project.connection_type == "Monofásico"
        and grid != "127/254"
        and not (
            grid == "127/220"
            and s.get("nominal_voltage_v") == 127
            and "".join((s.get("inverter_phase") or "").upper().split()) == "MONOFÁSICO127V"
            and cfg.get("mono_fv_single_pole")
            and cfg.get("inverter_phases") in ("L1", "L2", "L3")
            and (not v or (v.get("poles") == 1 and v.get("arrangement") == "F+N+PE"))
        ),
        "ess_254": code == "ESS" and grid == "127/254",
        "group_a": not _is_grupo_b(cfg.get("subgroup"))
        or project.inverter_power_kw > 75
        or "Subestação" in v.get("entrance", ""),
        "micro": kind == "micro" or v.get("architecture") == "Microinversor",
        "bess": kind == "hybrid"
        or v.get("architecture") == "Híbrido"
        or v.get("battery") == "Sim"
        or cfg.get("bess"),
        "zero_grid": v.get("zero") or cfg.get("zero_grid"),
        "power_reduction": cfg.get("power_reduction") or cfg.get("scrpi"),
        "emuc": cfg.get("emuc")
        or cfg.get("multiple_units")
        or (cfg.get("official_forms") or {}).get("modality") == "multiplas",
        "phase": project.connection_type == "Trifásico"
        and "Trifásico" not in (s.get("inverter_phase") or ""),
        "multi": s.get("inverter_quantity") != 1,
        "existing": cfg.get("existing_generation") or (cfg.get("official_forms") or {}).get("existing_gd"),
        "transformer": cfg.get("coupling_transformer")
        or (cfg.get("official_forms") or {}).get("exclusive_transformer")
        or "Transformador" in v.get("entrance", ""),
        "indirect": cfg.get("indirect_metering") or "indireta" in v.get("entrance", ""),
        "island": cfg.get("off_grid"),
        "other": v.get("architecture") == "MLPE / Otimizado" or kind not in ("string", "micro", "hybrid"),
    }
    errors = [
        "NDU 013 v9.0 · fora do escopo. " + SCOPE["pendente"][k] for k, active in cases.items() if active
    ]
    if code in ("EAC", "ERO") and grid == "127/220":
        errors.append("NDU 013 §8.2 · " + ALERTS["ac_ro"])
    if grid and not cases["ess_254"] and grid != ("220/380" if code in ("EPB", "ETO") else "127/220"):
        errors.append(f"NDU 013 §8.2 · sem prancha validada para {code} em {grid} V.")
    if (
        v.get("afci") == "Dispensado"
        and (s.get("voc_max_corrected_v") or 0) > 120
        and (s.get("module_isc_a") or 0) > 20
    ):
        errors.append("NDU 013 §11.8 e Portaria 515/2023 · AFCI dispensado com Voc > 120 Vcc e Isc > 20 A.")
    return errors


def trifilar_errors(project, strings, disconnect, side):
    v = ((project.sizing_details or {}).get("bom") or {}).get("values", {})
    if (
        project.connection_type != "Trifásico"
        or disconnect
        or not strings
        or len({s.mppt_index for s in strings}) != len(strings)
        or sum(s.modules_in_series for s in strings) != project.module_count
        or (
            v
            and (
                v.get("poles") != 3
                or v.get("arrangement") != "3F+N+PE"
                or v.get("dr") not in ("Sem DR", "IDR")
                or v.get("dc_poles") != 2
                or v.get("fuse") != "Sem fusível"
                or v.get("branches")
                or v.get("runs", 1) != 1
            )
        )
    ):
        return [
            "NDU 013.04 p. 75 · trifilar para estudo 3F+N+PE, 3P e uma string por MPPT. DSV, DDR, fusíveis e circuitos paralelos exigem desenho específico. O §7.2.6(b) permite o unifilar."
        ]
    if side not in ("rede", "inversor"):
        return ["NDU 013.01 p. 72 e 013.04 p. 75 · confirme com o RT o lado do DPS CA em relação ao disjuntor FV em Homologação."]
    return []


def entry_errors(cfg):
    errors = []
    if not (cfg.get("grid_voltage") and cfg.get("entrance_breaker_a") and cfg.get("inverter_phases")):
        errors.append("NDU 013 §8.2 e Nota I · informar tensão, fases e disjuntor geral da UC.")
    if cfg.get("generation_installed") is None:
        errors.append("NDU 013 §7.2.6, Nota IV · informar se a geração está instalada.")
    return errors


def notices(code):
    common = [
        "NDU 013 §7.2.6(b), p. 39 · unifilar ou trifilar. Validar o projeto e a assinatura ICP-Brasil com o RT.",
        DSV,
        PROXY,
        ALERTS["placa"],
        ALERTS["vigencia_013"],
        ALERTS["vigencia_001"],
        ALERTS["vigencia_015"],
        ALERTS["vigencia_003"],
        "AFCI · NDU 013 §11.8 e Portaria 515/2023. Verificar Voc > 120 Vcc e Isc > 20 A, certificação e condições de dispensa.",
        "Anexos I, II e III genéricos. Substituir pelos modelos oficiais antes do protocolo.",
    ]
    relevant = {
        "ESS": ["ess_254", "ess_230"],
        "EMR": ["enf"],
        "EAC": ["ac_ro"],
        "ERO": ["ac_ro"],
        "EMS": ["redes"],
        "ESE": ["redes"],
    }
    return common + [ALERTS[key] for key in relevant.get(code, [])]


def document_errors(project, cfg, site, status):
    from app.services.location import confirmed
    from .coordinates import sirgas_utm

    issues = entry_errors(cfg.model_dump())
    if project.connection_type == "Trifásico":
        note = "NDU 013 · posição do DPS CA em relação ao disjuntor FV. 013.01 (p. 72) mostra o lado da rede e 013.04 (p. 75) o do inversor. "
        status["alertas_normativos"].append(note + (
            f"Lado selecionado para o estudo em ambas as pranchas — {cfg.ac_spd_side}. Validar coordenação com o RT."
            if cfg.ac_spd_side else "Unifilar segue a p. 72. Conferir com o RT antes de emitir o trifilar."
        ))
    if project.inverter_power_kw > 10 or cfg.site_survey is not None:
        try:
            centroid = confirmed(project, "centroide")
            if centroid:
                status["utm"] = centroid["utm"]
                status["generation_centroid"] = {"latitude": str(centroid["lat"]), "longitude": str(centroid["lon"])}
                if centroid["warnings"]:
                    issues.append("Revisar divergências do centroide da geração.")
                if centroid["utm"]["hemisferio"] != "Sul":
                    issues.append("Revisar o fuso Norte no módulo da Energisa.")
            else:
                if site.coordinates_source == "manual":  # prévia legada, sem valor protocolar
                    status["utm"] = sirgas_utm(site.latitude, site.longitude)
                raise ValueError("Confirme o centroide da geração em Cliente e UC.")
        except ValueError as exc:
            issues.append(f"NDU 013 §7.2.6(a) · UTM pendente. {exc}")
        issues.extend(survey.errors(project, cfg, status))
        if issues:
            issues.append(
                "NDU 013 §7.2.6, Notas I–III · conjunto de pranchas A1 e PDF incompleto, " + ICP + "."
            )
        else:
            status["alertas_normativos"].append(
                "Prancha 03B · planta e vista em A1 para revisão. Validar levantamento, ramais, aterramento e placa antes da assinatura ICP-Brasil."
            )
    return issues


def entrance_spd(scenario: str | None) -> str:
    """NDU-001 v7, p. 51, tabelas 2 e 3. Independente dos DPS do inversor."""
    if scenario == "urbano_sem_pda":
        return "DPS entrada II / 275 V / 6 mm² · urbano sem PDA"
    if scenario in {"urbano_com_pda", "rural"}:
        return "DPS entrada I / 275 V / 16 mm²"
    return "DPS entrada / confirmar local e PDA · NDU-001, p. 51"


# Flags polimórficas do contrato do módulo (consumidas pelo motor transversal sem condicionais por nome)
HANDLES_OWN_DISCONNECT_LAYOUT = True
STRICT_STUDY_BLOCKING = True
INCLUDES_EXCEL_MEMORIAL = True
INCLUDES_SEPARATE_COMPENSATION_PDF = True
FORCES_ICP_ART = True
REQUIRES_MANUAL_COORDS_IN_ART = True
SHOW_STUDY_BANNER = True
ALLOWS_RESIDUAL_BENEFICIARY_SUM = True
GROUNDING_SPEC = "Confirmar aterramento da UC, BEP, condutores e eletrodos conforme levantamento e NDU 001."


def severe_errors(project, code, cfg, entry, checks) -> list[str]:
    """Erros graves da NDU 013 v9 que bloqueiam exportação citando norma/item."""
    errs = list(scope_errors(project, code, cfg))
    if entry and entry.errors:
        errs.extend(f"{ENTRY_REFERENCE} · {item}" for item in entry.errors)
    for item in checks:
        if item.status == "error":
            errs.append(f"{ID} · {item.title}. {item.detail}")
    return errs


def evaluate_findings(project, code, cfg: dict, site, extra_fields: dict, entry, checks) -> list[dict]:
    """Pendências e erros graves estruturados da Energisa NDU 013 v9 para a Revisão final."""
    findings: list[dict] = []
    for err in scope_errors(project, code, cfg):
        findings.append({
            "codigo": "ENERGISA_ESCOPO",
            "titulo": "Fora do escopo declarado (NDU 013 v9)",
            "o_que_falta": err,
            "por_que_exigido": "Escopo suportado pela NDU 013 v9 no AutoSolar: BT até 75 kW, 1 inversor string, medição direta, sem transformador.",
            "norma_ref": "NDU 013 v9.0",
            "severidade": "erro_grave",
            "etapa_destino": "cliente_uc" if "monofásica" in err or "254" in err or "rede" in err.lower() else "equipamentos",
            "subetapa_destino": None,
            "campo_destino": "grid_voltage" if "rede" in err.lower() or "254" in err else None,
        })
    for err in entry_errors(cfg):
        is_gen = "instalada" in err
        findings.append({
            "codigo": "ENERGISA_ENTRADA_INSTALADA" if is_gen else "ENERGISA_ENTRADA_UC",
            "titulo": "Declaração de geração instalada" if is_gen else "Dados obrigatórios do padrão de entrada (NDU 013)",
            "o_que_falta": err,
            "por_que_exigido": "NDU 013 v9 exige declaração da tensão, fases, disjuntor geral e se a geração já está instalada.",
            "norma_ref": "NDU 013 v9.0 §7.2.6 Nota IV" if is_gen else "NDU 013 v9.0 §8.2 e Nota I",
            "severidade": "erro_grave",
            "etapa_destino": "documentos_concessionaria" if is_gen else "cliente_uc",
            "subetapa_destino": "energisa_anexo_i" if is_gen else None,
            "campo_destino": "generation_installed" if is_gen else "entrance_breaker_a",
        })
    if not cfg.get("entrance_environment"):
        findings.append({
            "codigo": "ENERGISA_AMBIENTE_DPS",
            "titulo": "Ambiente do padrão para seleção do DPS de entrada",
            "o_que_falta": "Informar se a UC é urbana sem PDA, urbana com PDA ou rural.",
            "por_que_exigido": "Define DPS de entrada Classe I (16 mm²) ou Classe II (6 mm²), independente do inversor.",
            "norma_ref": "NDU 001 v7.0 p. 51, Tabelas 2 e 3",
            "severidade": "pendencia",
            "etapa_destino": "cliente_uc",
            "subetapa_destino": None,
            "campo_destino": "entrance_environment",
        })
    if project.inverter_power_kw > 10:
        has_valid_gt10 = False
        if cfg.get("site_survey"):
            from app.schemas.homologation import HomologationConfigInput
            from app.services.location import confirmed as _confirmed_pt

            centroid_pt = _confirmed_pt(project, "centroide")
            if centroid_pt and not centroid_pt.get("warnings") and (centroid_pt.get("utm") or {}).get("hemisferio") == "Sul":
                try:
                    parsed_cfg = HomologationConfigInput(**{k: v for k, v in cfg.items() if k in HomologationConfigInput.model_fields})
                    survey_status: dict = {"utm": centroid_pt["utm"]}
                    has_valid_gt10 = len(survey.errors(project, parsed_cfg, survey_status)) == 0
                except Exception:
                    has_valid_gt10 = False
        if not has_valid_gt10:
            findings.append({
                "codigo": "ENERGISA_GT10_PRANCHAS",
                "titulo": "Planta UTM 013.11 e Vista Frontal 013.13 (> 10 kW)",
                "o_que_falta": "Acima de 10 kW exige planta de situação UTM (013.11) com limites/logradouros/derivação/ramal e vista frontal real (013.13) em A1 + PDF com ICP-Brasil.",
                "por_que_exigido": "O centroide SIRGAS 2000 isolado não substitui o levantamento real exigido acima de 10 kW.",
                "norma_ref": "NDU 013 v9.0 §7.2.6(a),(c) e Notas I–III",
                "severidade": "erro_grave",
                "etapa_destino": "diagramas",
                "subetapa_destino": None,
                "campo_destino": None,
            })
    allocations = cfg.get("credit_allocations") or []
    if len(allocations) > 6:
        findings.append({
            "codigo": "ENERGISA_ANEXO_III_CONTINUACAO",
            "titulo": "Continuação do Anexo III acima de 6 UCs beneficiárias (PDF oficial)",
            "o_que_falta": (
                f"Projeto possui {len(allocations)} UCs beneficiárias (PDF oficial tem 6 linhas úteis e a planilha XLSM tem 10 vagas)."
            ),
            "por_que_exigido": "Folha complementar gerada sem perder UCs, porém a aceitação da continuação ainda depende de confirmação junto à Energisa.",
            "norma_ref": "NDU 013 v9.0 · Anexo III (confirmação pendente)",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "energisa_anexo_iii",
            "campo_destino": "credit_allocations",
        })
    if not cfg.get("official_forms"):
        findings.append({
            "codigo": "ENERGISA_TEMPLATES_OFICIAIS",
            "titulo": "Projeto em modo estudo genérico (modelos oficiais Energisa disponíveis)",
            "o_que_falta": (
                "Os templates oficiais .xlsm (NDU 013 v9 / 015 v8) e Anexo III PDF já estão disponíveis no sistema. "
                "Ative 'Modelos oficiais para revisão' e complete o levantamento para preencher os anexos oficiais sem executar macros."
            ),
            "por_que_exigido": "Enquanto o projeto estiver no modo estudo genérico, os Anexos I, II e III são minutas simplificadas (`apto_para_protocolo = false`).",
            "norma_ref": "NDU 013 v9.0 · §7.2.6",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "energisa_anexo_i",
            "campo_destino": None,
        })
    return findings


def get_manifest():
    """Retorna o ManifestoModulo completo da Energisa NDU 013 v9.0 (módulo de referência)."""
    from .manifest import (
        CampoManifesto,
        CampoOpcao,
        DocumentoManifesto,
        EscopoDeclarado,
        ForaDeEscopoItem,
        IdentidadeManifesto,
        InstrucoesProtocolo,
        ManifestoModulo,
        NormaReferencia,
        PlacaAdvertenciaSpec,
        RequisitosDiagrama,
        SubetapaDocumento,
        TemplateOficialMeta,
        ValidacaoManifesto,
    )

    return ManifestoModulo(
        identidade=IdentidadeManifesto(
            id=ID,
            grupo="Grupo Energisa",
            distribuidoras=dict(CODES),
            normas=[
                NormaReferencia(
                    codigo="NDU 013 v9.0",
                    titulo="Critérios para Conexão em Baixa Tensão de Acessantes de Geração Distribuída",
                    revisao="v9.0",
                    vigencia="01/04/2026 (capa) · histórico p. 69 registra 26/10/2026",
                    vigencia_confirmada=False,
                    evidencia="Recortes NDU 013 pp. 21, 39–40, 44–46, 57–58, 66, 83, 98 · SHA-256 ed15ddaa...3b38",
                    divergencia=ALERTS["vigencia_013"],
                ),
                NormaReferencia(
                    codigo="NDU 001 v7.0",
                    titulo="Fornecimento de Energia Elétrica em Tensão Secundária (Edificações Individuais)",
                    revisao="v7.0",
                    vigencia="01/11/2024 (informada) · histórico p. 161 registra 01/07/2024",
                    vigencia_confirmada=False,
                    evidencia="Recortes NDU 001 pp. 21, 50–52, 73, 78 · docs/auditoria_unifilar/05_energisa_a.md",
                    divergencia=ALERTS["vigencia_001"],
                ),
                NormaReferencia(
                    codigo="NDU 015 v8.0",
                    titulo="Critérios para Conexão em Média Tensão de Acessantes de GD",
                    revisao="v8.0",
                    vigencia="25/04/2026 (capa) · histórico p. 104 registra 26/10/2026",
                    vigencia_confirmada=False,
                    evidencia="Referência de exclusão para MT / > 75 kW",
                    divergencia=ALERTS["vigencia_015"],
                ),
                NormaReferencia(
                    codigo="NDU 003 v8.1",
                    titulo="Fornecimento em Tensão Secundária a Edificações com Múltiplas UCs (EMUC)",
                    revisao="v8.1",
                    vigencia="01/11/2024 (tabela) · capa relatada fev/2025 (indisponível)",
                    vigencia_confirmada=False,
                    evidencia="Referência de exclusão para agrupamento/EMUC",
                    divergencia=ALERTS["vigencia_003"],
                ),
            ],
            fontes=list(MANIFEST["fontes"]),
            status_modulo="referencia",
            promessa_honesta=(
                "Módulo de referência NDU 013 v9.0 (estudo técnico com bloqueios normativos). "
                "Templates oficiais .xlsm e Anexo III PDF estão disponíveis no repositório e são preenchidos "
                "por patch OOXML/overlay sem execução de macros no servidor; conferência do RT, assinatura "
                "ICP-Brasil externa, ART/TRT e procuração (quando aplicável) continuam obrigatórios, e a "
                "plataforma não promete aprovação automática."
            ),
            divergencias_registradas=dict(ALERTS),
        ),
        escopo=EscopoDeclarado(
            resumo_suportado=SCOPE["estudo"],
            ligacoes_suportadas=["Bifásico", "Trifásico"],
            tensoes_suportadas={code: available_grids(code) for code in CODES.values()},
            potencia_min_kw=0.0,
            potencia_max_kw=75.0,
            topologias_suportadas=["inversor_string_unico_bt_medicao_direta"],
            fora_de_escopo=[
                ForaDeEscopoItem(codigo=k, descricao=desc, acao_bloqueio="bloquear_exportacao", norma_ref="NDU 013 v9.0")
                for k, desc in SCOPE["pendente"].items()
            ],
        ),
        subetapas=[
            SubetapaDocumento(
                id="energisa_anexo_i",
                ordem=1,
                codigo="4.1",
                titulo="Anexo I — Solicitação/Orçamento de Conexão",
                descricao=(
                    "Reúne identificação da UC, enquadramento da rede, situação da geração já instalada "
                    "e declaração de grupos geradores existentes (aba FORMULARIO do .xlsm oficial)."
                ),
                quando_se_aplica="Sempre aplicável em toda solicitação BT na Energisa.",
                aplicabilidade="sempre",
                campos_ids=[
                    "uc_number",
                    "consumer_class",
                    "subgroup",
                    "generation_installed",
                    "declaracao_gerador_existente",
                    "remote_self_consumption",
                ],
                documentos_ids=["energisa_anexo_i_xlsm_pdf"],
                observacoes_norma=[
                    "Na NDU 013 v9.0, o arquivo oficial .xlsm unifica Anexo I (FORMULARIO) e Anexo II (MD-SOLAR).",
                    "Macro de planilha nunca é executada no servidor.",
                ],
            ),
            SubetapaDocumento(
                id="energisa_anexo_ii",
                ordem=2,
                codigo="4.2",
                titulo="Anexo II — Memorial descritivo",
                descricao=(
                    "Consolida dados técnicos do arranjo, proteções, cabeamento, DPS de entrada (NDU 001 p. 51) "
                    "e memória de cálculo (aba MD-SOLAR do mesmo .xlsm + PDF correspondente)."
                ),
                quando_se_aplica="Sempre aplicável; compartilha a planilha oficial do Anexo I (não cria arquivo paralelo inventado).",
                aplicabilidade="sempre",
                campos_ids=["entrance_environment", "observacoes_memorial_energisa"],
                documentos_ids=["energisa_anexo_ii_memorial"],
                observacoes_norma=[
                    "A página 98 da NDU 013 v9 exibe apenas referência visual; o preenchimento usa o .xlsm oficial preservando fórmulas e nomes.",
                    "A aba DU-SOLAR da planilha não substitui a prancha CAD A1.",
                ],
            ),
            SubetapaDocumento(
                id="energisa_anexo_iii",
                ordem=3,
                codigo="4.3",
                titulo="Anexo III — Sistema de Compensação",
                descricao=(
                    "Rateio de créditos entre UCs beneficiárias (percentuais somando ≤ 100%, resíduo na geradora) "
                    "ou cadastro/alteração/descadastramento de compensação."
                ),
                quando_se_aplica="Somente quando houver UCs beneficiárias ou solicitação de cadastro/alteração/descadastramento.",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                campos_ids=["tipo_operacao_compensacao", "credit_allocations"],
                documentos_ids=["energisa_anexo_iii_pdf"],
                observacoes_norma=[
                    "Sem beneficiárias ou alteração, esta subetapa não se aplica e o dossiê registra Anexo III como 'não aplicável'.",
                    "O PDF oficial tem 6 linhas úteis (planilha XLSM tem 10 vagas); acima de 6 UCs, folha complementar é gerada sem perder UCs, sujeita a confirmação com a Energisa.",
                ],
            ),
            SubetapaDocumento(
                id="energisa_complementares",
                ordem=4,
                codigo="4.4",
                titulo="ART/TRT · Procuração · Comprovação do inversor",
                descricao=(
                    "Verificação dos anexos obrigatórios/condicionais: ART/TRT emitida no conselho, procuração "
                    "quando solicitante ≠ titular, fichas oficiais dos equipamentos e comprovação do inversor."
                ),
                quando_se_aplica="ART/TRT e comprovação do inversor sempre. Procuração somente quando solicitante ≠ titular.",
                aplicabilidade="sempre",
                campos_ids=["applicant_is_holder"],
                documentos_ids=["energisa_prancha_cad", "energisa_procuracao", "energisa_inmetro"],
                uploads_ids=["procuracao_assinada", "art_assinada"],
                observacoes_norma=[PROXY, ICP],
            ),
        ],
        campos=[
            CampoManifesto(
                id="uc_number",
                canonico=True,
                editavel=False,
                rotulo="Número da Unidade Consumidora (UC)",
                tipo="text",
                origem="fatura",
                obrigatorio_quando="sempre",
                norma_ref="NDU 013 v9.0 · Anexo I",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="consumer_class",
                canonico=True,
                editavel=False,
                rotulo="Classe de consumo",
                tipo="select",
                origem="fatura",
                obrigatorio_quando="sempre",
                norma_ref="NDU 013 v9.0 · Anexo I",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="subgroup",
                canonico=True,
                editavel=False,
                rotulo="Subgrupo tarifário (Grupo B / A)",
                tipo="select",
                origem="fatura",
                obrigatorio_quando="sempre",
                norma_ref="NDU 013 v9.0 · NDU 015 v8.0",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="generation_installed",
                canonico=True,
                editavel=False,
                rotulo="O sistema FV DESTE projeto já está instalado na UC?",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="NDU 013 v9.0 §7.2.6, Nota IV",
                etapa_origem="cliente_uc",
                dica="Obrigatório declarar Sim ou Não (Nota IV). Não confundir com outra GD existente anterior (ampliação).",
            ),
            CampoManifesto(
                id="declaracao_gerador_existente",
                canonico=False,
                rotulo="Já existia OUTRA geração / GD anterior na UC?",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="Não possui", rotulo="Não possui outra geração ou gerador existente"),
                    CampoOpcao(valor="Possui GD existente", rotulo="Já existia outra GD (ampliação — fora do escopo automático)"),
                    CampoOpcao(valor="Possui grupo gerador", rotulo="Possui grupo gerador particular (declarar intertravamento)"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="NDU 013 v9.0 Seção 6 item 'i'",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="remote_self_consumption",
                canonico=True,
                editavel=False,
                rotulo="Haverá UCs beneficiárias ou alteração de compensação (Anexo III)?",
                tipo="boolean",
                origem="manual",
                norma_ref="NDU 013 v9.0 · Anexo III",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="entrance_environment",
                canonico=True,
                editavel=False,
                rotulo="Ambiente do padrão de entrada (para DPS NDU 001)",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="urbano_sem_pda", rotulo="Urbano sem PDA (DPS Classe II · 6 mm²)"),
                    CampoOpcao(valor="urbano_com_pda", rotulo="Urbano com PDA (DPS Classe I · 16 mm²)"),
                    CampoOpcao(valor="rural", rotulo="Rural (DPS Classe I · 16 mm²)"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="NDU 001 v7.0 p. 51, Tabelas 2 e 3",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="observacoes_memorial_energisa",
                canonico=False,
                rotulo="Observações complementares do Anexo II (MD-SOLAR)",
                tipo="textarea",
                origem="manual",
                norma_ref="NDU 013 v9.0 · Anexo II",
                etapa_origem="documentos_concessionaria",
                dica="Informações adicionais de carga ou condições do padrão para conferência do RT.",
            ),
            CampoManifesto(
                id="tipo_operacao_compensacao",
                canonico=False,
                rotulo="Tipo de operação no Anexo III",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="cadastro", rotulo="Cadastro inicial de compensação"),
                    CampoOpcao(valor="alteracao", rotulo="Alteração de rateio / UCs beneficiárias"),
                    CampoOpcao(valor="descadastramento", rotulo="Descadastramento de UC beneficiária"),
                ],
                obrigatorio_quando="tem_beneficiarias_ou_rateio",
                norma_ref="NDU 013 v9.0 · Anexo III",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="credit_allocations",
                canonico=True,
                editavel=False,
                rotulo="UCs beneficiárias e percentuais de rateio",
                tipo="credit_allocations",
                origem="manual",
                obrigatorio_quando="tem_beneficiarias_ou_rateio",
                validacao_formato="percentual_0_100_soma_lte_100",
                norma_ref="NDU 013 v9.0 · Anexo III",
                etapa_origem="documentos_concessionaria",
                dica="A soma dos percentuais das beneficiárias deve ser ≤ 100% (resíduo fica na UC geradora).",
            ),
            CampoManifesto(
                id="applicant_is_holder",
                canonico=True,
                editavel=False,
                rotulo="O próprio titular assina e protocola a solicitação",
                tipo="boolean",
                origem="manual",
                norma_ref="NDU 013 v9.0 · Procuração",
                etapa_origem="documentos_concessionaria",
            ),
        ],
        documentos=[
            DocumentoManifesto(
                id="energisa_anexo_i_xlsm_pdf",
                nome_oficial="Anexo I — Formulário de Orçamento de Conexão (v9.0)",
                anexo_correspondente="Anexo I (.xlsm aba FORMULARIO + PDF)",
                aplicabilidade="sempre",
                status_template="oficial_preenchido",
                template_oficial=TemplateOficialMeta(
                    arquivo=SHEET,
                    versao=str(OFFICIAL_MANIFEST["xlsm"]["versao_informada"]),
                    hash_sha256=str(OFFICIAL_MANIFEST["xlsm"]["sha256"]),
                    origem=str(OFFICIAL_MANIFEST["origem"]),
                ),
                adapter_gerador="official_sheet",
                nome_arquivo_saida=SHEET,
                preservar_nome_oficial=True,
                assinatura_exigida=ICP,
                nao_substitui=["Revisão técnica e assinatura ICP-Brasil do RT", "Macros permanecem desabilitadas"],
                norma_ref="NDU 013 v9.0 · Anexo I",
            ),
            DocumentoManifesto(
                id="energisa_anexo_ii_memorial",
                nome_oficial="Anexo II — Memorial Descritivo (MD-SOLAR)",
                anexo_correspondente="Anexo II (mesmo .xlsm do Anexo I + PDF)",
                aplicabilidade="sempre",
                status_template="oficial_preenchido",
                template_oficial=TemplateOficialMeta(
                    arquivo=SHEET,
                    versao=str(OFFICIAL_MANIFEST["xlsm"]["versao_informada"]),
                    hash_sha256=str(OFFICIAL_MANIFEST["xlsm"]["sha256"]),
                    origem=str(OFFICIAL_MANIFEST["origem"]),
                ),
                adapter_gerador="official_print",
                nome_arquivo_saida=PRINT_FILE,
                preservar_nome_oficial=True,
                assinatura_exigida=ICP,
                nao_substitui=["Prancha CAD A1 (DU-SOLAR não substitui prancha)"],
                norma_ref="NDU 013 v9.0 · Anexo II (p. 98)",
            ),
            DocumentoManifesto(
                id="energisa_anexo_iii_pdf",
                nome_oficial="Anexo III — Formulário de Sistema de Compensação",
                anexo_correspondente="Anexo III (PDF oficial)",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                status_template="oficial_preenchido",
                template_oficial=TemplateOficialMeta(
                    arquivo=COMPENSATION_FILE,
                    versao=str(OFFICIAL_MANIFEST["pdf"]["revisao"] or "sem-revisao-declarada"),
                    hash_sha256=str(OFFICIAL_MANIFEST["pdf"]["sha256"]),
                    origem=str(OFFICIAL_MANIFEST["origem"]),
                ),
                adapter_gerador="official_compensation",
                nome_arquivo_saida=COMPENSATION_FILE,
                preservar_nome_oficial=True,
                assinatura_exigida="Titular ou procurador (" + PROXY + ")",
                nao_substitui=["Assinatura do titular ou procurador e confirmação da folha de continuação > 6 UCs"],
                norma_ref="NDU 013 v9.0 · Anexo III",
            ),
            DocumentoManifesto(
                id="energisa_prancha_cad",
                nome_oficial="Prancha CAD A1 (NDU 013.01 + 013.09)",
                anexo_correspondente="Diagrama Unifilar + Blocos (e Planta UTM 013.11 + Vista Frontal 013.13 > 10 kW)",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia="Prancha A1 de estudo conforme texto da norma (revisão visual humana pendente; acima de 10 kW faltam planta 013.11 e vista frontal 013.13).",
                adapter_gerador="unifilar_cad",
                nome_arquivo_saida="03_Diagrama_Unifilar.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Planta de Situação UTM 013.11 e Vista Frontal 013.13 (> 10 kW)"],
                norma_ref="NDU 013 v9.0 §7.2.6 e Seção 13",
            ),
            DocumentoManifesto(
                id="energisa_procuracao",
                nome_oficial="Procuração de Terceiro",
                anexo_correspondente="Procuração (somente solicitante ≠ titular)",
                aplicabilidade="solicitante_diferente_titular",
                status_template="generico_estudo",
                declaracao_ausencia=PROXY,
                adapter_gerador="procuracao",
                nome_arquivo_saida="06_Procuracao_Cliente.pdf",
                assinatura_exigida="Titular da UC (cartório ou ICP-Brasil — confirmar no portal)",
                norma_ref="NDU 013 v9.0 · Procuração (ressalva pp. 27/101)",
            ),
            DocumentoManifesto(
                id="energisa_inmetro",
                nome_oficial="Certificados INMETRO e Datasheets",
                anexo_correspondente="Portarias INMETRO 140/2022 e 515/2023",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia="Confira as fichas oficiais dos modelos exatos e a comprovação INMETRO do inversor.",
                adapter_gerador="datasheets",
                nome_arquivo_saida="05_Datasheets_e_Inmetro.pdf",
                assinatura_exigida="Não se aplica",
                norma_ref="Portarias INMETRO 140/2022 e 515/2023 · NBR IEC 62116",
            ),
        ],
        validacoes=[
            ValidacaoManifesto(
                codigo="ENERGISA_TABELAS_5_8",
                titulo="Limites de ligação, tensão e potência (Tabelas 5 a 8)",
                severidade="erro_grave",
                norma_ref="NDU 013 v9.0 §8.2, Tabelas 5–8",
                etapa_destino="cliente_uc",
                campo_destino="grid_voltage",
                descricao="Valida combinação distribuidora × rede × polos × faixa de potência.",
            ),
            ValidacaoManifesto(
                codigo="ENERGISA_AFCI",
                titulo="Verificação de AFCI (Voc > 120 Vcc e Isc > 20 A)",
                severidade="erro_grave",
                norma_ref="NDU 013 v9.0 §11.8 · Portaria INMETRO 515/2023",
                etapa_destino="equipamentos",
                descricao="Bloqueia dispensa indevida de AFCI acima de 120 Vcc e 20 A.",
            ),
            ValidacaoManifesto(
                codigo="ENERGISA_GT10_UTM",
                titulo="Coordenadas SIRGAS 2000 / Planta 013.11 / Vista Frontal 013.13 (> 10 kW)",
                severidade="erro_grave",
                norma_ref="NDU 013 v9.0 §7.2.6(a),(c)",
                etapa_destino="cliente_uc",
                campo_destino="latitude",
                descricao="Acima de 10 kW exige coordenada real confirmada, planta UTM 013.11 e vista frontal 013.13.",
            ),
            ValidacaoManifesto(
                codigo="ENERGISA_ESCOPO_RESTRITO",
                titulo="Restrições declaradas de escopo (ESS mono/254V, >75 kW, micro, BESS, EMUC)",
                severidade="erro_grave",
                norma_ref="NDU 013 v9.0 · NDU 015 v8.0 · NDU 003 v8.1",
                etapa_destino="equipamentos",
                descricao="Topologias fora do recorte automático permanecem bloqueadas com pendência explícita.",
            ),
        ],
        diagramas=RequisitosDiagrama(
            tipos_exigidos=["unifilar", "diagrama_blocos"],
            tipos_condicionais={
                "planta_situacao_utm": "potencia_gt_10",
                "vista_frontal_padrao": "potencia_gt_10",
            },
            formato_folha_padrao="A1",
            versao_dxf="AC1024",
            regra_cor="padrao_cad",
            dsv_obrigatorio_bt_com_inversor=False,
            dsv_regra=DSV,
            placa_advertencia=PlacaAdvertenciaSpec(
                dimensoes_mm="250 × 180 mm (25 × 18 cm, referência gráfica)",
                texto="CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA",
                material="PVC ou acrílico ≥ 1 mm, tinta anticorrosiva",
                quantidade_minima=1,
                fixacao="Junto à medição",
                proibicoes=["Sem adesivos", "Sem publicidade ou logotipo de integrador"],
                exige_endereco=False,
                norma_ref="NDU 013.13 · §11.9 (remissão divergente a 10.8 em §7.2.6(c))",
                confirmada=False,
            ),
            renderer_adapter="engine.unifilar.overrides.energisa:render",
            regras_graficas=[
                "Prancha A1 paisagem com Unifilar NDU 013.01 + Diagrama de Blocos NDU 013.09.",
                "A aba DU-SOLAR da planilha oficial não substitui a prancha CAD separada (PDF + DXF).",
                "Carimbo próprio AutoSolar; revisão visual humana pendente.",
            ],
        ),
        protocolo=InstrucoesProtocolo(
            canal_portal="Portal GD Energisa / Energisa On",
            portal_url="https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida",
            ordem_upload=[
                "Anexo I + II (.xlsm oficial + PDF correspondente)",
                "Anexo III — Compensação (somente se houver beneficiárias ou alteração)",
                "Prancha CAD A1 (PDF + DXF separados)",
                "ART/TRT emitida no CREA/CFT",
                "Certificados INMETRO e Datasheets",
                "Procuração (somente se solicitante ≠ titular)",
            ],
            nomes_esperados=[
                "Preservar o nome original do arquivo .xlsm oficial da Energisa ao substituir o Anexo I/II.",
            ],
            passos_externos_integrador=[
                "Baixar e preencher o .xlsm oficial da NDU 013 v9 e o PDF oficial do Anexo III (se aplicável).",
                "Emitir a ART/TRT no conselho e anexar o PDF. Assinar os documentos técnicos aplicáveis com certificado ICP-Brasil do RT.",
                "Acima de 10 kW, anexar Planta de Situação UTM (013.11) e Vista Frontal real (013.13).",
                "Protocolar diretamente no portal Energisa com o login do acessante ou procurador.",
            ],
            prazos_criticos=[
                "Orçamento de conexão: 15 dias (REN 1.000/2021).",
                "Vistoria: 7 dias úteis após solicitação.",
            ],
            procuracao_regra="Obrigatória somente quando o solicitante/protocolante for diferente do titular da UC.",
            procuracao_exige_cartorio_ou_icp=PROXY,
        ),
    )

