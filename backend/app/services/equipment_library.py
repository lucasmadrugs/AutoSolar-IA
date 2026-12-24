from __future__ import annotations

import hashlib
import io
import math
import re
import textwrap
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.equipment_document import EquipmentDocument
from app.models.project import Project
from app.services.equipment_catalog import (
    ALL_SYNCED_EQUIPMENT,
    MAJOR_BRAZILIAN_SUPPLIERS,
)


def _slugify(value: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", value).strip("_").lower()
    return clean[:56] or "equipamento"


_REQUIRED_SPECS = {
    "module": (
        "power_wp", "voc", "vmpp", "isc", "imp", "beta_voc", "efficiency_pct", "area_m2",
        "dimensions_mm", "weight_kg", "cells", "technology", "bifacial", "max_system_voltage_v",
        "warranty_product_years", "warranty_performance_years",
    ),
    "inverter": (
        "power_kw", "inverter_type", "phase", "voltage_v", "mppt_count", "strings_per_mppt",
        "max_dc_voltage_v", "mppt_min_v", "mppt_max_v", "max_dc_kwp", "max_input_current_a",
        "efficiency_pct", "ip_rating", "warranty_years",
    ),
}


@lru_cache(maxsize=256)
def _pdf_digest(path: Path, modified_ns: int, size: int) -> str:
    """Evita reler os mesmos PDFs a cada busca. Uma alteração invalida a chave."""
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest() if data.startswith(b"%PDF-") else ""


def _verified_files(item: dict[str, Any]) -> bool:
    row = item.get("provenance") or {}
    sheet = row.get("datasheet") or {}
    registry = row.get("inmetro") or {}
    model = row.get("modelo")
    if not (
        row.get("resultado") == "liberado" and model
        and registry.get("status") == "Ativo" and registry.get("modelo") == model
        and model.casefold() in registry.get("linha", "").casefold()
        and row["marca"].casefold() in registry.get("linha", "").casefold()
        and row["marca"] == item["brand"] and row["specs"] == item["specs"]
        and item["model_name"].split(" (")[0] == f"{row['marca']} {model}"
        and registry.get("numero") and registry["numero"] == item.get("inmetro_registry")
        and registry.get("url") == (
            "https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=" + registry["numero"]
        )
        and registry.get("conferido_em") and sheet.get("origem") == item.get("official_source_url")
    ):
        return False
    for metadata, field, prefix in (
        (sheet, "official_datasheet_file", "official_"),
        (registry, "official_inmetro_file", "inmetro_consulta_"),
    ):
        name = item.get(field)
        if not name or name != metadata.get("arquivo") or not re.fullmatch(prefix + r"[a-z0-9_]+\.pdf", name):
            return False
        path = settings.equipment_assets_path / name
        if not path.is_file() or not metadata.get("sha256"):
            return False
        stat = path.stat()
        if _pdf_digest(path, stat.st_mtime_ns, stat.st_size) != metadata["sha256"]:
            return False
    return True


def _has_catalog_data(item: dict[str, Any]) -> bool:
    """Confere os campos técnicos e, para o lote Aldo, a procedência dos dois PDFs."""
    category = item.get("category")
    specs = item.get("specs") or {}
    if not isinstance(category, str) or category not in _REQUIRED_SPECS or not isinstance(specs, dict):
        return False
    if category == "inverter" and specs.get("inverter_type") not in ("string", "micro", "hybrid"):
        return False
    for field in ("brand", "model_name", "power_label", "official_source_url"):
        if not isinstance(item.get(field), str) or not item[field].strip():
            return False
    for field in _REQUIRED_SPECS[category]:
        if field == "warranty_years" and field not in specs and item.get("provenance"):
            continue
        value = specs.get(field)
        if field == "bifacial":
            if not isinstance(value, bool):
                return False
        elif field in ("dimensions_mm", "cells", "technology", "phase", "ip_rating", "inverter_type"):
            if not isinstance(value, str) or not value.strip():
                return False
        elif type(value) not in (int, float) or not math.isfinite(value):
            return False
        elif field != "beta_voc" and value <= 0:
            return False
    if "provenance" in item or "official_inmetro_file" in item:
        return _verified_files(item)
    return True


def _format_specs_summary(item: dict[str, Any]) -> list[str]:
    specs = item["specs"]
    if item["category"] == "module":
        return [
            f"Potência Máxima (Pmax STC): {specs['power_wp']} Wp | Eficiência: {specs['efficiency_pct']}%",
            f"Voc: {specs['voc']} V | Vmpp: {specs['vmpp']} V | Isc: {specs['isc']} A | Impp: {specs['imp']} A",
            f"Coeficiente Térmico Voc (β): {specs['beta_voc']} %/°C | Tensão Máx. Sistema: {specs['max_system_voltage_v']} V CC",
            f"Tecnologia: {specs['technology']} | Células: {specs['cells']}",
            f"Dimensões: {specs['dimensions_mm']} | Área: {specs['area_m2']} m² | Peso: {specs['weight_kg']} kg",
            f"Garantia: {specs['warranty_product_years']} anos produto / {specs['warranty_performance_years']} anos geração linear",
        ]
    inv_type_map = {
        "string": "Inversor String On-Grid",
        "micro": "Microinversor MLPE",
        "hybrid": "Inversor Híbrido (On-Grid + Baterias)",
    }
    inv_type = inv_type_map[specs["inverter_type"]]
    return [
        f"Tipo: {inv_type} | Potência Nominal CA: {specs['power_kw']} kW | Eficiência Máx.: {specs['efficiency_pct']}%",
        f"Conexão CA: {specs['phase']} | Tensão Nominal CA: {specs['voltage_v']} V",
        f"Rastreadores MPPT: {specs['mppt_count']} MPPT(s) | Strings/MPPT: {specs['strings_per_mppt']}",
        f"Tensão Máx. Entrada CC: {specs['max_dc_voltage_v']} V | Faixa MPPT: {specs['mppt_min_v']}–{specs['mppt_max_v']} V",
        f"Potência Máx. Fotovoltaica (CC): {specs['max_dc_kwp']} kWp | Corrente Máx. por MPPT: {specs['max_input_current_a']} A",
        f"Grau de Proteção: {specs['ip_rating']}"
        + (f" | Garantia Padrão: {specs['warranty_years']} anos" if "warranty_years" in specs else ""),
    ]


def _generate_reference_pdf(title: str, subtitle: str, lines: list[str]) -> bytes:
    """Gera um PDF técnico limpo de referência para equipamentos ou registros INMETRO."""
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    w, h = A4

    # Faixa superior Solar Tech
    pdf.setFillColor(colors.HexColor("#0F172A"))
    pdf.rect(0, h - 88, w, 88, stroke=0, fill=1)
    pdf.setFillColor(colors.HexColor("#F59E0B"))
    pdf.rect(0, h - 92, w, 4, stroke=0, fill=1)

    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(42, h - 42, title[:78])
    pdf.setFont("Helvetica", 9.5)
    pdf.setFillColor(colors.HexColor("#CBD5E1"))
    pdf.drawString(42, h - 64, subtitle[:96])

    pdf.setFillColor(colors.HexColor("#0F172A"))
    y = h - 126

    for ln in lines:
        if y < 68:
            pdf.showPage()
            y = h - 56
        if ln.startswith("##"):
            y -= 8
            pdf.setFont("Helvetica-Bold", 11)
            pdf.setFillColor(colors.HexColor("#0F172A"))
            pdf.drawString(42, y, ln.removeprefix("##").strip())
            pdf.setStrokeColor(colors.HexColor("#E2E8F0"))
            pdf.line(42, y - 5, w - 42, y - 5)
            y -= 20
        else:
            pdf.setFont("Helvetica", 9.5)
            pdf.setFillColor(colors.HexColor("#334155"))
            for wrapped in textwrap.wrap(ln, width=88) or [""]:
                pdf.drawString(48, y, wrapped)
                y -= 15

    pdf.setFont("Helvetica", 8)
    pdf.setFillColor(colors.HexColor("#64748B"))
    pdf.drawString(
        42,
        36,
        "AutoSolar IA — Biblioteca Sincronizada de Equipamentos e Registros INMETRO (Portaria 140/2022).",
    )
    pdf.showPage()
    pdf.save()
    return buf.getvalue()


def _catalog_key(category: str, brand: str, name: str) -> tuple[str, str, str]:
    # Aceita código puro ou nome de exibição. Preserva sufixos e tensão de variantes.
    brand, name = brand.strip().casefold(), name.strip().casefold()
    if category == "inverter":
        name = name.removeprefix(brand + " ")
        name = re.sub(r" \(\d+(?:[.,]\d+)? kw\)$", "", name)
    return category, brand, name


def sync_suppliers_equipment_library(db: Session) -> dict[str, Any]:
    """
    Sincroniza de forma idempotente a biblioteca global com os equipamentos mais usados
    dos grandes fornecedores solares do Brasil, vinculando datasheets PDF oficiais
    baixados em /backend/assets/equipamentos e registros INMETRO.
    """
    if db.get_bind().dialect.name == "postgresql":
        db.connection().exec_driver_sql("SET LOCAL app.catalog_sync = 'on'")
    base_dir = settings.equipment_assets_path
    base_dir.mkdir(parents=True, exist_ok=True)

    existing_globals = (
        db.execute(select(EquipmentDocument).where(EquipmentDocument.integrador_id.is_(None)))
        .scalars()
        .all()
    )
    existing_by_key: dict[tuple[str, str, str], EquipmentDocument] = {
        _catalog_key(doc.category, doc.brand, doc.model_name): doc for doc in existing_globals
    }

    newly_added = 0
    updated = 0
    official_datasheets_count = 0

    catalog = [item for item in ALL_SYNCED_EQUIPMENT if _has_catalog_data(item)]
    for item in catalog:
        category = item["category"]
        brand = item["brand"]
        model_name = item["model_name"]
        power_label = item["power_label"]
        inmetro_registry = item.get("inmetro_registry") or ""
        specs = dict(item.get("specs") or {})
        if item.get("provenance") and _verified_files(item):
            specs["inmetro_status"] = item["provenance"]["inmetro"]["status"]
        suppliers = list(item.get("suppliers") or [])
        is_popular = bool(item.get("is_popular", False))
        popularity_rank = int(item.get("popularity_rank", 999))
        official_source_url = item.get("official_source_url")

        key = _catalog_key(category, brand, model_name)
        doc = existing_by_key.get(key)
        if (
            doc and (doc.inmetro_filename or "").startswith("inmetro_consulta_")
            and not item.get("official_inmetro_file")
        ):
            continue

        slug = _slugify(f"{category}_{model_name}")
        official_file = item.get("official_datasheet_file")

        # Prioriza PDF oficial do fabricante presente no repositório; gera ficha técnica completa como fallback
        if official_file and (base_dir / official_file).is_file():
            ds_file = official_file
            ds_source_type = "official_pdf"
            official_datasheets_count += 1
        else:
            ds_file = f"datasheet_{slug}.pdf"
            ds_source_type = "reference"
            ds_path = base_dir / ds_file
            if not ds_path.exists():
                ds_bytes = _generate_reference_pdf(
                    title=f"DATASHEET TÉCNICO — {model_name}",
                    subtitle=f"Fabricante: {brand} · Potência: {power_label}",
                    lines=[
                        "## Especificações Elétricas e Mecânicas",
                        *_format_specs_summary(item),
                        "## Principais Distribuidores no Brasil",
                        ", ".join(suppliers) if suppliers else "Rede Nacional de Distribuidores Solares",
                        "## Conformidade Normativa (Brasil)",
                        "Ficha de referência. Verificar dados e certificações aplicáveis com o fabricante.",
                        *(
                            [f"Referência oficial do fabricante: {official_source_url}"]
                            if official_source_url
                            else []
                        ),
                    ],
                )
                ds_path.write_bytes(ds_bytes)

        inm_file = item.get("official_inmetro_file") or f"inmetro_{slug}.pdf"
        inm_path = base_dir / inm_file
        # Mantenha o link legado mesmo em instalações sem os anexos da biblioteca.
        if not item.get("official_inmetro_file") and not inm_path.is_file():
            inm_path.write_bytes(_generate_reference_pdf(
                title="VERIFICAÇÃO DOCUMENTAL INMETRO",
                subtitle="Guia de conferência. Não constitui certificado nem comprova registro.",
                lines=[f"Fabricante: {brand}", f"Modelo: {model_name}",
                       "Verifique o enquadramento nas Portarias 140/2022 e 515/2023.",
                       "Consulte o cadastro oficial, confira o modelo e a validade e anexe o PDF oficial."],
            ))
        if doc is None:
            doc = EquipmentDocument(
                integrador_id=None,
                category=category,
                brand=brand,
                model_name=model_name,
                power_label=power_label,
                inmetro_registry=inmetro_registry,
                datasheet_filename=ds_file,
                datasheet_url=f"/equipment-assets/{ds_file}",
                inmetro_filename=inm_file,
                inmetro_url=f"/equipment-assets/{inm_file}",
                specs_json=specs,
                suppliers_json=suppliers,
                is_popular=is_popular,
                popularity_rank=popularity_rank,
                datasheet_source_type=ds_source_type,
                official_source_url=official_source_url,
            )
            db.add(doc)
            existing_by_key[key] = doc
            newly_added += 1
        else:
            if item.get("provenance"):
                suppliers = list(dict.fromkeys([*(doc.suppliers_json or []), *suppliers]))
                specs = {**(doc.specs_json or {}), **specs}
            doc.brand = brand
            doc.power_label = power_label
            doc.inmetro_registry = inmetro_registry
            doc.datasheet_filename = ds_file
            doc.datasheet_url = f"/equipment-assets/{ds_file}"
            doc.inmetro_filename = inm_file
            doc.inmetro_url = f"/equipment-assets/{inm_file}"
            doc.specs_json = specs
            doc.suppliers_json = suppliers
            doc.is_popular = is_popular
            doc.popularity_rank = popularity_rank
            doc.datasheet_source_type = ds_source_type
            doc.official_source_url = official_source_url
            updated += 1

    # Remove registros globais legados sem especificações técnicas substituídos pelo catálogo sincronizado
    # Preserve também uma entrada anterior se a revisão ainda estiver incompleta.
    synced_keys = {
        _catalog_key(item["category"], item.get("brand", ""), item["model_name"])
        for item in ALL_SYNCED_EQUIPMENT
        if item.get("category") and isinstance(item.get("model_name"), str)
    }
    for key, doc in existing_by_key.items():
        if key not in synced_keys and not (doc.specs_json or {}):
            db.delete(doc)

    # Confirme a posse sob lock até o commit, mesmo após atraso no heartbeat.
    if owner := db.info.get("sync_owner"):
        from app.services.quota_service import renew_global_sync_lock
        if not renew_global_sync_lock(db, owner):
            raise HTTPException(409, "Posse da sincronização expirada. Tente novamente.")
    db.commit()

    total_modules = sum(1 for x in catalog if x["category"] == "module")
    total_inverters = sum(1 for x in catalog if x["category"] == "inverter")

    return {
        "total_synced": len(catalog),
        "total_modules": total_modules,
        "total_inverters": total_inverters,
        "official_datasheets_count": official_datasheets_count,
        "newly_added": newly_added,
        "updated": updated,
        "suppliers_count": len(MAJOR_BRAZILIAN_SUPPLIERS),
        "suppliers": MAJOR_BRAZILIAN_SUPPLIERS,
    }


def ensure_default_equipment_library(db: Session) -> None:
    """Somente inicialização/CLI. Garante que a biblioteca global sincronizada com grandes fornecedores esteja populada e atualizada."""
    existing_globals = (
        db.execute(select(EquipmentDocument).where(EquipmentDocument.integrador_id.is_(None)))
        .scalars()
        .all()
    )
    existing_keys = {
        _catalog_key(doc.category, doc.brand, doc.model_name): doc for doc in existing_globals if doc.specs_json
    }
    if any(not doc.specs_json for doc in existing_globals) or any(
        (doc := existing_keys.get(_catalog_key(item["category"], item.get("brand", ""), item["model_name"]))) is None
        or (item.get("official_inmetro_file") and (
            doc.inmetro_url != f"/equipment-assets/{item['official_inmetro_file']}"
            or doc.datasheet_url != f"/equipment-assets/{item['official_datasheet_file']}"
            or doc.inmetro_filename != item["official_inmetro_file"]
            or doc.datasheet_filename != item["official_datasheet_file"]
            or any(doc.specs_json.get(k) != v for k, v in item["specs"].items())
            or "Aldo Solar" not in (doc.suppliers_json or [])
            or doc.inmetro_registry != item["inmetro_registry"]
        ))
        for item in ALL_SYNCED_EQUIPMENT
        if _has_catalog_data(item)
    ):
        sync_suppliers_equipment_library(db)


MAX_EQUIPMENT_PDF_BYTES = 20 * 1024 * 1024  # 20 MB
MAX_EQUIPMENT_PDF_PAGES = 150


async def save_equipment_pdf(
    upload: UploadFile | None,
    prefix: str,
    *,
    db: Session,
    integrador_id: str | None = None,
) -> tuple[str | None, str | None]:
    if upload is None or not upload.filename:
        return None, None
    from app.core.file_security import read_upload_limited, validate_pdf_bytes

    original = Path(upload.filename).name
    if not original.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail=f"O arquivo '{original}' deve estar no formato PDF (.pdf).",
        )
    raw = await read_upload_limited(upload, MAX_EQUIPMENT_PDF_BYTES)
    validate_pdf_bytes(raw, max_pages=MAX_EQUIPMENT_PDF_PAGES)
    stored = f"{prefix}_{uuid.uuid4().hex[:10]}_{_slugify(Path(original).stem)}.pdf"
    if integrador_id:
        from urllib.parse import quote
        from app.services.storage_service import build_tenant_storage_key, put_private_bytes

        storage_key = build_tenant_storage_key(
            integrador_id=integrador_id,
            tipo_documento=f"equipamento_{prefix}",
            stored_filename=stored,
        )
        put_private_bytes(db=db, storage_key=storage_key, raw_bytes=raw, content_type="application/pdf")
        return stored, f"/api/v1/storage/asset?key={quote(storage_key, safe='')}"

    target = settings.equipment_assets_path / stored
    target.write_bytes(raw)
    return stored, f"/equipment-assets/{stored}"


