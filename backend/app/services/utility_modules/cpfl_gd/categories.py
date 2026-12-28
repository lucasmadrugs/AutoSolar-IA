"""Tabela completa de categorias GED 13 (v44.0/v46.0) e limites do Anexo H (GED 15303 v13.0 pp. 56–57)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CpflCategory:
    code: str
    connection_type: str  # "Monofásico" | "Bifásico" | "Trifásico"
    grid_voltage: str  # "127/220" | "220/380"
    range_label: str  # Carga [kW] para A/B, Demanda [kVA] para C
    breaker_a: int
    cable_cu_mm2: int
    cable_al_mm2: int
    conduit_mm: int
    ground_mm2: int
    pole_dan: int
    box_spec: str
    direct_metering: bool
    limit_fn_kw: float | None
    limit_ff_kw: float | None
    limit_fffn_kw: float | None

    @property
    def metering_label(self) -> str:
        return "Medição direta" if self.direct_metering else "Medição indireta (Caixa Tipo H + 3 TCs)"

    @property
    def label(self) -> str:
        return f"{self.code} — {self.connection_type} {self.grid_voltage} V · DJ {self.breaker_a} A ({self.range_label}) · {self.metering_label}"


CATEGORIES: dict[str, CpflCategory] = {
    # Clientes Monofásicos (Tabela 1A / Anexo H p. 56)
    "A1": CpflCategory("A1", "Monofásico", "127/220", "C ≤ 6 kW", 32, 6, 10, 32, 6, 90, "Caixa Tipo II, Tipo E ou Policarbonato", True, 4.0, None, None),
    "A2": CpflCategory("A2", "Monofásico", "127/220", "6 < C ≤ 12 kW", 63, 16, 16, 32, 10, 90, "Caixa Tipo II, Tipo E ou Policarbonato", True, 8.0, None, None),
    "A3": CpflCategory("A3", "Monofásico", "220/380", "C ≤ 10 kW", 32, 6, 10, 32, 6, 90, "Caixa Tipo II, Tipo E ou Policarbonato", True, 7.0, None, None),
    "A4": CpflCategory("A4", "Monofásico", "220/380", "10 < C ≤ 15 kW", 63, 16, 16, 32, 10, 90, "Caixa Tipo II, Tipo E ou Policarbonato", True, 13.0, None, None),
    # Clientes Bifásicos (Tabela 1B / Anexo H p. 56)
    "B1": CpflCategory("B1", "Bifásico", "127/220", "12 ≤ C ≤ 18 kW", 63, 16, 16, 32, 10, 90, "Caixa Tipo II, Tipo E ou Policarbonato", True, 8.0, 13.0, None),
    "B2": CpflCategory("B2", "Bifásico", "127/220", "18 < C ≤ 25 kW", 80, 25, 25, 40, 10, 90, "Caixa Tipo II, Tipo E ou Policarbonato", True, 10.0, 17.0, None),
    "B3": CpflCategory("B3", "Bifásico", "220/380", "15 ≤ C ≤ 25 kW", 63, 16, 16, 32, 10, 90, "Caixa Tipo II, Tipo E ou Policarbonato", True, 13.0, 23.0, None),
    # Clientes Trifásicos 127/220 V (Tabela 1C / Anexo H p. 56)
    "C1": CpflCategory("C1", "Trifásico", "127/220", "D ≤ 23 kVA", 63, 16, 25, 40, 10, 90, "Caixa Tipo III, Tipo E ou Policarbonato", True, 6.0, 11.0, 18.0),
    "C2": CpflCategory("C2", "Trifásico", "127/220", "23 < D ≤ 30 kVA", 80, 25, 25, 40, 10, 90, "Caixa Tipo III, Tipo E ou Policarbonato", True, 9.0, 17.0, 28.0),
    "C3": CpflCategory("C3", "Trifásico", "127/220", "30 < D ≤ 38 kVA", 100, 35, 35, 40, 10, 90, "Caixa Tipo III, Tipo E ou Policarbonato", True, 12.0, 22.0, 38.0),
    "C4": CpflCategory("C4", "Trifásico", "127/220", "38 < D ≤ 47 kVA", 125, 50, 50, 50, 16, 200, "Caixa Tipo H (3 TCs)", False, 15.0, 27.0, 47.0),
    "C5": CpflCategory("C5", "Trifásico", "127/220", "47 < D ≤ 57 kVA", 150, 70, 70, 60, 25, 200, "Caixa Tipo H (3 TCs)", False, 19.0, 33.0, 57.0),
    "C6": CpflCategory("C6", "Trifásico", "127/220", "57 < D ≤ 76 kVA", 200, 95, 95, 60, 35, 300, "Caixa Tipo H (3 TCs)", False, 25.0, 44.0, 75.0),
    # Clientes Trifásicos 220/380 V (Tabela 1C / Anexo H p. 56)
    "C7": CpflCategory("C7", "Trifásico", "220/380", "D ≤ 26 kVA", 40, 10, 16, 40, 6, 90, "Caixa Tipo III, Tipo E ou Policarbonato", True, 8.0, 15.0, 26.0),
    "C8": CpflCategory("C8", "Trifásico", "220/380", "26 < D ≤ 40 kVA", 63, 16, 16, 40, 10, 90, "Caixa Tipo III, Tipo E ou Policarbonato", True, 13.0, 23.0, 41.0),
    "C9": CpflCategory("C9", "Trifásico", "220/380", "40 < D ≤ 52 kVA", 80, 25, 25, 40, 10, 90, "Caixa Tipo III, Tipo E ou Policarbonato", True, 17.0, 30.0, 52.0),
    "C10": CpflCategory("C10", "Trifásico", "220/380", "52 < D ≤ 66 kVA", 100, 35, 35, 40, 10, 200, "Caixa Tipo III, Tipo E ou Policarbonato", True, 22.0, 38.0, 66.0),
    "C11": CpflCategory("C11", "Trifásico", "220/380", "66 < D ≤ 82 kVA", 125, 50, 50, 50, 16, 200, "Caixa Tipo H (3 TCs)", False, 27.0, 47.0, 75.0),
}

DIRECT_METERING_CATEGORIES = frozenset(k for k, v in CATEGORIES.items() if v.direct_metering)
INDIRECT_METERING_CATEGORIES = frozenset(k for k, v in CATEGORIES.items() if not v.direct_metering)

_FN_PHASES = frozenset({"L1", "L2", "L3", "L1-N", "L2-N", "L3-N"})
_FF_PHASES = frozenset({"L1-L2", "L1-L3", "L2-L3"})
_FFFN_PHASES = frozenset({"L1-L2-L3"})


def resolve_inverter_connection_kind(
    connection_type: str | None,
    inverter_phases: str | None,
    inverter_phase: str | None = None,
) -> str | None:
    """Resolve o tipo de ligação elétrica do inversor para consulta no Anexo H: FN, FF ou FFFN."""
    phases = str(inverter_phases or "").strip().upper()
    if phases in _FN_PHASES:
        return "FN"
    if phases in _FF_PHASES:
        return "FF"
    if phases in _FFFN_PHASES:
        return "FFFN"
    inv_p = str(inverter_phase or "").strip().lower()
    if inv_p.startswith("mono"):
        return "FN"
    if inv_p.startswith("bif"):
        return "FF"
    if inv_p.startswith("tri"):
        return "FFFN"
    if connection_type == "Monofásico":
        return "FN"
    if connection_type == "Bifásico":
        return "FF"
    if connection_type == "Trifásico":
        return "FFFN"
    return None


def total_inverters_nominal_kw(project: Any) -> float:
    """Retorna a somatória da potência nominal de todos os inversores (Anexo H Nota 3)."""
    sizing = getattr(project, "sizing_details", None) or {}
    qty = int(sizing.get("inverter_quantity") or 1)
    unit_kw = sizing.get("inverter_unit_power_kw")
    total_kw = float(getattr(project, "inverter_power_kw", 0.0) or 0.0)
    if qty > 1 and unit_kw not in (None, ""):
        computed = round(float(qty) * float(unit_kw), 3)
        return max(total_kw, computed)
    return round(total_kw, 3)


def check_anexo_h(category_code: str | None, inv_conn_kind: str | None, total_inv_kw: float) -> dict[str, Any]:
    """Valida a somatória nominal dos inversores contra o limite exato do Anexo H (GED 15303 v13.0 pp. 56–57)."""
    code = str(category_code or "").strip().upper()
    cat = CATEGORIES.get(code)
    if cat is None:
        return {
            "category": code or None,
            "inv_conn_kind": inv_conn_kind,
            "limit_kw": None,
            "total_inv_kw": round(float(total_inv_kw), 3),
            "ok": False,
            "error": None,
        }
    if inv_conn_kind not in ("FN", "FF", "FFFN"):
        return {
            "category": cat.code,
            "inv_conn_kind": inv_conn_kind,
            "limit_kw": None,
            "total_inv_kw": round(float(total_inv_kw), 3),
            "ok": False,
            "error": (
                f"GED 15303 v13.0 Anexo H (Nota 4, p. 57) · Declare as fases de conexão do inversor "
                f"para validar a categoria {cat.code}."
            ),
        }
    limit_map = {
        "FN": cat.limit_fn_kw,
        "FF": cat.limit_ff_kw,
        "FFFN": cat.limit_fffn_kw,
    }
    limit_kw = limit_map[inv_conn_kind]
    if limit_kw is None:
        return {
            "category": cat.code,
            "inv_conn_kind": inv_conn_kind,
            "limit_kw": None,
            "total_inv_kw": round(float(total_inv_kw), 3),
            "ok": False,
            "error": (
                f"GED 15303 v13.0 Anexo H (pp. 56–57) · Ligação de inversor '{inv_conn_kind}' não admitida "
                f"na categoria {cat.code} ({cat.connection_type} {cat.grid_voltage} V)."
            ),
        }
    if float(total_inv_kw) > limit_kw + 1e-6:
        return {
            "category": cat.code,
            "inv_conn_kind": inv_conn_kind,
            "limit_kw": limit_kw,
            "total_inv_kw": round(float(total_inv_kw), 3),
            "ok": False,
            "error": (
                f"GED 15303 v13.0 Anexo H (pp. 56–57) · Soma dos inversores ({total_inv_kw:.2f} kW) em "
                f"ligação {inv_conn_kind} excede o limite de {limit_kw:.0f} kW da categoria {cat.code} "
                f"({cat.connection_type} {cat.grid_voltage} V)."
            ),
        }
    return {
        "category": cat.code,
        "inv_conn_kind": inv_conn_kind,
        "limit_kw": limit_kw,
        "total_inv_kw": round(float(total_inv_kw), 3),
        "ok": True,
        "error": None,
    }


def validate_category_compatibility(
    category_code: str | None,
    connection_type: str | None,
    grid_voltage: str | None,
    entrance_breaker_a: int | None,
) -> list[str]:
    """Confere coerência entre categoria GED 13, tipo de ligação, tensão e disjuntor geral."""
    code = str(category_code or "").strip().upper()
    if not code:
        return []
    cat = CATEGORIES.get(code)
    if cat is None:
        return [f"GED 13 v46.0 (tab. conf. v44.0) · Categoria '{code}' inexistente (válidas: A1–A4, B1–B3, C1–C11)."]
    errors: list[str] = []
    if connection_type and cat.connection_type != connection_type:
        errors.append(
            f"GED 13 v46.0 (Tab. 1) · Categoria {cat.code} é {cat.connection_type}, divergente da ligação '{connection_type}'."
        )
    if grid_voltage and cat.grid_voltage != grid_voltage:
        errors.append(
            f"GED 13 v46.0 (Tab. 1) · Categoria {cat.code} exige rede {cat.grid_voltage} V, divergente de '{grid_voltage} V'."
        )
    if entrance_breaker_a is not None and int(entrance_breaker_a) != cat.breaker_a:
        errors.append(
            f"GED 13 v46.0 (Tab. 1) · Categoria {cat.code} exige disjuntor geral de {cat.breaker_a} A "
            f"(informado: {entrance_breaker_a} A)."
        )
    if not cat.direct_metering:
        errors.append(
            f"GED 13 v46.0 (Tab. 1C / item 6.8) · Categoria {cat.code} ({cat.range_label}, DJ {cat.breaker_a} A) "
            "exige medição indireta com Caixa Tipo H e 3 TCs — fora do escopo BT medição direta."
        )
    return errors


def infer_category_from_entry(
    connection_type: str | None,
    grid_voltage: str | None,
    entrance_breaker_a: int | None,
) -> CpflCategory | None:
    """Inferência conservadora apenas quando ligação + tensão + DJ mapeiam unicamente uma categoria GED 13."""
    if not (connection_type and grid_voltage and entrance_breaker_a):
        return None
    matches = [
        cat
        for cat in CATEGORIES.values()
        if cat.connection_type == connection_type
        and cat.grid_voltage == grid_voltage
        and cat.breaker_a == int(entrance_breaker_a)
    ]
    return matches[0] if len(matches) == 1 else None
