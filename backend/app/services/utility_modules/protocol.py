"""Validação comum de protocolo e controle polimórfico das saídas dos projetos."""
from __future__ import annotations

from fastapi import HTTPException

from app.services.utility_modules import code_for
from app.services.concessionarias_rules import (
    requires_utility_review,
    resolve_utility_key,
)

from . import REVIEW_REQUIRED, module_for


def require_utility(project) -> None:
    if requires_utility_review(project.utility_company):
        raise HTTPException(422, REVIEW_REQUIRED)


def require_export(dossier) -> None:
    if dossier.bloqueios_exportacao:
        raise HTTPException(422, "Exportação bloqueada. " + " ".join(dossier.bloqueios_exportacao))


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def cad_errors(project, module, slug, config, layout, entry, override) -> list[str]:
    if requires_utility_review(project.utility_company):
        return [REVIEW_REQUIRED]
    owner = module_for(resolve_utility_key(project.utility_company))
    if override and requires_utility_review(override) and override != "UNIVERSAL_ABNT":
        return [REVIEW_REQUIRED]
    if not (owner or module):
        return []
    if override and resolve_utility_key(override) != resolve_utility_key(project.utility_company):
        if owner and getattr(owner, "STRICT_STUDY_BLOCKING", False):
            return ["Selecione a distribuidora no projeto antes de exportar este desenho."]
        return []
    if not module:
        if owner and getattr(owner, "STRICT_STUDY_BLOCKING", False):
            return ["Sem módulo normativo para o desenho."]
        return []
    strict = getattr(module, "STRICT_STUDY_BLOCKING", False)
    code = code_for(module, slug)
    errors: list[str] = []
    if strict:
        errors.extend(module.scope_errors(project, code, config))
        errors.extend(module.entry_errors(config))
        if not layout.render:
            errors.append(module.ID + " · desenho fora do escopo validado. " + module.SCOPE["estudo"])
    elif hasattr(module, "severe_cad_errors"):
        errors.extend(module.severe_cad_errors(project, code, config, layout))
    if entry:
        errors.extend(module.ENTRY_REFERENCE + " · " + item for item in entry.errors)
    elif (
        strict
        and config.get("grid_voltage")
        and (project.sizing_details or {}).get("breaker_specification")
        and (project.sizing_details or {}).get("nominal_voltage_v")
    ):
        # Uma base universal não pode mascarar uma infração elétrica no projeto.
        from app.services.bt_entry import review_entry

        review = review_entry(project, slug, config)
        errors.extend(module.ENTRY_REFERENCE + " · " + item for item in review.errors)
    sizing = project.sizing_details or {}
    for alert in (sizing.get("bom") or {}).get("alerts", []):
        if alert["level"] == "error":
            errors.append(module.ID + " · " + alert["message"])
    return _dedupe(errors)


def protocol_status(project, module, slug, cfg, layout, entry, supported, site, checks) -> dict:
    """
    Calcula o estado de protocolo e bloqueios de exportação de forma transversal para TODOS os grupos.
    - Erro grave (violação objetiva de norma) bloqueia exportação em qualquer grupo citando norma/item.
    - `apto_para_protocolo` só é True quando não há erros, avisos, templates ausentes, pendências ou revisão visual pendente.
    - A localização SIRGAS2000 precisa estar confirmada no mapa, sem divergências.
    """
    from app.services.location import confirmed

    pending = requires_utility_review(project.utility_company)
    errors: list[str] = [REVIEW_REQUIRED] if pending else []
    status: dict = {
        "revisao_distribuidora_pendente": pending,
        "apto_para_protocolo": False,
        "bloqueios_exportacao": errors,
        "status_desenho": "validação pendente",
    }

    if module:
        code = code_for(module, slug)
        strict = getattr(module, "STRICT_STUDY_BLOCKING", False)
        reviewed = (layout.spec or {}).get("revisao_visual_humana") is True
        status.update(
            modulo_normativo=module.ID,
            sigla_distribuidora=code,
            entregaveis=module.DELIVERABLES,
            alertas_normativos=module.notices(code),
            redes_disponiveis=module.available_grids(code),
            status_assinatura=module.ICP,
        )
        if supported and layout.render:
            status["status_desenho"] = "revisão visual registrada" if reviewed else "estudo conforme norma"
        elif strict:
            errors.append(module.ID + " · prancha A1 pendente para esta combinação. " + module.SCOPE["estudo"])
        else:
            status["status_desenho"] = "fora do escopo declarado" if not layout.render else "estudo conforme norma"

        cfg_dict = cfg.model_dump()
        if strict:
            errors.extend(module.scope_errors(project, code, cfg_dict))
            errors.extend(module.document_errors(project, cfg, site, status))
            if entry is None:
                errors.append(module.ID + " · validação de entrada indisponível.")
            errors.extend(f"{module.ID} · {item.title}. {item.detail}" for item in checks if item.status == "error")
        else:
            if hasattr(module, "severe_errors"):
                errors.extend(module.severe_errors(project, code, cfg_dict, entry, checks))
            if hasattr(module, "document_errors"):
                errors.extend(module.document_errors(project, cfg, site, status))

        status["bloqueios_exportacao"] = _dedupe(errors)
        status["apto_para_protocolo"] = bool(
            not getattr(module, "FORCE_STUDY_ONLY", False)
            and not status["bloqueios_exportacao"]
            and confirmed(project)
            and not confirmed(project)["warnings"]
            and entry
            and not entry.errors
            and not entry.warnings
            and supported
            and reviewed
            and all(item.status == "ok" for item in checks)
            and all(value == "oficial" for value in status["entregaveis"].values())
            and not status["status_assinatura"]
        )
    else:
        # Mesmo sem módulo dedicado, violações graves de norma elétrica/potência/rateio bloqueiam exportação citando a norma.
        # Faltas cadastrais (ex.: perfil RT incompleto) seguem como pendência bloqueando o modo "pronto", sem impedir rascunho de estudo.
        severe_codes = {"POWER_LIMIT", "ELECTRICAL_NORMS", "MPPT_CURRENT", "CREDIT_ALLOCATION", "BT_ENTRY"}
        for item in checks:
            if item.status == "error" and (item.code in severe_codes or item.code.startswith("BOM_")):
                errors.append(f"REN ANEEL 1.000/2021 / ABNT NBR 16690 · {item.title}. {item.detail}")
        status["bloqueios_exportacao"] = _dedupe(errors)
        status["apto_para_protocolo"] = False

    return status
