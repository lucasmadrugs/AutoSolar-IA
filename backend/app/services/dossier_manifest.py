"""Construtor do manifesto verificável do dossiê (00_Manifesto_Dossie.json)."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.services.ess_review import build_ess_review, effective_pronto
from app.services.dossier_crosscheck import CrossCheckReport
from app.services.engineering_validations import NORMATIVE_SOURCES

from app.services.portal_upload_precheck import precheck_portal_upload
from app.services.utility_modules.protocol import STUDY_REASON, supports_ready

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
    sigla = str(getattr(dossier, "sigla_distribuidora", "") or "")
    if sigla in ("CPFL-P", "CPFL-PIR", "CPFL-SC"):
        from app.services.utility_modules.cpfl_gd.validation import CPFL_STUDY_PENDING_REASON
        reasons.append(CPFL_STUDY_PENDING_REASON)
    elif sigla == "RGE":
        from app.services.utility_modules.cpfl_gd.validation import RGE_STUDY_PENDING_REASON
        reasons.append(RGE_STUDY_PENDING_REASON)
    elif not report and not supports_ready(getattr(project, "utility_company", ""), sigla):
        reasons.append(STUDY_REASON)
    if not crosscheck.passed or not crosscheck.checked_fields_count or crosscheck.divergences:
        reasons.append("CROSSCHECK · Conferência cruzada incompleta ou divergente")
        reasons.extend(f"{d.field} · {d.value_a} × {d.value_b}" for d in crosscheck.divergences)
    reasons.extend(f"STALE_{key.upper()} · Regere o artefato" for key in stale)
    return list(dict.fromkeys(reasons))


def review_record(dossier):
    record = (dossier.neo_review or {}).get("record")
    return {key: record[key] for key in ("digest", "at", "actor")} if record else None


_INTERNAL_STUDY_WARNING = "USO INTERNO — ESTUDO NÃO COMPARTILHÁVEL PARA PROTOCOLO."
_PII_DIVERGENCE_FIELDS = frozenset(
    {"client_name", "client_document", "uc_number", "installation_address", "art_rt", "coordinates", "beneficiaries"}
)


def _safe_manifest_filename(name: str) -> str:
    if name.startswith("Anexos/"):
        parts = name.split("/")
        if len(parts) >= 2 and parts[1]:
            return f"Anexos/{parts[1]}"
    return name


def export_manifest(manifest):
    """Somente o pacote conferido da Elektro pode sair da revisão interna."""

    templates = manifest.get("templates") or {}
    is_ready = manifest.get("export_mode") == "pronto" and not manifest.get("readiness_reasons")
    eligible = supports_ready(manifest.get("utility_company"), templates.get("code"))
    if eligible and is_ready and manifest.get("apto_para_protocolo") is True:
        documents = dict(templates.get("documents", {}))
        for item in manifest.get("files", []):
            name = item["filename"]
            key = name.split("/")[1] if name.startswith("Anexos/") else name
            documents[key] = item["sha256"]
        return {
            "portal_upload_precheck": manifest.get("portal_upload_precheck"),
            "review": templates.get("review"),
            "rules": templates.get("version"),
            "sources": {key: source["sha256"] for key, source in (templates.get("sources") or {}).items()},
            "documents": documents,
        }

    safe_files = [
        {
            "filename": _safe_manifest_filename(item["filename"]),
            "sha256": item["sha256"],
            "size_bytes": item["size_bytes"],
        }
        for item in manifest.get("files", [])
    ]
    safe_templates = {
        k: v for k, v in templates.items() if k not in ("documents", "historical")
    }
    if "documents" in templates and isinstance(templates["documents"], dict):
        safe_templates["documents"] = {
            (k.split("/")[1] if k.startswith("Anexos/") else k): v
            for k, v in templates["documents"].items()
        }

    reasons = list(manifest.get("readiness_reasons") or [])
    if not reasons and not eligible:
        reasons.append(STUDY_REASON)
    return {
        "manifest_version": manifest.get("manifest_version"),
        "compartilhavel": False,
        "aviso_interno": _INTERNAL_STUDY_WARNING,
        "export_mode": "estudo",
        "apto_para_protocolo": False,
        "platform_version": manifest.get("platform_version"),
        "engineering_schema_version": manifest.get("engineering_schema_version"),
        "engineering_rules_version": manifest.get("engineering_rules_version"),
        "input_fingerprint": None,
        "project_code": manifest.get("project_code"),
        "utility_company": manifest.get("utility_company"),
        "norm": manifest.get("norm"),
        "templates": safe_templates,
        "equipment": manifest.get("equipment"),
        "readiness_reasons": reasons,
        "alerts": list(manifest.get("alerts") or []),
        "art_trt": manifest.get("art_trt"),
        "ess_review": manifest.get("ess_review"),
        "blockers": manifest.get("blockers"),
        "crosscheck": manifest.get("crosscheck"),
        "portal_upload_precheck": manifest.get("portal_upload_precheck"),
        "approval": {
            "approved_by": "Revisão interna de estudo",
            "declaration": (manifest.get("approval") or {}).get("declaration") or "",
            "generated_at_utc": (manifest.get("approval") or {}).get("generated_at_utc"),
        },
        "files": safe_files,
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

    from app.services.ess_review import is_ess

    # O catálogo elétrico mistura referências comuns e notas específicas da ESS.
    # Não atribuir à distribuidora ativa uma tabela ou planilha de outro recorte.
    ess = is_ess(getattr(project, "utility_company", None))
    uncertainties = []
    for key, meta in NORMATIVE_SOURCES.items():
        if not meta.get("uncertainty"):
            continue
        reference, note = meta["norm_ref"], meta["uncertainty"]
        if not ess:
            if key in {"ess_table5", "dps"}:
                continue
            if key == "grounding":
                reference = "ABNT NBR 5410"
            if key == "gpv_fuse_factor":
                note = "Conferir proteção gPV por MPPT e coordenação com módulo e cabo com o RT."
        uncertainties.append({"rule": key, "uncertainty": note, "norm_ref": reference})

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
            "filename": _safe_manifest_filename(fname),
            "sha256": _sha256_bytes(raw),
            "size_bytes": len(raw),
        }
        for fname, raw in sorted((files_bytes or {}).items())
        if fname != "00_Manifesto_Dossie.json"
    ]

    report = build_ess_review(project, profile, eng, verify_files=files_bytes is not None)
    crosscheck = crosscheck.model_copy(deep=True)
    for divergence in crosscheck.divergences:
        if report or divergence.field in _PII_DIVERGENCE_FIELDS:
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
                    safe_kind = path.split("/")[1] if path.startswith("Anexos/") else path
                    reasons.append(f"Anexo ausente ou alterado · {safe_kind}")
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
    effective_mode = "estudo" if reasons else export_mode
    return {
        "manifest_version": MANIFEST_VERSION,
        "portal_upload_precheck": precheck_portal_upload(
            str(getattr(project, "utility_company", "") or ""), files_index
        ),
        "ess_review": report,
        "art_trt": review,
        "platform_version": settings.app_version,
        "engineering_schema_version": eng.schema_version,
        "engineering_rules_version": eng.rules_version,
        "input_fingerprint": None if (report or effective_mode != "pronto") else eng.input_fingerprint,
        "project_code": getattr(project, "code", ""),
        "utility_company": getattr(project, "utility_company", ""),
        "export_mode": effective_mode,
        "compartilhavel": effective_mode == "pronto" and not reasons,
        "aviso_interno": None if (effective_mode == "pronto" and not reasons) else _INTERNAL_STUDY_WARNING,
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
            "approved_by": "Revisão de estudo" if (report or effective_mode != "pronto") else approved_by or (getattr(profile, "engineer_name", None) if profile else None) or "",
            "declaration": declaration or "",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        },
        "files": files_index,
    }
