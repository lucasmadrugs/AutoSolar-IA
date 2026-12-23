"""Contrato do módulo para a prévia, o índice e os artefatos do dossiê."""

from fastapi import HTTPException

from . import COMPENSATION, PRINT, SHEET, compensation, lists, printing, workbook
from .mapping import map_inputs

REVIEW = "Modelo Energisa · conferir com o responsável técnico antes de assinar."
ALERTS = [
    "Mantenha macros desabilitadas. A consulta automática foi desativada, mas o VBA original contém RefreshAll.",
    "SOLICITACAO E19 usa a menor potência entre módulos e inversor, apesar do rótulo kWp. Confira CONFIG U34.",
    "Prancha de estudo. Conferir circuitos, trifilar, planta, vista frontal e proteção com o RT. Sem assinatura ou protocolo automático.",
]


def files_for(cfg):
    names = {"official_sheet": SHEET, "official_print": PRINT}
    if cfg.credit_allocations:
        names["official_compensation"] = COMPENSATION
    return names


def evaluate(project, cfg, protocol, calc, strings, mod_doc, inv_doc):
    protocol["form_options"] = {"declarations": lists()["declaracoes"], "filenames": files_for(cfg)}
    if not cfg.official_forms:
        return
    protocol["official_forms"] = cfg.official_forms
    protocol["apto_para_protocolo"] = False
    cells, errors = map_inputs(project, cfg, protocol["sigla_distribuidora"])
    if (
        calc.ac_breaker_rating_a != project.breaker_rating_a
        or calc.ac_breaker_rating_a > calc.ac_ampacity_corrected_a
        or calc.dc_design_current_a > calc.dc_ampacity_corrected_a
        or calc.ac_cable_section_mm2 != project.ac_cable_section_mm2
        or calc.dc_cable_section_mm2 != project.dc_cable_section_mm2
    ):
        errors.append("Energisa · confira disjuntores e ampacidades dos cabos no memorial e na prancha.")
    bom = ((project.sizing_details or {}).get("bom") or {}).get("values", {})
    for doc, brand, model, kind in ((mod_doc, "D31", "G31", "módulo"), (inv_doc, "D46", "G46", "inversor")):
        manufacturer = cells[10][brand].split(" - ", 1)[-1].strip().upper()
        expected = cells[10][model].split(" - ", 1)[-1].strip().upper()
        if (
            not doc
            or not doc.brand.strip()
            or doc.model_name.strip().upper() != expected
            or not (
                manufacturer == doc.brand.strip().upper()
                or manufacturer.startswith(doc.brand.strip().upper() + " ")
            )
        ):
            errors.append(
                f"Energisa · confira fabricante e modelo do {kind} na ficha vinculada e no catálogo da planilha."
            )
    if bom:
        if (
            bom.get("breaker") != project.breaker_rating_a
            or bom.get("ac_section") != project.ac_cable_section_mm2
            or bom.get("dc_section") != project.dc_cable_section_mm2
            or (bom.get("dc_breaker") or 0) > calc.dc_ampacity_corrected_a
        ):
            errors.append(
                "Energisa · cabos ou proteção da lista de materiais incompatíveis com o dimensionamento."
            )
        if any(a["code"] in ("ac_drop", "dc_drop") for a in project.sizing_details["bom"].get("alerts", [])):
            errors.append("Energisa · revise a queda de tensão sinalizada no dimensionamento.")
        if not project.sizing_details.get("mppt_current_compatible"):
            errors.append("Energisa · confira a corrente por MPPT no dimensionamento.")
    if (
        not strings
        or sum(t.modules_in_series for t in strings) != project.module_count
        or any(
            not (bom.get("mppt_min_v", 0) <= t.estimated_vmpp_v <= bom.get("mppt_max_v", 0)) for t in strings
        )
    ):
        errors.append("Energisa · confira módulos e tensão de cada string na faixa MPPT do inversor.")
    if not calc.voc_within_limit or not calc.power_within_limit:
        errors.append("Energisa · reveja tensão CC e potência disponível.")
    protocol["bloqueios_exportacao"].extend(errors)
    protocol["alertas_normativos"] = [
        x for x in protocol["alertas_normativos"] if not x.startswith("Anexos I, II e III genéricos")
    ] + ALERTS
    if len(cfg.credit_allocations) > 6:
        protocol["alertas_normativos"].append(
            "Anexo III · continuação após seis UCs por folha. Confirme aceitação com a Energisa."
        )
    protocol["entregaveis"] = {
        title: (
            "não aplicável"
            if title.startswith("Anexo III") and not cfg.credit_allocations
            else ("pendente" if protocol["bloqueios_exportacao"] else "modelo oficial para revisão")
        )
        if title.startswith("Anexo ")
        else value
        for title, value in protocol["entregaveis"].items()
    }


def package(items, cfg):
    from app.schemas.homologation import DossierPackageFileItem

    labels = {
        "official_sheet": "Orçamento e memorial · Excel",
        "official_print": "Orçamento e memorial · impressão",
        "official_compensation": "Anexo III · compensação",
    }
    return [
        DossierPackageFileItem(
            filename=name,
            title=labels[key],
            file_type="XLSM" if key == "official_sheet" else "PDF",
            status="warning",
            note=REVIEW,
        )
        for key, name in files_for(cfg).items()
    ] + items[2:]


def generate(project, cfg, code, key=None):
    from app.services.canonical_source import resolve_energisa_effective_forms

    eff_cfg = resolve_energisa_effective_forms(project, cfg)
    if not eff_cfg.official_forms or (key and key not in files_for(eff_cfg)):
        raise HTTPException(422, "Anexo oficial não aplicável a esta configuração.")
    cells, errors = map_inputs(project, eff_cfg, code)
    if errors:
        raise HTTPException(422, " ".join(errors))
    result = {}
    if key != "official_compensation":
        data = workbook.fill(cells)
        result[SHEET] = data
        if key != "official_sheet":
            result[PRINT] = printing.render(data, workbook.pages_for(cells), cells)
    if eff_cfg.credit_allocations and key in (None, "official_compensation"):
        result[COMPENSATION] = compensation.generate(project, eff_cfg)
    if key:
        name = files_for(eff_cfg)[key]
        return name, result[name]
    return result


def ordered(specs, cfg):
    updated = [("01", "Orçamento, relação de carga, memorial e diagrama Energisa", PRINT), *specs[2:]]
    if cfg.credit_allocations:
        updated.append(("08", "Anexo III · Sistema de compensação", COMPENSATION))
    return updated
