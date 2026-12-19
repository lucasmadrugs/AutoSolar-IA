from cryptography.fernet import Fernet
import pytest
from sqlalchemy import create_engine, select, text

from app.core import database
from app.core.config import settings
from app.core.security_crypto import FERNET_PREFIX, encrypt_sensitive, email_lookup
from app.models.integrador import Usuario


def test_upgrade_encrypts_legacy_rows_once(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    monkeypatch.setattr(database, "engine", engine)
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE usuarios (id TEXT PRIMARY KEY, email TEXT, nome TEXT)")
        conn.exec_driver_sql("INSERT INTO usuarios VALUES ('test','a@example.org','Teste')")
        conn.exec_driver_sql("CREATE TABLE clientes (id TEXT PRIMARY KEY, nome TEXT, cpf_cnpj TEXT)")
        conn.execute(text("INSERT INTO clientes VALUES ('test','Teste',:cpf)"), {"cpf": encrypt_sensitive("123")})
    database.init_db()
    with engine.connect() as conn:
        row = conn.exec_driver_sql("SELECT email,nome,email_hash FROM usuarios").one()
        assert all(value.startswith(FERNET_PREFIX) for value in row[:2])
        assert row.email_hash == email_lookup("A@example.org")
        assert conn.scalar(select(Usuario.email)) == "a@example.org"
    database.init_db()
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT email FROM usuarios").scalar() == row.email
        monkeypatch.setattr(settings, "lgpd_encryption_key", Fernet.generate_key().decode())
        with pytest.raises(ValueError, match="LGPD_ENCRYPTION_KEY"):
            conn.scalar(select(Usuario.email))
