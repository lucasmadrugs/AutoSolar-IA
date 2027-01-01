"""Revisão humana vinculada ao projeto, documentos privados e versão das regras."""
import hashlib
import json
import re
import unicodedata

from fastapi import HTTPException

from .profiles import CONNECTION_UPLOADS, ELEKTRO, PROFILES, SOURCES, TRACKING, UPLOADS, VERSION
from .validation import GROUP, digits, fields, number, rateio_errors, state_for, technical_errors


def technical_fields(raw):
    return {key: value for key, value in raw.items() if key not in TRACKING}


def validate_inputs(extras, manifest):
    allowed = {f.id: f for f in manifest.campos if not f.canonico and f.editavel}
    for key, value in extras.items():
        if key not in allowed:
            raise HTTPException(422, "Campo não pertence à distribuidora.")
        kind = allowed[key].tipo
        if value in (None, ""):
            continue
        if kind == "boolean":
            valid = type(value) is bool
        elif kind == "select":
            valid = any(option.valor == value for option in allowed[key].opcoes)
        elif kind == "number":
            valid = number(value) is not None
        else:
            valid = isinstance(value, str) and len(value) <= 2000
        if not valid:
            raise HTTPException(422, f"Revise {allowed[key].rotulo}.")


_DIGEST_CONFIG_KEYS = (
    "uc_number",
    "consumer_class",
    "subgroup",
    "grid_voltage",
    "entrance_breaker_a",
    "inverter_phases",
    "remote_self_consumption",
    "credit_allocations",
)
_DIGEST_UPLOAD_KINDS = frozenset(CONNECTION_UPLOADS) | {"identificacao_titular", "procuracao_assinada"}


def _safe_ext(storage_key: str) -> str:
    match = re.search(r"\.(pdf|jpg|jpeg|png|webp)$", str(storage_key or "").lower())
    return match.group(0) if match else ".pdf"


def safe_archive_path(kind: str, storage_key: str) -> str:
    """Caminho interno seguro para o ZIP/índice sem nome original nem PII do arquivo."""
    safe_kind = re.sub(r"[^a-z0-9_]+", "_", str(kind or "anexo").lower()).strip("_") or "anexo"
    return f"Anexos/{safe_kind}/{safe_kind}{_safe_ext(storage_key)}"


def review_digest(project, profile, eng, index):
    from app.services.canonical_source import read_canonical_source
    from app.services.guided_flow_service import compute_base_fingerprint

    cfg = project.homologation_config or {}
    state = state_for(project)
    filtered_cfg = {k: cfg.get(k) for k in _DIGEST_CONFIG_KEYS if k in cfg}
    neo_photos = cfg.get("neo_photos") or {}
    if isinstance(neo_photos, dict):
        filtered_cfg["neo_photos"] = {
            k: {"sha256": v.get("sha256"), "file_size": v.get("file_size")}
            for k, v in sorted(neo_photos.items())
            if isinstance(v, dict)
        }
    raw_uploads = state.get("uploads") or {}
    filtered_uploads = {
        k: {
            "sha256": v.get("sha256"),
            "file_size": v.get("file_size"),
            "storage_key": v.get("storage_key"),
        }
        for k, v in sorted(raw_uploads.items())
        if k in _DIGEST_UPLOAD_KINDS and isinstance(v, dict)
    }
    payload = [
        VERSION,
        SOURCES,
        project.id,
        eng.input_fingerprint,
        index,
        [getattr(profile, key, None) for key in ("company_name", "cnpj", "address", "phone", "professional_title")],
        compute_base_fingerprint(project, profile),
        read_canonical_source(project).model_dump(mode="json"),
        filtered_uploads,
        filtered_cfg,
        project.art_config,
        technical_fields(fields(project)),
    ]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


MAX_NAME_BYTES = 180


def safe_name(name):
    if not isinstance(name, str) or not name or any(unicodedata.category(c).startswith("C") for c in name):
        return False
    normalized = unicodedata.normalize("NFKC", name)
    return (len(name.encode("utf-8")) <= MAX_NAME_BYTES
            and normalized == normalized.strip(" .")
            and not re.search(r'[/\\:*?"<>|]', normalized)
            and not re.match(r"(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9]) *(\.|$)", normalized))


