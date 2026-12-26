"""Prancha complementar em milímetros, em escala física, para revisão do RT."""

import base64
from io import StringIO
from math import dist

import ezdxf
from engine.unifilar import select_layout
from engine.unifilar.blocks import CadDrawer
from engine.unifilar.blocks.microgeracao import (
    CA,
    EQUIP,
    FRAME,
    MUTED,
    PROTECTION,
    SOLAR,
    label,
    plaque,
)
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
from ezdxf.addons.drawing.layout import Page, Settings, Units
from ezdxf.addons.drawing.svg import SVGBackend
from weasyprint import HTML

from .survey import elevation_scale, geometry

STEM = "03B_Planta_e_Vista_Frontal"
TITLE = "Planta de situação e vista frontal do padrão"
GREEN = (4, 120, 87)


def _plan(d, dossier):
    s, utm = dossier.site_survey, dossier.utm
    vertices, names, start, end, scale = geometry(s, utm)
    label(d, 28, 522, 415, f"01    PLANTA DE SITUAÇÃO    /    NDU 013.11    /    1:{scale}", 5)
    label(
        d,
        28,
        507,
        420,
        f"Centroide FV   •   SIRGAS 2000  /  UTM {utm['fuso']}S   •   E {utm['easting']:.6f} m   /   N {utm['northing']:.6f} m",
        4,
    )
    xs, ys = zip(*vertices, start, end)

    def project(pt):
        return (
            247 + (pt[0] - (max(xs) + min(xs)) / 2) * 1000 / scale,
            332 + (pt[1] - (max(ys) + min(ys)) / 2) * 1000 / scale,
        )

    for i, pt in enumerate(vertices):
        d.line(*project(pt), *project(vertices[(i + 1) % len(vertices)]), EQUIP)
    d.line(*project(start), *project(end), CA)
    for pt, key, layer in [
        *((p, str(i + 1), EQUIP) for i, p in enumerate(vertices)),
        (start, "D", CA),
        (end, "E", CA),
        ((0, 0), "G", PROTECTION),
    ]:
        x, y = project(pt)
        # Máscara pequena para manter o identificador legível sobre o traço.
        solid = d.msp.add_solid(
            [(x - 4, y - 4), (x + 4, y - 4), (x - 4, y + 4), (x + 4, y + 4)], dxfattribs={"layer": layer}
        )
        solid.rgb = (255, 255, 255)
        d.circle(x, y, 5, layer)
        d.text(key, x, y, 3.7)
    d.line(478, 444, 478, 479, FRAME)
    for side in (-1, 1):
        d.line(478 + side * 5, 466, 478, 479, FRAME)
    d.text("N", 478, 488, 5)
    label(
        d,
        28,
        176,
        456,
        f"G   Centroide da geração     /     D   Derivação • {s.pole}     /     E   Entrega na UC {s.uc}",
        3.9,
    )
    label(
        d,
        28,
        164,
        455,
        f"Ramal de ligação D–E em projeção   {dist(start, end):.2f} m     /     ΔE e ΔN em metros a partir de G",
        3.8,
        MUTED,
    )
    for i, (p, name) in enumerate(zip(vertices, names)):
        x, y = 28 + i // 4 * 232, 147 - (i % 4) * 11
        label(
            d, x, y, 224, f"{i + 1} → {(i + 1) % len(vertices) + 1}    ({p[0]:g}, {p[1]:g})    {name}", 3.7
        )
    label(
        d,
        28,
        99,
        450,
        f"D   ({start[0]:g}, {start[1]:g}) m      /      E   ({end[0]:g}, {end[1]:g}) m      /      Norte de quadrícula",
        3.7,
        MUTED,
    )


