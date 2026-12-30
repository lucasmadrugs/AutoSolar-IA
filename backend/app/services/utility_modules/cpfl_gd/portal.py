"""Espelho assistido do Portal Projetos Particulares CPFL (Serviço 60 BT) — somente campos comprovados."""
from __future__ import annotations

import re
from typing import Any

from app.services.canonical_source import read_canonical_source
from . import FILES, installed_power_kw
from .categories import (
    CATEGORIES,
    check_anexo_h,
    infer_category_from_entry,
    resolve_inverter_connection_kind,
    total_inverters_nominal_kw,
)
from .profiles import G2_CURRENCY_WARNING, PROFILES, is_sp_automatic
from .validation import _cpfl_extra_fields, _guided_state


def _digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))


def _fmt_num(value: Any, decimals: int = 2) -> str:
    if value in (None, ""):
        return ""
    try:
        return f"{float(value):.{decimals}f}".replace(".", ",")
    except (TypeError, ValueError):
        return str(value)


def build_cpfl_portal_sheet(
    project: Any,
    profile: Any,
    dossier: Any,
    eng: Any,
    coords_bundle: dict[str, Any],
    extra_fields: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Retorna o espelho estruturado do Serviço 60 para CPFL SP (None para RGE Sul em estudo)."""
    code = str(getattr(dossier, "sigla_distribuidora", "") or "")
    if not is_sp_automatic(code):
        return None
    dist = PROFILES[code]
    source = read_canonical_source(project)
    cfg = getattr(project, "homologation_config", None) or {}
    state = _guided_state(project)
    extra = _cpfl_extra_fields(project, extra_fields)
    uploads = state.get("uploads") or {}
    from app.services.canonical_source import resolve_applicant_is_holder

    is_holder = resolve_applicant_is_holder(project, state, cfg)
    is_pj = len(_digits(source.client_document)) == 14
    is_alteration = bool(state.get("credit_change_requested", False))

    p_inst = installed_power_kw(project)
    inv_kw = total_inverters_nominal_kw(project)
    eq, dc, ac = eng.equipment, eng.dc_circuit, eng.ac_circuit
    gms = coords_bundle.get("gms") or {}
    utm = coords_bundle.get("utm") or {}
    cat_code = str(extra.get("cpfl_categoria_ged13") or "").strip().upper()
    cat = CATEGORIES.get(cat_code) or infer_category_from_entry(
        source.connection_type,
        getattr(dossier, "grid_voltage", None),
        ac.entrance_breaker_a,
    )
    inv_kind = resolve_inverter_connection_kind(
        source.connection_type,
        getattr(dossier, "inverter_phases", None),
        (getattr(project, "sizing_details", None) or {}).get("inverter_phase"),
    )
    anexo_h = check_anexo_h(cat.code if cat else None, inv_kind, inv_kw)
    raw_allocs = list(cfg.get("credit_allocations") or [])
    beneficiarias = [
        {
            "uc_number": str(row.get("uc_number") or ""),
            "holder_name": str(row.get("holder_name") or ""),
            "percentage": float(row.get("percentage") or 0.0),
        }
        for row in raw_allocs
        if isinstance(row, dict)
    ]

    strings_summary = "; ".join(
        f"S{s.string_index}/MPPT{s.mppt_index}: {s.modules_in_series} mód."
        for s in (eng.strings or [])
    )
    art_state = str((getattr(dossier, "art_review", None) or {}).get("state") or "ausente")

    sections = [
        {
            "id": "identificacao",
            "titulo": "1. Dados do titular e da UC (Anexo E / Serviço 60)",
            "campos": [
                {"id": "uc_number", "rotulo": "Número da Instalação / UC", "valor": source.uc_number or ""},
                {"id": "client_name", "rotulo": "Nome / Razão Social do titular", "valor": source.client_name or ""},
                {"id": "client_document", "rotulo": "CPF / CNPJ do titular", "valor": source.client_document or ""},
                {"id": "consumer_class", "rotulo": "Classe / Subgrupo", "valor": " · ".join(x for x in (source.consumer_class, source.subgroup) if x)},
                {"id": "installation_address", "rotulo": "Endereço da instalação", "valor": source.installation_address or ""},
                {"id": "contact_phone", "rotulo": "Telefone", "valor": source.contacts.phone or source.contacts.mobile or ""},
                {"id": "contact_email", "rotulo": "E-mail", "valor": source.contacts.email or ""},
                {"id": "applicant_is_holder", "rotulo": "Solicitante é o titular", "valor": "Sim" if is_holder else "Não (anexar procuração)"},
            ],
        },
        {
            "id": "coordenadas",
            "titulo": "2. Localização SIRGAS 2000 (Anexo F 1.7 / 1.8)",
            "campos": [
                {"id": "lat_lon", "rotulo": "Decimal (lat, lon)", "valor": f"{dossier.latitude}, {dossier.longitude}".strip(", ") if dossier.latitude and dossier.longitude else ""},
                {"id": "gms", "rotulo": "GMS", "valor": f"{gms.get('latitude', '')} / {gms.get('longitude', '')}".strip(" / ") if gms else ""},
                {"id": "utm", "rotulo": "UTM", "valor": f"Fuso {utm['fuso']}S · E {utm['easting']:.2f} · N {utm['northing']:.2f}" if utm else ""},
            ],
        },
        {
            "id": "padrao_entrada",
            "titulo": "3. Padrão de entrada, GED 13 e Anexo H",
            "campos": [
                {"id": "connection_type", "rotulo": "Ligação", "valor": source.connection_type or ""},
                {"id": "grid_voltage", "rotulo": "Tensão secundária (V)", "valor": dossier.grid_voltage or ""},
                {"id": "entrance_breaker_a", "rotulo": "Disjuntor geral (A)", "valor": f"{ac.entrance_breaker_a} A" if ac.entrance_breaker_a else ""},
                {"id": "cpfl_categoria_ged13", "rotulo": "Categoria GED 13", "valor": cat.code if cat else ""},
                {"id": "tipo_medicao", "rotulo": "Tipo de medição", "valor": cat.metering_label if cat else ""},
                {"id": "ramal_ged13", "rotulo": "Ramal / Caixa (ref. GED 13)", "valor": f"Cu {cat.cable_cu_mm2} / Al {cat.cable_al_mm2} mm² · {cat.box_spec}" if cat else ""},
                {"id": "anexo_h_limite", "rotulo": "Limite Anexo H (soma inversores)", "valor": (
                    f"{_fmt_num(anexo_h['total_inv_kw'])} kW / {_fmt_num(anexo_h['limit_kw'], 0)} kW ({inv_kind}) — {'OK' if anexo_h['ok'] else 'EXCEDE'}"
                    if anexo_h.get("limit_kw") is not None
                    else (anexo_h.get("error") or "Pendente categoria/fases")
                )},
            ],
        },
        {
            "id": "geracao_anexo_f",
            "titulo": "4. Dados complementares de geração (equivalente ao Anexo F no Serviço 60)",
            "campos": [
                {"id": "installed_power_kw", "rotulo": "Potência instalada = min(módulos, inversor)", "valor": f"{_fmt_num(p_inst)} kW"},
                {"id": "system_power_kwp", "rotulo": "Soma dos módulos (kWp)", "valor": f"{_fmt_num(eng.system_power_kwp)} kWp"},
                {"id": "modules", "rotulo": "Módulos", "valor": f"{eq.module_count} × {eq.module_model}".strip(" ×")},
                {"id": "inverter", "rotulo": "Inversor", "valor": f"{eq.inverter_model} ({_fmt_num(inv_kw)} kW CA)"},
                {"id": "inverter_phases", "rotulo": "Fases do inversor", "valor": f"{dossier.inverter_phases or ''} ({inv_kind or 'pendente'})"},
                {"id": "ac_breaker", "rotulo": "Proteção FV CA", "valor": ac.ac_breaker_spec or ""},
                {"id": "dc_spd", "rotulo": "Proteção CC", "valor": dc.dc_spd_spec or ""},
                {"id": "cables", "rotulo": "Cabos CC / CA", "valor": f"CC {_fmt_num(dc.dc_cable_section_mm2, 1)} mm² · CA {_fmt_num(ac.ac_cable_section_mm2, 1)} mm²"},
                {"id": "strings", "rotulo": "Strings / MPPT", "valor": strings_summary},
                {"id": "dispensa_73a", "rotulo": "Dispensa inversão de fluxo (4.5.3 / art. 73-A)", "valor": "Sim (≤ 7,5 kW local)" if (extra.get("cpfl_dispensa_inversao_fluxo") and not beneficiarias and p_inst <= 7.5 + 1e-6) else "Não"},
            ],
        },
        {
            "id": "rt_art",
            "titulo": "5. Responsável Técnico e ART/TRT",
            "campos": [
                {"id": "engineer_name", "rotulo": "Responsável Técnico", "valor": getattr(profile, "engineer_name", "") or ""},
                {"id": "registration_number", "rotulo": "Registro CREA/CFT", "valor": getattr(profile, "registration_number", "") or ""},
                {"id": "art_protocol", "rotulo": "Número ART/TRT", "valor": str((getattr(project, "art_config", None) or {}).get("protocol_number") or "")},
                {"id": "art_state", "rotulo": "Situação ART/TRT", "valor": art_state},
            ],
        },
    ]

    def _upload_status(kind: str, applicable: bool = True) -> str:
        if not applicable:
            return "nao_aplicavel"
        return "pronto" if (uploads.get(kind) or {}).get("file_url") else "pendente"

    need_nbr_10kw = max(p_inst, inv_kw) > 10.0
    checklist_anexos = [
        {"doc_kind": "cpfl_anexo_e", "rotulo": "Anexo E oficial (GED 15303)", "aplicavel": True, "status": "pronto", "nota": "Formulário único Res. ANEEL 3.354 gerado da fonte única."},
        {"doc_kind": "cpfl_anexo_f", "rotulo": "Anexo F oficial (GED 15303)", "aplicavel": True, "status": "pronto", "nota": "Substitui o memorial genérico. No Serviço 60, dispensado quando digitado em tela (GED 15303 §6.8.3)."},
        {"doc_kind": "cpfl_anexo_g1", "rotulo": "Anexo G.1 oficial — Beneficiárias SCEE (GED 15303)", "aplicavel": bool(beneficiarias and not is_alteration), "status": "pronto" if (beneficiarias and not is_alteration) else "nao_aplicavel", "nota": "Exclusivo para conexão inicial com beneficiárias." if beneficiarias else "Não aplicável sem beneficiárias."},
        {"doc_kind": "cpfl_anexo_g2", "rotulo": "Anexo G.2 oficial — Alteração de beneficiárias (GED 15303)", "aplicavel": bool(beneficiarias and is_alteration), "status": "pronto" if (beneficiarias and is_alteration) else "nao_aplicavel", "nota": f"{G2_CURRENCY_WARNING} Enviar para {dist.g2_email}." if (beneficiarias and is_alteration) else "Somente para alteração posterior."},
        {"doc_kind": "art_assinada", "rotulo": "ART/TRT assinada e quitada", "aplicavel": True, "status": "pronto" if art_state == "conferida" else "pendente", "nota": f"Situação atual: {art_state}. Potência idêntica ao Anexo E/F."},
        {"doc_kind": "cpfl_certidao_rt", "rotulo": "Certidão de Registro Profissional e Anotações (CREA/CFT)", "aplicavel": True, "status": _upload_status("cpfl_certidao_rt"), "nota": "GED 15303 v13.0 p. 10."},
        {"doc_kind": "identificacao_titular", "rotulo": "Identificação do titular (RG/CNH PF ou rep. legal PJ)", "aplicavel": True, "status": _upload_status("identificacao_titular"), "nota": "Cartilha GD CPFL Out/2024 pp. 12 e 15."},
        {"doc_kind": "cpfl_contrato_social_pj", "rotulo": "Contrato / Estatuto Social + ata (PJ)", "aplicavel": is_pj, "status": _upload_status("cpfl_contrato_social_pj", is_pj), "nota": "Obrigatório quando titular for CNPJ."},
        {"doc_kind": "procuracao_assinada", "rotulo": "Procuração Pública ou Particular", "aplicavel": not is_holder, "status": _upload_status("procuracao_assinada", not is_holder), "nota": "Somente quando solicitante ≠ titular."},
        {"doc_kind": "cpfl_certificado_inversor", "rotulo": "Certificados NBR 16149 / 16150 / IEC 62116 (> 10 kW)", "aplicavel": need_nbr_10kw, "status": "pronto" if (not need_nbr_10kw or extra.get("cpfl_certificados_nbr_10kw") or (uploads.get("cpfl_certificado_inversor") or {}).get("file_url")) else "pendente", "nota": "Exigido acima de 10 kW (Cartilha Out/2024 pp. 27–28)." if need_nbr_10kw else "Não exigido ≤ 10 kW (registro INMETRO ativo basta)."},
    ]

    return {
        "distribuidora": code,
        "distribuidora_nome": dist.name,
        "portal_url": dist.portal_url,
        "g2_email": dist.g2_email,
        "aviso": (
            "Preenchimento assistido em nova aba pelo Responsável Técnico cadastrado no Portal Projetos Particulares "
            "(Serviço 60 BT). Sem iframe, sem captura de credenciais e sem envio automático. "
            "No Serviço 60, a guia 'Dados complementares de geração' substitui o upload do Anexo F (GED 15303 v13.0 §6.8.3)."
        ),
        "g2_vigencia_alerta": G2_CURRENCY_WARNING if (beneficiarias and is_alteration) else None,
        "sections": sections,
        "beneficiarias": beneficiarias,
        "anexo_h": anexo_h,
        "checklist_anexos": checklist_anexos,
        "is_alteration": is_alteration,
        "pendencias_externas_servico60": [
            "Prints autenticados do Serviço 60 não fornecidos neste despacho: rótulos exatos de dropdowns internos do portal não foram inventados.",
            "Ordem exata de navegação entre abas e campos opcionais condicionais do portal autenticado aguardam captura real.",
            "Conferência de assinatura digital (certificado de validade) e validação de 1 projeto CPFL real aprovado continuam pendentes antes de liberar 'apto para protocolo'.",
        ],
    }