def owns_key(project, kind, key):
    prefix = f"tenants/{project.integrador_id}/projetos/{project.id}/{kind}/"
    extension = "pdf" if kind in UPLOADS else "(pdf|jpg|jpeg|png|webp)"
    return isinstance(key, str) and bool(re.fullmatch(re.escape(prefix) + r"[a-f0-9]{32}\." + extension, key))


def collect(project, source, *, include_bytes=False):
    from app.services.storage_service import extract_storage_key_from_ref, read_private_file_bytes

    state = state_for(project)
    labels = dict(CONNECTION_UPLOADS, identificacao_titular="Identificação do titular",
                  entrance_photo="Foto do padrão", breaker_photo="Foto do disjuntor")
    if len(digits(source.client_document)) != 14:
        labels.pop("neo_contrato")
    from app.services.canonical_source import resolve_applicant_is_holder

    if source.applicant.role != "titular" or not resolve_applicant_is_holder(project, state):
        labels["procuracao_assinada"] = "Procuração assinada"
    errors, files, index, seen = [], {}, {}, set()
    for kind, label in labels.items():
        cfg = project.homologation_config or {}
        photo = kind.endswith("_photo")
        info = (cfg.get("neo_photos", {}) if photo else state.get("uploads", {})).get(kind, {})
        key = info.get("storage_key", "")
        if not owns_key(project, kind, key) or (photo and key != extract_storage_key_from_ref(cfg.get(kind + "_url"))):
            errors.append(f"Anexar {label}.")
            continue
        name = key.split("/")[-1] if photo else info.get("original_filename")
        digest = info.get("sha256") or ""
        size = info.get("file_size")
        if (not safe_name(name) or not re.fullmatch("[a-f0-9]{64}", digest)
                or not isinstance(size, int) or size <= 0):
            errors.append(f"Reanexar {label} com nome seguro e integridade verificável.")
            continue
        if include_bytes:
            try:
                raw = read_private_file_bytes(key)
            except (OSError, ValueError, HTTPException):
                raw = None
            if (not raw or len(raw) != size or hashlib.sha256(raw).hexdigest() != digest
                    or (kind in UPLOADS and not raw.startswith(b"%PDF-"))):
                raise HTTPException(409, f"Verificação dos anexos falhou. Reanexe {label}.")
        if digest in seen:
            errors.append(f"Arquivo repetido · {label}.")
            continue
        seen.add(digest)
        path = safe_archive_path(kind, key)
        index[path] = digest
        if include_bytes:
            files[path] = raw
    return errors, index, files


