from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from _project_version import version_headers
from app.main import app
from app.models.audit_log import AuditLog
from app.models.project_review import ProjectReviewEvent
from test_admin_panel import _create_project, _register, env

BASE = "/api/v1/projects"
HEADERS = {"X-Requested-With": "XMLHttpRequest"}


def test_review_saved_version_history_and_privacy(env):
    with TestClient(app) as client:
        owner = _register(client, empresa="Equipe", email="team143@example.org")["user"]
        p = _create_project(client)
        url = f"{BASE}/{p['id']}/review"
        v = {"version": p["versao"]}
        initial = client.get(url)
        assert "no-store" in initial.headers["cache-control"]
        assert initial.json()["latest_approval"] is None
        assert [e["kind"] for e in initial.json()["events"]] == ["CREATE_PROJECT"]
        for _ in range(2):
            assert client.post(url + "/approval", json=v, headers=HEADERS).status_code == 204
        body = "Conferir disjuntor\nantes do envio"
        assert client.post(url + "/comments", json={**v, "body": f" {body}  "}, headers=HEADERS).status_code == 204
        page = client.get(url, params={"limit": 1}).json()
        row, = page["events"]
        assert row["body"] == body and row["author"] == "Resp Equipe" and row["created_at"].endswith("Z")
        assert page["latest_approval"]["version"] == page["version"] == v["version"]
        older = client.get(url, params={"before": page["next_cursor"]}).json()
        assert older["events"][0] == page["latest_approval"]
        assert [e["kind"] for e in older["events"]] == ["approval", "CREATE_PROJECT"]
        assert older["next_cursor"] is None
        with Session(env) as db:
            raw = db.scalar(text("SELECT body FROM project_review_events WHERE kind='comment'"))
            assert raw and "disjuntor" not in raw
            logs = db.scalars(select(AuditLog).where(AuditLog.acao.like("PROJECT_INTERNAL%"))).all()
            assert len(logs) == 2
            assert all(e.usuario_id == owner["usuario_id"] and e.detalhes == {"versao": v["version"]} for e in logs)
        assert "disjuntor" not in client.get(f"{BASE}/{p['id']}").text
        changed = client.patch(f"{BASE}/{p['id']}", headers=version_headers(client, p["id"]), json={"notes": "Ajuste"})
        assert changed.status_code == 200
        after = client.get(url).json()
        assert after["version"] > after["latest_approval"]["version"]
        assert after["events"][0]["kind"] == "UPDATE_PROJECT"
        assert client.post(url + "/approval", json=v, headers=HEADERS).status_code == 409
        assert client.post(url + "/approval", json={"version": after["version"]}, headers=HEADERS).status_code == 204
        assert [e["kind"] for e in client.get(url).json()["events"]].count("approval") == 2


def test_review_scope_validation_and_erasure(env):
    with TestClient(app) as a, TestClient(app) as b:
        _register(a, empresa="Revisão A", email="a143@example.org")
        p = _create_project(a)
        url = f"{BASE}/{p['id']}/review"
        assert b.get(url).status_code == 401
        _register(b, empresa="Revisão B", email="b143@example.org")
        v = {"version": p["versao"]}
        for body in [" ", "z" * 2001, "\x00"]:
            assert a.post(url + "/comments", json={**v, "body": body}, headers=HEADERS).status_code == 422
        for extra in [{"usuario_id": "outro"}, {"integrador_id": "outro"}, {"version": True}]:
            bad = a.post(url + "/comments", json={**v, **extra, "body": "segredo"}, headers=HEADERS)
            assert bad.status_code == 422 and "segredo" not in bad.text
        assert a.post(url + "/comments", json={**v, "body": "segredo"}, headers=HEADERS).status_code == 204
        for result in [b.get(url), b.post(url + "/comments", json={**v, "body": "x"}, headers=HEADERS),
                       b.post(url + "/approval", json=v, headers=HEADERS)]:
            assert result.status_code in (403, 404) and "segredo" not in result.text
        second = _create_project(a)
        other = f"{BASE}/{second['id']}/review"
        assert "segredo" not in a.get(other).text
        cursor = a.get(url).json()["events"][0]["id"]
        assert a.get(other, params={"before": cursor}).status_code == 400
        assert a.post(f"/api/clientes/{p['cliente_id']}/anonimizar", headers=HEADERS).status_code == 200
        assert a.get(url).status_code == 409
        assert a.post(url + "/comments", json={**v, "body": "x"}, headers=HEADERS).status_code == 409
        with Session(env) as db:
            assert db.scalar(select(ProjectReviewEvent)) is None


def test_teammate_approves_and_first_author_is_preserved(env):
    from app.models.integrador import Usuario
    from test_privacy_rights import account, AUTH, PASSWORD

    creator, user, _ = account()
    p = _create_project(creator)
    url = f"{BASE}/{p['id']}/review"
    v = {"version": p["versao"]}
    with Session(env) as db:
        author = db.get(Usuario, user["usuario_id"])
        db.add(Usuario(integrador_id=author.integrador_id, nome="Revisora", email="revisora143@example.org",
                       password_hash=author.password_hash))
        db.commit()
    assert creator.post(url + "/comments", headers=HEADERS, json={**v, "body": "Validar cabos"}).status_code == 204
    with TestClient(app) as reviewer:
        login = reviewer.post(AUTH + "/login", json={"email": "revisora143@example.org", "password": PASSWORD})
        assert login.status_code == 200
        assert reviewer.get(url).json()["events"][0]["body"] == "Validar cabos"
        assert reviewer.post(url + "/approval", json=v, headers=HEADERS).status_code == 204
        assert creator.post(url + "/approval", json=v, headers=HEADERS).status_code == 204
        assert creator.get(url).json()["latest_approval"]["author"] == "Revisora"
    assert creator.delete(f"{BASE}/{p['id']}").status_code == 204
    with Session(env) as db:
        assert db.scalar(select(ProjectReviewEvent)) is None
