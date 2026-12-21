"""Validação comum de protocolo e controle das saídas dos projetos."""

from fastapi import HTTPException

from app.services.concessionarias_rules import (
    requires_utility_review,
    resolve_utility_key,
)

from . import REVIEW_REQUIRED, module_for


def require_utility(project):
    if requires_utility_review(project.utility_company):
        raise HTTPException(422, REVIEW_REQUIRED)


def require_export(dossier):
    if dossier.bloqueios_exportacao:
        raise HTTPException(422, "Exportação bloqueada. " + " ".join(dossier.bloqueios_exportacao))


def cad_errors(project, module, slug, config, layout, entry, override):
    if requires_utility_review(project.utility_company):
        return [REVIEW_REQUIRED]
    owner = module_for(resolve_utility_key(project.utility_company))
    if override and requires_utility_review(override) and override != "UNIVERSAL_ABNT":
        return [REVIEW_REQUIRED]
    if not (owner or module):
        return []
    if override and resolve_utility_key(override) != resolve_utility_key(project.utility_company):
        return ["Selecione a distribuidora no projeto antes de exportar este desenho."]
    if not module:
        return ["Sem módulo normativo para o desenho."]
    errors = module.scope_errors(project, module.BY_SLUG[slug], config)
    errors.extend(module.entry_errors(config))
    if not layout.render:
        errors.append(module.ID + " · desenho fora do escopo validado. " + module.SCOPE["estudo"])
    if entry:
        errors.extend(module.ENTRY_REFERENCE + " · " + item for item in entry.errors)
    elif (
        config.get("grid_voltage")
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
    return errors


def protocol_status(project, module, slug, cfg, layout, entry, supported, site, checks):
    from app.services.location import confirmed

    pending = requires_utility_review(project.utility_company)
    errors = [REVIEW_REQUIRED] if pending else []
    status = {
        "revisao_distribuidora_pendente": pending,
        "apto_para_protocolo": False,
        "bloqueios_exportacao": errors,
        "status_desenho": "validação pendente",
    }
    if module:
        code = module.BY_SLUG[slug]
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
        else:
            errors.append(module.ID + " · prancha A1 pendente para esta combinação. " + module.SCOPE["estudo"])
        errors.extend(module.scope_errors(project, code, cfg.model_dump()))
        errors.extend(module.document_errors(project, cfg, site, status))
        if entry is None:
            errors.append(module.ID + " · validação de entrada indisponível.")
        errors.extend(f"{module.ID} · {item.title}. {item.detail}" for item in checks if item.status == "error")
        status["apto_para_protocolo"] = bool(
            not errors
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
    return status
