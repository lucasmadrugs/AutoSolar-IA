"""Levantamento do RT para 013.11 e 013.13. Coordenadas locais em metros."""

from itertools import combinations
from math import dist, isfinite

from pydantic import BaseModel, ConfigDict, Field

from ..coordinates import sirgas_utm, validate_utm


class Survey(BaseModel):
    # Rascunhos parciais são válidos para salvar, nunca para exportar.
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    uc: str = Field(default="", max_length=40)
    latitude: str = Field(default="", max_length=40)
    longitude: str = Field(default="", max_length=40)
    boundaries: str = Field(default="", max_length=1200)
    derivation: str = Field(default="", max_length=60)
    delivery: str = Field(default="", max_length=60)
    pole: str = Field(default="", max_length=60)
    overhead: bool = False
    height: float | None = None
    attachment: float | None = None
    diameter: float | None = None
    meter_top: float | None = None
    meter_width: float | None = None
    meter_height: float | None = None
    sign_base: float | None = None
    conduit: str = Field(default="", max_length=60)
    rods: int | None = None
    earth_mm2: float | None = None
    resistance: float | None = None


def point(value):
    try:
        x, y = map(float, value.replace(",", ".").split())
        if all(isfinite(v) and abs(v) <= 10000 for v in (x, y)):
            return x, y
    except ValueError:
        pass
    raise ValueError("Use dois deslocamentos numéricos em metros por ponto, leste e norte.")


