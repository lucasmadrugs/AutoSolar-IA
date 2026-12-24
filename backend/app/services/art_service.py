from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from weasyprint import HTML

from app.api.v1.profile import _is_profile_complete
from app.services.utility_modules import module_for
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.art import (
    ArtClientSite,
    ArtConfigInput,
    ArtDocumentType,
    ArtDraftResponse,
    ArtResponsibleParty,
    ArtServicePresetInfo,
    ArtServicePresetKey,
    ArtTechnicalQuantification,
    ArtVoltageOption,
)
from app.services.bom_documents import scope
from app.services.financial_engine import detect_solar_location
from app.services.pdf_service import _fmt_brl, _fmt_num, _load_upload_as_data_uri

# Coordenadas geográficas de referência (WGS-84) para preenchimento inicial editável
CITY_COORDINATES: dict[str, tuple[str, str]] = {
    "Campinas - SP": ("-22.9056", "-47.0608"),
    "São Paulo - SP": ("-23.5505", "-46.6333"),
    "Ribeirão Preto - SP": ("-21.1704", "-47.8103"),
    "Sorocaba - SP": ("-23.5015", "-47.4526"),
    "Belo Horizonte - MG": ("-19.9167", "-43.9345"),
    "Uberlândia - MG": ("-18.9186", "-48.2772"),
    "Rio de Janeiro - RJ": ("-22.9068", "-43.1729"),
    "Curitiba - PR": ("-25.4284", "-49.2733"),
    "Londrina - PR": ("-23.3045", "-51.1696"),
    "Florianópolis - SC": ("-27.5954", "-48.5480"),
    "Porto Alegre - RS": ("-30.0346", "-51.2177"),
    "Salvador - BA": ("-12.9714", "-38.5014"),
    "Recife - PE": ("-8.0476", "-34.8770"),
    "Fortaleza - CE": ("-3.7172", "-38.5433"),
    "Natal - RN": ("-5.7945", "-35.2110"),
    "Goiânia - GO": ("-16.6869", "-49.2648"),
    "Brasília - DF": ("-15.7975", "-47.8919"),
    "Cuiabá - MT": ("-15.6014", "-56.0979"),
    "Campo Grande - MS": ("-20.4697", "-54.6201"),
    "Vitória - ES": ("-20.3155", "-40.3128"),
    "Belém - PA": ("-1.4558", "-48.4902"),
    "Manaus - AM": ("-3.1190", "-60.0217"),
}

STATE_COORDINATES: dict[str, tuple[str, str]] = {
    "AC": ("-9.9754", "-67.8249"),
    "AL": ("-9.6498", "-35.7089"),
    "AP": ("0.0356", "-51.0705"),
    "AM": ("-3.1190", "-60.0217"),
    "BA": ("-12.9714", "-38.5014"),
    "CE": ("-3.7172", "-38.5433"),
    "DF": ("-15.7975", "-47.8919"),
    "ES": ("-20.3155", "-40.3128"),
    "GO": ("-16.6869", "-49.2648"),
    "MA": ("-2.5307", "-44.3068"),
    "MT": ("-15.6014", "-56.0979"),
    "MS": ("-20.4697", "-54.6201"),
    "MG": ("-19.9167", "-43.9345"),
    "PA": ("-1.4558", "-48.4902"),
    "PB": ("-7.1195", "-34.8450"),
    "PR": ("-25.4284", "-49.2733"),
    "PE": ("-8.0476", "-34.8770"),
    "PI": ("-5.0920", "-42.8038"),
    "RJ": ("-22.9068", "-43.1729"),
    "RN": ("-5.7945", "-35.2110"),
    "RS": ("-30.0346", "-51.2177"),
    "RO": ("-8.7612", "-63.9004"),
    "RR": ("2.8235", "-60.6758"),
    "SC": ("-27.5954", "-48.5480"),
    "SP": ("-23.5505", "-46.6333"),
    "SE": ("-10.9472", "-37.0731"),
    "TO": ("-10.1840", "-48.3336"),
}

ART_SERVICE_PRESETS: dict[ArtServicePresetKey, ArtServicePresetInfo] = {
    "projeto_execucao": ArtServicePresetInfo(
        key="projeto_execucao",
        short_label="Projeto e Execução (Completo)",
        full_title=(
            "Elaboração de Projeto e Execução de Sistema de Microgeração Fotovoltaica "
            "Conectada à Rede (On-Grid)"
        ),
        activities=[
            "Elaboração de Projeto Elétrico de Sistema de Microgeração Fotovoltaica (On-Grid)",
            "Execução de Instalação Eletromecânica e Comissionamento de Microgeração Fotovoltaica",
        ],
        tos_reference="CONFEA TOS 3.1.2 / 3.2.1 — Geração de Energia Elétrica a partir de Fonte Solar Fotovoltaica",
    ),
    "somente_projeto": ArtServicePresetInfo(
        key="somente_projeto",
        short_label="Somente Projeto & Homologação",
        full_title=(
            "Elaboração de Projeto Elétrico e Solicitação de Acesso de Sistema de Microgeração "
            "Fotovoltaica Conectada à Rede (On-Grid)"
        ),
        activities=[
            "Elaboração de Projeto Elétrico, Memorial Descritivo e Diagrama Unifilar de Microgeração Fotovoltaica",
        ],
        tos_reference="CONFEA TOS 3.1.2 — Projeto de Sistema de Geração de Energia Solar Fotovoltaica",
    ),
    "somente_execucao": ArtServicePresetInfo(
        key="somente_execucao",
        short_label="Somente Execução / Instalação",
        full_title=(
            "Execução de Instalação, Proteção Elétrica e Comissionamento de Sistema de Microgeração "
            "Fotovoltaica Conectada à Rede (On-Grid)"
        ),
        activities=[
            "Execução de Instalação Elétrica e Montagem de Sistema de Microgeração Fotovoltaica (On-Grid)",
        ],
        tos_reference="CONFEA TOS 3.2.1 — Execução de Sistema de Geração de Energia Solar Fotovoltaica",
    ),
    "projeto_execucao_laudo": ArtServicePresetInfo(
        key="projeto_execucao_laudo",
        short_label="Projeto, Execução e Laudo/Vistoria",
        full_title=(
            "Elaboração de Projeto, Execução e Vistoria/Laudo Técnico de Sistema de Microgeração "
            "Fotovoltaica Conectada à Rede (On-Grid)"
        ),
        activities=[
            "Elaboração de Projeto Elétrico de Microgeração Fotovoltaica (On-Grid)",
            "Execução de Instalação e Comissionamento de Microgeração Fotovoltaica",
            "Vistoria, Inspeção Elétrica e Emissão de Laudo Técnico de Comissionamento (NBR 16274)",
        ],
        tos_reference="CONFEA TOS 3.1.2 / 3.2.1 / 3.4.3 — Projeto, Execução e Laudo Fotovoltaico",
    ),
}


