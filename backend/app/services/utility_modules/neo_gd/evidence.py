"""Revisão humana vinculada ao projeto, documentos privados e versão das regras."""
import hashlib
import json
import re

from fastapi import HTTPException

from .profiles import ELEKTRO, PROFILES, SOURCES, TRACKING, UPLOADS, VERSION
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
        elif kind == "number":
            valid = number(value) is not None
        else:
            valid = isinstance(value, str) and len(value) <= 2000
        if not valid:
            raise HTTPException(422, f"Revise {allowed[key].rotulo}.")


def review_digest(project, profile, eng, index):
    from app.services.canonical_source import read_canonical_source
    from app.services.guided_flow_service import compute_base_fingerprint

    state = state_for(project)
    payload = [VERSION, SOURCES, project.id, eng.input_fingerprint, index,
               [getattr(profile, key, None) for key in ("company_name", "cnpj", "address", "phone", "professional_title")],
               compute_base_fingerprint(project, profile),
               read_canonical_source(project).model_dump(mode="json"), state.get("uploads"),
               {k: v for k, v in (project.homologation_config or {}).items() if k != "guided_flow"},
               project.art_config, technical_fields(fields(project))]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def safe_name(name):
    return bool(name and name not in (".", "..") and not re.search(r"[/\\:\x00-\x1f]", name))


def collect(project, source, *, include_bytes=False):
    from app.services.storage_service import extract_storage_key_from_ref, read_private_file_bytes

    state = state_for(project)
    labels = dict(UPLOADS, identificacao_titular="Identificação do titular",
                  entrance_photo="Foto do padrão", breaker_photo="Foto do disjuntor")
    if len(digits(source.client_document)) != 14:
        labels.pop("neo_contrato")
    if source.applicant.role != "titular" or not state.get("applicant_is_holder", True):
        labels["procuracao_assinada"] = "Procuração assinada"
    errors, files, index, seen = [], {}, {}, set()
    for kind, label in labels.items():
        info = state.get("uploads", {}).get(kind, {})
        photo = kind.endswith("_photo")
        key = (extract_storage_key_from_ref((project.homologation_config or {}).get(kind + "_url"))
               if photo else info.get("storage_key")) or ""
        name = key.split("/")[-1] if photo else info.get("original_filename")
        prefix = f"tenants/{project.integrador_id}/projetos/{project.id}/{kind}/"
        pattern = r"[a-f0-9]{32}\.(pdf|jpg|jpeg|png|webp)"
        if not safe_name(name) or not re.fullmatch(re.escape(prefix) + pattern, key):
            errors.append(f"Anexar {label}.")
            continue
        try:
            raw = read_private_file_bytes(key)
        except (OSError, ValueError, HTTPException):
            raw = None
        digest = hashlib.sha256(raw or b"").hexdigest()
        if (not raw or (not photo and digest != info.get("sha256"))
                or (kind in UPLOADS and not raw.startswith(b"%PDF-")) or digest in seen):
            errors.append(f"Arquivo indisponível, alterado ou repetido · {label}.")
            continue
        seen.add(digest)
        path = f"Anexos/{kind}/{name}"
        index[path] = digest
        if include_bytes:
            files[path] = raw
    return errors, index, files


def evaluate(status, project, profile, cfg, eng, checklist, entry, supported, review, saved):
    from app.services.canonical_source import read_canonical_source
    from ..neoenergia import _estimated_unbalance_a

    code = status["sigla_distribuidora"]
    status["apto_para_protocolo"] = False
    if code != ELEKTRO:
        status["neo_pending"] = ["Somente estudo. " + PROFILES[code].documents]
        status["entregaveis"] = {"estudo": PROFILES[code].documents}
        return
    source = read_canonical_source(project)
    state, values = state_for(project), fields(project)
    pending, index, _ = collect(project, source)
    token = review_digest(project, profile, eng, index)
    recorded = state.get("neo_review") or {}
    valid = recorded.get("digest") == token and bool(recorded.get("actor") and recorded.get("at"))
    installed = min(eng.system_power_kwp, eng.inverter_power_kw)
    status["neo_review"] = {
        "digest": token, "record": recorded if valid else None, "documents": index,
        "version": values.get("neo_versao"), "installed_kw": installed,
        "band": "até 10 kW" if installed <= 10 else "acima de 10 até 75 kW",
        "events": state.get("neo_events", []),
    }
    if not valid:
        pending.append("Salvar os dados e registrar a conferência desta versão na etapa 4.6.")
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
    for kind in ("module", "inverter"):
        model = getattr(eng.equipment, kind + "_model")
        linked = getattr(eng.equipment, kind + "_doc_model")
        if getattr(eng.equipment, kind + "_inmetro_status").strip().lower() in INACTIVE_INMETRO_STATUSES:
            pending.append(f"Registro INMETRO não ativo para {model}.")
        if not model or (linked and model.strip().casefold() != linked.strip().casefold()):
            pending.append(f"Rever modelo exato e ficha vinculada ({model} × {linked}).")
    pending.extend(technical_errors(values, cfg, project.connection_type, eng.system_power_kwp,
                                   eng.inverter_power_kw, eng.ac_circuit.available_power_kw,
                                   _estimated_unbalance_a(project, cfg.model_dump())))
    pending.extend(rateio_errors(cfg, source.client_document, source.uc_number))
    pending.extend(f.title for f in (*eng.blockers, *eng.pronto_blockers))
    # Somente os avisos explicitamente cobertos pela revisão podem ser resolvidos pelo RT.
    resolutions = {
        "TECHNICAL_PROFILE": values.get("neo_quitacao") is True,
        "INMETRO_DOCS": sum(k.startswith(("Anexos/neo_registro_", "Anexos/neo_ficha_")) for k in index) == 4,
        "BT_ENTRY": entry and not entry.errors and values.get("neo_ordem") and values.get("neo_diagrama"),
    }
    for check in checklist:
        if valid and check.status == "warning" and resolutions.get(check.code):
            check.status = "ok"
            check.detail += " · Conferência humana registrada em " + recorded["at"]
        if check.status != "ok":
            pending.append(check.title)
    status["neo_pending"] = list(dict.fromkeys(pending))
    if not pending and not status["bloqueios_exportacao"]:
        status.update(apto_para_protocolo=True, status_desenho="Completo revisado pelo RT",
                      status_assinatura="Conferência humana registrada. Originais no ZIP.")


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
