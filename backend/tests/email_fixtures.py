"""A 015 é aplicada só nos testes que usam a fila, sempre em banco descartável."""
from pathlib import Path

from sqlalchemy import text


def install_outbox(engine):
    path = Path(__file__).resolve().parents[1] / "migrations/sql"
    with engine.begin() as conn:
        if conn.dialect.name == "sqlite":
            conn.connection.driver_connection.executescript(
                (path / "sqlite/015_transactional_emails.sql").read_text(encoding="utf-8")
            )
        else:
            conn.execute(text((path / "015_transactional_emails.sql").read_text(encoding="utf-8")))


def deliver_in_memory(engine):
    import json
    import httpx
    from app.services.email_worker import run_batch

    messages = []

    def fake(request):
        messages.append(json.loads(request.content))
        return httpx.Response(200, json={"id": "sintetico"})

    run_batch(engine, transport=httpx.MockTransport(fake))
    return messages
