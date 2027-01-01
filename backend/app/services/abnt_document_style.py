"""Folha de estilo compartilhada em padrão visual inspirado na ABNT para documentos gerados pela AutoSolar IA.

Apenas camada visual HTML/CSS para WeasyPrint (margens 30/20/20/30 mm, paginação e tabelas
sóbrias). O corpo compacto (7,8–9 pt) é intencional para memoriais técnicos densos e não
declara conformidade tipográfica integral com a NBR 14724 (fonte 12 pt / entrelinha 1,5).
Sem lógica de negócio, sem banco e sem alterar modelos oficiais de concessionária.
"""

from __future__ import annotations

from html import escape

ABNT_MARGINS = "30mm 20mm 20mm 30mm"


def _css_string(value: str) -> str:
    """Escapa texto para uso seguro dentro de strings CSS `content: \"...\"` em blocos `<style>`."""
    return (
        str(value or "")
        .replace("\x00", "")
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("<", "\\3c ")
        .replace(">", "\\3e ")
        .replace("\r", " ")
        .replace("\n", " ")
        .replace("\f", " ")
    )


def abnt_page_css(
    *,
    running_header: str,
    doc_code: str = "",
    footer_left: str = "",
    footer_right: str = "",
    hide_first_header: bool = False,
    body_size_pt: float = 9.0,
    body_line_height: float = 1.38,
) -> str:
    """Retorna bloco CSS @page e classes tipográficas sóbrias inspiradas na ABNT (margens, paginação e tabelas)."""
    header_text = _css_string(running_header)
    left_footer = _css_string(footer_left)
    right_footer = _css_string(footer_right or doc_code)

    top_left_rule = (
        f"""
      @top-left {{
        content: "{header_text}";
        font-family: "Liberation Sans", Arial, "DejaVu Sans", sans-serif;
        font-size: 7.2pt;
        color: #444444;
        border-bottom: 0.4pt solid #CCCCCC;
        padding-bottom: 3pt;
        margin-bottom: 4pt;
        vertical-align: bottom;
      }}"""
        if header_text
        else ""
    )

    bottom_left_rule = (
        f"""
      @bottom-left {{
        content: "{left_footer}";
        font-family: "Liberation Sans", Arial, "DejaVu Sans", sans-serif;
        font-size: 7pt;
        color: #444444;
        border-top: 0.4pt solid #CCCCCC;
        padding-top: 3pt;
        margin-top: 3pt;
        vertical-align: top;
      }}"""
        if left_footer
        else ""
    )

    bottom_right_rule = (
        f"""
      @bottom-right {{
        content: "{right_footer}";
        font-family: "Liberation Mono", "DejaVu Sans Mono", monospace;
        font-size: 7pt;
        color: #444444;
        border-top: 0.4pt solid #CCCCCC;
        padding-top: 3pt;
        margin-top: 3pt;
        vertical-align: top;
      }}"""
        if right_footer
        else ""
    )

    first_page_rule = (
        """
    @page :first {
      @top-left { content: none; border-bottom: none; }
      @top-right { content: none; border-bottom: none; }
    }"""
        if hide_first_header
        else ""
    )

    return f"""
    @page {{
      size: A4 portrait;
      margin: {ABNT_MARGINS};
      background: #FFFFFF;{top_left_rule}
      @top-right {{
        content: "Página " counter(page) " de " counter(pages);
        font-family: "Liberation Sans", Arial, "DejaVu Sans", sans-serif;
        font-size: 7.5pt;
        color: #111111;
        font-variant-numeric: tabular-nums;
        border-bottom: 0.4pt solid #CCCCCC;
        padding-bottom: 3pt;
        margin-bottom: 4pt;
        vertical-align: bottom;
        white-space: nowrap;
      }}{bottom_left_rule}{bottom_right_rule}
    }}{first_page_rule}

    * {{ box-sizing: border-box; }}

    body {{
      margin: 0;
      padding: 0;
      background: #FFFFFF;
      color: #111111;
      font-family: "Liberation Sans", Arial, "DejaVu Sans", sans-serif;
      font-size: {float(body_size_pt):g}pt;
      line-height: {float(body_line_height):g};
      font-variant-numeric: tabular-nums;
    }}

    .abnt-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      gap: 10pt;
      background: #FFFFFF;
      color: #111111;
      border-bottom: 1pt solid #111111;
      padding-bottom: 6pt;
      margin-bottom: 8pt;
    }}
    .abnt-header-main {{ flex: 1; min-width: 0; }}
    .abnt-kicker {{
      font-size: 7pt;
      font-weight: 700;
      letter-spacing: 0.4pt;
      text-transform: uppercase;
      color: #444444;
      margin: 0 0 2pt 0;
    }}
    .abnt-header h1, h1.abnt-title {{
      margin: 0;
      font-size: 12.5pt;
      font-weight: 700;
      line-height: 1.2;
      color: #111111;
      text-transform: uppercase;
      letter-spacing: 0.2pt;
    }}
    .abnt-subtitle {{
      margin: 2pt 0 0 0;
      font-size: 8pt;
      color: #333333;
      line-height: 1.3;
    }}
    .abnt-header-aside {{
      text-align: right;
      font-size: 7.4pt;
      color: #333333;
      line-height: 1.35;
      max-width: 56mm;
    }}
    .abnt-header-aside img {{
      max-height: 12mm;
      max-width: 44mm;
      object-fit: contain;
      display: block;
      margin-left: auto;
    }}
    .abnt-company-text {{
      font-size: 7.8pt;
      font-weight: 700;
      text-transform: uppercase;
      color: #111111;
      letter-spacing: 0.25pt;
    }}

    .abnt-h2, h2 {{
      margin: 8pt 0 4pt 0;
      padding-bottom: 1.5pt;
      font-size: 9pt;
      font-weight: 700;
      line-height: 1.25;
      color: #111111;
      text-transform: uppercase;
      letter-spacing: 0.25pt;
      border-bottom: 0.75pt solid #111111;
      break-after: avoid;
      page-break-after: avoid;
    }}

    .abnt-section-meta {{
      font-size: 7.4pt;
      color: #444444;
      margin: 0 0 4pt 0;
    }}

    .abnt-block {{
      margin-bottom: 6pt;
      break-inside: avoid;
      page-break-inside: avoid;
    }}

    .abnt-grid2 {{
      display: flex;
      gap: 8pt;
      align-items: stretch;
    }}
    .abnt-col {{ flex: 1; min-width: 0; }}

    table.abnt-table, table.abnt-kv {{
      width: 100%;
      border-collapse: collapse;
      border-top: 1pt solid #111111;
      border-bottom: 1pt solid #111111;
      margin: 3pt 0 6pt 0;
      background: #FFFFFF;
      color: #111111;
    }}
    table.abnt-table tr, table.abnt-kv tr {{
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    table.abnt-table thead th {{
      background: #F5F5F5;
      color: #111111;
      font-weight: 700;
      font-size: 6.9pt;
      text-transform: uppercase;
      letter-spacing: 0.2pt;
      text-align: left;
      padding: 3.5pt 4.5pt;
      border-bottom: 0.75pt solid #111111;
    }}
    table.abnt-table td {{
      font-size: 7.3pt;
      color: #111111;
      padding: 3pt 4.5pt;
      border-bottom: 0.4pt solid #D4D4D4;
      vertical-align: top;
      overflow-wrap: anywhere;
    }}
    table.abnt-table tbody tr:last-child td {{
      border-bottom: none;
    }}

    table.abnt-kv th {{
      width: 44%;
      font-size: 7.2pt;
      font-weight: 400;
      color: #444444;
      text-align: left;
      padding: 2.4pt 4pt 2.4pt 2pt;
      border-bottom: 0.4pt solid #D4D4D4;
      vertical-align: top;
    }}
    table.abnt-kv td {{
      font-size: 7.4pt;
      font-weight: 700;
      color: #111111;
      padding: 2.4pt 2pt 2.4pt 4pt;
      border-bottom: 0.4pt solid #D4D4D4;
      vertical-align: top;
      overflow-wrap: anywhere;
    }}
    table.abnt-kv tr:last-child th,
    table.abnt-kv tr:last-child td {{
      border-bottom: none;
    }}

    .abnt-table-total td, .abnt-table-total th {{
      background: #F5F5F5;
      border-top: 0.75pt solid #111111;
      border-bottom: none;
      font-weight: 700;
      color: #111111;
    }}

    .abnt-formula {{
      background: #F5F5F5;
      border-top: 0.5pt solid #CCCCCC;
      border-bottom: 0.5pt solid #CCCCCC;
      border-left: 2pt solid #111111;
      padding: 4pt 6.5pt;
      font-family: "Liberation Mono", "DejaVu Sans Mono", monospace;
      font-size: 7pt;
      line-height: 1.38;
      color: #111111;
      margin: 3.5pt 0 5pt 0;
      overflow-wrap: anywhere;
      break-inside: avoid;
    }}

    .abnt-notice {{
      background: #F5F5F5;
      border: 0.6pt solid #111111;
      border-left: 2.5pt solid #111111;
      padding: 4.5pt 7.5pt;
      margin: 0 0 7pt 0;
      font-size: 7.5pt;
      line-height: 1.36;
      color: #111111;
      break-inside: avoid;
    }}
    .abnt-notice p {{
      margin: 0 0 2pt 0;
    }}
    .abnt-notice p:last-child {{
      margin-bottom: 0;
    }}

    .abnt-stamp-ok {{
      display: inline-block;
      border: 0.6pt solid #111111;
      background: #FFFFFF;
      color: #111111;
      padding: 0.5pt 3.5pt;
      font-size: 6.3pt;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.2pt;
      vertical-align: middle;
    }}
    .abnt-stamp-alert {{
      display: inline-block;
      border: 1pt solid #111111;
      background: #F5F5F5;
      color: #111111;
      padding: 0.5pt 3.5pt;
      font-size: 6.3pt;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.2pt;
      vertical-align: middle;
    }}

    .abnt-sig-grid {{
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      gap: 18pt;
      margin-top: 8pt;
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    .abnt-sig-col {{
      flex: 1;
      text-align: center;
      min-width: 0;
    }}
    .abnt-sig-space {{
      height: 16mm;
      display: flex;
      align-items: flex-end;
      justify-content: center;
      padding-bottom: 2.5pt;
      font-size: 7pt;
      color: #444444;
    }}
    .abnt-sig-space img {{
      max-height: 15mm;
      max-width: 52mm;
      object-fit: contain;
    }}
    .abnt-sig-line {{
      border-top: 0.75pt solid #111111;
      padding-top: 2.5pt;
      font-size: 7.4pt;
      line-height: 1.32;
      color: #111111;
    }}

    .abnt-photo-frame {{
      flex: 1;
      border: 0.6pt solid #999999;
      padding: 4.5pt;
      background: #FFFFFF;
      text-align: center;
      break-inside: avoid;
    }}
    .abnt-photo-frame h3, .abnt-photo-frame h4 {{
      margin: 0 0 3.5pt 0;
      font-size: 7.2pt;
      font-weight: 700;
      text-transform: uppercase;
      color: #111111;
      border-bottom: 0.4pt solid #CCCCCC;
      padding-bottom: 2pt;
    }}
    .abnt-photo-img {{
      max-width: 100%;
      max-height: 44mm;
      object-fit: contain;
      display: block;
      margin: 0 auto;
    }}
    .abnt-photo-empty {{
      height: 38mm;
      border: 0.6pt dashed #999999;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      color: #444444;
      font-size: 7.2pt;
      background: #FFFFFF;
    }}
    .abnt-photo-empty span {{
      font-size: 6.6pt;
      margin-top: 2pt;
      color: #666666;
    }}

    .abnt-norms {{
      margin: 2pt 0 0 0;
      padding-left: 13pt;
      font-size: 7.2pt;
      line-height: 1.34;
      color: #111111;
    }}
    .abnt-norms li {{
      margin-bottom: 1.5pt;
    }}

    .abnt-caption {{
      font-size: 7pt;
      color: #444444;
      margin: 2pt 0 0 0;
    }}

    .mono {{
      font-family: "Liberation Mono", "DejaVu Sans Mono", monospace;
      font-variant-numeric: tabular-nums;
    }}
    .center {{ text-align: center; }}
    .right {{ text-align: right; }}
    .page-break {{ page-break-before: always; break-before: page; }}
    """


def abnt_notice_html(title: str, body: str) -> str:
    """Bloco monocromático formal de nota ou declaração técnica."""
    heading = f"<strong>{escape(title)}</strong><br/>" if title else ""
    return f'<div class="abnt-notice">{heading}{escape(body)}</div>'
