"""Coleta real do pytest em cada runner. O job final compara as coletas e execuções."""
import hashlib
import json
import os
from pathlib import Path
import sys

from plan import SHARDS

# Contratos do Python que também dependem de arquivos fora do backend.
CONTRACTS = [
    "backend/tests/test_beta_operations.py::test_inventory_covers_excluded_backend_settings",
    "backend/tests/test_legal_acceptance.py::test_privacy_covers_local_invoice_reading_and_matches_server",
    "backend/tests/test_p03_upload_xss_security.py::test_p03_cad_svg_preview_neutralizes_script_and_event_handlers_from_client_name",
    "backend/tests/test_p13_ci_deps_container.py",
]


# Só estas matrizes exercitam casos independentes. Os demais arquivos podem
# compartilhar uma fixture mutável (BOM) ou uma montagem cara em cache.
INDEPENDENT = {"test_prancha_matrix.py", "test_utility_isolation.py", "test_entitlement_ledger.py"}


def partition(ids, index, count):
    if not 1 <= index <= count or len(set(ids)) != len(ids):
        raise ValueError("Partição inválida ou com IDs repetidos")
    modules = {}
    matrices = []
    for node in sorted(ids):
        module = node.split("::", 1)[0]
        if Path(module).name in INDEPENDENT:
            matrices.append(node)
        else:
            modules.setdefault(module, []).append(node)

    # Intercalar as matrizes. Alocar cada módulo inteiro no grupo menor.
    parts = [matrices[i::count] for i in range(count)]
    for group in sorted(modules.values(), key=len, reverse=True):
        min(parts, key=len).extend(group)
    if not all(parts):
        raise ValueError("Partição vazia")
    return sorted(parts[index - 1])


class Shard:
    def __init__(self, index, count):
        self.index, self.count = index, count
        self.passed = []

    def pytest_collection_modifyitems(self, config, items):
        self.ids = sorted(item.nodeid for item in items)
        self.expected = partition(self.ids, self.index, self.count)
        selected = set(self.expected)
        config.hook.pytest_deselected(items=[i for i in items if i.nodeid not in selected])
        # Preserva a ordem original para as fixtures de módulo.
        items[:] = [i for i in items if i.nodeid in selected]

    def pytest_runtest_logreport(self, report):
        if report.when == "call" and report.passed:
            self.passed.append(report.nodeid)

    def receipt(self):
        if sorted(self.passed) != self.expected:
            raise ValueError("Há testes ausentes, pulados, repetidos ou fora da partição")
        digest = hashlib.sha256(json.dumps(self.ids).encode()).hexdigest()
        return {"collection": digest, "total": len(self.ids), "passed": len(self.passed)}


def run(scope, index):
    import pytest

    count = SHARDS if scope == "full" else 1
    targets = {"full": ["backend/tests"], "contracts": CONTRACTS, "inventory": [CONTRACTS[0]]}[scope]
    shard = Shard(index, count)
    code = pytest.main(["-q", "--durations=12", *targets], plugins=[shard])
    if code:
        raise SystemExit(code)
    receipt = shard.receipt()
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as out:
        print(f"part_{index}={json.dumps(receipt)}", file=out)
    print(f"Parte {index}/{count}: {receipt['passed']} de {receipt['total']} testes")


def verify(scope, status, outputs):
    if scope == "none" and status == "skipped":
        return "Somente documentação. Sem testes de backend previstos."
    if scope not in ("full", "contracts", "inventory") or status != "success":
        raise ValueError("Execução do backend incompleta")
    count = SHARDS if scope == "full" else 1
    parts = [json.loads(outputs[f"part_{i}"]) for i in range(1, count + 1)]
    total = parts[0]["total"]
    if (len({(p["collection"], p["total"]) for p in parts}) != 1
            or sum(p["passed"] for p in parts) != total or any(p["passed"] < 1 for p in parts)
            or total < count or (scope == "contracts" and total < len(CONTRACTS))
            or (scope == "inventory" and total != 1)):
        raise ValueError("Coletas divergentes ou cobertura incompleta")
    return f"Backend ({scope}): {total}/{total} testes passaram em {count} parte(s)."


if __name__ == "__main__":
    if sys.argv[1] == "verify":
        print(verify(os.environ["SCOPE"], os.environ["RESULT"], json.loads(os.environ["PARTS"])))
    else:
        run(os.environ["SCOPE"], int(sys.argv[1]))
