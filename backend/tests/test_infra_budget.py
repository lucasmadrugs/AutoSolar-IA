"""A verificação operacional roda isolada, sem banco, rede ou credenciais."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_infra_budget.py"
LIMITS = {"currency": "USD", "alert": 80, "cap": 100}


def reading(spent):
    return {"currency": "USD", "spent": spent, "date": datetime.now(timezone.utc).date().isoformat()}


def run(config=None, usage=None):
    env = {} if config is None else {"INFRA_BUDGET_JSON": json.dumps(config)}
    result = subprocess.run(
        [sys.executable, "-I", str(SCRIPT)], env=env, text=True, capture_output=True,
        input=json.dumps(usage), timeout=10,
    )
    assert "privado" not in result.stdout + result.stderr
    assert not result.stderr
    return result.returncode, [json.loads(line) for line in result.stdout.splitlines()]


def test_disabled_by_default():
    assert run() == (0, [{"event": "infra_budget_disabled"}])


@pytest.mark.parametrize("area", ["supabase", "render", "storage", "egress"])
@pytest.mark.parametrize(("spent", "code", "level"), [
    (79, 0, None), (80, 0, "alert"), (100, 2, "cap"), (101, 2, "cap"),
])
def test_boundaries(area, spent, code, level):
    status, events = run({area: LIMITS}, {area: reading(spent)})
    assert status == code
    if level:
        assert events == [{"event": "operations_alert", "correlation_id": None,
                           "reason": f"infra_{area}_{level}"}]
    else:
        assert events == [{"event": "infra_budget_ok"}]


def test_independent_caps_and_alerts_including_zero():
    status, events = run({
        "storage": {"currency": "USD", "cap": 0},
        "render": {"currency": "USD", "alert": 10},
    }, {"storage": reading(0), "render": reading(10)})
    assert status == 2
    assert {e["reason"] for e in events} == {"infra_storage_cap", "infra_render_alert"}


@pytest.mark.parametrize(("config", "usage"), [
    ({"privado": LIMITS}, {}),
    ({"render": {**LIMITS, "cap": 79}}, {"render": reading(0)}),
    ({"render": {**LIMITS, "alret": 2}}, {"render": reading(0)}),
    ({"render": {"currency": "USD"}}, {}),
    ({"render": LIMITS}, {}),
    ({"render": LIMITS}, {"render": {**reading(1), "currency": "BRL"}}),
    ({"render": LIMITS}, {"render": {**reading(1), "date": "2001-01-01"}}),
    ({"render": LIMITS}, {"render": reading(-1)}),
    ({"render": LIMITS}, {"render": reading(True)}),
    ({"render": LIMITS}, {"render": reading("privado")}),
    ({"render": LIMITS}, {"render": reading(1.5)}),
])
def test_invalid_data_never_becomes_zero(config, usage):
    status, events = run(config, usage)
    assert status == 3
    assert events[0]["reason"].endswith("_invalid")


def test_missing_reading_does_not_hide_another_cap():
    status, events = run({"supabase": LIMITS, "egress": LIMITS}, {"egress": reading(110)})
    assert status == 3
    assert {e["reason"] for e in events} == {"infra_supabase_invalid", "infra_egress_cap"}
