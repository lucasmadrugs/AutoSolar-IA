"""Preenchimento server-side dos modelos oficiais CPFL (GED 15303 v13.0) sem macros e sem alterar o layout."""
from __future__ import annotations

import hashlib
import io
import re
import zipfile
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET

import openpyxl
from fastapi import HTTPException

from app.services.canonical_source import read_canonical_source
from . import ASSETS_DIR, FILES, HASHES, PORTAL_MIRROR_PDF, installed_power_kw
from .categories import CATEGORIES, infer_category_from_entry, total_inverters_nominal_kw
from .profiles import G2_CURRENCY_WARNING, PROFILES, is_sp_automatic
from .validation import _cpfl_extra_fields, _guided_state, validate_beneficiaries

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W14_NS = "http://schemas.microsoft.com/office/word/2010/wordml"
W = f"{{{W_NS}}}"
W14 = f"{{{W14_NS}}}"
SAO_PAULO_TZ = ZoneInfo("America/Sao_Paulo")


def _template(kind: str) -> io.BytesIO:
    """O parser recebe exatamente os bytes cujo SHA-256 foi verificado."""
    message = f"CPFL_MODELO_INVALIDO · GED 15303 · {kind}. Modelo ausente ou alterado. Solicite a revisão do arquivo oficial."
    try:
        data = (ASSETS_DIR / FILES[kind]).read_bytes()
    except (KeyError, OSError) as exc:
        raise HTTPException(422, message) from exc
    if hashlib.sha256(data).hexdigest() != HASHES.get(kind):
        raise HTTPException(422, message)
    return io.BytesIO(data)


def _fmt_br(value: float, decimals: int = 2) -> str:
    return f"{float(value):.{decimals}f}".replace(".", ",")


def _today_br() -> tuple[str, str, str, str]:
    now = datetime.now(SAO_PAULO_TZ)
    return now.strftime("%d/%m/%Y"), now.strftime("%d"), now.strftime("%m"), now.strftime("%Y")


def _extract_cep_city(address: str) -> tuple[str, str]:
    text = str(address or "").strip()
    cep_match = re.search(r"\b(\d{5}-?\d{3})\b", text)
    cep = cep_match.group(1) if cep_match else ""
    if cep and "-" not in cep:
        cep = f"{cep[:5]}-{cep[5:]}"
    city = ""
    parts = [p.strip() for p in re.split(r"[-–—,/]", text) if p.strip()]
    # Tenta encontrar "Cidade - UF" no final do endereço
    uf_match = re.search(r"([A-Za-zÀ-ÿ\s]{2,40})\s*[-–—/,]\s*([A-Z]{2})(?:\s*[-–—/,]|\s*\d{5}|\s*$)", text)
    if uf_match:
        city = uf_match.group(1).strip()
    elif len(parts) >= 2:
        city = parts[-2]
    return cep, city


def _split_brand_model(raw: str | None) -> tuple[str, str]:
    text = " ".join(str(raw or "").split())
    if not text:
        return "", ""
    parts = text.split(" ", 1)
    return (parts[0], parts[1]) if len(parts) == 2 else (text, text)


def _register_and_serialize_word_xml(original_xml: bytes, root: ET.Element) -> bytes:
    """Registra todos os namespaces originais e preserva atributos do nó raiz <w:document>."""
    ns_pairs: list[tuple[str, str]] = []
    seen_prefixes: set[str] = set()
    for _, elem in ET.iterparse(io.BytesIO(original_xml), events=("start-ns",)):
        prefix, uri = elem
        if prefix not in seen_prefixes:
            seen_prefixes.add(prefix)
            ns_pairs.append((prefix, uri))
            ET.register_namespace(prefix, uri)

    # Captura a tag de abertura original para não perder nenhum xmlns:* listado em mc:Ignorable
    orig_text = original_xml.decode("utf-8")
    open_match = re.search(r"<w:document\b[^>]*>", orig_text)
    serialized = ET.tostring(root, encoding="utf-8", xml_declaration=False).decode("utf-8")
    if open_match:
        new_open_match = re.match(r"<w:document\b[^>]*>", serialized)
        if new_open_match:
            serialized = open_match.group(0) + serialized[new_open_match.end():]
    header = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
    return (header + serialized).encode("utf-8")


