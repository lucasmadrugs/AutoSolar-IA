"""Cópias da conta com dados sintéticos. Nenhum serviço de arquivos externo."""
import csv
import io
import json
import os
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import database
from app.core.security_crypto import get_fernet
from app.main import app
from app.models.audit_log import AuditLog
from app.models.bom import CatalogItem
from app.models.cliente import Cliente
from app.models.integrador import Usuario
from app.models.project import Project
from test_admin_panel import env, _create_project
from test_postgres_rls import engine
from test_privacy_rights import account

ROOT = "/api/v1/profile/backup"
PHRASE = "RESTAURAR DADOS"


def export(client, proof, fmt="json"):
    return client.post(f"{ROOT}/export/{fmt}", json=proof)


def restore(client, proof, raw, phrase=PHRASE):
    return client.post(ROOT + "/restore", data={**proof, "confirmation": phrase},
                       files={"file": ("backup.json", raw, "application/json")},
                       headers={"X-Declaracao": "dados-cliente-v1"})


def seed(db, tenant):
    db.add(CatalogItem(tenant_id=tenant, chave=f"item:{uuid4()}", categoria="Estrutura",
                       subcategoria="extra", fabricante="Teste", modelo="=1+1", unidade="un",
                       especificacoes_json={"campo_desconhecido": "excluir"}, preco_unitario=0, datasheet_url="arquivo-privado"))
    db.commit()


def test_export_account_scope_and_free_project(env):
    a, u, proof = account()
    b, other, theirs = account()
    project = _create_project(a)
    with Session(env) as db:
        p = db.get(Project, project["id"])
        p.proposal_config = {"private": "proposta-privada"}
        p.engineering_result = {"private": "calculo-privado"}
        seed(db, u["integrador_id"])
    counts = a.get(ROOT).json()
    assert [counts[k] for k in ("projetos", "clientes", "ucs", "equipamentos")] == [1, 1, 1, 1]
    assert b.get(ROOT).json()["projetos"] == 0
    assert export(b, proof).status_code in (403, 409)
    assert export(a, {**proof, "current_password": "errada"}).status_code == 403
    for fmt in ("json", "csv"):
        response = export(a, proof, fmt)
        assert response.status_code == 200 and "no-store" in response.headers["cache-control"]
        assert "attachment" in response.headers["content-disposition"]
        assert project["code"] in response.text
        for forbidden in (other["email"], "proposal_config", "engineering_result", "homologation_config",
                          "art_config", "canonical_data", "sizing_details", "password_hash", "reset_digest",
                          "proposta-privada", "arquivo-privado", "calculo-privado", "Nota confidencial"):
            assert forbidden not in response.text
        assert project["code"] not in export(b, theirs, fmt).text
    cells = [c for row in csv.reader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";") for c in row]
    assert "'=1+1" in cells and "=1+1" not in cells
    raw = export(a, proof).content
    private = json.loads(get_fernet().decrypt(json.loads(raw)["restauracao"].encode()))
    assert set(private["entradas"][0]) == {
        "id", "connection_type", "tariff_brl_kwh", "module_power_wp", "consumption_history",
    }
    assert private["itens"][0]["especificacoes"] == {}
    assert restore(b, theirs, raw).status_code == 422
    assert b.get(ROOT).json()["equipamentos"] == 0


