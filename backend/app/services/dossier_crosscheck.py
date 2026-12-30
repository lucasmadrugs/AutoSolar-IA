"""Conferência cruzada automática entre dossiê, EngineeringResult, ART/TRT, proposta, DXF e anexos oficiais."""
from __future__ import annotations

import io
import re
from typing import Any

import ezdxf
from pydantic import BaseModel, Field


class CrossCheckDivergence(BaseModel):
    field: str
    source_a: str
    value_a: str
    source_b: str
    value_b: str
    detail: str


class CrossCheckReport(BaseModel):
    passed: bool
    unverified_fields: list[str] = Field(default_factory=list)
    checked_fields_count: int
    checked_fields: list[str] = Field(default_factory=list)
    divergences: list[CrossCheckDivergence] = Field(default_factory=list)


def _norm(value: Any) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))


def _extract_dxf_text_blob(dxf_bytes: bytes | None) -> str:
    if not dxf_bytes:
        return ""
    try:
        doc = ezdxf.read(io.StringIO(dxf_bytes.decode("utf-8", errors="ignore")))
        chunks: list[str] = []
        for entity in doc.modelspace():
            dxftype = entity.dxftype()
            if dxftype == "TEXT":
                chunks.append(str(entity.dxf.text or ""))
            elif dxftype == "MTEXT":
                chunks.append(str(entity.plain_text() or ""))
        return "\n".join(chunks)
    except Exception:
        return ""


def _fmt_coord_pair(lat: Any, lon: Any) -> str:
    try:
        return f"{float(str(lat).replace(',', '.')):.6f}, {float(str(lon).replace(',', '.')):.6f}"
    except (TypeError, ValueError):
        return ""


def generated_allocations_total(files: dict[str, bytes]) -> float | None:
    """O gerador escreve cada percentual com duas casas e vírgula. O texto fixo usa 100%."""
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError
    from app.services.utility_modules.energisa_anexos import COMPENSATION

    from app.services.utility_modules.neo_gd.documents import LIST
    filename = LIST if LIST in files else COMPENSATION
    if filename not in files:
        return None
    try:
        reader = PdfReader(io.BytesIO(files[filename]))
        values = [float(v.replace(",", ".")) for page in reader.pages
                  for v in re.findall(r"\b(\d{1,3},\d{2})%", page.extract_text() or "")]
    except (PdfReadError, ValueError, KeyError):
        return None
    return round(sum(values), 2) if values else None


def generated_sheet_cells(files):
    """Lê somente XML produzido pelo gerador local. Nenhuma execução de VBA."""
    from io import BytesIO
    from zipfile import BadZipFile, ZipFile
    from xml.etree import ElementTree

    for name, data in files.items():
        if name.lower().endswith(".xlsm"):
            try:
                with ZipFile(BytesIO(data)) as book:
                    sheet = ElementTree.fromstring(book.read("xl/worksheets/sheet6.xml"))
                    return {6: {c.get("r"): c.findtext("{*}v") or c.findtext("{*}is/{*}t")
                                for c in sheet.findall(".//{*}c") if c.get("r") in {"C7", "J15"}}}
            except (BadZipFile, KeyError, ElementTree.ParseError):
                return {}  # planilha presente mas não verificável
    return None


