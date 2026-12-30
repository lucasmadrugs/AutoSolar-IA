"""Concorrência otimista, idempotência de retry e detecção de conflitos por seção/campo para projetos."""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, NoReturn

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.core.auth import CurrentIntegradorContext
from app.models.integrador import Usuario
from app.models.project import Project
from app.models.project_mutation import ProjectMutationReceipt

MUTATION_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
ALLOWED_ETAPAS = frozenset({
    "visao_geral",
    "cliente_uc",
    "equipamentos",
    "rt_art",
    "documentos_concessionaria",
    "diagramas",
    "revisao_final",
    "dossie",
    "proposta",
})
MAX_RECEIPTS_PER_PROJECT = 100

SECTION_LABELS: dict[str, str] = {
    "cliente_uc": "Cliente e UC",
    "equipamentos": "Equipamentos e dimensionamento",
    "rt_art": "RT e ART/TRT",
    "documentos_concessionaria": "Documentos da concessionária",
    "diagramas": "Diagramas elétricos",
    "proposta": "Proposta comercial",
    "revisao_final": "Revisão final",
    "visao_geral": "Visão geral / CRM",
    "duplicacao": "Duplicação de projeto",
    "projeto": "Dados do projeto",
}


@dataclass(frozen=True)
class ConcurrencyInput:
    versao_base: int | None
    mutation_id: str | None
    draft_mode: bool
    draft_etapa: str | None
    draft_subetapa: str | None


def _parse_version_header(raw: str | None) -> int | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    if cleaned.startswith("W/"):
        cleaned = cleaned[2:].strip()
    if len(cleaned) >= 2 and cleaned[0] == '"' and cleaned[-1] == '"':
        cleaned = cleaned[1:-1].strip()
    if not cleaned.isdigit():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cabeçalho de versão do projeto inválido (esperado inteiro positivo).",
        )
    value = int(cleaned)
    if value < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A versão base do projeto deve ser maior ou igual a 1.",
        )
    return value


def _parse_mutation_id(raw: str | None) -> str | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    if not MUTATION_ID_RE.fullmatch(cleaned):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Identificador de mutação (X-Mutation-Id) inválido.",
        )
    return cleaned


def extract_concurrency_context(
    request: Request,
    *,
    body_versao_base: int | None = None,
    body_mutation_id: str | None = None,
    body_draft_mode: bool = False,
) -> ConcurrencyInput:
    """Lê versão base, idempotência, modo rascunho e etapa/subetapa atual de headers ou body."""
    header_ver = _parse_version_header(
        request.headers.get("X-Project-Version") or request.headers.get("If-Match")
    )
    if header_ver is not None and body_versao_base is not None and header_ver != body_versao_base:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Versão base divergente entre cabeçalho e corpo da requisição.",
        )
    versao_base = header_ver if header_ver is not None else body_versao_base
    if versao_base is not None and versao_base < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A versão base do projeto deve ser maior ou igual a 1.",
        )

    header_mut = _parse_mutation_id(
        request.headers.get("X-Mutation-Id") or request.headers.get("X-Idempotency-Key")
    )
    body_mut = _parse_mutation_id(body_mutation_id)
    if header_mut is not None and body_mut is not None and header_mut != body_mut:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Identificador de mutação divergente entre cabeçalho e corpo da requisição.",
        )
    mutation_id = header_mut or body_mut

    draft_header = (request.headers.get("X-Autosave-Draft") or "").strip().lower()
    draft_mode = bool(body_draft_mode or draft_header in ("1", "true", "sim", "yes"))

    raw_etapa = (request.headers.get("X-Draft-Etapa") or "").strip()
    draft_etapa = raw_etapa if raw_etapa in ALLOWED_ETAPAS else None

    raw_sub = request.headers.get("X-Draft-Subetapa")
    draft_subetapa = raw_sub.strip()[:80] if isinstance(raw_sub, str) and raw_sub.strip() else None

    return ConcurrencyInput(
        versao_base=versao_base,
        mutation_id=mutation_id,
        draft_mode=draft_mode,
        draft_etapa=draft_etapa,
        draft_subetapa=draft_subetapa,
    )


