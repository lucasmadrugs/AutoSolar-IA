"""Escopo por PR. Entradas de normas nos docs são fixtures, não documentação leve."""
import json
import os
import subprocess

SHARDS = 4
INVENTORY = "docs/seguranca/inventario-segredos.md"


def plan(paths, event):
    backend = frontend = event != "pull_request" or not paths
    for path in paths:
        if path in ("README.md", "frontend/README.md", "frontend/AGENTS.md", "backend/README.md"):
            continue
        if path.startswith("frontend/"):
            frontend = True
        elif path.startswith("backend/"):
            backend = True
        elif path.startswith("docs/") and path.endswith(".md"):
            continue
        else:
            # Infra, scripts, fixtures, mudanças na raiz e caminhos novos.
            backend = frontend = True

    if backend:
        scope = "full"
    elif frontend:
        scope = "contracts"
    elif INVENTORY in paths:
        scope = "inventory"
    else:
        scope = "none"
    return {
        "backend": scope, "frontend": frontend, "container": frontend or backend,
        "shards": list(range(1, SHARDS + 1)) if backend else [1],
    }


def changed(base, head, *, cwd=None):
    # Os dois lados de renomes importam. -z preserva espaços e quebras de linha.
    diff = subprocess.check_output([
        "git", "diff", "--name-only", "--no-renames", "-z", f"{base}...{head}", "--",
    ], cwd=cwd)
    return [os.fsdecode(p) for p in diff.split(b"\0") if p]


if __name__ == "__main__":
    event = os.environ["GITHUB_EVENT_NAME"]
    paths = changed(os.environ["BASE_SHA"], os.environ["HEAD_SHA"]) if event == "pull_request" else []
    for key, value in plan(paths, event).items():
        print(f"{key}={value if isinstance(value, str) else json.dumps(value)}")
