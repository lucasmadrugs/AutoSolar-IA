"""Helper de teste para enviar a versão otimista atual do projeto nas rotas de escrita."""
from __future__ import annotations

import re
from typing import Any

_PROJECT_URL_RE = re.compile(r"/api/(?:v1/projects|projetos)/([^/?#]+)")


def version_headers(client: Any, project_id: str, **extra: str) -> dict[str, str]:
    res = client.get(f"/api/v1/projects/{project_id}")
    assert res.status_code == 200, f"Falha ao ler versão do projeto {project_id}: {res.status_code} {res.text}"
    versao = res.json()["versao"]
    return {"X-Project-Version": str(versao), **extra}


def url_version_headers(client: Any, url: str, **extra: str) -> dict[str, str]:
    match = _PROJECT_URL_RE.search(url)
    assert match, f"URL sem project_id reconhecível: {url}"
    return version_headers(client, match.group(1), **extra)
