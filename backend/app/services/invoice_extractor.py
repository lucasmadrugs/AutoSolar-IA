from __future__ import annotations

import io
import json
import re
from app.services.utility_modules import energisa
from datetime import datetime
from typing import Any

import httpx
from PIL import Image, ImageOps
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.core.config import settings
from app.schemas.extraction import ExtractedInvoiceData
from app.schemas.sizing import ConnectionType, MonthlyConsumptionItem, UtilityCompany
from app.services.concessionarias_rules import (
    CONCESSIONARIAS_CAD_RULES,
    get_concessionaria_rule,
    resolve_utility_key,
)
from app.services.invoice_parser import (
    detect_class_and_subgroup,
    detect_consumption_history_with_origins,
    detect_nominal_voltage,
    detect_reference_month,
    detect_tariff_with_type,
    detect_uc_number,
    extract_text_from_scanned_pdf,
    parse_structured_address,
)

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None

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


def build_default_12_months(
    default_kwh: float = 0.0,
    origin: str = "estimado",
) -> list[MonthlyConsumptionItem]:
    """Gera a sequência dos últimos 12 meses no formato MMM/AA marcando a origem."""
    now = datetime.now()
    year = now.year
    month = now.month
    months: list[MonthlyConsumptionItem] = []
    for offset in range(12, 0, -1):
        m = month - offset
        y = year
        while m <= 0:
            m += 12
            y -= 1
        label = f"{MONTH_LABELS_PT[m - 1]}/{str(y)[-2:]}"
        months.append(MonthlyConsumptionItem(month=label, kwh=default_kwh, origin=origin))  # type: ignore[arg-type]
    return months


MAX_OCR_PDF_PAGES = 15
MAX_OCR_IMAGE_PIXELS = 25_000_000
MAX_OCR_TIMEOUT_SECONDS = 15


