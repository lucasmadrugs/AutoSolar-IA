"""Parsers determinísticos para extração estruturada de faturas brasileiras (recorte Energisa/BT)."""
from __future__ import annotations

import io
import re
from typing import Literal

from PIL import Image, ImageOps
from pydantic import BaseModel

from app.schemas.sizing import MonthlyConsumptionItem

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None

try:
    import pymupdf
except ImportError:  # pragma: no cover
    pymupdf = None

MONTH_LABELS_PT = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]
_MONTH_SET = set(MONTH_LABELS_PT)

BR_STATES = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
    "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
    "SP", "SE", "TO",
}

TariffType = Literal["lida", "calculada", "padrao"]


class StructuredAddress(BaseModel):
    street: str = ""
    number: str = ""
    complement: str = ""
    district: str = ""
    city: str = ""
    state: str = ""
    postal_code: str = ""


def _strip_accents(value: str) -> str:
    return value.translate(str.maketrans("áàâãäéèêëíìîïóòôõöúùûüçÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇ", "aaaaaeeeeiiiiooooouuuucAAAAAEEEEIIIIOOOOOUUUUC"))


def validate_uc_format(uc_number: str, utility_company: str = "") -> tuple[bool, str | None]:
    """Valida formato básico da UC por distribuidora (sem inventar dígito verificador não documentado)."""
    digits = re.sub(r"\D", "", uc_number or "")
    if not digits:
        return False, "Número da UC ausente."
    util = _strip_accents(utility_company or "").lower()
    if "energisa" in util:
        if 6 <= len(digits) <= 12:
            return True, None
        return False, f"UC Energisa com {len(digits)} dígito(s) fora da faixa esperada (6 a 12 dígitos)."
    if "cpfl" in util or "cemig" in util:
        if 8 <= len(digits) <= 12:
            return True, None
        return False, f"UC com {len(digits)} dígito(s) fora da faixa esperada (8 a 12 dígitos)."
    if 5 <= len(digits) <= 15:
        return True, None
    return False, f"UC com {len(digits)} dígito(s) fora da faixa esperada (5 a 15 dígitos)."


