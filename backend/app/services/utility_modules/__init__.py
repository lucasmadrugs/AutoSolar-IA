"""Registro único de módulos normativos declarativos. Seleção por chave ou sigla exata."""
from __future__ import annotations

from typing import Any

from . import cemig, cpfl, edp_sp, enel_sp, energisa, equatorial, neoenergia
from .manifest import ManifestoModulo, build_generic_fallback_manifest

MODULES: tuple[Any, ...] = (energisa, cpfl, enel_sp, edp_sp, neoenergia, cemig, equatorial)


def _build_indexes():
    by_name: dict[str, Any] = {}
    by_code: dict[str, str] = {}
    by_slug: dict[str, Any] = {}
    by_group_id: dict[str, Any] = {}
    for module in MODULES:
        for name, code in module.CODES.items():
            by_name[name] = module
            by_code[code] = name
        for slug in module.BY_SLUG:
            by_slug[slug] = module
        by_group_id[module.ID] = module
    return by_name, by_code, by_slug, by_group_id


BY_NAME, BY_CODE, BY_SLUG, BY_GROUP_ID = _build_indexes()

REVIEW_REQUIRED = (
    "revisao_distribuidora_pendente · Selecione a distribuidora atual do projeto para liberar a exportação."
)


def refresh_registry(modules: tuple[Any, ...] | None = None) -> None:
    """Atualiza os índices internos do registro quando novos módulos são adicionados."""
    global MODULES, BY_NAME, BY_CODE, BY_SLUG, BY_GROUP_ID
    if modules is not None:
        MODULES = modules
    BY_NAME, BY_CODE, BY_SLUG, BY_GROUP_ID = _build_indexes()


def code_for(module, slug):
    from fastapi import HTTPException
    code = module.BY_SLUG.get(slug)
    if not code:
        raise HTTPException(422, "Confira a distribuidora e o módulo de documentos do projeto.")
    return code


def module_for(name: str | None):
    if not name:
        return None
    cleaned = name.strip()
    canonical = BY_CODE.get(cleaned.upper(), cleaned)
    return BY_NAME.get(canonical)


def manifest_for(name: str | None, fallback_rule: Any = None) -> ManifestoModulo | None:
    """Retorna o ManifestoModulo registrado ou um manifesto genérico honesto quando houver fallback_rule."""
    module = module_for(name)
    if module is not None:
        if hasattr(module, "manifest_for_code"):
            return module.manifest_for_code(module.CODES[BY_CODE.get(name.strip().upper(), name.strip())])
        manifest = module.get_manifest()
        if BY_CODE.get(name.strip().upper(), name.strip()) == "Energisa Sul-Sudeste":
            from app.services.ess_review import DEADLINES, PORTAL, STUDY_NOTICE
            manifest = manifest.model_copy(deep=True)
            manifest.identidade.promessa_honesta = STUDY_NOTICE
            manifest.protocolo.prazos_criticos = ["Expectativas de acompanhamento, sem garantia de prazo.", *DEADLINES]
            manifest.protocolo.nomes_esperados.append(PORTAL)
        return manifest
    if fallback_rule is not None:
        return build_generic_fallback_manifest(fallback_rule)
    return None
