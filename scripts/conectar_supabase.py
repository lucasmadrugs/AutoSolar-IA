#!/usr/bin/env python3
"""
Conecta e sincroniza o AutoSolar IA com o Supabase (PostgreSQL + RLS + Supabase Storage Privado).

Recursos:
1. Valida DATABASE_URL (PostgreSQL Supabase — Direct ou Session/Transaction Pooler) e
   SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY (Supabase Storage privado).
2. Inicializa todas as tabelas SQLAlchemy (`init_db`) e aplica de forma idempotente as
   migrations PostgreSQL com Row-Level Security (RLS):
     - backend/migrations/sql/001_multi_tenant_rls_lgpd.sql
     - backend/migrations/sql/002_normas_concessionarias_rls.sql
3. Cria/valida o bucket 100% privado no Supabase Storage (`autosolar-private`, `public=False`).
4. Popula catálogo de equipamentos (55 módulos/inversores), 66 concessionárias, Base Regulatória
   Nacional, regras de projeto e sincroniza TODOS os arquivos validados da Biblioteca Técnica
   (deduplicados por SHA-256 para economizar cota no plano gratuito do Supabase!).
5. Executa verificação ponta a ponta (leitura SQL, confirmação RLS e Signed URL real no Storage).

Uso:
  DATABASE_URL="postgresql://..." SUPABASE_URL="https://xxx.supabase.co" \
  SUPABASE_SERVICE_ROLE_KEY="..." backend/.venv/bin/python scripts/conectar_supabase.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import psycopg
from sqlalchemy import func, select, text

from app.core.ddl_guard import ddl_guard


def _load_env_file_if_present() -> None:
    env_path = BACKEND_DIR / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        k, v = stripped.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ and v:
            os.environ[k] = v


def _raw_psycopg_url(url: str) -> str:
    clean = (url or "").strip()
    if clean.startswith("postgresql+psycopg://"):
        return "postgresql://" + clean.removeprefix("postgresql+psycopg://")
    if clean.startswith("postgres://"):
        return "postgresql://" + clean.removeprefix("postgres://")
    return clean


def apply_sql_migrations(raw_db_url: str) -> list[str]:
    """Aplica os scripts SQL em ordem, sob a mesma confirmação do inicializador."""
    sql_dir = BACKEND_DIR / "migrations" / "sql"
    files = sorted(sql_dir.glob("*.sql"))
    applied: list[str] = []
    with ddl_guard(raw_db_url), psycopg.connect(raw_db_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            for sql_file in files:
                sql_text = sql_file.read_text(encoding="utf-8")
                cur.execute(sql_text)
                applied.append(sql_file.name)
    return applied


def verify_postgres_rls(raw_db_url: str) -> dict[str, Any]:
    with psycopg.connect(raw_db_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version(), current_database(), current_user;")
            ver, dbname, dbuser = cur.fetchone()
            cur.execute(
                """
                SELECT tablename, rowsecurity
                FROM pg_tables
                WHERE schemaname = 'public'
                ORDER BY tablename;
                """
            )
            rls_map = {row[0]: bool(row[1]) for row in cur.fetchall()}
    return {
        "postgres_version": str(ver).split(",")[0],
        "database": dbname,
        "user": dbuser,
        "rls_tables": rls_map,
    }


def sync_biblioteca_to_supabase(
    *,
    skip_storage_upload: bool = False,
    dry_run_check_only: bool = False,
) -> dict[str, Any]:
    _load_env_file_if_present()

    db_url = os.environ.get("DATABASE_URL", "").strip()
    supa_url = os.environ.get("SUPABASE_URL", "").strip()
    supa_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    supa_bucket = os.environ.get("SUPABASE_STORAGE_BUCKET", "autosolar-private").strip() or "autosolar-private"

    if not db_url or db_url.startswith("sqlite"):
        raise RuntimeError(
            "DATABASE_URL PostgreSQL do Supabase não configurada. "
            "Informe a URI do banco Supabase (ex.: postgresql://postgres.<ref>:<senha>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require)."
        )
    if not dry_run_check_only and not skip_storage_upload and (not supa_url or not supa_key):
        raise RuntimeError(
            "SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY são obrigatórias para conectar ao Supabase Storage privado."
        )

    raw_pg = _raw_psycopg_url(db_url)
    if dry_run_check_only:
        return {"modo": "apenas_testar", "postgres": verify_postgres_rls(raw_pg)}
    with ddl_guard(raw_pg):
        return _synchronize(raw_pg, supa_url, supa_key, supa_bucket, skip_storage_upload)


def _synchronize(raw_pg, supa_url, supa_key, supa_bucket, skip_storage_upload):
    # Força o backend a usar Supabase nesta execução
    os.environ["STORAGE_BACKEND"] = "supabase" if (supa_url and supa_key) else "local_private"
    os.environ["SUPABASE_STORAGE_BUCKET"] = supa_bucket

    # Importa módulos do app APÓS configurar env vars para o Settings carregar o Supabase
    from app.core.config import settings
    from app.core.database import SessionLocal, init_db
    from app.models.equipment_document import EquipmentDocument
    from app.models.normas import Concessionaria, NormaConcessionariaDocumento, NormaConcessionariaRegra
    from app.services.equipment_library import ensure_default_equipment_library
    from app.services.normas_seed import ensure_normas_concessionarias_seeded
    from app.services.storage_service import (
        build_norma_storage_key,
        ensure_supabase_storage_bucket,
        generate_signed_download_url,
        put_private_bytes,
        read_private_file_bytes,
    )
    import baixar_normas_publicas as bnp

    if _raw_psycopg_url(settings.database_url) != raw_pg:
        raise RuntimeError("Alvo do backend diverge do destino confirmado. Operação cancelada.")
    verify_postgres_rls(raw_pg)
    bucket_info: dict[str, Any] = {}
    if not skip_storage_upload:
        bucket_info = ensure_supabase_storage_bucket(bucket_name=supa_bucket)

    # 2. Cria tabelas SQLAlchemy + aplica migrations SQL com RLS
    init_db()
    migrations_applied = apply_sql_migrations(raw_pg)
    pg_info = verify_postgres_rls(raw_pg)

    # 3. Seed completo (Equipamentos + 66 Concessionárias + Base Nacional + Regras)
    db = SessionLocal()
    try:
        db.execute(text("SELECT set_config('app.current_user_role', 'admin', false)"))
        equip_count = ensure_default_equipment_library(db)
        seed_stats = ensure_normas_concessionarias_seeded(db)

        # 4. Publica arquivos da Biblioteca no Supabase Storage (deduplicados por SHA-256!)
        manifest_path = REPO_ROOT / "docs" / "auditoria_unifilar" / "download_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        curated_meta = bnp._load_curated_metadata()

        existing_docs = db.execute(
            select(NormaConcessionariaDocumento).where(
                NormaConcessionariaDocumento.tenant_id.is_(None),
            )
        ).scalars().all()
        docs_by_slug_url: dict[tuple[str, str], list[NormaConcessionariaDocumento]] = defaultdict(list)
        docs_by_slug_cat: dict[tuple[str, str], list[NormaConcessionariaDocumento]] = defaultdict(list)
        docs_by_id: dict[str, NormaConcessionariaDocumento] = {}
        for d in existing_docs:
            docs_by_id[d.id] = d
            skey = d.concessionaria_id or "nacional"
            docs_by_slug_cat[(skey, d.categoria)].append(d)
            if d.url_oficial:
                docs_by_slug_url[(skey, d.url_oficial.strip())].append(d)

        # Coleta registros de concessionárias + Base Nacional
        records: list[dict[str, Any]] = list(manifest.get("arquivos_validos", []))
        nacional_dir = REPO_ROOT / "storage" / "normas_brutas" / "nacional"
        if nacional_dir.is_dir():
            for npath in sorted(nacional_dir.glob("*")):
                if not npath.is_file() or npath.name.startswith("."):
                    continue
                nrel = f"storage/normas_brutas/nacional/{npath.name}"
                nraw = npath.read_bytes()
                nval = bnp.validate_binary_payload(nraw, filename_hint=npath.name)
                if not nval["valid"]:
                    continue
                cmeta = curated_meta.get(nrel, {})
                records.append(
                    {
                        "concessionaria_slug": "nacional",
                        "arquivo_relativo": nrel,
                        "nome_arquivo": npath.name,
                        "extensao": nval["ext"],
                        "categorias": cmeta.get("categorias") or ["norma_mmgd"],
                        "titulo": cmeta.get("titulo") or npath.stem,
                        "codigo_norma": cmeta.get("codigo_norma") or "",
                        "revisao": cmeta.get("revisao") or "",
                        "data_publicacao": cmeta.get("data_publicacao") or "",
                        "resumo_exigencias": cmeta.get("resumo_exigencias") or "",
                        "url_origem": cmeta.get("url_oficial") or "",
                        "qtd_paginas": nval["qtd_paginas"],
                        "sha256": hashlib.sha256(nraw).hexdigest(),
                        "target_doc_ids": cmeta.get("target_doc_ids") or [],
                        "status_verificacao": cmeta.get("status_verificacao") or "oficial_verificado",
                    }
                )

        # Deduplicação por SHA-256 no Supabase Storage (evita subir 10x o mesmo PDF no grupo)
        uploaded_key_by_sha: dict[str, str] = {}
        unique_uploads = 0
        dedup_reuses = 0
        total_bytes_uploaded = 0
        updated_rows = 0
        created_rows = 0
        sample_pdf_key: str | None = None
        publish_ns = uuid.UUID("c4d5e6f7-8899-4111-9222-aabbccddeeff")
        now = datetime.now(timezone.utc)

        for rec in ([] if skip_storage_upload else records):
            slug = rec["concessionaria_slug"]
            is_nacional = slug == "nacional"
            rel_path = rec["arquivo_relativo"]
            disk_path = REPO_ROOT / rel_path
            if not disk_path.is_file():
                continue

            cmeta = curated_meta.get(rel_path, {})
            raw_bytes = disk_path.read_bytes()
            sha = rec.get("sha256") or hashlib.sha256(raw_bytes).hexdigest()
            ext = rec.get("extensao", disk_path.suffix.lower()).lower()
            content_type = bnp._MIME_BY_EXT.get(ext, "application/octet-stream")
            formato = bnp._FORMATO_BY_EXT.get(ext, "PDF")
            nome_arquivo = rec["nome_arquivo"]

            if sha in uploaded_key_by_sha:
                storage_key = uploaded_key_by_sha[sha]
                dedup_reuses += 1
            else:
                storage_key = build_norma_storage_key(
                    scope="global",
                    tenant_id=None,
                    concessionaria_slug=slug,
                    stored_filename=nome_arquivo,
                )
                if not skip_storage_upload:
                    put_private_bytes(
                        storage_key=storage_key,
                        raw_bytes=raw_bytes,
                        content_type=content_type,
                    )
                    total_bytes_uploaded += len(raw_bytes)
                    unique_uploads += 1
                    if ext == ".pdf" and sample_pdf_key is None:
                        sample_pdf_key = storage_key
                uploaded_key_by_sha[sha] = storage_key

            url_orig = (cmeta.get("url_oficial") or rec.get("url_origem") or "").strip()
            pages = rec.get("qtd_paginas")
            pages_note = f"{pages} págs. · " if pages else ""
            source_note = cmeta.get("origem_label") or "Validado no cofre Supabase"
            vault_tag = f"{source_note} ({pages_note}SHA-256 {sha[:12]})."

            matched: list[NormaConcessionariaDocumento] = []
            for tid in (cmeta.get("target_doc_ids") or rec.get("target_doc_ids") or []):
                if tid in docs_by_id:
                    matched.append(docs_by_id[tid])
            if not matched and cmeta.get("target_seed_categories"):
                for cat_key in cmeta["target_seed_categories"]:
                    for cand in docs_by_slug_cat.get((slug, cat_key), []):
                        if not cand.storage_key or cand.storage_key == storage_key:
                            matched.append(cand)
            if not matched and url_orig:
                matched = list(docs_by_slug_url.get((slug, url_orig), []))

            if matched:
                for doc in matched:
                    doc.storage_key = storage_key
                    doc.original_filename = nome_arquivo
                    doc.content_type = content_type
                    doc.file_size = len(raw_bytes)
                    doc.formato = formato
                    doc.ultima_verificacao_em = now
                    if cmeta.get("revisao"):
                        doc.revisao = cmeta["revisao"][:80]
                    if cmeta.get("data_publicacao"):
                        doc.data_publicacao = cmeta["data_publicacao"][:40]
                    if cmeta.get("codigo_norma") and not doc.codigo_norma:
                        doc.codigo_norma = cmeta["codigo_norma"][:120]
                    if doc.status_verificacao in {"pendente_upload_manual", "link_portal_sem_pdf"}:
                        doc.status_verificacao = cmeta.get("status_verificacao") or "oficial_verificado"
                    if "SHA-256" not in (doc.observacao_verificacao or ""):
                        doc.observacao_verificacao = f"{(doc.observacao_verificacao or '').strip()} {vault_tag}".strip()
                    updated_rows += 1
            else:
                doc_id = str(uuid.uuid5(publish_ns, f"vault:{slug}:{nome_arquivo}"))
                cats = cmeta.get("categorias") or rec.get("categorias") or ["norma_mmgd"]
                primary_cat = cats[0] if cats[0] in bnp.CATEGORY_LABELS else "norma_mmgd"
                titulo = (cmeta.get("titulo") or rec.get("titulo") or disk_path.stem)[:240]
                codigo_norma = (cmeta.get("codigo_norma") or rec.get("codigo_norma") or "")[:120]
                revisao = (cmeta.get("revisao") or rec.get("revisao") or "")[:80]
                data_pub = (cmeta.get("data_publicacao") or rec.get("data_publicacao") or "")[:40]
                resumo_txt = (
                    cmeta.get("resumo_exigencias")
                    or rec.get("resumo_exigencias")
                    or "Norma técnica ou modelo oficial complementar validado no cofre Supabase."
                )
                target_status = cmeta.get("status_verificacao") or (
                    "oficial_verificado" if (url_orig or cmeta) else "arquivo_proprio"
                )
                existing_extra = docs_by_id.get(doc_id)
                if existing_extra is None:
                    new_doc = NormaConcessionariaDocumento(
                        id=doc_id,
                        tenant_id=None,
                        concessionaria_id=None if is_nacional else slug,
                        categoria=primary_cat,
                        titulo=titulo,
                        codigo_norma=codigo_norma,
                        revisao=revisao,
                        data_publicacao=data_pub,
                        formato=formato,
                        url_oficial=url_orig or None,
                        storage_key=storage_key,
                        original_filename=nome_arquivo,
                        content_type=content_type,
                        file_size=len(raw_bytes),
                        resumo_exigencias=resumo_txt,
                        status_verificacao=target_status,
                        ultima_verificacao_em=now,
                        observacao_verificacao=vault_tag,
                    )
                    db.add(new_doc)
                    docs_by_id[doc_id] = new_doc
                    created_rows += 1
                else:
                    existing_extra.storage_key = storage_key
                    existing_extra.original_filename = nome_arquivo
                    existing_extra.content_type = content_type
                    existing_extra.file_size = len(raw_bytes)
                    existing_extra.formato = formato
                    existing_extra.status_verificacao = target_status
                    existing_extra.ultima_verificacao_em = now
                    existing_extra.observacao_verificacao = vault_tag
                    updated_rows += 1

        db.commit()

        # 5. Verificação final no banco Supabase
        db_counts = {
            "concessionarias": db.execute(select(func.count(Concessionaria.id))).scalar_one(),
            "normas_documentos_total": db.execute(select(func.count(NormaConcessionariaDocumento.id))).scalar_one(),
            "normas_documentos_com_arquivo": db.execute(
                select(func.count(NormaConcessionariaDocumento.id)).where(
                    NormaConcessionariaDocumento.storage_key.is_not(None),
                    NormaConcessionariaDocumento.storage_key != "",
                )
            ).scalar_one(),
            "normas_regras": db.execute(select(func.count(NormaConcessionariaRegra.id))).scalar_one(),
            "equipamentos_biblioteca": db.execute(select(func.count(EquipmentDocument.id))).scalar_one(),
        }
    finally:
        db.close()

    # 6. Smoke test no Supabase Storage (leitura + Signed URL)
    storage_smoke: dict[str, Any] = {"skipped": skip_storage_upload}
    if not skip_storage_upload and sample_pdf_key:
        signed_url, ttl, _ = generate_signed_download_url(
            storage_key=sample_pdf_key,
            integrador_id="global",
            original_filename=Path(sample_pdf_key).name,
            content_type="application/pdf",
        )
        probe_bytes = read_private_file_bytes(sample_pdf_key)
        storage_smoke = {
            "sample_key": sample_pdf_key,
            "signed_url_generated": bool(signed_url and "token=" in signed_url),
            "ttl_seconds": ttl,
            "readback_pdf_valid": bool(probe_bytes and probe_bytes[:5] == b"%PDF-"),
            "readback_bytes": len(probe_bytes or b""),
        }

    return {
        "status": "ok",
        "postgres": pg_info,
        "migrations_applied": migrations_applied,
        "storage_bucket": bucket_info,
        "seed": {
            "equipamentos_catalogo": equip_count,
            **seed_stats,
        },
        "storage_sync": {
            "arquivos_unicos_enviados_sha256": unique_uploads,
            "reaproveitamentos_dedup_grupo": dedup_reuses,
            "total_mb_enviados": round(total_bytes_uploaded / (1024 * 1024), 2),
            "registros_atualizados": updated_rows,
            "registros_criados": created_rows,
        },
        "supabase_db_counts": db_counts,
        "storage_smoke_test": storage_smoke,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Conecta e sincroniza o AutoSolar IA com o Supabase.")
    parser.add_argument(
        "--apenas-testar",
        action="store_true",
        help="Consulta somente o PostgreSQL, sem alterar banco ou Storage.",
    )
    parser.add_argument(
        "--pular-upload-storage",
        action="store_true",
        help="Sincroniza apenas banco PostgreSQL/RLS (sem enviar binários ao Supabase Storage).",
    )
    args = parser.parse_args()
    result = sync_biblioteca_to_supabase(
        skip_storage_upload=args.pular_upload_storage,
        dry_run_check_only=args.apenas_testar,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
