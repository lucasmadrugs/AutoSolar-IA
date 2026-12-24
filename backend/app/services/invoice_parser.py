"""Parsers determinísticos para extração estruturada de faturas brasileiras (recorte Energisa/BT)."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel

from app.schemas.sizing import MonthlyConsumptionItem

MONTH_LABELS_PT = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]
_MONTH_SET = set(MONTH_LABELS_PT)

BR_STATES = {
    "AC",
    "AL",
    "AP",
    "AM",
    "BA",
    "CE",
    "DF",
    "ES",
    "GO",
    "MA",
    "MT",
    "MS",
    "MG",
    "PA",
    "PB",
    "PR",
    "PE",
    "PI",
    "RJ",
    "RN",
    "RS",
    "RO",
    "RR",
    "SC",
    "SP",
    "SE",
    "TO",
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
    return value.translate(
        str.maketrans(
            "áàâãäéèêëíìîïóòôõöúùûüçÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇ", "aaaaaeeeeiiiiooooouuuucAAAAAEEEEIIIIOOOOOUUUUC"
        )
    )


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
    candidates = set()
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            raw = match.group(1).strip()
            # Ignora se parecer CPF (11) ou CNPJ (14) com pontuação típica
            if re.fullmatch(r"\d{3}\.\d{3}\.\d{3}-\d{2}", raw) or re.fullmatch(
                r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", raw
            ):
                continue
            digits = re.sub(r"\D", "", raw)
            if digits:
                valid, err = validate_uc_format(digits, utility_company)
                if valid and digits.strip("0"):
                    candidates.add(digits)
                    continue
                invalid = (digits, False, err or "UC inválida")
    if len(candidates) > 1:
        return "", False, "Há mais de uma UC válida. Confira a fatura."
    if candidates:
        return candidates.pop(), True, None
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
        for label, name in (
            ("INDUSTRIAL", "Industrial"),
            ("COMERCIAL", "Comercial"),
            ("RURAL", "Rural"),
            ("RESIDENCIAL", "Residencial"),
            ("SERVICO PUBLICO", "Serviço Público"),
            ("PODER PUBLICO", "Poder Público"),
        ):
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

    # A sigla sozinha não declara a classe.
    return "", subgroup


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
        r"(?:M[EÊ]S\s*(?:DE\s*)?REFER[EÊ]NCIA|REFER[EÊ]NCIA|COMPET[EÊ]NCIA|\bREF\.?(?:\s*:?\s*M[EÊ]S\s*/\s*ANO)?)\s*[:\-]?\s*"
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
        r"(?:TARIFA\s*(?:FINAL|COM\s*IMPOSTOS|APLICADA|MEDIA|M[EÉ]DIA)?|PRE[CÇ]O\s*UNIT[AÁ]RIO)\s*[:\-]?\s*(?:R\$\s*)?(\d[.,]\d{2,6})(?!\d)\s*(?:/?\s*kWh)?",
        r"R\$\s*(\d[.,]\d{2,6})(?!\d)\s*/\s*kWh",
        r"(\d[.,]\d{2,6})(?!\d)\s*R\$/kWh",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            val = float(match.group(1).replace(",", "."))
            if 0.35 <= val <= 2.50:
                return val, "lida"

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


def valid_document(value: str) -> bool:
    """CPF/CNPJ numérico completo. Máscaras e verificadores inválidos não são aplicáveis."""
    if not re.fullmatch(r"[0-9./ -]+", value):
        return False
    digits = [int(c) for c in value if c.isdigit()]
    if len(digits) not in (11, 14) or len(set(digits)) < 2:
        return False
    for n in (len(digits) - 2, len(digits) - 1):
        weights = range(n + 1, 1, -1) if n < 11 else [*range(n - 7, 1, -1), *range(9, 1, -1)]
        remainder = sum(x * y for x, y in zip(digits, weights)) % 11
        if digits[n] != (0 if remainder < 2 else 11 - remainder):
            return False
    return True


def conflicting_pair(consumer_class, subgroup):
    label = _strip_accents(consumer_class or "").upper()
    group = (subgroup or "").strip().upper()
    printed = re.match(r"^(B[1-4]|A[1-4]A?)\b", label)
    if printed and group and printed[1] != group:
        return True
    # Conferir as combinações que o próprio parser traduz para o grupo B.
    for term, expected in (("RESIDENCIAL", "B1"), ("RURAL", "B2"), ("COMERCIAL", "B3"), ("INDUSTRIAL", "B3")):
        if term in label and group.startswith("B"):
            return group != expected
    return False


def month_id(token):
    head, year = token.split("/")
    return int(year) * 12 + MONTH_LABELS_PT.index(head)


def month_label(index):
    year, month = divmod(index, 12)
    return f"{MONTH_LABELS_PT[month]}/{year % 100:02d}"


def detect_consumption_history_with_origins(text: str) -> tuple[list[MonthlyConsumptionItem], bool]:
    reference = detect_reference_month(text)
    anchor = month_id(reference) if reference else None
    inside = False
    found = {}
    conflicts = set()
    row = re.compile(
        r"^(JAN|FEV|MAR|ABR|MAI|JUN|JUL|AGO|SET|OUT|NOV|DEZ|0[1-9]|1[0-2])[./ -](?:20)?(\d{2})[ :–-]+(\d{1,3}(?:\.\d{3})+|\d{1,6})(,\d{1,2})?(?:\s*(KWH))?(?:\s+(\d{1,2}))?(?:\s{2,}.*)?$"
    )
    for line in _strip_accents(text).upper().splitlines():
        line = line.strip()
        if re.search(r"HISTORICO (?:DE )?CONSUMO|CONSUMO FATURADO.*KWH", line):
            inside = True
            continue
        if re.match(r"TRIBUTO|MEDIDOR|LEITURA|RESERVADO|ITENS|DADOS DE LEITURA|IMPOSTO", line):
            inside = False
        hit = row.fullmatch(line)
        if not hit or (not hit[5] and not inside):
            continue
        # Sem unidade, um único número pequeno pode ser a contagem de dias.
        if not hit[5] and not hit[6] and int(hit[3].replace(".", "")) <= 35:
            continue
        head = MONTH_LABELS_PT[int(hit[1]) - 1] if hit[1].isdigit() else hit[1]
        index = month_id(head + "/" + hit[2])
        kwh = float(hit[3].replace(".", "") + (hit[4] or "").replace(",", "."))
        if kwh > 200000 or (anchor is not None and not 0 <= anchor - index < 12):
            continue
        if index in found and found[index] != kwh:
            conflicts.add(index)
        found[index] = kwh
    if found and anchor is None:
        anchor = max(found)
    history = [
        MonthlyConsumptionItem(month=month_label(i), kwh=found[i], origin="lido")
        for i in sorted(found, reverse=True)
        if i not in conflicts and anchor - i < 12
    ]
    return history, bool(history)


def parse_structured_address(raw: str) -> StructuredAddress | None:
    """Separa endereço brasileiro em logradouro, número, complemento, bairro, cidade, UF e CEP."""
    text = (raw or "").strip(" ,;-")
    if len(text) < 6:
        return None

    postal_code = ""
    cep_match = re.search(r"(?:,?\s*CEP\s*[:\-]?\s*)?(\d{5})[-\.]?(\d{3})\b", text, re.IGNORECASE)
    if cep_match:
        postal_code = cep_match.group(1) + cep_match.group(2)
        text = (text[: cep_match.start()] + text[cep_match.end() :]).strip(" ,;-")

    state = ""
    city = ""
    city_state_match = re.search(
        r"([A-Za-zÀ-Úà-ú][A-Za-zÀ-Úà-ú\s'\.]{1,60}?)\s*(?:[-/]|,)\s*([A-Za-z]{2})\s*$", text
    )
    if city_state_match and city_state_match.group(2).upper() in BR_STATES:
        city = city_state_match.group(1).strip(" ,;-")
        state = city_state_match.group(2).upper()
        text = text[: city_state_match.start()].strip(" ,;-")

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