def _set_sdt_checkbox(sdt: ET.Element, checked: bool) -> None:
    cb = sdt.find(f".//{W14}checkbox")
    if cb is not None:
        ch = cb.find(f"{W14}checked")
        if ch is None:
            ch = ET.SubElement(cb, f"{W14}checked")
        ch.set(f"{W14}val", "1" if checked else "0")
    t_el = sdt.find(f".//{W}sdtContent//{W}t")
    if t_el is not None:
        t_el.text = "☒" if checked else "☐"


def _set_sdt_date(sdt: ET.Element, date_br: str) -> None:
    t_el = sdt.find(f".//{W}sdtContent//{W}t")
    if t_el is not None:
        t_el.text = date_br


def _replace_wt_sequence(container: ET.Element, target_text: str, replacements: list[str]) -> int:
    """Substitui ocorrências sequenciais de <w:t> cujo texto stripped == target_text."""
    idx = 0
    for t_el in container.iter(f"{W}t"):
        if idx >= len(replacements):
            break
        raw = t_el.text or ""
        if raw.strip() == target_text:
            leading = raw[: len(raw) - len(raw.lstrip())]
            trailing = raw[len(raw.rstrip()) :]
            t_el.text = f"{leading}{replacements[idx]}{trailing}"
            t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            idx += 1
    return idx


def _fill_formtext_run(paragraph_or_cell: ET.Element, values: list[str]) -> int:
    """Preenche campos legados FORMTEXT (entre fldChar separate e end) preservando estrutura."""
    replaced = 0
    state = "idle"  # idle -> in_instr -> in_result
    instr_buf = ""
    for run in paragraph_or_cell.iter(f"{W}r"):
        fld_char = run.find(f"{W}fldChar")
        if fld_char is not None:
            ftype = fld_char.get(f"{W}fldCharType")
            if ftype == "begin":
                state = "in_instr"
                instr_buf = ""
            elif ftype == "separate" and "FORMTEXT" in instr_buf:
                state = "in_result"
            elif ftype == "end":
                state = "idle"
                instr_buf = ""
            continue
        if state == "in_instr":
            instr_el = run.find(f"{W}instrText")
            if instr_el is not None and instr_el.text:
                instr_buf += instr_el.text
        elif state == "in_result" and replaced < len(values):
            t_el = run.find(f"{W}t")
            if t_el is not None:
                t_el.text = values[replaced]
                t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                replaced += 1
                state = "filled_wait_end"
    return replaced


def _set_cell_val(ws, coord: str, value: Any) -> None:
    """Escreve apenas no canto superior esquerdo (preservando mesclagens e estilos existentes)."""
    ws[coord].value = value


