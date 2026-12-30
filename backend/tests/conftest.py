"""Origem do navegador, migration 014 em SQLite e cadastros sintéticos legados."""
from pathlib import Path
import sqlite3
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import event

from app.core.database import Base
from legal_fixtures import accepted_documents


@pytest.fixture(scope="session", autouse=True)
def browser_origin():
    """Simule o frontend nos clientes da suíte, sem alterar a aplicação ou a allowlist.

    Testes de ausência removem o cabeçalho do cliente. Origens passadas pelo
    próprio teste continuam prevalecendo, inclusive nos casos de recusa.
    """
    from app.core.config import settings

    initialize = TestClient.__init__

    def browser(self, *args, **kwargs):
        initialize(self, *args, **kwargs)
        if "origin" not in self.headers:
            self.headers["Origin"] = settings.cors_origins_list[0]

    # Há clientes criados por fixtures de módulo antes da primeira função.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(TestClient, "__init__", browser)
        yield


@event.listens_for(Base.metadata, "after_create")
def apply_014_in_sqlite_tests(metadata, connection, **kwargs):
    if connection.dialect.name != "sqlite":
        return
    path = Path(__file__).resolve().parents[1] / "migrations/sql/sqlite/014_legal_acceptances.sql"
    statement = ""
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            connection.exec_driver_sql(statement)
            statement = ""
    assert not statement.strip()


# Apenas os módulos legados que usam o cadastro para preparar outros cenários.
# A injeção de aceites não altera o TestClient global nem alcança novos módulos.
LEGACY_CLIENTS = {
    "test_api",
    "test_art_module",
    "test_bom",
    "test_bugs_publicacao_2026_12_29",
    "test_cad_unifilar",
    "test_canonical_source_propagation",
    "test_concessionarias_multifilar_checklist",
    "test_cpfl_validation",
    "test_crm",
    "test_dossier_crosscheck_manifest",
    "test_energisa_guided_flow_complete",
    "test_energisa_v9",
    "test_engineering_result_single_source",
    "test_entitlement_ledger",
    "test_golden_cemig_equatorial",
    "test_golden_cpfl",
    "test_golden_edp_sp",
    "test_golden_elektro",
    "test_golden_enel_sp",
    "test_golden_energisa",
    "test_guided_flow_engine",
    "test_homologation_dossier",
    "test_invoice_merge_provenance",
    "test_location",
    "test_neoenergia_modularity_hardening",
    "test_p01_platform_roles",
    "test_p03_upload_xss_security",
    "test_p11_sync_and_quotas",
    "test_password_recovery",
    "test_project_autosave_concurrency",
    "test_proposal_pdf",
}


class LegacyFixtureClient(TestClient):
    def post(self, url, **kwargs):
        if url == "/api/v1/auth/register" and kwargs.get("headers", {}).get("X-Declaracao") == "privacidade-v1":
            kwargs["json"] = {"acceptances": accepted_documents(), **kwargs["json"]}
        return super().post(url, **kwargs)


@pytest.fixture(scope="session", autouse=True)
def legacy_registration_client():
    # Algumas fixtures são compartilhadas entre módulos e têm escopo de módulo.
    with pytest.MonkeyPatch.context() as patch:
        for name in LEGACY_CLIENTS:
            module = sys.modules.get(name)
            if getattr(module, "TestClient", None) is TestClient:
                patch.setattr(module, "TestClient", LegacyFixtureClient)
        yield


@pytest.fixture(autouse=True)
def legacy_inline_registration(request, monkeypatch):
    # A fixture de localização do #63 importa TestClient dentro da função.
    # Limite a substituição ao cenário que a solicita, sem tocar nos demais clientes.
    if request.module.__name__ == "test_bugs_publicacao_2026_12_29" and "client_bug2" in request.fixturenames:
        monkeypatch.setattr("fastapi.testclient.TestClient", LegacyFixtureClient)
