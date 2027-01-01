import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

from backend import Shard, partition, verify
from plan import INVENTORY, SHARDS, changed, plan


class ScopeTest(unittest.TestCase):
    def test_pr(self):
        doc = "docs/guia.md"
        front, back = "frontend/src/app/page.tsx", "backend/app/main.py"
        for paths, expected in [
            ([doc, "README.md", "frontend/AGENTS.md", "frontend/README.md", "backend/README.md"], ("none", False, False)),
            ([INVENTORY], ("inventory", False, False)),
            ([front, doc], ("contracts", True, True)),
            ([back, doc], ("full", False, True)),
            ([front, back], ("full", True, True)),
            (["docs/auditoria_unifilar/modelo_norma.json"], ("full", True, True)),
            ([".github/workflows/ci.yml"], ("full", True, True)),
            (["Dockerfile"], ("full", True, True)),
            (["novo"], ("full", True, True)),
            ([], ("full", True, True)),
        ]:
            with self.subTest(paths=paths):
                result = plan(paths, "pull_request")
                self.assertEqual((result["backend"], result["frontend"], result["container"]), expected)
                self.assertEqual(result["shards"], list(range(1, SHARDS + 1)) if expected[0] == "full" else [1])
        self.assertEqual(plan([doc], "push"), plan([], "pull_request"))

    def test_rename_delete_and_large_diff(self):
        with tempfile.TemporaryDirectory() as root:
            def git(*args):
                subprocess.run(["git", "-C", root, *args], check=True)
            def commit():
                git("add", ".")
                git("-c", "user.name=CI", "-c", "user.email=ci@example.invalid", "commit", "-qm", "test")
            git("init", "-q")
            p = Path(root)
            for folder in ["frontend", "backend", "docs"]:
                (p / folder).mkdir()
            (p / "frontend/page").write_text("page")
            (p / "backend/file").write_text("file")
            commit()
            (p / "frontend/page").rename(p / "docs/page.md")
            (p / "backend/file").unlink()
            for i in range(301):
                (p / f"docs/{i}.md").touch()
            (p / "docs/linha\nnova.md").touch()
            commit()
            paths = changed("HEAD^", "HEAD", cwd=root)
            self.assertEqual(len(paths), 305)
            self.assertIn("docs/linha\nnova.md", paths)
            self.assertEqual(plan(paths, "pull_request"), plan([], "pull_request"))


class ShardTest(unittest.TestCase):
    def test_shared_module_stays_together_but_matrices_fan_out(self):
        bom = [f"tests/test_bom.py::case_{i}" for i in range(44)]
        files = ["prancha_matrix", "utility_isolation", "entitlement_ledger"]
        matrix = [f"tests/test_{name}.py::case_{i}" for name in files for i in range(64)]
        parts = [partition(bom + matrix, i, SHARDS) for i in range(1, SHARDS + 1)]
        self.assertEqual(sum(bool(set(p) & set(bom)) for p in parts), 1)
        for name in files:
            self.assertTrue(all(any(name in node for node in p) for p in parts))
        self.assertCountEqual(sum(parts, []), bom + matrix)

    def test_reduced_scopes_fail_closed(self):
        self.assertIn("documentação", verify("none", "skipped", {}))
        part = {"collection": "same", "passed": 1, "total": 1}
        self.assertIn("1/1", verify("inventory", "success", {"part_1": json.dumps(part)}))
        with self.assertRaises(ValueError):
            verify("contracts", "success", {"part_1": json.dumps(part)})
        for scope in ("contracts", "inventory", "full", ""):
            with self.assertRaises(ValueError):
                verify(scope, "skipped", {})

    def test_exact_union_and_receipts(self):
        ids = [f"case[{i}]" for i in range(1491)]
        union, outputs = [], {}
        for index in range(1, SHARDS + 1):
            part = Shard(index, SHARDS)
            items = [SimpleNamespace(nodeid=s) for s in (ids if index % 2 else reversed(ids))]
            config = SimpleNamespace(hook=SimpleNamespace(pytest_deselected=lambda items: None))
            part.pytest_collection_modifyitems(config, items)
            for item in items:
                union.append(item.nodeid)
                part.pytest_runtest_logreport(SimpleNamespace(nodeid=item.nodeid, when="call", passed=True))
            outputs[f"part_{index}"] = json.dumps(part.receipt())
            part.passed.pop()
            with self.assertRaises(ValueError):
                part.receipt()
        self.assertCountEqual(union, ids)
        self.assertIn(str(len(ids)), verify("full", "success", outputs))
        with self.assertRaises(ValueError):
            verify("full", "failure", outputs)
        with self.assertRaises(ValueError):
            verify("full", "skipped", {})
        with self.assertRaises(KeyError):
            verify("full", "success", {})
        outputs["part_1"] = json.dumps({**json.loads(outputs["part_1"]), "collection": "outra"})
        with self.assertRaises(ValueError):
            verify("full", "success", outputs)
        for bad_ids in [[], ["a", "a"]]:
            with self.assertRaises(ValueError):
                partition(bad_ids, 1, 1)
