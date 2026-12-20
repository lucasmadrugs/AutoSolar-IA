"""Exporta os campos públicos da busca de concessionárias para uso sem API."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "frontend/src/components/landing/distribuidoras.ts"


def main() -> None:
    sys.path.insert(0, str(ROOT / "backend"))
    from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES

    records = []
    for rule in sorted(CONCESSIONARIAS_CAD_RULES.values(), key=lambda r: r.short_name.casefold()):
        record = {
            "nome": rule.short_name,
            "razao": rule.display_name,
            "grupo": rule.group_name,
            "ufs": sorted(rule.states),
            "norma": rule.norm_code,
        }
        records.append("  " + json.dumps(record, ensure_ascii=False) + ",")
    OUTPUT.write_text(
        "// Arquivo gerado a partir de CONCESSIONARIAS_CAD_RULES. Para atualizar, execute na raiz\n"
        "// backend/.venv/bin/python scripts/gerar_catalogo_landing.py\n"
        "export const distribuidoras = [\n" + "\n".join(records) + "\n];\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