def _read_equipment_asset_bytes(asset_url: str | None) -> bytes | None:
    if not asset_url:
        return None
    if asset_url.startswith("/equipment-assets/"):
        filename = asset_url.removeprefix("/equipment-assets/")
        candidate = (settings.equipment_assets_path / filename).resolve()
        try:
            candidate.relative_to(settings.equipment_assets_path.resolve())
        except ValueError:
            return None
        return candidate.read_bytes() if candidate.is_file() else None

    from app.services.storage_service import read_private_file_bytes

    return read_private_file_bytes(asset_url)


def get_accessible_equipment_doc(
    db: Session,
    doc_id: str | None,
    *,
    category: str | None = None,
    integrador_id: str | None = None,
) -> EquipmentDocument | None:
    """Retorna um equipamento da biblioteca global ou do integrador autenticado."""
    if not doc_id:
        return None
    stmt = select(EquipmentDocument).where(EquipmentDocument.id == doc_id)
    if integrador_id:
        stmt = stmt.where(
            or_(
                EquipmentDocument.integrador_id.is_(None),
                EquipmentDocument.integrador_id == integrador_id,
            )
        )
    else:
        stmt = stmt.where(EquipmentDocument.integrador_id.is_(None))
    if category:
        stmt = stmt.where(EquipmentDocument.category == category)
    return db.execute(stmt).scalar_one_or_none()


