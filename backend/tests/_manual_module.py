"""Ficha sintética, sem vínculo com equipamentos do mercado."""
import io
import json

from reportlab.pdfgen import canvas


def specs(power=550, **changes):
    values = dict(power_wp=power, length_mm=2000, width_mm=1250, thickness_mm=32,
                  weight_kg=27, warranty_product_years=12, technology="Monocristalino",
                  voc=50, vmpp=44, isc=15, imp=power / 44,
                  beta_voc=-0.25, alpha_isc=0.05, gamma_pmax=-0.32)
    return json.dumps({**values, **changes})


def sheet():
    out = io.BytesIO()
    pdf = canvas.Canvas(out)
    pdf.drawString(50, 700, "Ficha sintetica MAN-LX-550")
    pdf.save()
    return {"datasheet_file": ("ficha.pdf", out.getvalue(), "application/pdf")}


def module(**changes):
    return dict(category="module", brand="Solar Demo", model_name="MAN-LX-550",
                specs_json=specs()) | changes