def fill_anexo_e(project: Any, cfg: Any, profile: Any, extra_fields: dict[str, Any] | None = None) -> bytes:
    """Preenche o Anexo E único oficial (Res. Homologatória ANEEL nº 3.354/2024) preservando SDTs e rodapé."""
    template = _template("anexo_e")
    source = read_canonical_source(project)
    extra = _cpfl_extra_fields(project, extra_fields)
    sizing = getattr(project, "sizing_details", None) or {}
    state = _guided_state(project)
    cfg_dict = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})

    p_inst = installed_power_kw(project)
    inv_kw = total_inverters_nominal_kw(project)
    inv_brand, inv_model = _split_brand_model(getattr(project, "inverter_model", ""))
    grid = str(cfg_dict.get("grid_voltage") or "127/220")
    nom_v = sizing.get("nominal_voltage_v") or (220 if grid == "220/380" else 127)
    is_remote = bool(cfg_dict.get("remote_self_consumption") or (cfg_dict.get("credit_allocations") or []))
    from app.services.canonical_source import resolve_applicant_is_holder

    is_holder = resolve_applicant_is_holder(project, state, cfg_dict)
    want_453 = bool(extra.get("cpfl_dispensa_inversao_fluxo")) and not is_remote and p_inst <= 7.5 + 1e-6

    applicant_name = (source.client_name if is_holder else (source.applicant.name or source.client_name)) or ""
    contact_parts = [
        source.contacts.phone or source.contacts.mobile or "",
        source.contacts.email or "",
    ]
    contact_str = " / ".join(p for p in contact_parts if p) or "Não informado"
    _, city = _extract_cep_city(source.installation_address or "")
    today_br, _, _, _ = _today_br()

    out_buf = io.BytesIO()
    with zipfile.ZipFile(template, "r") as zin:
        doc_xml = zin.read("word/document.xml")
        root = ET.fromstring(doc_xml)
        tbl = root.find(f"{W}body/{W}tbl")
        if tbl is None:
            raise RuntimeError("Estrutura inesperada no template oficial do Anexo E.")
        rows = tbl.findall(f"{W}tr")

        # 1.1 Código da UC
        _replace_wt_sequence(rows[2], "0000000000", [str(source.uc_number or "")])

        # SDT checkboxes por ID oficial do template
        sdt_states = {
            "-367914999": True,  # 2.1 Solar fotovoltaica
            "-947841001": True,  # 2.3 Empregando conversor eletrônico/inversor
            "-1915845247": not is_remote,  # 2.5 Autoconsumo local
            "-1051685872": is_remote,  # 2.5 Autoconsumo remoto
            "1831094143": True,  # 4.4 Declaração obrigatória
            "-591864175": True,  # 4.6 Declaração obrigatória
            "-74288066": want_453,  # 4.5 Dispensa inversão de fluxo
            "753407676": want_453,  # 4.5.3 Autoconsumo local ≤ 7,5 kW
        }
        for sdt in root.iter(f"{W}sdt"):
            id_el = sdt.find(f".//{W}sdtPr/{W}id")
            if id_el is not None:
                sid = id_el.get(f"{W}val")
                if sid in sdt_states:
                    _set_sdt_checkbox(sdt, sdt_states[sid])

        # 2.2 Potência instalada (menor entre módulos e inversor)
        _replace_wt_sequence(rows[14], "0000", [_fmt_br(p_inst, 2)])

        # 2.4 Dados do inversor (5 campos 'Informar' em ordem)
        _replace_wt_sequence(
            rows[16],
            "Informar",
            [
                inv_brand or "Conferir datasheet",
                inv_model or "Conferir datasheet",
                str(int(sizing.get("inverter_quantity") or 1)),
                f"{nom_v} V ({grid} V)",
                f"{_fmt_br(inv_kw, 2)} kW",
            ],
        )

        # 2.6 Armazenamento (fora do escopo automático)
        _replace_wt_sequence(rows[18], "Informar", ["Não aplicável"])

        # 5.1 Solicitante e 5.2 Contato
        _replace_wt_sequence(rows[39], "Informar", [applicant_name or "Não informado"])
        _replace_wt_sequence(rows[40], "Informar", [contact_str])

        # Assinatura principal (linha 42) — Local e Data
        _replace_wt_sequence(rows[42], "Informar", [city or "Local"])
        date_sdts_42 = [s for s in rows[42].iter(f"{W}sdt") if s.find(f".//{W}sdtPr/{W}date") is not None]
        if date_sdts_42:
            _set_sdt_date(date_sdts_42[0], today_br)
        _replace_wt_sequence(rows[42], "Inserir", [""])

        # Termo 6 (linha 48) — somente quando 4.5.3 marcado
        _replace_wt_sequence(rows[48], "Informar", [city if want_453 else ""])
        date_sdts_48 = [s for s in rows[48].iter(f"{W}sdt") if s.find(f".//{W}sdtPr/{W}date") is not None]
        if date_sdts_48:
            _set_sdt_date(date_sdts_48[0], today_br if want_453 else "")
        _replace_wt_sequence(rows[48], "Inserir", [""])

        new_doc_xml = _register_and_serialize_word_xml(doc_xml, root)

        with zipfile.ZipFile(out_buf, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = new_doc_xml if item.filename == "word/document.xml" else zin.read(item.filename)
                zout.writestr(item, data)

    return out_buf.getvalue()


def fill_anexo_f(
    project: Any,
    cfg: Any,
    profile: Any,
    extra_fields: dict[str, Any] | None = None,
    coords_bundle: dict[str, Any] | None = None,
    mod_doc: Any = None,
    inv_doc: Any = None,
) -> bytes:
    """Preenche apenas células de entrada do Anexo F .xlsx preservando estilos, mesclagens e aba oculta 'Suspensa'."""
    template = _template("anexo_f")
    source = read_canonical_source(project)
    extra = _cpfl_extra_fields(project, extra_fields)
    sizing = getattr(project, "sizing_details", None) or {}
    cfg_dict = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})

    wb = openpyxl.load_workbook(template, data_only=False)
    ws = wb["Anexo F - GED 15303"]

    cep, city = _extract_cep_city(source.installation_address or "")
    dec = (coords_bundle or {}).get("decimal") or {}
    lat = dec.get("latitude", "")
    lon = dec.get("longitude", "")

    # Seção 1 — Dados da UC
    _set_cell_val(ws, "B4", source.client_name or "")
    _set_cell_val(ws, "B5", source.client_document or "")
    _set_cell_val(ws, "B6", str(source.uc_number or ""))
    _set_cell_val(ws, "B7", source.installation_address or "")
    _set_cell_val(ws, "B8", cep)
    _set_cell_val(ws, "B9", city)
    _set_cell_val(ws, "B10", lat if lat != "" else "")
    _set_cell_val(ws, "B11", lon if lon != "" else "")
    _set_cell_val(ws, "B12", source.contacts.phone or source.contacts.mobile or "")
    _set_cell_val(ws, "B13", source.contacts.email or "")
    _set_cell_val(ws, "B14", "NÃO")

    # Seção 2a — Microgeração (coluna Existente B21..B27; nunca preenche D "Novo")
    cat_code = str(extra.get("cpfl_categoria_ged13") or "").strip().upper()
    cat = CATEGORIES.get(cat_code) or infer_category_from_entry(
        getattr(project, "connection_type", None),
        cfg_dict.get("grid_voltage"),
        cfg_dict.get("entrance_breaker_a"),
    )
    _set_cell_val(ws, "B21", cat.code if cat else "")
    _set_cell_val(ws, "B22", str(extra.get("cpfl_tipo_atendimento") or ""))
    _set_cell_val(ws, "B23", getattr(project, "connection_type", "") or "")
    _set_cell_val(ws, "B24", f"Cu {cat.cable_cu_mm2} mm² / Al {cat.cable_al_mm2} mm² (GED 13)" if cat else "")
    _set_cell_val(ws, "B25", cat.box_spec if cat else "")
    _set_cell_val(ws, "B26", cat.range_label if cat else "")
    _set_cell_val(ws, "B27", int(cfg_dict["entrance_breaker_a"]) if cfg_dict.get("entrance_breaker_a") else "")

    # Seção 3 — UFV (B=Situação Atual, C=Acréscimo, D=Total Previsto)
    mod_qty = int(getattr(project, "module_count", 0) or 0)
    mod_brand = getattr(mod_doc, "brand", "") if mod_doc else ""
    mod_model = getattr(mod_doc, "model_name", "") if mod_doc else str(sizing.get("module_model") or "")
    if not mod_brand:
        mod_brand, parsed_mod = _split_brand_model(mod_model)
        if not mod_doc:
            mod_model = parsed_mod

    inv_qty = int(sizing.get("inverter_quantity") or 1)
    inv_brand = getattr(inv_doc, "brand", "") if inv_doc else ""
    inv_model = getattr(inv_doc, "model_name", "") if inv_doc else str(getattr(project, "inverter_model", "") or "")
    if not inv_brand:
        inv_brand, parsed_inv = _split_brand_model(inv_model)
        if not inv_doc:
            inv_model = parsed_inv

    area_m2 = sizing.get("estimated_roof_area_m2")
    mod_kwp = round(float(getattr(project, "system_power_kwp", 0.0) or 0.0), 3)
    inv_kw = total_inverters_nominal_kw(project)
    op_date = str(extra.get("cpfl_data_operacao") or "").strip()

    for row, cur, add, total in (
        (60, 0, mod_qty, mod_qty),
        (61, "-", mod_brand, mod_brand),
        (62, "-", mod_model, mod_model),
        (63, 0, area_m2 if area_m2 else "", area_m2 if area_m2 else ""),
        (64, 0, inv_qty, inv_qty),
        (65, "-", inv_brand, inv_brand),
        (66, "-", inv_model, inv_model),
        (67, 0, mod_kwp, mod_kwp),
        (68, 0, inv_kw, inv_kw),
        (69, "-", op_date, op_date),
    ):
        _set_cell_val(ws, f"B{row}", cur)
        _set_cell_val(ws, f"C{row}", add)
        _set_cell_val(ws, f"D{row}", total)

    # Garante aba oculta Suspensa preservada
    if "Suspensa" in wb.sheetnames:
        wb["Suspensa"].sheet_state = "hidden"

    out_buf = io.BytesIO()
    wb.save(out_buf)
    return out_buf.getvalue()


