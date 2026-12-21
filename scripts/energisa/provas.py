"""Provas sintéticas offline. Usar o mesmo ambiente de testes da aplicação."""

from io import StringIO
from pathlib import Path

import ezdxf
from app.services.cad_reference import reference_project
from app.services.homologation_service import generate_unifilar_pdf
from app.services.utility_modules.energisa_anexos import (
    compensation,
    printing,
    template,
    workbook,
)
from app.services.utility_modules.energisa_anexos.mapping import map_inputs
from test_energisa_forms import fixture

BASE = Path(__file__).resolve().parents[2] / "docs/energisa"
OUT = BASE / "provas"


def generate():
    OUT.mkdir(parents=True, exist_ok=True)
    (BASE / "abas-em-branco.pdf").write_bytes(printing.render(template("xlsm"), tuple(range(4, 13))))
    for large, name in ((False, "bt-4kw"), (True, "bt-12kw")):
        project, cfg = fixture(large=large, n=0 if large else 8)
        cells, errors = map_inputs(project, cfg, "ESS")
        if errors:
            raise ValueError(errors)
        data = workbook.fill(cells)
        (OUT / (name + ".pdf")).write_bytes(printing.render(data, workbook.pages_for(cells), cells))
        if cfg.credit_allocations:
            (OUT / "anexo-iii.pdf").write_bytes(compensation.generate(project, cfg))
    for name, utility, phase, count in (
        ("mono", "Energisa TO", "Monofásico", 8),
        ("bi", "Energisa Sul-Sudeste", "Bifásico", 8),
        ("tri", "Energisa Sul-Sudeste", "Trifásico", 21),
    ):
        project = reference_project(utility, phase, count, 555, 500)
        dxf, pdf = generate_unifilar_pdf(project, None)
        doc = ezdxf.read(StringIO(dxf.decode()))
        assert not doc.audit().errors
        assert len(doc.modelspace().query('INSERT[name=="ENERGISA_MODULO_FV"]')) == count
        (OUT / (name + ".pdf")).write_bytes(pdf)
        (OUT / (name + ".dxf")).write_bytes(dxf)


if __name__ == "__main__":
    generate()
