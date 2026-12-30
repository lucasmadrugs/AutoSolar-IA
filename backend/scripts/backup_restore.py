"""Cópia de public + espelho privado e ensaio de restauração em PostgreSQL efêmero."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import psycopg
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.pool import NullPool

from app.core.ddl_guard import ddl_guard
from scripts.backup_checks import CHECKS, Failure, check_encryption, check_references, check_runtime, inspect_database

PORT = 5432
DB = "postgres"


def clean_env():
    if any(name.startswith("PG") for name in os.environ):
        raise Failure("PG_ENV")
    # Nem credenciais do app nem parâmetros de conexão implícitos vão aos processos filhos.
    return {k: os.environ[k] for k in ("PATH", "HOME", "LANG") if k in os.environ}


def run(*args, readonly=False):
    env = clean_env()
    if readonly:
        env["PGOPTIONS"] = "-c default_transaction_read_only=on"
    try:
        subprocess.run(args, check=True, env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        raise Failure(args[0].upper()) from None


def client(host, role):
    return ["-w", "-h", str(host), "-p", str(PORT), "-U", role, "-d", DB]


def connect(host, role="postgres", *, readonly=False):
    clean_env()
    return psycopg.connect(host=str(host), port=PORT, user=role, dbname=DB, connect_timeout=10,
                           options="-c default_transaction_read_only=on" if readonly else "")


@contextmanager
def disposable(work):
    """Sem DSN de destino. Socket e PGDATA privados, criados juntos e descartados."""
    clean_env()
    host = work.resolve()
    if not re.fullmatch(r"/[a-zA-Z0-9_./-]{1,84}", str(host)) or work.is_symlink() or host.exists():
        raise Failure("NEW_PRIVATE_PATH_REQUIRED")
    target = URL.create("postgresql", host=str(host), port=PORT, database=DB)
    print(f"Alvo descartável {host}:{PORT}/{DB}", file=sys.stderr)
    with ddl_guard(target):
        host.mkdir(mode=0o700)
        data = host / "data"
        try:
            run("initdb", "-D", data, "-U", "postgres", "--no-locale", "-E", "UTF8",
                "--auth-local=trust", "--auth-host=reject")
            run("pg_ctl", "-D", data, "-l", os.devnull, "-o",
                f"-c listen_addresses='' -k {host} -p {PORT}", "-w", "start")
            with connect(host) as db:
                if db.execute("SELECT inet_server_addr(), current_setting('data_directory')").fetchone() != (None, str(data)):
                    raise Failure("TARGET")
                db.execute("CREATE ROLE autosolar_tenant NOLOGIN NOINHERIT")
                db.execute("CREATE ROLE restore_owner NOLOGIN NOINHERIT")
                db.execute("ALTER SCHEMA public OWNER TO restore_owner")
            yield host
        finally:
            if (data / "postmaster.pid").exists():
                run("pg_ctl", "-D", data, "-m", "fast", "-w", "stop")
            shutil.rmtree(host)


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise Failure("INVALID_FILE")
    with path.open("rb") as stream:
        return {"bytes": os.fstat(stream.fileno()).st_size,
                "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def restore(bundle, checksum, work):
    clean_env()
    if work.resolve().is_relative_to(bundle.resolve()):
        raise Failure("SEPARATE_WORK_REQUIRED")
    manifest = bundle / "manifest.json"
    if manifest.is_symlink() or not manifest.is_file():
        raise Failure("INVALID_FILE")
    raw = manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest() != checksum:
        raise Failure("MANIFEST_HASH")
    expected = json.loads(raw)
    dump = bundle / "public.dump"
    if expected["format"] != 1 or digest(dump) != expected["dump"]:
        raise Failure("DUMP_HASH")
    with disposable(work) as host:
        # Conferir a cópia privada que o pg_restore realmente consumirá.
        local_dump = host / "public.dump"
        shutil.copyfile(dump, local_dump, follow_symlinks=False)
        if digest(local_dump) != expected["dump"]:
            raise Failure("DUMP_HASH")
        tree, keys = storage(bundle / "storage", host / "storage")
        if tree != expected["storage"]:
            raise Failure("STORAGE_HASH")
        run("pg_restore", *client(host, "postgres"), "--schema=public", "--role=restore_owner", "--single-transaction",
            "--exit-on-error", "--no-owner", "--no-privileges", local_dump)
        with connect(host, readonly=True) as db:
            actual = inspect_database(db)
            if actual["tables"] != expected["tables"] or actual["security"] != expected["security"]:
                raise Failure("COUNTS_OR_SECURITY")
            check_references(db, keys)
        check_encryption(host / "storage", keys)
        engine = create_engine("postgresql+psycopg://", creator=lambda: connect(host, readonly=True), poolclass=NullPool)
        with engine.connect() as connection:
            ready = check_runtime(connection)
    return {"ready": ready, "checks": len(CHECKS), "tables": len(actual["tables"]), "files": len(keys)}


def storage(root, copy_to=None):
    """O manifesto contém só o resumo da árvore, sem nomes de arquivos."""
    if root.is_symlink() or not root.is_dir():
        raise Failure("INVALID_FILE")
    if copy_to:
        copy_to.mkdir(mode=0o700)
    keys = set()
    total = 0
    tree_hash = hashlib.sha256()

    def visit(folder):
        nonlocal total
        for item in sorted(folder.iterdir()):
            if item.is_symlink():
                raise Failure("INVALID_FILE")
            if item.is_dir():
                visit(item)
                continue
            key = item.relative_to(root).as_posix()
            meta = digest(item)
            if copy_to:
                target = copy_to / key
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                shutil.copyfile(item, target, follow_symlinks=False)
                if digest(target) != meta:
                    raise Failure("STORAGE_CHANGED")
            keys.add(key)
            total += meta["bytes"]
            tree_hash.update(json.dumps([key, meta], sort_keys=True).encode())

    visit(root)
    return {"files": len(keys), "bytes": total, "sha256": tree_hash.hexdigest()}, keys


def rotate(vault, origin, keep):
    completed = []
    for path in sorted(vault.iterdir(), reverse=True):
        if not re.fullmatch(rf"autosolar-{origin}-[0-9]{{20}}", path.name):
            continue
        if path.is_symlink() or not path.is_dir():
            continue
        if {p.name for p in path.iterdir()} != {"manifest.json", "public.dump", "storage"}:
            continue
        if any(p.is_symlink() for p in path.iterdir()):
            continue
        if json.loads((path / "manifest.json").read_bytes()).get("id") == path.name:
            completed.append(path)
    for expired in completed[keep:]:
        shutil.rmtree(expired)


def backup(host, role, objects, vault, origin, keep):
    clean_env()
    if origin not in {"lab", "beta"} or keep < 1 or not re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*", role):
        raise Failure("OPTIONS")
    if (not re.fullmatch(r"/[a-zA-Z0-9_./-]{1,84}", str(host)) or host.resolve() != host
            or not (host / f".s.PGSQL.{PORT}").is_socket()):
        raise Failure("SOCKET")
    if (host / f".s.PGSQL.{PORT}").is_symlink():
        raise Failure("SOCKET")
    if host.stat().st_uid != os.getuid() or host.stat().st_mode & 0o077:
        raise Failure("PRIVATE_SOCKET_REQUIRED")
    if vault.is_symlink() or any(vault.resolve().is_relative_to(p.resolve())
                                 or p.resolve().is_relative_to(vault.resolve()) for p in (objects, host)):
        raise Failure("SEPARATE_VAULT_REQUIRED")
    vault.mkdir(mode=0o700, parents=True, exist_ok=True)
    if vault.stat().st_uid != os.getuid() or vault.stat().st_mode & 0o077:
        raise Failure("PRIVATE_VAULT_REQUIRED")
    with tempfile.TemporaryDirectory(dir=vault) as tmp:
        stage = Path(tmp)
        dump = stage / "public.dump"
        before, _ = storage(objects)
        with connect(host, role, readonly=True) as db:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            # Com RLS, recusar cópia filtrada em vez de publicar contagens parciais.
            db.execute("SET LOCAL row_security = off")
            if origin == "beta" and db.execute("""
                SELECT rolsuper OR rolcreatedb OR rolcreaterole
                    OR has_schema_privilege('public', 'CREATE')
                    OR EXISTS (
                        SELECT FROM pg_class WHERE relnamespace='public'::regnamespace
                        AND relkind IN ('r','p') AND has_table_privilege(oid,'INSERT,UPDATE,DELETE,TRUNCATE')
                    )
                FROM pg_roles WHERE rolname = current_user
            """).fetchone() != (False,):
                raise Failure("READONLY_ROLE")
            snap, now = db.execute("SELECT pg_export_snapshot(), transaction_timestamp()").fetchone()
            now = now.astimezone(timezone.utc)
            name = f"autosolar-{origin}-{now:%Y%m%d%H%M%S%f}"
            manifest = {"format": 1, "id": name, "source": origin, "utc": now.isoformat(),
                        **inspect_database(db)}
            run("pg_dump", *client(host, role), "-Fc", "--schema=public", "--no-privileges",
                "--snapshot", snap, "-f", dump, readonly=True)
        dump.chmod(0o600)
        manifest["dump"] = digest(dump)
        manifest["storage"], _ = storage(objects, stage / "storage")
        if before != manifest["storage"] or storage(objects)[0] != before:
            raise Failure("STORAGE_CHANGED")
        file = stage / "manifest.json"
        file.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        checksum = digest(file)["sha256"]
        stage.rename(vault / name)
    rotate(vault, origin, keep)
    return vault / name, checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    copy = commands.add_parser("backup")
    copy.add_argument("--socket", required=True, type=Path)
    copy.add_argument("--role", required=True)
    copy.add_argument("--origin", required=True, choices=("lab", "beta"))
    copy.add_argument("--storage", required=True, type=Path)
    copy.add_argument("--vault", required=True, type=Path)
    copy.add_argument("--keep", type=int, default=7)
    check = commands.add_parser("restore")
    check.add_argument("--bundle", required=True, type=Path)
    check.add_argument("--sha256", required=True)
    check.add_argument("--work", required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if (Path(__file__).resolve().parents[1] / ".env").exists() or os.environ.get("DATABASE_URL") != "sqlite:///:memory:":
            raise Failure("CLEAN_ENV_REQUIRED")
        if args.command == "backup":
            path, checksum = backup(args.socket, args.role, args.storage, args.vault, args.origin, args.keep)
            report = {"id": path.name, "manifest_sha256": checksum}
        else:
            report = restore(args.bundle, args.sha256, args.work)
    except Exception as exc:
        # Nunca exibir exceções dos drivers (DSN, SQL, chaves, caminhos).
        reason = str(exc) if isinstance(exc, Failure) else type(exc).__name__
        print(json.dumps({"event": "BACKUP_FAILED", "operation": args.command, "reason": reason}), file=sys.stderr)
        return 1
    print(json.dumps({"event": args.command.upper() + "_OK", **report}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
