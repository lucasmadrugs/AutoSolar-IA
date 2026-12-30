"""Verificações sem imprimir linhas, chaves de objetos ou valores de negócio."""
from types import SimpleNamespace

from psycopg import sql


class Failure(RuntimeError):
    """Somente códigos fixos e contagens podem ir para o operador."""


# Predicados de anomalia. Tabelas vazias (por exemplo, nenhum convite) são válidas.
CHECKS = {
    "audit_logs": "acao IS NULL OR acao = ''",
    "integradores": "id IS NULL OR id = ''",
    "user_mfa": "NOT EXISTS (SELECT FROM public.usuarios u WHERE u.id = t.usuario_id)",
    "usuarios": "NOT EXISTS (SELECT FROM public.integradores i WHERE i.id = t.integrador_id)",
    "clientes": "NOT EXISTS (SELECT FROM public.integradores i WHERE i.id = t.integrador_id)",
    "technical_profiles": "NOT EXISTS (SELECT FROM public.integradores i WHERE i.id = t.integrador_id)",
    "projects": "NOT EXISTS (SELECT FROM public.integradores i WHERE i.id = t.integrador_id)",
    "propostas": """NOT EXISTS (SELECT FROM public.projects p
                    WHERE p.id = t.project_id AND p.integrador_id = t.integrador_id)""",
    "project_attachments": """coalesce(nullif(storage_key,''),file_url,'') = '' OR NOT EXISTS (SELECT FROM public.projects p
                              WHERE p.id = t.project_id AND p.integrador_id = t.integrador_id)""",
    "admin_crm_cards": "NOT EXISTS (SELECT FROM public.usuarios u WHERE u.id = t.owner_id)",
    "admin_crm_events": """NOT EXISTS (SELECT FROM public.admin_crm_cards c WHERE c.id = t.card_id)
                           OR NOT EXISTS (SELECT FROM public.usuarios u WHERE u.id = t.author_id)""",
    "entitlement_ledger_events": "event_type IS NULL OR event_type = ''",
    "project_identity_snapshots": """entitlement_event_id IS NOT NULL AND NOT EXISTS
        (SELECT FROM public.entitlement_ledger_events e WHERE e.id = t.entitlement_event_id)""",
    "entitlement_consumption_signals": """NOT EXISTS
        (SELECT FROM public.entitlement_ledger_events e WHERE e.id = t.entitlement_event_id)""",
    "extraction_ledger_events": "file_size_bytes IS NULL OR file_size_bytes < 0",
    "beta_invites": """NOT EXISTS (SELECT FROM public.usuarios u WHERE u.id = t.created_by)
                      OR (used_at IS NOT NULL AND company_id IS NULL)""",
    "beta_interest": "NOT EXISTS (SELECT FROM public.admin_crm_cards c WHERE c.id = t.card_id)",
}
STORAGE_TABLES = {"equipment_documents", "bom_catalogo_itens", "normas_concessionaria_documentos"}


def inspect_database(db):
    rows = db.execute("""
        SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
          (SELECT count(*) FROM pg_policy p WHERE p.polrelid=c.oid),
          (SELECT count(*) FROM pg_trigger g WHERE g.tgrelid=c.oid AND NOT g.tgisinternal
             AND g.tgenabled IN ('O','A'))
        FROM pg_class c WHERE c.relnamespace='public'::regnamespace AND c.relkind IN ('r','p')
    """)
    security = {name: flags for name, *flags in rows}
    for table in sorted(CHECKS.keys() | STORAGE_TABLES):
        if table not in security:
            raise Failure(f"TABLE_MISSING:{table}")
        if not security[table][0] or not security[table][2]:
            raise Failure(f"RLS:{table}")
    counts = {}
    for table in sorted(security):
        name = sql.Identifier("public", table)
        counts[table] = db.execute(sql.SQL("SELECT count(*) FROM {}").format(name)).fetchone()[0]
        if table in CHECKS:
            query = sql.SQL("SELECT EXISTS (SELECT FROM {} t WHERE {})").format(name, sql.SQL(CHECKS[table]))
            if db.execute(query).fetchone()[0]:
                raise Failure(f"BUSINESS:{table}")
    return {"tables": counts, "security": security}


def check_references(db, objects):
    # Importação tardia: o processo de backup não precisa da chave LGPD.
    from app.core.config import settings
    from app.core.security_crypto import EncryptedJSON, decrypt_sensitive, is_encrypted_value
    from app.services.attachment_retention import collect_all_project_file_refs
    from app.services.storage_service import extract_storage_key_from_ref

    refs = set()

    def require_key(value):
        if isinstance(value, str) and is_encrypted_value(value) and not settings.lgpd_encryption_key:
            raise Failure("LGPD_KEY_REQUIRED")

    def add(value):
        if not value:
            return
        require_key(value)
        value = decrypt_sensitive(value)
        key = extract_storage_key_from_ref(value)
        if key:
            refs.add(key)
        elif value.startswith("/uploads/") or "/storage/asset" in value:
            raise Failure("LEGACY_OR_INVALID_REF")

    for (value,) in db.execute("""
        SELECT coalesce(nullif(storage_key,''),file_url) FROM public.project_attachments
        UNION ALL SELECT logo_url FROM public.technical_profiles
        UNION ALL SELECT signature_url FROM public.technical_profiles
        UNION ALL SELECT storage_key FROM public.normas_concessionaria_documentos
        UNION ALL SELECT datasheet_url FROM public.equipment_documents
        UNION ALL SELECT inmetro_url FROM public.equipment_documents
        UNION ALL SELECT datasheet_url FROM public.bom_catalogo_itens
    """):
        add(value)
    for (value,) in db.execute("SELECT homologation_config FROM public.projects"):
        require_key(value)
        config = EncryptedJSON().process_result_value(value, None)
        for _, ref in collect_all_project_file_refs(SimpleNamespace(homologation_config=config)):
            add(ref)
    missing, extra = len(refs - objects), len(objects - refs)
    if missing or extra:
        raise Failure(f"ORPHANS:missing={missing},extra={extra}")


def check_runtime(connection):
    from app.core import database

    previous = database._runtime_schema_status  # O getter converte ausência em status saudável.
    try:
        status = database.refresh_postgres_schema_status(connection)
        if not status.crm_ready:
            raise Failure("SCHEMA_011")
        if not status.entitlements_ready:
            raise Failure("SCHEMA_012")
        if not status.beta_ready:
            raise Failure("SCHEMA_013")
        if not status.mfa_ready:
            raise Failure("SCHEMA_015")
        return ["011", "012", "013", "015"]
    finally:
        database.set_runtime_schema_status(previous)


def check_encryption(root, keys):
    from app.core.config import settings
    from app.services.storage_service import FILE_PREFIX, _open_file
    from cryptography.fernet import InvalidToken

    for key in keys:
        with (root / key).open("rb") as stream:
            if stream.read(len(FILE_PREFIX)) == FILE_PREFIX:
                if not settings.lgpd_encryption_key:
                    raise Failure("LGPD_KEY_REQUIRED")
                try:
                    _open_file(FILE_PREFIX + stream.read())
                except InvalidToken:
                    raise Failure("STORAGE_DECRYPT") from None