def fill_anexo_g1(project: Any, cfg: Any) -> bytes:
    """Preenche o Anexo G.1 .xlsx oficial preservando a fórmula D51='=SUM(B7:B50,D7:D50)' e instruções F1:I38."""
    cfg_dict = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})
    allocations = list(cfg_dict.get("credit_allocations") or [])
    if not allocations:
        raise HTTPException(422, "Anexo G.1 não aplicável sem UCs beneficiárias.")
    if len(allocations) > 88:
        raise HTTPException(422, "Anexo G.1 oficial suporta no máximo 88 UCs beneficiárias.")

    template = _template("anexo_g1")
    source = read_canonical_source(project)
    wb = openpyxl.load_workbook(template, data_only=False)
    ws = wb.active

    _set_cell_val(ws, "B3", str(source.uc_number or ""))
    for idx, row in enumerate(allocations):
        uc_val = str(row.get("uc_number") or "").strip()
        pct_val = round(float(row.get("percentage") or 0.0), 2)
        if idx < 44:
            r = 7 + idx
            _set_cell_val(ws, f"A{r}", uc_val)
            _set_cell_val(ws, f"B{r}", pct_val)
        else:
            r = 7 + (idx - 44)
            _set_cell_val(ws, f"C{r}", uc_val)
            _set_cell_val(ws, f"D{r}", pct_val)

    # Preserva fórmula oficial de somatória
    ws["D51"].value = "=SUM(B7:B50,D7:D50)"

    out_buf = io.BytesIO()
    wb.save(out_buf)
    return out_buf.getvalue()