def _front(d, s, spec):
    # Medição em poste auxiliar com saída aérea. Projeção frontal do levantamento.
    scale = elevation_scale(s.height)
    label(d, 512, 522, 300, f"02    VISTA FRONTAL    /    POSTE AUXILIAR    /    1:{scale}", 5)
    label(d, 512, 507, 300, "NDU 001 • desenho 18   /   NDU 013.13   /   Cotas em mm", 4)
    x, y = 590, 485 - s.height / scale
    top = y + s.meter_top / scale
    w, h = s.meter_width / scale, s.meter_height / scale
    r = s.diameter / (2 * scale)
    anchor = y + s.attachment / scale
    # Ocultar o poste por trás da placa e da caixa.
    sign = y + s.sign_base / scale
    for dx in (x - r, x + r):
        for bottom, upper in ((y, top - h), (top, sign), (sign + 180 / scale, 485)):
            d.line(dx, bottom, dx, upper, EQUIP)
    d.line(x - r, 485, x + r, 485, EQUIP)
    d.line(513, y, 667, y, FRAME)
    for side in (-1, 1):
        # Entrada não medida à esquerda e saída medida à direita (NDU 001 p. 43).
        a = x + side * (r + 1.5)
        d.line(a, top, a, anchor, CA)
        d.line(a, anchor, x + side * 75, anchor, CA)
        d.circle(a, anchor, 1, PROTECTION)
    label(d, 515, 494, 68, "Ramal de ligação", 3.4)
    label(d, 600, 494, 65, "Saída aérea", 3.4)
    d.rect(x - w / 2, top - h, w, h, EQUIP, color_rgb=GREEN)
    d.circle(x, top - h / 2, min(w, h) * 0.28, EQUIP)
    d.line(x - w / 2 - 6, top, x - w / 2 - 6, y, FRAME)
    for dy in (top, y):
        d.line(x - w / 2 - 9, dy, x - w / 2 - 3, dy, FRAME)
    label(d, 515, top - h / 2, 36, f"{s.meter_top:g}", 3.7)
    label(d, 620, top - h / 2, 46, "Medidor", 3.7)
    d.rect(x - 125 / scale, sign, 250 / scale, 180 / scale, PROTECTION)
    label(d, 620, sign + 90 / scale, 46, "Placa GD", 3.7)
    d.line(x, top - h, x, y - 2400 / scale, CA, color_rgb=GREEN)
    d.line(x - w / 2 - 6, top, x - w / 2, top, FRAME)
    d.line(x + r, top - h - 3, x, top - h - 3, CA, color_rgb=GREEN)
    d.rect(x - 6, y - 6, 12, 6, EQUIP)
    label(d, 619, y - 10, 48, "Inspeção", 3.6)
    label(d, 619, y - 32, 48, "Terra / haste", 3.6, GREEN)
    d.line(675, 150, 675, 499, FRAME)
    for i, txt in enumerate(
        (
            f"Poste metálico Ø {s.diameter:g}   /   altura livre {s.height:g}",
            f"Ancoragem {s.attachment:g}   /   placa a {s.sign_base:g} do piso",
            f"Caixa do medidor {s.meter_width:g} × {s.meter_height:g}",
            "Eletrodutos de entrada e saída",
            s.conduit,
            f"Terra da entrada {s.earth_mm2:g} mm²   /   {s.rods} haste(s)   /   {s.resistance:g} Ω",
            "Haste de referência Ø 17,30 × 2.400",
            "Conferir equipotencialização do poste,",
            "caixa de inspeção e arranjo de hastes.",
            "NDU 001 pp. 53–54, 130–131",
        )
    ):
        label(d, 685, 481 - i * 13, 130, txt, 3.65)
    label(d, 685, 331, 126, "PLACA   /   DETALHE SEM ESCALA", 4)
    plaque(d, spec, 748, 277, 91)
    for i, t in enumerate(
        [
            "Ref. 250 × 180 mm   /   PVC ou acrílico ≥ 1 mm",
            "Tinta anticorrosiva, sem adesivo.",
            "Instalar junto à medição. NDU 013 p. 66.",
        ]
    ):
        label(d, 685, 219 - i * 13, 130, t, 3.6)
    label(
        d, 512, 133, 302, "Aterramento em projeção. Conferir em campo afastamentos, fixações e cotas.", 3.9
    )
    label(
        d,
        512,
        117,
        302,
        "A figura 013.13 é ilustrativa. Validar a categoria, os ramais e o padrão com o RT.",
        3.9,
    )
    label(
        d, 512, 101, 302, "Imprimir em A1 a 100%. Conferir escala antes de utilizar as medidas.", 3.9, MUTED
    )