def compute_payload_sha256(section: str, payload_obj: Any) -> str:
    """Hash determinístico usado apenas para validar replay idempotente sem gravar PII."""
    raw = json.dumps(
        {"section": section, "payload": payload_obj},
        sort_keys=True,
        ensure_ascii=False,
        default=str,
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def lookup_updated_by_name(db: Session, integrador_id: str, usuario_id: str | None) -> str | None:
    """Resolve o nome do autor sempre dentro do mesmo integrador (sem vazamento cross-tenant)."""
    if not usuario_id:
        return None
    name = db.scalar(
        select(Usuario.nome).where(
            Usuario.id == usuario_id,
            Usuario.integrador_id == integrador_id,
        )
    )
    return str(name).strip() if name else None


def set_version_headers(response: Response, project: Project, *, replayed: bool = False) -> None:
    response.headers["X-Project-Version"] = str(project.versao)
    response.headers["ETag"] = f'"{project.versao}"'
    if replayed:
        response.headers["X-Idempotent-Replay"] = "true"


def raise_version_conflict(
    db: Session,
    project: Project,
    ctx: CurrentIntegradorContext,
    *,
    base_version: int,
    requested_section: str,
    requested_fields: list[str],
    current_field_reader: Callable[[Project, list[str]], dict[str, Any]] | None = None,
) -> NoReturn:
    """Monta HTTP 409 estruturado sem vazar PII desnecessária ou dados de outra empresa."""
    req_fields = sorted({f for f in requested_fields if f})
    receipts = db.scalars(
        select(ProjectMutationReceipt)
        .where(
            ProjectMutationReceipt.integrador_id == ctx.integrador_id,
            ProjectMutationReceipt.project_id == project.id,
            ProjectMutationReceipt.resulting_version > base_version,
        )
        .order_by(ProjectMutationReceipt.resulting_version.asc())
    ).all()

    covered_versions = {r.resulting_version for r in receipts}
    changed_fields_since_base: set[str] = set()
    for r in receipts:
        for field in r.changed_fields or []:
            if isinstance(field, str) and field:
                changed_fields_since_base.add(field)

    if base_version < project.versao:
        expected_versions = set(range(base_version + 1, project.versao + 1))
        gap_uncovered = not expected_versions.issubset(covered_versions)
    else:
        gap_uncovered = True

    if gap_uncovered:
        for field in project.last_saved_fields or []:
            if isinstance(field, str) and field:
                changed_fields_since_base.add(field)

    last_section = project.last_saved_section or "projeto"
    same_section = last_section == requested_section
    overlapping = sorted(set(req_fields) & changed_fields_since_base)
    if gap_uncovered and same_section and req_fields:
        # Conservador: quando há lacuna de histórico na mesma seção, evita sobrescrita silenciosa.
        overlapping = sorted(set(overlapping) | set(req_fields))

    pode_reaplicar = bool(req_fields) and not gap_uncovered and len(overlapping) == 0
    valores_conflitantes: dict[str, Any] = {}
    if overlapping and current_field_reader is not None:
        raw_values = current_field_reader(project, overlapping)
        valores_conflitantes = {k: raw_values.get(k) for k in overlapping if k in raw_values}

    updated_by_name = lookup_updated_by_name(db, ctx.integrador_id, project.updated_by) or "Outro usuário da equipe"
    updated_at_iso = (
        project.updated_at.astimezone(timezone.utc).isoformat()
        if project.updated_at and project.updated_at.tzinfo
        else (project.updated_at.replace(tzinfo=timezone.utc).isoformat() if project.updated_at else "")
    )
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "VERSION_CONFLICT",
            "message": f"Este projeto foi alterado por {updated_by_name} antes do seu salvamento.",
            "versao_base": base_version,
            "versao_atual": project.versao,
            "updated_by": project.updated_by,
            "updated_by_name": updated_by_name,
            "updated_at": updated_at_iso,
            "secao_alterada": last_section,
            "secao_alterada_label": SECTION_LABELS.get(last_section, "Dados do projeto"),
            "campos_alterados": sorted(changed_fields_since_base),
            "secao_requisitada": requested_section,
            "mesma_secao": same_section,
            "campos_em_conflito": overlapping,
            "pode_reaplicar_automaticamente": pode_reaplicar,
            "valores_atuais_conflitantes": valores_conflitantes,
        },
    )