def fill_anexo_g2(project: Any, cfg: Any) -> bytes:
    """Preenche o Anexo G.2 .docx (alteração posterior — alerta de vigência v1.9 de 30/06/2023)."""
    cfg_dict = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})
    allocations = list(cfg_dict.get("credit_allocations") or [])
    if not allocations:
        raise HTTPException(422, "Anexo G.2 não aplicável sem UCs beneficiárias.")

    template = _template("anexo_g2")
    source = read_canonical_source(project)
    _, dd, mm, yyyy = _today_br()

    out_buf = io.BytesIO()
    with zipfile.ZipFile(template, "r") as zin:
        doc_xml = zin.read("word/document.xml")
        root = ET.fromstring(doc_xml)
        tbls = root.findall(f"{W}body/{W}tbl")
        if len(tbls) >= 1:
            _fill_formtext_run(tbls[0], [str(source.uc_number or "")])
        if len(tbls) >= 2:
            table_vals: list[str] = []
            for row in allocations[:22]:
                table_vals.append(str(row.get("uc_number") or "").strip())
                table_vals.append(_fmt_br(float(row.get("percentage") or 0.0), 4))
            _fill_formtext_run(tbls[1], table_vals)

        body = root.find(f"{W}body")
        p_form = [p for p in body.findall(f"{W}p") if "FORMTEXT" in "".join(p.itertext())]
        field_values = [
            [source.client_name or ""],
            [source.client_document or ""],
            [source.contacts.email or ""],
            [source.client_name or ""],
            [source.client_name or ""],
            [source.client_document or ""],
            [dd, mm, yyyy, "", "", ""],
        ]
        for p, vals in zip(p_form, field_values):
            _fill_formtext_run(p, vals)

        new_doc_xml = _register_and_serialize_word_xml(doc_xml, root)
        with zipfile.ZipFile(out_buf, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = new_doc_xml if item.filename == "word/document.xml" else zin.read(item.filename)
                zout.writestr(item, data)

    return out_buf.getvalue()


def files_for(cfg: Any, state: dict[str, Any] | None = None) -> dict[str, str]:
    """Mapeia chaves de download para nomes oficiais CPFL aplicáveis."""
    cfg_dict = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})
    allocs = list(cfg_dict.get("credit_allocations") or [])
    is_alteration = bool((state or {}).get("credit_change_requested", False))
    mapping = {
        "cpfl_anexo_e": FILES["anexo_e"],
        "cpfl_anexo_f": FILES["anexo_f"],
        "cpfl_portal_mirror": PORTAL_MIRROR_PDF,
    }
    if allocs:
        if is_alteration:
            mapping["cpfl_anexo_g2"] = FILES["anexo_g2"]
        else:
            mapping["cpfl_anexo_g1"] = FILES["anexo_g1"]
    return mapping