def detect_uc_number(text: str, utility_company: str = "") -> tuple[str, bool, str | None]:
    """Extrai e normaliza o número da Unidade Consumidora (somente dígitos)."""
    patterns = [
        r"(?:UNIDADE\s+CONSUMIDORA\s*(?:\(\s*UC\s*\))?|N[º°o\.]?\s*(?:DA\s*)?UC|C[ÓO]DIGO\s*(?:DA\s*)?(?:UC|INSTALA[ÇC][ÃA]O)|N[º°o\.]?\s*DA\s*INSTALA[ÇC][ÃA]O|\bINSTALA[ÇC][ÃA]O|\bUC\b)\s*[:\-]?\s*([0-9][0-9.\-/]{3,18}[0-9])",
    ]
    invalid = None
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            raw = match.group(1).strip()
            # Ignora se parecer CPF (11) ou CNPJ (14) com pontuação típica
            if re.fullmatch(r"\d{3}\.\d{3}\.\d{3}-\d{2}", raw) or re.fullmatch(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", raw):
                continue
            digits = re.sub(r"\D", "", raw)
            if digits:
                valid, err = validate_uc_format(digits, utility_company)
                if valid and digits.strip("0"):
                    return digits, True, None
                invalid = (digits, False, err or "UC inválida")
    return invalid or ("", False, None)


def detect_class_and_subgroup(text: str) -> tuple[str, str]:
    """Extrai classe canônica e subgrupo tarifário sem presumir Residencial/B1."""
    upper = _strip_accents(text).upper()
    class_line = ""
    for pat in (
        r"(?:CLASSIFICA[C][A]O|CLASSE(?:\s+DE\s+CONSUMO)?|MODALIDADE(?:\s+TARIF[A]RIA)?)\s*[:\-]\s*([^\r\n]{2,120})",
        r"(?:SUBGRUPO(?:\s+TARIF[A]RIO)?)\s*[:\-]\s*([^\r\n]{2,60})",
    ):
        hit = re.search(pat, upper)
        if hit:
            class_line += " " + hit.group(1)
    if not class_line.strip():
        return "", ""

    sub_match = re.search(r"\b(B1|B2|B3|B4|A3A|A1|A2|A3|A4)\b", class_line)
    if not sub_match:
        sub_match = re.search(r"\bSUBGRUPO(?:\s+TARIFARIO)?\s*[:\-]?\s*(AS)\b", upper)
    subgroup = sub_match.group(1) if sub_match else ""

    if not subgroup:
        for label, name in (("INDUSTRIAL", "Industrial"), ("COMERCIAL", "Comercial"),
                            ("RURAL", "Rural"), ("RESIDENCIAL", "Residencial"),
                            ("SERVICO PUBLICO", "Serviço Público"), ("PODER PUBLICO", "Poder Público")):
            if label in class_line:
                return name, ""
        return "", ""

    if "INDUSTRIAL" in class_line:
        if subgroup.startswith("A"):
            return f"{subgroup} — Industrial MT", subgroup
        return "B3 — Industrial BT", subgroup
    if "SERVICO PUBLICO" in class_line:
        return "Serviço Público", subgroup
    if "PODER PUBLICO" in class_line:
        return "B4 — Poder Público", subgroup
    if "RURAL" in class_line or "AGROPECUAR" in class_line:
        return "B2 — Rural", subgroup
    if "COMERCIAL" in class_line or "SERVICOS" in class_line:
        if subgroup.startswith("A"):
            return f"{subgroup} — Comercial MT", subgroup
        return "B3 — Comercial / Serviços", subgroup
    if "RESIDENCIAL" in class_line:
        return "B1 — Residencial", subgroup

    # Se encontrou apenas o subgrupo explícito sem palavra-chave de classe
    if subgroup == "B1":
        return "B1 — Residencial", "B1"
    if subgroup == "B2":
        return "B2 — Rural", "B2"
    if subgroup == "B4":
        return "B4 — Poder Público", "B4"
    if subgroup:
        return "", subgroup
    return "", ""


def detect_nominal_voltage(text: str) -> str:
    """Extrai tensão nominal declarada e normaliza para formato menor/maior (ex.: 127/220)."""
    candidates = [
        (r"\b(?:127\s*/\s*220|220\s*/\s*127)\s*V?\b", "127/220"),
        (r"\b(?:220\s*/\s*380|380\s*/\s*220)\s*V?\b", "220/380"),
        (r"\b(?:127\s*/\s*254|254\s*/\s*127)\s*V?\b", "127/254"),
        (r"\b(?:115\s*/\s*230|230\s*/\s*115)\s*V?\b", "115/230"),
        (r"\b(?:120\s*/\s*240|240\s*/\s*120)\s*V?\b", "120/240"),
    ]
    # Prioriza linha com rótulo de tensão/fornecimento/rede
    for line in text.splitlines():
        if re.search(r"TENS[AÃ]O|REDE|FORNECIMENTO|VOLTAGEM|LIGA[CÇ][AÃ]O", line, re.IGNORECASE):
            for pat, normalized in candidates:
                if re.search(pat, line, re.IGNORECASE):
                    return normalized
    return ""


def detect_reference_month(text: str) -> str:
    """Extrai mês de referência rotulado e normaliza para MMM/AA."""
    labeled = re.search(
        r"(?:M[EÊ]S\s*(?:DE\s*)?REFER[EÊ]NCIA|REFER[EÊ]NCIA|COMPET[EÊ]NCIA|\bREF\.?)\s*[:\-]?\s*"
        r"((?:JAN|FEV|MAR|ABR|MAI|JUN|JUL|AGO|SET|OUT|NOV|DEZ)[/\-\s](?:20)?\d{2}|(?:0[1-9]|1[0-2])[/\-](?:20)?\d{2})",
        text,
        re.IGNORECASE,
    )
    if not labeled:
        return ""
    token = labeled.group(1).upper().replace("-", "/").replace(" ", "/")
    parts = token.split("/")
    if len(parts) != 2:
        return ""
    head, yr = parts
    year_short = yr[-2:]
    if head in _MONTH_SET:
        return f"{head}/{year_short}"
    if head.isdigit() and 1 <= int(head) <= 12:
        return f"{MONTH_LABELS_PT[int(head) - 1]}/{year_short}"
    return ""


def _parse_money(raw: str) -> float:
    clean = raw.strip().replace(" ", "")
    if "," in clean and "." in clean:
        clean = clean.replace(".", "").replace(",", ".")
    elif "," in clean:
        clean = clean.replace(",", ".")
    return float(clean)


def detect_tariff_with_type(text: str) -> tuple[float | None, TariffType]:
    """Extrai tarifa unitária (lida) ou estima por total/kWh (calculada); senão (None, 'padrao')."""
    patterns = [
        r"(?:TARIFA\s*(?:FINAL|COM\s*IMPOSTOS|APLICADA|MEDIA|M[EÉ]DIA)?|PRE[CÇ]O\s*UNIT[AÁ]RIO)\s*[:\-]?\s*(?:R\$\s*)?(\d[.,]\d{2,4})\s*(?:/?\s*kWh)?",
        r"R\$\s*(\d[.,]\d{2,4})\s*/\s*kWh",
        r"(\d[.,]\d{2,4})\s*R\$/kWh",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            val = float(match.group(1).replace(",", "."))
            if 0.35 <= val <= 2.50:
                return round(val, 3), "lida"

    total_match = re.search(
        r"(?:VALOR\s+(?:TOTAL\s+)?(?:A\s+PAGAR|DA\s+FATURA)|TOTAL\s+A\s+PAGAR)\s*[:\-]?\s*R\$\s*([\d.]+,\d{2}|\d+\.\d{2})",
        text,
        re.IGNORECASE,
    )
    kwh_match = re.search(
        r"(?:CONSUMO\s+(?:FATURADO|ATIVO|MEDIDO|DO\s+M[EÊ]S))\s*[:\-]?\s*(\d{2,6}(?:[.,]\d{1,2})?)\s*kWh",
        text,
        re.IGNORECASE,
    )
    if total_match and kwh_match:
        try:
            total_brl = _parse_money(total_match.group(1))
            kwh = _parse_money(kwh_match.group(1))
            if kwh > 0:
                ratio = total_brl / kwh
                if 0.35 <= ratio <= 2.50:
                    return round(ratio, 3), "calculada"
        except ValueError:
            pass
    return None, "padrao"


def detect_consumption_history_with_origins(text: str) -> tuple[list[MonthlyConsumptionItem], bool]:
    """Extrai meses efetivamente lidos da fatura, todos marcados com origin='lido'."""
    month_regex = r"(JAN|FEV|MAR|ABR|MAI|JUN|JUL|AGO|SET|OUT|NOV|DEZ)[/\-\s](\d{2,4})\s*[:\-]?\s*(\d{2,5}(?:[.,]\d{1,2})?)\s*(?:kWh)?"
    found: list[MonthlyConsumptionItem] = []
    seen: set[str] = set()

    for match in re.finditer(month_regex, text, re.IGNORECASE):
        m_label = match.group(1).upper()
        year_short = match.group(2)[-2:]
        label = f"{m_label}/{year_short}"
        if label in seen:
            continue
        kwh = float(match.group(3).replace(",", "."))
        if 10.0 <= kwh <= 200000.0:
            seen.add(label)
            found.append(MonthlyConsumptionItem(month=label, kwh=round(kwh, 1), origin="lido"))
        if len(found) == 12:
            break

    if len(found) < 3:
        num_regex = r"\b(0[1-9]|1[0-2])/(20\d{2}|\d{2})\s*[:\-]?\s*(\d{2,5})\s*(?:kWh)?\b"
        for match in re.finditer(num_regex, text, re.IGNORECASE):
            m_idx = int(match.group(1)) - 1
            year_short = match.group(2)[-2:]
            label = f"{MONTH_LABELS_PT[m_idx]}/{year_short}"
            if label in seen:
                continue
            kwh = float(match.group(3))
            if 10.0 <= kwh <= 200000.0:
                seen.add(label)
                found.append(MonthlyConsumptionItem(month=label, kwh=round(kwh, 1), origin="lido"))
            if len(found) == 12:
                break

    return found[:12], bool(found)


def parse_structured_address(raw: str) -> StructuredAddress | None:
    """Separa endereço brasileiro em logradouro, número, complemento, bairro, cidade, UF e CEP."""
    text = (raw or "").strip(" ,;-")
    if len(text) < 6:
        return None

    postal_code = ""
    cep_match = re.search(r"(?:,?\s*CEP\s*[:\-]?\s*)?(\d{5})[-\.]?(\d{3})\b", text, re.IGNORECASE)
    if cep_match:
        postal_code = cep_match.group(1) + cep_match.group(2)
        text = (text[:cep_match.start()] + text[cep_match.end():]).strip(" ,;-")

    state = ""
    city = ""
    city_state_match = re.search(r"([A-Za-zÀ-Úà-ú][A-Za-zÀ-Úà-ú\s'\.]{1,60}?)\s*(?:[-/]|,)\s*([A-Za-z]{2})\s*$", text)
    if city_state_match and city_state_match.group(2).upper() in BR_STATES:
        city = city_state_match.group(1).strip(" ,;-")
        state = city_state_match.group(2).upper()
        text = text[:city_state_match.start()].strip(" ,;-")

    district = ""
    # Divide bairro (geralmente após " - " ou penúltima vírgula antes da cidade)
    if " - " in text:
        left, right = text.rsplit(" - ", 1)
        if "," in right and not district:
            # Ex.: "Rua X, 10 - Centro, Cidade" já teve cidade removida -> right = "Centro"
            possible_d, possible_c = right.rsplit(",", 1)
            if not city:
                district = possible_d.strip(" ,;-")
                city = possible_c.strip(" ,;-")
            else:
                district = right.strip(" ,;-")
        else:
            district = right.strip(" ,;-")
        text = left.strip(" ,;-")
    elif "," in text and city:
        parts = [p.strip(" ,;-") for p in text.split(",") if p.strip(" ,;-")]
        if len(parts) >= 3:
            district = parts[-1]
            text = ", ".join(parts[:-1])

    # Extrai cidade caso estivesse separada por vírgula após o bairro
    if "," in district and not city:
        d_part, c_part = district.rsplit(",", 1)
        district = d_part.strip(" ,;-")
        city = c_part.strip(" ,;-")

    street = text
    number = ""
    complement = ""
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if len(parts) >= 2:
        street = parts[0]
        num_candidate = parts[1]
        num_match = re.match(r"^(S/?N|\d+[A-Za-z]?)\b(.*)$", num_candidate, re.IGNORECASE)
        if num_match:
            number = num_match.group(1).upper()
            extra = num_match.group(2).strip(" ,;-")
            rest = ", ".join(parts[2:]).strip(" ,;-")
            complement = ", ".join(x for x in (extra, rest) if x)
        else:
            complement = ", ".join(parts[1:])
    else:
        inline_num = re.match(r"^(.+?)\s+(\d+[A-Za-z]?|S/?N)$", text, re.IGNORECASE)
        if inline_num:
            street = inline_num.group(1).strip(" ,;-")
            number = inline_num.group(2).upper()

    return StructuredAddress(
        street=street,
        number=number,
        complement=complement,
        district=district,
        city=city,
        state=state,
        postal_code=postal_code,
    )


def extract_text_from_scanned_pdf(raw_bytes: bytes, max_pages: int = 3) -> str:
    """Fallback OCR em PDF escaneado via PyMuPDF + Tesseract (sem inventar texto em páginas em branco)."""
    if pymupdf is None or pytesseract is None:
        return ""
    max_pixels = 25_000_000
    import math
    import time
    from itertools import islice
    deadline = time.monotonic() + 15
    texts: list[str] = []
    try:
        with pymupdf.open(stream=raw_bytes, filetype="pdf") as doc:
            for page in islice(doc, max_pages):
                width = math.ceil(page.rect.width * 200 / 72)
                height = math.ceil(page.rect.height * 200 / 72)
                if time.monotonic() >= deadline:
                    break
                if min(width, height) <= 0 or width * height > max_pixels:
                    continue
                pix = page.get_pixmap(dpi=200)
                if pix.width <= 0 or pix.height <= 0 or (pix.width * pix.height) > max_pixels:
                    continue
                with Image.open(io.BytesIO(pix.tobytes("png"))) as img:
                    if img.width <= 0 or img.height <= 0 or (img.width * img.height) > max_pixels:
                        continue
                    gray = ImageOps.autocontrast(ImageOps.grayscale(img))
                    if gray.width > 2400:
                        scale = 2400 / gray.width
                        gray = gray.resize((2400, max(1, int(gray.height * scale))))
                    chunk = ""
                    for language in ("por+eng", "eng"):
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            break
                        try:
                            chunk = pytesseract.image_to_string(gray, lang=language, timeout=remaining).strip()
                            break
                        except Exception:
                            continue
                    if chunk:
                        texts.append(chunk)
    except Exception:
        return ""
    return "\n".join(texts).strip()
