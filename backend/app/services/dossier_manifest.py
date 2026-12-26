"""Construtor do manifesto verificável do dossiê (00_Manifesto_Dossie.json)."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.services.ess_review import build_ess_review, effective_pronto
from app.services.dossier_crosscheck import CrossCheckReport
from app.services.engineering_validations import NORMATIVE_SOURCES

MANIFEST_VERSION = "dossier_manifest_v1"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def reject_unsaved_export(mode, override):
    # model_fields_set mantém inclusive campos enviados explicitamente como null.
    if mode == "pronto" and override is not None and (
        override if isinstance(override, dict) else override.model_fields_set
    ):
        from fastapi import HTTPException
        raise HTTPException(422, [
            "CONFIG_NAO_SALVA · Salve as alterações, confira a ART/TRT e refaça a revisão. "
            "O pacote pronto só aceita dados salvos."
        ])


def readiness_reasons(project, profile, dossier, eng, crosscheck, stale=None, *, ess_report=None):
    """Mesma decisão para revisão, manifesto e pacote final."""
    if stale is None:
        from app.services.guided_flow_service import compute_base_fingerprint, _guided_state_raw
        generated = _guided_state_raw(project).get("generated_fingerprints") or {}
        stale = []
        if generated:
            current = compute_base_fingerprint(project, profile)
            stale = [key for key, value in generated.items() if value != current]
    report = ess_report or build_ess_review(project, profile, eng)
    reasons = [f"{f.code} · {f.title}" for f in (*eng.blockers, *effective_pronto(eng, report))]
    if report:
        reasons.append("ESS_ESTUDO · " + report["notice"])
        reasons.extend(f"ESS_RATEIO · {error}" for error in report["allocation_errors"])
        reasons.extend(f"{i['code']} · {i['title']}" for i in report["items"]
                       if not i["confirmed"] and not (i["id"] == "compensacao" and report["allocation_errors"]))
    review = getattr(dossier, "art_review", None) or {}
    if review.get("blocked", True):
        reasons.append("ART/TRT · " + review.get("message", "Confira o documento emitido no conselho."))
    reasons.extend(getattr(dossier, "neo_pending", []) or [])
    reasons.extend(getattr(dossier, "bloqueios_exportacao", []) or [])
    if not getattr(dossier, "apto_para_protocolo", False):
        reasons.append("DOSSIE_NAO_APTO · Dossiê pendente de conferência")
    if not crosscheck.passed or not crosscheck.checked_fields_count or crosscheck.divergences:
        reasons.append("CROSSCHECK · Conferência cruzada incompleta ou divergente")
        reasons.extend(f"{d.field} · {d.value_a} × {d.value_b}" for d in crosscheck.divergences)
    reasons.extend(f"STALE_{key.upper()} · Regere o artefato" for key in stale)
    return list(dict.fromkeys(reasons))


def review_record(dossier):
    record = (dossier.neo_review or {}).get("record")
    return {key: record[key] for key in ("digest", "at", "actor")} if record else None


def export_manifest(manifest):
    """Publicar só provas da revisão. Decisões e diagnósticos são avaliados antes deste filtro."""
    from app.services.utility_modules.neo_gd.profiles import ELEKTRO

    templates = manifest["templates"]
    if templates.get("code") != ELEKTRO or manifest["export_mode"] != "pronto":
        return manifest
    documents = dict(templates.get("documents", {}))
    for item in manifest["files"]:
        # O nome original pode conter dados pessoais. Identificar cada anexo pelo seu campo.
        name = item["filename"]
        key = name.split("/")[1] if name.startswith("Anexos/") else name
        documents[key] = item["sha256"]
    return {
        "review": templates["review"],
        "rules": templates["version"],
        "sources": {key: source["sha256"] for key, source in templates["sources"].items()},
        "documents": documents,
    }


def build_dossier_manifest(
    project: Any,
    profile: Any,
    dossier: Any,
    eng: Any,
    crosscheck: CrossCheckReport,
    *,
    files_bytes: dict[str, bytes] | None = None,
    export_mode: str = "estudo",
    approved_by: str | None = None,
    declaration: str | None = None,
) -> dict[str, Any]:
    """Gera o manifesto estruturado com versões, hashes de templates/saídas, equipamentos, alertas e conferência cruzada."""
    templates: dict[str, Any] = {}
    if "energisa" in str(getattr(project, "utility_company", "") or "").lower():
        try:
            from app.services.utility_modules.energisa_anexos import MANIFEST as ENERGISA_MANIFEST

            templates = {
                "xlsm": ENERGISA_MANIFEST.get("xlsm"),
                "pdf": ENERGISA_MANIFEST.get("pdf"),
                "listas_sha256": ENERGISA_MANIFEST.get("listas_sha256"),
            }
        except Exception:
            templates = {}

    uncertainties = [
        {"rule": key, "uncertainty": meta["uncertainty"], "norm_ref": meta["norm_ref"]}
        for key, meta in NORMATIVE_SOURCES.items()
        if meta.get("uncertainty")
    ]

    from app.services.utility_modules.neo_gd import profiles as neo
    code = getattr(dossier, "sigla_distribuidora", None)
    if code in neo.PROFILES:
        templates = {
            "version": neo.VERSION, "code": code, "portal": neo.PROFILES[code].portal,
            "sources": {k: v for k, v in neo.SOURCES.items() if code == neo.ELEKTRO or k in ("030", "031")},
            "review": review_record(dossier),
        }
        if code == "NEO-BSB":
            templates["historical"] = neo.BRASILIA_MAP

    files_index = [
        {
            "filename": fname,
            "sha256": _sha256_bytes(raw),
            "size_bytes": len(raw),
        }
        for fname, raw in sorted((files_bytes or {}).items())
        if fname != "00_Manifesto_Dossie.json"
    ]

    report = build_ess_review(project, profile, eng, verify_files=files_bytes is not None)
    if report:
        crosscheck = crosscheck.model_copy(deep=True)
        for divergence in crosscheck.divergences:
            # Não reproduzir valores da conferência privada em motivos ou divergências públicas.
            divergence.value_a = divergence.value_b = "valor omitido"
    reasons = readiness_reasons(project, profile, dossier, eng, crosscheck, ess_report=report)
    from app.services.utility_modules.documents import ART

    review = dict(getattr(dossier, "art_review", {}) or {})
    if code == neo.ELEKTRO and files_bytes is None:
        templates["documents"] = {
            path.split("/")[1]: digest for path, digest in (dossier.neo_review or {}).get("documents", {}).items()
        }
        if review.get("sha256"):
            templates["documents"][ART] = review["sha256"]
    if files_bytes is not None:
        if code == neo.ELEKTRO:
            for path, digest in (dossier.neo_review or {}).get("documents", {}).items():
                if _sha256_bytes(files_bytes.get(path, b"")) != digest:
                    reasons.append(f"Anexo ausente ou alterado · {path}")
        original = files_bytes.get(ART)
        if review.get("state") == "conferido" and (
            not original or _sha256_bytes(original) != review.get("sha256")
        ):
            reasons.append("ART/TRT · PDF ausente ou alterado no pacote.")
        review["included"] = bool(original)
    if report:
        report.pop("fingerprint", None)
        for item in report["items"]:
            if evidence := item["evidence"]:
                item["evidence"] = {
                    "kind": evidence["kind"],
                    "present": evidence["present"],
                    "integrity": ("verificado" if evidence["sha256"] else "pendente")
                    if files_bytes is not None else "não verificado nesta consulta",
                }
            for private in ("by", "reference", "actor_name"):
                item.pop(private, None)
    eq = eng.equipment
    return {
        "manifest_version": MANIFEST_VERSION,
        "ess_review": report,
        "art_trt": review,
        "platform_version": settings.app_version,
        "engineering_schema_version": eng.schema_version,
        "engineering_rules_version": eng.rules_version,
        "input_fingerprint": None if report else eng.input_fingerprint,
        "project_code": getattr(project, "code", ""),
        "utility_company": getattr(project, "utility_company", ""),
        "export_mode": "estudo" if reasons else export_mode,
        "readiness_reasons": reasons,
        "apto_para_protocolo": not reasons,
        "norm": {
            "code": getattr(dossier, "norm_code", eng.norm_ref),
            "revision": getattr(dossier, "modulo_normativo", None) or eng.norm_ref,
            "uncertainties": uncertainties,
        },
        "templates": templates,
        "equipment": {
            "module": {
                "model": eq.module_model,
                "doc_id": eq.module_doc_id,
                "has_datasheet": eq.module_has_datasheet,
                "has_inmetro": eq.module_has_inmetro,
                "inmetro_registry": eq.module_inmetro_registry,
                "inmetro_status": eq.module_inmetro_status,
            },
            "inverter": {
                "model": eq.inverter_model,
                "doc_id": eq.inverter_doc_id,
                "has_datasheet": eq.inverter_has_datasheet,
                "has_inmetro": eq.inverter_has_inmetro,
                "inmetro_registry": eq.inverter_inmetro_registry,
                "inmetro_status": eq.inverter_inmetro_status,
            },
        },
        "alerts": [f.model_dump() for f in (eng.alerts or [])],
        "blockers": {
            "hard_blockers": [f.model_dump() for f in (eng.blockers or [])],
            "pronto_blockers": [f.model_dump() for f in effective_pronto(eng, report)],
            "export_blockers": list(getattr(dossier, "bloqueios_exportacao", []) or []),
        },
        "crosscheck": crosscheck.model_dump(),
        "approval": {
            "approved_by": "Revisão de estudo" if report else approved_by or (getattr(profile, "engineer_name", None) if profile else None) or "",
            "declaration": declaration or "",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        },
        "files": files_index,
    }