def _extract_text_from_pdf(raw_bytes: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages_text = [page.extract_text() or "" for page in reader.pages[:MAX_OCR_PDF_PAGES]]
        return "\n".join(pages_text).strip()
    except Exception:
        return ""


def _extract_text_from_image(raw_bytes: bytes) -> str:
    if pytesseract is None:
        return ""
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.width <= 0 or img.height <= 0 or (img.width * img.height) > MAX_OCR_IMAGE_PIXELS:
                return ""
            gray = ImageOps.grayscale(img)
            gray = ImageOps.autocontrast(gray)
            if gray.width < 1400:
                scale = min(1400 / max(gray.width, 1), 3.0)
                gray = gray.resize((int(gray.width * scale), int(gray.height * scale)))
            elif gray.width > 2400:
                scale = 2400 / gray.width
                gray = gray.resize((2400, max(1, int(gray.height * scale))))
            try:
                return pytesseract.image_to_string(
                    gray, lang="por+eng", timeout=MAX_OCR_TIMEOUT_SECONDS
                ).strip()
            except Exception:
                return pytesseract.image_to_string(
                    gray, lang="eng", timeout=MAX_OCR_TIMEOUT_SECONDS
                ).strip()
    except Exception:
        return ""


def _detect_utility(text_lower: str) -> tuple[UtilityCompany | None, bool]:
    norm = text_lower.translate(
        str.maketrans("áàâãäéèêëíìîïóòôõöúùûüç", "aaaaaeeeeiiiiooooouuuuc")
    )
    if energisa.RETIRED.search(norm):
        return None, False
    for kw, utility in _SORTED_UTILITY_MATCHERS:
        if kw in norm:
            return utility, True
    return None, False


def _detect_connection_type(text: str) -> tuple[ConnectionType | None, bool]:
    normalized = text.upper()
    if re.search(r"TRIF[AÁ]SIC[OA]|\b3\s*FASES\b|\bTIPO\s*DE\s*LIGA[CÇ][AÃ]O\s*[:\-]?\s*TRI\b", normalized):
        return "Trifásico", True
    if re.search(r"BIF[AÁ]SIC[OA]|\b2\s*FASES\b|\bTIPO\s*DE\s*LIGA[CÇ][AÃ]O\s*[:\-]?\s*BI\b", normalized):
        return "Bifásico", True
    if re.search(r"MONOF[AÁ]SIC[OA]|\b1\s*FASE\b|\bTIPO\s*DE\s*LIGA[CÇ][AÃ]O\s*[:\-]?\s*MONO\b", normalized):
        return "Monofásico", True
    return None, False


def _detect_document(text: str) -> str:
    # Prioriza campos explicitamente rotulados
    labeled = re.search(
        r"(?:CPF\s*/\s*CNPJ|CPF|CNPJ\s*(?:DO\s*CLIENTE|TITULAR)?)\s*[:\-]?\s*"
        r"(\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}|\d{3}\.?\d{3}\.?\d{3}-?\d{2})",
        text,
        re.IGNORECASE,
    )
    if labeled:
        candidate = labeled.group(1)
        digits = re.sub(r"\D", "", candidate)
        if digits[:8] not in UTILITY_CNPJ_PREFIXES:
            return candidate

    # Busca CPF ou CNPJ não pertencente à distribuidora
    for pattern in [
        r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b",
        r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b",
    ]:
        for match in re.finditer(pattern, text):
            candidate = match.group(0)
            digits = re.sub(r"\D", "", candidate)
            if digits[:8] not in UTILITY_CNPJ_PREFIXES:
                return candidate
    return ""


def _detect_client_name(text: str) -> str:
    patterns = [
        r"(?:NOME\s*DO\s*CLIENTE|CLIENTE|TITULAR|CONSUMIDOR|RAZ[AÃ]O\s*SOCIAL)\s*[:\-]\s*([A-ZÀ-Úa-zà-ú0-9\s\.\-&]{4,90})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            # Corta se houver outro rótulo na mesma linha
            value = re.split(r"[\r\n]+|\s{2,}|CPF|CNPJ|UC\b|INSTALA", value, maxsplit=1)[0].strip(" :-\t\r\n")
            if len(value) >= 4:
                return value
    return ""


def _labeled_addresses(text: str) -> tuple[str, str]:
    def find(label):
        hit = re.search(rf"(?:{label})[ \t]*[:\-][ \t]*([^\r\n]{{5,300}})", text, re.I)
        return hit.group(1).strip() if hit else ""

    site = find(r"ENDERE[CÇ]O (?:DA INSTALA[CÇ][AÃ]O|DE CONSUMO|DA UC|DA UNIDADE CONSUMIDORA)|LOCAL DE CONSUMO")
    mail = find(r"ENDERE[CÇ]O (?:DE ENTREGA|DE CORRESPOND[EÊ]NCIA|DE COBRAN[CÇ]A)")
    return site, mail


def _detect_address(text: str) -> str:
    site, mail = _labeled_addresses(text)
    if site:
        return site
    if mail:
        return mail
    patterns = [
        r"(?:ENDERE[CÇ]O\s*(?:DA\s*INSTALA[CÇ][AÃ]O|DE\s*ENTREGA|DE\s*CONSUMO)?|LOCAL\s*DE\s*CONSUMO|LOGRADOURO)\s*[:\-]\s*([^\n]{8,180})",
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


def _detect_tariff(text: str) -> tuple[float | None, bool]:
    # Padrões explícitos de tarifa (R$/kWh)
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
                return round(val, 3), True
    return None, False


def _detect_consumption_history(text: str) -> list[MonthlyConsumptionItem]:
    """Extrai pares MÊS/ANO + consumo (kWh) típicos de faturas brasileiras."""
    month_regex = r"(JAN|FEV|MAR|ABR|MAI|JUN|JUL|AGO|SET|OUT|NOV|DEZ)[/\-\s](\d{2,4})\s*[:\-]?\s*(\d{2,5}(?:[.,]\d{1,2})?)\s*(?:kWh)?"
    found: list[MonthlyConsumptionItem] = []
    seen: set[str] = set()

    for match in re.finditer(month_regex, text, re.IGNORECASE):
        m_label = match.group(1).upper()
        year_raw = match.group(2)
        year_short = year_raw[-2:]
        label = f"{m_label}/{year_short}"
        if label in seen:
            continue
        kwh = float(match.group(3).replace(",", "."))
        if 10.0 <= kwh <= 200000.0:
            seen.add(label)
            found.append(MonthlyConsumptionItem(month=label, kwh=round(kwh, 1)))
        if len(found) == 12:
            break

    # Tenta padrão numérico MM/AAAA  kWh caso o formato textual não tenha sido encontrado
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
                found.append(MonthlyConsumptionItem(month=label, kwh=round(kwh, 1)))
            if len(found) == 12:
                break

    if not found:
        return []

    # Se extraiu parcialmente (< 12 meses), completa mantendo os valores lidos e preenchendo os restantes com a média
    if len(found) < 12:
        avg_val = round(sum(item.kwh for item in found) / len(found), 1)
        defaults = build_default_12_months(default_kwh=avg_val)
        existing_map = {item.month: item.kwh for item in found}
        merged: list[MonthlyConsumptionItem] = []
        for slot in defaults:
            if slot.month in existing_map:
                merged.append(MonthlyConsumptionItem(month=slot.month, kwh=existing_map[slot.month]))
            else:
                merged.append(slot)
        # Se labels não coincidiram com os últimos 12 meses atuais, prioriza os extraídos + completa até 12
        matched_count = sum(1 for slot in defaults if slot.month in existing_map)
        if matched_count >= len(found) // 2:
            return merged
        padded = list(found)
        for slot in defaults:
            if len(padded) >= 12:
                break
            if slot.month not in existing_map:
                padded.append(MonthlyConsumptionItem(month=slot.month, kwh=avg_val))
        return padded[:12]

    return found[:12]


async def _try_optional_ai_enrichment(raw_text: str) -> dict[str, Any] | None:
    """Enriquecimento opcional via OpenAI quando OPENAI_API_KEY está configurada."""
    if not settings.openai_api_key or len(raw_text.strip()) < 30:
        return None
    prompt = (
        "Extraia os campos desta fatura de energia elétrica brasileira e responda SOMENTE em JSON válido "
        "com as chaves: client_name, client_document, installation_address, utility_company "
        "(nome exato da distribuidora ou sigla canônica, vazio se ausente ou ambígua), "
        "connection_type (um de: Monofásico, Bifásico, Trifásico), tariff_brl_kwh (float), "
        "consumption_history (lista de até 12 itens {month: 'MMM/AA', kwh: float}).\n\n"
        f"TEXTO DA FATURA:\n{raw_text[:5000]}"
    )
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.0,
                },
            )
            if resp.status_code == 200:
                content = resp.json()["choices"][0]["message"]["content"]
                return json.loads(content)
    except Exception:
        return None
    return None


import anyio
from app.core.resource_guards import guarded_operation


def _run_guarded_extraction(fn, raw_bytes: bytes, tenant: str | None) -> str:
    with guarded_operation("ocr", tenant=tenant):
        return fn(raw_bytes)


async def extract_invoice_data(
    raw_bytes: bytes,
    filename: str,
    content_type: str,
    local_only: bool = True,
    tenant: str | None = None,
    before_ocr=None,
) -> tuple[ExtractedInvoiceData, str, str, int, list[str], str]:
    """
    Executa extração inteligente de fatura (PDF nativo / OCR em PDF escaneado ou imagem / IA opcional)
    marcando origem e sem mascarar estimativas como dados lidos.
    """
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    method = "manual_fallback"
    raw_text = ""

    if ext == "pdf" or "pdf" in content_type.lower():
        raw_text = await anyio.to_thread.run_sync(_run_guarded_extraction, _extract_text_from_pdf, raw_bytes, tenant)
        if raw_text:
            method = "pdf_text"
        else:
            if before_ocr:
                before_ocr()
            raw_text = await anyio.to_thread.run_sync(
                _run_guarded_extraction, extract_text_from_scanned_pdf, raw_bytes, tenant
            )
            if raw_text:
                method = "ocr_tesseract"
    elif ext in {"jpg", "jpeg", "png"} or "image" in content_type.lower():
        if before_ocr:
            before_ocr()
        raw_text = await anyio.to_thread.run_sync(_run_guarded_extraction, _extract_text_from_image, raw_bytes, tenant)
        if raw_text:
            method = "ocr_tesseract"

    ai_payload = None if local_only else await _try_optional_ai_enrichment(raw_text)
    if ai_payload:
        method = "ai_vision"

    text_lower = raw_text.lower()
    warnings: list[str] = []
    score = 0

    # Concessionária
    utility, utility_found = _detect_utility(text_lower)
    if not utility and not energisa.RETIRED.search(text_lower) and ai_payload and ai_payload.get("utility_company"):
        utility = resolve_utility_key(str(ai_payload["utility_company"]))
        utility_found = bool(utility)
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
    elif raw_text:
        warnings.append("Número da UC não localizado — preencha manualmente.")

    # Classe, subgrupo, tensão nominal e referência (nunca presumir Residencial/B1/tensão)
    consumer_class, subgroup = detect_class_and_subgroup(raw_text) if raw_text else ("", "")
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
    if not conn_type and ai_payload and ai_payload.get("connection_type") in ("Monofásico", "Bifásico", "Trifásico"):
        conn_type = ai_payload["connection_type"]
        conn_found = True
    connection_type_is_default = not (conn_found and conn_type)
    if conn_found and conn_type:
        score += 12
    else:
        conn_type = None
        warnings.append("Tipo de ligação não encontrado na fatura — confira Monofásico, Bifásico ou Trifásico.")

    # Nome do cliente
    client_name = _detect_client_name(raw_text) or (ai_payload or {}).get("client_name", "")
    if client_name:
        score += 14
    else:
        warnings.append("Nome do cliente não localizado — preencha manualmente.")

    # CPF/CNPJ
    client_document = _detect_document(raw_text) or (ai_payload or {}).get("client_document", "")
    if client_document:
        score += 12
    else:
        warnings.append("CPF/CNPJ do titular não localizado — informe para o memorial técnico.")

    # Endereços (instalação e correspondência separados e estruturados)
    site_labeled, mailing_address = _labeled_addresses(raw_text)
    installation_address = site_labeled or _detect_address(raw_text) or (ai_payload or {}).get("installation_address", "")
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
    if tariff is None and ai_payload and isinstance(ai_payload.get("tariff_brl_kwh"), (int, float)):
        val = float(ai_payload["tariff_brl_kwh"])
        if 0.35 <= val <= 2.50:
            tariff = round(val, 3)
            tariff_type = "lida"
    if tariff is not None and tariff_type in ("lida", "calculada"):
        score += 8 if tariff_type == "lida" else 4
        if tariff_type == "calculada":
            warnings.append(f"Tarifa calculada por total/kWh (R$ {tariff:.3f}/kWh) — confirme na fatura.")
    else:
        tariff_type = "padrao"
        tariff = DEFAULT_UTILITY_TARIFFS.get(utility, get_concessionaria_rule(utility).default_tariff_brl_kwh)
        warnings.append(f"Tarifa padrão estimada em R$ {tariff:.2f}/kWh — não usar como dado lido sem conferência.")

    # Histórico de 12 meses com origem por mês
    read_history, history_found = detect_consumption_history_with_origins(raw_text) if raw_text else ([], False)
    if not read_history and ai_payload and isinstance(ai_payload.get("consumption_history"), list):
        try:
            read_history = [
                MonthlyConsumptionItem(month=str(item["month"]), kwh=float(item["kwh"]), origin="lido")
                for item in ai_payload["consumption_history"][:12]
            ]
            history_found = bool(read_history)
        except Exception:
            read_history = []
            history_found = False

    if history_found and read_history:
        score += 10
        if len(read_history) < 12:
            avg_val = round(sum(item.kwh for item in read_history) / len(read_history), 1)
            defaults = build_default_12_months(default_kwh=avg_val, origin="estimado")
            existing_map = {item.month: item for item in read_history}
            matched_count = sum(1 for slot in defaults if slot.month in existing_map)
            if matched_count >= len(read_history) // 2:
                history = [existing_map[slot.month] if slot.month in existing_map else slot for slot in defaults]
            else:
                padded = list(read_history)
                for slot in defaults:
                    if len(padded) >= 12:
                        break
                    if slot.month not in existing_map:
                        padded.append(slot)
                history = padded[:12]
            warnings.append(
                f"Histórico parcial ({len(read_history)}/12 meses lidos); meses restantes marcados como estimados."
            )
        else:
            history = read_history[:12]
    else:
        history = build_default_12_months(default_kwh=450.0, origin="estimado")
        warnings.append(
            "Histórico de 12 meses preenchido com estimativa inicial (450 kWh/mês) apenas para prévia — não é dado lido."
        )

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

    extracted = ExtractedInvoiceData(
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

    preview = raw_text[:600] if raw_text else ""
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
    pdf.drawString(45, height - 78, "DOCUMENTO AUXILIAR DA NOTA FISCAL DE ENERGIA ELETRICA (MODELO DEMONSTRATIVO)")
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
    lines.extend([
        f"TARIFA APLICADA: R$ {tariff}/kWh",
        uc_line,
    ])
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
    attempt = None
    started = time.monotonic()
    completed = False
    status = "failed"

    def reserve():
        nonlocal attempt
        attempt = enforce_operation_quota(
            db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano, operation="ocr"
        )

    try:
        result = await extract_invoice_data(
            raw_bytes=saved["raw_bytes"], filename=saved["original_filename"],
            content_type=saved["content_type"], local_only=True, tenant=ctx.integrador_id, before_ocr=reserve,
        )
        completed = True
        if result[2] == "ocr_tesseract":
            status = "ok"
        return result
    finally:
        if not completed or not keep:
            delete_private_file(saved["storage_key"], missing_ok=True)
        if attempt:
            record_usage_event(db, attempt_id=attempt, integrador_id=ctx.integrador_id,
                               usuario_id=ctx.usuario_id, operation="ocr", event_status=status,
                               bytes_processed=saved["file_size"], duration_ms=int((time.monotonic()-started)*1000))