def generated_cpfl_fields(files: dict[str, bytes]) -> dict[str, Any] | None:
    """Lê apenas XML/xlsx gerados localmente para CPFL (E, F e G.1), sem executar macros."""
    from io import BytesIO
    from zipfile import BadZipFile, ZipFile
    from xml.etree import ElementTree
    import openpyxl

    anexo_e_name = "Formul_rio__Anexo_E_-_GED_15303.docx"
    anexo_f_name = "Formul_rio_Anexo_F_-_GED_15303.xlsx"
    anexo_g1_name = "Anexo_G.1_-_Formulário_de_Cadastro_de_Beneficiárias_participantes_do_SCEE.xlsx"
    anexo_g2_name = "GED15303_Anexo_G.2.docx"
    if not any(n in files for n in (anexo_e_name, anexo_f_name, anexo_g1_name, anexo_g2_name)):
        return None
    out: dict[str, Any] = {}
    if anexo_e_name in files:
        try:
            with ZipFile(BytesIO(files[anexo_e_name])) as z:
                root = ElementTree.fromstring(z.read("word/document.xml"))
            blob = "".join(root.itertext())
            out["anexo_e_text"] = blob
        except (BadZipFile, KeyError, ElementTree.ParseError):
            out["anexo_e_error"] = True
    if anexo_f_name in files:
        try:
            wb = openpyxl.load_workbook(BytesIO(files[anexo_f_name]), data_only=False)
            ws = wb["Anexo F - GED 15303"]
            out["anexo_f"] = {
                "uc": str(ws["B6"].value or "").strip(),
                "breaker_a": ws["B27"].value,
                "kwp": ws["D67"].value,
                "inv_kw": ws["D68"].value,
                "inv_model": str(ws["D66"].value or "").strip(),
            }
        except Exception:
            out["anexo_f_error"] = True
    if anexo_g1_name in files:
        try:
            wb = openpyxl.load_workbook(BytesIO(files[anexo_g1_name]), data_only=False)
            ws = wb.active
            vals = []
            for r in range(7, 51):
                for col in ("B", "D"):
                    v = ws[f"{col}{r}"].value
                    if isinstance(v, (int, float)):
                        vals.append(float(v))
            out["anexo_g1"] = {
                "uc": str(ws["B3"].value or "").strip(),
                "sum_pct": round(sum(vals), 2) if vals else 0.0,
                "formula": ws["D51"].value,
            }
        except Exception:
            out["anexo_g1_error"] = True
    if anexo_g2_name in files:
        try:
            with ZipFile(BytesIO(files[anexo_g2_name])) as z:
                root = ElementTree.fromstring(z.read("word/document.xml"))
            out["anexo_g2_text"] = "".join(root.itertext())
        except (BadZipFile, KeyError, ElementTree.ParseError):
            out["anexo_g2_error"] = True
    return out