def side(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def position(p, edges):
    """-1 exterior, 0 na borda, 1 interior."""
    inside = False
    for a, b in edges:
        cross = side(a, b, p)
        if abs(cross) < 1e-7 and dist(a, p) + dist(b, p) <= dist(a, b) + 1e-6:
            return 0
        if (a[1] > p[1]) != (b[1] > p[1]) and (cross > 0) == (b[1] > a[1]):
            inside = not inside
    return 1 if inside else -1


def geometry(s, utm):
    names, vertices = [], []
    for line in s.boundaries.strip().splitlines():
        parts = line.split(maxsplit=2)
        if len(parts) != 3 or len(parts[2]) > 65:
            raise ValueError("Informe ΔE ΔN e rua ou confrontante do trecho até o próximo vértice.")
        vertices.append(point(" ".join(parts[:2])))
        names.append(parts[2])
    if not 3 <= len(vertices) <= 8 or len(set(vertices)) != len(vertices):
        raise ValueError("Informe de 3 a 8 vértices distintos em sequência, sem repetir o primeiro.")
    edges = list(zip(vertices, vertices[1:] + vertices[:1]))
    for a, b in edges:
        for c in vertices:
            if c not in (a, b) and position(c, [(a, b)]) == 0:
                raise ValueError("Há vértices sobrepostos a outras divisas.")
    for (a, b), (c, d) in combinations(edges, 2):
        if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
            raise ValueError("Divisas cruzadas. Confira a sequência dos vértices.")
    start, end = point(s.derivation), point(s.delivery)
    if position((0, 0), edges) != 1 or position(start, edges) != -1 or position(end, edges) != 0:
        raise ValueError("O centroide deve ficar dentro do lote, a derivação fora e a entrega na divisa.")
    for a, b in edges:
        if (
            side(start, end, a) * side(start, end, b) < 0
            and side(a, b, start) * side(a, b, end) < 0
            or (a != end and position(a, [(start, end)]) == 0)
        ):
            raise ValueError("Ramal cruza outra divisa. Necessário desenho específico.")
    pts = [*vertices, start, end, (0, 0)]
    for x, y in pts:
        validate_utm(utm["easting"] + x, utm["northing"] + y)
    xs, ys = zip(*pts)
    scale = next(
        (
            n
            for n in (50, 100, 200, 250, 500, 1000, 2000, 5000)
            if (max(xs) - min(xs)) * 1000 <= 408 * n and (max(ys) - min(ys)) * 1000 <= 270 * n
        ),
        None,
    )
    if not scale or any(dist(a, b) * 1000 / scale < 13 for a, b in combinations(pts, 2)):
        raise ValueError(
            "Pontos coincidentes ou muito próximos na escala A1. Necessário desenho específico."
        )
    return vertices, names, start, end, scale


def elevation_scale(height):
    """Escala que comporta poste e haste na área útil de 331 mm."""
    return next(k for k in (20, 25, 30, 40, 50) if (height + 2400) / k <= 331)


def errors(project, cfg, status):
    s = cfg.site_survey
    utm = status.get("utm")
    issues = []
    if not s:
        return [
            "NDU 013 §7.2.6(a) · falta planta UTM 013.11 com limites, ruas, derivação, ramal e ponto de entrega.",
            "NDU 013 §7.2.6(c) · falta vista frontal real 013.13 com medição, aterramento e placa.",
        ]
    if utm:
        try:
            if (
                not s.uc.strip()
                or s.uc.strip() != cfg.uc_number.strip()
                or sirgas_utm(s.latitude, s.longitude) != {k: v for k, v in utm.items() if k != "epsg"}
            ):
                raise ValueError("Vincule novamente o levantamento à UC e ao centroide atual em Cliente e UC.")
            *_, end, _ = geometry(s, utm)
            f = cfg.official_forms
            if f and f.entry_latitude is not None and f.entry_longitude is not None:
                entry = sirgas_utm(f.entry_latitude, f.entry_longitude)
                if (
                    entry["fuso"] != utm["fuso"]
                    or dist(end, [entry[k] - utm[k] for k in ("easting", "northing")]) > 2
                ):
                    raise ValueError(
                        "Entrega diverge da entrada no memorial. Tolerância de conferência do estudo de 2 m."
                    )
        except ValueError as exc:
            issues.append(f"NDU 013.11 · planta UTM. {exc}")
    if not (project.installation_address or "").strip() or not s.pole.strip():
        issues.append("NDU 013.11 · informe endereço e identificação da derivação da rede.")
    if not s.overhead or (cfg.official_forms and cfg.official_forms.service != "AÉREO"):
        issues.append(
            "Vista frontal 013.13 · somente padrão aéreo no poste auxiliar metálico, ramal reto e saída aérea (NDU 001, des. 18). Para outro padrão, anexar desenho do RT fora do sistema."
        )
    if not (1680 <= (s.meter_top or 0) <= 1720):
        issues.append("NDU 001 p. 53 · topo da caixa entre 1.680 e 1.720 mm do piso.")
    if not (
        s.conduit.strip()
        and 0 < (s.diameter or 0)
        and s.height
        and 0 < s.height <= 10000
        and s.diameter + 3 * elevation_scale(s.height) <= (s.meter_width or 0) <= 1000
        and 200 <= (s.meter_height or 0) < 1500
        and s.meter_top
        and s.sign_base
        and s.attachment
        and s.meter_top < s.sign_base < s.sign_base + 180 < s.attachment < s.height
    ):
        issues.append(
            "Vista frontal 013.13 · confira medidas em mm, eletrodutos, caixa, placa acima da caixa e fixação abaixo do topo do poste."
        )
    # Menor seção de toda a coluna por tipo de ligação, sem inferir categoria
    # pelo inversor. A seção da categoria real pode ser maior e exige o RT.
    floor = 6 if project.connection_type == "Monofásico" else 10
    if s.earth_mm2 and s.earth_mm2 < floor:
        issues.append(
            f"NDU 001 tabelas 16/18 · terra abaixo de {floor} mm². Conferir a categoria real do padrão."
        )
    minimum = 3 if project.connection_type == "Trifásico" else 1
    if not (
        minimum <= (s.rods or 0) <= 100 and 0 < (s.earth_mm2 or 0) <= 1000 and 0 < (s.resistance or 0) <= 20
    ):
        issues.append(
            f"NDU 001 p. 54 e tabelas 16/18 · confira seção do terra, mínimo de {minimum} haste(s) e resistência medida até 20 Ω."
        )
    v = ((project.sizing_details or {}).get("bom") or {}).get("values", {})
    if v and (v.get("rods") != s.rods or v.get("rod") != "2,40 m × 17,30 mm"):
        issues.append(
            "NDU 001 p. 54 · conferir quantidade de hastes e dimensões 2,40 m × 17,30 mm na lista de materiais e no levantamento."
        )
    if cfg.official_forms and s.earth_mm2 != cfg.official_forms.earth_mm2:
        issues.append("Seção do aterramento diverge do memorial MD-SOLAR G22.")
    if not cfg.entrance_environment:
        issues.append("Informe o ambiente para identificar o DPS da entrada.")
    return issues
