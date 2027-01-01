"""Confere a versão salva sem inferir titular, oferta aceita ou equipamento."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.security_crypto import normalize_cpf_cnpj
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.contract import ContractKind
from app.schemas.proposal import ProposalAnalysisResponse
from app.services.contract_amount import cents
from app.services.entitlement_service import is_valid_cnpj
from app.services.irradiation import project_profile
from app.services.location import read_site
from app.services.proposal_review import Product, _positive, _promise, review_kit
from app.services.utility_modules.protocol import require_utility


@dataclass(frozen=True)
class ContractData:
    corporate: bool
    mailing: str
    uc: str
    price: float
    first_due: date
    products: list[Product]
    battery: dict | None


def _valid_cpf(value: str) -> bool:
    if len(value) != 11 or len(set(value)) == 1:
        return False
    digits = list(map(int, value))
    for n in (9, 10):
        remainder = sum(digits[i] * (n + 1 - i) for i in range(n)) % 11
        if digits[n] != (0 if remainder < 2 else 11 - remainder):
            return False
    return True


def _unsafe(value: str) -> bool:
    plain = unicodedata.normalize("NFKD", value.casefold())
    plain = "".join(c for c in plain if unicodedata.category(c) not in ("Mn", "Cf"))
    plain = re.sub(r"[\W_]+", " ", plain).strip()
    return _promise(value) or bool(re.search(
        r"\b(irrevogavel|suspensao remota|busca e apreensao|chargeback|auto solar|"
        r"garant(e|em|ir|o)|assegur(a|amos|ad[ao]s?)|garantia (de|da) (geracao|credito|homologacao|economia)|"
        r"(credito|homologacao|geracao|economia) (aprovad[oa]|cert[oa])|aprovacao automatica)\b", plain
    ))


def review_contract(db: Session, project: Project, profile: TechnicalProfile | None,
                    a: ProposalAnalysisResponse, kind: ContractKind) -> ContractData:
    issues: list[str] = []
    t = a.contract

    def require(value, label):
        if not value or (isinstance(value, str) and (
            not any(c.isalnum() for c in value)
            or value.strip().casefold() in {"a definir", "n/a", "pendente", "null", "undefined", "não informado"}
        )):
            issues.append(f"Informe {label}.")
        elif isinstance(value, str) and _unsafe(value):
            issues.append(f"Revise {label}. Retire promessas, marca da plataforma ou condições de risco.")

    if project.anonimizado_lgpd:
        raise HTTPException(422, "Projeto anonimizado. Emissão indisponível.")
    site = read_site(project)
    mailing = site["mailing"] or project.installation_address
    if not profile or not is_valid_cnpj(profile.cnpj):
        issues.append("Informe CNPJ válido da integradora no perfil.")
    doc = normalize_cpf_cnpj(project.client_document)
    corporate = len(doc) == 14
    if not (is_valid_cnpj(doc) if corporate else _valid_cpf(doc)):
        issues.append("Confira CPF ou CNPJ do cliente no projeto.")
    if profile and t.representative.strip().casefold() == profile.company_name.strip().casefold():
        issues.append("Identifique a pessoa que representa a integradora, distinta da razão social.")
    if corporate:
        if t.client_representative.strip().casefold() == project.client_name.strip().casefold():
            issues.append("Identifique a pessoa que representa o cliente PJ, distinta da razão social.")
        require(t.client_representative, "representante do cliente PJ")
        require(t.client_authority, "cargo e identificação do representante do cliente PJ")
    for value, label in (
        (project.code, "código do projeto"), (project.client_name, "nome do cliente"),
        (project.installation_address, "endereço de instalação"), (mailing, "endereço do cliente"),
        (site["uc"], "UC"), (project.utility_company, "distribuidora"),
        (profile and profile.company_name, "razão social da integradora"),
        (profile and profile.address, "endereço da sede da integradora"),
        (profile and profile.phone, "telefone da integradora"),
        (t.representative, "representante da integradora"),
        (t.authority, "cargo e identificação do representante da integradora"),
        (a.included_services, "serviços inclusos"), (a.exclusions, "exclusões da proposta"),
        (a.installation_days, "prazo de instalação"), (a.workmanship_months, "garantia da instalação"),
        (t.mode, "modalidade contratada"), (t.payment_method, "meio de pagamento da integradora"),
        (t.suppliers, "fornecedores que receberão dados ou nenhum"), (t.venue, "foro"),
    ):
        require(value, label)
    if t.witness_one.strip() and t.witness_one.strip().casefold() == t.witness_two.strip().casefold():
        issues.append("Confira a identificação das duas testemunhas distintas.")
    if t.witness_one.strip() or t.witness_two.strip():
        require(t.witness_one, "nome e identificação da primeira testemunha")
        require(t.witness_two, "nome e identificação da segunda testemunha")
    try:
        first = date.fromisoformat(t.first_due)
        if first.isoformat() != t.first_due or first.year > 9989:
            raise ValueError
    except ValueError:
        first = None
        issues.append("Informe a data de vencimento válida.")
    if t.mode == "cash" and not a.offer_cash:
        issues.append("Habilite a oferta à vista na proposta.")
    if t.mode == "bank":
        require(t.bank, "banco financiador")
        require(a.finance_months, "prazo de financiamento na proposta")
    if t.mode == "direct":
        require(t.installments, "número de parcelas diretas")

    bom = (project.sizing_details or {}).get("bom") or {}
    price = a.cash_price_brl if t.mode == "cash" else a.final_price_brl
    if t.mode == "services":
        price = t.service_price_brl
    elif a.partial_budget or not (a.price_entered or bom):
        issues.append("Confirme o valor final da proposta e complete o orçamento.")
    if not _positive(price) or price > 50_000_000:
        issues.append("Informe valor válido dos serviços." if t.mode == "services" else "Informe valor válido da proposta.")
    elif t.mode == "direct" and t.installments and cents(price) < t.installments:
        issues.append("Valor insuficiente para o número de parcelas.")

    solar = project_profile(project)
    if solar["origin"] == "uf" or solar["warnings"] or not solar["city"] or not solar["state"]:
        issues.append("Confira cidade e UF do endereço de instalação.")
    if not _positive(a.hsp_annual_avg) or not _positive(a.annual_generation_year1_kwh):
        issues.append("Revise HSP e geração estimada.")
    products = review_kit(db, project, issues, check_battery=False)
    for product in products:
        require(product.brand, "fabricante do equipamento")
        require(product.model, "modelo do equipamento")

    battery = None
    values = bom.get("values", {})
    rows = [row for row in bom.get("items", []) if row["subcategoria"] == "battery"]
    if values.get("battery") == "Sim":
        if values.get("architecture") != "Híbrido":
            issues.append("Confira a arquitetura híbrida do projeto com bateria.")
        if (len(rows) != 1 or not rows[0]["incluir_na_proposta"]
                or rows[0]["quantidade"] != values.get("batteries")
                or not _positive(values.get("kwh")) or not _positive(values.get("batteries"))
                or rows[0]["modelo"] == rows[0]["descricao"]):
            issues.append("Confira modelo exato, capacidade, quantidade e inclusão da bateria em Equipamentos.")
        else:
            battery = rows[0]
            require(battery["fabricante"], "fabricante da bateria em Equipamentos")
            require(battery["modelo"], "modelo da bateria em Equipamentos")
        require(t.battery_warranty_months, "garantia da bateria em meses")
        require(t.battery_limits, "limites de uso e garantia da bateria")
        if values.get("backup") != "Sem EPS":
            require(t.priority_loads, "cargas prioritárias")
            require(t.excluded_loads, "cargas excluídas")
        require(t.battery_location, "ambiente da bateria")
    elif rows:
        issues.append("Confira a presença de bateria em Equipamentos.")
    if kind == "mandate":
        require(t.mandate_days, "prazo da procuração")
    if kind == "amendment":
        require(t.original_revision, "revisão do contrato original")
        if t.original_revision and t.original_revision > project.versao:
            issues.append("Revisão original posterior à do projeto.")
        require(t.change, "alteração específica do aditivo")
    if issues:
        raise HTTPException(422, " ".join(issues))
    require_utility(project)
    return ContractData(corporate, mailing, site["uc"], price, first, products, battery)
