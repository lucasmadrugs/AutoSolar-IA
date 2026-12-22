from __future__ import annotations

import io
import re
import textwrap
import uuid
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


def _format_specs_summary(item: dict[str, Any]) -> list[str]:
    specs = item.get("specs") or {}
    if item["category"] == "module":
        return [
            f"Potência Máxima (Pmax STC): {specs.get('power_wp', '-')} Wp | Eficiência: {specs.get('efficiency_pct', '-')}%",
            f"Voc: {specs.get('voc', '-')} V | Vmpp: {specs.get('vmpp', '-')} V | Isc: {specs.get('isc', '-')} A | Impp: {specs.get('imp', '-')} A",
            f"Coeficiente Térmico Voc (β): {specs.get('beta_voc', -0.25)} %/°C | Tensão Máx. Sistema: {specs.get('max_system_voltage_v', 1500)} V CC",
            f"Tecnologia: {specs.get('technology', 'Monocristalino')} | Células: {specs.get('cells', '144')}",
            f"Dimensões: {specs.get('dimensions_mm', '2278 × 1134 × 30 mm')} | Área: {specs.get('area_m2', 2.58)} m² | Peso: {specs.get('weight_kg', 29.0)} kg",
            f"Garantia: {specs.get('warranty_product_years', 12)} anos produto / {specs.get('warranty_performance_years', 25)} anos geração linear",
        ]
    inv_type_map = {
        "string": "Inversor String On-Grid",
        "micro": "Microinversor MLPE",
        "hybrid": "Inversor Híbrido (On-Grid + Baterias)",
    }
    inv_type = inv_type_map.get(str(specs.get("inverter_type", "string")), "Inversor On-Grid")
    return [
        f"Tipo: {inv_type} | Potência Nominal CA: {specs.get('power_kw', '-')} kW | Eficiência Máx.: {specs.get('efficiency_pct', 98.0)}%",
        f"Conexão CA: {specs.get('phase', 'Monofásico/Bifásico 220V')} | Tensão Nominal CA: {specs.get('voltage_v', 220)} V",
        f"Rastreadores MPPT: {specs.get('mppt_count', 2)} MPPT(s) | Strings/MPPT: {specs.get('strings_per_mppt', 1)}",
        f"Tensão Máx. Entrada CC: {specs.get('max_dc_voltage_v', 600)} V | Faixa MPPT: {specs.get('mppt_min_v', 80)}–{specs.get('mppt_max_v', 550)} V",
        f"Potência Máx. Fotovoltaica (CC): {specs.get('max_dc_kwp', '-')} kWp | Corrente Máx. por MPPT: {specs.get('max_input_current_a', 16.0)} A",
        f"Grau de Proteção: {specs.get('ip_rating', 'IP65')} | Garantia Padrão: {specs.get('warranty_years', 10)} anos",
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
    existing_by_key: dict[tuple[str, str], EquipmentDocument] = {
        (doc.category, doc.model_name.strip().lower()): doc for doc in existing_globals
    }

    newly_added = 0
    updated = 0
    official_datasheets_count = 0

    for item in ALL_SYNCED_EQUIPMENT:
        category = item["category"]
        brand = item["brand"]
        model_name = item["model_name"]
        power_label = item["power_label"]
        inmetro_registry = item["inmetro_registry"]
        specs = dict(item.get("specs") or {})
        suppliers = list(item.get("suppliers") or [])
        is_popular = bool(item.get("is_popular", False))
        popularity_rank = int(item.get("popularity_rank", 999))
        official_source_url = item.get("official_source_url")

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

        inm_file = f"inmetro_{slug}.pdf"
        inm_path = base_dir / inm_file
        # Mantenha o link legado mesmo em instalações sem os anexos da biblioteca.
        if not inm_path.is_file():
            inm_path.write_bytes(_generate_reference_pdf(
                title="VERIFICAÇÃO DOCUMENTAL INMETRO",
                subtitle="Guia de conferência. Não constitui certificado nem comprova registro.",
                lines=[f"Fabricante: {brand}", f"Modelo: {model_name}",
                       "Verifique o enquadramento nas Portarias 140/2022 e 515/2023.",
                       "Consulte o cadastro oficial, confira o modelo e a validade e anexe o PDF oficial."],
            ))
        key = (category, model_name.strip().lower())
        doc = existing_by_key.get(key)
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
    synced_keys = {(item["category"], item["model_name"].strip().lower()) for item in ALL_SYNCED_EQUIPMENT}
    for key, doc in existing_by_key.items():
        if key not in synced_keys and not (doc.specs_json or {}):
            db.delete(doc)

    db.commit()

    total_modules = sum(1 for x in ALL_SYNCED_EQUIPMENT if x["category"] == "module")
    total_inverters = sum(1 for x in ALL_SYNCED_EQUIPMENT if x["category"] == "inverter")

    return {
        "total_synced": len(ALL_SYNCED_EQUIPMENT),
        "total_modules": total_modules,
        "total_inverters": total_inverters,
        "official_datasheets_count": official_datasheets_count,
        "newly_added": newly_added,
        "updated": updated,
        "suppliers_count": len(MAJOR_BRAZILIAN_SUPPLIERS),
        "suppliers": MAJOR_BRAZILIAN_SUPPLIERS,
    }


def ensure_default_equipment_library(db: Session) -> None:
    """Garante que a biblioteca global sincronizada com grandes fornecedores esteja populada e atualizada."""
    existing_globals = (
        db.execute(select(EquipmentDocument).where(EquipmentDocument.integrador_id.is_(None)))
        .scalars()
        .all()
    )
    needs_sync = len(existing_globals) < len(ALL_SYNCED_EQUIPMENT) or any(
        not doc.specs_json for doc in existing_globals
    )
    if needs_sync:
        sync_suppliers_equipment_library(db)


MAX_EQUIPMENT_PDF_BYTES = 20 * 1024 * 1024  # 20 MB
MAX_EQUIPMENT_PDF_PAGES = 150


async def save_equipment_pdf(
    upload: UploadFile | None,
    prefix: str,
    *,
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
        put_private_bytes(storage_key=storage_key, raw_bytes=raw, content_type="application/pdf")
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
    ensure_default_equipment_library(db)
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
    ensure_default_equipment_library(db)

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
    """Referências da biblioteca e guias de consulta não são certificados enviados pelo integrador."""
    sizing = project.sizing_details or {}
    bom = sizing.get("bom", {})
    exempt = bom.get("values", {}).get("exempt", False) or (sizing.get("inverter_unit_power_kw") or 0) > 75
    module_ready = bool(module and module.datasheet_url and module.integrador_id and module.inmetro_url)
    inverter_ready = bool(
        inverter and inverter.datasheet_url
        and (exempt or (inverter.integrador_id and inverter.inmetro_url))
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
            if bom and asset_url == doc.inmetro_url and doc.integrador_id is None:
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
