from __future__ import annotations

import io
import logging
import time
from collections import Counter
import re
from app.services.utility_modules import energisa
from datetime import datetime

from app.services.invoice_pipeline import read
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.core.config import settings
from app.schemas.extraction import ExtractedInvoiceData, InvoiceField
from app.schemas.sizing import ConnectionType, MonthlyConsumptionItem, UtilityCompany
from app.services.concessionarias_rules import (
    CONCESSIONARIAS_CAD_RULES,
    get_concessionaria_rule,
)
from app.services.invoice_parser import (
    conflicting_pair,
    valid_document,
    month_id,
    month_label,
    detect_class_and_subgroup,
    detect_consumption_history_with_origins,
    detect_nominal_voltage,
    detect_reference_month,
    detect_tariff_with_type,
    detect_uc_number,
    parse_structured_address,
)

MONTH_LABELS_PT = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]

# Palavras-chave e CNPJs sincronizados de todas as concessionárias/permissionárias do Brasil
UTILITY_KEYWORDS: dict[str, list[str]] = {
    key: list(rule.keywords) for key, rule in CONCESSIONARIAS_CAD_RULES.items() if rule.keywords
}

# Ordena pares (keyword, utility_key) do mais específico (maior comprimento) para o mais genérico
_SORTED_UTILITY_MATCHERS: list[tuple[str, str]] = sorted(
    [(kw.lower(), key) for key, kws in UTILITY_KEYWORDS.items() for kw in kws],
    key=lambda pair: len(pair[0]),
    reverse=True,
)

# CNPJs conhecidos das concessionárias para evitar capturar o CNPJ da distribuidora como do cliente
UTILITY_CNPJ_PREFIXES: set[str] = {
    rule.cnpj_prefix for rule in CONCESSIONARIAS_CAD_RULES.values() if rule.cnpj_prefix
}

DEFAULT_UTILITY_TARIFFS: dict[str, float] = {
    key: rule.default_tariff_brl_kwh for key, rule in CONCESSIONARIAS_CAD_RULES.items()
}


def _detect_utility(text_lower: str) -> tuple[UtilityCompany | None, bool]:
    norm = text_lower.translate(str.maketrans("áàâãäéèêëíìîïóòôõöúùûüç", "aaaaaeeeeiiiiooooouuuuc"))
    if energisa.RETIRED.search(norm):
        return None, False
    for kw, utility in _SORTED_UTILITY_MATCHERS:
        if kw in norm:
            return utility, True
    return None, False


def _detect_connection_type(text: str) -> tuple[ConnectionType | None, bool]:
    normalized = "\n".join(
        line
        for line in text.upper().splitlines()
        if re.search(r"FORNECIMENTO|LIGA[CÇ][ÃA]O|FASES?\b|^\s*(?:MONO|BI|TRI)F[AÁ]SIC[OA]\b", line)
    )
    if re.search(r"TRIF[AÁ]SIC[OA]|\b3\s*FASES\b|\bTIPO\s*DE\s*LIGA[CÇ][AÃ]O\s*[:\-]?\s*TRI\b", normalized):
        return "Trifásico", True
    if re.search(r"BIF[AÁ]SIC[OA]|\b2\s*FASES\b|\bTIPO\s*DE\s*LIGA[CÇ][AÃ]O\s*[:\-]?\s*BI\b", normalized):
        return "Bifásico", True
    if re.search(r"MONOF[AÁ]SIC[OA]|\b1\s*FASE\b|\bTIPO\s*DE\s*LIGA[CÇ][AÃ]O\s*[:\-]?\s*MONO\b", normalized):
        return "Monofásico", True
    return None, False


def _detect_document(text: str) -> str:
    masked = re.search(r"(?:CPF(?:/CNPJ)?|CNPJ)\s*:?\s*([*Xx0-9.\-_/]{11,18})", text, re.I)
    if masked and re.search(r"[*Xx]", masked[1]):
        return masked[1]
    # Prioriza campos explicitamente rotulados
    labels = re.finditer(
        r"(?:CPF\s*/\s*CNPJ|CPF|CNPJ\s*(?:DO\s*CLIENTE|TITULAR)?)\s*[:\-]?\s*"
        r"(\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}|\d{3}\.?\d{3}\.?\d{3}-?\d{2})",
        text,
        re.IGNORECASE,
    )
    for labeled in labels:
        candidate = labeled.group(1)
        digits = re.sub(r"\D", "", candidate)
        if digits[:8] not in UTILITY_CNPJ_PREFIXES:
            return candidate

    return ""


