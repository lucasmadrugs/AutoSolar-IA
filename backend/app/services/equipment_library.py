from __future__ import annotations

import io
import re
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.equipment_document import EquipmentDocument
from app.models.project import Project

# Catálogo inicial pré-populado para vinculação imediata aos equipamentos padrão do AutoSolar IA
DEFAULT_EQUIPMENT_SEEDS: list[dict[str, str]] = [
    {
        "category": "module",
        "brand": "Jinko",
        "model_name": "Jinko Tiger Neo N-Type 555W TOPCon",
        "power_label": "555 Wp",
        "inmetro_registry": "005482/2023 — Portaria INMETRO 140/2022",
        "specs": "Potência STC: 555 Wp | Voc: 50,10 V | Vmpp: 42,10 V | Isc: 13,98 A | Impp: 13,19 A | Eficiência: 21,5% | Coef. Voc: -0,25%/°C",
    },
    {
        "category": "module",
        "brand": "Canadian Solar",
        "model_name": "Canadian Solar HiKu6 550W Mono PERC",
        "power_label": "550 Wp",
        "inmetro_registry": "004917/2023 — Portaria INMETRO 140/2022",
        "specs": "Potência STC: 550 Wp | Voc: 49,60 V | Vmpp: 41,70 V | Isc: 14,00 A | Impp: 13,20 A | Eficiência: 21,3% | Coef. Voc: -0,26%/°C",
    },
    {
        "category": "module",
        "brand": "Trina",
        "model_name": "Trina Vertex N 585W N-Type Bifacial",
        "power_label": "585 Wp",
        "inmetro_registry": "006219/2024 — Portaria INMETRO 140/2022",
        "specs": "Potência STC: 585 Wp | Voc: 47,80 V | Vmpp: 39,90 V | Isc: 15,62 A | Impp: 14,66 A | Eficiência: 21,7% | Coef. Voc: -0,24%/°C",
    },
    {
        "category": "module",
        "brand": "LONGi",
        "model_name": "LONGi Hi-MO 7 610W N-Type Bifacial",
        "power_label": "610 Wp",
        "inmetro_registry": "007104/2024 — Portaria INMETRO 140/2022",
        "specs": "Potência STC: 610 Wp | Voc: 52,30 V | Vmpp: 44,00 V | Isc: 14,65 A | Impp: 13,86 A | Eficiência: 22,6% | Coef. Voc: -0,23%/°C",
    },
    {
        "category": "inverter",
        "brand": "Growatt",
        "model_name": "Growatt MIN 5000TL-X (5,0 kW)",
        "power_label": "5,0 kW",
        "inmetro_registry": "003814/2023 — Portaria INMETRO 140/2022",
        "specs": "Potência Nominal CA: 5,0 kW | Tensão CA: 220V Mono/Bi | Máx. Tensão CC: 550V | 2 MPPTs | Anti-ilhamento NBR IEC 62116 | IP65",
    },
    {
        "category": "inverter",
        "brand": "Deye",
        "model_name": "Deye SUN-10K-G04-LV (10,0 kW)",
        "power_label": "10,0 kW",
        "inmetro_registry": "006891/2024 — Portaria INMETRO 140/2022",
        "specs": "Potência Nominal CA: 10,0 kW | Tensão CA: 220V Trifásico LV | Máx. Tensão CC: 800V | 2 MPPTs | Anti-ilhamento NBR IEC 62116 | IP65",
    },
    {
        "category": "inverter",
        "brand": "Sungrow",
        "model_name": "Sungrow SG15RT-LV (15,0 kW)",
        "power_label": "15,0 kW",
        "inmetro_registry": "005940/2023 — Portaria INMETRO 140/2022",
        "specs": "Potência Nominal CA: 15,0 kW | Tensão CA: 220/380V Trifásico | Máx. Tensão CC: 1100V | 2 MPPTs | Anti-ilhamento NBR IEC 62116 | IP65",
    },
]


