"""Catálogo local fictício. Exercita a conferência de identidade, status e hashes sem liberar produto real."""
from hashlib import sha256

from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.equipment_document import EquipmentDocument
from app.models.project import Project
from app.services import equipment_library
from app.services.irradiation import KEY, coordinates_key, project_reference, weighted_mean

TERMS = {
    "sales_consultant": "Iara Exemplo",
    "included_services": "Projeto e protocolo\nMontagem e comissionamento\nEstrutura, cabos e proteções",
    "exclusions": "Reforço do telhado\nAdequação do padrão de entrada",
    "price_adjustment": "Preço fixo durante a validade. Depois, solicite nova cotação.",
    "installation_days": 12,
    "workmanship_months": 24,
    "offer_cash": True,
    "downside_pct": 10,
    "cash_discount_percent": 3,
    "final_price_brl": 24750,
}


def install_catalog(engine, tmp_path, monkeypatch, *, module_registry=True):
    assert engine.dialect.name == "sqlite"
    directory = tmp_path / "catalogo-ficticio"
    directory.mkdir()
    monkeypatch.setattr(settings, "equipment_assets_dir", str(directory))
    rows = []
    for category, model, power in [("module", "LX-550", "550 Wp"), ("inverter", "CX-6000", "6 kW")]:
        if category == "module":
            specs = dict(
                power_wp=550, area_m2=2.5, dimensions_mm="2000 × 1250 × 32 mm", weight_kg=27,
                warranty_product_years=12, warranty_performance_years=25,
                voc=50, vmpp=44, imp=12.5, isc=13.5, beta_voc=-.25, efficiency_pct=22,
                cells="144", technology="Monocristalino", bifacial=False, max_system_voltage_v=1500,
            )
        else:
            specs = dict(
                power_kw=6, warranty_years=8, max_dc_kwp=8.4, inverter_type="string",
                phase="Monofásico/Bifásico 220V", voltage_v=220, mppt_count=2, strings_per_mppt=1,
                max_dc_voltage_v=600, mppt_min_v=80, mppt_max_v=550, max_input_current_a=16,
                efficiency_pct=98, ip_rating="IP65",
            )
        brand = "Lume Demo"
        name = f"{brand} {model} ({power})"
        number = f"DEMO-{model}"

        def evidence(prefix):
            filename = f"{prefix}_{category}.pdf"
            path = directory / filename
            pdf = canvas.Canvas(str(path))
            pdf.drawString(50, 700, f"SIMULAÇÃO - {model} - {prefix}")
            pdf.save()
            return {"arquivo": filename, "sha256": sha256(path.read_bytes()).hexdigest()}

        sheet = dict(evidence("official"), origem="https://example.org/demo")
        registry = dict(
            evidence("inmetro_consulta"), numero=number, status="Ativo", modelo=model,
            linha=f"{brand} {model}", conferido_em="2026-12-01",
            url="https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=" + number,
        )
        rows.append(dict(
            category=category, brand=brand, model_name=name, power_label=power, suppliers=["Aldo Solar"],
            specs=specs, official_source_url=sheet["origem"], official_datasheet_file=sheet["arquivo"],
            official_inmetro_file=registry["arquivo"], inmetro_registry=number,
            provenance=dict(
                resultado="liberado", sku="DEMO", nome_aldo=name, url_aldo="https://www.aldo.com.br/demo",
                marca=brand, modelo=model, specs=specs, datasheet=sheet, inmetro=registry,
            ),
        ))
    if not module_registry:
        module = rows[0]
        module["provenance"].pop("inmetro")
        module.pop("official_inmetro_file")
        module.pop("inmetro_registry")
    monkeypatch.setattr(equipment_library, "ALL_SYNCED_EQUIPMENT", rows)
    with Session(engine) as db:
        equipment_library.sync_suppliers_equipment_library(db)
        docs = {d.category: d for d in db.scalars(select(EquipmentDocument).filter_by(brand=brand))}
        return {f"{key}_doc_id": doc.id for key, doc in docs.items()}


def install_kit(engine, pid, tmp_path, monkeypatch):
    ids = install_catalog(engine, tmp_path, monkeypatch)
    with Session(engine) as db:
        docs = {key: db.get(EquipmentDocument, ids[f"{key}_doc_id"]) for key in ("module", "inverter")}
        project = db.get(Project, pid)
        project.module_count, project.module_power_wp, project.system_power_kwp = 12, 550, 6.6
        project.inverter_model, project.inverter_power_kw = docs["inverter"].model_name, 6
        project.grid_voltage = "127/220"
        project.sizing_details = dict(
            project.sizing_details, module_count=12, module_power_wp=550, system_power_kwp=6.6,
            inverter_quantity=1, inverter_power_kw=6, inverter_unit_power_kw=6,
            **{f"{key}_{field}": getattr(doc, attr) for key, doc in docs.items()
               for field, attr in [("brand", "brand"), ("model", "model_name")]},
            **{f"selected_{key}_doc_id": doc.id for key, doc in docs.items()},
        )
        project.homologation_config = dict(
            project.homologation_config, **{f"{key}_doc_id": doc.id for key, doc in docs.items()},
        )
        db.commit()


def example_data(project):
    project.code = "DEMO-026"
    project.client_name = "Marina Exemplo"
    project.installation_address = "Campinas - SP"
    project.utility_company = "CPFL Paulista"
    project.connection_type = "Bifásico"
    project.tariff_brl_kwh = 0.98
    project.consumption_history = [{"month": "JAN", "kwh": 820}]
    project.average_consumption_kwh = 820
    project.proposal_config = dict(
        TERMS, proposal_title="DADOS FICTÍCIOS • SEM VALOR COMERCIAL", price_entered=True,
        finance_months=48, financing_monthly_rate_pct=1.25, commercial_notes="Visita mediante agendamento.",
        validity_days=20, energy_inflation_annual_pct=5, system_losses_pct=20, simultaneity_pct=35,
    )
    monthly = [5.4, 5.6, 5.2, 5, 4.4, 4, 4.2, 4.7, 5.1, 5.4, 5.5, 5.5]
    project.homologation_config = dict(project.homologation_config, **{
        KEY: {"point": coordinates_key(project_reference(project)), "data": {
            "source": "nasa", "period": "série fictícia", "hsp": weighted_mean(monthly),
            "monthly": monthly,
        }},
    })
