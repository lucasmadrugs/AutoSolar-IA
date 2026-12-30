"""Folha de transcrição lado a lado para o Portal GD Neoenergia Elektro (sem iframe/automação)."""
from __future__ import annotations

from typing import Any

from app.services.canonical_source import read_canonical_source
from .evidence import owns_key, safe_archive_path
from .profiles import ELEKTRO, PROFILES, UPLOADS
from .validation import digits, fields, state_for

_PORTAL_REMINDERS = (
    {
        "id": "cnae",
        "titulo": "CNAE da atividade",
        "detalhe": "Se solicitado pelo Portal GD para UC comercial/industrial (ou código residencial aplicável).",
    },
    {
        "id": "carga_instalada",
        "titulo": "Carga instalada / demanda cadastrada",
        "detalhe": "Conferir e informar diretamente no Portal GD conforme fatura e levantamento da UC.",
    },
    {
        "id": "ramal",
        "titulo": "Tipo e bitola do ramal",
        "detalhe": "Selecionar aéreo/subterrâneo e bitola real conforme o padrão de entrada (DIS-NOR-030).",
    },
    {
        "id": "fator_potencia",
        "titulo": "Fator de potência (FP)",
        "detalhe": "Confirmar no Portal GD (mínimo regulatório usual 0,92 conforme DIS-NOR-031).",
    },
    {
        "id": "corrente_interrupcao_ka",
        "titulo": "Capacidade de interrupção do disjuntor geral (kA)",
        "detalhe": "Conferir na etiqueta do disjuntor de entrada (ex.: 3 kA, 4,5 kA, 6 kA ou 10 kA).",
    },
    {
        "id": "tecnologia_conexao",
        "titulo": "Tecnologia de conexão / fonte",
        "detalhe": "Selecionar Solar Fotovoltaica com inversor grid-tie conforme o equipamento do projeto.",
    },
    {
        "id": "declaracoes_portal",
        "titulo": "Declarações e assinaturas no Portal GD",
        "detalhe": "Ler e marcar as declarações no portal e confirmar se a assinatura gov.br/ICP-Brasil é exigida.",
    },
)


def _fmt_num(value: Any, decimals: int = 2) -> str:
    if value in (None, ""):
        return ""
    try:
        return f"{float(value):.{decimals}f}".replace(".", ",")
    except (TypeError, ValueError):
        return str(value)