def generate(project, profile, dossier, font_config=None):
    from app.services.cad_service import CAD_LAYERS

    from ..energisa import BY_SLUG

    slug = next(k for k, v in BY_SLUG.items() if v == dossier.sigla_distribuidora)
    spec = select_layout(slug, "complete", "A1", project.connection_type).spec
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4
    doc.styles.add("AUTOSOLAR", font="LiberationSans-Regular.ttf")
    for name, aci, rgb, lw, lt, _ in CAD_LAYERS:
        layer = doc.layers.add(name, color=aci, linetype=lt)
        layer.rgb = rgb
        layer.dxf.lineweight = lw
    for key, value in {
        "concessionaria_slug": slug,
        "sha256_fonte": spec["sha256_fonte"],
        "sha256_padrao_entrada": spec["padrao_entrada"]["sha256"],
        "tipo_evidencia": spec["tipo_evidencia"],
        "status_desenho": "estudo do levantamento",
        "referencias": "013.11 / 013.13 / NDU 001 des. 18",
    }.items():
        doc.ezdxf_metadata()[key] = value
    d = CadDrawer(doc)
    d.rect(16, 16, 809, 562, "0-BORDA")
    d.line(16, 539, 825, 539, FRAME)
    d.line(16, 87, 825, 87, FRAME)
    d.line(500, 87, 500, 539, FRAME)
    d.line(26, 548, 26, 569, FRAME, color_rgb=SOLAR)
    label(d, 33, 562, 527, "IMPLANTAÇÃO E ENTRADA   /   MICROGERAÇÃO FOTOVOLTAICA", 7)
    label(d, 33, 549, 521, spec["nome_oficial"], 4.5)
    label(d, 583, 562, 230, "ESTUDO   /   REVISÃO DO RT PENDENTE", 5)
    label(d, 583, 549, 230, "NDU 013 v9.0   •   NDU 001 v7.0   •   A1   /   03B", 4)
    _plan(d, dossier)
    _front(d, dossier.site_survey, spec)
    art = project.art_config or {}
    for x, width, lines in [
        (
            28,
            325,
            [
                project.client_name,
                project.installation_address,
                f"UC {dossier.uc_number}    /    Projeto {project.code}",
                f"{project.system_power_kwp:g} kWp   /   {project.inverter_power_kw:g} kW CA   /   GD instalada   {'Sim' if dossier.generation_installed else 'Não'}",
            ],
        ),
        (
            375,
            265,
            [
                profile.company_name,
                profile.engineer_name,
                profile.registration_number,
                f"ART / TRT    {art.get('protocol_number') or 'Conferir emissão'}",
            ],
        ),
    ]:
        for i, value in enumerate(lines):
            label(d, x, 73 - 15 * i, width, value, 4.5)
    d.line(362, 16, 362, 87, FRAME)
    d.line(651, 16, 651, 87, FRAME)
    label(d, 665, 73, 145, "ASSINATURA ICP-BRASIL DO RT", 4, MUTED)
    if doc.audit().errors:
        raise ValueError("Falha na auditoria DXF da planta e da vista frontal.")
    stream = StringIO()
    doc.write(stream)
    backend = SVGBackend()
    config = Configuration(background_policy=BackgroundPolicy.CUSTOM, custom_bg_color="#FFFFFF")
    Frontend(RenderContext(doc), backend, config=config).draw_layout(doc.modelspace())
    from app.core.pdf_security import safe_weasyprint_url_fetcher
    from app.core.svg_sanitizer import sanitize_svg_markup

    svg = sanitize_svg_markup(backend.get_string(Page(841, 594, Units.mm), settings=Settings(fit_page=False, scale=1)))
    data = base64.b64encode(svg.encode()).decode()
    html = "<style>@page{size:841mm 594mm;margin:0}body{margin:0}img{width:841mm;height:594mm;display:block}</style>"
    pdf = HTML(
        string=html + f'<img src="data:image/svg+xml;base64,{data}">',
        url_fetcher=safe_weasyprint_url_fetcher,
    ).write_pdf(
        font_config=font_config
    )
    return stream.getvalue().encode(), pdf
