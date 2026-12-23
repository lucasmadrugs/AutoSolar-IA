from __future__ import annotations

import re
import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_p13_python_production_deps_exclude_test_tools_and_lockfile_has_hashes():
    prod_req = (REPO_ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8")
    dev_req = (REPO_ROOT / "backend" / "requirements-dev.txt").read_text(encoding="utf-8")
    lock_req = (REPO_ROOT / "backend" / "requirements.lock").read_text(encoding="utf-8")

    # Produção não inclui pytest nem httpx2
    assert not re.search(r"^\s*(?:pytest|httpx2)\b", prod_req, flags=re.MULTILINE | re.IGNORECASE)
    assert not re.search(r"^\s*(?:pytest|httpx2)==", lock_req, flags=re.MULTILINE | re.IGNORECASE)

    # Lockfile contém hashes SHA-256 verificáveis
    assert "--hash=sha256:" in lock_req

    # Dependências de teste vivem separadas em requirements-dev.txt
    assert "-r requirements.txt" in dev_req
    assert "pytest" in dev_req
    assert "httpx2" in dev_req


def test_p13_dockerfile_is_non_root_pinned_and_render_compatible():
    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    dockerignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8")
    render_yaml = yaml.safe_load((REPO_ROOT / "render.yaml").read_text(encoding="utf-8"))

    # Imagens base fixadas em versão patch explícita (sem tag flutuante major-only)
    assert re.search(r"^FROM\s+node:22\.\d+\.\d+-bookworm-slim\s+AS\s+frontend-builder", dockerfile, re.MULTILINE)
    assert re.search(r"^FROM\s+python:3\.12\.\d+-slim-bookworm\s+AS\s+runtime", dockerfile, re.MULTILINE)

    # Instalação Python usa lockfile com --require-hashes
    assert "--require-hashes -r /app/backend/requirements.lock" in dockerfile

    # Execução como usuário sem privilégios (non-root)
    assert re.search(r"^USER\s+autosolar\b", dockerfile, re.MULTILINE)
    assert 'CMD ["/app/docker-entrypoint.sh"]' in dockerfile

    # Testes e segredos locais fora do contexto de build
    assert "backend/tests" in dockerignore
    assert "**/.env" in dockerignore

    # Render mantém Dockerfile único e configurações seguras
    service = render_yaml["services"][0]
    assert service["dockerfilePath"] == "./Dockerfile"
    env_map = {item["key"]: item.get("value") for item in service["envVars"]}
    assert env_map.get("APP_ENV") == "production"
    assert env_map.get("COOKIE_SECURE") == "true"
    assert env_map.get("COOKIE_SAMESITE") == "lax"


def test_p13_ci_workflow_covers_tests_frontend_dep_scan_and_secret_scan():
    ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    assert ci_path.is_file()
    ci = yaml.safe_load(ci_path.read_text(encoding="utf-8"))

    # PyYAML converte chave 'on' em True em YAML 1.1
    triggers = ci.get("on") or ci.get(True) or {}
    assert "pull_request" in triggers

    jobs = ci.get("jobs") or {}
    assert "backend-tests" in jobs
    assert "frontend-checks" in jobs
    assert "dependency-scan" in jobs
    assert "secret-scan" in jobs

    raw_ci = ci_path.read_text(encoding="utf-8")
    assert "pytest" in raw_ci
    assert "npm --prefix frontend run lint" in raw_ci
    assert "tsc --noEmit" in raw_ci
    assert "npm --prefix frontend run build" in raw_ci
    assert "pip-audit" in raw_ci
    assert "npm --prefix frontend audit" in raw_ci
    assert "gitleaks" in raw_ci


def test_ci_runs_image_and_preserves_runtime_secrets():
    ci = (REPO_ROOT / ".github/workflows/ci.yml").read_text()
    assert "docker build -t" in ci and "smoke_container.sh" in ci
    assert "sha256sum --check" in ci and "requirements-dev.txt" in ci
    assert "AUTOSOLAR_TEST_POSTGRES_URL" in ci
    # CVE-2026-137940. Restaurar a proibição total ao atualizar o Pillow.
    flags = [line.strip() for line in ci.splitlines()
             if "--ignore-vuln" in line and not line.lstrip().startswith("#")]
    assert flags == ["exception=(--ignore-vuln CVE-2026-137940)"]
    assert r"""if [[ $(date -u +%F) < 2027-01-09 ]] && grep -q '^pillow==13\.0\.0 ' backend/requirements.lock; then""" in ci
    assert all(re.search(r"@[a-f0-9]{40}", line) for line in ci.splitlines() if "uses: actions/" in line)
    service = yaml.safe_load((REPO_ROOT / "render.yaml").read_text())["services"][0]
    env = {var["key"]: var for var in service["envVars"]}
    for key in ("DATABASE_URL", "JWT_SECRET_KEY", "LGPD_ENCRYPTION_KEY", "CORS_ORIGINS", "TRUSTED_PROXIES"):
        assert env[key] == {"key": key, "sync": False}


def test_uvicorn_leaves_peer_ip_to_application():
    entrypoint = (REPO_ROOT / "docker-entrypoint.sh").read_text()
    assert "--no-proxy-headers" in entrypoint
    assert "BACKEND_STARTUP_SECONDS:-150" in entrypoint


def test_aplicacao_e_scripts_nao_usam_imagemath():
    """CVE-2026-137940. Remover só junto com o upgrade para Pillow corrigido."""
    this_file = Path(__file__).resolve()
    # Inclui arquivos novos locais e Python embutido em scripts, sem varrer a venv.
    sources = subprocess.check_output(
        [
            "git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--",
            "*.py", "*.pyi", "*.pyx", "*.ipynb", "*.sh", "*.js", "*.ts", "*.tsx", "Dockerfile",
        ],
        cwd=REPO_ROOT,
    )
    forbidden = re.compile(rb"ImageMath|_imagingmath", re.IGNORECASE)
    matches = []
    for name in sources.decode().split("\0"):
        path = REPO_ROOT / name
        if not path.is_file() or path == this_file:
            continue
        for number, line in enumerate(path.read_bytes().splitlines(), 1):
            if forbidden.search(line):
                matches.append(f"{name}:{number}")
    assert not matches, "CVE-2026-137940 — uso de ImageMath em " + ", ".join(matches)