def test_invalid_restore_and_shared_company(env):
    a, u, proof = account()
    _create_project(a)
    raw = export(a, proof).content
    assert restore(a, proof, raw, "OK").status_code == 422
    assert restore(a, proof, b"not-json").status_code == 422
    forged = json.loads(raw)
    forged["projetos"][0]["uc"] = "outra"
    encoded = json.dumps(forged, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    assert restore(a, proof, encoded).status_code == 422
    assert restore(a, proof, raw[:-10]).status_code == 422
    with Session(env) as db:
        assert not db.scalar(select(AuditLog.id).where(AuditLog.acao == "BACKUP_RESTAURADO"))
        db.add(Usuario(integrador_id=u["integrador_id"], nome="Colega", email="outra@example.org",
                       password_hash="unused"))
        db.commit()
    assert not a.get(ROOT).json()["completo"]
    assert restore(a, proof, raw).status_code == 403
    for fmt in ("csv", "json"):
        data = export(a, proof, fmt)
        assert data.status_code == 200 and u["email"] in data.text
        assert "outra@example.org" not in data.text and "Titular Final" not in data.text


def exercise_restore(bind):
    a, u, proof = account()
    old = _create_project(a)
    with Session(bind) as db:
        seed(db, u["integrador_id"])
    raw = export(a, proof).content
    assert a.delete("/api/v1/projects/" + old["id"]).status_code in (200, 204)
    with Session(bind) as db, db.begin():
        db.delete(db.scalar(select(CatalogItem).filter_by(tenant_id=u["integrador_id"])))
    result = restore(a, proof, raw)
    assert result.status_code == 200
    assert result.json()["projetos"] == result.json()["itens"] == 1
    assert restore(a, proof, raw).json()["projetos"] == 0
    assert a.get(ROOT).json()["equipamentos"] == 1
    with Session(bind) as db:
        p = db.scalars(select(Project).filter_by(integrador_id=u["integrador_id"])).one()
        assert p.id != old["id"] and p.uc_number == "UC-9988776655"
        assert not p.art_config and not p.proposal_config
        assert db.scalar(select(CatalogItem.preco_unitario).filter_by(tenant_id=u["integrador_id"])) == 0
        events = db.scalars(select(AuditLog).filter_by(integrador_id=u["integrador_id"], usuario_id=u["usuario_id"])
                            .where(AuditLog.acao.like("BACKUP_%"))).all()
        assert {"BACKUP_EXPORTADO", "BACKUP_RESTAURADO"} <= {e.acao for e in events}
        assert all(u["email"] not in str(e.detalhes) and p.uc_number not in str(e.detalhes) for e in events)


def test_restore_additive_audited(env):
    exercise_restore(env)


def test_old_copy_never_revives_anonymized_client(env):
    client, user, proof = account()
    p = _create_project(client)
    raw = export(client, proof).content
    with Session(env) as db, db.begin():
        db.get(Cliente, db.get(Project, p["id"]).cliente_id).anonymize_lgpd()
        db.delete(db.get(Project, p["id"]))
    assert restore(client, proof, raw).json()["projetos"] == 0
    assert client.get(ROOT).json()["clientes"] == 0


@pytest.mark.skipif(not os.getenv("AUTOSOLAR_TEST_POSTGRES_URL"), reason="Requer PostgreSQL descartável")
def test_restore_postgres_rls(engine, monkeypatch):
    def test_db():
        with Session(engine, autoflush=False) as db:
            yield db
    monkeypatch.setitem(app.dependency_overrides, database.get_db, test_db)
    exercise_restore(engine)


def test_restore_quota_rolls_back_entire_batch(env, monkeypatch):
    from dataclasses import replace
    from app.services import quota_service

    client, user, proof = account()
    projects = [_create_project(client) for _ in range(2)]
    assert client.get(ROOT).json()["ucs"] == 1
    raw = export(client, proof).content
    for p in projects:
        assert client.delete("/api/v1/projects/" + p["id"]).status_code in (200, 204)
    limit = replace(quota_service.get_plan_quota("free_dev"), max_projects=1)
    monkeypatch.setattr(quota_service, "get_plan_quota", lambda _: limit)
    assert restore(client, proof, raw).status_code == 429
    assert client.get(ROOT).json()["projetos"] == 0
    with Session(env) as db:
        assert not db.scalar(select(AuditLog.id).where(
            AuditLog.acao.in_(["BACKUP_RESTAURADO", "BACKUP_PROJETO_RECRIADO"])
        ))


def test_restore_validates_upload_and_preserves_current_contacts(env, monkeypatch):
    from app.services import upload_scan, account_backup

    a, u, proof = account()
    _create_project(a)
    with Session(env) as db, db.begin():
        db.scalar(select(Cliente)).telefone = "1100000000"
    raw = export(a, proof).content
    with Session(env) as db, db.begin():
        c = db.scalar(select(Cliente))
        assert c.telefone
        old = c.telefone
        c.telefone = ""
        c.email = "novo@example.org"
    assert restore(a, proof, b" " * (account_backup.LIMIT + 1)).status_code == 413
    with monkeypatch.context() as patch:
        patch.setattr(upload_scan.settings, "upload_scan_required", True)
        patch.setattr(upload_scan, "provider", None)
        assert restore(a, proof, raw).status_code == 503
    assert restore(a, proof, raw).json()["campos"] == 1
    with Session(env) as db:
        c = db.scalar(select(Cliente))
        assert c.telefone == old and c.email == "novo@example.org"