def _esc(value: str | None) -> str:
    return html.escape(value or "")


def _detect_document_and_council(
    profile: TechnicalProfile | None,
    detected_state: str,
) -> tuple[ArtDocumentType, str]:
    reg = (profile.registration_number if profile else "").upper()
    title = (profile.professional_title if profile else "").lower()

    if "CFT" in reg or "técnico" in title or "eletrotécnic" in title:
        return "TRT", "CFT / CRT"

    uf_match = re.search(r"CREA[-\s/]*([A-Z]{2})", reg)
    uf = uf_match.group(1) if uf_match else detected_state
    return "ART", f"CREA-{uf}"


def _detect_default_voltage(project: Project) -> ArtVoltageOption:
    sizing = project.sizing_details or {}
    nominal_v = int(sizing.get("nominal_voltage_v") or 220)
    if nominal_v >= 380:
        return "220V/380V"
    return "127V/220V"


def _detect_default_contract_value(project: Project) -> float:
    if bom := (project.sizing_details or {}).get("bom"):
        return bom["totals"]["final"]
    proposal_cfg = project.proposal_config or {}
    if isinstance(proposal_cfg.get("final_price_brl"), (int, float)) and proposal_cfg["final_price_brl"] > 0:
        return round(float(proposal_cfg["final_price_brl"]), 2)
    sizing = project.sizing_details or {}
    if isinstance(sizing.get("estimated_capex_brl"), (int, float)) and sizing["estimated_capex_brl"] > 0:
        return round(float(sizing["estimated_capex_brl"]), 2)
    return round(project.system_power_kwp * 3000.0, 2)


def _build_default_observations(
    project: Project,
    preset: ArtServicePresetInfo,
    voltage_level: ArtVoltageOption,
) -> str:
    sizing = project.sizing_details or {}
    module_model = str(sizing.get("module_model") or f"Módulo Fotovoltaico {project.module_power_wp} Wp")
    breaker_spec = str(sizing.get("breaker_specification") or f"Disjuntor DIN {project.breaker_rating_a}A Curva C")
    ac_cable = str(sizing.get("ac_cable_specification") or f"Cabo Cobre {project.ac_cable_section_mm2:g} mm²")
    dc_cable = str(sizing.get("dc_cable_specification") or f"Cabo Solar {project.dc_cable_section_mm2:g} mm²")
    dps_spec = str(sizing.get("dps_specification") or "DPS Classe II CA/CC")

    connection = f"baixa tensão ({voltage_level} — padrão {project.connection_type})"
    if ((sizing.get("bom") or {}).get("values") or {}).get("entrance") == "Cabine MT · Grupo A":
        connection = "média tensão (cabine MT, Grupo A)"
    return (
        f"{preset.full_title}, conectado em {connection} "
        f"junto à concessionária {project.utility_company}. "
        f"Arranjo composto por {project.module_count} módulos fotovoltaicos ({module_model}), "
        f"totalizando potência instalada de {_fmt_num(project.system_power_kwp, 2)} kWp (CC), "
        f"acoplado a {sizing.get('inverter_quantity',1)} inversor(es) {sizing.get('inverter_model') or project.inverter_model} de potência nominal {_fmt_num(project.inverter_power_kw, 2)} kW (CA). "
        f"Proteções e cabeamento dimensionados conforme ABNT NBR 5410, ABNT NBR 16690, ABNT NBR 16612, "
        f"PRODIST Módulo 3, REN ANEEL nº 1000/2021 e Lei nº 14.300/2022: "
        f"{breaker_spec}; {dps_spec}; {ac_cable}; {dc_cable}."
    )


def refresh_art_defaults(project: Project) -> None:
    """Só atualiza os campos que conferem com a versão automática antes da troca de kit."""
    if not project.art_config:
        return
    config = dict(project.art_config)
    preset = ART_SERVICE_PRESETS.get(config.get("service_preset") or "projeto_execucao")
    voltage = config.get("voltage_level") or _detect_default_voltage(project)
    obs = (config.get("technical_observations") or "").split("\n[BOM]")[0].strip()
    if preset and obs == _build_default_observations(project, preset, voltage):
        config.pop("technical_observations", None)
    if config.get("contract_value_brl") == _detect_default_contract_value(project):
        config.pop("contract_value_brl", None)
    project.art_config = config


def _format_iso_to_br(iso_date: str) -> str:
    try:
        dt = datetime.strptime(iso_date, "%Y-%m-%d")
        return dt.strftime("%d/%m/%Y")
    except Exception:
        return iso_date