def build_elektro_portal_sheet(
    project: Any,
    profile: Any,
    dossier: Any,
    eng: Any,
    coords_bundle: dict[str, Any],
) -> dict[str, Any]:
    """Constrói a folha assistida de transcrição para NEO-ELEKTRO a partir da fonte única."""
    from .profiles import ORDER_DISPOSITIONS
    from .validation import meter_breaker_summary

    source = read_canonical_source(project)
    cfg = project.homologation_config or {}
    state = state_for(project)
    values = fields(project)
    eq, dc, ac = eng.equipment, eng.dc_circuit, eng.ac_circuit
    gms = coords_bundle.get("gms") or {}
    utm = coords_bundle.get("utm") or {}
    from app.services.canonical_source import resolve_applicant_is_holder

    is_holder = resolve_applicant_is_holder(project, state, cfg)
    raw_allocations = list(cfg.get("credit_allocations") or [])
    beneficiarias = [
        {
            "uc_number": str(row.get("uc_number") or ""),
            "holder_name": str(row.get("holder_name") or ""),
            "document": str(row.get("document") or ""),
            "address": str(row.get("address") or ""),
            "percentage": float(row.get("percentage") or 0),
        }
        for row in raw_allocations
        if isinstance(row, dict)
    ]
    mb = meter_breaker_summary(values)
    disp_label = dict(ORDER_DISPOSITIONS).get(mb["disposicao"] or "", "")
    diagram_status = (
        f"Confirmado ({disp_label})"
        if mb["confirmed"] and disp_label
        else "Ordem medidor × disjuntor pendente de confirmação escrita"
    )
    strings_summary = "; ".join(
        f"S{s.string_index}/MPPT{s.mppt_index}: {s.modules_in_series} mód."
        for s in (eng.strings or [])
    )
    art_review = getattr(dossier, "art_review", None) or {}
    art_state = str(art_review.get("state") or "ausente")

    sections = [
        {
            "id": "identificacao",
            "titulo": "1. Identificação da UC e Titular",
            "campos": [
                {"id": "uc_number", "rotulo": "Unidade Consumidora (UC)", "valor": source.uc_number or ""},
                {"id": "client_name", "rotulo": "Nome / Razão Social do titular", "valor": source.client_name or ""},
                {"id": "client_document", "rotulo": "CPF / CNPJ do titular", "valor": source.client_document or ""},
                {"id": "consumer_class", "rotulo": "Classe / Subgrupo", "valor": " · ".join(x for x in (source.consumer_class, source.subgroup) if x)},
                {"id": "installation_address", "rotulo": "Endereço da instalação", "valor": source.installation_address or ""},
                {"id": "contact_email", "rotulo": "E-mail", "valor": source.contacts.email or ""},
                {"id": "contact_phone", "rotulo": "Telefone", "valor": source.contacts.phone or source.contacts.mobile or ""},
            ],
        },
        {
            "id": "solicitante",
            "titulo": "2. Solicitante e Representação",
            "campos": [
                {"id": "applicant_is_holder", "rotulo": "Solicitante é o titular", "valor": "Sim" if is_holder else "Não (anexar procuração)"},
                {"id": "applicant_name", "rotulo": "Nome do solicitante", "valor": source.applicant.name or source.client_name or ""},
                {"id": "applicant_email", "rotulo": "E-mail do solicitante", "valor": source.applicant.email or source.contacts.email or ""},
            ],
        },
        {
            "id": "coordenadas",
            "titulo": "3. Coordenadas SIRGAS 2000",
            "campos": [
                {"id": "lat_lon", "rotulo": "Decimal (lat, lon)", "valor": f"{dossier.latitude}, {dossier.longitude}".strip(", ") if dossier.latitude and dossier.longitude else ""},
                {"id": "gms", "rotulo": "GMS (graus, minutos, segundos)", "valor": f"{gms.get('latitude', '')} / {gms.get('longitude', '')}".strip(" / ") if gms else ""},
                {"id": "utm", "rotulo": "UTM", "valor": f"Fuso {utm['fuso']}S E {utm['easting']:.2f} N {utm['northing']:.2f}" if utm else ""},
            ],
        },
        {
            "id": "padrao_entrada",
            "titulo": "4. Padrão de Entrada e Conexão",
            "campos": [
                {"id": "connection_type", "rotulo": "Tipo de ligação", "valor": source.connection_type or ""},
                {"id": "grid_voltage", "rotulo": "Tensão FN / FF (V)", "valor": dossier.grid_voltage or ""},
                {"id": "entrance_breaker_a", "rotulo": "Disjuntor geral (A)", "valor": f"{ac.entrance_breaker_a}" if ac.entrance_breaker_a else ""},
                {"id": "available_power_kw", "rotulo": "Potência disponibilizada (kW)", "valor": _fmt_num(ac.available_power_kw)},
                {"id": "neo_categoria", "rotulo": "Categoria Tabela 3 (DIS-NOR-030)", "valor": str(values.get("neo_categoria") or "")},
            ],
        },
        {
            "id": "sistema_fv",
            "titulo": "5. Sistema FV, Equipamentos e Diagrama",
            "campos": [
                {"id": "system_power_kwp", "rotulo": "Potência CC dos módulos (kWp)", "valor": _fmt_num(eng.system_power_kwp)},
                {"id": "modules", "rotulo": "Módulos", "valor": f"{eq.module_count} × {eq.module_model}".strip(" ×")},
                {"id": "inverter", "rotulo": "Inversor", "valor": eq.inverter_model or ""},
                {"id": "inverter_power_kw", "rotulo": "Potência CA nominal (kW)", "valor": _fmt_num(eng.inverter_power_kw)},
                {"id": "inverter_phases", "rotulo": "Fases do inversor", "valor": dossier.inverter_phases or ""},
                {"id": "ac_breaker", "rotulo": "Proteção CA", "valor": ac.ac_breaker_spec or ""},
                {"id": "dc_spd", "rotulo": "Proteção CC", "valor": dc.dc_spd_spec or ""},
                {"id": "cables", "rotulo": "Cabos CC / CA", "valor": f"CC {_fmt_num(dc.dc_cable_section_mm2, 1)} mm² ({_fmt_num(dc.dc_cable_distance_m, 1)} m) · CA {_fmt_num(ac.ac_cable_section_mm2, 1)} mm² ({_fmt_num(ac.ac_cable_distance_m, 1)} m)"},
                {"id": "strings", "rotulo": "Arranjo / Strings", "valor": strings_summary},
                {"id": "diagrama_ordem", "rotulo": "Diagrama / ordem medidor × DJ", "valor": diagram_status},
            ],
        },
        {
            "id": "compensacao",
            "titulo": "6. Compensação de Créditos",
            "campos": [
                {"id": "modality", "rotulo": "Modalidade", "valor": "Autoconsumo remoto (100% beneficiárias)" if cfg.get("remote_self_consumption") else "Autoconsumo local"},
                {"id": "beneficiaries_count", "rotulo": "Beneficiárias", "valor": str(len(beneficiarias))},
                {"id": "total_ucs", "rotulo": "Total no portal (incl. geradora)", "valor": str(1 + len(beneficiarias))},
            ],
        },
        {
            "id": "rt_art",
            "titulo": "7. Responsável Técnico e ART/TRT",
            "campos": [
                {"id": "engineer_name", "rotulo": "Responsável técnico", "valor": getattr(profile, "engineer_name", "") or ""},
                {"id": "registration_number", "rotulo": "Registro CREA/CFT", "valor": getattr(profile, "registration_number", "") or ""},
                {"id": "art_protocol", "rotulo": "Número / protocolo ART/TRT", "valor": str((project.art_config or {}).get("protocol_number") or "")},
                {"id": "art_state", "rotulo": "Situação da ART/TRT", "valor": art_state},
                {"id": "neo_art_kw", "rotulo": "Potência declarada na ART/TRT (kW)", "valor": _fmt_num(values.get("neo_art_kw"))},
            ],
        },
    ]

    is_pj = len(digits(source.client_document)) == 14
    uploads = state.get("uploads") or {}
    neo_photos = cfg.get("neo_photos") or {}
    checklist_specs = [
        *[(k, v, True) for k, v in UPLOADS.items() if k != "neo_contrato" or is_pj],
        ("identificacao_titular", "Documento de identificação do titular", True),
        ("procuracao_assinada", "Procuração assinada pelo titular", not is_holder),
        ("art_assinada", "ART/TRT emitida no conselho", True),
        ("entrance_photo", "Foto do padrão de entrada", True),
        ("breaker_photo", "Foto do disjuntor geral", True),
    ]
    checklist_anexos = []
    for kind, label, applicable in checklist_specs:
        is_photo = kind.endswith("_photo")
        entry = (neo_photos.get(kind) if is_photo else uploads.get(kind)) or {}
        key = str(entry.get("storage_key") or "")
        ready = bool(applicable and key and owns_key(project, kind, key) and entry.get("sha256"))
        checklist_anexos.append({
            "doc_kind": kind,
            "rotulo": label,
            "aplicavel": applicable,
            "status": "nao_aplicavel" if not applicable else ("pronto" if ready else "pendente"),
            "safe_filename": safe_archive_path(kind, key) if ready else None,
            "sha256_short": str(entry.get("sha256") or "")[:12] if ready else None,
        })

    return {
        "distribuidora": ELEKTRO,
        "portal_url": PROFILES[ELEKTRO].portal,
        "aviso": (
            "Preenchimento assistido em nova aba. O AutoSolar não incorpora o Portal GD em iframe, "
            "não captura credenciais e não envia protocolos automaticamente."
        ),
        "sections": sections,
        "beneficiarias": beneficiarias,
        "lembretes_portal": list(_PORTAL_REMINDERS),
        "checklist_anexos": checklist_anexos,
        "acompanhamento": {
            "etapa": values.get("neo_etapa") or "Coleta",
            "protocolo": values.get("neo_protocolo") or "",
            "devolutiva": values.get("neo_devolutiva") or "",
            "correcao": values.get("neo_correcao") or "",
            "eventos": [
                {
                    "id": ev.get("id") or f"ev-{idx}",
                    "etapa": ev.get("neo_etapa") or "",
                    "protocolo": ev.get("neo_protocolo") or "",
                    "at": ev.get("at") or "",
                }
                for idx, ev in enumerate(state.get("neo_events") or [])
                if isinstance(ev, dict)
            ],
        },
    }
