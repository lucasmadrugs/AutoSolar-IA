"""Entregáveis de estudo, separados dos arquivos produzidos por modelos oficiais."""

import io
from html import escape
from pathlib import PureWindowsPath

from openpyxl import Workbook
from openpyxl.styles import Font
from weasyprint import HTML

GENERIC = "MODELO GENÉRICO · substituir pelo formulário oficial antes do protocolo"
SHEET = "02_Memorial_Generico.xlsx"
COMPENSATION = "08_Anexo_III_Compensacao_Generico.pdf"
ART = "04_ART_TRT_Emitida.pdf"


def banner(dossier, name):
    from app.services.utility_modules import module_for

    mod = module_for(getattr(dossier, "utility_company", ""))
    if not (mod and getattr(mod, "SHOW_STUDY_BANNER", False)):
        return ""
    return (
        f'<div style="padding:5pt 8pt;margin:0 0 6pt 0;background:#F5F5F5;color:#111111;'
        f'border:0.6pt solid #111111;border-left:2.5pt solid #111111;'
        f'font:7.5pt/1.35 \'Liberation Sans\',Arial,\'DejaVu Sans\',sans-serif;">'
        f"<strong>{escape(name)} · {GENERIC}</strong><br/>{escape(dossier.status_assinatura)}</div>"
    )


def memorial_sheet(project, dossier):
    book = Workbook()
    ws = book.active
    ws.title = "Memorial genérico"
    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 90
    calc = dossier.calculations
    rows = [
        ("Anexo II", GENERIC),
        ("Projeto", project.code),
        ("Distribuidora", project.utility_company),
        ("Titular", project.client_name),
        ("UC", dossier.uc_number),
        ("Endereço", project.installation_address),
        ("Latitude SIRGAS 2000", dossier.latitude or "Confirmação pendente"),
        ("Longitude SIRGAS 2000", dossier.longitude or "Confirmação pendente"),
        ("Ligação", project.connection_type),
        ("Rede", calc.voltage_label),
        ("Disjuntor geral (A)", dossier.declared_entrance_breaker_a),
        ("Módulo", (project.sizing_details or {}).get("module_model")),
        ("Módulos", project.module_count),
        ("Potência unitária (Wp)", project.module_power_wp),
        ("Arranjo (kWp)", project.system_power_kwp),
        ("Inversor", project.inverter_model),
        ("Potência CA (kW)", project.inverter_power_kw),
        ("Proteção CA", calc.ac_breaker_specification),
        ("DPS", calc.dps_specification),
        ("Aterramento", calc.grounding_specification),
        ("Voc máxima (V)", calc.voc_max_corrected_v),
        ("Queda CC (%)", calc.dc_voltage_drop_pct),
        ("Queda CA (%)", calc.ac_voltage_drop_pct),
        ("Assinatura", dossier.status_assinatura),
    ]
    if dossier.linked_module_doc and dossier.linked_module_doc.integrador_id:
        from app.services.manual_module import ORIGIN
        rows.append(("Origem do módulo", ORIGIN))
    for i, row in enumerate(rows, 1):
        for j, value in enumerate(row, 1):
            cell = ws.cell(i, j, value)
            if isinstance(value, str):
                cell.data_type = "s"  # Dados da UC nunca são fórmulas.
            if i == 1 or j == 1:
                cell.font = Font(bold=True, color="0F172A")
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


