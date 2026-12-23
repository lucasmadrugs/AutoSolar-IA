from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.resource_guards import guarded_operation
from app.main import app
from app.models.integrador import TenantUsageEvent, Usuario


def _sample_consumption() -> list[dict]:
    return [
        {"month": m, "kwh": 500.0}
        for m in ("JAN/26", "FEV/26", "MAR/26", "ABR/26", "MAI/26", "JUN/26",
                  "JUL/26", "AGO/26", "SET/26", "OUT/26", "NOV/26", "DEZ/26")
    ]


def _register(client: TestClient, email: str, company: str = "Integradora P11") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        headers={"X-Declaracao": "privacidade-v1"},
        json={
            "nome_empresa": company,
            "cnpj": "12.345.678/0001-90",
            "nome_usuario": "Engenheiro P11",
            "email": email,
            "password": "FraseSeguraQuota2026",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["user"]


def _create_project(client: TestClient, name: str = "Cliente Quota") -> dict:
    res = client.post(
        "/api/v1/projects",
        headers={"X-Declaracao": "dados-cliente-v1"},
        json={
            "client_name": name,
            "installation_address": "Av. Paulista, 1000 - São Paulo/SP",
            "utility_company": "CPFL Paulista",
            "connection_type": "Bifásico",
            "consumption_history": _sample_consumption(),
            "average_consumption_kwh": 500.0,
            "tariff_brl_kwh": 0.92,
            "module_power_wp": 555,
            "attachments": [],
        },
    )
    return res


@pytest.fixture
def env(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'p11.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(engine)

    def override_get_db():
        with SessionLocal() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setattr(settings, "storage_backend", "local_private")
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path / "private_storage"))
    return SessionLocal, TestClient(app, client=("198.51.100.61", 52001))


def test_p11_regular_user_gets_403_on_global_sync(env):
    _, client = env
    _register(client, "comum.p11@solar.test")
    res = client.post("/api/v1/equipment-library/sync-suppliers")
    assert res.status_code == 403


def test_p11_concurrent_global_sync_is_blocked_and_cooldown_enforced(env, monkeypatch):
    from app.api.v1 import homologation as hom_mod

    SessionLocal, client = env
    user = _register(client, "admin.p11@solar.test")

    with SessionLocal() as db:
        u = db.scalar(select(Usuario).where(Usuario.id == user["usuario_id"]))
        u.platform_role = "platform_admin"
        db.commit()

    monkeypatch.setattr(settings, "global_sync_cooldown_seconds", 60)

    started_evt = threading.Event()
    release_evt = threading.Event()

    def slow_sync(db):
        started_evt.set()
        release_evt.wait(timeout=5.0)
        return {
            "total_synced": 5,
            "total_modules": 3,
            "total_inverters": 2,
            "newly_added": 0,
            "updated": 5,
            "suppliers_count": 0,
            "official_datasheets_count": 0,
            "suppliers": [],
        }

    monkeypatch.setattr(hom_mod, "sync_suppliers_equipment_library", slow_sync)

    client_2 = TestClient(app, client=("198.51.100.62", 52002))
    client_2.cookies.update(client.cookies)

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut1 = pool.submit(client.post, "/api/v1/equipment-library/sync-suppliers")
        assert started_evt.wait(timeout=3.0), "Primeira sincronização deveria ter iniciado"

        # Segunda sincronização simultânea NÃO roda junto (recebe 409 Conflict)
        res2 = client_2.post("/api/v1/equipment-library/sync-suppliers")
        assert res2.status_code == 409

        release_evt.set()
        res1 = fut1.result(timeout=5.0)
        assert res1.status_code == 200, res1.text

    # Execução imediata após conclusão respeita cooldown (429 Too Many Requests)
    res3 = client.post("/api/v1/equipment-library/sync-suppliers")
    assert res3.status_code == 429
    assert int(res3.headers.get("retry-after", "0")) >= 1