def _detect_client_name(text: str) -> str:
    patterns = [
        r"(?:NOME\s*DO\s*CLIENTE|^\s*CLIENTE|TITULAR|CONSUMIDOR|RAZ[AÃ]O\s*SOCIAL)\s*[:\-]\s*([A-ZÀ-Úa-zà-ú0-9\s\.\-&]{4,90})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            value = match.group(1).strip()
            # Corta se houver outro rótulo na mesma linha
            value = re.split(r"[\r\n]+|\s{2,}|CPF|CNPJ|UC\b|INSTALA", value, maxsplit=1)[0].strip(" :-\t\r\n")
            if len(value) >= 4 and any(c.isalpha() for c in value):
                return value
    return ""


def _labeled_addresses(text: str) -> tuple[str, str]:
    def find(label):
        hit = re.search(rf"(?:{label})[ \t]*[:\-][ \t]*([^\r\n]{{5,300}})", text, re.I)
        return hit.group(1).strip() if hit else ""

    site = find(
        r"ENDERE[CÇ]O (?:DA INSTALA[CÇ][AÃ]O|DE CONSUMO|DA UC|DA UNIDADE CONSUMIDORA)|LOCAL DE CONSUMO"
    )
    mail = find(r"ENDERE[CÇ]O (?:DE ENTREGA|DE CORRESPOND[EÊ]NCIA|DE COBRAN[CÇ]A)")
    return site, mail


def _detect_address(text: str) -> str:
    site, mail = _labeled_addresses(text)
    if site:
        return site
    if mail or re.search(r"CORRESPOND[EÊ]NCIA|ENDERE[CÇ]O\s+DE\s+(?:ENTREGA|COBRAN[CÇ]A)", text, re.I):
        return ""
    patterns = [
        r"(?:ENDERE[CÇ]O\s*(?:DA\s*INSTALA[CÇ][AÃ]O|DE\s*CONSUMO)?|LOCAL\s*DE\s*CONSUMO|LOGRADOURO)\s*[:\-]\s*([^\n]{8,180})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            addr = match.group(1).strip(" :-")
            if len(addr) >= 8:
                return addr
    # Fallback buscando linha iniciada por Rua / Av / Rod / Alameda
    street = re.search(
        r"\b((?:RUA|AV\.?|AVENIDA|ALAMEDA|TRAVESSA|RODOVIA|ESTRADA)\s+[^\n]{8,140})",
        text,
        re.IGNORECASE,
    )
    if street:
        return street.group(1).strip()
    return ""


async def _try_optional_ai_enrichment(*args):
    raise RuntimeError("Faturas só podem ser lidas localmente")


async def extract_invoice_data(
    raw_bytes: bytes,
    filename: str,
    content_type: str,
    local_only: bool = True,
    tenant: str | None = None,
    before_ocr=None,
) -> tuple[ExtractedInvoiceData, str, str, int, list[str], str]:
    started = time.monotonic()
    reading = await read(raw_bytes, filename.rsplit(".", 1)[-1].lower(), tenant, before_ocr)
    texts = reading.texts or ["", ""]
    primary, alt = texts
    hybrid = reading.attempted
    data, status, _, score, warnings, _ = _parse(primary)
    other = _parse(alt)[0] if alt else None
    method = "ocr_hybrid" if hybrid else "pdf_text"
    data.codes = list(dict.fromkeys(reading.codes))
    data.peak_kib = reading.peak
    if not any(
        d
        and (
            d.utility_company
            or d.uc_number
            or d.reference_month
            and d.client_name
            or d.connection_type
            and d.consumer_class
        )
        for d in (data, other)
    ):
        data, status, _, score, warnings, _ = _parse("")
        data.codes = list(
            dict.fromkeys(reading.codes + (["unrecognized_document"] if primary or alt else []))
        )
        data.peak_kib = reading.peak
        other = None
        method = "manual_fallback"
    elif hybrid:
        data.manual_reading_required = False
        status = "partial"
    _assess(data, other, method, reading)
    if any(data.fields[k].state == "revisar" for k in ("consumer_class", "subgroup")):
        for key in ("consumer_class", "subgroup"):
            if data.fields[key].state == "lido":
                data.fields[key].state = "revisar"
                data.fields[key].reason = "Confira classe e subgrupo juntos."
    if "ocr_disabled" in data.codes:
        warnings = [
            "Leitura manual necessária para os campos ausentes. A leitura de imagens está desativada."
        ]
    if method == "ocr_hybrid":
        warnings = ["Confira cada campo antes de usar. Meses estimados e tarifa padrão não foram lidos."]
        score = round(100 * sum(f.confidence or 0 for f in data.fields.values()) / len(data.fields))
    if status == "success" and any(f.state == "revisar" for f in data.fields.values()):
        status = "partial"
    logging.getLogger(__name__).info(
        "invoice format=%s pages=%d engine=%s rapidocr=3.10.1 ms=%d states=%s codes=%s",
        "pdf" if raw_bytes.startswith(b"%PDF-") else "image",
        reading.pages,
        sorted(set(reading.engines)),
        int((time.monotonic() - started) * 1000),
        dict(Counter(f.state for f in data.fields.values())),
        data.codes,
    )
    return data, status, method, score, warnings, ""


def _actual(data, key):
    if data is None:
        return None
    if key == "consumption_history":
        return {m.month: m.kwh for m in data.consumption_history if m.origin == "lido"} or None
    if key == "tariff_brl_kwh" and data.tariff_type != "lida":
        return None
    value = getattr(data, key)
    return None if value == "" else value


def _assess(data, other, method, reading):
    original = _parse("\n".join(reading.native))[0] if reading.native else None
    for key in (
        "utility_company",
        "uc_number",
        "client_name",
        "client_document",
        "installation_address",
        "mailing_address",
        "consumer_class",
        "subgroup",
        "connection_type",
        "nominal_voltage",
        "reference_month",
        "due_date",
        "consumption_history",
        "current_consumption_kwh",
        "tariff_brl_kwh",
    ):
        first, second = _actual(data, key), _actual(other, key)
        native = method == "pdf_text" or (first is not None and _actual(original, key) == first == second)
        engine = "PDF" if native or "pp" not in reading.engines else "PP-OCRv6 small"
        if not native and "native" in reading.engines and "pp" in reading.engines:
            engine = "PDF / PP-OCRv6 small"
        reason = ""
        if first is None and second is not None:
            engine = "Tesseract"
            setattr(data, key, getattr(other, key))
            for attr in {
                "uc_number": ["uc_valid", "uc_validation_error"],
                "installation_address": ["installation_address_structured"],
                "mailing_address": ["mailing_address_structured"],
                "connection_type": ["connection_type_is_default"],
                "consumption_history": ["average_consumption_kwh"],
                "tariff_brl_kwh": ["tariff_type"],
            }.get(key, []):
                setattr(data, attr, getattr(other, attr))
        if key == "uc_number" and data.uc_validation_error and not data.uc_number:
            data.fields[key] = InvoiceField(state="revisar", engine=engine, reason=data.uc_validation_error)
            continue
        if first is None and second is None:
            estimated = key in ("consumption_history", "tariff_brl_kwh")
            data.fields[key] = InvoiceField(
                state="estimado" if estimated else "nao_localizado",
                engine="cálculo" if estimated else "—",
                reason=(
                    "Só foi localizado o endereço de correspondência"
                    if key == "installation_address" and data.mailing_address
                    else "Prévia sem leitura direta"
                    if estimated
                    else "Sem valor identificável"
                ),
            )
            continue
        confidence = 0.9
        if native and "pdf_weak_text" in reading.codes and first != _actual(original, key):
            reason = "Texto incompleto no PDF. Confira o valor no original."
        if not native:
            if first is None or second is None:
                reason = "Apenas um motor identificou o campo"
            else:
                engine = "PDF / OCR" if "native" in reading.engines else "PP-OCRv6 small + Tesseract"
                if first != second:
                    reason = "Os motores discordam"
            confidence = 0.6 if reason else 0.85
            if reading.scores and first is not None:
                value = str(first).casefold()
                matches = [score for text, score in reading.scores if value in text.casefold()]
                if key in {"uc_number", "client_document"}:
                    digits = re.sub(r"\D", "", value)
                    if len(digits) >= 5:
                        matches.extend(
                            score for text, score in reading.scores if re.sub(r"\D", "", text) == digits
                        )
                if matches:
                    confidence = min(confidence, max(0, min(matches)))
                    if confidence < 0.75:
                        reason = reason or "Baixa confiança do reconhecimento"
        if key in ("consumer_class", "subgroup") and conflicting_pair(data.consumer_class, data.subgroup):
            reason = "Classe e subgrupo incompatíveis. Corrija os dois manualmente."
        if key == "uc_number" and other and other.uc_validation_error:
            reason = "UC inválida ou divergente na segunda leitura"
        if key == "client_document" and not re.search(r"[*Xx]", data.client_document):
            if not valid_document(data.client_document):
                reason = "Formato de documento inválido"
        if key == "uc_number" and not data.uc_valid:
            reason = "Formato de UC inválido"
        if key == "client_document" and re.search(r"[*Xx]", data.client_document):
            reason = "Documento mascarado, confira sem completar dígitos"
        if key == "consumption_history" and len(first or second) < 12:
            reason = reason or "Histórico parcial, confira os meses estimados"
        if (
            key in ("current_consumption_kwh", "consumption_history")
            and data.current_consumption_kwh is not None
        ):
            current = (_actual(data, "consumption_history") or {}).get(data.reference_month)
            if current is not None and current != data.current_consumption_kwh:
                reason = "Consumo diverge da competência"
        data.fields[key] = InvoiceField(
            alternative=second if first is not None and first != second else None,
            engine=engine,
            state="revisar" if reason else "lido",
            confidence=min(confidence, 0.6) if reason else confidence,
            reason=reason,
        )


def _parse(raw_text):
    method = "pdf_text"
    text_lower = raw_text.lower()
    warnings: list[str] = []
    score = 0

    # Concessionária
    utility, utility_found = _detect_utility(text_lower)
    if utility_found and utility:
        score += 18
    else:
        utility = ""
        warnings.append("Concessionária não identificada automaticamente — confirme no campo de pesquisa.")

    # UC (normalizada e validada por distribuidora)
    uc_number, uc_valid_raw, uc_err = detect_uc_number(raw_text, utility) if raw_text else ("", False, None)
    uc_valid: bool | None = None
    if uc_number:
        uc_valid = uc_valid_raw
        score += 6 if uc_valid else 2
        if uc_err:
            warnings.append(uc_err)
    elif uc_err:
        warnings.append(uc_err)
    elif raw_text:
        warnings.append("Número da UC não localizado — preencha manualmente.")

    # Classe, subgrupo, tensão nominal e referência (nunca presumir Residencial/B1/tensão)
    consumer_class, subgroup = detect_class_and_subgroup(raw_text) if raw_text else ("", "")
    if utility == "Neoenergia Elektro" or conflicting_pair(consumer_class, subgroup):
        consumer_class = re.sub(r"^[AB]\d[A]? — ", "", consumer_class)
        raw_text = re.sub(r"(?i)ENDERE[CÇ]O:\s*\n", "ENDERECO: ", raw_text)
    due_date = ""
    due = re.search(r"VENCIMENTO\s*:?\s*(\d{2}/\d{2}/\d{4})", raw_text, re.I)
    if due:
        try:
            datetime.strptime(due[1], "%d/%m/%Y")
            due_date = due[1]
        except ValueError:
            pass
    nominal_voltage = detect_nominal_voltage(raw_text) if raw_text else ""
    reference_month = detect_reference_month(raw_text) if raw_text else ""
    if consumer_class or subgroup:
        score += 4
    elif raw_text:
        warnings.append("Classe/subgrupo tarifário não localizado na fatura — informe manualmente.")
    if nominal_voltage:
        score += 4

    # Tipo de Ligação (nunca assumir Bifásico como fato lido)
    conn_type, conn_found = _detect_connection_type(raw_text)
    connection_type_is_default = not (conn_found and conn_type)
    if conn_found and conn_type:
        score += 12
    else:
        conn_type = None
        warnings.append(
            "Tipo de ligação não encontrado na fatura — confira Monofásico, Bifásico ou Trifásico."
        )

    # Nome do cliente
    client_name = _detect_client_name(raw_text)
    if client_name:
        score += 14
    else:
        warnings.append("Nome do cliente não localizado — preencha manualmente.")

    # CPF/CNPJ
    client_document = _detect_document(raw_text)
    if client_document:
        score += 12
    else:
        warnings.append("CPF/CNPJ do titular não localizado — informe para o memorial técnico.")

    # Endereços (instalação e correspondência separados e estruturados)
    site_labeled, mailing_address = _labeled_addresses(raw_text)
    installation_address = site_labeled or _detect_address(raw_text)
    installation_address = " ".join(installation_address.split())
    installation_structured = parse_structured_address(installation_address) if installation_address else None
    mailing_structured = parse_structured_address(mailing_address) if mailing_address else None
    if mailing_address and mailing_address.casefold() != installation_address.casefold():
        warnings.append("Correspondência diferente da instalação. Confira os dois endereços.")
    if installation_address:
        score += 12
    else:
        warnings.append("Endereço da instalação não identificado — revise o campo de endereço.")

    # Tarifa com tipo explícito (lida | calculada | padrao)
    tariff, tariff_type = detect_tariff_with_type(raw_text) if raw_text else (None, "padrao")
    if tariff is not None and tariff_type in ("lida", "calculada"):
        score += 8 if tariff_type == "lida" else 4
        if tariff_type == "calculada":
            warnings.append(f"Tarifa calculada por total/kWh (R$ {tariff:.3f}/kWh) — confirme na fatura.")
    else:
        tariff_type = "padrao"
        tariff = DEFAULT_UTILITY_TARIFFS.get(utility, get_concessionaria_rule(utility).default_tariff_brl_kwh)
        warnings.append(
            f"Tarifa padrão estimada em R$ {tariff:.2f}/kWh — não usar como dado lido sem conferência."
        )

    # Histórico de 12 meses com origem por mês
    read_history, history_found = (
        detect_consumption_history_with_origins(raw_text) if raw_text else ([], False)
    )
    # Não usar o relógio para construir um histórico que parece pertencer à fatura.
    anchor = reference_month or (read_history[0].month if read_history else "")
    by_month = {m.month: m for m in read_history}
    avg_val = round(sum(m.kwh for m in read_history) / len(read_history), 1) if read_history else 450.0
    history = []
    for offset in range(12):
        label = month_label(month_id(anchor) - offset) if anchor else f"Mês {offset + 1}"
        history.append(
            by_month.get(label) or MonthlyConsumptionItem(month=label, kwh=avg_val, origin="estimado")
        )
    if history_found:
        score += 10
    if len(read_history) < 12:
        warnings.append(f"Histórico parcial ({len(read_history)}/12 meses lidos). Os demais são estimativas.")
    if not reference_month and read_history:
        warnings.append("Competência ausente. Confira o período a partir do mês mais recente encontrado.")

    read_vals = [item.kwh for item in history if item.origin == "lido" and item.kwh > 0]
    valid_vals = read_vals or [item.kwh for item in history if item.kwh > 0]
    avg_consumption = round(sum(valid_vals) / len(valid_vals), 1) if valid_vals else 0.0

    manual_reading_required = not bool(raw_text)
    if manual_reading_required:
        status = "fallback"
        method = "manual_fallback"
        score = min(score, 25)
        warnings.insert(
            0,
            "Leitura manual necessária: não foi possível extrair texto legível do arquivo (PDF escaneado sem texto/imagem ilegível). "
            "Nenhum campo foi inventado — os anexos foram preservados.",
        )
    elif score >= 75:
        status = "success"
    else:
        status = "partial"

    current = next((m.kwh for m in read_history if m.month == reference_month), None)
    explicit = re.search(r"CONSUMO (?:FATURADO|DO M[EÊ]S|ATIVO)\s*:?\s*(\d{1,6})\s*kWh", raw_text, re.I)
    if explicit and int(explicit[1]) <= 200000:
        current = int(explicit[1])
    extracted = ExtractedInvoiceData(
        current_consumption_kwh=current,
        due_date=due_date,
        client_name=client_name,
        client_document=client_document,
        uc_number=uc_number,
        uc_valid=uc_valid,
        uc_validation_error=uc_err,
        consumer_class=consumer_class,
        subgroup=subgroup,
        nominal_voltage=nominal_voltage,
        reference_month=reference_month,
        installation_address=installation_address,
        mailing_address=mailing_address,
        installation_address_structured=installation_structured,
        mailing_address_structured=mailing_structured,
        utility_company=utility,
        connection_type=conn_type,
        connection_type_is_default=connection_type_is_default,
        tariff_brl_kwh=tariff,
        tariff_type=tariff_type,
        consumption_history=history,
        average_consumption_kwh=avg_consumption,
        manual_reading_required=manual_reading_required,
        extractor_version="invoice_parser_v2",
    )

    preview = ""
    return extracted, status, method, min(score, 100), warnings, preview


def generate_sample_invoice_pdf(profile: str = "cpfl_residencial") -> tuple[bytes, str]:
    """
    Gera um PDF real e legível de fatura de energia brasileira para testes
    e demonstração do pipeline de extração OCR/PDF.
    """
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    mailing_line: str | None = None
    ref_line: str | None = None
    voltage_line: str | None = None
    class_line = "CLASSE: B1 RESIDENCIAL / COMERCIAL BAIXA TENSAO"
    subgroup_line: str | None = None
    uc_line = "UNIDADE CONSUMIDORA (UC): 4008912745"

    if profile == "energisa_ess_bifasico":
        utility_header = "ENERGISA SUL-SUDESTE — CONTA DE ENERGIA ELETRICA"
        client_name = "MARIANA OLIVEIRA SANTOS"
        client_doc = "390.533.447-05"
        address = "Av. Washington Luiz, 1234 - Centro, Presidente Prudente - SP, CEP 19010-090"
        mailing_line = "ENDERECO DE CORRESPONDENCIA: Rua XV de Novembro, 420 - Vila Euclides, Presidente Prudente - SP, CEP 19015-000"
        connection = "BIFASICO (127/220V)"
        voltage_line = "TENSAO NOMINAL: 127/220 V"
        class_line = "CLASSE: B1 RESIDENCIAL"
        subgroup_line = "SUBGRUPO: B1"
        ref_line = "MES DE REFERENCIA: 12/2026"
        uc_line = "UNIDADE CONSUMIDORA (UC): 102938475"
        tariff = "0,94"
        filename = "fatura_energisa_ess_exemplo.pdf"
        history = [
            ("JAN/26", 510),
            ("FEV/26", 540),
            ("MAR/26", 495),
            ("ABR/26", 460),
            ("MAI/26", 420),
            ("JUN/26", 390),
            ("JUL/26", 405),
            ("AGO/26", 445),
            ("SET/26", 480),
            ("OUT/26", 525),
            ("NOV/26", 550),
            ("DEZ/26", 585),
        ]
    elif profile == "cemig_comercial":
        utility_header = "CEMIG DISTRIBUICAO S.A. — FATURA DE ENERGIA ELETRICA"
        client_name = "PADARIA E CONFEITARIA BELA VISTA LTDA"
        client_doc = "27.481.920/0001-64"
        address = "Av. Afonso Pena, 1480 - Centro, Belo Horizonte - MG, CEP 30130-003"
        connection = "TRIFASICO (220/127V)"
        tariff = "0,98"
        filename = "fatura_cemig_comercial_exemplo.pdf"
        history = [
            ("JAN/26", 1480),
            ("FEV/26", 1520),
            ("MAR/26", 1410),
            ("ABR/26", 1360),
            ("MAI/26", 1290),
            ("JUN/26", 1240),
            ("JUL/26", 1260),
            ("AGO/26", 1330),
            ("SET/26", 1420),
            ("OUT/26", 1490),
            ("NOV/26", 1540),
            ("DEZ/26", 1610),
        ]
    else:
        utility_header = "CPFL PAULISTA — CONTA DE ENERGIA ELETRICA"
        client_name = "CARLOS EDUARDO MENDES FERREIRA"
        client_doc = "384.912.658-42"
        address = "Rua Barao de Jaguara, 845 - Cambui, Campinas - SP, CEP 13015-001"
        connection = "BIFASICO (220/127V)"
        tariff = "0,92"
        filename = "fatura_cpfl_exemplo.pdf"
        history = [
            ("JAN/26", 690),
            ("FEV/26", 720),
            ("MAR/26", 660),
            ("ABR/26", 610),
            ("MAI/26", 545),
            ("JUN/26", 510),
            ("JUL/26", 525),
            ("AGO/26", 560),
            ("SET/26", 605),
            ("OUT/26", 655),
            ("NOV/26", 685),
            ("DEZ/26", 735),
        ]

    pdf.setTitle(utility_header)
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(45, height - 55, utility_header)

    pdf.setFont("Helvetica", 10)
    pdf.drawString(
        45, height - 78, "DOCUMENTO AUXILIAR DA NOTA FISCAL DE ENERGIA ELETRICA (MODELO DEMONSTRATIVO)"
    )
    pdf.line(45, height - 88, width - 45, height - 88)

    y = height - 115
    lines = [
        f"NOME DO CLIENTE: {client_name}",
        f"CPF/CNPJ: {client_doc}",
        f"ENDERECO DA INSTALACAO: {address}",
    ]
    if mailing_line:
        lines.append(mailing_line)
    lines.append(f"TIPO DE LIGACAO: {connection}")
    if voltage_line:
        lines.append(voltage_line)
    lines.append(class_line)
    if subgroup_line:
        lines.append(subgroup_line)
    if ref_line:
        lines.append(ref_line)
    lines.extend(
        [
            f"TARIFA APLICADA: R$ {tariff}/kWh",
            uc_line,
        ]
    )
    for line in lines:
        pdf.drawString(45, y, line)
        y -= 20

    y -= 15
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(45, y, "HISTORICO DE CONSUMO (ULTIMOS 12 MESES)")
    y -= 22

    pdf.setFont("Helvetica", 10)
    for month_label, kwh in history:
        pdf.drawString(55, y, f"{month_label}   {kwh} kWh")
        y -= 18

    pdf.showPage()
    pdf.save()
    return buffer.getvalue(), filename


async def extract_saved_invoice(db, ctx, saved, *, keep=True):
    """Reserva somente no ramo de OCR. Não deixa uploads sem vínculo em caso de erro."""
    import time
    from app.services.quota_service import enforce_operation_quota, record_usage_event
    from app.services.storage_service import delete_private_file

    db.commit()  # libera a reserva física antes da tentativa em transação própria
    attempts = []
    started = time.monotonic()
    completed = False
    status = "refunded"

    def reserve():
        from fastapi import HTTPException

        try:
            attempts.append(
                enforce_operation_quota(
                    db,
                    integrador_id=ctx.integrador_id,
                    usuario_id=ctx.usuario_id,
                    plano=ctx.plano,
                    operation="ocr",
                )
            )
        except HTTPException as exc:
            if exc.headers and exc.headers.get("X-Invoice-Error") == "ai_budget_exceeded":
                raise
            if exc.status_code == 429:
                exc.headers = {**(exc.headers or {}), "X-Invoice-Error": "ocr_quota"}
                exc.detail = "Limite de leitura de imagens atingido. Preencha os dados manualmente."
            raise

    try:
        result = await extract_invoice_data(
            raw_bytes=saved["raw_bytes"],
            filename=saved["original_filename"],
            content_type=saved["content_type"],
            local_only=True,
            tenant=ctx.integrador_id,
            before_ocr=reserve,
        )
        completed = True
        if result[2] == "ocr_hybrid" and set(result[0].codes) <= {
            "pdf_weak_text",
            "pdf_no_text",
            "ocr_pages",
        }:
            status = "ok"
        return result
    finally:
        for attempt in attempts:
            record_usage_event(
                db,
                attempt_id=attempt,
                integrador_id=ctx.integrador_id,
                usuario_id=ctx.usuario_id,
                operation="ocr",
                event_status=status,
                bytes_processed=saved["file_size"],
                duration_ms=int((time.monotonic() - started) * 1000),
            )
        if not completed or not keep:
            delete_private_file(saved["storage_key"], missing_ok=True)
