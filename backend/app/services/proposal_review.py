"""A simulação admite lacunas. Uma oferta ao cliente exige fontes identificadas."""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.proposal import ProposalAnalysisResponse
from app.services.engineering_validations import _models_compatible, active_certificate
from app.services import equipment_library, manual_module
from app.services.irradiation import project_profile
from app.services.solar_engine import AVAILABILITY_COST_KWH


@dataclass(frozen=True)
class Product:
    category: str
    brand: str
    model: str
    quantity: int
    power: float
    warranty: int
    registry: str
    area: float | None = None
    weight: float | None = None
    manual: bool = False


def _positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def review_kit(
    db: Session, project: Project, issues: list[str], *,
    check_battery: bool = True, verify_upload: bool = True,
) -> list[Product]:
    sizing = project.sizing_details or {}
    hom = project.homologation_config or {}
    bom = sizing.get("bom") or {}
    if bom.get("config", {}).get("inverters"):
        issues.append("Revise os inversores. O PDF não admite modelos mistos sem validação individual.")
    if check_battery and bom.get("values", {}).get("battery") == "Sim":
        issues.append("Bateria sem modelo e garantia validados no catálogo.")
    products = []
    for category, label, qty, model, power_key, warranty_key in (
        ("module", "módulo", project.module_count, sizing.get("module_model"), "power_wp", "warranty_product_years"),
        ("inverter", "inversor", sizing.get("inverter_quantity"), project.inverter_model, "power_kw", "warranty_years"),
    ):
        key = category + "_doc_id"
        selected = sizing.get("selected_" + key)
        doc = equipment_library.get_accessible_equipment_doc(
            db, selected, category=category, integrador_id=project.integrador_id if category == "module" else None,
        )
        released = equipment_library.verified_catalog_item(doc) if doc else None
        manual = bool(doc and doc.integrador_id)
        if manual:
            if not manual_module.selected_sheet(doc, project):
                issues.append("Confira fabricante, código exato, potência e datasheet PDF do módulo cadastrado pelo integrador.")
                continue
            if _promise(doc.brand) or _promise(doc.model_name):
                issues.append("Revise fabricante e código do módulo. Remova promessas ou comparações comerciais.")
                continue
            if verify_upload:
                equipment_library.read_manual_sheet(doc, project.integrador_id)
            released = {"specs": doc.specs_json}
        brand = sizing.get(category + "_brand")
        if type(qty) is not int or qty < 1:
            issues.append(f"Confira a quantidade de {label} em Equipamentos.")
            continue
        # O dimensionamento prefixa a quantidade quando há várias unidades idênticas.
        if category == "inverter" and qty > 1:
            model = (model or "").removeprefix(f"{qty}x ")
        certified = active_certificate(doc, model)
        if (
            not brand or not model or not doc or not doc.brand.strip() or brand != doc.brand
            or (hom.get(key) and hom[key] != selected)
            or not released or not _models_compatible(model, doc.model_name)
            or (category == "inverter" and not certified)
        ):
            proof = "ficha oficial" if category == "module" else "ficha oficial e INMETRO ativo"
            issues.append(f"Confira fabricante, código e modelo exato do {label} no catálogo validado ({proof}).")
            continue
        # A sincronização pode conservar chaves antigas no JSON. Só vale a garantia da revisão liberada.
        specs = released["specs"]
        power, warranty = specs.get(power_key), specs.get(warranty_key)
        if not _positive(warranty):
            issues.append(f"Falta garantia de produto do fabricante do {label} na ficha validada.")
            continue
        if category == "module" and not all(_positive(specs.get(k)) for k in ("area_m2", "weight_kg")):
            issues.append("Confira área e peso do módulo na ficha validada.")
            continue
        is_module = category == "module"
        total = project.system_power_kwp if is_module else project.inverter_power_kw
        if (
            not _positive(power) or not _positive(total)
            or not math.isclose(qty * power / (1000 if is_module else 1), total, abs_tol=0.0001)
            or (is_module and power != project.module_power_wp)
            or (not is_module and sizing.get("inverter_unit_power_kw", power) != power)
            or (not is_module and sizing.get("inverter_model", project.inverter_model) != project.inverter_model)
        ):
            issues.append(f"Potência e quantidade de {label} divergem do dimensionamento.")
            continue
        if not is_module and _positive(specs.get("max_dc_kwp")):
            # Até a divisão mais equilibrada exige pelo menos este número de módulos em uma unidade.
            peak_wp = math.ceil(project.module_count / qty) * project.module_power_wp
            if peak_wp > specs["max_dc_kwp"] * 1000:
                issues.append("Potência do arranjo excede o máximo CC da ficha do inversor.")
                continue
        if bom:
            rows = [item for item in bom["items"] if item["subcategoria"] == category]
            if len(rows) != 1 or not (
                rows[0]["incluir_na_proposta"] and rows[0]["chave"] == f"{category}:{doc.id}"
                and rows[0]["modelo"] == doc.model_name and rows[0]["fabricante"] == doc.brand
                and rows[0]["quantidade"] == qty and rows[0]["especificacoes_json"].get(power_key) == power
            ):
                issues.append(f"Confira o {label} na lista de materiais e sua inclusão na proposta.")
                continue
        registry = doc.inmetro_registry if certified else ""
        products.append(Product(category, doc.brand, doc.model_name, qty, power, warranty,
                                registry, specs.get("area_m2"), specs.get("weight_kg"), manual))
    return products


