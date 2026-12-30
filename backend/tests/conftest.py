"""O TestClient puro do Starlette não envia Origin como o fetch do navegador."""
import pytest
from fastapi.testclient import TestClient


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
