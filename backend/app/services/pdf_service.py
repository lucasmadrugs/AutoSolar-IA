from __future__ import annotations

import base64
import gc
import html
import io
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from weasyprint import HTML
from weasyprint.text.fonts import FontConfiguration

from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.proposal import ProposalAnalysisResponse, ProposalBrandingConfig

# Paleta oficial AUTOSOLAR IA (#11182B + #F5A114 + #10B981)
NAVY = "#11182B"
SLATE_700 = "#334155"
SLATE_500 = "#64748B"
BORDER = "#E2E8F0"
BG_LIGHT = "#F8FAFC"
AMBER = "#F5A114"
AMBER_DARK = "#D98B08"
EMERALD = "#10B981"
EMERALD_DARK = "#047857"

BRAND_ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets" / "brand"
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


@lru_cache(maxsize=4)
def _load_platform_brand_logo_data_uri(variant: str = "light") -> str | None:
    """Carrega a logo oficial AUTOSOLAR IA como fallback institucional quando o integrador não configurou marca própria."""
    filename = "autosolar-logo-dark.png" if variant == "dark" else "autosolar-logo-light.png"
    logo_path = BRAND_ASSETS_DIR / filename
    if not logo_path.exists():
        return None
    b64 = base64.b64encode(logo_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _normalize_hex(color: str | None, fallback: str) -> str:
    if color and _HEX_RE.match(color.strip()):
        return color.strip().upper()
    return fallback


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def _mix_with_white(hex_color: str, white_ratio: float) -> str:
    """Mistura uma cor HEX com branco (0.0 = cor pura, 1.0 = branco) para fundos suaves."""
    r, g, b = _hex_to_rgb(hex_color)
    nr = round(r + (255 - r) * white_ratio)
    ng = round(g + (255 - g) * white_ratio)
    nb = round(b + (255 - b) * white_ratio)
    return _rgb_to_hex(nr, ng, nb)


def _darken_hex(hex_color: str, factor: float = 0.72) -> str:
    """Escurece uma cor HEX para texto/bordas legíveis sobre fundos claros."""
    r, g, b = _hex_to_rgb(hex_color)
    return _rgb_to_hex(round(r * factor), round(g * factor), round(b * factor))


def _rgba(hex_color: str, alpha: float) -> str:
    r, g, b = _hex_to_rgb(hex_color)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def _relative_luminance(hex_color: str) -> float:
    r, g, b = _hex_to_rgb(hex_color)
    vals = []
    for c in (r, g, b):
        s = c / 255.0
        vals.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def _contrast_text_on(hex_color: str) -> str:
    """Garante contraste WCAG escolhendo texto branco ou grafite conforme luminância do fundo."""
    return "#0F172A" if _relative_luminance(hex_color) > 0.42 else "#FFFFFF"


def _contrast_subtext_on(hex_color: str) -> str:
    return "#334155" if _relative_luminance(hex_color) > 0.42 else "#CBD5E1"


def _readable_on_white(hex_color: str) -> str:
    """Escurece cores muito claras (ex.: amarelo) quando usadas como texto sobre fundo branco."""
    if _relative_luminance(hex_color) > 0.36:
        return _darken_hex(hex_color, 0.62)
    return hex_color


def _build_palette(branding: ProposalBrandingConfig) -> dict[str, str]:
    primary = _normalize_hex(branding.primary_color, NAVY)
    accent = _normalize_hex(branding.accent_color, AMBER)
    highlight = _normalize_hex(branding.highlight_color, EMERALD)

    return {
        "primary": primary,
        "primary_dark": _darken_hex(primary, 0.80),
        "primary_soft": _mix_with_white(primary, 0.92),
        "primary_border": _mix_with_white(primary, 0.72),
        "primary_text": _contrast_text_on(primary),
        "primary_subtext": _contrast_subtext_on(primary),
        "primary_on_white": _readable_on_white(primary),
        "accent": accent,
        "accent_dark": _darken_hex(accent, 0.74),
        "accent_on_white": _readable_on_white(accent),
        "accent_soft": _mix_with_white(accent, 0.89),
        "accent_border": _mix_with_white(accent, 0.58),
        "accent_text": _contrast_text_on(accent),
        "accent_rgba_18": _rgba(accent, 0.18),
        "accent_rgba_48": _rgba(accent, 0.48),
        "highlight": highlight,
        "highlight_dark": _darken_hex(highlight, 0.68),
        "highlight_on_white": _readable_on_white(highlight),
        "highlight_soft": _mix_with_white(highlight, 0.90),
        "highlight_border": _mix_with_white(highlight, 0.62),
    }


def _fmt_brl(value: float) -> str:
    formatted = f"{abs(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-R$ {formatted}" if value < 0 else f"R$ {formatted}"


def _fmt_num(value: float, decimals: int = 1) -> str:
    return f"{value:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _esc(value: str | None) -> str:
    return html.escape(value or "")


def _load_upload_as_data_uri(file_url: str | None, tenant: str) -> str | None:
    """Lê imagem do storage privado (local_private / S3 / Supabase) e devolve Data URI base64."""
    from app.services.storage_service import load_private_asset_as_data_uri

    return load_private_asset_as_data_uri(file_url, expected_integrador_id=tenant)


def _resolve_proposal_logo_uri(
    profile: TechnicalProfile | None,
    branding: ProposalBrandingConfig,
) -> str | None:
    """Prioriza a logo da integradora; só usa a logo oficial AUTOSOLAR IA quando não há logo nem razão social cadastrada."""
    if not branding.show_company_logo:
        return None
    if profile and profile.logo_url:
        custom = _load_upload_as_data_uri(profile.logo_url, profile.integrador_id)
        if custom:
            return custom
    if not profile or not (profile.company_name or "").strip():
        return _load_platform_brand_logo_data_uri("light")
    return None


def _get_matplotlib():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker

    return plt, mticker


def _fig_to_svg_img(fig: Any, alt: str) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="svg", bbox_inches="tight", facecolor="white", edgecolor="none")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f'<img src="data:image/svg+xml;base64,{b64}" alt="{_esc(alt)}" class="chart-img" />'


def _build_consumption_vs_generation_svg(
    analysis: ProposalAnalysisResponse,
    palette: dict[str, str],
    *,
    compact: bool = False,
) -> str:
    """Gráfico vetorial (Matplotlib SVG) comparando Consumo vs. Geração mês a mês nas cores da integradora."""
    plt, _ = _get_matplotlib()
    months = [item.month.split("/")[0] for item in analysis.monthly_comparison]
    consumption = [item.consumption_kwh for item in analysis.monthly_comparison]
    generation = [item.generation_kwh for item in analysis.monthly_comparison]

    fig_h = 2.15 if compact else 2.65
    fig, ax = plt.subplots(figsize=(7.4, fig_h), dpi=150)
    try:
        x = list(range(len(months)))
        width = 0.37

        ax.bar(
            [i - width / 2 for i in x],
            consumption,
            width=width,
            color=palette["primary"],
            label=f"Consumo Médio ({_fmt_num(analysis.avg_monthly_consumption_kwh, 0)} kWh/mês)",
            zorder=3,
        )
        ax.bar(
            [i + width / 2 for i in x],
            generation,
            width=width,
            color=palette["accent"],
            label=f"Geração Estimada ({_fmt_num(analysis.avg_monthly_generation_kwh, 0)} kWh/mês)",
            zorder=3,
        )

        ax.axhline(
            analysis.avg_monthly_generation_kwh,
            color=palette["highlight_dark"],
            linestyle="--",
            linewidth=1.0,
            alpha=0.80,
            zorder=4,
        )

        max_val = max(max(consumption, default=100), max(generation, default=100), 100)
        ax.set_ylim(0, max_val * 1.24)
        ax.set_xticks(x)
        ax.set_xticklabels(months, fontsize=8.0 if compact else 8.4, fontweight="bold", color=SLATE_700)
        ax.tick_params(axis="y", labelsize=7.5 if compact else 8.0, colors=SLATE_500)
        ax.set_ylabel("Energia (kWh)", fontsize=8.0 if compact else 8.5, fontweight="bold", color=SLATE_700)

        ax.yaxis.grid(True, linestyle="-", linewidth=0.5, color=BORDER, zorder=0)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.spines["left"].set_color("#CBD5E1")
        ax.spines["bottom"].set_color("#CBD5E1")

        for i, gen_val in enumerate(generation):
            ax.text(
                i + width / 2,
                gen_val + max_val * 0.025,
                f"{int(round(gen_val))}",
                ha="center",
                va="bottom",
                fontsize=6.5 if compact else 6.8,
                fontweight="bold",
                color=palette["accent_on_white"],
            )

        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, 1.18 if compact else 1.15),
            ncol=2,
            frameon=False,
            fontsize=7.8 if compact else 8.2,
        )
        fig.tight_layout()
        return _fig_to_svg_img(fig, "Gráfico Comparativo Consumo vs Geração")
    finally:
        plt.close(fig)