def check_concurrency_or_replay(
    db: Session,
    project: Project,
    ctx: CurrentIntegradorContext,
    *,
    cc: ConcurrencyInput,
    section: str,
    requested_fields: list[str],
    payload_sha256: str,
    current_field_reader: Callable[[Project, list[str]], dict[str, Any]] | None = None,
) -> ProjectMutationReceipt | None:
    """
    Exige posse validada previamente (get_owned_project_or_403).
    1) Verifica idempotência por mutation_id;
    2) Exige versão base (428);
    3) Compara versão base vs versão atual (409 estruturado).
    """
    if cc.mutation_id:
        receipt = db.scalar(
            select(ProjectMutationReceipt).where(
                ProjectMutationReceipt.integrador_id == ctx.integrador_id,
                ProjectMutationReceipt.project_id == project.id,
                ProjectMutationReceipt.mutation_id == cc.mutation_id,
            )
        )
        if receipt is not None:
            if receipt.payload_sha256 != payload_sha256 or receipt.section != section:
                raise HTTPException(
                    status_code=422,
                    detail="Identificador de mutação reutilizado com conteúdo diferente.",
                )
            return receipt

    if cc.versao_base is None:
        raise HTTPException(
            status_code=status.HTTP_428_PRECONDITION_REQUIRED,
            detail={
                "code": "VERSION_REQUIRED",
                "message": "Versão base do projeto obrigatória (envie X-Project-Version, If-Match ou versao_base).",
            },
        )

    if project.versao != cc.versao_base:
        raise_version_conflict(
            db,
            project,
            ctx,
            base_version=cc.versao_base,
            requested_section=section,
            requested_fields=requested_fields,
            current_field_reader=current_field_reader,
        )
    return None


def precheck_version_only(
    db: Session,
    project: Project,
    ctx: CurrentIntegradorContext,
    *,
    cc: ConcurrencyInput,
    section: str,
    requested_fields: list[str],
    payload_sha256: str,
) -> ProjectMutationReceipt | None:
    """Pré-checagem leve antes de I/O remoto (evita mover/subir arquivos com versão vencida)."""
    return check_concurrency_or_replay(
        db,
        project,
        ctx,
        cc=cc,
        section=section,
        requested_fields=requested_fields,
        payload_sha256=payload_sha256,
        current_field_reader=None,
    )


