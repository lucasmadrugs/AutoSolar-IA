"""Projeção para transcrição no conselho. Não emite nem assina documentos."""

from __future__ import annotations

import re

from app.schemas.art import (
    ArtClientSite,
    ArtConfigInput,
    ArtDraftResponse,
    ArtResponsibleParty,
    ArtTechnicalQuantification,
)
from app.services.art_evidence import review_attachment
from app.services.canonical_source import read_canonical_source
from app.services.engineering_engine import compute_engineering_result
from app.services.location import confirmed

# Apenas para reconhecer coordenadas estimadas persistidas por versões antigas.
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


def council_for(registration: str, title: str):
    match = re.search(r"\b(CREA|CFT|CRT)(?:[-/ ]+([A-Z]{2})\b)?", registration.upper())
    if match:
        council, state = match[1], match[2] or ""
        return (
            ("ART" if council == "CREA" else "TRT"),
            council + ("-" + state if state else ""),
            state if state in STATE_COORDINATES else "",
        )
    if re.search(r"\b(?:t[eé]cnic[oa]|eletrot[eé]cnic[oa])\b", title, re.I):
        return "TRT", "CFT / CRT", ""
    if re.search(r"\bengenheir[oa]\b", title, re.I):
        return "ART", "CREA", ""
    return "", "", ""


def coordinates(project, cfg):
    if point := confirmed(project):
        return f"{point['lat']:.8f}", f"{point['lon']:.8f}", "confirmada"
    if cfg.latitude and cfg.longitude:
        try:
            pair = tuple(float(t.replace(",", ".")) for t in (cfg.latitude, cfg.longitude))
            if not any(
                pair == tuple(map(float, ref))
                for ref in [*CITY_COORDINATES.values(), *STATE_COORDINATES.values()]
            ):
                return cfg.latitude, cfg.longitude, "manual"
        except ValueError:
            pass
    return "", "", "estimada_cidade"


def build_art_draft(project, profile, config_override=None, *, eng=None, check_file=False):
    saved = project.art_config or {}
    cfg = ArtConfigInput.model_validate(
        {**saved, **(config_override.model_dump(exclude_unset=True) if config_override else {})}
    )
    source = read_canonical_source(project)
    address = source.installation_address_structured
    lat, lon, origin = coordinates(project, cfg)
    eng = eng or compute_engineering_result(project)
    eq = eng.equipment
    reg = getattr(profile, "registration_number", "") or ""
    title = getattr(profile, "professional_title", "") or ""
    kind, council, state = council_for(reg, title)
    rt = ArtResponsibleParty(
        engineer_name=getattr(profile, "engineer_name", "") or "",
        registration_number=reg,
        professional_title=title,
        state=state,
        rnp=getattr(profile, "rnp", "") or "",
    )
    site = ArtClientSite(
        client_name=source.client_name,
        client_document=source.client_document,
        uc_number=source.uc_number,
        installation_address=source.installation_address,
        city=address.city if address else "",
        detected_state=address.state if address else "",
        postal_code=address.postal_code if address else "",
        utility_company=source.utility_company,
        latitude=lat,
        longitude=lon,
        coordinates_source=origin,
    )
    technical = ArtTechnicalQuantification(
        system_power_kwp=eng.system_power_kwp,
        inverter_power_kw=eng.inverter_power_kw,
        module_count=eq.module_count,
        module_model=eq.module_model,
        module_power_wp=eq.module_power_wp,
        inverter_model=eq.inverter_model,
        inverter_quantity=eq.inverter_quantity,
        voltage_level=source.grid_voltage,
        connection_type=source.connection_type,
        breaker_rating_a=eng.ac_circuit.ac_breaker_rating_a or None,
        strings=len(eng.strings),
    )
    parts = [f"Sistema fotovoltaico conectado à rede de {eng.system_power_kwp:g} kWp"]
    if eq.module_count and eq.module_model:
        parts.append(f"{eq.module_count} módulo(s) {eq.module_model}")
    if eq.inverter_quantity and eq.inverter_model:
        parts.append(f"{eq.inverter_quantity} inversor(es) {eq.inverter_model}")
    # O contrato legado e as datas do rascunho podiam ser preenchidos pelo gerador.
    # Só expor preço expressamente informado, sem usar BOM, CAPEX ou prazo automático.
    proposal = project.proposal_config or {}
    price = proposal.get("final_price_brl") if proposal.get("price_entered") else None
    crm = getattr(project, "acompanhamento", None)
    scheduled = crm.data_instalacao if crm and not crm.instalado else None
    draft = ArtDraftResponse(
        scheduled_installation=scheduled.strftime("%d/%m/%Y") if scheduled else "",
        project_id=project.id,
        document_type=kind,
        council_name=council,
        protocol_number=cfg.protocol_number.strip(),
        validation_code=cfg.validation_code.strip(),
        contract_value_brl=price,
        start_date="",
        expected_end_date="",
        responsible=rt,
        client_site=site,
        quantification=technical,
        activity_description=cfg.activity_description,
        technical_observations=", ".join(parts) + ".",
        structured_json={
            "obra_servico": {
                "latitude": lat if origin == "confirmada" else "",
                "longitude": lon if origin == "confirmada" else "",
                "datum": "SIRGAS 2000" if origin == "confirmada" else "Confirmação pendente",
            }
        },
        review={},
    )
    draft.review = review_attachment(project, draft, eng, check_file=check_file)
    return draft