def evaluate(status, project, profile, cfg, eng, checklist, entry, supported, review, saved):
    from app.services.canonical_source import read_canonical_source
    from ..neoenergia import _estimated_unbalance_a
    from ..protocol import supports_ready

    code = status["sigla_distribuidora"]
    status["apto_para_protocolo"] = False
    if code != ELEKTRO or not supports_ready(project.utility_company, code):
        status["neo_pending"] = ["Somente estudo. " + PROFILES[code].documents]
        status["entregaveis"] = {"estudo": PROFILES[code].documents}
        return
    from .validation import has_structured_meter_breaker_evidence, meter_breaker_summary

    source = read_canonical_source(project)
    state, values = state_for(project), fields(project)
    pending, index, _ = collect(project, source)
    token = review_digest(project, profile, eng, index)
    recorded = state.get("neo_review") or {}
    valid = recorded.get("digest") == token and bool(recorded.get("actor") and recorded.get("at"))
    installed = min(eng.system_power_kwp, eng.inverter_power_kw)
    mb_summary = meter_breaker_summary(values)
    status["neo_review"] = {
        "digest": token, "record": recorded if valid else None, "documents": index,
        "installed_kw": installed,
        "band": "até 10 kW" if installed <= 10 else "acima de 10 até 75 kW",
        "meter_breaker_evidence": mb_summary,
        "events": [dict(event, id=event.get("id") or f"legacy-{idx}-{event['at']}")
                   for idx, event in enumerate(state.get("neo_events", []))],
    }
    if not valid:
        pending.append("Salvar os dados e registrar a conferência desta versão no Bloco 2 (Conferir documentos).")
    if not supported or not entry or entry.errors:
        pending.append("Validar padrão de entrada e prancha BT com topologia suportada.")
    if not saved:
        pending.append("Salvar a configuração antes de conferir o pacote.")
    if review.get("blocked", True) or review.get("state") != "conferido":
        pending.append("Conferir a ART/TRT real emitida pelo conselho.")
    if not all((source.client_name, len(digits(source.client_document)) in (11, 14), source.uc_number,
                source.consumer_class, source.subgroup, source.installation_address,
                re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", source.contacts.email),
                len(digits(source.contacts.phone or source.contacts.mobile)) >= 10, cfg.inverter_phases)):
        pending.append("Completar titular, UC, classe, subgrupo, endereço, contatos e fases na fonte única.")
    from app.services.engineering_validations import INACTIVE_INMETRO_STATUSES
    if not number((project.sizing_details or {}).get("estimated_roof_area_m2")):
        pending.append("Área do arranjo ausente. Rever a ficha dos módulos.")
    equipment_verified = valid and values.get("neo_conferencia") is True
    for kind in ("module", "inverter"):
        model = getattr(eng.equipment, kind + "_model")
        linked = getattr(eng.equipment, kind + "_doc_model")
        if kind == "inverter" and eng.equipment.inverter_inmetro_status.strip().lower() in INACTIVE_INMETRO_STATUSES:
            equipment_verified = False
            pending.append(f"Registro INMETRO não ativo para {model}.")
        selected = (project.sizing_details or {}).get(f"selected_{kind}_doc_id") or getattr(cfg, f"{kind}_doc_id", None)
        if (selected and not linked) or not model.strip() or model.startswith("Referência preliminar") or (kind == "module" and not (project.sizing_details or {}).get("module_model")) or (
            linked and model.strip().casefold() != linked.strip().casefold()
        ):
            equipment_verified = False
            pending.append(f"Rever modelo exato e ficha vinculada ({model} × {linked}).")
    pending.extend(technical_errors(values, cfg, project.connection_type, eng.system_power_kwp,
                                   eng.inverter_power_kw, eng.ac_circuit.available_power_kw,
                                   _estimated_unbalance_a(project, cfg.model_dump())))
    pending.extend(rateio_errors(cfg, source.client_document, source.uc_number))
    pending.extend(f.title for f in (*eng.blockers, *eng.pronto_blockers))
    # A conferência cobre apenas os avisos abaixo.
    resolutions = {
        "TECHNICAL_PROFILE": values.get("neo_quitacao") is True,
        "INMETRO_DOCS": equipment_verified and all(
            safe_archive_path(kind, "documento.pdf") in index
            for kind in ("neo_ficha_modulo", "neo_ficha_inversor", "neo_registro_inversor")
        ),
        "BT_ENTRY": entry and not entry.errors and has_structured_meter_breaker_evidence(values) and values.get("neo_diagrama") is True,
    }
    for check in checklist:
        if valid and check.status == "warning" and resolutions.get(check.code):
            check.status = "ok"
            check.bucket = "informacao"
            check.action_label = None
            if check.code == "INMETRO_DOCS":
                check.detail = "Modelos, duas fichas e comprovante do inversor conferidos manualmente. Sem validação automática do registro."
            check.detail += " · Conferência humana registrada em " + recorded["at"]
        if check.status != "ok":
            pending.append(check.title)
    status["neo_pending"] = list(dict.fromkeys(pending))
    if not pending and not status["bloqueios_exportacao"]:
        status.update(apto_para_protocolo=True, status_desenho="Conferência interna do completo registrada",
                      status_assinatura="Conferência interna registrada. Não autentica assinaturas, quitação ou registros INMETRO.")


def new_event(previous, current):
    event = {key: str(current.get(key) or "").strip() for key in TRACKING}
    stage = event["neo_etapa"]
    if not stage or all(event[k] == str(previous.get(k) or "").strip() for k in TRACKING):
        return None
    if stage not in ("Coleta", "Pronto para portal") and not event["neo_protocolo"]:
        raise HTTPException(422, "Registre o protocolo real.")
    if stage == "Devolutiva" and not event["neo_devolutiva"]:
        raise HTTPException(422, "Cole a mensagem recebida da distribuidora.")
    if stage in ("Correção", "Reenvio") and not event["neo_correcao"]:
        raise HTTPException(422, "Descreva a correção ou o reenvio.")
    return event