def finalize_project_mutation(
    db: Session,
    project: Project,
    ctx: CurrentIntegradorContext,
    *,
    cc: ConcurrencyInput,
    section: str,
    changed_fields: list[str],
    payload_sha256: str,
    current_field_reader: Callable[[Project, list[str]], dict[str, Any]] | None = None,
) -> None:
    """
    Atualiza metadados da mutação, força bump atômico via version_id_col,
    registra recibo sem PII e poda o histórico para manter até 100 recibos/projeto.
    """
    base_version = cc.versao_base if cc.versao_base is not None else int(project.versao)
    now = datetime.now(timezone.utc)
    if project.updated_at is not None:
        prev = project.updated_at if project.updated_at.tzinfo else project.updated_at.replace(tzinfo=timezone.utc)
        if now <= prev:
            now = prev + timedelta(microseconds=1)

    normalized_fields = sorted({f for f in changed_fields if f})
    project.updated_by = ctx.usuario_id
    project.last_saved_section = section
    project.last_saved_fields = normalized_fields
    project.updated_at = now
    if cc.draft_etapa:
        project.draft_etapa = cc.draft_etapa
    if cc.draft_subetapa is not None:
        project.draft_subetapa = cc.draft_subetapa

    try:
        db.flush()
    except StaleDataError:
        db.rollback()
        fresh = db.scalar(
            select(Project).where(
                Project.id == project.id,
                Project.integrador_id == ctx.integrador_id,
            )
        )
        if fresh is None:
            raise HTTPException(status_code=404, detail="Projeto não encontrado.")
        raise_version_conflict(
            db,
            fresh,
            ctx,
            base_version=base_version,
            requested_section=section,
            requested_fields=normalized_fields,
            current_field_reader=current_field_reader,
        )

    receipt_mutation_id = cc.mutation_id or f"auto-{uuid.uuid4()}"
    db.add(
        ProjectMutationReceipt(
            id=str(uuid.uuid4()),
            integrador_id=ctx.integrador_id,
            project_id=project.id,
            usuario_id=ctx.usuario_id,
            mutation_id=receipt_mutation_id,
            section=section,
            base_version=base_version,
            resulting_version=int(project.versao),
            payload_sha256=payload_sha256,
            changed_fields=normalized_fields,
            created_at=now,
        )
    )
    db.flush()

    # Poda incremental de recibos antigos mantendo os últimos MAX_RECEIPTS_PER_PROJECT.
    old_ids = db.scalars(
        select(ProjectMutationReceipt.id)
        .where(
            ProjectMutationReceipt.integrador_id == ctx.integrador_id,
            ProjectMutationReceipt.project_id == project.id,
        )
        .order_by(ProjectMutationReceipt.resulting_version.desc())
        .offset(MAX_RECEIPTS_PER_PROJECT)
    ).all()
    if old_ids:
        db.execute(delete(ProjectMutationReceipt).where(ProjectMutationReceipt.id.in_(old_ids)))


def persist_draft_navigation_without_bump(
    db: Session,
    project: Project,
    ctx: CurrentIntegradorContext,
    *,
    etapa_atual: str | None,
    subetapa_atual: str | None,
    new_hom_cfg: dict[str, Any],
    subetapa_informada: bool = False,
) -> None:
    """Persiste etapa/subetapa atual sem incrementar project.versao (navegação não gera conflito).

    ``subetapa_informada`` (fields_set do payload) distingue omitir a
    subetapa (preserva a atual) de enviar null explícito (limpa a atual);
    sem isso, navegar para uma etapa sem subetapa ressuscitava a antiga.
    """
    values: dict[str, Any] = {"homologation_config": new_hom_cfg}
    if etapa_atual is not None:
        values["draft_etapa"] = etapa_atual
    if subetapa_informada:
        values["draft_subetapa"] = subetapa_atual
    db.execute(
        update(Project.__table__)
        .where(
            Project.__table__.c.id == project.id,
            Project.__table__.c.integrador_id == ctx.integrador_id,
        )
        .values(**values)
    )
    # Atualiza atributos em memória sem marcar como dirty para evitar StaleDataError.
    db.commit()
    db.refresh(project)


def persist_homologation_bookkeeping_without_bump(
    db: Session,
    project: Project,
    new_hom_cfg: dict[str, Any],
    *,
    refresh: bool = True,
) -> None:
    """Persiste metadados internos de homologation_config (reservas/filas/fingerprints) sem incrementar project.versao."""
    db.execute(
        update(Project.__table__)
        .where(
            Project.__table__.c.id == project.id,
            Project.__table__.c.integrador_id == project.integrador_id,
        )
        .values(homologation_config=new_hom_cfg)
    )
    db.commit()
    if refresh:
        db.refresh(project)


def persist_artifact_fingerprint_without_bump(
    db: Session,
    project: Project,
    new_hom_cfg: dict[str, Any],
) -> None:
    """Grava fingerprint de PDF/ZIP gerado sem incrementar project.versao."""
    persist_homologation_bookkeeping_without_bump(db, project, new_hom_cfg)