def _promise(text: str) -> bool:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(c for c in normalized if unicodedata.category(c) not in ("Mn", "Cf"))
    plain = re.sub(r"[\W_]+", " ", plain)
    return bool(re.search(
        r"\b(garantid[oa]s?|dividendos?|lucro certo|renda fixa|cdi|poupanca|"
        r"garantimos|garantia de (economia|retorno|aprovacao)|autosolar|payback|"
        r"(retorno|economia|aprovacao) (certa|certo|assegurad[oa])|arvores?|co2)\b", plain,
    ))


def review_proposal(
    db: Session, project: Project, profile: TechnicalProfile | None, analysis: ProposalAnalysisResponse,
    *, verify_upload: bool = True,
) -> list[Product]:
    issues = []
    solar = project_profile(project)
    for value, label in (
        (project.client_name, "nome do cliente"), (project.code, "código da proposta"),
        (project.utility_company, "concessionária"), (project.grid_voltage, "tensão do padrão de entrada"),
        (profile and profile.company_name, "nome da integradora no perfil"),
        (profile and profile.phone, "telefone de contato no perfil"),
        (analysis.sales_consultant, "consultor responsável"),
        (analysis.included_services, "serviços inclusos"), (analysis.exclusions, "exclusões"),
        (analysis.price_adjustment, "condição de reajuste"),
        (analysis.installation_days, "prazo estimado de instalação"),
        (analysis.workmanship_months, "garantia da instalação"),
    ):
        if not value or not str(value).strip():
            issues.append(f"Informe {label}.")
    if solar["origin"] == "uf" or solar["warnings"] or not solar["city"] or not solar["state"]:
        issues.append("Confirme cidade e UF do endereço de instalação.")
    if project.connection_type not in AVAILABILITY_COST_KWH:
        issues.append("Informe o tipo de ligação do padrão de entrada.")
    if not _positive(project.tariff_brl_kwh):
        issues.append("Informe a tarifa de energia.")
    if not _positive(analysis.avg_monthly_consumption_kwh):
        issues.append("Informe o consumo médio da unidade.")
    if not _positive(analysis.hsp_annual_avg) or not _positive(analysis.annual_generation_year1_kwh):
        issues.append("Revise a irradiação e a geração estimada.")
    bom = (project.sizing_details or {}).get("bom")
    if bom and any(_promise(i["descricao"]) for i in bom["items"]):
        issues.append("Revise os textos da lista de materiais e remova promessas ou comparações financeiras.")
    if analysis.partial_budget:
        issues.append("Orçamento parcial. Preencha os preços pendentes em Equipamentos.")
    elif not _positive(analysis.final_price_brl) or not (bom or analysis.price_entered):
        issues.append("Informe ou confirme o preço final da proposta.")
    if not (analysis.offer_cash or analysis.finance_months or analysis.card_terms.strip()):
        issues.append("Cadastre pelo menos uma modalidade de pagamento.")
    for label, value in (
        ("título", analysis.proposal_title), ("observações", analysis.commercial_notes),
        ("consultor", analysis.sales_consultant), ("serviços", analysis.included_services),
        ("exclusões", analysis.exclusions), ("reajuste", analysis.price_adjustment),
        ("cartão", analysis.card_terms), ("cliente", project.client_name),
        ("empresa", profile and profile.company_name), ("contato", profile and profile.phone),
        ("concessionária", project.utility_company),
    ):
        if value and _promise(value):
            issues.append(f"Revise o campo de {label}. Remova promessas, comparações financeiras ou marca da plataforma.")
    if len(analysis.commercial_notes) > 240:
        issues.append("Reduza as observações comerciais para até 240 caracteres para o PDF.")
    products = review_kit(db, project, issues, verify_upload=verify_upload)
    analysis.export_issues = issues
    analysis.export_warnings = [
        equipment_library.module_registry_warning()
        for product in products if product.category == "module" and not product.registry
    ]
    return products