def test_p11_exceeding_quota_blocks_new_expensive_op_without_deleting_or_blocking_reads(env, monkeypatch):
    SessionLocal, client = env
    _register(client, "quota.p11@solar.test")

    # Cota de 1 projeto e 1 operação CAD por dia
    monkeypatch.setattr(settings, "quota_free_max_projects", 1)
    monkeypatch.setattr(settings, "quota_free_cad_daily", 1)

    p1 = _create_project(client, "Cliente Existente A")
    assert p1.status_code == 201, p1.text
    project_id = p1.json()["id"]

    # 2º projeto excede cota (429), mas leitura dos projetos existentes continua 200 intacta
    p2 = _create_project(client, "Cliente Excedente B")
    assert p2.status_code == 429
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 200
    listed = client.get("/api/v1/projects")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == project_id

    # 1ª operação cara CAD funciona (200) e registra evento de uso sem conteúdo pessoal
    cad1 = client.post(f"/api/v1/projects/{project_id}/cad/unifilar/preview", json={})
    assert cad1.status_code == 200, cad1.text

    # 2ª operação cara CAD é bloqueada (429), mas leitura do projeto e das cotas continua 200
    cad2 = client.post(f"/api/v1/projects/{project_id}/cad/unifilar/preview", json={})
    assert cad2.status_code == 429
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 200

    quotas_res = client.get("/api/v1/security/quotas")
    assert quotas_res.status_code == 200
    qdata = quotas_res.json()
    assert qdata["projects"] == {"used": 1, "limit": 1}
    assert qdata["operations_24h"]["cad"] == {"used": 1, "limit": 1}

    with SessionLocal() as db:
        events = db.scalars(select(TenantUsageEvent)).all()
        assert any(e.operation == "cad" and e.status == "ok" for e in events)
        assert any(e.operation == "cad" and e.status == "quota_exceeded" for e in events)
        assert any(e.operation == "project_create" and e.status == "quota_exceeded" for e in events)


def test_p11_resource_guard_limits_concurrency_cleanly(monkeypatch):
    monkeypatch.setattr(settings, "guard_max_concurrency_libreoffice", 1)
    monkeypatch.setattr(settings, "guard_acquire_timeout_seconds", 0.05)

    with guarded_operation("libreoffice"):
        with pytest.raises(HTTPException) as exc:
            with guarded_operation("libreoffice", timeout=0.05):
                pass
        assert exc.value.status_code == 503
        assert exc.value.headers.get("Retry-After") == "5"


def test_tenant_sizing_and_dossier_only_read_catalog(env, monkeypatch):
    from app.services import equipment_library as catalog
    sessions, client = env
    _register(client, "legacy@solar.test")
    with sessions.begin() as db:
        db.add(catalog.EquipmentDocument(id="legacy", category="module", brand="Old", model_name="Legacy"))
    monkeypatch.setattr(catalog, "sync_suppliers_equipment_library", lambda db: pytest.fail("sync global"))
    assert client.get("/api/v1/equipment-library").status_code == 200
    project = _create_project(client)
    assert project.status_code == 201
    with sessions() as db:
        catalog.match_project_equipment_docs(db, db.get(catalog.Project, project.json()["id"]))
        assert db.get(catalog.EquipmentDocument, "legacy") is not None
        assert not db.deleted and not db.new and not db.dirty


def test_sync_owner_renewal_and_failure_cooldown(env, monkeypatch):
    from app.services import quota_service as quotas
    sessions, _ = env
    monkeypatch.setattr(settings, "global_sync_cooldown_seconds", 60)
    with sessions() as db:
        owner = quotas.acquire_global_sync_lock(db, actor_id="actor")
        quotas.release_global_sync_lock(db, owner_id="other", run_status="ok")
        assert not quotas.renew_global_sync_lock(db, "other")
        assert quotas.renew_global_sync_lock(db, owner)
        quotas.release_global_sync_lock(db, owner_id=owner, run_status="error")
        with pytest.raises(HTTPException) as exc:
            quotas.acquire_global_sync_lock(db, actor_id="actor")
        assert exc.value.status_code == 429


