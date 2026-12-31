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

from fastapi import HTTPException

from app.services.canonical_source import read_canonical_source
from . import ASSETS_DIR, FILES, HASHES, PORTAL_MIRROR_PDF, installed_power_kw
from .categories import total_inverters_nominal_kw
from .native import E_CHOICES, date_br, f_values, scope_issues, signer, text, xml_value
from .sheet import write_sheet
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


def power_br(kw: float) -> str:
    return _fmt_br(kw, 2 if round(kw, 2) == kw else 3)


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
    props = sdt.find(f"{W}sdtPr")
    placeholder = props.find(f"{W}showingPlcHdr")
    if placeholder is not None:
        props.remove(placeholder)
    date = props.find(f"{W}date")
    date.attrib.pop(f"{W}fullDate", None)
    if date_br:
        date.set(f"{W}fullDate", datetime.strptime(date_br, "%d/%m/%Y").strftime("%Y-%m-%dT00:00:00Z"))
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
            t_el.text = f"{leading}{xml_value(replacements[idx])}{trailing}"
            t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            idx += 1
    if idx != len(replacements):
        raise HTTPException(422, "CPFL_MODELO_INVALIDO · Caixa do Anexo E não encontrada.")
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
        elif state == "filled_wait_end":
            for node in run.findall(f"{W}t"):
                node.text = ""
        elif state == "in_result" and replaced < len(values):
            t_el = run.find(f"{W}t")
            if t_el is not None:
                t_el.text = xml_value(values[replaced])
                t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                replaced += 1
                state = "filled_wait_end"
    if replaced != len(values):
        raise HTTPException(422, "CPFL_MODELO_INVALIDO · Caixa do Anexo G.2 não encontrada.")
    return replaced


def fill_anexo_e(project: Any, cfg: Any, profile: Any, extra_fields: dict[str, Any] | None = None) -> bytes:
    """Preenche o Anexo E único oficial (Res. Homologatória ANEEL nº 3.354/2024) preservando SDTs e rodapé."""
    template = _template("anexo_e")
    source = read_canonical_source(project)
    extra = _cpfl_extra_fields(project, extra_fields)
    sizing = getattr(project, "sizing_details", None) or {}
    cfg_dict = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})

    p_inst = installed_power_kw(project)
    inv_kw = total_inverters_nominal_kw(project)
    nom_v = sizing.get("nominal_voltage_v")
    is_remote = bool(cfg_dict.get("remote_self_consumption") or cfg_dict.get("credit_allocations"))
    want_453 = extra.get("cpfl_dispensa_inversao_fluxo") is True and not is_remote and 0 < p_inst <= 7.5
    # O solicitante canônico já resolve a precedência do papel e do fluxo legado.
    applicant_name = source.applicant.name
    contact_str = " / ".join(p for p in (source.applicant.phone, source.applicant.email) if p)
    city = text(extra.get("cpfl_local_assinatura"))
    signed_on = date_br(extra.get("cpfl_data_assinatura"))

    out_buf = io.BytesIO()
    with zipfile.ZipFile(template, "r") as zin:
        doc_xml = zin.read("word/document.xml")
        root = ET.fromstring(doc_xml)
        tbl = root.find(f"{W}body/{W}tbl")
        if tbl is None:
            raise HTTPException(422, "CPFL_MODELO_INVALIDO · Estrutura inesperada no Anexo E.")
        rows = tbl.findall(f"{W}tr")

        # 1.1 Código da UC
        _replace_wt_sequence(rows[2], "0000000000", [str(source.uc_number or "")])

        # SDT checkboxes por ID oficial do template
        sdt_states = {
            "-367914999": True,  # 2.1 Solar fotovoltaica
            "-947841001": True,  # 2.3 Empregando conversor eletrônico/inversor
            "-1915845247": not is_remote,  # 2.5 Autoconsumo local
            "-1051685872": is_remote,  # 2.5 Autoconsumo remoto
            **{sid: extra.get(key) is True for sid, (key, _) in E_CHOICES.items()},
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
        _replace_wt_sequence(rows[14], "0000", [power_br(p_inst) if inv_kw and project.system_power_kwp else ""])

        # 2.4 Dados do inversor (5 campos 'Informar' em ordem)
        _replace_wt_sequence(
            rows[16],
            "Informar",
            [
                sizing.get("inverter_brand") or "",
                getattr(project, "inverter_model", "") or "",
                str(sizing.get("inverter_quantity") or ""),
                f"{nom_v} V" if nom_v else "",
                f"{power_br(inv_kw)} kW" if inv_kw else "",
            ],
        )

        # 2.6 Armazenamento (fora do escopo automático)
        _replace_wt_sequence(rows[18], "Informar", ["Não aplicável"])

        # 5.1 Solicitante e 5.2 Contato
        _replace_wt_sequence(rows[39], "Informar", [applicant_name or ""])
        _replace_wt_sequence(rows[40], "Informar", [contact_str])

        # Assinatura principal (linha 42) — Local e Data
        _replace_wt_sequence(rows[42], "Informar", [city])
        date_sdts_42 = [s for s in rows[42].iter(f"{W}sdt") if s.find(f".//{W}sdtPr/{W}date") is not None]
        if date_sdts_42:
            _set_sdt_date(date_sdts_42[0], signed_on)
        _replace_wt_sequence(rows[42], "Inserir", [""])

        # Termo 6 (linha 48) — somente quando 4.5.3 marcado
        _replace_wt_sequence(rows[48], "Informar", [city if want_453 else ""])
        date_sdts_48 = [s for s in rows[48].iter(f"{W}sdt") if s.find(f".//{W}sdtPr/{W}date") is not None]
        if date_sdts_48:
            _set_sdt_date(date_sdts_48[0], signed_on if want_453 else "")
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
    extra = _cpfl_extra_fields(project, extra_fields)
    cfg_dict = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})
    inputs = f_values(project, cfg_dict, extra, coords_bundle or {})
    cells = {}
    for row, value in inputs.items():
        if row < 60:
            cells[f"B{row}"] = value
        else:
            # Apenas nova UFV em UC existente. Expansões não passam na verificação de escopo.
            if extra.get("cpfl_enquadramento") == "bt_micro_padrao" and row in (60, 63, 64, 67, 68):
                cells[f"B{row}"] = 0
            cells[f"C{row}"] = cells[f"D{row}"] = value
    return write_sheet(template, cells)


