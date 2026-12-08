from __future__ import annotations

import base64
import html
import io
import mimetypes
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from weasyprint import HTML

from app.core.config import settings
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.proposal import ProposalAnalysisResponse

# Paleta Solar Tech
NAVY = "#0F172A"
SLATE_700 = "#334155"
SLATE_500 = "#64748B"
BORDER = "#E2E8F0"
BG_LIGHT = "#F8FAFC"
AMBER = "#F59E0B"
AMBER_DARK = "#D97706"
EMERALD = "#10B981"
EMERALD_DARK = "#047857"


def _fmt_brl(value: float) -> str:
    formatted = f"{abs(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-R$ {formatted}" if value < 0 else f"R$ {formatted}"


def _fmt_num(value: float, decimals: int = 1) -> str:
    formatted = f"{value:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return formatted


def _esc(value: str | None) -> str:
    return html.escape(value or "")


def _load_upload_as_data_uri(file_url: str | None) -> str | None:
    """Converte um arquivo salvo em /uploads/... para data URI base64 embutível no PDF."""
    if not file_url or not file_url.startswith("/uploads/"):
        return None
    rel_path = file_url.removeprefix("/uploads/")
    candidate = (settings.upload_path / rel_path).resolve()
    try:
        candidate.relative_to(settings.upload_path.resolve())
    except ValueError:
        return None
    if not candidate.is_file():
        return None
    mime_type, _ = mimetypes.guess_type(candidate.name)
    mime_type = mime_type or "image/png"
    b64 = base64.b64encode(candidate.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{b64}"


def _fig_to_svg_img(fig: plt.Figure, alt: str) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="svg", bbox_inches="tight", facecolor="white", edgecolor="none")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f'<img src="data:image/svg+xml;base64,{b64}" alt="{_esc(alt)}" class="chart-img" />'


def _build_consumption_vs_generation_svg(analysis: ProposalAnalysisResponse) -> str:
    """Gráfico vetorial (Matplotlib SVG) comparando Consumo vs. Geração mês a mês."""
    months = [item.month.split("/")[0] for item in analysis.monthly_comparison]
    consumption = [item.consumption_kwh for item in analysis.monthly_comparison]
    generation = [item.generation_kwh for item in analysis.monthly_comparison]

    fig, ax = plt.subplots(figsize=(7.4, 2.75), dpi=150)
    try:
        x = list(range(len(months)))
        width = 0.37

        ax.bar(
            [i - width / 2 for i in x],
            consumption,
            width=width,
            color=NAVY,
            label=f"Consumo Médio ({_fmt_num(analysis.avg_monthly_consumption_kwh, 0)} kWh/mês)",
            zorder=3,
        )
        ax.bar(
            [i + width / 2 for i in x],
            generation,
            width=width,
            color=AMBER,
            label=f"Geração Estimada ({_fmt_num(analysis.avg_monthly_generation_kwh, 0)} kWh/mês)",
            zorder=3,
        )

        # Linha tracejada da geração média
        ax.axhline(
            analysis.avg_monthly_generation_kwh,
            color=EMERALD_DARK,
            linestyle="--",
            linewidth=1.0,
            alpha=0.75,
            zorder=4,
        )

        max_val = max(max(consumption, default=100), max(generation, default=100), 100)
        ax.set_ylim(0, max_val * 1.22)
        ax.set_xticks(x)
        ax.set_xticklabels(months, fontsize=8.5, fontweight="bold", color=SLATE_700)
        ax.tick_params(axis="y", labelsize=8, colors=SLATE_500)
        ax.set_ylabel("Energia (kWh)", fontsize=8.5, fontweight="bold", color=SLATE_700)

        ax.yaxis.grid(True, linestyle="-", linewidth=0.5, color=BORDER, zorder=0)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.spines["left"].set_color("#CBD5E1")
        ax.spines["bottom"].set_color("#CBD5E1")

        # Rótulos discretos nas barras de geração
        for i, gen_val in enumerate(generation):
            ax.text(
                i + width / 2,
                gen_val + max_val * 0.025,
                f"{int(round(gen_val))}",
                ha="center",
                va="bottom",
                fontsize=6.8,
                fontweight="bold",
                color=AMBER_DARK,
            )

        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, 1.15),
            ncol=2,
            frameon=False,
            fontsize=8.2,
        )
        fig.tight_layout()
        return _fig_to_svg_img(fig, "Gráfico Comparativo Consumo vs Geração")
    finally:
        plt.close(fig)