def build_art_draft(
    project: Project,
    profile: TechnicalProfile | None,
    config_override: ArtConfigInput | None = None,
) -> ArtDraftResponse:
    """Constrói o espelho/rascunho completo da ART/TRT combinando Perfil Técnico + Projeto."""
    saved_cfg = project.art_config or {}
    merged: dict[str, Any] = {**saved_cfg}
    if config_override is not None:
        merged.update(config_override.model_dump(exclude_unset=True))

    module = module_for(project.utility_company)
    if module and getattr(module, "FORCES_ICP_ART", False):
        merged["signature_mode"] = "icp_brasil"
    cfg = ArtConfigInput(**merged)

    detected_location, detected_state, _, _ = detect_solar_location(
        project.installation_address, project.utility_company
    )

    default_doc_type, default_council = _detect_document_and_council(profile, detected_state)
    doc_type: ArtDocumentType = cfg.document_type or default_doc_type
    council_name = (cfg.council_name.strip() if cfg.council_name and cfg.council_name.strip() else default_council)
    doc_full_name = (
        "Anotação de Responsabilidade Técnica (ART)"
        if doc_type == "ART"
        else "Termo de Responsabilidade Técnica (TRT)"
    )

    from app.services.engineering_engine import compute_engineering_result

    eng = compute_engineering_result(project)
    preset = ART_SERVICE_PRESETS[cfg.service_preset]
    voltage_level: ArtVoltageOption = cfg.voltage_level or _detect_default_voltage(project)
    if cfg.contract_value_brl is not None:
        contract_value = round(cfg.contract_value_brl, 2)
    elif eng.commercial.contract_value_brl is not None:
        contract_value = round(eng.commercial.contract_value_brl, 2)
    elif module:
        contract_value = 0.0
    else:
        contract_value = _detect_default_contract_value(project)

    now = datetime.now(timezone.utc)
    start_date = cfg.start_date or now.strftime("%Y-%m-%d")
    expected_end_date = cfg.expected_end_date or (now + timedelta(days=30)).strftime("%Y-%m-%d")

    # Coordenadas geográficas (manuais ou estimadas pela cidade/UF)
    if cfg.latitude and cfg.longitude and cfg.latitude.strip() and cfg.longitude.strip():
        lat = cfg.latitude.strip()
        lng = cfg.longitude.strip()
        coord_source = "manual"
    else:
        lat, lng = CITY_COORDINATES.get(
            detected_location,
            STATE_COORDINATES.get(detected_state, ("-23.5505", "-46.6333")),
        )
        coord_source = "estimada_cidade"

    # Versões anteriores salvaram o centro da cidade como se fosse um levantamento.
    # Não promover essa estimativa a coordenadas de projeto ao reabrir o formulário.
    if (
        module
        and getattr(module, "REQUIRES_MANUAL_COORDS_IN_ART", False)
        and (
            coord_source != "manual"
            or (lat, lng) in CITY_COORDINATES.values()
            or (lat, lng) in STATE_COORDINATES.values()
        )
    ):
        lat = lng = ""
        coord_source = "estimada_cidade"

    from app.services.location import confirmed
    site_point = confirmed(project)
    if site_point:
        lat, lng = f"{site_point['lat']:.8f}", f"{site_point['lon']:.8f}"
        coord_source = "confirmada"
    elif coord_source == "manual":
        def same_pair(pair):
            try:
                return float(lat.replace(",", ".")) == float(pair[0]) and float(lng.replace(",", ".")) == float(pair[1])
            except ValueError:
                return False
        if any(same_pair(pair) for pair in [*CITY_COORDINATES.values(), *STATE_COORDINATES.values()]):
            coord_source = "estimada_cidade"
            if module:
                lat = lng = ""
    official_lat, official_lon = (lat, lng) if site_point else ("", "")

    # Observações técnicas normativas (regenera se não houver override customizado ou se mudou preset sem texto custom)
    default_obs = _build_default_observations(project, preset, voltage_level)
    technical_observations = (
        cfg.technical_observations.strip()
        if cfg.technical_observations and cfg.technical_observations.strip()
        else default_obs
    )

    sizing = project.sizing_details or {}
    if bom := sizing.get("bom"):
        base_obs = technical_observations.split("\n[BOM]")[0]
        technical_observations = f"{base_obs}\n[BOM] {project.system_power_kwp:g} kWp · {project.inverter_power_kw:g} kW CA · {scope(bom['values'])}"
    module_model = str(sizing.get("module_model") or f"Módulo Monocristalino {project.module_power_wp} Wp")
    breaker_spec = str(sizing.get("breaker_specification") or f"Disjuntor DIN {project.breaker_rating_a}A Curva C")
    ac_cable = str(sizing.get("ac_cable_specification") or f"Cabo Cobre {project.ac_cable_section_mm2:g} mm²")
    dc_cable = str(sizing.get("dc_cable_specification") or f"Cabo Solar {project.dc_cable_section_mm2:g} mm² 1,8 kV")

    responsible = ArtResponsibleParty(
        engineer_name=(profile.engineer_name if profile and profile.engineer_name else ""),
        professional_title=(
            profile.professional_title if profile and profile.professional_title else "Engenheiro Eletricista"
        ),
        registration_number=(profile.registration_number if profile and profile.registration_number else ""),
        rnp=(profile.rnp if profile and profile.rnp else ""),
        company_name=(profile.company_name if profile and profile.company_name else ""),
        company_cnpj=(profile.cnpj if profile and profile.cnpj else ""),
        company_phone=(profile.phone if profile and profile.phone else ""),
        company_address=(profile.address if profile and profile.address else ""),
        has_logo=bool(profile and profile.logo_url),
        has_signature=bool(profile and profile.signature_url),
        signature_url=(profile.signature_url if profile else None),
        profile_complete=_is_profile_complete(profile),
    )

    client_site = ArtClientSite(
        client_name=project.client_name or "Não informado",
        client_document=project.client_document or "",
        installation_address=project.installation_address or "",
        detected_location=detected_location,
        detected_state=detected_state,
        utility_company=project.utility_company or "Distribuidora pendente",
        latitude=lat,
        longitude=lng,
        coordinates_source=coord_source,  # type: ignore[arg-type]
    )

    quantification = ArtTechnicalQuantification(
        service_preset=preset.key,
        service_title=preset.full_title,
        activities=preset.activities,
        tos_reference=preset.tos_reference,
        system_power_kwp=eng.system_power_kwp,
        inverter_power_kw=eng.inverter_power_kw,
        module_count=eng.equipment.module_count,
        module_power_wp=eng.equipment.module_power_wp,
        module_model=module_model,
        inverter_model=eng.equipment.inverter_model,
        voltage_level=voltage_level,
        connection_type=project.connection_type,
        breaker_specification=breaker_spec,
        ac_cable_specification=ac_cable,
        dc_cable_specification=dc_cable,
    )

    protocol_clean = cfg.protocol_number.strip()

    structured_json: dict[str, Any] = {
        "documento": {
            "tipo": doc_type,
            "conselho": council_name,
            "protocolo_rascunho": protocol_clean or "A emitir no portal",
            "codigo_projeto": project.code,
        },
        "responsavel_tecnico": {
            "nome": responsible.engineer_name,
            "titulo_profissional": responsible.professional_title,
            "registro_conselho": responsible.registration_number,
            "rnp": responsible.rnp,
            "empresa_contratada": responsible.company_name,
            "cnpj_contratada": responsible.company_cnpj,
        },
        "contratante_e_contrato": {
            "nome_razao_social": client_site.client_name,
            "cpf_cnpj": client_site.client_document,
            "valor_contrato_brl": contract_value,
            "data_inicio": _format_iso_to_br(start_date),
            "previsao_termino": _format_iso_to_br(expected_end_date),
        },
        "obra_servico": {
            "endereco_instalacao": client_site.installation_address,
            "cidade_uf": client_site.detected_location,
            "concessionaria": client_site.utility_company,
            "latitude": official_lat,
            "longitude": official_lon,
            "datum": "SIRGAS 2000" if site_point else "Confirmação pendente",
        },
        "atividade_tecnica": {
            "servico_selecionado": quantification.service_title,
            "atividades": quantification.activities,
            "referencia_tos": quantification.tos_reference,
            "potencia_instalada_kwp": quantification.system_power_kwp,
            "potencia_nominal_inversor_kw": quantification.inverter_power_kw,
            "quantidade_modulos": quantification.module_count,
            "modelo_modulos": quantification.module_model,
            "modelo_inversor": quantification.inverter_model,
            "tensao_atendimento": quantification.voltage_level,
            "padrao_entrada": quantification.connection_type,
            "disjuntor_protecao": quantification.breaker_specification,
        },
        "observacoes": technical_observations,
    }

    activities_lines = "\n".join(f"  - {act}" for act in quantification.activities)
    structured_text = (
        f"=== DADOS ESTRUTURADOS PARA PORTAL {council_name} ({doc_type}) ===\n"
        f"Projeto AutoSolar IA: {project.code}\n"
        f"Protocolo / Rascunho: {protocol_clean or 'Não informado'}\n\n"
        f"[1. RESPONSÁVEL TÉCNICO E CONTRATADA]\n"
        f"Responsável Técnico: {responsible.engineer_name or 'Não preenchido'}\n"
        f"Título Profissional: {responsible.professional_title}\n"
        f"Registro {council_name}: {responsible.registration_number or 'Não preenchido'}\n"
        f"RNP: {responsible.rnp or 'N/A'}\n"
        f"Empresa Contratada: {responsible.company_name or 'Não preenchido'}\n"
        f"CNPJ: {responsible.company_cnpj or 'Não preenchido'}\n\n"
        f"[2. CONTRATANTE E CONTRATO]\n"
        f"Contratante: {client_site.client_name}\n"
        f"CPF/CNPJ: {client_site.client_document or 'Não informado'}\n"
        f"Valor do Contrato: {_fmt_brl(contract_value)}\n"
        f"Início: {_format_iso_to_br(start_date)} | Previsão de Término: {_format_iso_to_br(expected_end_date)}\n\n"
        f"[3. DADOS DA OBRA / INSTALAÇÃO]\n"
        f"Endereço: {client_site.installation_address}\n"
        f"Cidade/UF: {client_site.detected_location}\n"
        f"Concessionária: {client_site.utility_company}\n"
        f"SIRGAS 2000 · Padrão de entrada: {official_lat or 'Confirmação pendente'} {official_lon}\n\n"
        f"[4. ATIVIDADE TÉCNICA E QUANTIFICAÇÃO]\n"
        f"Objeto: {quantification.service_title}\n"
        f"Atividades:\n{activities_lines}\n"
        f"Referência TOS: {quantification.tos_reference}\n"
        f"Potência Instalada (Arranjo CC): {_fmt_num(quantification.system_power_kwp, 2)} kWp\n"
        f"Potência Nominal (Inversor CA): {_fmt_num(quantification.inverter_power_kw, 2)} kW\n"
        f"Tensão de Atendimento: {quantification.voltage_level}\n"
        f"Padrão de Entrada: {quantification.connection_type}\n"
        f"Equipamentos: {quantification.module_count}x {quantification.module_model} | Inversor {quantification.inverter_model}\n"
        f"Proteção CA: {quantification.breaker_specification}\n\n"
        f"[5. OBSERVAÇÕES / DESCRIÇÃO COMPLEMENTAR]\n"
        f"{technical_observations}"
    )

    return ArtDraftResponse(
        project_id=project.id,
        project_code=project.code,
        document_type=doc_type,
        document_full_name=doc_full_name,
        council_name=council_name,
        protocol_number=protocol_clean,
        contract_value_brl=contract_value,
        start_date=start_date,
        expected_end_date=expected_end_date,
        signature_mode=cfg.signature_mode,
        status_assinatura=module.ICP if module else None,
        generated_at_br=now.strftime("%d/%m/%Y"),
        responsible=responsible,
        client_site=client_site,
        quantification=quantification,
        technical_observations=technical_observations,
        available_presets=list(ART_SERVICE_PRESETS.values()),
        structured_text=structured_text,
        structured_json=structured_json,
    )