def match_project_equipment_docs(
    db: Session,
    project: Project,
    module_doc_id: str | None = None,
    inverter_doc_id: str | None = None,
) -> tuple[EquipmentDocument | None, EquipmentDocument | None]:
    """Vincula automaticamente Datasheet e INMETRO priorizando a seleção do Dimensionamento Completo."""

    stmt = (
        select(EquipmentDocument)
        .where(
            or_(
                EquipmentDocument.integrador_id.is_(None),
                EquipmentDocument.integrador_id == project.integrador_id,
            )
        )
        .order_by(EquipmentDocument.popularity_rank.asc())
    )
    all_docs = db.execute(stmt).scalars().all()
    modules = [d for d in all_docs if d.category == "module"]
    inverters = [d for d in all_docs if d.category == "inverter"]

    sizing = project.sizing_details or {}
    hom_cfg = project.homologation_config or {}
    if sizing.get("bom"):
        return (next((d for d in modules if d.id == sizing.get("selected_module_doc_id")),None),
                next((d for d in inverters if d.id == sizing.get("selected_inverter_doc_id")),None))
    effective_mod_id = module_doc_id or hom_cfg.get("module_doc_id") or sizing.get("selected_module_doc_id")
    effective_inv_id = inverter_doc_id or hom_cfg.get("inverter_doc_id") or sizing.get("selected_inverter_doc_id")

    mod_model = str(sizing.get("module_model") or f"{project.module_power_wp}").lower()
    inv_model = (project.inverter_model or "").lower()
    # Remove prefixos como "2x " para fazer match com o equipamento unitário na biblioteca
    inv_model_clean = re.sub(r"^\d+\s*x\s+", "", inv_model).strip()

    matched_mod = next((d for d in modules if effective_mod_id and d.id == effective_mod_id), None)
    if matched_mod is None:
        matched_mod = next(
            (d for d in modules if d.model_name.lower() in mod_model or mod_model in d.model_name.lower()),
            None,
        )
    if matched_mod is None:
        wp_str = str(project.module_power_wp)
        matched_mod = next((d for d in modules if wp_str in d.power_label or wp_str in d.model_name), None)
    if matched_mod is None and modules:
        matched_mod = modules[0]

    matched_inv = next((d for d in inverters if effective_inv_id and d.id == effective_inv_id), None)
    if matched_inv is None:
        matched_inv = next(
            (
                d
                for d in inverters
                if d.model_name.lower() in inv_model_clean or inv_model_clean in d.model_name.lower()
            ),
            None,
        )
    if matched_inv is None:
        matched_inv = next((d for d in inverters if d.brand.lower() in inv_model_clean), None)
    if matched_inv is None and inverters:
        matched_inv = inverters[0]

    return matched_mod, matched_inv