def _allocations(project, cfg, *, change):
    data = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})
    errors = validate_beneficiaries(project, data, {}, is_alteration=change, check_concession=False)
    if errors or not data.get("credit_allocations"):
        raise HTTPException(422, " ".join(errors) or "Anexo G não aplicável sem beneficiárias.")
    return data["credit_allocations"]


def fill_anexo_g1(project: Any, cfg: Any) -> bytes:
    template = _template("anexo_g1")
    cells = {"B3": read_canonical_source(project).uc_number}
    for idx, row in enumerate(_allocations(project, cfg, change=False)):
        uc, pct = "AB" if idx < 44 else "CD"
        line = 7 + idx % 44
        cells[f"{uc}{line}"] = str(row["uc_number"]).strip()
        cells[f"{pct}{line}"] = float(row["percentage"])
    return write_sheet(template, cells, total=100)


def fill_anexo_g2(project: Any, cfg: Any) -> bytes:
    """Preenche o Anexo G.2 .docx (alteração posterior — alerta de vigência v1.9 de 30/06/2023)."""
    template = _template("anexo_g2")
    source = read_canonical_source(project)
    allocations = _allocations(project, cfg, change=True)
    name, cpf = signer(source, _cpfl_extra_fields(project))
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
            for row in allocations:
                table_vals.append(str(row.get("uc_number") or "").strip())
                table_vals.append(_fmt_br(float(row.get("percentage") or 0.0), 4))
            _fill_formtext_run(tbls[1], table_vals)

        body = root.find(f"{W}body")
        p_form = [p for p in body.findall(f"{W}p") if "FORMTEXT" in "".join(p.itertext())]
        field_values = [
            [source.client_name or ""],
            [source.client_document or ""],
            [source.contacts.email or ""],
            [""],  # assinatura é ato do signatário
            [name],
            [cpf],
            [dd, mm, yyyy, "", "", ""],
        ]
        if len(p_form) != len(field_values):
            raise HTTPException(422, "CPFL_MODELO_INVALIDO · Campos de identificação do Anexo G.2.")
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
        change = portal_sheet.get("is_alteration")
        b_rows = "".join(
            f"<tr><td style='font-family:monospace'>{html.escape(str(b['uc_number']))}</td>"
            f"<td style='font-family:monospace'>{_fmt_br(b['percentage'], 4 if change else 2)}%</td></tr>"
            for b in portal_sheet["beneficiarias"]
        )
        benef_html = (
            f"<h2>Beneficiárias SCEE (Anexo G.{2 if change else 1})</h2>"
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
    <p>{html.escape(portal_sheet.get('distribuidora_nome', ''))} · Projeto {html.escape(str(getattr(project, 'code', '')))} · Estudo para conferência dos anexos</p>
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
    can_export_editables: bool = False,
    font_config: Any = None,
) -> dict[str, bytes] | tuple[str, bytes]:
    """Gera os arquivos oficiais CPFL SP (E, F, G.1 ou G.2 condicional, e PDF espelho Serviço 60)."""
    if not is_sp_automatic(code):
        raise HTTPException(422, "Modelos oficiais automáticos não se aplicam ao perfil de estudo RGE Sul.")

    data = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})
    issues = scope_issues(project, data, code)
    if issues:
        raise HTTPException(422, "CPFL_ANEXOS_FORA_DO_ESCOPO · " + " ".join(issues))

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
        sheet = build_cpfl_portal_sheet(
            project, profile, dossier, eng, coords_bundle or {}, extra,
            can_export_editables=can_export_editables,
        )
        result[PORTAL_MIRROR_PDF] = render_portal_mirror_pdf(sheet, project, font_config=font_config)

    if key:
        name = applicable[key]
        return name, result[name]
    return result


def uses_official_bt_templates(project: Any, cfg: Any, code: str) -> bool:
    """Usa E/F/G oficiais apenas para CPFL SP dentro do escopo BT (sem bateria/indireta/out-of-scope)."""
    data = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(cfg or {})
    return is_sp_automatic(code) and not scope_issues(project, data, code)


def package_items(
    items: list[Any],
    cfg: Any,
    state: dict[str, Any] | None = None,
    code: str = "CPFL-P",
    project: Any = None,
) -> list[Any]:
    """Não oferecer substitutos genéricos para E e F, mesmo fora do recorte BT."""
    if not is_sp_automatic(code):
        return items
    kept = [item for item in items if not item.filename.startswith(("01_Formulario_", "02_Memorial_"))]
    if project is not None and not uses_official_bt_templates(project, cfg, code):
        return kept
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
            note="Confira as células preenchidas e as pendências do estudo.",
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
            note="Conferência dos dados dos anexos.",
        )
    )
    return cpfl_items + kept
