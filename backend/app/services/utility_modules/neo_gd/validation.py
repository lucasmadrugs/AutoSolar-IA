"""Regras de escopo e pendências. A falta de prova impede o protocolo, mas admite estudo."""
import re
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation

from .profiles import (
    CATEGORIES,
    ELEKTRO,
    METER_BREAKER_EVIDENCE,
    OPTIONAL,
    ORDER_CHANNELS,
    ORDER_DISPOSITIONS,
    REVIEW,
    SCOPE_AND_TECH,
    SPECIAL,
)

GROUP = "neoenergia/dis-nor-031-rev02"
VALID_ORDER_DISPOSITIONS = frozenset(val for val, _ in ORDER_DISPOSITIONS)
VALID_ORDER_CHANNELS = frozenset(ORDER_CHANNELS)

_MODALITY_LABELS_PT = {
    "existing_generation": "geração existente no local",
    "emuc": "empreendimento com múltiplas unidades consumidoras (EMUC)",
    "multiple_units": "múltiplas unidades consumidoras",
    "coupling_transformer": "transformador de acoplamento",
    "indirect_metering": "medição indireta (TC/TP)",
    "scrpi": "limitação/controle de injeção (zero-grid/SCRPI)",
    "off_grid": "sistema isolado (off-grid)",
    "power_reduction": "redução de potência",
}


def state_for(project):
    return (getattr(project, "homologation_config", None) or {}).get("guided_flow", {})


def fields(project):
    raw = state_for(project).get("module_fields", {})
    if not isinstance(raw, dict):
        return {}
    scoped = raw.get(GROUP)
    if isinstance(scoped, dict):
        return scoped
    # Compatibilidade somente com chaves neo_* planas legadas; nunca expor rascunho de outra distribuidora.
    return {k: v for k, v in raw.items() if not isinstance(v, dict) and str(k).startswith("neo_")}


def meter_breaker_evidence_errors(values: dict) -> list[str]:
    """Valida evidência escrita estruturada da ordem medidor × disjuntor geral."""
    errors: list[str] = []
    if values.get("neo_ordem_disposicao") not in VALID_ORDER_DISPOSITIONS:
        errors.append("Selecionar a disposição confirmada (medidor × disjuntor geral).")
    if values.get("neo_ordem_canal") not in VALID_ORDER_CHANNELS:
        errors.append("Selecionar o canal da confirmação escrita (medidor × disjuntor).")
    if len(str(values.get("neo_ordem_referencia") or "").strip()) < 3:
        errors.append("Informar a referência escrita da confirmação (mínimo 3 caracteres).")
    raw_date = str(values.get("neo_ordem_data") or "").strip()
    try:
        datetime.strptime(raw_date, "%d/%m/%Y")
    except ValueError:
        errors.append("Informar data válida da confirmação escrita (DD/MM/AAAA).")
    return errors


def has_structured_meter_breaker_evidence(values: dict) -> bool:
    return len(meter_breaker_evidence_errors(values)) == 0


def meter_breaker_summary(values: dict) -> dict:
    errs = meter_breaker_evidence_errors(values)
    return {
        "confirmed": not errs,
        "disposicao": values.get("neo_ordem_disposicao") if values.get("neo_ordem_disposicao") in VALID_ORDER_DISPOSITIONS else None,
        "canal": values.get("neo_ordem_canal") if values.get("neo_ordem_canal") in VALID_ORDER_CHANNELS else None,
        "referencia": str(values.get("neo_ordem_referencia") or "").strip() or None,
        "data": str(values.get("neo_ordem_data") or "").strip() or None,
        "errors": errs,
    }


def exceptional_grid(project, grid):
    address = unicodedata.normalize("NFKD", str(getattr(project, "installation_address", "") or ""))
    return bool(
        grid == "220/380"
        and "sao joao da boa vista" in address.encode("ascii", "ignore").decode().lower()
        and str(fields(project).get("neo_rede_excecao") or "").strip()
    )