def run_dossier_crosscheck(
    project: Any,
    dossier: Any,
    eng: Any,
    art_draft: Any,
    proposal: Any,
    *,
    dxf_bytes: bytes | None = None,
    generated_files: dict[str, bytes] | None = None,
    xlsm_cells: dict[int, dict[str, Any]] | None = None,
    overrides: dict[str, dict[str, Any]] | None = None,
) -> CrossCheckReport:
    """Compara automaticamente os 16 conceitos críticos entre fontes/documentos do dossiê."""
    ov = overrides or {}
    art_ov = ov.get("art") or {}
    dxf_ov = ov.get("dxf") or {}
    prop_ov = ov.get("proposal") or {}
    anexo_ov = dict(ov.get("anexo_iii") or {})
    if generated_files is not None:
        if (total := generated_allocations_total(generated_files)) is not None:
            anexo_ov["allocations_sum_pct"] = total
    cpfl_data = generated_cpfl_fields(generated_files) if generated_files is not None else None
    if cpfl_data and cpfl_data.get("anexo_g1"):
        anexo_ov["allocations_sum_pct"] = cpfl_data["anexo_g1"]["sum_pct"]
    md_ov = ov.get("md_solar") or {}

    checked: list[str] = []
    divergences: list[CrossCheckDivergence] = []

    def add_div(field: str, sa: str, va: Any, sb: str, vb: Any, detail: str) -> None:
        divergences.append(
            CrossCheckDivergence(
                field=field,
                source_a=sa,
                value_a=str(va),
                source_b=sb,
                value_b=str(vb),
                detail=detail,
            )
        )

    # As 16 verificações de transcrição são distintas do cotejo com o PDF externo.
    for key in getattr(dossier, "art_differences", []):
        add_div(
            "art_" + key,
            "Projeto",
            "cadastro",
            "PDF externo",
            "divergente",
            "Divergência na ART/TRT. Confira os valores na etapa do responsável técnico.",
        )

    # 1. Titular
    checked.append("client_name")
    canon_name = str(getattr(project, "client_name", "") or "").strip()
    art_name = str(art_ov.get("client_name", getattr(art_draft.client_site, "client_name", "")) or "").strip()
    if canon_name and art_name and _norm(canon_name) != _norm(art_name):
        add_div("client_name", "Projeto", canon_name, "Espelho para emissão", art_name, "Nome do titular diverge entre projeto e espelho de emissão.")

    # 2. CPF/CNPJ
    checked.append("client_document")
    canon_doc = _digits(getattr(project, "client_document", ""))
    art_doc = _digits(art_ov.get("client_document", getattr(art_draft.client_site, "client_document", "")))
    if canon_doc and art_doc and canon_doc != art_doc:
        add_div("client_document", "Projeto", "***divergente***", "Espelho para emissão", "***divergente***", "CPF/CNPJ do titular diverge entre projeto e espelho de emissão.")

    # 3. UC (Dossiê vs DXF / XLSM)
    checked.append("uc_number")
    uc_dossier = str(getattr(dossier, "uc_number", "") or "").strip()
    m = None
    dxf_uc = dxf_ov.get("uc_number")
    if dxf_uc is not None and _digits(uc_dossier) and _digits(dxf_uc) != _digits(uc_dossier):
        add_div("uc_number", "Dossiê/Projeto", uc_dossier, "DXF Unifilar", dxf_uc, "Número da UC no DXF diverge da UC canônica.")
    elif dxf_bytes and uc_dossier:
        blob = _extract_dxf_text_blob(dxf_bytes)
        # Se houver campo UC explícito no DXF com dígitos distintos, acusa divergência
        if blob and _digits(uc_dossier):
            m = re.search(r"\bUC[:\s#]*([0-9]{5,20})\b", blob, re.IGNORECASE)
            if m and _digits(m.group(1)) != _digits(uc_dossier):
                add_div("uc_number", "Dossiê/Projeto", uc_dossier, "DXF Unifilar", m.group(1), "Número da UC no DXF diverge da UC canônica.")

    if xlsm_cells and 6 in xlsm_cells and xlsm_cells[6].get("C7"):
        xlsm_uc = str(xlsm_cells[6]["C7"]).strip()
        if uc_dossier and _digits(uc_dossier) != _digits(xlsm_uc):
            add_div("uc_number", "Dossiê/Projeto", uc_dossier, "XLSM SOLICITACAO!C7", xlsm_uc, "UC na planilha oficial diverge do dossiê.")

    # 4. Endereço
    checked.append("installation_address")
    addr_proj = str(getattr(project, "installation_address", "") or "").strip()
    addr_art = str(art_ov.get("installation_address", getattr(art_draft.client_site, "installation_address", "")) or "").strip()
    if addr_proj and addr_art and _norm(addr_proj) != _norm(addr_art):
        add_div("installation_address", "Projeto", addr_proj, "Espelho para emissão", addr_art, "Endereço da instalação diverge entre projeto e espelho de emissão.")

    # 5. Distribuidora
    checked.append("utility_company")
    util_proj = str(getattr(project, "utility_company", "") or "").strip()
    util_art = str(art_ov.get("utility_company", getattr(art_draft.client_site, "utility_company", "")) or "").strip()
    if util_proj and util_art and _norm(util_proj) != _norm(util_art):
        add_div("utility_company", "Projeto", util_proj, "Espelho para emissão", util_art, "Distribuidora diverge entre projeto e espelho de emissão.")

    # 6. Tensão
    checked.append("grid_voltage")
    if xlsm_cells and 6 in xlsm_cells and xlsm_cells[6].get("J15"):
        xlsm_v = str(xlsm_cells[6]["J15"]).strip()
        proj_v = str(getattr(dossier, "grid_voltage", "") or "").strip()
        if proj_v and xlsm_v and _norm(proj_v) != _norm(xlsm_v):
            add_div("grid_voltage", "Dossiê/Projeto", proj_v, "XLSM SOLICITACAO!J15", xlsm_v, "Tensão da rede diverge.")

    # 7. Ligação e fases
    checked.append("connection_type_and_phases")
    conn_proj = str(getattr(project, "connection_type", "") or "").strip()
    conn_art = str(art_ov.get("connection_type", getattr(art_draft.quantification, "connection_type", "")) or "").strip()
    if conn_proj and conn_art and _norm(conn_proj) != _norm(conn_art):
        add_div("connection_type_and_phases", "Projeto", conn_proj, "Espelho para emissão", conn_art, "Tipo de ligação diverge entre projeto e espelho de emissão.")

    # 8. Disjuntores
    checked.append("breakers")
    brk_eng = int(getattr(eng.ac_circuit, "ac_breaker_rating_a", 0) or 0)
    dos_calcs = getattr(dossier, "calculations", None)
    brk_dos = int(getattr(dos_calcs, "ac_breaker_rating_a", 0) or 0)
    if brk_eng > 0 and brk_dos > 0 and brk_eng != brk_dos:
        add_div("breakers", "EngineeringResult", f"{brk_eng} A", "Dossiê/Memorial", f"{brk_dos} A", "Disjuntor CA diverge entre cálculo único e memorial.")

    # 9. Potência CC (kWp)
    checked.append("system_power_kwp")
    kwp_eng = round(float(getattr(eng, "system_power_kwp", 0.0) or 0.0), 2)
    kwp_art = round(float(art_ov.get("system_power_kwp", getattr(art_draft.quantification, "system_power_kwp", 0.0)) or 0.0), 2)
    if abs(kwp_eng - kwp_art) > 0.01:
        add_div(
            "system_power_kwp",
            "EngineeringResult",
            f"{kwp_eng:.2f} kWp",
            "Espelho para emissão",
            f"{kwp_art:.2f} kWp",
            "Potência instalada CC diverge entre EngineeringResult e espelho de emissão.",
        )

    # 10. Potência CA (kW)
    checked.append("inverter_power_kw")
    kw_eng = round(float(getattr(eng, "inverter_power_kw", 0.0) or 0.0), 2)
    kw_art = round(float(art_ov.get("inverter_power_kw", getattr(art_draft.quantification, "inverter_power_kw", 0.0)) or 0.0), 2)
    if abs(kw_eng - kw_art) > 0.01:
        add_div(
            "inverter_power_kw",
            "EngineeringResult",
            f"{kw_eng:.2f} kW",
            "Espelho para emissão",
            f"{kw_art:.2f} kW",
            "Potência nominal CA diverge entre EngineeringResult e espelho de emissão.",
        )

    # 11. Equipamentos (modelos)
    checked.append("equipment_models")
    inv_eng = str(getattr(eng.equipment, "inverter_model", "") or "")
    inv_art = str(art_ov.get("inverter_model", getattr(art_draft.quantification, "inverter_model", "")) or "")
    if inv_eng and inv_art and _norm(inv_eng) != _norm(inv_art):
        add_div("equipment_models", "EngineeringResult", inv_eng, "Espelho para emissão", inv_art, "Modelo de inversor diverge entre EngineeringResult e espelho de emissão.")

    # 12. Strings
    checked.append("strings")
    total_mod_eng = int(getattr(eng.equipment, "module_count", 0) or 0)
    sum_strings = sum(int(s.modules_in_series) for s in (getattr(eng, "strings", None) or []))
    if total_mod_eng > 0 and sum_strings > 0 and sum_strings != total_mod_eng:
        add_div("strings", "EngineeringResult.equipment", total_mod_eng, "EngineeringResult.strings", sum_strings, "Soma de módulos nas strings diverge do total do projeto.")

    # 13. ART / RT
    checked.append("art_rt")
    rt_name = str(getattr(art_draft.responsible, "engineer_name", "") or "").strip()
    if "engineer_name" in art_ov and _norm(art_ov["engineer_name"]) != _norm(rt_name):
        add_div("art_rt", "Perfil Técnico", rt_name, "Espelho para emissão", art_ov["engineer_name"], "Responsável técnico diverge entre perfil e espelho de emissão.")

    # 14. Coordenadas (Canônico vs MD-SOLAR / ART)
    checked.append("coordinates")
    canon_coord = _fmt_coord_pair(getattr(dossier, "latitude", ""), getattr(dossier, "longitude", ""))
    md_coord = str(md_ov.get("coordinates") or "").strip()
    if canon_coord and md_coord and _norm(canon_coord) != _norm(md_coord):
        add_div("coordinates", "Coordenada Canônica/Dossiê", canon_coord, "MD-SOLAR", md_coord, "Coordenadas do MD-SOLAR divergem da coordenada canônica confirmada.")

    # 15. Beneficiárias e percentuais
    checked.append("beneficiaries")
    dos_sum = round(float(getattr(dossier, "credit_allocation_sum_pct", 0.0) or 0.0), 2)
    if "allocations_sum_pct" in anexo_ov:
        anexo_sum = round(float(anexo_ov["allocations_sum_pct"]), 2)
        if abs(dos_sum - anexo_sum) > 0.01:
            sigla = str(getattr(dossier, "sigla_distribuidora", "") or "")
            if sigla.startswith(("CPFL-", "RGE")):
                list_label = "Anexo G.1 CPFL"
            elif sigla.startswith("NEO-"):
                list_label = "Lista de compensação"
            else:
                list_label = "Anexo III"
            add_div(
                "beneficiaries",
                "Dossiê/Rateio Canônico",
                f"{dos_sum:.2f}%",
                list_label,
                f"{anexo_sum:.2f}%",
                f"Soma percentual das beneficiárias diverge entre rateio canônico e {list_label}.",
            )

    # 16. Valor contratual (Proposta vs ART)
    checked.append("contract_value_brl")
    art_val = art_ov.get("contract_value_brl")
    prop_val = prop_ov.get("contract_value_brl")
    if art_val is not None and prop_val is not None:
        if abs(float(art_val) - float(prop_val)) > 0.05:
            add_div(
                "contract_value_brl",
                "Proposta Comercial",
                f"{float(prop_val):.2f}",
                "Espelho para emissão",
                f"{float(art_val):.2f}",
                "Valor contratual diverge entre proposta comercial e espelho de emissão.",
            )
    elif art_val is None and prop_val is None:
        eng_val = getattr(eng.commercial, "contract_value_brl", None)
        art_c = getattr(art_draft, "contract_value_brl", None)
        if eng_val is not None and art_c is not None and float(art_c) > 0 and abs(float(eng_val) - float(art_c)) > 0.05:
            add_div(
                "contract_value_brl",
                "EngineeringResult/Proposta",
                f"{float(eng_val):.2f}",
                "Espelho para emissão",
                f"{float(art_c):.2f}",
                "Valor contratual diverge entre EngineeringResult e espelho de emissão.",
            )

    sheet = (xlsm_cells or {}).get(6, {})
    compared = {
        "client_name": canon_name and art_name,
        "client_document": canon_doc and art_doc,
        "uc_number": uc_dossier and (
            dxf_uc
            or m
            or sheet.get("C7")
            or (cpfl_data and (cpfl_data.get("anexo_f") or cpfl_data.get("anexo_e_text") is not None))
        ),
        "installation_address": addr_proj and addr_art,
        "utility_company": util_proj and util_art,
        "grid_voltage": sheet.get("J15") and getattr(dossier, "grid_voltage", None),
        "connection_type_and_phases": conn_proj and conn_art,
        "breakers": brk_eng and brk_dos,
        "system_power_kwp": kwp_eng and kwp_art,
        "inverter_power_kw": kw_eng and kw_art,
        "equipment_models": inv_eng and inv_art,
        "strings": total_mod_eng and sum_strings,
        "art_rt": rt_name and art_ov.get("engineer_name"),
        "coordinates": canon_coord and md_coord,
        "beneficiaries": "allocations_sum_pct" in anexo_ov or bool(cpfl_data and cpfl_data.get("anexo_g2_text") is not None),
        "contract_value_brl": (art_val is not None and prop_val is not None) or (
            art_val is None and prop_val is None and eng_val is not None and art_c and float(art_c) > 0),
    }
    unverified = [key for key in checked if not compared[key]]
    checked = [key for key in checked if compared[key]]
    required = {"system_power_kwp", "inverter_power_kw", "strings", "breakers"}
    if generated_files is not None and dos_sum > 0:
        required.add("beneficiaries")
    if xlsm_cells is not None:
        required.update(("uc_number", "grid_voltage"))
    if cpfl_data is not None:
        if cpfl_data.get("anexo_e_error"):
            add_div("anexo_e", "Anexo E (.docx)", "ilegível", "Dossiê/Projeto", "válido", "Arquivo Anexo E (.docx) corrompido ou ilegível.")
        if cpfl_data.get("anexo_f_error"):
            add_div("anexo_f", "Anexo F (.xlsx)", "ilegível", "Dossiê/Projeto", "válido", "Arquivo Anexo F (.xlsx) corrompido ou ilegível.")
        if cpfl_data.get("anexo_g1_error"):
            add_div("beneficiaries", "Anexo G.1 (.xlsx)", "ilegível", "Rateio Canônico", f"{dos_sum:.2f}%", "Arquivo Anexo G.1 (.xlsx) corrompido ou ilegível.")
        if cpfl_data.get("anexo_g2_error"):
            add_div("beneficiaries", "Anexo G.2 (.docx)", "ilegível", "Rateio Canônico", f"{dos_sum:.2f}%", "Arquivo Anexo G.2 (.docx) corrompido ou ilegível.")
        if cpfl_data.get("anexo_f"):
            af = cpfl_data["anexo_f"]
            if uc_dossier and af["uc"] and _digits(af["uc"]) != _digits(uc_dossier):
                add_div("uc_number", "Dossiê/Projeto", uc_dossier, "Anexo F!B6", af["uc"], "UC no Anexo F diverge da UC canônica.")
            if af["kwp"] is not None and abs(float(af["kwp"]) - kwp_eng) > 0.01:
                add_div("system_power_kwp", "EngineeringResult", f"{kwp_eng:.2f} kWp", "Anexo F!D67", f"{float(af['kwp']):.2f} kWp", "Potência CC no Anexo F diverge do cálculo.")
            if af["inv_kw"] is not None and abs(float(af["inv_kw"]) - kw_eng) > 0.01:
                add_div("inverter_power_kw", "EngineeringResult", f"{kw_eng:.2f} kW", "Anexo F!D68", f"{float(af['inv_kw']):.2f} kW", "Potência CA no Anexo F diverge do cálculo.")
        if cpfl_data.get("anexo_e_text") is not None:
            e_txt = cpfl_data["anexo_e_text"]
            if uc_dossier and _digits(uc_dossier) and _digits(uc_dossier) not in re.sub(r"\D", "", e_txt):
                add_div("uc_number", "Dossiê/Projeto", uc_dossier, "Anexo E (.docx)", "ausente/divergente", "UC não localizada no Anexo E preenchido.")
            p_inst_cpfl = min(kwp_eng, kw_eng) if (kwp_eng > 0 and kw_eng > 0) else max(kwp_eng, kw_eng)
            from app.services.utility_modules.cpfl_gd.forms import power_br
            expected_e_kw = power_br(round(p_inst_cpfl, 3)) + " kW"
            if p_inst_cpfl > 0 and expected_e_kw not in e_txt:
                add_div("inverter_power_kw", "EngineeringResult", expected_e_kw, "Anexo E (.docx)", "divergente", "Potência instalada (menor entre módulos e inversor) no Anexo E diverge do cálculo.")
        if cpfl_data.get("anexo_g1"):
            ag = cpfl_data["anexo_g1"]
            if uc_dossier and ag["uc"] and _digits(ag["uc"]) != _digits(uc_dossier):
                add_div("uc_number", "Dossiê/Projeto", uc_dossier, "Anexo G.1!B3", ag["uc"], "UC geradora no Anexo G.1 diverge da UC canônica.")
            if ag["formula"] != "=SUM(B7:B50,D7:D50)":
                add_div("beneficiaries", "Template G.1", "=SUM(B7:B50,D7:D50)", "Anexo G.1!D51", str(ag["formula"]), "Fórmula oficial de somatória do Anexo G.1 foi alterada.")
        if cpfl_data.get("anexo_g2_text") is not None:
            g2_txt = cpfl_data["anexo_g2_text"]
            if uc_dossier and _digits(uc_dossier) and _digits(uc_dossier) not in re.sub(r"\D", "", g2_txt):
                add_div("uc_number", "Dossiê/Projeto", uc_dossier, "Anexo G.2 (.docx)", "ausente/divergente", "UC geradora não localizada no Anexo G.2 preenchido.")
        if dxf_bytes and str(getattr(dossier, "sigla_distribuidora", "") or "").startswith(("CPFL-", "RGE")):
            dxf_blob = _extract_dxf_text_blob(dxf_bytes)
            if dxf_blob:
                p_inst_cpfl = min(kwp_eng, kw_eng) if (kwp_eng > 0 and kw_eng > 0) else max(kwp_eng, kw_eng)
                expected_dxf = f"{p_inst_cpfl:.2f}".replace(".", ",")
                if p_inst_cpfl > 0 and expected_dxf not in dxf_blob:
                    add_div("inverter_power_kw", "EngineeringResult", f"{expected_dxf} kW", "DXF Unifilar CPFL", "divergente", "Potência instalada exibida no DXF CPFL diverge do cálculo.")

    return CrossCheckReport(
        unverified_fields=unverified,
        passed=not divergences and required.issubset(checked) and (xlsm_cells is None or bool(sheet.get("C7"))),
        checked_fields_count=len(checked),
        checked_fields=checked,
        divergences=divergences,
    )