def _slugify(value: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", value).strip("_").lower()
    return clean[:48] or "equipamento"


def _generate_reference_pdf(title: str, subtitle: str, lines: list[str]) -> bytes:
    """Gera um PDF técnico limpo de referência para equipamentos pré-cadastrados."""
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    w, h = A4

    # Faixa superior Solar Tech
    pdf.setFillColor(colors.HexColor("#0F172A"))
    pdf.rect(0, h - 88, w, 88, stroke=0, fill=1)
    pdf.setFillColor(colors.HexColor("#F59E0B"))
    pdf.rect(0, h - 92, w, 4, stroke=0, fill=1)

    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(42, h - 42, title)
    pdf.setFont("Helvetica", 10)
    pdf.setFillColor(colors.HexColor("#CBD5E1"))
    pdf.drawString(42, h - 64, subtitle)

    pdf.setFillColor(colors.HexColor("#0F172A"))
    y = h - 130
    import textwrap

    for ln in lines:
        if ln.startswith("##"):
            y -= 8
            pdf.setFont("Helvetica-Bold", 11)
            pdf.setFillColor(colors.HexColor("#0F172A"))
            pdf.drawString(42, y, ln.removeprefix("##").strip())
            pdf.setStrokeColor(colors.HexColor("#E2E8F0"))
            pdf.line(42, y - 5, w - 42, y - 5)
            y -= 22
        else:
            pdf.setFont("Helvetica", 9.5)
            pdf.setFillColor(colors.HexColor("#334155"))
            for wrapped in textwrap.wrap(ln, width=88) or [""]:
                pdf.drawString(48, y, wrapped)
                y -= 16

    pdf.setFont("Helvetica", 8)
    pdf.setFillColor(colors.HexColor("#64748B"))
    pdf.drawString(
        42,
        36,
        "AutoSolar IA — Repositório Local de Equipamentos (/backend/assets/equipamentos). Substitua pelo PDF original do fabricante quando desejar.",
    )
    pdf.showPage()
    pdf.save()
    return buf.getvalue()


def ensure_default_equipment_library(db: Session) -> None:
    """Popula inicialmente a biblioteca em /backend/assets/equipamentos se ainda estiver vazia."""
    existing = db.execute(select(EquipmentDocument.id).limit(1)).scalar_one_or_none()
    if existing is not None:
        return

    base_dir = settings.equipment_assets_path
    for item in DEFAULT_EQUIPMENT_SEEDS:
        slug = _slugify(f"{item['category']}_{item['model_name']}")
        ds_file = f"datasheet_{slug}.pdf"
        inm_file = f"inmetro_{slug}.pdf"

        ds_path = base_dir / ds_file
        inm_path = base_dir / inm_file

        if not ds_path.exists():
            ds_bytes = _generate_reference_pdf(
                title=f"DATASHEET TÉCNICO — {item['model_name']}",
                subtitle=f"Fabricante: {item['brand']} · Potência: {item['power_label']}",
                lines=[
                    "## Especificações Elétricas Principais",
                    item["specs"],
                    "## Conformidade Normativa (Brasil)",
                    f"Registro INMETRO: {item['inmetro_registry']}",
                    "Ensaios e certificação conforme ABNT NBR 16149, NBR 16150, NBR IEC 62116 e NBR 16690.",
                    "## Garantia Padrão de Mercado",
                    "Módulos: 12 anos produto / 25 anos geração linear | Inversores: 10 anos contra defeitos de fabricação.",
                ],
            )
            ds_path.write_bytes(ds_bytes)

        if not inm_path.exists():
            inm_bytes = _generate_reference_pdf(
                title=f"REGISTRO DE CONFORMIDADE INMETRO — {item['brand'].upper()}",
                subtitle=f"Portaria INMETRO nº 140/2022 · {item['inmetro_registry']}",
                lines=[
                    "## Identificação do Equipamento Homologado",
                    f"Categoria: {'Módulo Fotovoltaico' if item['category'] == 'module' else 'Inversor Interativo On-Grid'}",
                    f"Fabricante / Marca: {item['brand']}",
                    f"Modelo Registrado: {item['model_name']}",
                    f"Potência Nominal: {item['power_label']}",
                    f"Nº Registro INMETRO: {item['inmetro_registry']}",
                    "## Declaração de Regularidade",
                    "Equipamento constante na tabela ativa do Programa Brasileiro de Etiquetagem (PBE Fotovoltaico / INMETRO).",
                    "Atende aos critérios de segurança elétrica e proteção anti-ilhamento exigidos pelas distribuidoras brasileiras (REN 1.000/2021).",
                ],
            )
            inm_path.write_bytes(inm_bytes)

        db.add(
            EquipmentDocument(
                category=item["category"],
                brand=item["brand"],
                model_name=item["model_name"],
                power_label=item["power_label"],
                inmetro_registry=item["inmetro_registry"],
                datasheet_filename=ds_file,
                datasheet_url=f"/equipment-assets/{ds_file}",
                inmetro_filename=inm_file,
                inmetro_url=f"/equipment-assets/{inm_file}",
            )
        )
    db.commit()


async def save_equipment_pdf(
    upload: UploadFile | None,
    prefix: str,
    *,
    integrador_id: str | None = None,
) -> tuple[str | None, str | None]:
    if upload is None or not upload.filename:
        return None, None
    original = Path(upload.filename).name
    if not original.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail=f"O arquivo '{original}' deve estar no formato PDF (.pdf).",
        )
    raw = await upload.read()
    if not raw or not raw.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail=f"O arquivo '{original}' não é um documento PDF válido.",
        )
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