def extra_scope(project, code, data):
    sizing = project.sizing_details or {}
    values = fields(project)
    errors = []
    bom = (sizing.get("bom") or {}).get("values") or {}
    if (
        bom.get("battery") == "Sim"
        or bom.get("zero")
        or "Transformador" in str(bom.get("entrance"))
        or bom.get("entrance") == "Medição indireta TC/TP"
    ):
        errors.append("Configuração especial de equipamento fora do escopo BT automático.")
    if sizing.get("inverter_type", "string") != "string" or sizing.get("inverter_quantity", 1) != 1:
        errors.append("Somente um inversor string no fluxo automático BT.")
    if values.get("neo_escopo") in SPECIAL:
        errors.append(f"{values['neo_escopo']} fora do fluxo automático BT.")
    if code == ELEKTRO and (
        values.get("neo_categoria") == "T5"
        or data.get("entrance_environment") == "rural"
    ):
        errors.append("Medição indireta (T5) ou padrão rural exige análise específica.")
    elif code != ELEKTRO and data.get("entrance_environment") == "rural":
        errors.append("Padrão rural exige análise específica.")
    if str(data.get("subgroup") or "").upper().startswith(("A", "GRUPO A")):
        errors.append("Grupo A fora do escopo BT.")
    for key, label in _MODALITY_LABELS_PT.items():
        if data.get(key):
            errors.append(f"Análise específica obrigatória ({label}).")
    return errors


def number(value):
    try:
        n = Decimal(str(value).strip().replace(",", "."))
        if n.is_finite() and 0 < n <= 1_000_000:
            return n
    except InvalidOperation:
        pass
    return None


def digits(value):
    return re.sub(r"\D", "", value or "")


def rateio_errors(cfg, owner, uc):
    rows = cfg.credit_allocations
    if not cfg.remote_self_consumption and not rows:
        return []
    errors = []
    if not cfg.remote_self_consumption or sum(Decimal(str(r.percentage)) for r in rows) != 100:
        errors.append("Autoconsumo remoto Neoenergia exige que as UCs beneficiárias somem exatamente 100% (sem resíduo na geradora).")
    seen = {digits(uc)}
    for row in rows:
        key = digits(row.uc_number)
        if not key or key in seen or not row.address.strip() or len(row.holder_name.strip()) < 2:
            errors.append("UC beneficiária repetida, igual à geradora ou incompleta.")
        seen.add(key)
        if not digits(owner) or digits(row.document) != digits(owner):
            errors.append("Autoconsumo remoto exige a mesma titularidade (CPF/CNPJ) nas beneficiárias.")
    return errors


def technical_errors(values, cfg, connection, dc, ac, available, imbalance):
    errors = []
    for key, (label, kind) in (SCOPE_AND_TECH | METER_BREAKER_EVIDENCE | REVIEW).items():
        if key in OPTIONAL or key in METER_BREAKER_EVIDENCE:
            continue
        value = values.get(key)
        if isinstance(kind, tuple) and kind and isinstance(kind[0], tuple):
            valid_vals = {v for v, _ in kind}
            if value not in valid_vals:
                errors.append(label)
        elif (
            kind == "boolean" and value is not True
            or kind == "number" and not number(value)
            or isinstance(kind, tuple) and value not in kind
            or not str(value or "").strip()
        ):
            errors.append(label)
    errors.extend(meter_breaker_evidence_errors(values))
    cat = values.get("neo_categoria", "")
    limits = CATEGORIES.get(cfg.grid_voltage, {}).get(cat)
    phase = {"Monofásico": "M", "Bifásico": "B", "Trifásico": "T"}.get(connection)
    if not limits or cat[0] != phase:
        errors.append("Categoria incompatível com ligação ou tensão da Tabela 3.")
    else:
        _low, high, breaker = limits
        if breaker != cfg.entrance_breaker_a:
            errors.append("Rever categoria e disjuntor na Tabela 3.")
        if min(dc, ac) > high:
            errors.append("Potência instalada acima da categoria de entrada.")
    if not available or min(dc, ac) > available:
        errors.append("Potência disponibilizada insuficiente ou desconhecida.")
    if number(values.get("neo_art_kw")) not in (number(dc), number(ac)):
        errors.append("Potência da ART/TRT divergente das potências CC e CA.")
    if ac > 10 and not str(values.get("neo_criterio_certificado") or "").strip():
        errors.append("Confirmar certificado do inversor acima de 10 kW com fonte e decisão do RT.")
    if imbalance > 63:
        errors.append("Desequilíbrio acima de 63 A.")
    elif imbalance and not str(values.get("neo_desequilibrio") or "").strip():
        errors.append("Documentar o desequilíbrio e a confirmação do RT até 63 A.")
    if (number(values.get("neo_reconexao_s")) or 0) < 180:
        errors.append("Reconexão deve respeitar pelo menos 180 s.")
    if (number(values.get("neo_anti_s")) or 3) > 2:
        errors.append("Anti-ilhamento deve atuar em até 2 s.")
    return errors