def render_portal_mirror_pdf(portal_sheet: dict[str, Any], project: Any, font_config: Any = None) -> bytes:
    """Gera PDF somente-leitura com o Espelho do Serviço 60 e avisos honestos."""
    import html
    from weasyprint import HTML
    from app.core.pdf_security import safe_weasyprint_url_fetcher

    sections_html = ""
    for sec in portal_sheet.get("sections", []):
        rows = "".join(
            f"<tr><td style='width:42%'><strong>{html.escape(c['rotulo'])}</strong></td>"
            f"<td style='font-family:monospace'>{html.escape(str(c['valor'] or '—'))}</td></tr>"
            for c in sec.get("campos", [])
        )
        sections_html += f"<h2>{html.escape(sec['titulo'])}</h2><table><tbody>{rows}</tbody></table>"

    pend_html = "".join(
        f"<li>{html.escape(item)}</li>" for item in portal_sheet.get("pendencias_externas_servico60", [])
    )
    chk_rows = "".join(
        f"<tr><td>{html.escape(c['rotulo'])}</td><td>{html.escape(c['status'])}</td>"
        f"<td style='font-size:7.5pt;color:#475569'>{html.escape(c.get('nota') or '')}</td></tr>"
        for c in portal_sheet.get("checklist_anexos", [])
    )
    benef_html = ""
    if portal_sheet.get("beneficiarias"):
        b_rows = "".join(
            f"<tr><td style='font-family:monospace'>{html.escape(str(b['uc_number']))}</td>"
            f"<td style='font-family:monospace'>{_fmt_br(b['percentage'], 2)}%</td></tr>"
            for b in portal_sheet["beneficiarias"]
        )
        benef_html = (
            "<h2>Beneficiárias SCEE (Anexo G.1)</h2>"
            "<table><thead><tr><th>UC Beneficiária</th><th>Percentual</th></tr></thead>"
            f"<tbody>{b_rows}</tbody></table>"
        )

    doc_html = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"/>