def _build_payback_curve_svg(
    analysis: ProposalAnalysisResponse,
    palette: dict[str, str],
) -> str:
    """Gráfico vetorial (Matplotlib SVG) da curva de retorno de investimento em 25 anos nas cores da integradora."""
    if analysis.partial_budget:
        return "<p>Retorno pendente de precificação completa.</p>"
    plt, mticker = _get_matplotlib()
    years = [0] + [row.year_index for row in analysis.cash_flow_25y]
    cum_simple = [-analysis.final_price_brl] + [row.cumulative_simple_brl for row in analysis.cash_flow_25y]
    cum_disc = [-analysis.final_price_brl] + [row.cumulative_discounted_brl for row in analysis.cash_flow_25y]

    fig, ax = plt.subplots(figsize=(7.4, 2.65), dpi=150)
    try:
        ax.axhline(0, color=SLATE_500, linewidth=0.9, linestyle="-", zorder=2)

        ax.fill_between(
            years,
            cum_simple,
            0,
            where=[v >= 0 for v in cum_simple],
            interpolate=True,
            color=palette["highlight"],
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
            color=palette["highlight"],
            linewidth=2.3,
            label="Fluxo Acumulado Simples (R$)",
            zorder=4,
        )
        ax.plot(
            years,
            cum_disc,
            color=palette["primary"],
            linewidth=1.5,
            linestyle="--",
            label=f"Fluxo Acumulado Descontado (TMA {_fmt_num(analysis.discount_rate_annual_pct, 0)}% a.a.)",
            zorder=3,
        )

        pb = analysis.simple_payback_years
        if pb is not None and 0 < pb < 25:
            ax.scatter([pb], [0], color=palette["accent"], edgecolor=palette["primary"], s=48, zorder=6)
            max_y = max(cum_simple) if cum_simple else 10000
            ax.annotate(
                f"Payback: {analysis.simple_payback_label}",
                xy=(pb, 0),
                xytext=(min(pb + 2.4, 14.0), max_y * 0.28),
                fontsize=7.8,
                fontweight="bold",
                color=palette["primary_on_white"],
                bbox=dict(
                    boxstyle="round,pad=0.35",
                    facecolor=palette["accent_soft"],
                    edgecolor=palette["accent"],
                    linewidth=0.9,
                ),
                arrowprops=dict(arrowstyle="->", color=palette["accent_dark"], lw=1.2),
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


def _render_common_css(
    company_name: str,
    project_code: str,
    palette: dict[str, str],
    design_template: str,
    *,
    is_simple: bool,
) -> str:
    p = palette["primary"]
    p_text = palette["primary_text"]
    p_sub = palette["primary_subtext"]
    p_soft = palette["primary_soft"]
    p_border = palette["primary_border"]
    p_on_white = palette["primary_on_white"]

    a = palette["accent"]
    a_dark = palette["accent_dark"]
    a_on_white = palette["accent_on_white"]
    a_soft = palette["accent_soft"]
    a_border = palette["accent_border"]
    a_text = palette["accent_text"]
    a_r18 = palette["accent_rgba_18"]
    a_r48 = palette["accent_rgba_48"]

    h = palette["highlight"]
    h_dark = palette["highlight_dark"]
    h_on_white = palette["highlight_on_white"]
    h_soft = palette["highlight_soft"]
    h_border = palette["highlight_border"]

    page_margin = "11mm 12mm 12mm 12mm" if is_simple else "17mm 14.5mm 16.5mm 14.5mm"
    radius = "2pt" if design_template == "technical_classic" else ("10pt" if design_template == "bold_energy" else "8pt")
    table_border_cell = "0.5pt solid #CBD5E1" if design_template == "technical_classic" else "0.6pt solid #E2E8F0"

    # Variações estruturais por design_template
    template_extra_css = ""
    if design_template == "executive_clean":
        template_extra_css = f"""
        .cover-page {{ background: #FFFFFF; }}
        .cover-top-stripe {{ height: 4.5mm; background: linear-gradient(90deg, {p} 0%, {p} 72%, {a} 72%, {a} 100%); }}
        .cover-hero {{
          background: #FFFFFF;
          color: #0F172A;
          padding: 15mm 18mm 14mm 18mm;
          border-bottom: 1.5pt solid {a};
        }}
        .cover-accent-bar {{ display: none; }}
        .cover-meta {{ color: #475569; }}
        .cover-meta strong {{ color: {p_on_white}; }}
        .cover-kicker {{
          background: {p_soft};
          color: {p_on_white};
          border: 0.8pt solid {p_border};
        }}
        .cover-title {{ color: {p_on_white}; font-size: 24pt; }}
        .cover-subtitle {{ color: #475569; }}
        .cover-logo-box {{ background: transparent; border: 0.8pt solid #E2E8F0; padding: 4pt 8pt; }}
        .cover-logo-fallback {{ background: {p_soft}; border: 1pt solid {p_border}; color: {p_on_white}; }}
        .cover-client-card {{ margin: 10mm 18mm 0 18mm; border-left: 3.5pt solid {p}; background: #F8FAFC; }}
        .cover-metric-box {{ border-top: 2.5pt solid {p}; }}
        .cover-metric-box.emerald {{ border-top: 2.5pt solid {h}; }}
        .section-header {{ border-bottom: 1.2pt solid {a}; }}
        .kpi-card.navy {{ background: #FFFFFF; border: 1.2pt solid {p}; border-top: 3.5pt solid {p}; color: #0F172A; }}
        .kpi-card.navy .kpi-label {{ color: #475569; }}
        .kpi-card.navy .kpi-value {{ color: {p_on_white}; }}
        .kpi-card.navy .kpi-sub {{ color: #64748B; }}
        table.data-table th {{ background: {p_soft}; color: {p_on_white}; border-bottom: 1.5pt solid {p}; }}
        .simple-banner {{
          background: #FFFFFF;
          color: #0F172A;
          border: 1pt solid #E2E8F0;
          border-top: 4pt solid {p};
          border-bottom: 1.5pt solid {a};
        }}
        .simple-banner .sb-title {{ color: {p_on_white}; }}
        .simple-banner .sb-sub, .simple-banner .sb-meta {{ color: #475569; }}
        .simple-banner .sb-code {{ color: {a_on_white}; }}
        """
    elif design_template == "bold_energy":
        template_extra_css = f"""
        .cover-page {{ background: {p}; color: {p_text}; }}
        .cover-hero {{
          background: {p};
          color: {p_text};
          padding: 17mm 18mm 14mm 18mm;
          border-bottom: none;
        }}
        .cover-accent-bar {{ width: 100%; height: 4.5mm; bottom: auto; background: {a}; }}
        .cover-geo-band {{
          position: absolute;
          right: -24mm;
          top: 38mm;
          width: 96mm;
          height: 96mm;
          border-radius: 50%;
          border: 14pt solid {a_r18};
          z-index: 0;
        }}
        .cover-client-card {{
          margin: 4mm 18mm 0 18mm;
          background: #FFFFFF;
          border: none;
          border-left: 5pt solid {a};
        }}
        .cover-metrics {{ margin-top: 8mm; }}
        .cover-metric-box {{ background: rgba(255, 255, 255, 0.96); border: none; }}
        .cover-metric-box.emerald {{ background: {h}; border: none; }}
        .cover-metric-box.emerald .label {{ color: {_contrast_subtext_on(h)}; }}
        .cover-metric-box.emerald .value {{ color: {_contrast_text_on(h)}; }}
        .cover-metric-box.emerald .sub {{ color: {_contrast_subtext_on(h)}; }}
        .cover-highlights {{ background: rgba(255, 255, 255, 0.96); border: none; }}
        .cover-footer {{ background: {palette["primary_dark"]}; border-top: 2pt solid {a}; color: {p_sub}; }}
        .cover-footer strong {{ color: {p_text}; }}
        .section-header {{
          background: {p};
          color: {p_text};
          padding: 7pt 10pt;
          border-radius: 7pt;
          border-bottom: 2.5pt solid {a};
        }}
        .section-title {{ color: {p_text}; }}
        .section-num {{ color: {a}; }}
        .section-tag {{ background: {a_r18}; color: {p_text}; border-color: {a_r48}; }}
        .simple-banner {{
          background: {p};
          color: {p_text};
          border-left: 5pt solid {a};
        }}
        """
    elif design_template == "technical_classic":
        template_extra_css = f"""
        .cover-page {{ background: #FFFFFF; padding: 11mm; }}
        .tech-frame {{
          border: 1.5pt solid {p};
          height: 100%;
          position: relative;
          display: flex;
          flex-direction: column;
          justify-content: space-between;
          background: #FFFFFF;
        }}
        .cover-hero {{
          background: {p_soft};
          color: #0F172A;
          padding: 12mm 12mm 10mm 12mm;
          border-bottom: 2pt solid {p};
        }}
        .cover-accent-bar {{ width: 3.5mm; background: {p}; }}
        .cover-title {{ color: {p_on_white}; font-size: 21pt; }}
        .cover-subtitle {{ color: #334155; font-size: 9.2pt; }}
        .cover-meta {{ color: #334155; }}
        .cover-meta strong {{ color: {p_on_white}; }}
        .cover-kicker {{ background: {p}; color: {p_text}; border: none; border-radius: 2pt; }}
        .cover-logo-box {{ background: #FFFFFF; border: 0.8pt solid #CBD5E1; border-radius: 3pt; }}
        .cover-logo-fallback {{ background: #FFFFFF; border: 1pt solid {p}; color: {p_on_white}; border-radius: 2pt; }}
        .cover-client-card {{ margin: 8mm 12mm 0 12mm; border: 1pt solid {p}; border-radius: 2pt; }}
        .cover-metrics {{ margin: 7mm 12mm 0 12mm; }}
        .cover-metric-box {{ border: 1pt solid #CBD5E1; border-radius: 2pt; }}
        .cover-highlights {{ margin: 7mm 12mm 0 12mm; border: 1pt solid #CBD5E1; border-radius: 2pt; }}
        .cover-footer {{ position: static; margin-top: auto; border-top: 1.2pt solid {p}; padding: 9pt 12mm; background: {p_soft}; }}
        .section-header {{ border-bottom: 2pt solid {p}; }}
        table.data-table td, table.data-table th {{ border: {table_border_cell}; }}
        .simple-banner {{
          background: {p_soft};
          color: #0F172A;
          border: 1.5pt solid {p};
          border-radius: 2pt;
        }}
        .simple-banner .sb-title {{ color: {p_on_white}; }}
        .simple-banner .sb-sub, .simple-banner .sb-meta {{ color: #334155; }}
        .simple-banner .sb-code {{ color: {p_on_white}; }}
        """

    return f"""
    @page {{
      size: A4 portrait;
      margin: {page_margin};
      @top-left {{
        content: "{_esc(company_name)} · Proposta Comercial";
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 7pt;
        color: #64748B;
        border-bottom: 0.5pt solid #E2E8F0;
        padding-bottom: 3pt;
        margin-bottom: 4pt;
      }}
      @top-right {{
        content: "{_esc(project_code)}";
        font-family: "DejaVu Sans Mono", monospace;
        font-size: 7.2pt;
        font-weight: bold;
        color: {p_on_white};
        border-bottom: 0.5pt solid #E2E8F0;
        padding-bottom: 3pt;
        margin-bottom: 4pt;
      }}
      @bottom-left {{
        content: "CDC Lei 8.078/90 · Lei 14.300/22 · REN 1.000/1.059 · INMETRO 140/22 · NBR 16690/5410 · LGPD";
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 6.4pt;
        color: #64748B;
        border-top: 0.5pt solid #E2E8F0;
        padding-top: 3pt;
      }}
      @bottom-right {{
        content: "Página " counter(page) " de " counter(pages);
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 7pt;
        font-weight: bold;
        color: #475569;
        border-top: 0.5pt solid #E2E8F0;
        padding-top: 3pt;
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

    * {{ box-sizing: border-box; }}

    body {{
      margin: 0;
      padding: 0;
      font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
      color: #0F172A;
      background: #FFFFFF;
      font-size: {'8.3pt' if is_simple else '8.7pt'};
      line-height: {'1.36' if is_simple else '1.39'};
    }}

    /* ===== CAPA (MODO DETALHADO) ===== */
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
      background: {p};
      color: {p_text};
      padding: 18mm 18mm 26mm 20mm;
      position: relative;
      border-bottom: 4pt solid {a};
    }}

    .cover-accent-bar {{
      position: absolute;
      left: 0;
      top: 0;
      bottom: 0;
      width: 5.5mm;
      background: {a};
    }}

    .cover-top-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16mm;
      position: relative;
      z-index: 2;
    }}

    .cover-logo-box {{
      background: #FFFFFF;
      border-radius: {radius};
      padding: 5pt 11pt;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      max-width: 68mm;
      height: 19mm;
    }}

    .cover-logo-box img {{
      max-height: 14.5mm;
      max-width: 58mm;
      object-fit: contain;
    }}

    .cover-logo-fallback {{
      background: rgba(255, 255, 255, 0.10);
      border: 1pt solid {a_r48};
      border-radius: {radius};
      padding: 6.5pt 11pt;
      color: {a};
      font-weight: bold;
      font-size: 10.5pt;
      letter-spacing: 0.4pt;
    }}

    .cover-meta {{
      text-align: right;
      font-size: 8.3pt;
      color: {p_sub};
    }}

    .cover-meta strong {{
      display: block;
      font-family: "DejaVu Sans Mono", monospace;
      color: {a};
      font-size: 10.2pt;
      margin-bottom: 2pt;
    }}

    .cover-kicker {{
      display: inline-block;
      background: {a_r18};
      color: {a};
      border: 0.8pt solid {a_r48};
      border-radius: 4pt;
      padding: 3pt 8pt;
      font-size: 7.5pt;
      font-weight: bold;
      letter-spacing: 0.8pt;
      text-transform: uppercase;
      margin-bottom: 7mm;
      position: relative;
      z-index: 2;
    }}

    .cover-title {{
      margin: 0;
      font-size: 24pt;
      font-weight: 800;
      line-height: 1.15;
      letter-spacing: -0.4pt;
      color: {p_text};
      max-width: 162mm;
      position: relative;
      z-index: 2;
    }}

    .cover-subtitle {{
      margin-top: 5.5mm;
      font-size: 10pt;
      color: {p_sub};
      max-width: 156mm;
      position: relative;
      z-index: 2;
    }}

    .cover-client-card {{
      margin: -13mm 18mm 0 18mm;
      background: #FFFFFF;
      border: 1pt solid #E2E8F0;
      border-radius: {radius};
      padding: 13pt 15pt;
      position: relative;
      z-index: 2;
    }}

    .cover-client-label {{
      font-size: 7.3pt;
      font-weight: bold;
      text-transform: uppercase;
      letter-spacing: 0.8pt;
      color: #64748B;
      margin-bottom: 3pt;
    }}

    .cover-client-name {{
      font-size: 15pt;
      font-weight: 800;
      color: #0F172A;
      margin: 0 0 3pt 0;
    }}

    .cover-client-detail {{
      font-size: 8.6pt;
      color: #475569;
      margin: 0;
    }}

    .cover-metrics {{
      display: flex;
      gap: 8pt;
      margin: 9mm 18mm 0 18mm;
      position: relative;
      z-index: 2;
    }}

    .cover-metric-box {{
      flex: 1;
      background: #FFFFFF;
      border: 1pt solid #E2E8F0;
      border-radius: {radius};
      padding: 10.5pt 10pt;
    }}

    .cover-metric-box.emerald {{
      background: {h_soft};
      border-color: {h_border};
    }}

    .cover-metric-box .label {{
      font-size: 6.9pt;
      font-weight: bold;
      text-transform: uppercase;
      letter-spacing: 0.5pt;
      color: #64748B;
    }}

    .cover-metric-box.emerald .label {{ color: {h_on_white}; }}

    .cover-metric-box .value {{
      margin-top: 3.5pt;
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 13pt;
      font-weight: 800;
      color: #0F172A;
    }}

    .cover-metric-box.emerald .value {{ color: {h_on_white}; }}

    .cover-metric-box .sub {{
      margin-top: 2pt;
      font-size: 7.3pt;
      color: #64748B;
    }}

    .cover-highlights {{
      margin: 9mm 18mm 0 18mm;
      background: #FFFFFF;
      border: 1pt solid #E2E8F0;
      border-radius: {radius};
      padding: 11pt 13pt;
      position: relative;
      z-index: 2;
    }}

    .cover-highlights h3 {{
      margin: 0 0 6pt 0;
      font-size: 8.8pt;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.6pt;
      color: {p_on_white};
    }}

    .cover-highlights-grid {{ display: flex; gap: 12pt; }}
    .cover-highlights-col {{ flex: 1; font-size: 8.1pt; color: #334155; }}
    .cover-highlights-col p {{ margin: 0 0 3.5pt 0; }}

    .cover-footer {{
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      background: #FFFFFF;
      border-top: 1pt solid #E2E8F0;
      padding: 10pt 18mm;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 7.6pt;
      color: #475569;
    }}

    .cover-footer strong {{ color: #0F172A; font-size: 8.4pt; }}

    /* ===== CABEÇALHO COMPACTO (MODO SIMPLES 2 PÁGINAS) ===== */
    .simple-banner {{
      background: {p};
      color: {p_text};
      border-radius: {radius};
      padding: 10pt 13pt;
      border-bottom: 3pt solid {a};
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10pt;
      margin-bottom: 8pt;
    }}
    .sb-left {{ flex: 1; }}
    .sb-kicker {{
      font-size: 6.8pt;
      font-weight: bold;
      letter-spacing: 0.8pt;
      text-transform: uppercase;
      color: {a};
      margin-bottom: 2pt;
    }}
    .sb-title {{ margin: 0; font-size: 14pt; font-weight: 800; line-height: 1.15; color: {p_text}; }}
    .sb-sub {{ margin: 2pt 0 0 0; font-size: 7.6pt; color: {p_sub}; }}
    .sb-right {{ text-align: right; display: flex; flex-direction: column; align-items: flex-end; gap: 4pt; }}
    .sb-logo {{
      background: #FFFFFF;
      border-radius: 5pt;
      padding: 3pt 7pt;
      height: 12.5mm;
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }}
    .sb-logo img {{ max-height: 10.5mm; max-width: 44mm; object-fit: contain; }}
    .sb-code {{ font-family: "DejaVu Sans Mono", monospace; font-size: 8.8pt; font-weight: 800; color: {a}; }}
    .sb-meta {{ font-size: 7pt; color: {p_sub}; }}

    .simple-client-strip {{
      display: flex;
      justify-content: space-between;
      gap: 10pt;
      background: #F8FAFC;
      border: 0.8pt solid #E2E8F0;
      border-left: 3pt solid {p};
      border-radius: {radius};
      padding: 6.5pt 10pt;
      margin-bottom: 8pt;
      font-size: 7.7pt;
    }}

    /* ===== SEÇÕES INTERNAS ===== */
    .section-page {{ page-break-before: always; }}
    .section-page.first-content {{ page-break-before: auto; }}

    .section-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      border-bottom: 1.5pt solid {p};
      padding-bottom: 4.5pt;
      margin-bottom: 9pt;
    }}

    .section-num {{
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 7.6pt;
      font-weight: bold;
      color: {a_on_white};
      text-transform: uppercase;
      letter-spacing: 0.8pt;
    }}

    .section-title {{
      margin: 1.5pt 0 0 0;
      font-size: {'11.5pt' if is_simple else '13pt'};
      font-weight: 800;
      color: {p_on_white};
      letter-spacing: -0.2pt;
    }}

    .section-tag {{
      font-size: 7pt;
      font-weight: bold;
      color: #475569;
      background: #F1F5F9;
      border: 0.7pt solid #E2E8F0;
      border-radius: 4pt;
      padding: 2.5pt 6.5pt;
      white-space: nowrap;
      flex-shrink: 0;
    }}

    /* Cards Executivos */
    .kpi-grid {{
      display: flex;
      gap: 6.5pt;
      margin-bottom: {'8pt' if is_simple else '10pt'};
      break-inside: avoid;
    }}

    .kpi-card {{
      flex: 1;
      background: #FFFFFF;
      border: 0.9pt solid #E2E8F0;
      border-radius: {radius};
      padding: {'7.5pt 8pt' if is_simple else '8.5pt 9pt'};
    }}

    .kpi-card.navy {{
      background: {p};
      border-color: {p};
      color: {p_text};
    }}

    .kpi-card.emerald {{
      background: {h_soft};
      border-color: {h_border};
    }}

    .kpi-card.amber {{
      background: {a_soft};
      border-color: {a_border};
    }}

    .kpi-label {{
      font-size: 6.5pt;
      font-weight: bold;
      text-transform: uppercase;
      letter-spacing: 0.45pt;
      color: #64748B;
    }}

    .kpi-card.navy .kpi-label {{ color: {p_sub}; }}
    .kpi-card.emerald .kpi-label {{ color: {h_on_white}; }}
    .kpi-card.amber .kpi-label {{ color: {a_on_white}; }}

    .kpi-value {{
      margin-top: 2.5pt;
      font-family: "DejaVu Sans Mono", monospace;
      font-size: {'11pt' if is_simple else '11.8pt'};
      font-weight: 800;
      color: #0F172A;
    }}

    .kpi-card.navy .kpi-value {{ color: {a if _relative_luminance(p) < 0.35 else p_text}; }}
    .kpi-card.emerald .kpi-value {{ color: {h_on_white}; }}

    .kpi-sub {{ margin-top: 1.5pt; font-size: 6.8pt; color: #64748B; }}
    .kpi-card.navy .kpi-sub {{ color: {p_sub}; }}
    .kpi-card.emerald .kpi-sub {{ color: {h_dark}; }}

    /* Painéis e Gráficos */
    .panel {{
      background: #FFFFFF;
      border: 0.9pt solid #E2E8F0;
      border-radius: {radius};
      padding: {'8pt 9.5pt' if is_simple else '9.5pt 10.5pt'};
      margin-bottom: {'7.5pt' if is_simple else '9.5pt'};
      break-inside: avoid;
    }}

    .panel-title {{ margin: 0 0 2pt 0; font-size: 9pt; font-weight: 800; color: {p_on_white}; }}
    .panel-subtitle {{ margin: 0 0 6pt 0; font-size: 7.4pt; color: #64748B; }}
    .chart-wrap {{ text-align: center; margin: 2pt 0; }}
    .chart-wrap svg, .chart-img {{ width: 100%; height: auto; display: block; }}

    /* Comparativo Antes vs Depois */
    .compare-grid {{ display: flex; gap: 8pt; break-inside: avoid; }}
    .compare-card {{
      flex: 1;
      border-radius: {radius};
      padding: {'7.5pt 9.5pt' if is_simple else '8.5pt 10.5pt'};
      border: 0.9pt solid #E2E8F0;
      background: #F8FAFC;
    }}
    .compare-card.after {{ background: {h_soft}; border-color: {h_border}; }}
    .compare-card h4 {{
      margin: 0 0 5pt 0;
      font-size: 8pt;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.4pt;
      color: {p_on_white};
    }}
    .compare-card.after h4 {{ color: {h_on_white}; }}

    .kv-row {{
      display: flex;
      justify-content: space-between;
      font-size: 7.6pt;
      padding: 2pt 0;
      border-bottom: 0.4pt solid rgba(148, 163, 184, 0.28);
    }}
    .kv-row:last-child {{ border-bottom: none; padding-top: 3pt; font-weight: bold; }}

    /* Tabelas */
    table.data-table {{ width: 100%; border-collapse: collapse; font-size: {'7.4pt' if is_simple else '7.7pt'}; margin-top: 3pt; }}
    table.data-table th {{
      background: {p};
      color: {p_text};
      font-size: 6.7pt;
      font-weight: bold;
      text-transform: uppercase;
      letter-spacing: 0.35pt;
      padding: {'4.5pt 5pt' if is_simple else '5.5pt 6pt'};
      text-align: left;
    }}
    table.data-table td {{
      padding: {'4pt 5pt' if is_simple else '5pt 6pt'};
      border-bottom: {table_border_cell};
      vertical-align: top;
      color: #334155;
    }}
    table.data-table tr {{ break-inside: avoid; }}
    table.data-table tr:nth-child(even) td {{ background: #F8FAFC; }}
    table.data-table tr.row-highlight td {{ background: {h_soft}; font-weight: bold; }}

    .td-strong {{ font-weight: bold; color: #0F172A; }}
    .td-mono {{ font-family: "DejaVu Sans Mono", monospace; font-size: 7.2pt; white-space: nowrap; }}
    .td-center {{ text-align: center; }}
    .td-right {{ text-align: right; }}
    .td-warranty {{ color: {h_on_white}; font-weight: 600; }}
    .text-emerald {{ color: {h_on_white}; font-weight: bold; }}
    .text-red {{ color: #B91C1C; }}
    .text-slate {{ color: #475569; }}

    /* Grid Técnico 2x3 */
    .spec-grid {{ display: flex; flex-wrap: wrap; gap: 6.5pt; margin-top: 5pt; }}
    .spec-item {{
      width: calc(50% - 3.25pt);
      background: #F8FAFC;
      border: 0.7pt solid #E2E8F0;
      border-radius: {radius};
      padding: 6.5pt 8.5pt;
      break-inside: avoid;
    }}
    .spec-item .s-label {{ font-size: 6.6pt; font-weight: bold; text-transform: uppercase; color: #64748B; }}
    .spec-item .s-value {{ margin-top: 2pt; font-size: 8.2pt; font-weight: 700; color: #0F172A; }}

    /* Mini KPI strip (5 itens financeiros) */
    .fin-strip {{ display: flex; gap: 6pt; margin-bottom: 8.5pt; break-inside: avoid; }}
    .fin-pill {{
      flex: 1;
      border: 0.8pt solid #E2E8F0;
      background: #F8FAFC;
      border-radius: {radius};
      padding: 6.5pt 5pt;
      text-align: center;
    }}
    .fin-pill.highlight {{ background: {h_soft}; border-color: {h_border}; }}
    .fin-pill .f-lbl {{ font-size: 6.2pt; font-weight: bold; text-transform: uppercase; color: #64748B; }}
    .fin-pill.highlight .f-lbl {{ color: {h_on_white}; }}
    .fin-pill .f-val {{ margin-top: 2pt; font-family: "DejaVu Sans Mono", monospace; font-size: 9.2pt; font-weight: 800; color: #0F172A; }}
    .fin-pill.highlight .f-val {{ color: {h_on_white}; }}

    /* Condições comerciais, Base Legal & Aceite */
    .payment-grid {{ display: flex; gap: 8pt; margin-bottom: {'7.5pt' if is_simple else '8pt'}; break-inside: avoid; }}
    .payment-card {{
      flex: 1;
      border: 0.9pt solid #E2E8F0;
      border-radius: {radius};
      padding: {'8pt 9.5pt' if is_simple else '9pt 10.5pt'};
      background: #FFFFFF;
    }}
    .payment-card.cash {{ background: {h_soft}; border-color: {h_border}; }}
    .cash-price {{
      font-family: "DejaVu Sans Mono", monospace;
      font-size: {'14pt' if is_simple else '14.5pt'};
      font-weight: 800;
      color: {h_on_white};
      margin: 3pt 0;
    }}

    .notes-box {{
      background: #F8FAFC;
      border: 0.8pt solid #E2E8F0;
      border-left: 3pt solid {a};
      border-radius: {radius};
      padding: {'6.5pt 9pt' if is_simple else '7.5pt 10pt'};
      font-size: {'7.2pt' if is_simple else '7.5pt'};
      color: #334155;
      margin-bottom: {'7pt' if is_simple else '8pt'};
      break-inside: avoid;
    }}

    .legal-box {{
      background: {p_soft};
      border: 0.8pt solid {p_border};
      border-left: 3pt solid {p};
      border-radius: {radius};
      padding: {'6.5pt 9pt' if is_simple else '7pt 9.5pt'};
      margin-bottom: {'7.5pt' if is_simple else '8.5pt'};
      break-inside: avoid;
    }}
    .legal-box-title {{
      font-size: 7.2pt;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.45pt;
      color: {p_on_white};
      margin: 0 0 3.5pt 0;
    }}
    .legal-list {{
      margin: 0;
      padding-left: 11pt;
      font-size: {'6.5pt' if is_simple else '6.7pt'};
      line-height: 1.32;
      color: #334155;
    }}
    .legal-list li {{ margin-bottom: 1.5pt; }}

    .acceptance-box {{
      border: 1pt solid #CBD5E1;
      border-radius: {radius};
      padding: {'8.5pt 11pt' if is_simple else '10pt 12pt'};
      background: #FFFFFF;
      break-inside: avoid;
    }}
    .acceptance-title {{
      margin: 0 0 3pt 0;
      font-size: {'8.6pt' if is_simple else '9pt'};
      font-weight: 800;
      color: {p_on_white};
      text-transform: uppercase;
      letter-spacing: 0.5pt;
    }}
    .acceptance-text {{ margin: 0 0 8pt 0; font-size: 7.3pt; color: #475569; line-height: 1.35; }}

    .signatures-row {{ display: flex; gap: 16pt; align-items: flex-end; }}
    .sig-col {{ flex: 1; text-align: center; }}
    .sig-stage {{
      height: {'15mm' if is_simple else '17.5mm'};
      display: flex;
      align-items: flex-end;
      justify-content: center;
      padding-bottom: 2.5pt;
    }}
    .signature-img {{ max-height: {'13.5mm' if is_simple else '16mm'}; max-width: 54mm; object-fit: contain; }}
    .signature-placeholder {{ font-size: 6.9pt; font-style: italic; color: #94A3B8; padding-bottom: 3pt; }}
    .sig-line {{ border-top: 0.9pt solid {p}; padding-top: 3.5pt; font-size: 7.6pt; }}
    .sig-line strong {{ display: block; color: #0F172A; }}
    .sig-line span {{ display: block; font-size: 6.9pt; color: #64748B; }}

    .footnote {{ font-size: 6.8pt; color: #64748B; line-height: 1.38; margin-top: 5pt; }}

    {template_extra_css}
    """


def _render_legal_basis_box(analysis: ProposalAnalysisResponse, *, compact: bool) -> str:
    refs = analysis.legal_references or [
        "CDC — Lei Federal nº 8.078/1990 (Arts. 6º III, 30, 31, 40, 50 e 52): transparência de preços, prazos, validade e garantias.",
        "Lei Federal nº 14.300/2022 (Arts. 16, 17 e 27): Marco Legal da Geração Distribuída (SCEE — GD II e Fio B).",
        "ANEEL REN nº 1.000/2021 (REN 1.059/2023) & PRODIST Módulo 3: conexão sujeita ao Orçamento de Conexão e vistoria.",
        "Portaria INMETRO nº 140/2022 & ABNT NBR 16690 / NBR 5410 / NBR IEC 62116: certificação e segurança elétrica.",
        "Leis nº 5.194/1966 (CREA) e nº 13.639/2018 (CFT) + LGPD Lei nº 13.709/2018 (Art. 7º, V): RT habilitado e privacidade.",
    ]
    if compact:
        # Versão concisa em 4 bullets para manter exatamente 2 páginas no modo Simples mantendo TODAS as leis obrigatórias
        grid_legal = (
            "Grid Zero · geração sem injeção e sem créditos. Confirmar os requisitos da distribuidora."
            if analysis.zero_export else
            "Simulação conforme SCEE (GD II), escalonamento TUSD Fio B, custo de disponibilidade, CIP e conexão condicionada ao Orçamento de Conexão."
        )
        compact_items = [
            f"<strong>CDC (Lei nº 8.078/1990 — Arts. 6º III, 30, 31, 40, 50 e 52):</strong> orçamento vinculativo válido por {analysis.validity_days} dias, preço transparente à vista/financiado e garantias legais (90 dias) + contratuais de fábrica.",
            f"<strong>Marco Legal GD &amp; ANEEL (Lei nº 14.300/2022 · REN nº 1.000/2021 e 1.059/2023 · PRODIST Mód. 3):</strong> {grid_legal}",
            "<strong>Segurança, INMETRO &amp; RT (Portaria INMETRO 140/2022 · ABNT NBR 16690 / NBR 5410 / NBR IEC 62116 · Leis 5.194/66 e 13.639/18):</strong> verificar registros aplicáveis, proteções CC/CA e responsabilidade técnica.",
            "<strong>LGPD (Lei nº 13.709/2018 — Art. 7º, V):</strong> dados pessoais tratados exclusivamente para esta proposta, execução contratual e homologação junto à distribuidora.",
        ]
        items_html = "\n".join(f"<li>{item}</li>" for item in compact_items)
    else:
        items_html = "\n".join(f"<li>{_esc(ref)}</li>" for ref in refs)

    return f"""
    <div class="legal-box">
      <div class="legal-box-title">Fundamentação Legal, Regulatória e Normativa (Brasil)</div>
      <ul class="legal-list">
        {items_html}
      </ul>
    </div>
    """


def _proposal_amount(project: Project, amount: float) -> str:
    totals = (project.sizing_details or {}).get("bom", {}).get("totals", {})
    if totals.get("unpriced"):
        return f"{_fmt_brl(amount)} (parcial)" if amount else "Não precificado"
    return _fmt_brl(amount)


def _render_simple_proposal_html(
    project: Project,
    profile: TechnicalProfile | None,
    analysis: ProposalAnalysisResponse,
    palette: dict[str, str],
) -> str:
    """Proposta Comercial Simples (Executiva · 2 páginas A4 limpas) com conformidade legal e normativa completa."""
    solar_title = "Grid Zero · sem injeção" if analysis.zero_export else "Cenário Solar — Lei 14.300/2022 (GD II)"
    branding = analysis.branding
    company_name = (profile.company_name if profile and profile.company_name else "AutoSolar IA Engenharia")
    company_cnpj = (profile.cnpj if profile and profile.cnpj else "CNPJ não informado")
    company_phone = (profile.phone if profile and profile.phone else "Telefone não informado")
    engineer_name = (profile.engineer_name if profile and profile.engineer_name else "Responsável Técnico")
    professional_title = (profile.professional_title if profile and profile.professional_title else "Engenheiro Eletricista")
    registration_number = (profile.registration_number if profile and profile.registration_number else "CREA / CFT")

    logo_uri = _resolve_proposal_logo_uri(profile, branding)
    signature_uri = (_load_upload_as_data_uri(profile.signature_url, profile.integrador_id) if profile else None)
    chart_energy_svg = _build_consumption_vs_generation_svg(analysis, palette, compact=True)

    logo_block = (
        f'<div class="sb-logo"><img src="{logo_uri}" alt="Logotipo" /></div>'
        if logo_uri
        else ""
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

    css = _render_common_css(
        company_name=company_name,
        project_code=project.code,
        palette=palette,
        design_template=branding.design_template,
        is_simple=True,
    )
    legal_box = _render_legal_basis_box(analysis, compact=True)

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <title>Proposta Executiva {_esc(project.code)} — {_esc(project.client_name)}</title>
  <style>{css}</style>
</head>
<body>

  <!-- ==================== PÁGINA 1: CAPA EXECUTIVA, KPIS & BALANÇO ENERGÉTICO ==================== -->
  <section class="section-page first-content">
    <div class="simple-banner">
      <div class="sb-left">
        <div class="sb-kicker">Proposta Comercial Executiva · Energia Solar Fotovoltaica</div>
        <h1 class="sb-title">{_esc(analysis.proposal_title)}</h1>
        <p class="sb-sub">{_esc(company_name)} · CNPJ {_esc(company_cnpj)} · {_esc(company_phone)}</p>
      </div>
      <div class="sb-right">
        {logo_block}
        <div class="sb-code">{_esc(project.code)}</div>
        <div class="sb-meta">Emissão: {_esc(analysis.generated_at_br)} · Validade: {_esc(analysis.valid_until_br)}</div>
      </div>
    </div>

    <div class="simple-client-strip">
      <div>
        <strong style="color:{palette['primary_on_white']};">Cliente / Contratante:</strong> {_esc(project.client_name)}
        {f" · CPF/CNPJ: {_esc(project.client_document)}" if project.client_document else ""}<br />
        <span style="color:#475569;">{_esc(project.installation_address)}</span>
      </div>
      <div style="text-align:right;white-space:nowrap;">
        <strong>{_fmt_num(project.system_power_kwp, 2)} kWp</strong> ({project.module_count} × {project.module_power_wp} Wp)<br />
        <span style="color:#475569;">{_esc(project.utility_company)} · {_esc(project.connection_type)}</span>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card navy">
        <div class="kpi-label">Investimento Total</div>
        <div class="kpi-value">{_proposal_amount(project, analysis.final_price_brl)}</div>
        <div class="kpi-sub">À vista: {_proposal_amount(project, analysis.cash_price_brl)} (-{_fmt_num(analysis.cash_discount_percent, 1)}%)</div>
      </div>
      <div class="kpi-card amber">
        <div class="kpi-label">Payback Simples</div>
        <div class="kpi-value" style="font-size:9.8pt;white-space:nowrap;">{_esc(analysis.simple_payback_label)}</div>
        <div class="kpi-sub">{'TIR pendente de preços' if analysis.partial_budget else 'TIR ' + _fmt_num(analysis.irr_annual_pct, 1) + '% a.a. · 25 anos'}</div>
      </div>
      <div class="kpi-card emerald">
        <div class="kpi-label">Economia no 1º Ano</div>
        <div class="kpi-value">{_fmt_brl(analysis.annual_savings_year1_brl)}</div>
        <div class="kpi-sub">Média {_fmt_brl(analysis.avg_monthly_savings_brl)}/mês</div>
      </div>
      <div class="kpi-card emerald">
        <div class="kpi-label">Redução na Fatura</div>
        <div class="kpi-value">{_fmt_num(analysis.bill_reduction_pct, 1)}%</div>
        <div class="kpi-sub">Economia 25a: {_fmt_brl(analysis.total_25y_savings_brl)}</div>
      </div>
    </div>

    <div class="panel">
      <h3 class="panel-title">Resumo Executivo — Consumo Histórico vs. Geração Estimada (Mês a Mês)</h3>
      <p class="panel-subtitle">
        Irradiação horizontal ({_esc(analysis.detected_location)} · {_esc(analysis.irradiation_detail or analysis.irradiation_source)} · HSP {_fmt_num(analysis.hsp_annual_avg, 2)} kWh/m²·dia) · Perdas {_fmt_num(analysis.system_losses_pct, 1)}% · Geração anual estimada: <strong>{_fmt_num(analysis.annual_generation_year1_kwh, 0)} kWh/ano</strong>.
      </p>
      <div class="chart-wrap">
        {chart_energy_svg}
      </div>
    </div>

    <div class="compare-grid">
      <div class="compare-card">
        <h4>Cenário Atual — Sem Solar</h4>
        <div class="kv-row"><span>Consumo médio mensal</span><span class="td-mono">{_fmt_num(analysis.avg_monthly_consumption_kwh, 0)} kWh/mês</span></div>
        <div class="kv-row"><span>Tarifa {_esc(project.utility_company)} + CIP</span><span class="td-mono">{_fmt_brl(project.tariff_brl_kwh)}/kWh · {_fmt_brl(analysis.cip_monthly_brl)}</span></div>
        <div class="kv-row"><span>Fatura média mensal atual</span><span class="td-mono">{_fmt_brl(analysis.avg_bill_without_solar_brl)}/mês</span></div>
      </div>
      <div class="compare-card after">
        <h4>{solar_title}</h4>
        <div class="kv-row"><span>{'Geração útil estimada' if analysis.zero_export else f'Geração média / Fio B ({analysis.base_year}: {int(analysis.fio_b_year1_transition_pct)}%)'}</span><span class="td-mono">{_fmt_num(analysis.avg_monthly_generation_kwh, 0)} kWh · Disp. {analysis.availability_cost_kwh} kWh</span></div>
        <div class="kv-row"><span>Nova fatura média estimada (c/ CIP)</span><span class="td-mono">{_fmt_brl(analysis.avg_bill_with_solar_brl)}/mês</span></div>
        <div class="kv-row"><span>Economia líquida mensal média</span><span class="td-mono text-emerald">{_fmt_brl(analysis.avg_monthly_savings_brl)}/mês</span></div>
      </div>
    </div>
  </section>

  <!-- ==================== PÁGINA 2: ESCOPO, PAGAMENTO, BASE LEGAL E ACEITE ==================== -->
  <section class="section-page">
    <div class="section-header">
      <div>
        <div class="section-num">Resumo Técnico &amp; Comercial</div>
        <h2 class="section-title">Escopo Técnico, Condições Comerciais e Aceite</h2>
      </div>
      <span class="section-tag">Proposta válida até {_esc(analysis.valid_until_br)}</span>
    </div>

    <div class="panel">
      <h3 class="panel-title">Equipamentos, Serviços e Garantias</h3>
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

    <div class="payment-grid">
      <div class="payment-card cash">
        <div class="kpi-label" style="color: {palette['highlight_on_white']};">Opção 1 · Pagamento à Vista (PIX / Transferência)</div>
        <div class="cash-price">{_proposal_amount(project, analysis.cash_price_brl)}</div>
        <p style="margin: 0 0 4pt 0; font-size: 7.4pt; color: {palette['highlight_dark']};">
          Desconto de <strong>{_fmt_num(analysis.cash_discount_percent, 1)}%</strong> sobre tabela ({_proposal_amount(project, analysis.final_price_brl)}).
        </p>
        <div class="kv-row"><span>Aprovação (60%)</span><span class="td-strong">{_proposal_amount(project, analysis.cash_price_brl * 0.6)}</span></div>
        <div class="kv-row"><span>Entrega equip. (30%)</span><span class="td-strong">{_proposal_amount(project, analysis.cash_price_brl * 0.3)}</span></div>
        <div class="kv-row"><span>Vistoria / Homologação (10%)</span><span class="td-strong">{_proposal_amount(project, analysis.cash_price_brl * 0.1)}</span></div>
      </div>

      <div class="payment-card">
        <div class="kpi-label">Opção 2 · Financiamento Solar (Tabela Price · CDC Art. 52)</div>
        <p style="margin: 2pt 0 4pt 0; font-size: 7.2pt; color: #475569;">
          Simulação sobre {_proposal_amount(project, analysis.final_price_brl)} vs. economia de <strong>{_fmt_brl(analysis.avg_monthly_savings_brl)}/mês</strong> (sujeito à análise de crédito):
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
      <strong style="color: {palette['primary_on_white']};">Condições Gerais e Validade ({analysis.validity_days} dias):</strong> {_esc(analysis.commercial_notes)}
    </div>

    {legal_box}

    <div class="acceptance-box">
      <h3 class="acceptance-title">Termo de Aceite da Proposta Comercial</h3>
      <p class="acceptance-text">
        Declaro concordância com o escopo técnico, garantias e condições comerciais desta proposta <strong>{_esc(project.code)}</strong>, autorizando <strong>{_esc(company_name)}</strong> a iniciar a vistoria técnica e o processo de homologação junto à concessionária {_esc(project.utility_company)}.
      </p>
      <div class="signatures-row">
        <div class="sig-col">
          <div class="sig-stage">{signature_block}</div>
          <div class="sig-line">
            <strong>{_esc(engineer_name)}</strong>
            <span>{_esc(professional_title)} · {_esc(registration_number)} · {_esc(company_name)}</span>
          </div>
        </div>
        <div class="sig-col">
          <div class="sig-stage"></div>
          <div class="sig-line">
            <strong>{_esc(project.client_name)}</strong>
            <span>{_esc(project.client_document or "CPF / CNPJ do Contratante")} · Aceito em: ____ / ____ / {analysis.base_year}</span>
          </div>
        </div>
      </div>
    </div>
  </section>

</body>
</html>
"""


def _render_detailed_proposal_html(
    project: Project,
    profile: TechnicalProfile | None,
    analysis: ProposalAnalysisResponse,
    palette: dict[str, str],
) -> str:
    """Proposta detalhada, incluindo as premissas da modalidade efetivamente selecionada."""
    solar_title = "Grid Zero · sem injeção" if analysis.zero_export else "Cenário Solar — Lei 14.300 (GD II)"
    grid_assumption = (
        "Grid Zero sem injeção, créditos ou despacho presumido de bateria. Autoconsumo instantâneo estimado"
        if analysis.zero_export else
        f"Transição legal do Fio B ({int(analysis.fio_b_share_pct)}% da tarifa) conforme Art. 27 da Lei 14.300/2022. Autoconsumo instantâneo"
    )
    branding = analysis.branding
    design_template = branding.design_template

    company_name = (profile.company_name if profile and profile.company_name else "AutoSolar IA Engenharia")
    company_cnpj = (profile.cnpj if profile and profile.cnpj else "CNPJ não informado")
    company_phone = (profile.phone if profile and profile.phone else "Telefone não informado")
    company_address = (profile.address if profile and profile.address else "Endereço corporativo")
    engineer_name = (profile.engineer_name if profile and profile.engineer_name else "Responsável Técnico")
    professional_title = (profile.professional_title if profile and profile.professional_title else "Engenheiro Eletricista")
    registration_number = (profile.registration_number if profile and profile.registration_number else "CREA / CFT")
    engineer_rnp = (profile.rnp if profile and profile.rnp else "")

    logo_uri = _resolve_proposal_logo_uri(profile, branding)
    signature_uri = (_load_upload_as_data_uri(profile.signature_url, profile.integrador_id) if profile else None)

    chart_energy_svg = _build_consumption_vs_generation_svg(analysis, palette, compact=False)
    chart_payback_svg = _build_payback_curve_svg(analysis, palette)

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

    css = _render_common_css(
        company_name=company_name,
        project_code=project.code,
        palette=palette,
        design_template=design_template,
        is_simple=False,
    )
    legal_box = _render_legal_basis_box(analysis, compact=True)

    cover_top_decoration = '<div class="cover-top-stripe"></div>' if design_template == "executive_clean" else ""
    cover_geo_decoration = '<div class="cover-geo-band"></div>' if design_template == "bold_energy" else ""
    cover_inner_open = '<div class="tech-frame">' if design_template == "technical_classic" else ""
    cover_inner_close = "</div>" if design_template == "technical_classic" else ""

    sec_prefix = ("1.0", "2.0", "3.0", "4.0") if design_template == "technical_classic" else ("Seção 01", "Seção 02", "Seção 03", "Seção 04")

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <title>Proposta Comercial {_esc(project.code)} — {_esc(project.client_name)}</title>
  <style>{css}</style>
</head>
<body>

  <!-- ==================== PÁGINA 1: CAPA PERSONALIZADA ==================== -->
  <section class="cover-page">
    {cover_inner_open}
    {cover_top_decoration}
    {cover_geo_decoration}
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
        Solução completa de geração distribuída dimensionada conforme CDC (Lei 8.078/90), Lei 14.300/2022, REN ANEEL 1.000/2021, Portaria INMETRO 140/2022 e normas ABNT NBR 5410 / NBR 16690 para a concessionária {_esc(project.utility_company)}.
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
        <div class="sub">HSP {_fmt_num(analysis.hsp_annual_avg, 2)} ({_esc(analysis.detected_location)} · {_esc(analysis.irradiation_detail or analysis.irradiation_source)})</div>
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
          <p><strong>Investimento Total:</strong> {_proposal_amount(project, analysis.final_price_brl)}</p>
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
    {cover_inner_close}
  </section>

  <!-- ==================== PÁGINA 2: RESUMO EXECUTIVO & GRÁFICO ==================== -->
  <section class="section-page first-content">
    <div class="section-header">
      <div>
        <div class="section-num">{sec_prefix[0]}</div>
        <h2 class="section-title">Resumo Executivo &amp; Balanço Energético</h2>
      </div>
      <span class="section-tag">{_esc(analysis.detected_location)} · {_esc(analysis.irradiation_detail or analysis.irradiation_source)} · HSP {_fmt_num(analysis.hsp_annual_avg, 2)} kWh/m²·dia</span>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card navy">
        <div class="kpi-label">Investimento Total</div>
        <div class="kpi-value">{_proposal_amount(project, analysis.final_price_brl)}</div>
        <div class="kpi-sub">{_fmt_brl(analysis.price_per_wp_brl)}/Wp · À vista {_proposal_amount(project, analysis.cash_price_brl)}</div>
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
        <div class="kpi-sub">{'Autoconsumo sem injeção' if analysis.zero_export else 'Já incluindo Fio B + CIP'}</div>
      </div>
    </div>

    <div class="panel">
      <h3 class="panel-title">Consumo Médio vs. Geração Estimada (Mês a Mês)</h3>
      <p class="panel-subtitle">
        Simulação sazonal para {_esc(analysis.detected_location)} · {_esc(analysis.irradiation_detail or analysis.irradiation_source)} (HSP {_fmt_num(analysis.hsp_annual_avg, 2)} kWh/m²·dia) e perdas técnicas globais de {_fmt_num(analysis.system_losses_pct, 1)}% (PR {_fmt_num(analysis.performance_ratio * 100, 1)}%).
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
        <h4>{solar_title}</h4>
        <div class="kv-row"><span>Geração média mensal (Ano 1)</span><span class="td-mono">{_fmt_num(analysis.avg_monthly_generation_kwh, 0)} kWh/mês</span></div>
        <div class="kv-row"><span>{'Disponibilidade' if analysis.zero_export else f'Fio B vigente ({analysis.base_year}: {int(analysis.fio_b_year1_transition_pct)}%) + Disp.'}</span><span class="td-mono">{analysis.availability_cost_kwh} kWh ({_esc(project.connection_type)})</span></div>
        <div class="kv-row"><span>Nova fatura média estimada (c/ CIP)</span><span class="td-mono">{_fmt_brl(analysis.avg_bill_with_solar_brl)}/mês</span></div>
        <div class="kv-row"><span>Economia líquida mensal média</span><span class="td-mono text-emerald">{_fmt_brl(analysis.avg_monthly_savings_brl)}/mês</span></div>
      </div>
    </div>
  </section>

  <!-- ==================== PÁGINA 3: ESCOPO TÉCNICO E EQUIPAMENTOS ==================== -->
  <section class="section-page">
    <div class="section-header">
      <div>
        <div class="section-num">{sec_prefix[1]}</div>
        <h2 class="section-title">Escopo Técnico, Equipamentos e Garantias</h2>
      </div>
      <span class="section-tag">Sistema {_fmt_num(project.system_power_kwp, 2)} kWp · {_esc(project.connection_type)}</span>
    </div>

    <div class="panel">
      <h3 class="panel-title">Lista de Equipamentos, Materiais e Serviços Inclusos</h3>
      <p class="panel-subtitle">
        Conferir fichas, garantias e o enquadramento INMETRO (Portarias 140/2022 e 515/2023).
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
        <h4>Responsabilidade Técnica (CREA / CFT)</h4>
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
        <div class="section-num">{sec_prefix[2]}</div>
        <h2 class="section-title">Análise Financeira, Lei 14.300 &amp; Fluxo de Caixa (25 Anos)</h2>
      </div>
      <span class="section-tag">Inflação Energética {_fmt_num(analysis.energy_inflation_annual_pct, 1)}% a.a. · TMA {_fmt_num(analysis.discount_rate_annual_pct, 1)}% a.a.</span>
    </div>

    <div class="fin-strip">
      <div class="fin-pill">
        <div class="f-lbl">Payback Simples</div>
        <div class="f-val">{_esc(analysis.simple_payback_label)}</div>
      </div>
      <div class="fin-pill">
        <div class="f-lbl">Payback Descontado</div>
        <div class="f-val">{_esc(analysis.discounted_payback_label)}</div>
      </div>
      <div class="fin-pill highlight">
        <div class="f-lbl">TIR (% a.a.)</div>
        <div class="f-val">{'Pendente' if analysis.partial_budget else _fmt_num(analysis.irr_annual_pct, 1) + '%'}</div>
      </div>
      <div class="fin-pill highlight">
        <div class="f-lbl">VPL (25 anos)</div>
        <div class="f-val">{'Pendente' if analysis.partial_budget else _fmt_brl(analysis.npv_brl)}</div>
      </div>
      <div class="fin-pill highlight">
        <div class="f-lbl">Lucro Líquido 25a</div>
        <div class="f-val">{'Pendente' if analysis.partial_budget else _fmt_brl(analysis.net_profit_25y_brl)}</div>
      </div>
    </div>

    <div class="panel">
      <h3 class="panel-title">Curva de Retorno do Investimento (Payback &amp; Fluxo Acumulado)</h3>
      <p class="panel-subtitle">
        Evolução do retorno líquido considerando {'autoconsumo sem injeção' if analysis.zero_export else 'escalonamento do Fio B (Lei 14.300)'}, degradação dos módulos (0,55%/ano), O&amp;M preventivo (0,4%/ano) e reajuste tarifário estimado.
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
            <th style="text-align: center;">{'Fio B' if analysis.zero_export else 'Fio B GD II'}</th>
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
        <strong>Premissas aplicadas:</strong> {grid_assumption} (simultaneidade) de {int(analysis.simultaneity_pct)}% isento de Fio B; custo de disponibilidade {analysis.availability_cost_kwh} kWh; CIP mensal inicial {_fmt_brl(analysis.cip_monthly_brl)}; inflação energética {_fmt_num(analysis.energy_inflation_annual_pct, 1)}% a.a.; TMA {_fmt_num(analysis.discount_rate_annual_pct, 1)}% a.a.
      </p>
    </div>
  </section>

  <!-- ==================== PÁGINA 5: CONDIÇÕES COMERCIAIS, BASE LEGAL E ACEITE ==================== -->
  <section class="section-page">
    <div class="section-header">
      <div>
        <div class="section-num">{sec_prefix[3]}</div>
        <h2 class="section-title">Condições Comerciais, Base Legal e Aceite</h2>
      </div>
      <span class="section-tag">Proposta válida até {_esc(analysis.valid_until_br)}</span>
    </div>

    <div class="payment-grid">
      <div class="payment-card cash">
        <div class="kpi-label" style="color: {palette['highlight_on_white']};">Opção 1 · Pagamento à Vista (PIX / Transferência)</div>
        <div class="cash-price">{_proposal_amount(project, analysis.cash_price_brl)}</div>
        <p style="margin: 0 0 5pt 0; font-size: 7.6pt; color: {palette['highlight_dark']};">
          Desconto comercial de <strong>{_fmt_num(analysis.cash_discount_percent, 1)}%</strong> sobre o valor de tabela ({_proposal_amount(project, analysis.final_price_brl)}).
        </p>
        <div class="kv-row"><span>Na aprovação da proposta</span><span class="td-strong">60% ({_proposal_amount(project, analysis.cash_price_brl * 0.6)})</span></div>
        <div class="kv-row"><span>Na entrega dos equipamentos</span><span class="td-strong">30% ({_proposal_amount(project, analysis.cash_price_brl * 0.3)})</span></div>
        <div class="kv-row"><span>Na vistoria / homologação</span><span class="td-strong">10% ({_proposal_amount(project, analysis.cash_price_brl * 0.1)})</span></div>
      </div>

      <div class="payment-card">
        <div class="kpi-label">Opção 2 · Financiamento Solar (Parcelas Estimadas · CDC Art. 52)</div>
        <p style="margin: 2.5pt 0 5pt 0; font-size: 7.4pt; color: #475569;">
          Simulação Tabela Price sobre {_proposal_amount(project, analysis.final_price_brl)} comparada à economia média de <strong>{_fmt_brl(analysis.avg_monthly_savings_brl)}/mês</strong> (sujeito à aprovação de crédito):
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
      <strong style="color: {palette['primary_on_white']};">Condições Gerais, Prazo e Validade ({analysis.validity_days} dias — CDC Art. 40):</strong><br />
      {_esc(analysis.commercial_notes)}
    </div>

    {legal_box}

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


def _render_proposal_html(
    project: Project,
    profile: TechnicalProfile | None,
    analysis: ProposalAnalysisResponse,
) -> str:
    branding = analysis.branding or ProposalBrandingConfig()
    palette = _build_palette(branding)
    render = _render_simple_proposal_html if branding.proposal_type == "simple" else _render_detailed_proposal_html
    result = render(project=project,profile=profile,analysis=analysis,palette=palette)
    if (project.sizing_details or {}).get("bom"):
        from app.services.bom_documents import appendix
        result = result.replace("</body>", appendix(project) + "</body>")
        if analysis.partial_budget:
            result = result.replace("</head>", """<style>@page { @top-center { content: "ORÇAMENTO PARCIAL · PREÇOS PENDENTES"; color: #b45309; font: bold 9pt sans-serif } }</style></head>""")
    return result


def generate_commercial_proposal_pdf(
    project: Project,
    profile: TechnicalProfile | None,
    analysis: ProposalAnalysisResponse,
) -> bytes:
    """Gera o PDF A4 determinístico da Proposta Comercial (Simples 2p ou Detalhada 5p) via WeasyPrint + SVG."""
    rendered_html = _render_proposal_html(project=project, profile=profile, analysis=analysis)
    from app.core.pdf_security import safe_weasyprint_url_fetcher

    fc = FontConfiguration()
    pdf_bytes = HTML(string=rendered_html, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=fc)
    del rendered_html
    gc.collect()
    assert pdf_bytes is not None
    return pdf_bytes
