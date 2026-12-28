"""Serviço de proveniência por campo, detecção de fatura divergente e merge sem sobrescrita."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException

from app.core.config import settings
from app.services.invoice_parser import valid_document, conflicting_pair
from app.schemas.field_provenance import read_saved_provenance
from app.schemas.extraction import ExtractedInvoiceData, UploadedFileRef
from app.schemas.provenance import (
    FieldDiffItem,
    FieldProvenance,
    InvoiceMergeApplyRequest,
    InvoiceMergeApplyResponse,
    InvoiceMergePreviewResponse,
    WrongBillAlert,
)

HIGH_CONFIDENCE_THRESHOLD = 0.75

FIELD_LABELS: dict[str, str] = {
    "client_name": "Titular / Razão Social",
    "client_document": "CPF / CNPJ",
    "uc_number": "Número da UC",
    "utility_company": "Concessionária",
    "consumer_class": "Classe de consumo",
    "subgroup": "Subgrupo tarifário",
    "nominal_voltage": "Tensão nominal (V)",
    "connection_type": "Tipo de ligação",
    "installation_address": "Endereço da instalação",
    "mailing_address": "Endereço de correspondência",
    "installation_address_structured": "Endereço estruturado da instalação",
    "mailing_address_structured": "Endereço estruturado de correspondência",
    "reference_month": "Mês de referência",
    "tariff_brl_kwh": "Tarifa (R$/kWh)",
    "consumption_history": "Histórico de consumo (12 meses)",
}

_METHOD_CONFIDENCE = {
    "pdf_text": 0.90,
    "ai_vision": 0.85,
    "ocr_tesseract": 0.65,
    "manual_fallback": 0.0,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))


def _norm_text(value: Any) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _mask_hint(value: str) -> str:
    """Evita expor documentos completos em mensagens de erro de API."""
    clean = str(value or "").strip()
    if len(clean) <= 4:
        return "****"
    return f"***{clean[-4:]}"


def build_extraction_provenance(
    extracted: ExtractedInvoiceData,
    *,
    method: str = "pdf_text",
    attachment_id: str | None = None,
) -> dict[str, FieldProvenance]:
    """Constrói mapa completo de proveniência marcando defaults e estimativas explicitamente."""
    ts = _now_iso()
    base_conf = _METHOD_CONFIDENCE.get(method, 0.0)
    ver = extracted.extractor_version or "invoice_parser_v2"
    ev = f"metodo:{method}"

    def _default_prov(val: Any, reason: str) -> FieldProvenance:
        return FieldProvenance(
            valor=val,
            origem="padrao",
            estado="estimado",
            confianca=0.0,
            anexo_id=attachment_id,
            evidencia=reason,
            versao_extrator=ver,
            extraido_em=ts,
        )

    def _text_prov(val: str, extra_ev: str = "") -> FieldProvenance:
        if not val or extracted.manual_reading_required:
            return _default_prov(val or None, extra_ev or "ausente_na_fatura")
        return FieldProvenance(
            valor=val,
            origem="fatura",
            estado="candidato",
            confianca=base_conf,
            anexo_id=attachment_id,
            evidencia=extra_ev or ev,
            versao_extrator=ver,
            extraido_em=ts,
        )

    prov: dict[str, FieldProvenance] = {
        "client_name": _text_prov(extracted.client_name),
        "client_document": _text_prov(extracted.client_document),
        "utility_company": _text_prov(extracted.utility_company),
        "consumer_class": _text_prov(extracted.consumer_class),
        "subgroup": _text_prov(extracted.subgroup),
        "nominal_voltage": _text_prov(extracted.nominal_voltage),
        "reference_month": _text_prov(extracted.reference_month),
        "installation_address": _text_prov(extracted.installation_address),
        "mailing_address": _text_prov(extracted.mailing_address),
    }

    if not extracted.uc_number or extracted.manual_reading_required:
        prov["uc_number"] = _default_prov(None, "uc_ausente_na_fatura")
    elif extracted.uc_valid is False:
        prov["uc_number"] = FieldProvenance(
            valor=extracted.uc_number,
            origem="fatura",
            estado="divergente",
            confianca=0.45,
            anexo_id=attachment_id,
            evidencia=extracted.uc_validation_error or "formato_uc_invalido",
            versao_extrator=ver,
            extraido_em=ts,
        )
    else:
        prov["uc_number"] = _text_prov(extracted.uc_number, f"{ev};formato_uc_valido")

    if extracted.connection_type_is_default or not extracted.connection_type:
        prov["connection_type"] = _default_prov(extracted.connection_type, "ligacao_nao_declarada")
    else:
        prov["connection_type"] = _text_prov(extracted.connection_type)

    if extracted.tariff_type == "padrao" or extracted.manual_reading_required:
        prov["tariff_brl_kwh"] = _default_prov(extracted.tariff_brl_kwh, "tarifa_padrao_concessionaria")
    elif extracted.tariff_type == "calculada":
        prov["tariff_brl_kwh"] = FieldProvenance(
            valor=extracted.tariff_brl_kwh,
            origem="calculo",
            estado="divergente",
            confianca=min(base_conf, 0.72),
            anexo_id=attachment_id,
            evidencia=f"{ev};tarifa_calculada_total_kwh",
            versao_extrator=ver,
            extraido_em=ts,
        )
    else:
        prov["tariff_brl_kwh"] = FieldProvenance(
            valor=extracted.tariff_brl_kwh,
            origem="fatura",
            estado="candidato",
            confianca=base_conf,
            anexo_id=attachment_id,
            evidencia=f"{ev};tarifa_unitaria_lida",
            versao_extrator=ver,
            extraido_em=ts,
        )

    if extracted.installation_address_structured and not extracted.manual_reading_required:
        prov["installation_address_structured"] = FieldProvenance(
            valor=extracted.installation_address_structured.model_dump(),
            origem="fatura",
            estado="candidato",
            confianca=base_conf,
            anexo_id=attachment_id,
            evidencia=ev,
            versao_extrator=ver,
            extraido_em=ts,
        )
    else:
        prov["installation_address_structured"] = _default_prov(None, "endereco_estruturado_ausente")

    if extracted.mailing_address_structured and not extracted.manual_reading_required:
        prov["mailing_address_structured"] = FieldProvenance(
            valor=extracted.mailing_address_structured.model_dump(),
            origem="fatura",
            estado="candidato",
            confianca=base_conf,
            anexo_id=attachment_id,
            evidencia=ev,
            versao_extrator=ver,
            extraido_em=ts,
        )
    else:
        prov["mailing_address_structured"] = _default_prov(None, "correspondencia_estruturada_ausente")

    hist = extracted.consumption_history or []
    read_count = sum(1 for item in hist if item.origin == "lido")
    if not hist or read_count == 0 or extracted.manual_reading_required:
        prov["consumption_history"] = _default_prov(
            [item.model_dump() for item in hist],
            "historico_estimado_450kwh",
        )
    else:
        ratio = read_count / max(len(hist), 1)
        prov["consumption_history"] = FieldProvenance(
            valor=[item.model_dump() for item in hist],
            origem="fatura",
            estado="candidato",
            confianca=round(base_conf * ratio, 2),
            anexo_id=attachment_id,
            evidencia=f"{ev};{read_count}_de_{len(hist)}_meses_lidos",
            versao_extrator=ver,
            extraido_em=ts,
        )

    for name, fp in prov.items():
        field = extracted.fields.get(name.removesuffix("_structured"))
        if field and field.state == "revisar" and fp.origem == "fatura":
            fp.estado = "divergente"
            fp.confianca = field.confidence or 0
            fp.evidencia = field.reason
        elif field and field.state == "lido" and method == "ocr_hybrid":
            fp.confianca = field.confidence or 0
            fp.evidencia = field.engine
    if extracted.client_document and not valid_document(extracted.client_document):
        prov["client_document"].estado = "bloqueado"
    if conflicting_pair(extracted.consumer_class, extracted.subgroup):
        for key in ("consumer_class", "subgroup"):
            prov[key].estado = "bloqueado"
    if any(prov[key].estado == "divergente" for key in ("consumer_class", "subgroup")):
        for key in ("consumer_class", "subgroup"):
            if prov[key].valor:
                prov[key].estado = "divergente"
    return prov


def _signature(tenant, project_id, attachment, fields, method, expires, extracted):
    data = ["invoice-preview-v1", tenant, project_id, method, expires,
            attachment.model_dump(exclude={"preview_token"}),
            {key: fp.model_dump(mode="json") for key, fp in fields.items()},
            extracted.model_dump(mode="json") if extracted else None]
    # JSON.stringify envia 500.0 como 500, inclusive dentro de valor/histórico.
    def canonical_numbers(value):
        if isinstance(value, dict):
            return {key: canonical_numbers(item) for key, item in value.items()}
        if isinstance(value, list):
            return [canonical_numbers(item) for item in value]
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value

    payload = json.dumps(canonical_numbers(data), sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(settings.jwt_secret_key.encode(), payload, hashlib.sha256).hexdigest()


def sign_preview(tenant, project_id, attachment, fields, method, extracted=None):
    expires = int(time.time()) + 1800
    mac = _signature(tenant, project_id, attachment, fields, method, expires, extracted)
    attachment.preview_token = f"{method}.{expires}.{mac}"


def verify_preview(tenant, project_id, attachment, fields, extracted=None):
    parts = ((attachment.preview_token if attachment else None) or "").split(".")
    if len(parts) == 3 and parts[1].isascii() and parts[1].isdigit() and len(parts[1]) <= 12:
        method, expires, mac = parts
        expected = _signature(tenant, project_id, attachment, fields, method, int(expires), extracted)
        if time.time() < int(expires) and hmac.compare_digest(mac.encode(), expected.encode()):
            return method
    raise HTTPException(422, "Prévia inválida ou expirada. Leia a fatura novamente.")


def record_manual_changes(project, before, user_id):
    from app.services.canonical_source import apply_canonical_update, refresh_installation_address

    if before.get("installation_address") != getattr(project, "installation_address", ""):
        refresh_installation_address(project)
    after = _read_current_values(project)
    stored = _get_stored_provenance(project)
    missing = {}
    for key in ("uc_number", "consumer_class", "subgroup", "grid_voltage"):
        field = "nominal_voltage" if key == "grid_voltage" else key
        if not getattr(project, key, None) and after[field]:
            missing[key] = after[field]
            stored.setdefault(field, FieldProvenance(
                valor=after[field], origem="legado", estado="candidato",
            ).model_dump())
    if missing:
        apply_canonical_update(project, missing)
    for key, value in after.items():
        if before.get(key) != value:
            stored[key] = FieldProvenance(
                valor=value, valor_anterior=before.get(key), origem="manual", estado="confirmado",
                confianca=1, confirmado_por=str(user_id), confirmado_em=_now_iso(),
            ).model_dump()
    _set_stored_provenance(project, stored)


def _get_stored_provenance(project: Any) -> dict[str, dict[str, Any]]:
    canonical = getattr(project, "canonical_data", None)
    if isinstance(canonical, dict) and isinstance(canonical.get("provenance_v1"), dict):
        return {k: v.model_dump() for k, v in read_saved_provenance(canonical["provenance_v1"]).items()}
    cfg = getattr(project, "homologation_config", None)
    if isinstance(cfg, dict) and isinstance(cfg.get("provenance_v1"), dict):
        return {k: v.model_dump() for k, v in read_saved_provenance(cfg["provenance_v1"]).items()}
    return {}


def _set_stored_provenance(project: Any, provenance_map: dict[str, dict[str, Any]]) -> None:
    if hasattr(project, "canonical_data") and isinstance(getattr(project, "canonical_data", None), dict):
        canonical = dict(project.canonical_data)
        canonical["provenance_v1"] = provenance_map
        project.canonical_data = canonical
    cfg = dict(getattr(project, "homologation_config", None) or {})
    cfg["provenance_v1"] = provenance_map
    project.homologation_config = cfg


def _read_current_values(project: Any) -> dict[str, Any]:
    cfg = dict(getattr(project, "homologation_config", None) or {})
    loc = dict(cfg.get("localizacao_v1") or {})
    forms = dict(cfg.get("official_forms") or {})
    uc = getattr(project, "uc_number", None) or cfg.get("uc_number") or ""
    c_class = getattr(project, "consumer_class", None) or cfg.get("consumer_class") or ""
    subgroup = getattr(project, "subgroup", None) or cfg.get("subgroup") or ""
    grid_voltage = getattr(project, "grid_voltage", None) or cfg.get("grid_voltage") or ""

    canonical = getattr(project, "canonical_data", None) or {}
    inst_struct = None
    if any(forms.get(k) for k in ("street", "number", "district", "city", "state", "postal_code")):
        inst_struct = {
            "street": forms.get("street", ""),
            "number": forms.get("number", ""),
            "complement": forms.get("complement", ""),
            "district": forms.get("district", ""),
            "city": forms.get("city", ""),
            "state": forms.get("state", ""),
            "postal_code": forms.get("postal_code", ""),
        }

    return {
        "client_name": getattr(project, "client_name", "") or "",
        "client_document": getattr(project, "client_document", "") or "",
        "uc_number": str(uc).strip(),
        "utility_company": getattr(project, "utility_company", "") or "",
        "consumer_class": str(c_class).strip(),
        "subgroup": str(subgroup).strip(),
        "nominal_voltage": str(grid_voltage).strip(),
        "connection_type": getattr(project, "connection_type", "") or "",
        "installation_address": getattr(project, "installation_address", "") or "",
        "mailing_address": str(canonical.get("mailing_address") or loc.get("mailing") or "").strip(),
        "installation_address_structured": canonical.get("installation_address_structured") or inst_struct,
        "mailing_address_structured": canonical.get("mailing_address_structured"),
        "reference_month": str(cfg.get("reference_month") or "").strip(),
        "tariff_brl_kwh": getattr(project, "tariff_brl_kwh", None),
        "consumption_history": list(getattr(project, "consumption_history", None) or []),
    }


def _values_equal(field: str, current: Any, extracted_val: Any) -> bool:
    if field in ("uc_number", "client_document"):
        return _digits(current) == _digits(extracted_val)
    if field == "tariff_brl_kwh":
        if current is None or extracted_val is None:
            return current == extracted_val
        try:
            return abs(float(current) - float(extracted_val)) < 0.005
        except (TypeError, ValueError):
            return False
    if field == "consumption_history":
        if not isinstance(current, list) or not isinstance(extracted_val, list):
            return False
        if len(current) != len(extracted_val):
            return False
        return all(
            str(a.get("month")) == str(b.get("month")) and abs(float(a.get("kwh", 0)) - float(b.get("kwh", 0))) < 0.1
            for a, b in zip(current, extracted_val)
        )
    if isinstance(current, dict) and isinstance(extracted_val, dict):
        return {k: _norm_text(v) for k, v in current.items()} == {k: _norm_text(v) for k, v in extracted_val.items()}
    return _norm_text(current) == _norm_text(extracted_val)


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, list):
        return len(value) == 0
    if isinstance(value, dict):
        return not any(str(v or "").strip() for v in value.values())
    return False


def _detect_wrong_bill_alerts(
    current: dict[str, Any],
    extracted_prov: dict[str, FieldProvenance],
) -> list[WrongBillAlert]:
    alerts: list[WrongBillAlert] = []
    checks = (
        ("uc_number", "UC_DIVERGENTE", "UC da fatura difere da UC cadastrada no projeto."),
        ("client_document", "DOCUMENTO_DIVERGENTE", "CPF/CNPJ da fatura difere do titular cadastrado."),
        ("utility_company", "DISTRIBUIDORA_DIVERGENTE", "Concessionária da fatura difere da distribuidora do projeto."),
    )
    for field, code, message in checks:
        cur_val = current.get(field)
        fp = extracted_prov.get(field)
        if not fp or fp.origem == "padrao" or fp.estado == "estimado" or _is_empty(fp.valor) or _is_empty(cur_val):
            continue
        if not _values_equal(field, cur_val, fp.valor):
            shown_cur = _mask_hint(str(cur_val)) if field in ("client_document", "uc_number") else str(cur_val)
            shown_new = _mask_hint(str(fp.valor)) if field in ("client_document", "uc_number") else str(fp.valor)
            alerts.append(
                WrongBillAlert(
                    codigo=code,  # type: ignore[arg-type]
                    campo=field,
                    valor_atual=shown_cur,
                    valor_lido=shown_new,
                    mensagem=message,
                )
            )
    return alerts


def compute_invoice_merge_preview(
    project: Any,
    extracted: ExtractedInvoiceData,
    *,
    field_provenance: dict[str, FieldProvenance] | None = None,
    method: str = "pdf_text",
    attachment: UploadedFileRef | None = None,
) -> InvoiceMergePreviewResponse:
    """Compara extração candidata contra o estado atual do projeto sem sobrescrever nada."""
    incoming = field_provenance or build_extraction_provenance(
        extracted,
        method=method,
        attachment_id=attachment.storage_key if attachment else None,
    )
    current = _read_current_values(project)
    stored_prov = _get_stored_provenance(project)
    alerts = _detect_wrong_bill_alerts(current, incoming)

    diffs: list[FieldDiffItem] = []
    auto_fillable: list[str] = []
    requires_confirmation = bool(alerts)

    for field, label in FIELD_LABELS.items():
        fp = incoming.get(field)
        if not fp or fp.estado == "bloqueado":
            continue
        cur_val = current.get(field)
        cur_meta = stored_prov.get(field) or {}
        cur_origin = cur_meta.get("origem") or ("manual" if not _is_empty(cur_val) else None)
        cur_state = cur_meta.get("estado") or ("confirmado" if not _is_empty(cur_val) else None)

        if fp.origem == "padrao" or fp.estado == "estimado" or _is_empty(fp.valor):
            if not _is_empty(cur_val):
                diffs.append(
                    FieldDiffItem(
                        campo=field,
                        rotulo=label,
                        valor_atual=cur_val,
                        origem_atual=cur_origin,
                        estado_atual=cur_state,
                        valor_lido=fp.valor,
                        confianca_lida=fp.confianca,
                        acao_sugerida="ignorar_estimativa",
                        motivo="Estimativa ou valor padrão da fatura nunca substitui dado existente.",
                        bloqueante=False,
                    )
                )
            continue

        if _is_empty(cur_val):
            if fp.confianca >= HIGH_CONFIDENCE_THRESHOLD and fp.estado != "divergente":
                auto_fillable.append(field)
                diffs.append(
                    FieldDiffItem(
                        campo=field,
                        rotulo=label,
                        valor_atual=None,
                        origem_atual=None,
                        estado_atual=None,
                        valor_lido=fp.valor,
                        confianca_lida=fp.confianca,
                        acao_sugerida="preencher_candidato",
                        motivo="Lido da fatura com confiança alta — preencher como candidato para conferência.",
                        bloqueante=False,
                    )
                )
            else:
                requires_confirmation = True
                diffs.append(
                    FieldDiffItem(
                        campo=field,
                        rotulo=label,
                        valor_atual=None,
                        origem_atual=None,
                        estado_atual=None,
                        valor_lido=fp.valor,
                        confianca_lida=fp.confianca,
                        acao_sugerida="sugerir_baixa_confianca",
                        motivo="Confira a sugestão antes de aplicar.",
                        bloqueante=False,
                    )
                )
            continue

        if _values_equal(field, cur_val, fp.valor):
            continue

        is_critical = field in ("uc_number", "client_document", "utility_company")
        requires_confirmation = True
        diffs.append(
            FieldDiffItem(
                campo=field,
                rotulo=label,
                valor_atual=cur_val,
                origem_atual=cur_origin,
                estado_atual=cur_state,
                valor_lido=fp.valor,
                confianca_lida=fp.confianca,
                acao_sugerida="exigir_escolha",
                motivo=(
                    "Campo manual/confirmado difere do valor lido — escolha explicitamente qual manter."
                    if cur_state == "confirmado" or cur_origin == "manual"
                    else "Divergência entre valor atual e nova fatura — confirme qual manter."
                ),
                bloqueante=is_critical,
            )
        )

    return InvoiceMergePreviewResponse(
        project_id=str(getattr(project, "id", "")),
        attachment=attachment,
        extracted=extracted,
        field_provenance=incoming,
        diffs=diffs,
        wrong_bill_alerts=alerts,
        auto_fillable_fields=auto_fillable,
        requires_confirmation=requires_confirmation,
    )


def _apply_field_value(project: Any, field: str, value: Any) -> None:
    cfg = dict(getattr(project, "homologation_config", None) or {})
    if field == "client_name":
        project.client_name = str(value).strip()
    elif field == "client_document":
        project.client_document = str(value).strip()
    elif field == "utility_company":
        project.utility_company = str(value).strip()
    elif field == "connection_type":
        project.connection_type = str(value).strip()
    elif field == "installation_address":
        from app.services.canonical_source import refresh_installation_address
        project.installation_address = str(value).strip()
        refresh_installation_address(project)
    elif field == "tariff_brl_kwh":
        project.tariff_brl_kwh = float(value)
    elif field == "consumption_history":
        project.consumption_history = list(value)
        read_vals = [float(item["kwh"]) for item in value if item.get("origin") == "lido" and float(item.get("kwh", 0)) > 0]
        vals = read_vals or [float(item["kwh"]) for item in value if float(item.get("kwh", 0)) > 0]
        if vals:
            project.average_consumption_kwh = round(sum(vals) / len(vals), 1)
    else:
        from app.services.canonical_source import apply_canonical_update
        key = "grid_voltage" if field == "nominal_voltage" else field
        if field == "consumer_class":
            apply_canonical_update(project, {key: value}, allow_legacy_class=False)
        else:
            apply_canonical_update(project, {key: value})


def validate_invoice_merge_preconditions(
    project: Any,
    req: InvoiceMergeApplyRequest,
) -> tuple[str, dict[str, FieldProvenance], InvoiceMergePreviewResponse, set[str], set[str]]:
    """Valida assinatura, alertas de fatura divergente e par classe/subgrupo sem mutar o projeto."""
    method = verify_preview(
        project.integrador_id, project.id, req.attachment, req.field_provenance, req.extracted
    )
    incoming = build_extraction_provenance(
        req.extracted,
        method=method,
        attachment_id=req.attachment.storage_key,
    )
    preview = compute_invoice_merge_preview(
        project,
        req.extracted,
        field_provenance=incoming,
        attachment=req.attachment,
    )

    if preview.wrong_bill_alerts and not req.confirmar_fatura_divergente:
        summary = " ".join(a.mensagem for a in preview.wrong_bill_alerts)
        raise HTTPException(
            status_code=422,
            detail=f"Possível fatura divergente detectada. Confirme explicitamente antes de aplicar. ({summary})",
        )

    decisions_map = {d.campo: d.escolha for d in req.decisions}
    pair = {"consumer_class", "subgroup"}
    changes = {d.campo for d in preview.diffs if d.campo in pair and d.acao_sugerida != "ignorar_estimativa"}
    chosen = {
        d.campo
        for d in preview.diffs
        if d.campo in changes
        and decisions_map.get(d.campo, "usar_lido" if d.acao_sugerida == "preencher_candidato" else None)
        in ("usar_lido", "confirmar_candidato")
    }
    if chosen and chosen != changes:
        raise HTTPException(422, "Confira classe e subgrupo juntos.")
    if chosen:
        current = _read_current_values(project)
        values = {key: incoming[key].valor if key in chosen else current[key] for key in pair}
        if conflicting_pair(values["consumer_class"], values["subgroup"]) or any(
            current[key] and not incoming[key].valor for key in pair
        ):
            raise HTTPException(422, "Confira classe e subgrupo juntos antes de aplicar.")
    return method, incoming, preview, pair, chosen


def apply_invoice_merge(
    project: Any,
    req: InvoiceMergeApplyRequest,
    *,
    user_id: str,
) -> InvoiceMergeApplyResponse:
    """Aplica merge respeitando proveniência, proteção a dados confirmados e bloqueio de fatura errada."""
    if not req.attachment and req.extracted.manual_reading_required:
        # Fallback sem arquivo: nenhuma decisão pode gravar dados.
        return InvoiceMergeApplyResponse(project_id=project.id, kept_fields=list(req.field_provenance))
    _method, incoming, preview, pair, chosen = validate_invoice_merge_preconditions(project, req)
    decisions_map = {d.campo: d.escolha for d in req.decisions}
    if chosen:
        current = _read_current_values(project)
        values = {key: incoming[key].valor if key in chosen else current[key] for key in pair}
        from app.services.canonical_source import apply_canonical_update

        apply_canonical_update(project, values, allow_legacy_class=False)
    stored_prov = _get_stored_provenance(project)
    ts = _now_iso()

    updated_fields: list[str] = []
    kept_fields: list[str] = []
    pending_divergences: list[str] = []

    for diff in preview.diffs:
        field = diff.campo
        fp = incoming[field]
        choice = decisions_map.get(field)

        # Estimativa nunca substitui dado existente nem alimenta documento oficial como fato
        if diff.acao_sugerida == "ignorar_estimativa":
            kept_fields.append(field)
            continue

        if diff.acao_sugerida == "preencher_candidato":
            if choice == "manter_atual":
                kept_fields.append(field)
                continue
            if field not in pair:
                _apply_field_value(project, field, fp.valor)
            state = "confirmado" if choice == "confirmar_candidato" else "candidato"
            entry = fp.model_dump()
            entry["estado"] = state
            entry["valor_anterior"] = diff.valor_atual
            if state == "confirmado":
                entry["confirmado_por"] = str(user_id)
                entry["confirmado_em"] = ts
            stored_prov[field] = entry
            updated_fields.append(field)
            continue

        if diff.acao_sugerida in ("sugerir_baixa_confianca", "exigir_escolha"):
            if choice in ("usar_lido", "confirmar_candidato"):
                if field not in pair:
                    _apply_field_value(project, field, fp.valor)
                entry = fp.model_dump()
                entry["estado"] = "confirmado"
                entry["valor_anterior"] = diff.valor_atual
                entry["confirmado_por"] = str(user_id)
                entry["confirmado_em"] = ts
                stored_prov[field] = entry
                updated_fields.append(field)
            elif choice == "manter_atual":
                kept_fields.append(field)
                if field not in stored_prov and diff.valor_atual is not None:
                    stored_prov[field] = FieldProvenance(
                        valor=diff.valor_atual,
                        origem="manual",
                        estado="confirmado",
                        confianca=1.0,
                        confirmado_por=str(user_id),
                        confirmado_em=ts,
                    ).model_dump()
            else:
                pending_divergences.append(field)

    if "consumption_history" in updated_fields and any(
        m.origin != "lido" for m in req.extracted.consumption_history
    ):
        stored_prov["consumption_history"].update(
            estado="candidato",
            confirmado_por=None,
            confirmado_em=None,
            evidencia="Histórico parcial. Confira a origem de cada mês.",
        )
    _set_stored_provenance(project, stored_prov)

    parsed_prov = {k: FieldProvenance(**v) for k, v in stored_prov.items() if isinstance(v, dict)}
    return InvoiceMergeApplyResponse(
        project_id=str(getattr(project, "id", "")),
        updated_fields=updated_fields,
        kept_fields=kept_fields,
        pending_divergences=pending_divergences,
        wrong_bill_alerts=preview.wrong_bill_alerts,
        field_provenance=parsed_prov,
    )


def validate_creation(payload, ctx):
    from fastapi import HTTPException

    if payload.client_document and any(c in payload.client_document for c in "*Xx•"):
        raise HTTPException(422, "Informe o documento completo ou deixe o campo vazio.")
    if conflicting_pair(payload.consumer_class, payload.subgroup):
        raise HTTPException(422, "Confira classe e subgrupo juntos.")
    invoice = next((a for a in payload.attachments if a.category == "invoice"), None)
    fields = payload.field_provenance or {}
    if not fields and not invoice:
        return
    if sum(a.category == "invoice" for a in payload.attachments) > 1:
        raise HTTPException(422, "Confira uma fatura por vez.")
    verify_preview(ctx.integrador_id, None, invoice, fields)
    if payload.client_document and not valid_document(payload.client_document):
        raise HTTPException(422, "Confira os dígitos do documento ou deixe o campo vazio.")
    current = payload.model_dump()
    current["nominal_voltage"] = payload.grid_voltage
    if payload.location:
        current["uc_number"] = payload.uc_number or payload.location.uc
        current["mailing_address"] = payload.mailing_address or payload.location.mailing
    accepted = set(payload.invoice_acceptances)
    for key, fp in fields.items():
        if not fp.valor or not current.get(key):
            continue
        if key == "consumption_history":
            estimated = {v["month"]: v["kwh"] for v in fp.valor if v.get("origin") == "estimado"}
            for item in current[key]:
                if estimated.get(item["month"]) == item["kwh"] and item.get("origin") != "estimado":
                    raise HTTPException(422, "Mantenha a indicação dos meses estimados.")
        if not _values_equal(key, current[key], fp.valor):
            continue
        if fp.estado == "bloqueado" and key in ("consumer_class", "subgroup"):
            # Permitir correção manual de um dos dois, sem importar a proveniência bloqueada.
            continue
        if fp.estado == "bloqueado":
            raise HTTPException(422, "Corrija os dados inválidos da fatura antes de salvar.")
        if (
            fp.estado == "divergente" or key == "tariff_brl_kwh" and fp.estado == "estimado"
        ) and key.removesuffix("_structured") not in accepted:
            raise HTTPException(422, "Confira os campos pendentes antes de salvar.")