<title>Espelho Serviço 60 — CPFL</title>
<style>
  @page {{ size: A4 portrait; margin: 15mm; }}
  body {{ font-family: "Liberation Sans", "DejaVu Sans", sans-serif; color: #0F172A; font-size: 8.5pt; line-height: 1.4; }}
  .hdr {{ background: #11182B; color: #FFFFFF; padding: 10pt 12pt; border-radius: 5pt; border-bottom: 3pt solid #F5A114; margin-bottom: 10pt; }}
  .hdr h1 {{ margin: 0 0 2pt 0; font-size: 12pt; }}
  .hdr p {{ margin: 0; font-size: 8pt; color: #CBD5E1; }}
  .banner {{ background: #FFFBEB; border: 1pt solid #F59E0B; color: #78350F; padding: 7pt 9pt; border-radius: 4pt; margin-bottom: 10pt; font-size: 8pt; }}
  h2 {{ font-size: 9.5pt; color: #11182B; border-bottom: 1pt solid #CBD5E1; padding-bottom: 2pt; margin: 10pt 0 4pt 0; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 6pt; }}
  th, td {{ border-bottom: 0.6pt solid #E2E8F0; padding: 4pt 5pt; text-align: left; vertical-align: top; }}
  th {{ background: #F1F5F9; font-size: 7.5pt; text-transform: uppercase; }}
  ul {{ margin: 4pt 0; padding-left: 16pt; }}
</style></head><body>
  <div class="hdr">
    <h1>Espelho Assistido — Portal Projetos Particulares CPFL (Serviço 60 BT)</h1>
    <p>{html.escape(portal_sheet.get('distribuidora_nome', ''))} · Projeto {html.escape(str(getattr(project, 'code', '')))} · Uso interno para transcrição em nova aba</p>
  </div>
  <div class="banner">{html.escape(portal_sheet.get('aviso', ''))}</div>
  {sections_html}
  {benef_html}
  <h2>Checklist documental (PF/PJ, ART/Certidão, AFCI/NBR)</h2>
  <table><thead><tr><th>Documento</th><th>Status</th><th>Nota</th></tr></thead><tbody>{chk_rows}</tbody></table>
  <h2>Pendências externas do Serviço 60 (sem prints neste despacho)</h2>
  <ul>{pend_html}</ul>
</body></html>"""
    pdf = HTML(string=doc_html, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=font_config)
    assert pdf is not None
    return pdf


def generate_package_files(
    project: Any,
    cfg: Any,
    profile: Any,
    code: str,
    dossier: Any,
    eng: Any,
    coords_bundle: dict[str, Any] | None = None,
    mod_doc: Any = None,
    inv_doc: Any = None,
    *,
    key: str | None = None,
    font_config: Any = None,
) -> dict[str, bytes] | tuple[str, bytes]:
    """Gera os arquivos oficiais CPFL SP (E, F, G.1 ou G.2 condicional, e PDF espelho Serviço 60)."""
    if not is_sp_automatic(code):
        raise HTTPException(422, "Modelos oficiais automáticos não se aplicam ao perfil de estudo RGE Sul.")

    from .portal import build_cpfl_portal_sheet

    state = _guided_state(project)
    extra = _cpfl_extra_fields(project)
    applicable = files_for(cfg, state)
    if key and key not in applicable:
        raise HTTPException(422, f"Documento CPFL '{key}' não aplicável para esta configuração.")

    result: dict[str, bytes] = {}
    if key in (None, "cpfl_anexo_e"):
        result[FILES["anexo_e"]] = fill_anexo_e(project, cfg, profile, extra)
    if key in (None, "cpfl_anexo_f"):
        result[FILES["anexo_f"]] = fill_anexo_f(project, cfg, profile, extra, coords_bundle, mod_doc, inv_doc)
    if key in (None, "cpfl_anexo_g1") and "cpfl_anexo_g1" in applicable:
        result[FILES["anexo_g1"]] = fill_anexo_g1(project, cfg)
    if key in (None, "cpfl_anexo_g2") and "cpfl_anexo_g2" in applicable:
        result[FILES["anexo_g2"]] = fill_anexo_g2(project, cfg)
    if key in (None, "cpfl_portal_mirror"):
        sheet = build_cpfl_portal_sheet(project, profile, dossier, eng, coords_bundle or {}, extra)
        result[PORTAL_MIRROR_PDF] = render_portal_mirror_pdf(sheet, project, font_config=font_config)

    if key:
        name = applicable[key]
        return name, result[name]
    return result


def uses_official_bt_templates(project: Any, cfg: Any, code: str) -> bool:
    """Usa E/F/G oficiais apenas para CPFL SP dentro do escopo BT (sem bateria/indireta/out-of-scope)."""
    if not is_sp_automatic(code):
        return False
    cfg_dict = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})
    bom_vals = ((getattr(project, "sizing_details", None) or {}).get("bom") or {}).get("values") or {}
    if str(bom_vals.get("battery") or "").strip().lower() == "sim":
        return False
    if "indireta" in str(bom_vals.get("entrance") or "").lower():
        return False
    from .validation import out_of_scope_reasons

    if out_of_scope_reasons(project, code, cfg_dict):
        return False
    return True


def package_items(
    items: list[Any],
    cfg: Any,
    state: dict[str, Any] | None = None,
    code: str = "CPFL-P",
    project: Any = None,
) -> list[Any]:
    """Substitui 01/02 genéricos pelos modelos oficiais CPFL SP (nunca duplica memorial genérico + Anexo F)."""
    if not is_sp_automatic(code):
        return items
    if project is not None and not uses_official_bt_templates(project, cfg, code):
        return items
    from app.schemas.homologation import DossierPackageFileItem

    cfg_dict = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})
    allocs = list(cfg_dict.get("credit_allocations") or [])
    is_alteration = bool((state or {}).get("credit_change_requested", False))

    cpfl_items = [
        DossierPackageFileItem(
            filename=FILES["anexo_e"],
            title="Anexo E oficial · Solicitação de Orçamento de Conexão (Res. ANEEL 3.354)",
            file_type="DOCX",
            status="warning",
            note="Modelo oficial preenchido da fonte única; conferir e assinar antes do protocolo.",
        ),
        DossierPackageFileItem(
            filename=FILES["anexo_f"],
            title="Anexo F oficial · Dados para Registro MMGD (substitui memorial genérico)",
            file_type="XLSX",
            status="warning",
            note="Preserva estilos e aba oculta. No Serviço 60 BT é dispensado quando digitado em tela.",
        ),
    ]
    if allocs:
        if is_alteration:
            cpfl_items.append(
                DossierPackageFileItem(
                    filename=FILES["anexo_g2"],
                    title="Anexo G.2 oficial · Alteração de Beneficiárias (pós-conexão)",
                    file_type="DOCX",
                    status="warning",
                    note=f"{G2_CURRENCY_WARNING} Enviar para {PROFILES[code].g2_email}.",
                )
            )
        else:
            cpfl_items.append(
                DossierPackageFileItem(
                    filename=FILES["anexo_g1"],
                    title="Anexo G.1 oficial · Cadastro de Beneficiárias SCEE",
                    file_type="XLSX",
                    status="warning",
                    note="Fórmula de somatória preservada (D51). Conferir 100%, mesma concessão e assinaturas.",
                )
            )
    cpfl_items.append(
        DossierPackageFileItem(
            filename=PORTAL_MIRROR_PDF,
            title="Espelho Assistido · Portal Projetos Particulares (Serviço 60 BT)",
            file_type="PDF",
            status="warning",
            note="Apoio de transcrição (sem prints autenticados do Serviço 60 neste despacho).",
        )
    )
    # Remove 01_Formulario_Solicitacao_Acesso.pdf e 02_Memorial_Descritivo_Tecnico.pdf genéricos
    kept = [
        item
        for item in items
        if not item.filename.startswith(("01_Formulario_", "02_Memorial_"))
    ]
    return cpfl_items + kept