def equipment_documents_linked(
    project: Project, module: EquipmentDocument | None, inverter: EquipmentDocument | None
) -> tuple[bool, bool]:
    from app.services.engineering_validations import active_certificate
    sizing = project.sizing_details or {}
    bom = sizing.get("bom", {})
    exempt = bom.get("values", {}).get("exempt", False) or (sizing.get("inverter_unit_power_kw") or 0) > 75
    module_ready = bool(module and module.datasheet_url and active_certificate(module, sizing.get("module_model")))
    inverter_ready = bool(
        inverter and inverter.datasheet_url
        and (exempt or active_certificate(inverter, project.inverter_model))
        and not bom.get("config", {}).get("inverters")
    )
    return module_ready, inverter_ready


def build_datasheets_and_inmetro_bundle_pdf(
    project: Project,
    module_doc: EquipmentDocument | None,
    inverter_doc: EquipmentDocument | None,
) -> bytes:
    """Gera o arquivo 05_Datasheets_e_Inmetro.pdf mesclando folha de rosto + PDFs oficiais da biblioteca."""
    writer = PdfWriter()

    cover_lines = [
        f"Projeto: {project.code} — Cliente: {project.client_name}",
        f"Concessionária: {project.utility_company} · Potência: {project.system_power_kwp:.2f} kWp / {project.inverter_power_kw:.2f} kW",
        "## 1. Módulo Fotovoltaico Vinculado",
        f"Modelo: {module_doc.model_name if module_doc else 'Não vinculado na biblioteca'}",
        f"Fabricante: {module_doc.brand if module_doc else '-'} · Potência: {module_doc.power_label if module_doc else '-'}",
        f"Registro INMETRO: {module_doc.inmetro_registry if module_doc else 'Pendente'}",
        *(
            [
                f"Arquivo Datasheet: {module_doc.datasheet_filename or '-'} ({'PDF Oficial do Fabricante' if module_doc.datasheet_source_type == 'official_pdf' else 'Ficha Técnica'})",
                f"Arquivo INMETRO: {module_doc.inmetro_filename or '-'}",
            ]
            if module_doc
            else ["Cadastre o PDF na Biblioteca de Equipamentos."]
        ),
        "## 2. Inversor / Microinversor Vinculado",
        f"Modelo: {inverter_doc.model_name if inverter_doc else project.inverter_model}",
        f"Fabricante: {inverter_doc.brand if inverter_doc else '-'} · Potência: {inverter_doc.power_label if inverter_doc else '-'}",
        f"Registro INMETRO: {inverter_doc.inmetro_registry if inverter_doc else 'Pendente'}",
        *(
            [
                f"Arquivo Datasheet: {inverter_doc.datasheet_filename or '-'} ({'PDF Oficial do Fabricante' if inverter_doc.datasheet_source_type == 'official_pdf' else 'Ficha Técnica'})",
                f"Arquivo INMETRO: {inverter_doc.inmetro_filename or '-'}",
            ]
            if inverter_doc
            else ["Cadastre o PDF na Biblioteca de Equipamentos."]
        ),
    ]
    bom = (project.sizing_details or {}).get("bom")
    if bom:
        cover_lines = [line for line in cover_lines if not line.startswith(("Registro INMETRO:", "Arquivo INMETRO:"))]
        cover_lines.extend(["## Enquadramento INMETRO · Portarias 140/2022 e 515/2023",
                            "Inversor · " + bom["values"]["inmetro"],
                            "Referências do catálogo requerem verificação. Anexar certificados oficiais aplicáveis."])
    for doc in (module_doc, inverter_doc):
        if doc and (doc.inmetro_url or "").startswith("/equipment-assets/inmetro_consulta_"):
            cover_lines.append(f"Consulta oficial do registro INMETRO {doc.inmetro_registry} · {doc.model_name}")
    cover_bytes = _generate_reference_pdf(
        title="ANEXO TÉCNICO — DATASHEETS E REGISTROS INMETRO",
        subtitle="Portaria INMETRO nº 140/2022 · Documentação dos Equipamentos Selecionados",
        lines=cover_lines,
    )
    for page in PdfReader(io.BytesIO(cover_bytes)).pages:
        writer.add_page(page)

    max_pages_per_doc = 60
    max_total_pages = 200
    total_pages = len(writer.pages)
    for doc in (module_doc, inverter_doc):
        if doc is None or total_pages >= max_total_pages:
            continue
        for asset_url in (doc.datasheet_url, doc.inmetro_url):
            if (bom and asset_url == doc.inmetro_url and doc.integrador_id is None
                    and (asset_url or "").startswith("/equipment-assets/inmetro_")
                    and not asset_url.startswith("/equipment-assets/inmetro_consulta_")
                    and not (doc.specs_json or {}).get("inmetro_status")):
                continue
            if total_pages >= max_total_pages:
                break
            raw_pdf = _read_equipment_asset_bytes(asset_url)
            if raw_pdf:
                try:
                    reader = PdfReader(io.BytesIO(raw_pdf))
                    for pg in reader.pages[:max_pages_per_doc]:
                        if total_pages >= max_total_pages:
                            break
                        writer.add_page(pg)
                        total_pages += 1
                except Exception:
                    continue

    out_buf = io.BytesIO()
    writer.write(out_buf)
    return out_buf.getvalue()