def _render_art_mirror_html(
    draft: ArtDraftResponse,
    profile: TechnicalProfile | None,
) -> str:
    logo_uri = (_load_upload_as_data_uri(profile.logo_url, profile.integrador_id) if profile else None)
    sig_uri = None if draft.status_assinatura else (_load_upload_as_data_uri(profile.signature_url, profile.integrador_id) if profile else None)

    doc_hash = hashlib.sha256(
        f"{draft.project_code}|{draft.protocol_number}|{draft.client_site.client_document}|{draft.quantification.system_power_kwp}".encode(
            "utf-8"
        )
    ).hexdigest()[:16].upper()

    logo_html = (
        f'<img src="{logo_uri}" alt="Logotipo" class="header-logo" />'
        if logo_uri
        else f'<div class="header-logo-fallback">{_esc(draft.responsible.company_name[:20] or "AutoSolar IA")}</div>'
    )

    activities_rows = "\n".join(
        f"""
        <tr>
          <td class="td-strong">{idx}. {_esc(act)}</td>
          <td class="td-mono td-right">{_fmt_num(draft.quantification.system_power_kwp, 2)} kWp / {_fmt_num(draft.quantification.inverter_power_kw, 2)} kW</td>
          <td class="td-mono td-center">{_esc(draft.quantification.voltage_level)}</td>
          <td class="td-center">{_esc(draft.quantification.connection_type)}</td>
        </tr>
        """
        for idx, act in enumerate(draft.quantification.activities, start=1)
    )

    # Bloco formal de assinaturas: (a) Digitalizada do Perfil Técnico ou (b) Preparado para Gov.br / ICP-Brasil
    if draft.signature_mode == "digitalized":
        rt_sig_stage = (
            f'<div class="sig-stage"><img src="{sig_uri}" alt="Assinatura RT" class="sig-img" /></div>'
            if sig_uri
            else '<div class="sig-stage"><span class="sig-missing">Assinatura digitalizada não cadastrada no Perfil Técnico</span></div>'
        )
        signature_section_html = f"""
        <div class="sig-mode-badge digitalized">
          Modo de Assinatura: Assinatura Digitalizada do Responsável Técnico (Perfil Técnico)
        </div>
        <div class="signatures-grid">
          <div class="sig-box">
            {rt_sig_stage}
            <div class="sig-line">
              <strong>{_esc(draft.responsible.engineer_name or "Responsável Técnico")}</strong>
              <span>{_esc(draft.responsible.professional_title)} · {_esc(draft.responsible.registration_number or draft.council_name)}</span>
              <span>{_esc(draft.responsible.company_name)}{f" · RNP {_esc(draft.responsible.rnp)}" if draft.responsible.rnp else ""}</span>
            </div>
          </div>

          <div class="sig-box">
            <div class="sig-stage"></div>
            <div class="sig-line">
              <strong>{_esc(draft.client_site.client_name)}</strong>
              <span>Contratante · {_esc(draft.client_site.client_document or "CPF / CNPJ")}</span>
              <span>Data: ____ / ____ / {draft.generated_at_br[-4:]}</span>
            </div>
          </div>
        </div>
        """
    else:
        signature_section_html = f"""
        <div class="sig-mode-badge icp">
          {_esc(draft.status_assinatura) if draft.status_assinatura else "Modo de Assinatura: Preparado para Assinatura Eletrônica Qualificada (Gov.br / Certificado Digital ICP-Brasil)"}
        </div>
        <div class="signatures-grid">
          <div class="icp-box">
            <div class="icp-header">ÁREA RESERVADA — ASSINATURA DIGITAL (CONTRATADO / RT)</div>
            <div class="icp-drop-zone">
              Posicione aqui o carimbo de assinatura digital<br />
              <strong>{"Certificado digital ICP-Brasil" if draft.status_assinatura else "Gov.br (Ouro/Prata) ou Certificado Digital e-CPF / ICP-Brasil"}</strong>
            </div>
            <div class="icp-meta">
              <strong>{_esc(draft.responsible.engineer_name or "Responsável Técnico")}</strong><br />
              {_esc(draft.responsible.professional_title)} · {_esc(draft.responsible.registration_number or draft.council_name)}
              {f" · RNP {_esc(draft.responsible.rnp)}" if draft.responsible.rnp else ""}<br />
              {_esc(draft.responsible.company_name)} · CNPJ {_esc(draft.responsible.company_cnpj)}
            </div>
          </div>

          <div class="icp-box">
            <div class="icp-header">ÁREA RESERVADA — ASSINATURA DIGITAL (CONTRATANTE)</div>
            <div class="icp-drop-zone">
              Posicione aqui o carimbo de assinatura digital<br />
              <strong>Gov.br ou Certificado Digital ICP-Brasil do Contratante</strong>
            </div>
            <div class="icp-meta">
              <strong>{_esc(draft.client_site.client_name)}</strong><br />
              CPF/CNPJ: {_esc(draft.client_site.client_document or "Não informado")}<br />
              Documento Ref.: {_esc(draft.project_code)} · Hash {doc_hash}
            </div>
          </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <title>Espelho {_esc(draft.document_type)} — {_esc(draft.project_code)}</title>
  <style>
    @page {{
      size: A4 portrait;
      margin: 14mm 14mm 15mm 14mm;
      @bottom-left {{
        content: "Espelho / Rascunho de {_esc(draft.document_type)} ({_esc(draft.council_name)}) · AutoSolar IA · Hash {doc_hash}";
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 6.8pt;
        color: #64748B;
        border-top: 0.5pt solid #CBD5E1;
        padding-top: 3pt;
      }}
      @bottom-right {{
        content: "Página " counter(page) " de " counter(pages);
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 7.2pt;
        font-weight: bold;
        color: #0F172A;
        border-top: 0.5pt solid #CBD5E1;
        padding-top: 3pt;
      }}
    }}

    * {{ box-sizing: border-box; }}

    body {{
      margin: 0;
      padding: 0;
      font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
      color: #0F172A;
      font-size: 8.4pt;
      line-height: 1.38;
    }}

    /* Cabeçalho Institucional estilo Espelho CREA/CFT */
    .doc-header {{
      border: 1.2pt solid #0F172A;
      border-radius: 6pt;
      overflow: hidden;
      margin-bottom: 10pt;
      break-inside: avoid;
    }}

    .doc-header-top {{
      background: #0F172A;
      color: #FFFFFF;
      padding: 9pt 12pt;
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 2.5pt solid #F59E0B;
    }}

    .doc-header-title {{
      flex: 1;
    }}

    .doc-council {{
      font-size: 7.2pt;
      font-weight: bold;
      letter-spacing: 0.9pt;
      text-transform: uppercase;
      color: #FBBF24;
    }}

    .doc-main-title {{
      margin: 2pt 0 0 0;
      font-size: 13pt;
      font-weight: 800;
      color: #FFFFFF;
    }}

    .doc-sub-title {{
      margin: 1pt 0 0 0;
      font-size: 7.5pt;
      color: #CBD5E1;
    }}

    .header-logo-wrap {{
      background: #FFFFFF;
      border-radius: 5pt;
      padding: 4pt 8pt;
      margin-left: 10pt;
      height: 14mm;
      display: flex;
      align-items: center;
      justify-content: center;
    }}

    .header-logo {{
      max-height: 11mm;
      max-width: 44mm;
      object-fit: contain;
    }}

    .header-logo-fallback {{
      font-size: 8pt;
      font-weight: 800;
      color: #0F172A;
    }}

    .doc-header-meta {{
      background: #F8FAFC;
      padding: 6pt 12pt;
      display: flex;
      justify-content: space-between;
      font-size: 7.6pt;
      color: #334155;
    }}

    .doc-header-meta strong {{
      color: #0F172A;
      font-family: "DejaVu Sans Mono", monospace;
    }}

    /* Quadros Numerados padrão ART/TRT */
    .art-box {{
      border: 0.9pt solid #CBD5E1;
      border-radius: 5pt;
      margin-bottom: 9pt;
      overflow: hidden;
      break-inside: avoid;
    }}

    .art-box-header {{
      background: #F1F5F9;
      border-bottom: 0.8pt solid #CBD5E1;
      padding: 4.5pt 9pt;
      font-size: 7.8pt;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.45pt;
      color: #0F172A;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    .art-box-tag {{
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 6.8pt;
      color: #475569;
      font-weight: bold;
    }}

    .art-box-body {{
      padding: 7pt 9pt;
      background: #FFFFFF;
    }}

    .field-grid {{
      display: flex;
      flex-wrap: wrap;
      gap: 6pt 10pt;
    }}

    .field {{
      flex: 1 1 30%;
      min-width: 42mm;
    }}

    .field.wide {{
      flex: 1 1 62%;
    }}

    .field.full {{
      flex: 1 1 100%;
    }}

    .f-label {{
      font-size: 6.5pt;
      font-weight: bold;
      text-transform: uppercase;
      letter-spacing: 0.35pt;
      color: #64748B;
      margin-bottom: 1.5pt;
    }}

    .f-value {{
      font-size: 8.4pt;
      font-weight: 600;
      color: #0F172A;
      background: #F8FAFC;
      border: 0.5pt solid #E2E8F0;
      border-radius: 3pt;
      padding: 3.5pt 6pt;
      min-height: 18pt;
    }}

    .f-value.mono {{
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 8pt;
    }}

    /* Tabela de Atividades Técnicas */
    table.act-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 7.7pt;
      margin-top: 4pt;
    }}

    table.act-table th {{
      background: #0F172A;
      color: #FFFFFF;
      font-size: 6.8pt;
      font-weight: bold;
      text-transform: uppercase;
      padding: 5pt 6pt;
      text-align: left;
    }}

    table.act-table td {{
      padding: 5pt 6pt;
      border-bottom: 0.6pt solid #E2E8F0;
      vertical-align: top;
    }}

    .td-strong {{ font-weight: 700; color: #0F172A; }}
    .td-mono {{ font-family: "DejaVu Sans Mono", monospace; font-size: 7.4pt; white-space: nowrap; }}
    .td-right {{ text-align: right; }}
    .td-center {{ text-align: center; }}

    .quant-summary {{
      display: flex;
      gap: 6pt;
      margin-top: 7pt;
    }}

    .quant-pill {{
      flex: 1;
      border: 0.7pt solid #CBD5E1;
      background: #F8FAFC;
      border-radius: 4pt;
      padding: 5pt 7pt;
    }}

    .quant-pill.accent {{
      border-color: #FDE68A;
      background: #FFFBEB;
    }}

    .quant-pill .q-lbl {{
      font-size: 6.4pt;
      font-weight: bold;
      text-transform: uppercase;
      color: #64748B;
    }}

    .quant-pill .q-val {{
      margin-top: 2pt;
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 9pt;
      font-weight: 800;
      color: #0F172A;
    }}

    /* Página 2 */
    .page-2 {{
      page-break-before: always;
    }}

    .obs-text {{
      font-size: 8.2pt;
      line-height: 1.5;
      color: #1E293B;
      background: #F8FAFC;
      border: 0.6pt solid #E2E8F0;
      border-left: 2.5pt solid #F59E0B;
      border-radius: 4pt;
      padding: 8pt 10pt;
      white-space: pre-line;
    }}

    .decl-list {{
      margin: 0;
      padding-left: 14pt;
      font-size: 7.7pt;
      color: #334155;
      line-height: 1.48;
    }}

    .decl-list li {{
      margin-bottom: 4pt;
    }}

    /* Bloco de Assinaturas */
    .sig-mode-badge {{
      display: inline-block;
      font-size: 7.2pt;
      font-weight: bold;
      border-radius: 4pt;
      padding: 3pt 8pt;
      margin-bottom: 10pt;
    }}

    .sig-mode-badge.digitalized {{
      background: #ECFDF5;
      color: #047857;
      border: 0.7pt solid #A7F3D0;
    }}

    .sig-mode-badge.icp {{
      background: #EFF6FF;
      color: #1D4ED8;
      border: 0.7pt solid #BFDBFE;
    }}

    .signatures-grid {{
      display: flex;
      gap: 14pt;
      align-items: stretch;
    }}

    .sig-box {{
      flex: 1;
      text-align: center;
      border: 0.7pt solid #E2E8F0;
      border-radius: 6pt;
      padding: 8pt 10pt 10pt 10pt;
      background: #FFFFFF;
    }}

    .sig-stage {{
      height: 24mm;
      display: flex;
      align-items: flex-end;
      justify-content: center;
      padding-bottom: 4pt;
    }}

    .sig-img {{
      max-height: 20mm;
      max-width: 60mm;
      object-fit: contain;
    }}

    .sig-missing {{
      font-size: 7pt;
      font-style: italic;
      color: #94A3B8;
    }}

    .sig-line {{
      border-top: 0.9pt solid #0F172A;
      padding-top: 4pt;
      font-size: 7.6pt;
    }}

    .sig-line strong {{
      display: block;
      color: #0F172A;
      font-size: 8.2pt;
    }}

    .sig-line span {{
      display: block;
      color: #475569;
      font-size: 7.1pt;
    }}

    /* Caixas Preparadas para Assinatura Digital Gov.br / ICP-Brasil */
    .icp-box {{
      flex: 1;
      border: 1pt dashed #2563EB;
      border-radius: 6pt;
      background: #F8FAFC;
      padding: 8pt 10pt;
    }}

    .icp-header {{
      font-size: 6.8pt;
      font-weight: 800;
      color: #1D4ED8;
      letter-spacing: 0.4pt;
      text-align: center;
      margin-bottom: 5pt;
    }}

    .icp-drop-zone {{
      height: 22mm;
      border: 0.7pt solid #BFDBFE;
      background: #FFFFFF;
      border-radius: 4pt;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      font-size: 7pt;
      color: #475569;
      padding: 4pt 6pt;
      margin-bottom: 6pt;
    }}

    .icp-meta {{
      font-size: 7.1pt;
      color: #334155;
      line-height: 1.38;
      text-align: center;
    }}

    .legal-notice {{
      margin-top: 10pt;
      font-size: 7pt;
      color: #64748B;
      background: #F8FAFC;
      border: 0.6pt solid #E2E8F0;
      border-radius: 4pt;
      padding: 6pt 8pt;
    }}
  </style>
</head>
<body>

  <!-- ==================== PÁGINA 1: QUADROS 1 A 4 ==================== -->
  <div class="doc-header">
    <div class="doc-header-top">
      <div class="doc-header-title">
        <div class="doc-council">CONSELHO REGIONAL / FEDERAL · {_esc(draft.council_name)}</div>
        <h1 class="doc-main-title">ESPELHO / RASCUNHO DE {_esc(draft.document_type)}</h1>
        <p class="doc-sub-title">{_esc(draft.document_full_name)} — Obra ou Serviço (Microgeração Fotovoltaica On-Grid)</p>
      </div>
      <div class="header-logo-wrap">
        {logo_html}
      </div>
    </div>
    <div class="doc-header-meta">
      <div>Protocolo / Rascunho {_esc(draft.council_name)}: <strong>{_esc(draft.protocol_number or "A PREENCHER NO PORTAL")}</strong></div>
      <div>Projeto Ref.: <strong>{_esc(draft.project_code)}</strong></div>
      <div>Emissão: <strong>{_esc(draft.generated_at_br)}</strong></div>
    </div>
  </div>

  <!-- QUADRO 1: RESPONSÁVEL TÉCNICO -->
  <div class="art-box">
    <div class="art-box-header">
      <span>1. Responsável Técnico e Empresa Contratada</span>
      <span class="art-box-tag">DADOS DO PERFIL TÉCNICO</span>
    </div>
    <div class="art-box-body">
      <div class="field-grid">
        <div class="field wide">
          <div class="f-label">Profissional Responsável Técnico</div>
          <div class="f-value">{_esc(draft.responsible.engineer_name or "Não preenchido")}</div>
        </div>
        <div class="field">
          <div class="f-label">Título Profissional</div>
          <div class="f-value">{_esc(draft.responsible.professional_title)}</div>
        </div>
        <div class="field">
          <div class="f-label">Registro ({_esc(draft.council_name)})</div>
          <div class="f-value mono">{_esc(draft.responsible.registration_number or "Não preenchido")}</div>
        </div>
        <div class="field">
          <div class="f-label">RNP (Registro Nacional)</div>
          <div class="f-value mono">{_esc(draft.responsible.rnp or "N/A")}</div>
        </div>
        <div class="field">
          <div class="f-label">Telefone Corporativo</div>
          <div class="f-value mono">{_esc(draft.responsible.company_phone or "Não informado")}</div>
        </div>
        <div class="field wide">
          <div class="f-label">Empresa Contratada (Razão Social)</div>
          <div class="f-value">{_esc(draft.responsible.company_name or "Profissional Autônomo")}</div>
        </div>
        <div class="field">
          <div class="f-label">CNPJ da Contratada</div>
          <div class="f-value mono">{_esc(draft.responsible.company_cnpj or "N/A")}</div>
        </div>
      </div>
    </div>
  </div>

  <!-- QUADRO 2: DADOS DO CONTRATO E CONTRATANTE -->
  <div class="art-box">
    <div class="art-box-header">
      <span>2. Dados do Contratante e do Contrato</span>
      <span class="art-box-tag">VALOR E PRAZO</span>
    </div>
    <div class="art-box-body">
      <div class="field-grid">
        <div class="field wide">
          <div class="f-label">Contratante (Nome Completo / Razão Social)</div>
          <div class="f-value">{_esc(draft.client_site.client_name)}</div>
        </div>
        <div class="field">
          <div class="f-label">CPF / CNPJ do Contratante</div>
          <div class="f-value mono">{_esc(draft.client_site.client_document or "Não informado")}</div>
        </div>
        <div class="field">
          <div class="f-label">Valor do Contrato</div>
          <div class="f-value mono">{_fmt_brl(draft.contract_value_brl)}</div>
        </div>
        <div class="field">
          <div class="f-label">Data de Início</div>
          <div class="f-value mono">{_esc(_format_iso_to_br(draft.start_date))}</div>
        </div>
        <div class="field">
          <div class="f-label">Previsão de Término</div>
          <div class="f-value mono">{_esc(_format_iso_to_br(draft.expected_end_date))}</div>
        </div>
      </div>
    </div>
  </div>

  <!-- QUADRO 3: DADOS DA OBRA / SERVIÇO -->
  <div class="art-box">
    <div class="art-box-header">
      <span>3. Dados da Obra / Local da Instalação</span>
      <span class="art-box-tag">UNIDADE CONSUMIDORA {_esc(draft.client_site.utility_company)}</span>
    </div>
    <div class="art-box-body">
      <div class="field-grid">
        <div class="field full">
          <div class="f-label">Endereço Completo da Instalação</div>
          <div class="f-value">{_esc(draft.client_site.installation_address)}</div>
        </div>
        <div class="field">
          <div class="f-label">Município / UF</div>
          <div class="f-value">{_esc(draft.client_site.detected_location)}</div>
        </div>
        <div class="field">
          <div class="f-label">Latitude (SIRGAS 2000)</div>
          <div class="f-value mono">{_esc(draft.client_site.latitude if draft.client_site.coordinates_source == "confirmada" else "Não confirmada")}</div>
        </div>
        <div class="field">
          <div class="f-label">Longitude (SIRGAS 2000)</div>
          <div class="f-value mono">{_esc(draft.client_site.longitude if draft.client_site.coordinates_source == "confirmada" else "Não confirmada")}</div>
        </div>
      </div>
    </div>
  </div>

  <!-- QUADRO 4: ATIVIDADE TÉCNICA E QUANTIFICAÇÃO -->
  <div class="art-box">
    <div class="art-box-header">
      <span>4. Atividade Técnica e Quantificação Fotovoltaica</span>
      <span class="art-box-tag">MICROGERAÇÃO ON-GRID</span>
    </div>
    <div class="art-box-body">
      <div class="f-label">Objeto Técnico Selecionado</div>
      <div class="f-value" style="margin-bottom: 5pt;">{_esc(draft.quantification.service_title)}</div>
      <div style="font-size: 7.2pt; color: #475569; margin-bottom: 5pt;">
        <strong>Referência TOS:</strong> {_esc(draft.quantification.tos_reference)}
      </div>

      <table class="act-table">
        <thead>
          <tr>
            <th style="width: 52%;">Atividade Técnica / Descrição</th>
            <th style="width: 22%; text-align: right;">Quantificação</th>
            <th style="width: 14%; text-align: center;">Tensão</th>
            <th style="width: 12%; text-align: center;">Padrão</th>
          </tr>
        </thead>
        <tbody>
          {activities_rows}
        </tbody>
      </table>

      <div class="quant-summary">
        <div class="quant-pill accent">
          <div class="q-lbl">Potência Instalada (CC)</div>
          <div class="q-val">{_fmt_num(draft.quantification.system_power_kwp, 2)} kWp</div>
        </div>
        <div class="quant-pill accent">
          <div class="q-lbl">Potência Inversor (CA)</div>
          <div class="q-val">{_fmt_num(draft.quantification.inverter_power_kw, 2)} kW</div>
        </div>
        <div class="quant-pill">
          <div class="q-lbl">Tensão / Padrão</div>
          <div class="q-val">{_esc(draft.quantification.voltage_level)} · {_esc(draft.quantification.connection_type)}</div>
        </div>
        <div class="quant-pill">
          <div class="q-lbl">Arranjo / Proteção</div>
          <div class="q-val">{draft.quantification.module_count} mód. · {draft.quantification.breaker_specification.split("—")[0].strip()}</div>
        </div>
      </div>
    </div>
  </div>

  <!-- ==================== PÁGINA 2: OBSERVAÇÕES, DECLARAÇÕES E ASSINATURAS ==================== -->
  <div class="page-2">
    <div class="art-box">
      <div class="art-box-header">
        <span>5. Observações e Especificação Técnica Normativa</span>
        <span class="art-box-tag">NBR 5410 · NBR 16690 · LEI 14.300</span>
      </div>
      <div class="art-box-body">
        <div class="obs-text">{_esc(draft.technical_observations)}</div>
        <div class="field-grid" style="margin-top: 8pt;">
          <div class="field">
            <div class="f-label">Módulos Especificados</div>
            <div class="f-value">{draft.quantification.module_count} un. × {_esc(draft.quantification.module_model)}</div>
          </div>
          <div class="field">
            <div class="f-label">Inversor Especificado</div>
            <div class="f-value">{_esc(draft.quantification.inverter_model)}</div>
          </div>
          <div class="field">
            <div class="f-label">Disjuntor de Proteção CA</div>
            <div class="f-value">{_esc(draft.quantification.breaker_specification)}</div>
          </div>
          <div class="field">
            <div class="f-label">Cabeamento CA / CC</div>
            <div class="f-value">{_esc(draft.quantification.ac_cable_specification)} | {_esc(draft.quantification.dc_cable_specification)}</div>
          </div>
        </div>
      </div>
    </div>

    <div class="art-box">
      <div class="art-box-header">
        <span>6. Declarações Normativas e Responsabilidade Legal</span>
        <span class="art-box-tag">CONFEA / CREA / CFT</span>
      </div>
      <div class="art-box-body">
        <ul class="decl-list">
          <li><strong>Normas Técnicas:</strong> Declaro que o projeto e/ou a execução do sistema de microgeração fotovoltaica atendem integralmente às normas ABNT NBR 5410 (Instalações Elétricas de Baixa Tensão), ABNT NBR 16690 (Instalações Elétricas de Arranjos Fotovoltaicos), ABNT NBR 16612 (Cabos de Potência para Sistemas Fotovoltaicos), PRODIST Módulo 3, REN ANEEL nº 1000/2021 e Lei Federal nº 14.300/2022.</li>
          <li><strong>Conformidade dos equipamentos</strong> · Verificar o registro INMETRO aplicável aos módulos e ao inversor, o anti-ilhamento e os requisitos de qualidade de energia da concessionária {_esc(draft.client_site.utility_company)}.</li>
          <li><strong>Acessibilidade e Arbitragem:</strong> Declaro ciência quanto às regras de acessibilidade aplicáveis (Decreto nº 5.296/2004) quando cabíveis e às normas de ética profissional vigentes no âmbito do {_esc(draft.council_name)}.</li>
        </ul>
      </div>
    </div>

    <div class="art-box">
      <div class="art-box-header">
        <span>7. Assinaturas das Partes</span>
        <span class="art-box-tag">CONFERÊNCIA E ASSINATURA</span>
      </div>
      <div class="art-box-body">
        {signature_section_html}
        <div class="legal-notice">
          <strong>Nota sobre validade oficial:</strong> Este documento constitui o <em>Espelho / Rascunho Técnico de {_esc(draft.document_type)}</em> gerado automaticamente pelo AutoSolar IA para conferência de engenharia, assinatura das partes e transcrição rápida ao portal oficial do <strong>{_esc(draft.council_name)}</strong>. A validade legal definitiva da {_esc(draft.document_type)} vincula-se ao registro e quitação da guia no sistema do conselho profissional competente.
        </div>
      </div>
    </div>
  </div>

</body>
</html>
"""


def generate_art_mirror_pdf(
    draft: ArtDraftResponse,
    profile: TechnicalProfile | None,
    *,
    font_config: Any = None,
) -> bytes:
    """Gera o PDF A4 oficial de Espelho / Rascunho de ART/TRT pronto para assinatura."""
    from app.core.pdf_security import safe_weasyprint_url_fetcher

    rendered_html = _render_art_mirror_html(draft=draft, profile=profile)
    pdf_bytes = HTML(string=rendered_html, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=font_config)
    assert pdf_bytes is not None
    return pdf_bytes
