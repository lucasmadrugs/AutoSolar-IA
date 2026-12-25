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
        f'<div style="padding:4pt;background:#fff3cd;color:#713f12;font: bold 8pt sans-serif">'
        f"{escape(name)} · {GENERIC}<br>{escape(dossier.status_assinatura)}</div>"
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
    allocs = list(dossier.credit_allocations or [])
    if not dossier.remote_self_consumption and not allocs:
        body_section = (
            '<div style="padding:10pt;border:1px solid #94a3b8;background:#f8fafc;border-radius:4pt;margin:10pt 0;">'
            "<strong>NÃO APLICÁVEL:</strong> Modalidade Autoconsumo Local sem UCs beneficiárias nem solicitação de "
            "cadastro/alteração/descadastramento de compensação. Nenhum Anexo III é exigido para protocolo nesta configuração."
            "</div>"
        )
    else:
        primary = allocs[:7]
        overflow = allocs[7:]
        rows = "".join(
            f"<tr><td>{i}</td><td>{escape(r.uc_number)}</td><td>{escape(r.holder_name)}</td><td>{escape(r.address)}</td><td>{r.percentage:g}%</td></tr>"
            for i, r in enumerate(primary, start=1)
        )
        residuo = max(0.0, round(100.0 - float(dossier.credit_allocation_sum_pct), 2))
        overflow_html = ""
        if overflow:
            extra_rows = "".join(
                f"<tr><td>{i}</td><td>{escape(r.uc_number)}</td><td>{escape(r.holder_name)}</td><td>{escape(r.address)}</td><td>{r.percentage:g}%</td></tr>"
                for i, r in enumerate(overflow, start=8)
            )
            overflow_html = (
                '<div style="page-break-before:always;"></div>'
                f"{banner(dossier, 'Anexo III — Folha de Continuação (> 7 UCs beneficiárias)')}"
                "<h2>Continuação da Lista de UCs Beneficiárias (acima do limite de 7 linhas do formulário padrão)</h2>"
                '<p style="color:#92400e;font-size:9.5pt;"><strong>Atenção:</strong> A aceitação de folha de continuação acima de 7 '
                "beneficiárias não está formalmente confirmada na NDU 013 — confirme com a distribuidora antes do protocolo.</p>"
                f"<table><tr><th>#</th><th>UC</th><th>Titular</th><th>Endereço</th><th>Créditos</th></tr>{extra_rows}</table>"
            )
        body_section = (
            f"<table><tr><th>#</th><th>UC</th><th>Titular</th><th>Endereço</th><th>Créditos</th></tr>{rows}</table>"
            f"<p>Rateio informado às beneficiárias: <strong>{dossier.credit_allocation_sum_pct:g}%</strong> · "
            f"Resíduo na UC geradora: <strong>{residuo:g}%</strong> (total de {len(allocs)} beneficiária(s)).</p>"
            f"{overflow_html}"
        )
    mode = "Autoconsumo remoto" if dossier.remote_self_consumption else "Autoconsumo local (não aplicável)"
    from app.core.pdf_security import safe_weasyprint_url_fetcher

    return HTML(
        string=f"""<html lang="pt-BR"><style>body{{font:11pt sans-serif;color:#0F172A}}table{{width:100%;border-collapse:collapse}}td,th{{text-align:left;border-bottom:1px solid #ccc;padding:5pt;overflow-wrap:anywhere}}</style>
        {banner(dossier, "Anexo III")}<h1>Sistema de Compensação</h1>
        <p>{escape(project.client_name)} · UC geradora {escape(dossier.uc_number)}</p>
        <p>{escape(project.installation_address)} · {escape(project.utility_company)}</p><h2>{mode}</h2>
        {body_section}
        <br><br><hr>Titular ou procurador<br><br><br><hr>{escape(dossier.status_assinatura)}</html>""",
        url_fetcher=safe_weasyprint_url_fetcher,
    ).write_pdf(font_config=font_config)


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