def _build_payback_curve_svg(analysis: ProposalAnalysisResponse) -> str:
    """Gráfico vetorial (Matplotlib SVG) da curva de retorno de investimento em 25 anos."""
    years = [0] + [row.year_index for row in analysis.cash_flow_25y]
    cum_simple = [-analysis.final_price_brl] + [row.cumulative_simple_brl for row in analysis.cash_flow_25y]
    cum_disc = [-analysis.final_price_brl] + [row.cumulative_discounted_brl for row in analysis.cash_flow_25y]

    fig, ax = plt.subplots(figsize=(7.4, 2.75), dpi=150)
    try:
        ax.axhline(0, color=SLATE_500, linewidth=0.9, linestyle="-", zorder=2)

        ax.fill_between(
            years,
            cum_simple,
            0,
            where=[v >= 0 for v in cum_simple],
            interpolate=True,
            color=EMERALD,
            alpha=0.14,
            zorder=1,
        )
        ax.fill_between(
            years,
            cum_simple,
            0,
            where=[v < 0 for v in cum_simple],
            interpolate=True,
            color="#EF4444",
            alpha=0.10,
            zorder=1,
        )

        ax.plot(
            years,
            cum_simple,
            color=EMERALD,
            linewidth=2.3,
            label="Fluxo Acumulado Simples (R$)",
            zorder=4,
        )
        ax.plot(
            years,
            cum_disc,
            color=NAVY,
            linewidth=1.5,
            linestyle="--",
            label=f"Fluxo Acumulado Descontado (TMA {_fmt_num(analysis.discount_rate_annual_pct, 0)}% a.a.)",
            zorder=3,
        )

        # Destaque no ponto de Payback Simples
        pb = analysis.simple_payback_years
        if 0 < pb < 25:
            ax.scatter([pb], [0], color=AMBER, edgecolor=NAVY, s=48, zorder=6)
            max_y = max(cum_simple) if cum_simple else 10000
            ax.annotate(
                f"Payback: {analysis.simple_payback_label}",
                xy=(pb, 0),
                xytext=(min(pb + 2.4, 14.0), max_y * 0.28),
                fontsize=7.8,
                fontweight="bold",
                color=NAVY,
                bbox=dict(boxstyle="round,pad=0.35", facecolor="#FEF3C7", edgecolor=AMBER, linewidth=0.9),
                arrowprops=dict(arrowstyle="->", color=AMBER_DARK, lw=1.2),
                zorder=7,
            )

        ax.set_xlim(0, 25)
        ax.set_xticks([0, 2, 4, 6, 8, 10, 12, 15, 18, 20, 22, 25])
        ax.set_xlabel("Horizonte do Projeto (Anos)", fontsize=8.2, fontweight="bold", color=SLATE_700)
        ax.set_ylabel("Saldo Acumulado (R$)", fontsize=8.2, fontweight="bold", color=SLATE_700)
        ax.tick_params(labelsize=7.8, colors=SLATE_500)

        def _brl_axis(val: float, _pos: int) -> str:
            if abs(val) >= 1_000_000:
                return f"R$ {val / 1_000_000:.1f}M"
            if abs(val) >= 1_000:
                return f"R$ {val / 1_000:.0f}k"
            return f"R$ {val:.0f}"

        ax.yaxis.set_major_formatter(mticker.FuncFormatter(_brl_axis))
        ax.yaxis.grid(True, linestyle="-", linewidth=0.5, color=BORDER, zorder=0)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.spines["left"].set_color("#CBD5E1")
        ax.spines["bottom"].set_color("#CBD5E1")

        ax.legend(
            loc="upper left",
            frameon=True,
            facecolor="white",
            edgecolor=BORDER,
            fontsize=7.8,
        )
        fig.tight_layout()
        return _fig_to_svg_img(fig, "Curva de Retorno do Investimento 25 Anos")
    finally:
        plt.close(fig)