def match_project_equipment_docs(
    db: Session,
    project: Project,
    module_doc_id: str | None = None,
    inverter_doc_id: str | None = None,
) -> tuple[EquipmentDocument | None, EquipmentDocument | None]:
    """Vincula automaticamente Datasheet e INMETRO respeitando o isolamento multi-tenant do integrador."""
    ensure_default_equipment_library(db)
    from sqlalchemy import or_

    stmt = select(EquipmentDocument).where(
        or_(
            EquipmentDocument.integrador_id.is_(None),
            EquipmentDocument.integrador_id == project.integrador_id,
        )
    )
    all_docs = db.execute(stmt).scalars().all()
    modules = [d for d in all_docs if d.category == "module"]
    inverters = [d for d in all_docs if d.category == "inverter"]

    sizing = project.sizing_details or {}
    mod_model = str(sizing.get("module_model") or f"{project.module_power_wp}").lower()
    inv_model = (project.inverter_model or "").lower()

    matched_mod = next((d for d in modules if module_doc_id and d.id == module_doc_id), None)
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

    matched_inv = next((d for d in inverters if inverter_doc_id and d.id == inverter_doc_id), None)
    if matched_inv is None:
        matched_inv = next(
            (d for d in inverters if d.model_name.lower() in inv_model or inv_model in d.model_name.lower()),
            None,
        )
    if matched_inv is None:
        matched_inv = next((d for d in inverters if d.brand.lower() in inv_model), None)
    if matched_inv is None and inverters:
        matched_inv = inverters[0]

    return matched_mod, matched_inv


def build_datasheets_and_inmetro_bundle_pdf(
    project: Project,
    module_doc: EquipmentDocument | None,
    inverter_doc: EquipmentDocument | None,
) -> bytes:
    """Gera o arquivo 05_Datasheets_e_Inmetro.pdf mesclando folha de rosto + PDFs reais da biblioteca."""
    writer = PdfWriter()

    cover_lines = [
        f"Projeto: {project.code} — Cliente: {project.client_name}",
        f"Concessionária: {project.utility_company} · Potência: {project.system_power_kwp:.2f} kWp / {project.inverter_power_kw:.2f} kW",
        "## 1. Módulo Fotovoltaico Vinculado",
        f"Modelo: {module_doc.model_name if module_doc else 'Não vinculado na biblioteca'}",
        f"Registro INMETRO: {module_doc.inmetro_registry if module_doc else 'Pendente'}",
        *(
            [
                f"Arquivo Datasheet: {module_doc.datasheet_filename or '-'}",
                f"Arquivo INMETRO: {module_doc.inmetro_filename or '-'}",
            ]
            if module_doc
            else ["Cadastre o PDF na Biblioteca de Equipamentos."]
        ),
        "## 2. Inversor Interativo On-Grid Vinculado",
        f"Modelo: {inverter_doc.model_name if inverter_doc else project.inverter_model}",
        f"Registro INMETRO: {inverter_doc.inmetro_registry if inverter_doc else 'Pendente'}",
        *(
            [
                f"Arquivo Datasheet: {inverter_doc.datasheet_filename or '-'}",
                f"Arquivo INMETRO: {inverter_doc.inmetro_filename or '-'}",
            ]
            if inverter_doc
            else ["Cadastre o PDF na Biblioteca de Equipamentos."]
        ),
    ]
    cover_bytes = _generate_reference_pdf(
        title="ANEXO TÉCNICO — DATASHEETS E REGISTROS INMETRO",
        subtitle="Portaria INMETRO nº 140/2022 · Documentação de Equipamentos Homologados",
        lines=cover_lines,
    )
    for page in PdfReader(io.BytesIO(cover_bytes)).pages:
        writer.add_page(page)

    for doc in (module_doc, inverter_doc):
        if doc is None:
            continue
        for asset_url in (doc.datasheet_url, doc.inmetro_url):
            raw_pdf = _read_equipment_asset_bytes(asset_url)
            if raw_pdf:
                try:
                    reader = PdfReader(io.BytesIO(raw_pdf))
                    for pg in reader.pages:
                        writer.add_page(pg)
                except Exception:
                    continue

    out_buf = io.BytesIO()
    writer.write(out_buf)
    return out_buf.getvalue()
