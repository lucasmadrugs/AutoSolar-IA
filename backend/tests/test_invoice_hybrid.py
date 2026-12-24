"""Somente dados fictícios. Nenhuma imagem de cliente."""
import asyncio
import io
import time

import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from app.services.invoice_extractor import extract_invoice_data

LINES = [
    "NEOENERGIA ELEKTRO",
    "CLASSIFICACAO: B1 - RESIDENCIAL BAIXA RENDA",
    "TIPO DE FORNECIMENTO: BIFASICO",
    "NOME DO CLIENTE: TITULAR SINTETICO",
    "CPF: ***.***.***-**",
    "NUMERO DA UNIDADE CONSUMIDORA",
    "9.000.000.000-00",
    "ENDERECO: RUA FICTICIA, 0 - TESTE, CIDADE TESTE - SP",
    "REF.: MES / ANO: 03/2026",
    "VENCIMENTO: 15/04/2026",
    "HISTORICO DE CONSUMO",
    "MAR.26    321     31",
    "FEV.26    234     28",
    "JAN.26    456     30",
]
EXPECTED = dict(utility_company="Neoenergia Elektro", uc_number="900000000000",
                client_name="TITULAR SINTETICO", consumer_class="Residencial", subgroup="B1",
                client_document="***.***.***-**", connection_type="Bifásico",
                installation_address=LINES[7].split(": ")[1], reference_month="MAR/26",
                due_date="15/04/2026", current_consumption_kwh=321,
                consumption_history={"JAN/26":456,"FEV/26":234,"MAR/26":321})


def fixture(kind):
    buf = io.BytesIO()
    img = Image.new("RGB", (1200, 1540), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype("DejaVuSans.ttf", 34)
    for i, line in enumerate(LINES):
        draw.text((40, 60 + i*98), line, font=font, fill="black")
    if kind in ("digital","scan","weak","wrong","energisa"):
        pdf = canvas.Canvas(buf, pagesize=(600,770))
        if kind in ("scan","weak"):
            pdf.drawImage(ImageReader(img),0,0,600,770)
            if kind=="weak":
                pdf.drawString(20, 10, "pagina")
        else:
            for i, line in enumerate(LINES if kind!="wrong" else ["RECEITA DE BOLO"]):
                pdf.drawString(20,740-i*49,line.replace("NEOENERGIA ELEKTRO","ENERGISA SUL-SUDESTE") if kind=="energisa" else line)
        pdf.save()
        return buf.getvalue(),"pdf"
    if kind=="jpg":
        surface = Image.new("RGB",(1440,1800),"#554936")
        shade = Image.linear_gradient("L").resize(img.size).point(lambda x: 245-x//4)
        surface.paste(img,(120,100),shade)
        surface.rotate(2,fillcolor="#554936").save(buf,"JPEG",quality=48)
        return buf.getvalue(),"jpg"
    if kind=="exif":
        exif=Image.Exif()
        exif[274]=6
        img.transpose(Image.Transpose.ROTATE_90).save(buf,"JPEG",exif=exif)
        return buf.getvalue(),"jpg"
    if kind=="dark":
        img=img.filter(ImageFilter.GaussianBlur(35)).point(lambda x:x//20)
    img.save(buf,"PNG")
    return buf.getvalue(),"png"


@pytest.mark.parametrize("kind",["digital","energisa","scan","weak","jpg","png","exif","wrong","dark","invalid"])
def test_invoice(kind):
    data,ext=fixture(kind) if kind!="invalid" else (b"invalid","jpg")
    calls=[]
    start=time.monotonic()
    result=asyncio.run(extract_invoice_data(data,"test."+ext,"",before_ocr=lambda:calls.append(1)))[0]
    fields=result.fields
    correct=0
    for key,expected in EXPECTED.items():
        value=getattr(result,key)
        if key=="consumption_history":
            value={v.month:v.kwh for v in value if v.origin=="lido"}
        if kind=="energisa":
            if key=="utility_company":
                expected="Energisa Sul-Sudeste"
            if key=="consumer_class":
                expected="B1 — Residencial"
        if value==expected:
            correct+=1
        elif fields[key].state=="lido":
            pytest.fail(f"{key} incorreto sem aviso")
        else:
            assert fields[key].reason
    print(kind,correct,sum(fields[k].state=="revisar" for k in EXPECTED),
          round(time.monotonic()-start,2),result.peak_kib,result.codes)
    if kind in ("invalid","dark","wrong"):
        assert result.codes and not result.uc_number
    elif kind in ("digital","energisa"):
        assert correct==12 and not calls
    else:
        assert calls==[1] and correct>=7 and result.utility_company=="Neoenergia Elektro"
        assert "ocr_unavailable" not in result.codes
    assert fields["tariff_brl_kwh"].state=="estimado"
