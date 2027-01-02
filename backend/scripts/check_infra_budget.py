"""Verifica o gasto acumulado informado pelo operador. Ver docs/operacao/gastos.md."""
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.observability import alert

AREAS = {"supabase", "render", "storage", "egress"}


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError
    return fields


def parse(raw: str) -> dict:
    data = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or not data or data.keys() - AREAS:
        raise ValueError
    return data


def cents(value) -> bool:
    return type(value) is int and value >= 0


def valid_limits(limits) -> bool:
    if not isinstance(limits, dict) or limits.keys() - {"currency", "alert", "cap"}:
        return False
    currency = limits.get("currency")
    if not isinstance(currency, str) or not re.fullmatch("[A-Z]{3}", currency):
        return False
    levels = [limits[key] for key in ("alert", "cap") if key in limits]
    return bool(levels) and all(map(cents, levels)) and (len(levels) == 1 or levels[0] < levels[1])


def main() -> int:
    raw = os.environ.get("INFRA_BUDGET_JSON", "")
    if not raw:
        print('{"event":"infra_budget_disabled"}')
        return 0

    try:
        budgets = parse(raw)
        if not all(map(valid_limits, budgets.values())):
            raise ValueError
    except (ValueError, RecursionError):
        alert("infra_config_invalid")
        return 3

    try:
        usage = parse(sys.stdin.read())
        if usage.keys() - budgets.keys():
            raise ValueError
    except (ValueError, RecursionError):
        alert("infra_usage_invalid")
        return 3

    today = datetime.now(timezone.utc).date().isoformat()
    events = []
    for area, limits in budgets.items():
        reading = usage.get(area)
        if (not isinstance(reading, dict) or reading.keys() != {"date", "currency", "spent"}
                or reading["date"] != today or reading["currency"] != limits["currency"]
                or not cents(reading["spent"])):
            events.append((3, f"infra_{area}_invalid"))
        elif "cap" in limits and reading["spent"] >= limits["cap"]:
            events.append((2, f"infra_{area}_cap"))
        elif "alert" in limits and reading["spent"] >= limits["alert"]:
            events.append((0, f"infra_{area}_alert"))

    if not events:
        print('{"event":"infra_budget_ok"}')
        return 0
    for _, reason in events:
        alert(reason)
    return max(code for code, _ in events)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
    sys.exit(main())
