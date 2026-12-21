"""Grupo Energisa • NDU 013 v9.0. Redes internas em ordem FN/FF, salvo tensão única."""

import re
from dataclasses import replace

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
PLATE = "NDU 013.13 · 25 × 18 cm junto à medição. PVC ou acrílico ≥ 1 mm, tinta anticorrosiva, sem adesivo."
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
    "estudo": "Microgeração BT até 75 kW, um inversor string, medição direta, sem transformador. ESS bi/trifásica em 220/127 V.",
    "pendente": {
        "mono_ess": "ESS monofásica 127 V ou MRT 254 V e ESS bifásica 254 V sem desenho validado.",
        "bess": "Híbrido ou bateria · desenhos NDU 013.21–013.24 sem implementação",
        "zero_grid": "Grid Zero / geração sem injeção · NDU 013 item 8.9",
        "power_reduction": "Redução de potência",
        "micro": "Microinversor",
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
    (5, ("EMR", "ESE", "EMT", "EMS", "ESS"), "127/220", {1: (127, 0, 8.8), 2: (220, 0, 17.7), 3: (220, 0, 75)}),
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
        "diagrama_multifilar": {"description": "Modelo específico pendente de implementação e revisão visual."},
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
    return [g for _, codes, g, _ in TABLES if code in codes] + (["127/220"] if code in ("EAC", "ERO") else [])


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
        "mono_ess": code == "ESS" and (project.connection_type == "Monofásico" or grid == "127/254"),
        "group_a": not (cfg.get("subgroup") or "Grupo B").startswith("Grupo B")
        or project.inverter_power_kw > 75
        or "Subestação" in v.get("entrance", ""),
        "micro": kind == "micro" or v.get("architecture") == "Microinversor",
        "bess": kind == "hybrid"
        or v.get("architecture") == "Híbrido"
        or v.get("battery") == "Sim"
        or cfg.get("bess"),
        "zero_grid": v.get("zero") or cfg.get("zero_grid"),
        "power_reduction": cfg.get("power_reduction") or cfg.get("scrpi"),
        "emuc": cfg.get("emuc") or cfg.get("multiple_units"),
        "phase": project.connection_type == "Trifásico" and "Trifásico" not in (s.get("inverter_phase") or ""),
        "other": any(cfg.get(k) for k in ("indirect_metering", "coupling_transformer", "off_grid"))
        or any(x in v.get("entrance", "") for x in ("Transformador", "indireta"))
        or v.get("architecture") == "MLPE / Otimizado"
        or s.get("inverter_quantity") != 1
        or kind not in ("string", "micro", "hybrid"),
    }
    errors = ["NDU 013 v9.0 · fora do escopo. " + SCOPE["pendente"][k] for k, active in cases.items() if active]
    if code in ("EAC", "ERO") and grid == "127/220":
        errors.append("NDU 013 §8.2 · " + ALERTS["ac_ro"])
    if grid and grid != ("220/380" if code in ("EPB", "ETO") else "127/220"):
        errors.append(f"NDU 013 §8.2 · sem prancha validada para {code} em {grid} V.")
    if (
        v.get("afci") == "Dispensado"
        and (s.get("voc_max_corrected_v") or 0) > 120
        and (s.get("module_isc_a") or 0) > 20
    ):
        errors.append("NDU 013 §11.8 e Portaria 515/2023 · AFCI dispensado com Voc > 120 Vcc e Isc > 20 A.")
    return errors


def entry_errors(cfg):
    errors = []
    if not (cfg.get("grid_voltage") and cfg.get("entrance_breaker_a") and cfg.get("inverter_phases")):
        errors.append("NDU 013 §8.2 e Nota I · informar tensão, fases e disjuntor geral da UC.")
    if cfg.get("generation_installed") is None:
        errors.append("NDU 013 §7.2.6, Nota IV · informar se a geração está instalada.")
    return errors


def notices(code):
    common = [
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
    if project.inverter_power_kw > 10:
        try:
            centroid = confirmed(project, "centroide")
            if centroid:
                status["utm"] = centroid["utm"]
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
        issues.extend(
            [
                "NDU 013 §7.2.6(a) · falta planta UTM 013.11 com limites, ruas, derivação, ramal e ponto de entrega.",
                "NDU 013 §7.2.6(c) · falta vista frontal real 013.13 com medição, aterramento e placa.",
                "NDU 013 §7.2.6, Notas I–III · conjunto de pranchas A1 e PDF incompleto, " + ICP + ".",
            ]
        )
    return issues


def entrance_spd(scenario: str | None) -> str:
    """NDU-001 v7, p. 51, tabelas 2 e 3. Independente dos DPS do inversor."""
    if scenario == "urbano_sem_pda":
        return "DPS entrada II / 275 V / 6 mm² · urbano sem PDA"
    if scenario in {"urbano_com_pda", "rural"}:
        return "DPS entrada I / 275 V / 16 mm²"
    return "DPS entrada / confirmar local e PDA · NDU-001, p. 51"
