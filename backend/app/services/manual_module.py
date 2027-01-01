"""Ficha declarada pela integradora. Nenhum dado entra no catálogo global."""
import re

from fastapi import HTTPException

# Critério de consistência do cadastro em STC, não tolerância de fabricação.
POWER_TOLERANCE_PERCENT = 2
ZIP_PATH = "Anexos/modulo_integrador/datasheet.pdf"
ORIGIN = "Cadastrado pelo integrador"


def validate_specs(brand: str, model: str, data: dict) -> dict:
    for value, label, limit in ((brand, "fabricante", 100), (model, "modelo/código exato", 180)):
        if (not value or len(value) > limit or not value.isprintable()
                or not value[0].isalnum() or value.casefold() in {"n/a", "não informado", "genérico", "sem código"}):
            raise HTTPException(422, f"Confira {label} do módulo.")
    # A potência ou a descrição comercial sozinhas não identificam a variante.
    code = re.sub(r"(?<![\w-])\d+\s*wp?\b", "", model, flags=re.I)
    if not any(c.isalpha() for c in code) or not any(c.isdigit() for c in code):
        raise HTTPException(422, "Informe o código exato do módulo conforme o datasheet.")

    def number(key, label, *, negative=False, integer=False):
        v = data.get(key)
        if (type(v) not in (float, int) or not -1000000 < v < 1000000
                or (v >= 0 if negative else v <= 0) or (integer and int(v) != v)):
            raise HTTPException(422, f"Confira {label} do módulo no datasheet.")
        return int(v) if integer else v

    power = number("power_wp", "potência nominal (Wp)", integer=True)
    if not 330 <= power <= 750:
        raise HTTPException(422, "Potência do módulo fora da faixa de dimensionamento de 330 a 750 Wp.")
    length = number("length_mm", "comprimento (mm)")
    width = number("width_mm", "largura (mm)")
    thickness = number("thickness_mm", "espessura (mm)")
    area = length * width / 1_000_000
    if area <= power / 1000 or thickness >= min(length, width):
        raise HTTPException(422, "Confira comprimento, largura e espessura em mm e potência em Wp.")
    voc, vmp = number("voc", "Voc"), number("vmpp", "Vmp")
    isc, imp = number("isc", "Isc"), number("imp", "Imp")
    if voc <= vmp:
        raise HTTPException(422, "Voc deve ser maior que Vmp.")
    if isc <= imp:
        raise HTTPException(422, "Isc deve ser maior que Imp.")
    if abs(power - vmp * imp) > power * POWER_TOLERANCE_PERCENT / 100 + 1e-9:
        raise HTTPException(422, f"Confira potência, Vmp e Imp em STC. Tolerância de {POWER_TOLERANCE_PERCENT}% entre Wp e Vmp × Imp.")
    technology = data.get("technology")
    if not isinstance(technology, str) or not technology.strip() or len(technology) > 100:
        raise HTTPException(422, "Informe a tecnologia do módulo.")
    specs = dict(
        power_wp=power, voc=voc, vmpp=vmp, isc=isc, imp=imp, technology=technology.strip(),
        length_mm=length, width_mm=width, thickness_mm=thickness,
        dimensions_mm=f"{length} × {width} × {thickness} mm", area_m2=area,
        efficiency_pct=round(power / (area * 10), 2), weight_kg=number("weight_kg", "peso (kg)"),
        warranty_product_years=number("warranty_product_years", "garantia de produto (anos)", integer=True),
        beta_voc=number("beta_voc", "coeficiente de Voc", negative=True),
        alpha_isc=number("alpha_isc", "coeficiente de Isc"),
        gamma_pmax=number("gamma_pmax", "coeficiente de Pmax", negative=True),
    )
    if "beta_vmp" in data:
        specs["beta_vmp"] = number("beta_vmp", "coeficiente de Vmp", negative=True)
    for key in ("beta_voc", "alpha_isc", "gamma_pmax", "beta_vmp"):
        if abs(specs.get(key, 0)) >= 1:
            raise HTTPException(422, f"Confira o coeficiente {key} em %/°C. Fora da faixa suportada.")
    return specs


def valid_sheet(doc, tenant: str) -> bool:
    """Não aceita upload legado incompleto nem referência de outra empresa."""
    from app.services.storage_service import build_tenant_storage_key, extract_storage_key_from_ref

    if not (tenant and doc.integrador_id == tenant and doc.category == "module"
            and doc.datasheet_source_type == "custom_upload"
            and re.fullmatch(r"datasheet_[0-9a-f]{32}\.pdf", doc.datasheet_filename or "")):
        return False
    expected = build_tenant_storage_key(integrador_id=tenant, tipo_documento="equipamento_datasheet",
                                        stored_filename=doc.datasheet_filename)
    specs = doc.specs_json or {}
    if (extract_storage_key_from_ref(doc.datasheet_url) != expected
            or not re.fullmatch(r"[a-f0-9]{64}", str(specs.get("datasheet_sha256", "")))):
        return False
    try:
        validated = validate_specs(doc.brand, doc.model_name, specs)
    except HTTPException:
        return False
    return all(specs.get(k) == v for k, v in validated.items())


def selected_sheet(doc, project) -> bool:
    sizing = project.sizing_details or {}
    return bool(doc and doc.integrador_id and valid_sheet(doc, project.integrador_id)
                and sizing.get("selected_module_doc_id") == doc.id
                and sizing.get("module_brand") == doc.brand and sizing.get("module_model") == doc.model_name
                and project.module_power_wp == doc.specs_json["power_wp"])