def compensation_pdf(project, dossier, font_config):
    from app.core.pdf_security import safe_weasyprint_url_fetcher
    from app.services.abnt_document_style import abnt_page_css

    allocs = list(dossier.credit_allocations or [])
    if not dossier.remote_self_consumption and not allocs:
        body_section = (
            '<div class="abnt-notice">'
            "<strong>NÃO APLICÁVEL:</strong> Modalidade Autoconsumo Local sem UCs beneficiárias nem solicitação de "
            "cadastro/alteração/descadastramento de compensação. Nenhum Anexo III é exigido para protocolo nesta configuração."
            "</div>"
        )
    else:
        primary = allocs[:7]
        overflow = allocs[7:]
        rows = "".join(
            f'<tr><td class="center mono">{i}</td><td class="mono">{escape(r.uc_number)}</td>'
            f"<td>{escape(r.holder_name)}</td><td>{escape(r.address)}</td>"
            f'<td class="right mono">{r.percentage:g}%</td></tr>'
            for i, r in enumerate(primary, start=1)
        )
        residuo = max(0.0, round(100.0 - float(dossier.credit_allocation_sum_pct), 2))
        overflow_html = ""
        if overflow:
            extra_rows = "".join(
                f'<tr><td class="center mono">{i}</td><td class="mono">{escape(r.uc_number)}</td>'
                f"<td>{escape(r.holder_name)}</td><td>{escape(r.address)}</td>"
                f'<td class="right mono">{r.percentage:g}%</td></tr>'
                for i, r in enumerate(overflow, start=8)
            )
            overflow_html = (
                '<div class="page-break"></div>'
                f"{banner(dossier, 'Anexo III — Folha de Continuação (> 7 UCs beneficiárias)')}"
                "<h2>Continuação da lista de UCs beneficiárias</h2>"
                '<div class="abnt-notice"><strong>Atenção:</strong> A aceitação de folha de continuação acima de 7 '
                "beneficiárias não está formalmente confirmada na NDU 013 — confirme com a distribuidora antes do protocolo.</div>"
                '<table class="abnt-table"><thead><tr><th class="center" style="width:6%;">#</th>'
                '<th style="width:18%;">UC</th><th style="width:28%;">Titular</th>'
                '<th>Endereço</th><th class="right" style="width:12%;">Créditos</th></tr></thead>'
                f"<tbody>{extra_rows}</tbody></table>"
            )
        body_section = (
            '<table class="abnt-table"><thead><tr><th class="center" style="width:6%;">#</th>'
            '<th style="width:18%;">UC</th><th style="width:28%;">Titular</th>'
            '<th>Endereço</th><th class="right" style="width:12%;">Créditos</th></tr></thead>'
            f"<tbody>{rows}"
            f'<tr class="abnt-table-total"><td colspan="4" class="right">Total informado às beneficiárias ({len(allocs)} UC(s))</td>'
            f'<td class="right mono">{dossier.credit_allocation_sum_pct:g}%</td></tr>'
            "</tbody></table>"
            f'<p class="abnt-caption">Resíduo na UC geradora: <strong>{residuo:g}%</strong>.</p>'
            f"{overflow_html}"
        )
    mode = "Autoconsumo remoto" if dossier.remote_self_consumption else "Autoconsumo local (não aplicável)"
    css = abnt_page_css(
        running_header=f"Anexo III — Sistema de Compensação · {project.code}",
        footer_left=f"{project.utility_company} · UC geradora {dossier.uc_number}",
        footer_right=project.code,
        body_size_pt=9.0,
        body_line_height=1.4,
    )
    html_doc = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"/>
<title>Anexo III — Sistema de Compensação — {escape(project.code)}</title>
<style>{css}</style></head><body>
  {banner(dossier, "Anexo III")}
  <div class="abnt-header">
    <div class="abnt-header-main">
      <p class="abnt-kicker">Sistema de Compensação de Energia Elétrica (SCEE)</p>
      <h1>Sistema de Compensação</h1>
      <p class="abnt-subtitle">{escape(project.utility_company)} · Projeto <span class="mono">{escape(project.code)}</span></p>
    </div>
  </div>
  <h2>1. Identificação da unidade geradora</h2>
  <table class="abnt-kv">
    <tbody>
      <tr><th>Titular</th><td>{escape(project.client_name)}</td></tr>
      <tr><th>UC geradora</th><td class="mono">{escape(dossier.uc_number)}</td></tr>
      <tr><th>Endereço da instalação</th><td>{escape(project.installation_address)}</td></tr>
      <tr><th>Modalidade</th><td>{mode}</td></tr>
    </tbody>
  </table>
  <h2>2. Relação de rateio de créditos</h2>
  {body_section}
  <h2>3. Declaração e assinatura</h2>
  <div class="abnt-sig-grid" style="margin-top:16pt;">
    <div class="abnt-sig-col">
      <div class="abnt-sig-space"></div>
      <div class="abnt-sig-line"><strong>{escape(project.client_name)}</strong><br/>Titular ou procurador</div>
    </div>
    <div class="abnt-sig-col">
      <div class="abnt-sig-space"></div>
      <div class="abnt-sig-line">{escape(dossier.status_assinatura or "Assinatura / conferência")}</div>
    </div>
  </div>
</body></html>"""
    return HTML(string=html_doc, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=font_config)


def insert_memorial(files, pdf, excel):
    """O gerador do modelo é o dono dos dois nomes. Rejeitar caminhos, nunca reescrever."""
    for (name, content), extensions in ((pdf, (".pdf",)), (excel, (".xlsx", ".xls", ".xlsm"))):
        if (
            not name
            or PureWindowsPath(name).name != name
            or "\x00" in name
            or not name.lower().endswith(extensions)
            or name in files
        ):
            raise ValueError("Nome inválido ou duplicado para o Anexo II.")
        files[name] = content
