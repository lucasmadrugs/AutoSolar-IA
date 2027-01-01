"""Seed 172. Só cria bases SQLite descartáveis em área privada local."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EMAIL = "homologacao@example.org"
MARKER = "autosolar-seed-172-v1"


def configure(folder: Path, key: str, *, creating=False):
    # Antes de qualquer import da aplicação, inclusive de settings e do engine global.
    url = f"sqlite:///{folder}/teste.db"
    os.environ.clear()
    os.environ.update(
        PATH=os.defpath, HOME=str(folder), DATABASE_URL=url, APP_ENV="test",
        JWT_SECRET_KEY=key, PRIVATE_STORAGE_DIR=str(folder / "private"),
        UPLOAD_DIR=str(folder / "uploads"), BETA_CLOSED="false" if creating else "true",
        TRANSACTIONAL_EMAIL_PROVIDER="disabled", AUTH_CAPTCHA_DISABLED_LOCAL="true",
        QUOTA_FREE_MAX_PROJECTS="200",
    )
    sys.path.insert(0, str(ROOT))
    from app.core.database import engine, settings

    if (settings.app_env != "test" or settings.database_url != url
            or engine.dialect.name != "sqlite" or engine.url.database != str(folder / "teste.db")):
        raise SystemExit("Destino de teste não confirmado.")
    return engine


def populate(folder: Path):
    key = secrets.token_hex(48)
    password = secrets.token_urlsafe(24) + "aA1!"
    engine = configure(folder, key, creating=True)
    from fastapi.testclient import TestClient
    from app.core.database import init_db
    from app.main import app
    from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES
    from app.services.legal_acceptance import CURRENT

    init_db()
    with closing(sqlite3.connect(folder / "teste.db")) as db:
        for migration in sorted((ROOT / "migrations/sql/sqlite").glob("*.sql")):
            db.executescript(migration.read_text(encoding="utf-8"))

    with TestClient(app, headers={"Origin": "http://localhost:3000"}) as client:
        def create(route, declaration, data):
            response = client.post("/api/v1/" + route, headers={"X-Declaracao": declaration}, json=data)
            if response.status_code != 201:
                raise SystemExit(f"Falha em {route} {data.get('utility_company', '')} (HTTP {response.status_code}).")

        create("auth/register", "privacidade-v1", {
            "nome_empresa": "Integradora 172 · FICTÍCIA", "nome_usuario": "Operador Sintético",
            "email": EMAIL, "password": password,
            "acceptances": [dict(document=name, version=v, sha256=h, accepted=True)
                            for name, (v, h) in CURRENT.items()],
        })
        for i, (utility, rule) in enumerate(sorted(CONCESSIONARIAS_CAD_RULES.items()), 1):
            create("projects", "dados-cliente-v1", {
                "utility_company": utility, "client_name": f"Cliente fictício {i:03}",
                "installation_address": f"Via de teste {i}, Cidade Fictícia - {rule.states[0]}",
                "connection_type": "Bifásico", "uc_number": f"TESTE172{i:03}",
                "consumption_history": [{"month": "JAN/26", "kwh": 400 + i}],
            })
        client.cookies.clear()
        login = client.post("/api/v1/auth/login", json={"email": EMAIL, "password": password})
        if login.status_code != 200:
            sys.exit("Falha no login da conta de teste.")
        projects = client.get("/api/v1/projects")
        if projects.status_code != 200 or len(projects.json()) != len(CONCESSIONARIAS_CAD_RULES):
            sys.exit("A conta de teste não visualizou todos os projetos.")
    engine.dispose()
    (folder / "jwt").write_text(key)
    (folder / "senha.txt").write_text(password)
    (folder / "origem").write_text(MARKER)


def check(folder: Path) -> int:
    from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES

    with closing(sqlite3.connect(f"file:{folder}/teste.db?mode=ro", uri=True)) as db:
        rows = db.execute("""
            SELECT p.utility_company FROM projects p
            JOIN clientes c ON c.id = p.cliente_id AND c.integrador_id = p.integrador_id
            JOIN integradores i ON i.id = p.integrador_id
            WHERE EXISTS (SELECT 1 FROM usuarios u WHERE u.integrador_id = i.id)
        """).fetchall()
    if not CONCESSIONARIAS_CAD_RULES.keys() <= {row[0] for row in rows}:
        sys.exit("Base incompleta. Recrie com outro --nome.")
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nome", default="demo")
    parser.add_argument("--servir", action="store_true")
    args = parser.parse_args()
    if os.getenv("APP_ENV") != "test" or any(
        k in os.environ for k in ("DATABASE_URL", "TEST_POSTGRES_URL", "AUTOSOLAR_TEST_POSTGRES_URL", "SUPABASE_URL")
    ) or (ROOT / ".env").exists():
        sys.exit("Recusado. Exige APP_ENV=test, sem conexão herdada e sem backend/.env.")
    if not re.fullmatch("[a-z0-9-]{1,32}", args.nome):
        sys.exit("Nome de teste inválido.")
    os.umask(0o077)
    target = Path(f"/tmp/autosolar-172-{os.getuid()}-{args.nome}")
    if not target.exists() and not target.is_symlink():
        if args.servir:
            sys.exit("Crie a base antes de usar --servir.")
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="autosolar-172-") as stage:
            folder = Path(stage) / "seed"
            folder.mkdir()
            populate(folder)
            total = check(folder)
            folder.rename(target)
    elif (target.is_symlink() or not target.is_dir() or target.stat().st_uid != os.getuid()
          or target.stat().st_mode & 0o077
          or any((target / f).is_symlink() or not (target / f).is_file()
                 for f in ("origem", "jwt", "senha.txt", "teste.db"))
          or (target / "origem").read_text() != MARKER):
        sys.exit("Diretório de teste desconhecido ou incompleto. Escolha outro nome.")
    else:
        configure(target, (target / "jwt").read_text())
        total = check(target)

    print(f"{total} projetos · {target} · {EMAIL} · senha local em senha.txt")
    if args.servir:
        import uvicorn
        uvicorn.run("app.main:app", host="127.0.0.1", port=8017)


if __name__ == "__main__":
    main()