@pytest.mark.parametrize("kind", ["project", "storage", "cad"])
def test_concurrent_budget(env, monkeypatch, kind):
    from app.services.quota_service import enforce_operation_quota
    from app.services.storage_service import put_private_bytes
    sessions, client = env
    user = _register(client, f"{kind}@solar.test")
    monkeypatch.setattr(settings, "quota_free_max_projects", 1)
    monkeypatch.setattr(settings, "quota_free_max_storage_bytes", 1024)
    monkeypatch.setattr(settings, "quota_free_cad_daily", 1)
    tenant = user["integrador_id"]
    barrier = threading.Barrier(4)

    def attempt(index):
        with sessions() as db:
            barrier.wait(timeout=5)
            try:
                if kind == "project":
                    tab = TestClient(app)
                    tab.cookies.update(client.cookies)
                    return _create_project(tab).status_code
                if kind == "storage":
                    put_private_bytes(db=db, storage_key=f"tenants/{tenant}/perfil/logo/{index}", raw_bytes=b"A"*510)
                    db.commit()
                else:
                    enforce_operation_quota(db, integrador_id=tenant, usuario_id=user["usuario_id"],
                                            operation="cad", plano="free_dev")
                    db.rollback()  # falha posterior ao início da operação
                return 201
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(attempt, range(4))) == [201, 429, 429, 429]


def test_resource_limit_change_and_same_tenant(monkeypatch):
    monkeypatch.setattr(settings, "guard_max_concurrency_pdf", 2)
    with guarded_operation("pdf", tenant="first"):
        with pytest.raises(HTTPException):
            with guarded_operation("pdf", tenant="first", timeout=0):
                pass
        with guarded_operation("pdf", tenant="second"):
            monkeypatch.setattr(settings, "guard_max_concurrency_pdf", 1)
            with pytest.raises(HTTPException):
                with guarded_operation("pdf", tenant="third", timeout=0):
                    pass


def test_physical_inventory_includes_orphans_and_draft_promotion(env, monkeypatch):
    from app.services.storage_service import put_private_bytes, promote_draft_storage_key, tenant_storage_totals
    sessions, client = env
    tenant = _register(client, "inventory@solar.test")["integrador_id"]
    objects = ["perfil/logo/a", "perfil/signature/b", "perfil/equipamento_datasheet/c",
               "projetos/p/identificacao_titular/d", "normas/nacional/e", "projetos/rascunho/invoice/f"]
    monkeypatch.setattr(settings, "quota_free_max_files", len(objects))
    with sessions.begin() as db:
        for key in objects:
            put_private_bytes(db=db, storage_key=f"tenants/{tenant}/{key}", raw_bytes=b"test")
        totals = tenant_storage_totals(tenant)
        assert totals[0] == len(objects) and totals[1] > len(objects) * 4
        promote_draft_storage_key(db=db, current_key=f"tenants/{tenant}/{objects[-1]}",
                                  integrador_id=tenant, projeto_id="p", tipo_documento="invoice", stored_filename="f")
        assert tenant_storage_totals(tenant) == totals
    with sessions() as db, pytest.raises(HTTPException) as exc:
        put_private_bytes(db=db, storage_key=f"tenants/{tenant}/perfil/logo/g", raw_bytes=b"test")
    assert exc.value.status_code == 429


def test_supabase_inventory_paginates_and_rejects_incomplete_sizes(monkeypatch):
    import httpx
    from app.services import storage_service as storage

    monkeypatch.setattr(settings, "storage_backend", "supabase")
    folder = {"name": "perfil", "metadata": None, "id": None}
    pages = iter([[folder] + [{"id": str(i), "metadata": {"size": 10}} for i in range(99)],
                  [{"id": "last", "metadata": {"size": 4}}], [{"id": "logo", "metadata": {"size": 6}}],
                  [{"id": "incomplete", "metadata": {}}]])
    def request(method, url, **kwargs):
        return httpx.Response(200, json=next(pages), request=httpx.Request(method, "https://testserver"))
    monkeypatch.setattr(storage, "_supabase_request", request)
    assert storage.tenant_storage_totals("one") == (101, 1000)
    with pytest.raises(HTTPException) as exc:
        storage.tenant_storage_totals("one")
    assert exc.value.status_code == 503
