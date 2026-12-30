"""Migração transacional do esquema anterior ao índice protegido de e-mail."""
from sqlalchemy import MetaData, Table, Text, inspect, select
from sqlalchemy.engine import Connection

from app.core.ddl_guard import ddl_guard
from app.core.security_crypto import (
    EncryptedJSON, EncryptedText, decrypt_sensitive, email_lookup, encrypt_sensitive,
)


def migrate_sensitive_data(conn: Connection, metadata: MetaData) -> None:
    with ddl_guard(conn.engine.url):
        _migrate_sensitive_data(conn, metadata)


def _migrate_sensitive_data(conn: Connection, metadata: MetaData) -> None:
    inspector = inspect(conn)
    postgres = conn.dialect.name == "postgresql"
    if any(c["name"] == "email_hash" for c in inspector.get_columns("usuarios")):
        # Detecte a chave errada antes de permitir gravações com outro índice.
        sample = conn.exec_driver_sql("SELECT email,email_hash FROM usuarios LIMIT 1").first()
        if sample and email_lookup(decrypt_sensitive(sample.email)) != sample.email_hash:
            raise ValueError("Índice incompatível. Confira LGPD_ENCRYPTION_KEY.")
        return

    # O índice só é criado após a conversão completa. Qualquer falha reverte a transação.
    conn.exec_driver_sql("ALTER TABLE usuarios ADD COLUMN email_hash VARCHAR(64)")
    for model in metadata.sorted_tables:
        fields = [c for c in model.columns if isinstance(c.type, (EncryptedText, EncryptedJSON))]
        # Em PostgreSQL a 016 é manual e pode ainda não ter sido aplicada.
        if not fields or (model.name == "user_mfa" and not inspector.has_table(model.name)):
            continue
        table = Table(model.name, MetaData(), autoload_with=conn, resolve_fks=False)
        if postgres:
            # Somente durante a migração, sob lock exclusivo até o commit, antes das políticas finais.
            conn.exec_driver_sql(f'ALTER TABLE "{model.name}" NO FORCE ROW LEVEL SECURITY')
            for field in fields:
                if isinstance(field.type, EncryptedText) and not isinstance(table.c[field.name].type, Text):
                    conn.exec_driver_sql(f'ALTER TABLE "{model.name}" ALTER COLUMN "{field.name}" TYPE TEXT')

        fields = [c for c in fields if c.name in table.c]
        # A paginação e o UPDATE devem usar a mesma chave, inclusive user_mfa.usuario_id.
        (pk,) = table.primary_key.columns
        query = select(pk, *(table.c[c.name] for c in fields)).order_by(pk)
        last = None
        while True:
            batch = query if last is None else query.where(pk > last)
            rows = conn.execute(batch.limit(100)).mappings().all()
            if not rows:
                break
            for row in rows:
                values = {}
                for col in fields:
                    value = row[col.name]
                    if value is None:
                        continue
                    if isinstance(col.type, EncryptedJSON):
                        decoded = col.type.process_result_value(value, conn.dialect)
                        values[col.name] = col.type.process_bind_param(decoded, conn.dialect)
                    else:
                        decoded = decrypt_sensitive(value)
                        values[col.name] = encrypt_sensitive(decoded)
                        if model.name == "usuarios" and col.name == "email":
                            values["email_hash"] = email_lookup(decoded)
                if values:
                    conn.execute(table.update().where(pk == row[pk]).values(**values))
            last = rows[-1][pk]
    if postgres:
        conn.exec_driver_sql("ALTER TABLE usuarios ALTER COLUMN email_hash SET NOT NULL")
    conn.exec_driver_sql("CREATE UNIQUE INDEX ix_usuarios_email_hash ON usuarios (email_hash)")