def _render_proposal_html(
    project: Project,
    profile: TechnicalProfile | None,
    analysis: ProposalAnalysisResponse,
) -> str:
    company_name = (profile.company_name if profile and profile.company_name else "AutoSolar IA Engenharia")
    company_cnpj = (profile.cnpj if profile and profile.cnpj else "CNPJ não informado")
    company_phone = (profile.phone if profile and profile.phone else "Telefone não informado")
    company_address = (profile.address if profile and profile.address else "Endereço corporativo")
    engineer_name = (profile.engineer_name if profile and profile.engineer_name else "Responsável Técnico")
    professional_title = (profile.professional_title if profile and profile.professional_title else "Engenheiro Eletricista")
    registration_number = (profile.registration_number if profile and profile.registration_number else "CREA / CFT")
    engineer_rnp = (profile.rnp if profile and profile.rnp else "")

    logo_uri = _load_upload_as_data_uri(profile.logo_url if profile else None)
    signature_uri = _load_upload_as_data_uri(profile.signature_url if profile else None)

    chart_energy_svg = _build_consumption_vs_generation_svg(analysis)
    chart_payback_svg = _build_payback_curve_svg(analysis)

    sizing = project.sizing_details or {}
    roof_area = _fmt_num(float(sizing.get("estimated_roof_area_m2", project.module_count * 2.58)), 1)
    fdi_pct = _fmt_num(float(sizing.get("fdi_percent", 110.0)), 1)
    string_cfg = str(sizing.get("string_configuration") or "Arranjo equilibrado por MPPT")
    breaker_spec = str(sizing.get("breaker_specification") or f"Disjuntor DIN {project.breaker_rating_a}A Curva C")
    voltage_drop = _fmt_num(float(sizing.get("voltage_drop_percent", 1.2)), 2)

    logo_block = (
        f'<div class="cover-logo-box"><img src="{logo_uri}" alt="Logotipo" /></div>'
        if logo_uri
        else f'<div class="cover-logo-fallback"><span>{_esc(company_name[:22])}</span></div>'
    )

    signature_block = (
        f'<img src="{signature_uri}" alt="Assinatura RT" class="signature-img" />'
        if signature_uri
        else '<div class="signature-placeholder">Assinatura Digitalizada do Responsável Técnico</div>'
    )

    equipment_rows = "\n".join(
        f"""
        <tr>
          <td class="td-strong">{_esc(item.category)}</td>
          <td>{_esc(item.brand)}</td>
          <td>{_esc(item.model)}</td>
          <td class="td-mono td-center">{_esc(item.quantity)}</td>
          <td class="td-warranty">{_esc(item.warranty)}</td>
        </tr>
        """
        for item in analysis.equipment_scope
    )

    # Tabela resumida de fluxo de caixa (anos marco para leitura limpa sem estourar a página)
    milestone_years = {1, 2, 3, 4, 5, 10, 15, 20, 25}
    cashflow_rows = "\n".join(
        f"""
        <tr class="{'row-highlight' if row.year_index in (5, 25) else ''}">
          <td class="td-mono td-center">Ano {row.year_index} ({row.calendar_year})</td>
          <td class="td-mono td-center">{int(row.fio_b_transition_pct)}%</td>
          <td class="td-mono td-right">{_fmt_num(row.generation_kwh, 0)}</td>
          <td class="td-mono td-right">{_fmt_brl(row.tariff_brl_kwh)}</td>
          <td class="td-mono td-right">{_fmt_brl(row.annual_savings_brl)}</td>
          <td class="td-mono td-right {'text-emerald' if row.cumulative_simple_brl >= 0 else 'text-red'}">{_fmt_brl(row.cumulative_simple_brl)}</td>
          <td class="td-mono td-right {'text-emerald' if row.cumulative_discounted_brl >= 0 else 'text-slate'}">{_fmt_brl(row.cumulative_discounted_brl)}</td>
        </tr>
        """
        for row in analysis.cash_flow_25y
        if row.year_index in milestone_years
    )

    financing_rows = "\n".join(
        f"""
        <tr>
          <td class="td-strong td-center">{opt.months}x</td>
          <td class="td-mono td-center">{_fmt_num(opt.monthly_rate_pct, 2)}% a.m.</td>
          <td class="td-mono td-right td-strong">{_fmt_brl(opt.installment_brl)}/mês</td>
          <td class="td-mono td-right {'text-emerald' if opt.monthly_net_delta_brl >= 0 else 'text-slate'}">
            {'+' if opt.monthly_net_delta_brl >= 0 else ''}{_fmt_brl(opt.monthly_net_delta_brl)}/mês
          </td>
        </tr>
        """
        for opt in analysis.financing_options
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <title>Proposta Comercial {_esc(project.code)} — {_esc(project.client_name)}</title>
  <style>
    @page {{
      size: A4 portrait;
      margin: 18mm 15mm 18mm 15mm;
      @top-left {{
        content: "{_esc(company_name)} · Proposta Comercial";
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 7.5pt;
        color: #64748B;
        border-bottom: 0.5pt solid #E2E8F0;
        padding-bottom: 4pt;
        margin-bottom: 6pt;
      }}
      @top-right {{
        content: "{_esc(project.code)}";
        font-family: "DejaVu Sans Mono", monospace;
        font-size: 7.5pt;
        font-weight: bold;
        color: #0F172A;
        border-bottom: 0.5pt solid #E2E8F0;
        padding-bottom: 4pt;
        margin-bottom: 6pt;
      }}
      @bottom-left {{
        content: "AutoSolar IA · Engenharia Fotovoltaica (Lei 14.300 / NBR 5410 / NBR 16690)";
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 7pt;
        color: #94A3B8;
        border-top: 0.5pt solid #E2E8F0;
        padding-top: 4pt;
      }}
      @bottom-right {{
        content: "Página " counter(page) " de " counter(pages);
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 7.5pt;
        font-weight: bold;
        color: #475569;
        border-top: 0.5pt solid #E2E8F0;
        padding-top: 4pt;
      }}
    }}

    @page cover {{
      size: A4 portrait;
      margin: 0;
      @top-left {{ content: none; }}
      @top-right {{ content: none; }}
      @bottom-left {{ content: none; }}
      @bottom-right {{ content: none; }}
    }}

    * {{
      box-sizing: border-box;
    }}

    body {{
      margin: 0;
      padding: 0;
      font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
      color: #0F172A;
      background: #FFFFFF;
      font-size: 9pt;
      line-height: 1.42;
    }}

    /* ===== CAPA MODERNA ===== */
    .cover-page {{
      page: cover;
      width: 210mm;
      height: 297mm;
      position: relative;
      background: #F8FAFC;
      overflow: hidden;
      page-break-after: always;
    }}

    .cover-hero {{
      background: #0F172A;
      color: #FFFFFF;
      padding: 18mm 18mm 28mm 20mm;
      position: relative;
      border-bottom: 4pt solid #F59E0B;
    }}

    .cover-accent-bar {{
      position: absolute;
      left: 0;
      top: 0;
      bottom: 0;
      width: 5.5mm;
      background: #F59E0B;
    }}

    .cover-top-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 18mm;
    }}

    .cover-logo-box {{
      background: #FFFFFF;
      border-radius: 8pt;
      padding: 6pt 12pt;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      max-width: 68mm;
      height: 20mm;
    }}

    .cover-logo-box img {{
      max-height: 15mm;
      max-width: 60mm;
      object-fit: contain;
    }}

    .cover-logo-fallback {{
      background: rgba(255, 255, 255, 0.08);
      border: 1pt solid rgba(245, 158, 11, 0.5);
      border-radius: 7pt;
      padding: 7pt 12pt;
      color: #F59E0B;
      font-weight: bold;
      font-size: 11pt;
      letter-spacing: 0.4pt;
    }}

    .cover-meta {{
      text-align: right;
      font-size: 8.5pt;
      color: #CBD5E1;
    }}

    .cover-meta strong {{
      display: block;
      font-family: "DejaVu Sans Mono", monospace;
      color: #F59E0B;
      font-size: 10.5pt;
      margin-bottom: 2pt;
    }}

    .cover-kicker {{
      display: inline-block;
      background: rgba(245, 158, 11, 0.16);
      color: #FBBF24;
      border: 0.8pt solid rgba(245, 158, 11, 0.45);
      border-radius: 4pt;
      padding: 3pt 8pt;
      font-size: 7.8pt;
      font-weight: bold;
      letter-spacing: 0.9pt;
      text-transform: uppercase;
      margin-bottom: 8mm;
    }}

    .cover-title {{
      margin: 0;
      font-size: 25pt;
      font-weight: 800;
      line-height: 1.15;
      letter-spacing: -0.5pt;
      color: #FFFFFF;
      max-width: 162mm;
    }}

    .cover-subtitle {{
      margin-top: 6mm;
      font-size: 10.5pt;
      color: #CBD5E1;
      max-width: 155mm;
    }}

    .cover-client-card {{
      margin: -14mm 18mm 0 18mm;
      background: #FFFFFF;
      border: 1pt solid #E2E8F0;
      border-radius: 10pt;
      padding: 14pt 16pt;
      position: relative;
      z-index: 2;
    }}

    .cover-client-label {{
      font-size: 7.5pt;
      font-weight: bold;
      text-transform: uppercase;
      letter-spacing: 0.8pt;
      color: #64748B;
      margin-bottom: 3pt;
    }}

    .cover-client-name {{
      font-size: 15.5pt;
      font-weight: 800;
      color: #0F172A;
      margin: 0 0 3pt 0;
    }}

    .cover-client-detail {{
      font-size: 8.8pt;
      color: #475569;
      margin: 0;
    }}

    .cover-metrics {{
      display: flex;
      gap: 8pt;
      margin: 10mm 18mm 0 18mm;
    }}

    .cover-metric-box {{
      flex: 1;
      background: #FFFFFF;
      border: 1pt solid #E2E8F0;
      border-radius: 9pt;
      padding: 11pt 10pt;
    }}

    .cover-metric-box.emerald {{
      background: #ECFDF5;
      border-color: #A7F3D0;
    }}

    .cover-metric-box .label {{
      font-size: 7pt;
      font-weight: bold;
      text-transform: uppercase;
      letter-spacing: 0.6pt;
      color: #64748B;
    }}

    .cover-metric-box.emerald .label {{
      color: #047857;
    }}

    .cover-metric-box .value {{
      margin-top: 4pt;
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 13.5pt;
      font-weight: 800;
      color: #0F172A;
    }}

    .cover-metric-box.emerald .value {{
      color: #047857;
    }}

    .cover-metric-box .sub {{
      margin-top: 2pt;
      font-size: 7.4pt;
      color: #64748B;
    }}

    .cover-highlights {{
      margin: 10mm 18mm 0 18mm;
      background: #FFFFFF;
      border: 1pt solid #E2E8F0;
      border-radius: 9pt;
      padding: 12pt 14pt;
    }}

    .cover-highlights h3 {{
      margin: 0 0 7pt 0;
      font-size: 9pt;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.6pt;
      color: #0F172A;
    }}

    .cover-highlights-grid {{
      display: flex;
      gap: 12pt;
    }}

    .cover-highlights-col {{
      flex: 1;
      font-size: 8.2pt;
      color: #334155;
    }}

    .cover-highlights-col p {{
      margin: 0 0 4pt 0;
    }}

    .cover-footer {{
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      background: #FFFFFF;
      border-top: 1pt solid #E2E8F0;
      padding: 11pt 18mm;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 7.8pt;
      color: #475569;
    }}

    .cover-footer strong {{
      color: #0F172A;
      font-size: 8.6pt;
    }}

    /* ===== SEÇÕES INTERNAS ===== */
    .section-page {{
      page-break-before: always;
    }}

    .section-page.first-content {{
      page-break-before: auto;
    }}

    .section-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      border-bottom: 1.5pt solid #0F172A;
      padding-bottom: 5pt;
      margin-bottom: 11pt;
    }}

    .section-num {{
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 8pt;
      font-weight: bold;
      color: #D97706;
      text-transform: uppercase;
      letter-spacing: 0.8pt;
    }}

    .section-title {{
      margin: 2pt 0 0 0;
      font-size: 13.5pt;
      font-weight: 800;
      color: #0F172A;
      letter-spacing: -0.2pt;
    }}

    .section-tag {{
      font-size: 7.2pt;
      font-weight: bold;
      color: #475569;
      background: #F1F5F9;
      border: 0.7pt solid #E2E8F0;
      border-radius: 4pt;
      padding: 3pt 7pt;
      white-space: nowrap;
      flex-shrink: 0;
    }}

    /* Cards Executivos */
    .kpi-grid {{
      display: flex;
      gap: 7pt;
      margin-bottom: 11pt;
      break-inside: avoid;
    }}

    .kpi-card {{
      flex: 1;
      background: #FFFFFF;
      border: 0.9pt solid #E2E8F0;
      border-radius: 8pt;
      padding: 9pt 9pt;
    }}

    .kpi-card.navy {{
      background: #0F172A;
      border-color: #0F172A;
      color: #FFFFFF;
    }}

    .kpi-card.emerald {{
      background: #ECFDF5;
      border-color: #A7F3D0;
    }}

    .kpi-card.amber {{
      background: #FFFBEB;
      border-color: #FDE68A;
    }}

    .kpi-label {{
      font-size: 6.8pt;
      font-weight: bold;
      text-transform: uppercase;
      letter-spacing: 0.5pt;
      color: #64748B;
    }}

    .kpi-card.navy .kpi-label {{ color: #CBD5E1; }}
    .kpi-card.emerald .kpi-label {{ color: #047857; }}
    .kpi-card.amber .kpi-label {{ color: #92400E; }}

    .kpi-value {{
      margin-top: 3pt;
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 12pt;
      font-weight: 800;
      color: #0F172A;
    }}

    .kpi-card.navy .kpi-value {{ color: #F59E0B; }}
    .kpi-card.emerald .kpi-value {{ color: #047857; }}

    .kpi-sub {{
      margin-top: 2pt;
      font-size: 7pt;
      color: #64748B;
    }}

    .kpi-card.navy .kpi-sub {{ color: #CBD5E1; }}
    .kpi-card.emerald .kpi-sub {{ color: #065F46; }}

    /* Painéis e Gráficos */
    .panel {{
      background: #FFFFFF;
      border: 0.9pt solid #E2E8F0;
      border-radius: 8pt;
      padding: 10pt 11pt;
      margin-bottom: 10pt;
      break-inside: avoid;
    }}

    .panel-title {{
      margin: 0 0 2pt 0;
      font-size: 9.5pt;
      font-weight: 800;
      color: #0F172A;
    }}

    .panel-subtitle {{
      margin: 0 0 8pt 0;
      font-size: 7.8pt;
      color: #64748B;
    }}

    .chart-wrap {{
      text-align: center;
      margin: 2pt 0;
    }}

    .chart-wrap svg,
    .chart-img {{
      width: 100%;
      height: auto;
      display: block;
    }}

    /* Comparativo Antes vs Depois */
    .compare-grid {{
      display: flex;
      gap: 9pt;
      break-inside: avoid;
    }}

    .compare-card {{
      flex: 1;
      border-radius: 8pt;
      padding: 9pt 11pt;
      border: 0.9pt solid #E2E8F0;
      background: #F8FAFC;
    }}

    .compare-card.after {{
      background: #ECFDF5;
      border-color: #A7F3D0;
    }}

    .compare-card h4 {{
      margin: 0 0 6pt 0;
      font-size: 8.5pt;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.4pt;
      color: #0F172A;
    }}

    .compare-card.after h4 {{
      color: #047857;
    }}

    .kv-row {{
      display: flex;
      justify-content: space-between;
      font-size: 8pt;
      padding: 2.5pt 0;
      border-bottom: 0.4pt solid rgba(148, 163, 184, 0.28);
    }}

    .kv-row:last-child {{
      border-bottom: none;
      padding-top: 4pt;
      font-weight: bold;
    }}

    /* Tabelas */
    table.data-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 7.9pt;
      margin-top: 4pt;
    }}

    table.data-table th {{
      background: #0F172A;
      color: #FFFFFF;
      font-size: 7pt;
      font-weight: bold;
      text-transform: uppercase;
      letter-spacing: 0.4pt;
      padding: 6pt 6pt;
      text-align: left;
    }}

    table.data-table td {{
      padding: 5.5pt 6pt;
      border-bottom: 0.6pt solid #E2E8F0;
      vertical-align: top;
      color: #334155;
    }}

    table.data-table tr {{
      break-inside: avoid;
    }}

    table.data-table tr:nth-child(even) td {{
      background: #F8FAFC;
    }}

    table.data-table tr.row-highlight td {{
      background: #ECFDF5;
      font-weight: bold;
    }}

    .td-strong {{ font-weight: bold; color: #0F172A; }}
    .td-mono {{ font-family: "DejaVu Sans Mono", monospace; font-size: 7.4pt; white-space: nowrap; }}
    .td-center {{ text-align: center; }}
    .td-right {{ text-align: right; }}
    .td-warranty {{ color: #047857; font-weight: 600; }}
    .text-emerald {{ color: #047857; font-weight: bold; }}
    .text-red {{ color: #B91C1C; }}
    .text-slate {{ color: #475569; }}

    /* Grid Técnico 2x3 */
    .spec-grid {{
      display: flex;
      flex-wrap: wrap;
      gap: 7pt;
      margin-top: 6pt;
    }}

    .spec-item {{
      width: calc(50% - 3.5pt);
      background: #F8FAFC;
      border: 0.7pt solid #E2E8F0;
      border-radius: 6pt;
      padding: 7pt 9pt;
      break-inside: avoid;
    }}

    .spec-item .s-label {{
      font-size: 6.8pt;
      font-weight: bold;
      text-transform: uppercase;
      color: #64748B;
    }}

    .spec-item .s-value {{
      margin-top: 2pt;
      font-size: 8.5pt;
      font-weight: 700;
      color: #0F172A;
    }}

    /* Mini KPI strip (6 itens financeiros) */
    .fin-strip {{
      display: flex;
      gap: 6pt;
      margin-bottom: 9pt;
      break-inside: avoid;
    }}

    .fin-pill {{
      flex: 1;
      border: 0.8pt solid #E2E8F0;
      background: #F8FAFC;
      border-radius: 7pt;
      padding: 7pt 6pt;
      text-align: center;
    }}

    .fin-pill.highlight {{
      background: #ECFDF5;
      border-color: #A7F3D0;
    }}

    .fin-pill .f-lbl {{
      font-size: 6.4pt;
      font-weight: bold;
      text-transform: uppercase;
      color: #64748B;
    }}

    .fin-pill.highlight .f-lbl {{ color: #047857; }}

    .fin-pill .f-val {{
      margin-top: 2.5pt;
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 9.6pt;
      font-weight: 800;
      color: #0F172A;
    }}

    .fin-pill.highlight .f-val {{ color: #047857; }}

    /* Condições comerciais & Aceite */
    .payment-grid {{
      display: flex;
      gap: 10pt;
      margin-bottom: 11pt;
      break-inside: avoid;
    }}

    .payment-card {{
      flex: 1;
      border: 0.9pt solid #E2E8F0;
      border-radius: 8pt;
      padding: 11pt 12pt;
      background: #FFFFFF;
    }}

    .payment-card.cash {{
      background: #ECFDF5;
      border-color: #A7F3D0;
    }}

    .cash-price {{
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 16pt;
      font-weight: 800;
      color: #047857;
      margin: 4pt 0;
    }}

    .notes-box {{
      background: #F8FAFC;
      border: 0.8pt solid #E2E8F0;
      border-left: 3pt solid #F59E0B;
      border-radius: 6pt;
      padding: 9pt 11pt;
      font-size: 8pt;
      color: #334155;
      margin-bottom: 12pt;
      break-inside: avoid;
    }}

    .acceptance-box {{
      border: 1pt solid #CBD5E1;
      border-radius: 9pt;
      padding: 12pt 14pt;
      background: #FFFFFF;
      break-inside: avoid;
    }}

    .acceptance-title {{
      margin: 0 0 4pt 0;
      font-size: 9.5pt;
      font-weight: 800;
      color: #0F172A;
      text-transform: uppercase;
      letter-spacing: 0.5pt;
    }}

    .acceptance-text {{
      margin: 0 0 12pt 0;
      font-size: 7.8pt;
      color: #475569;
    }}

    .signatures-row {{
      display: flex;
      gap: 18pt;
      align-items: flex-end;
    }}

    .sig-col {{
      flex: 1;
      text-align: center;
    }}

    .sig-stage {{
      height: 22mm;
      display: flex;
      align-items: flex-end;
      justify-content: center;
      padding-bottom: 3pt;
    }}

    .signature-img {{
      max-height: 18mm;
      max-width: 58mm;
      object-fit: contain;
    }}

    .signature-placeholder {{
      font-size: 7.2pt;
      font-style: italic;
      color: #94A3B8;
      padding-bottom: 4pt;
    }}

    .sig-line {{
      border-top: 0.9pt solid #0F172A;
      padding-top: 4pt;
      font-size: 8pt;
    }}

    .sig-line strong {{
      display: block;
      color: #0F172A;
    }}

    .sig-line span {{
      display: block;
      font-size: 7.2pt;
      color: #64748B;
    }}

    .footnote {{
      font-size: 7pt;
      color: #64748B;
      line-height: 1.4;
      margin-top: 6pt;
    }}
  </style>
</head>
<body>

  <!-- ==================== PÁGINA 1: CAPA MODERNA ==================== -->
  <section class="cover-page">
    <div class="cover-hero">
      <div class="cover-accent-bar"></div>
      <div class="cover-top-row">
        {logo_block}
        <div class="cover-meta">
          <strong>{_esc(project.code)}</strong>
          Emissão: {_esc(analysis.generated_at_br)}<br />
          Validade: {_esc(analysis.valid_until_br)}
        </div>
      </div>

      <div class="cover-kicker">Proposta Comercial &amp; Estudo de Viabilidade Solar</div>
      <h1 class="cover-title">{_esc(analysis.proposal_title)}</h1>
      <p class="cover-subtitle">
        Solução completa de geração distribuída dimensionada sob as normas NBR 5410, NBR 16690 e regras vigentes da Lei 14.300/2022 para a concessionária {_esc(project.utility_company)}.
      </p>
    </div>

    <div class="cover-client-card">
      <div class="cover-client-label">Preparada Especialmente Para</div>
      <h2 class="cover-client-name">{_esc(project.client_name)}</h2>
      <p class="cover-client-detail">
        {_esc(project.installation_address)}
        {f" · CPF/CNPJ: {_esc(project.client_document)}" if project.client_document else ""}
      </p>
    </div>

    <div class="cover-metrics">
      <div class="cover-metric-box">
        <div class="label">Potência Instalada</div>
        <div class="value">{_fmt_num(project.system_power_kwp, 2)} kWp</div>
        <div class="sub">{project.module_count} módulos × {project.module_power_wp} Wp</div>
      </div>
      <div class="cover-metric-box">
        <div class="label">Geração Anual Est.</div>
        <div class="value">{_fmt_num(analysis.annual_generation_year1_kwh, 0)} kWh</div>
        <div class="sub">HSP {_fmt_num(analysis.hsp_annual_avg, 2)} ({_esc(analysis.detected_location)})</div>
      </div>
      <div class="cover-metric-box emerald">
        <div class="label">Economia no 1º Ano</div>
        <div class="value">{_fmt_brl(analysis.annual_savings_year1_brl)}</div>
        <div class="sub">Redução média de {_fmt_num(analysis.bill_reduction_pct, 1)}% na fatura</div>
      </div>
    </div>

    <div class="cover-highlights">
      <h3>Resumo Técnico &amp; Financeiro do Projeto</h3>
      <div class="cover-highlights-grid">
        <div class="cover-highlights-col">
          <p><strong>Concessionária:</strong> {_esc(project.utility_company)} ({_esc(project.connection_type)})</p>
          <p><strong>Inversor:</strong> {_esc(project.inverter_model)}</p>
          <p><strong>Proteção CA:</strong> Disjuntor {project.breaker_rating_a}A · Cabo {_fmt_num(project.ac_cable_section_mm2, 0)} mm²</p>
        </div>
        <div class="cover-highlights-col">
          <p><strong>Investimento Total:</strong> {_fmt_brl(analysis.final_price_brl)}</p>
          <p><strong>Payback Simples:</strong> {_esc(analysis.simple_payback_label)}</p>
          <p><strong>Retorno em 25 anos:</strong> {_fmt_brl(analysis.total_25y_savings_brl)}</p>
        </div>
      </div>
    </div>

    <div class="cover-footer">
      <div>
        <strong>{_esc(company_name)}</strong><br />
        CNPJ: {_esc(company_cnpj)} · {_esc(company_phone)}<br />
        {_esc(company_address)}
      </div>
      <div style="text-align: right;">
        <strong>{_esc(engineer_name)}</strong><br />
        {_esc(professional_title)}<br />
        {_esc(registration_number)}{f" · RNP {_esc(engineer_rnp)}" if engineer_rnp else ""}
      </div>
    </div>
  </section>

  <!-- ==================== PÁGINA 2: RESUMO EXECUTIVO & GRÁFICO ==================== -->
  <section class="section-page first-content">
    <div class="section-header">
      <div>
        <div class="section-num">Seção 01</div>
        <h2 class="section-title">Resumo Executivo &amp; Balanço Energético</h2>
      </div>
      <span class="section-tag">{_esc(analysis.detected_location)} · HSP {_fmt_num(analysis.hsp_annual_avg, 2)} kWh/m²·dia</span>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card navy">
        <div class="kpi-label">Investimento Total</div>
        <div class="kpi-value">{_fmt_brl(analysis.final_price_brl)}</div>
        <div class="kpi-sub">{_fmt_brl(analysis.price_per_wp_brl)}/Wp · À vista {_fmt_brl(analysis.cash_price_brl)}</div>
      </div>
      <div class="kpi-card amber">
        <div class="kpi-label">Payback Estimado</div>
        <div class="kpi-value" style="font-size: 10pt; white-space: nowrap;">{_esc(analysis.simple_payback_label)}</div>
        <div class="kpi-sub">Descontado: {_esc(analysis.discounted_payback_label)}</div>
      </div>
      <div class="kpi-card emerald">
        <div class="kpi-label">Economia no 1º Ano</div>
        <div class="kpi-value">{_fmt_brl(analysis.annual_savings_year1_brl)}</div>
        <div class="kpi-sub">Média {_fmt_brl(analysis.avg_monthly_savings_brl)}/mês</div>
      </div>
      <div class="kpi-card emerald">
        <div class="kpi-label">Redução na Fatura</div>
        <div class="kpi-value">{_fmt_num(analysis.bill_reduction_pct, 1)}%</div>
        <div class="kpi-sub">Já incluindo Fio B + CIP</div>
      </div>
    </div>

    <div class="panel">
      <h3 class="panel-title">Consumo Médio vs. Geração Estimada (Mês a Mês)</h3>
      <p class="panel-subtitle">
        Simulação sazonal com irradiação solar de {_esc(analysis.detected_location)} (HSP {_fmt_num(analysis.hsp_annual_avg, 2)} kWh/m²·dia) e perdas técnicas globais de {_fmt_num(analysis.system_losses_pct, 1)}% (PR {_fmt_num(analysis.performance_ratio * 100, 1)}%).
      </p>
      <div class="chart-wrap">
        {chart_energy_svg}
      </div>
    </div>

    <div class="compare-grid">
      <div class="compare-card">
        <h4>Cenário Atual — Sem Energia Solar</h4>
        <div class="kv-row"><span>Consumo médio mensal</span><span class="td-mono">{_fmt_num(analysis.avg_monthly_consumption_kwh, 0)} kWh/mês</span></div>
        <div class="kv-row"><span>Tarifa de referência ({_esc(project.utility_company)})</span><span class="td-mono">{_fmt_brl(project.tariff_brl_kwh)}/kWh</span></div>
        <div class="kv-row"><span>Iluminação Pública (CIP/COSIP)</span><span class="td-mono">{_fmt_brl(analysis.cip_monthly_brl)}/mês</span></div>
        <div class="kv-row"><span>Fatura média mensal atual</span><span class="td-mono">{_fmt_brl(analysis.avg_bill_without_solar_brl)}/mês</span></div>
      </div>
      <div class="compare-card after">
        <h4>Cenário Solar — Lei 14.300 (GD II)</h4>
        <div class="kv-row"><span>Geração média mensal (Ano 1)</span><span class="td-mono">{_fmt_num(analysis.avg_monthly_generation_kwh, 0)} kWh/mês</span></div>
        <div class="kv-row"><span>Fio B vigente ({analysis.base_year}: {int(analysis.fio_b_year1_transition_pct)}%) + Disp.</span><span class="td-mono">{analysis.availability_cost_kwh} kWh ({_esc(project.connection_type)})</span></div>
        <div class="kv-row"><span>Nova fatura média estimada (c/ CIP)</span><span class="td-mono">{_fmt_brl(analysis.avg_bill_with_solar_brl)}/mês</span></div>
        <div class="kv-row"><span>Economia líquida mensal média</span><span class="td-mono text-emerald">{_fmt_brl(analysis.avg_monthly_savings_brl)}/mês</span></div>
      </div>
    </div>
  </section>

  <!-- ==================== PÁGINA 3: ESCOPO TÉCNICO E EQUIPAMENTOS ==================== -->
  <section class="section-page">
    <div class="section-header">
      <div>
        <div class="section-num">Seção 02</div>
        <h2 class="section-title">Escopo Técnico, Equipamentos e Garantias</h2>
      </div>
      <span class="section-tag">Sistema {_fmt_num(project.system_power_kwp, 2)} kWp · {_esc(project.connection_type)}</span>
    </div>

    <div class="panel">
      <h3 class="panel-title">Lista de Equipamentos, Materiais e Serviços Inclusos</h3>
      <p class="panel-subtitle">
        Equipamentos homologados pelo INMETRO com assistência técnica nacional e garantia formal de fábrica.
      </p>
      <table class="data-table">
        <thead>
          <tr>
            <th style="width: 19%;">Item</th>
            <th style="width: 15%;">Marca / Padrão</th>
            <th style="width: 34%;">Modelo e Especificação</th>
            <th style="width: 11%; text-align: center;">Qtd.</th>
            <th style="width: 21%;">Garantia</th>
          </tr>
        </thead>
        <tbody>
          {equipment_rows}
        </tbody>
      </table>
    </div>

    <div class="panel">
      <h3 class="panel-title">Memorial Resumido de Engenharia (NBR 5410 / NBR 16690)</h3>
      <div class="spec-grid">
        <div class="spec-item">
          <div class="s-label">Concessionária &amp; Padrão</div>
          <div class="s-value">{_esc(project.utility_company)} · {_esc(project.connection_type)} (Disp. {analysis.availability_cost_kwh} kWh)</div>
        </div>
        <div class="spec-item">
          <div class="s-label">Inversor &amp; Relação CC/CA (FDI)</div>
          <div class="s-value">{_esc(project.inverter_model)} · FDI {fdi_pct}%</div>
        </div>
        <div class="spec-item">
          <div class="s-label">Arranjo de Strings / MPPT</div>
          <div class="s-value">{_esc(string_cfg)}</div>
        </div>
        <div class="spec-item">
          <div class="s-label">Disjuntor de Proteção CA</div>
          <div class="s-value">{_esc(breaker_spec)}</div>
        </div>
        <div class="spec-item">
          <div class="s-label">Cabeamento &amp; Queda de Tensão</div>
          <div class="s-value">CA {_fmt_num(project.ac_cable_section_mm2, 0)} mm² (ΔV {voltage_drop}%) · CC Solar {_fmt_num(project.dc_cable_section_mm2, 0)} mm²</div>
        </div>
        <div class="spec-item">
          <div class="s-label">Área Útil de Telhado Estimada</div>
          <div class="s-value">{roof_area} m² para {project.module_count} módulos</div>
        </div>
      </div>
    </div>

    <div class="compare-grid">
      <div class="compare-card">
        <h4>Responsabilidade Técnica</h4>
        <div class="kv-row"><span>Profissional</span><span class="td-strong">{_esc(engineer_name)}</span></div>
        <div class="kv-row"><span>Formação</span><span>{_esc(professional_title)}</span></div>
        <div class="kv-row"><span>Registro Profissional</span><span class="td-mono">{_esc(registration_number)}</span></div>
        <div class="kv-row"><span>RNP</span><span class="td-mono">{_esc(engineer_rnp or "N/A")}</span></div>
      </div>
      <div class="compare-card after">
        <h4>Impacto Ambiental em 25 Anos</h4>
        <div class="kv-row"><span>Energia limpa gerada (Ano 1)</span><span class="td-mono">{_fmt_num(analysis.annual_generation_year1_kwh, 0)} kWh</span></div>
        <div class="kv-row"><span>Emissões de CO₂ evitadas (25 anos)</span><span class="td-mono text-emerald">{_fmt_num(analysis.co2_avoided_25y_tons, 1)} tCO₂</span></div>
        <div class="kv-row"><span>Equivalente em árvores plantadas</span><span class="td-mono text-emerald">{analysis.trees_equivalent_25y} árvores</span></div>
        <div class="kv-row"><span>Fator SIN Brasil (MCTI)</span><span class="td-mono">0,0817 kgCO₂/kWh</span></div>
      </div>
    </div>
  </section>

  <!-- ==================== PÁGINA 4: ANÁLISE FINANCEIRA & PAYBACK ==================== -->
  <section class="section-page">
    <div class="section-header">
      <div>
        <div class="section-num">Seção 03</div>
        <h2 class="section-title">Análise Financeira, Lei 14.300 &amp; Fluxo de Caixa (25 Anos)</h2>
      </div>
      <span class="section-tag">Inflação Energética {_fmt_num(analysis.energy_inflation_annual_pct, 1)}% a.a. · TMA {_fmt_num(analysis.discount_rate_annual_pct, 1)}% a.a.</span>
    </div>

    <div class="fin-strip">
      <div class="fin-pill">
        <div class="f-lbl">Payback Simples</div>
        <div class="f-val">{_fmt_num(analysis.simple_payback_years, 1)} anos</div>
      </div>
      <div class="fin-pill">
        <div class="f-lbl">Payback Descontado</div>
        <div class="f-val">{_fmt_num(analysis.discounted_payback_years or 25.0, 1)} anos</div>
      </div>
      <div class="fin-pill highlight">
        <div class="f-lbl">TIR (% a.a.)</div>
        <div class="f-val">{_fmt_num(analysis.irr_annual_pct, 1)}%</div>
      </div>
      <div class="fin-pill highlight">
        <div class="f-lbl">VPL (25 anos)</div>
        <div class="f-val">{_fmt_brl(analysis.npv_brl)}</div>
      </div>
      <div class="fin-pill highlight">
        <div class="f-lbl">Lucro Líquido 25a</div>
        <div class="f-val">{_fmt_brl(analysis.net_profit_25y_brl)}</div>
      </div>
    </div>

    <div class="panel">
      <h3 class="panel-title">Curva de Retorno do Investimento (Payback &amp; Fluxo Acumulado)</h3>
      <p class="panel-subtitle">
        Evolução do retorno líquido considerando escalonamento do Fio B (Lei 14.300), degradação dos módulos (0,55%/ano), O&amp;M preventivo (0,4%/ano) e reajuste tarifário estimado.
      </p>
      <div class="chart-wrap">
        {chart_payback_svg}
      </div>
    </div>

    <div class="panel">
      <h3 class="panel-title">Tabela Resumida de Fluxo de Caixa (Horizonte de 25 Anos)</h3>
      <table class="data-table">
        <thead>
          <tr>
            <th style="text-align: center;">Período</th>
            <th style="text-align: center;">Fio B GD II</th>
            <th style="text-align: right;">Geração (kWh)</th>
            <th style="text-align: right;">Tarifa Est.</th>
            <th style="text-align: right;">Economia Anual</th>
            <th style="text-align: right;">Acum. Simples</th>
            <th style="text-align: right;">Acum. Descontado</th>
          </tr>
        </thead>
        <tbody>
          {cashflow_rows}
        </tbody>
      </table>
      <p class="footnote">
        <strong>Premissas aplicadas:</strong> Transição legal do Fio B ({int(analysis.fio_b_share_pct)}% da tarifa) conforme Art. 27 da Lei 14.300/2022 (60% em 2026, 75% em 2027, 90% em 2028 e 100% conservador a partir de 2029); autoconsumo instantâneo (simultaneidade) de {int(analysis.simultaneity_pct)}% isento de Fio B; custo de disponibilidade {analysis.availability_cost_kwh} kWh; CIP mensal inicial {_fmt_brl(analysis.cip_monthly_brl)}; inflação energética {_fmt_num(analysis.energy_inflation_annual_pct, 1)}% a.a.; TMA {_fmt_num(analysis.discount_rate_annual_pct, 1)}% a.a.
      </p>
    </div>
  </section>

  <!-- ==================== PÁGINA 5: CONDIÇÕES COMERCIAIS E ACEITE ==================== -->
  <section class="section-page">
    <div class="section-header">
      <div>
        <div class="section-num">Seção 04</div>
        <h2 class="section-title">Condições Comerciais, Pagamento e Aceite</h2>
      </div>
      <span class="section-tag">Proposta válida até {_esc(analysis.valid_until_br)}</span>
    </div>

    <div class="payment-grid">
      <div class="payment-card cash">
        <div class="kpi-label" style="color: #047857;">Opção 1 · Pagamento à Vista (PIX / Transferência)</div>
        <div class="cash-price">{_fmt_brl(analysis.cash_price_brl)}</div>
        <p style="margin: 0 0 6pt 0; font-size: 8pt; color: #065F46;">
          Desconto comercial de <strong>{_fmt_num(analysis.cash_discount_percent, 1)}%</strong> sobre o valor de tabela ({_fmt_brl(analysis.final_price_brl)}).
        </p>
        <div class="kv-row"><span>Na aprovação da proposta</span><span class="td-strong">60% ({_fmt_brl(analysis.cash_price_brl * 0.6)})</span></div>
        <div class="kv-row"><span>Na entrega dos equipamentos</span><span class="td-strong">30% ({_fmt_brl(analysis.cash_price_brl * 0.3)})</span></div>
        <div class="kv-row"><span>Na vistoria / homologação</span><span class="td-strong">10% ({_fmt_brl(analysis.cash_price_brl * 0.1)})</span></div>
      </div>

      <div class="payment-card">
        <div class="kpi-label">Opção 2 · Financiamento Solar (Parcelas Estimadas)</div>
        <p style="margin: 3pt 0 6pt 0; font-size: 7.8pt; color: #475569;">
          Simulação Tabela Price sobre {_fmt_brl(analysis.final_price_brl)} comparada à economia média de <strong>{_fmt_brl(analysis.avg_monthly_savings_brl)}/mês</strong> (sujeito à aprovação de crédito):
        </p>
        <table class="data-table">
          <thead>
            <tr>
              <th style="text-align: center;">Prazo</th>
              <th style="text-align: center;">Taxa Ref.</th>
              <th style="text-align: right;">Parcela Est.</th>
              <th style="text-align: right;">Saldo vs. Econ.</th>
            </tr>
          </thead>
          <tbody>
            {financing_rows}
          </tbody>
        </table>
      </div>
    </div>

    <div class="notes-box">
      <strong style="color: #0F172A;">Condições Gerais, Prazo e Validade ({analysis.validity_days} dias):</strong><br />
      {_esc(analysis.commercial_notes)}
    </div>

    <div class="acceptance-box">
      <h3 class="acceptance-title">Termo de Aceite da Proposta Comercial</h3>
      <p class="acceptance-text">
        Declaro estar de acordo com o escopo técnico, equipamentos especificados, garantias e condições comerciais descritas nesta proposta <strong>{_esc(project.code)}</strong>, autorizando a empresa <strong>{_esc(company_name)}</strong> a iniciar os trâmites de vistoria técnica e elaboração do projeto junto à concessionária {_esc(project.utility_company)}.
      </p>

      <div class="signatures-row">
        <div class="sig-col">
          <div class="sig-stage">
            {signature_block}
          </div>
          <div class="sig-line">
            <strong>{_esc(engineer_name)}</strong>
            <span>{_esc(professional_title)} · {_esc(registration_number)}</span>
            <span>{_esc(company_name)}</span>
          </div>
        </div>

        <div class="sig-col">
          <div class="sig-stage"></div>
          <div class="sig-line">
            <strong>{_esc(project.client_name)}</strong>
            <span>{_esc(project.client_document or "CPF / CNPJ do Contratante")}</span>
            <span>Aceito em: ____ / ____ / {analysis.base_year}</span>
          </div>
        </div>
      </div>
    </div>
  </section>

</body>
</html>
"""


def generate_commercial_proposal_pdf(
    project: Project,
    profile: TechnicalProfile | None,
    analysis: ProposalAnalysisResponse,
) -> bytes:
    """Gera o PDF A4 determinístico da Proposta Comercial via WeasyPrint + Matplotlib SVG."""
    rendered_html = _render_proposal_html(project=project, profile=profile, analysis=analysis)
    pdf_bytes = HTML(string=rendered_html).write_pdf()
    assert pdf_bytes is not None
    return pdf_bytes
