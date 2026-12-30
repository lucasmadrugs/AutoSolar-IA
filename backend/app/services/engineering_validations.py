"""Validações elétricas e fronteiras exatas do recorte Energisa Sul-Sudeste (NDU 013 v9.0 / NBR 16690 / NBR 5410)."""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from app.schemas.engineering import EngineeringFinding, EngineeringResult

INACTIVE_INMETRO_STATUSES = {"inativo", "suspenso", "cancelado", "vencido", "revogado"}

NORMATIVE_SOURCES: dict[str, dict[str, Any]] = {
    "vmp_mppt": {
        "norm_ref": "ABNT NBR 16690 / Datasheet do inversor",
        "detail": "Vmp corrigida a 70 °C (mínimo) e T_min (máximo) deve permanecer dentro da janela MPPT.",
        "uncertainty": "Quando βVmp não consta no datasheet, adota-se premissa conservadora -0,35 %/°C.",
    },
    "mppt_current": {
        "norm_ref": "ABNT NBR 16690 / Datasheet do inversor",
        "detail": "Soma de Imp e Isc em paralelo no mesmo MPPT não pode exceder os limites declarados.",
        "uncertainty": None,
    },
    "gpv_fuse_factor": {
        "norm_ref": "ABNT NBR 16690 / IEC 62548",
        "detail": "Conferir proteção gPV por MPPT e coordenação com módulo e cabo. Fator mínimo pendente.",
        "uncertainty": (
            "bom_electrical.py legado usa 1,4×Isc. Este validador aplica 1,5×Isc (critério conservador). "
            "Na ESS, a NDU não fixa o fator. Conferir desvios com o RT (prática ESS-1)."
        ),
    },
    "voltage_drop": {
        "norm_ref": "ABNT NBR 16690 / ABNT NBR 5410 / NDU 013 v9.0",
        "detail": "Queda de tensão máxima CC ≤ 3,00% e CA ≤ 2,00%.",
        "uncertainty": None,
    },
    "dps": {
        "norm_ref": "ABNT NBR 16690 / ABNT NBR 5410 / NDU 001 v7.0 p. 51",
        "detail": "Ucpv ≥ 1,1×Voc_max_corr; Uc ≥ V_fase; Imax ≥ In.",
        "uncertainty": "DU-SOLAR usa unidade A e MD-SOLAR exige kA (In vs Imax sob confirmação do RT).",
    },
    "grounding": {
        "norm_ref": "NDU 001 v7.0 p. 54 / ABNT NBR 5410",
        "detail": "Resistência de aterramento medida ≤ 20,0 Ω; nunca assumir valor fixo ('R <= 10 Ω') sem medição.",
        "uncertainty": "Sem medição registrada, emite pronto_blocker em vez de declarar conformidade fictícia.",
    },
    "short_circuit_selectivity": {
        "norm_ref": "ABNT NBR 5410 / NBR IEC 60898 / 60947-2",
        "detail": "Icu ≥ Icc presumido, Ib_proj ≤ In_FV ≤ Iz_CA e seletividade In_FV ≤ In_geral.",
        "uncertainty": "Sem carta de curto-circuito / Icc presumido, bloqueia apenas pronto declarando a limitação.",
    },
    "ess_table5": {
        "norm_ref": "NDU 013 v9.0 §8.2 Tabela 5",
        "detail": "ESS 127/220 V: Mono ≤ 8,80 kW, Bi ≤ 17,70 kW, Tri ≤ 75,00 kW.",
        "uncertainty": "Conferir rede 254 V (Tabela 8, até 23 kW mono/bi). O limite elétrico não amplia o escopo dos desenhos.",
    },
    "equipment_docs": {
        "norm_ref": "Portarias INMETRO 140/2022 e 515/2023",
        "detail": "Exige datasheet, certificado INMETRO ativo e modelo idêntico ao projetado.",
        "uncertainty": None,
    },
}

EPS = 1e-6


def _norm_model(text: str | None) -> str:
    return (text or "").strip().casefold()


def _parse_fuse_rating_a(fuse_spec: str) -> float | None:
    if not fuse_spec or "sem fus" in fuse_spec.lower():
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*A\b", fuse_spec, re.IGNORECASE)
    if not m:
        return None
    return float(m.group(1).replace(",", "."))


def _phase_voltage_v(eng: EngineeringResult) -> float:
    is_tri = "Trifásico" in (eng.equipment.inverter_phase or "")
    if is_tri:
        return round(eng.ac_circuit.nominal_voltage_v / math.sqrt(3), 2)
    return float(eng.ac_circuit.nominal_voltage_v)


def _models_compatible(project_model: str, doc_model: str) -> bool:
    np = _norm_model(project_model)
    nd = _norm_model(doc_model)
    return bool(np and np == nd)


def active_certificate(doc: Any, model: str) -> bool:
    from app.services.equipment_library import verified_catalog_document

    if not doc or not _models_compatible(model, getattr(doc, "model_name", "")):
        return False
    if getattr(doc, "integrador_id", None) is None:
        return verified_catalog_document(doc) and bool(doc.id) and (doc.specs_json or {}).get("inmetro_status") == "Ativo"
    # Ficha enviada pelo integrador exige conferência registrada no projeto.
    # specs_json é informado pelo próprio usuário e não certifica um upload.
    from app.models.equipment_document import EquipmentDocument

    if isinstance(doc, EquipmentDocument) or getattr(doc, "datasheet_source_type", None) in {"custom_upload", "reference"}:
        return False
    specs = getattr(doc, "specs_json", None) or {}
    return bool(
        getattr(doc, "id", None)
        and getattr(doc, "inmetro_url", None)
        and str(getattr(doc, "inmetro_registry", "") or "").strip()
        and str(specs.get("inmetro_status") or "").strip().casefold() == "ativo"
    )


def evaluate_electrical_validations(
    project: Any,
    eng: EngineeringResult,
    cfg_dict: dict[str, Any],
    mod_doc: Any = None,
    inv_doc: Any = None,
) -> tuple[list[EngineeringFinding], list[EngineeringFinding], list[EngineeringFinding]]:
    """Retorna (hard_blockers, pronto_blockers, alerts) com fronteiras numéricas exatas."""
    hard: list[EngineeringFinding] = []
    pronto: list[EngineeringFinding] = []
    alerts: list[EngineeringFinding] = []

    from app.services.ess_review import is_ess as matches_ess

    is_ess = matches_ess(eng.utility_company)
    eq = eng.equipment
    dc = eng.dc_circuit
    ac = eng.ac_circuit
    conn_type = str(getattr(project, "connection_type", "") or "")
    grid = str(cfg_dict.get("grid_voltage") or (eng.frozen_inputs or {}).get("grid_voltage") or "")

    # 0. Voc máxima corrigida contra limite CC do inversor
    if not dc.voc_within_limit or dc.voc_max_corrected_v > dc.dc_voltage_limit_v + EPS:
        hard.append(
            EngineeringFinding(
                code="VOC_EXCEDE_LIMITE",
                title="Voc máxima corrigida excede limite CC do inversor",
                detail=f"Voc_max = {dc.voc_max_corrected_v:.1f} V > limite CC = {dc.dc_voltage_limit_v} V.",
                norm_ref=NORMATIVE_SOURCES["vmp_mppt"]["norm_ref"],
                severity="hard_blocker",
                source_rule="voc_cold_limit",
            )
        )

    # 1. Janela MPPT (Vmp quente 70°C e Vmp frio T_min)
    if eq.inverter_mppt_min_v is not None and dc.vmpp_min_hot_v < eq.inverter_mppt_min_v - EPS:
        hard.append(
            EngineeringFinding(
                code="VMP_QUENTE_ABAIXO_MPPT",
                title="Vmp quente abaixo da janela MPPT",
                detail=(
                    f"Vmp mínima a 70 °C = {dc.vmpp_min_hot_v:.2f} V < "
                    f"MPPT mín. {eq.inverter_mppt_min_v:.2f} V."
                ),
                norm_ref=NORMATIVE_SOURCES["vmp_mppt"]["norm_ref"],
                severity="hard_blocker",
                source_rule="vmp_hot_mppt_min",
                uncertainty=NORMATIVE_SOURCES["vmp_mppt"]["uncertainty"] if eq.module_beta_vmp_is_default else None,
            )
        )
    if eq.inverter_mppt_max_v is not None and dc.vmpp_max_cold_v > eq.inverter_mppt_max_v + EPS:
        hard.append(
            EngineeringFinding(
                code="VMP_FRIO_ACIMA_MPPT",
                title="Vmp frio acima da janela MPPT",
                detail=(
                    f"Vmp máxima a frio = {dc.vmpp_max_cold_v:.2f} V > "
                    f"MPPT máx. {eq.inverter_mppt_max_v:.2f} V."
                ),
                norm_ref=NORMATIVE_SOURCES["vmp_mppt"]["norm_ref"],
                severity="hard_blocker",
                source_rule="vmp_cold_mppt_max",
                uncertainty=NORMATIVE_SOURCES["vmp_mppt"]["uncertainty"] if eq.module_beta_vmp_is_default else None,
            )
        )

    # 2. Correntes Imp e Isc por MPPT
    mppt_parallel = Counter(s.mppt_index for s in eng.strings)
    max_par = max(mppt_parallel.values(), default=1)
    is_micro = eq.inverter_type == "micro"
    eff_par = 1 if is_micro else max_par
    imp_mppt = round(eq.module_imp_a * eff_par, 4)
    isc_mppt = round(eq.module_isc_a * eff_par, 4)

    if eq.inverter_max_input_current_a is not None and imp_mppt > eq.inverter_max_input_current_a + EPS:
        hard.append(
            EngineeringFinding(
                code="MPPT_IMP_EXCEDIDO",
                title="Corrente Imp por MPPT excede limite do inversor",
                detail=(
                    f"Imp por MPPT = {imp_mppt:.2f} A ({eff_par} string(s)) > "
                    f"I_in máx. = {eq.inverter_max_input_current_a:.2f} A."
                ),
                norm_ref=NORMATIVE_SOURCES["mppt_current"]["norm_ref"],
                severity="hard_blocker",
                source_rule="mppt_imp_limit",
            )
        )
    if eq.inverter_max_isc_a is None:
        pronto.append(
            EngineeringFinding(
                code="MPPT_ISC_DESCONHECIDO",
                title="Isc máxima por MPPT não informada na ficha do inversor",
                detail="Informe inverter_max_isc_a do datasheet para validar curto-circuito CC por MPPT.",
                norm_ref=NORMATIVE_SOURCES["mppt_current"]["norm_ref"],
                severity="pronto_blocker",
                source_rule="mppt_isc_required",
            )
        )
    elif isc_mppt > eq.inverter_max_isc_a + EPS:
        hard.append(
            EngineeringFinding(
                code="MPPT_ISC_EXCEDIDO",
                title="Corrente Isc por MPPT excede limite do inversor",
                detail=(
                    f"Isc por MPPT = {isc_mppt:.2f} A ({eff_par} string(s)) > "
                    f"Isc máx. = {eq.inverter_max_isc_a:.2f} A."
                ),
                norm_ref=NORMATIVE_SOURCES["mppt_current"]["norm_ref"],
                severity="hard_blocker",
                source_rule="mppt_isc_limit",
            )
        )

    # 3. Strings em paralelo (>= 3) e coordenação de fusível gPV
    ratings = [(s.mppt_index, _parse_fuse_rating_a(s.fuse_spec)) for s in eng.strings]
    if dc.gpv_fuse_required or max_par >= 3 or (is_ess and any(a is not None for _, a in ratings)):
        min_gpv = round(1.5 * eq.module_isc_a, 4)
        max_candidates = [v for v in (eq.module_max_fuse_a, dc.dc_ampacity_corrected_a) if v is not None]
        if is_ess:
            # ESS-1 · teto de segurança do produto, não um fator prescrito pela NDU.
            max_candidates.append(2.4 * eq.module_isc_a)
        below_legacy = False
        max_gpv = min(max_candidates) if max_candidates else None
        has_missing_fuse = False
        has_low_fuse = False
        has_coord_fuse = False
        for channel, rating in ratings:
            if mppt_parallel[channel] < 3 and (not is_ess or rating is None):
                continue
            if rating is None or rating <= 0:
                has_missing_fuse = True
            elif max_gpv is not None and rating > max_gpv + EPS:
                has_coord_fuse = True
            elif rating < min_gpv - EPS:
                has_low_fuse = True
                below_legacy |= rating < 1.4 * eq.module_isc_a - EPS
        if has_missing_fuse:
            hard.append(
                EngineeringFinding(
                    code="FUSIVEL_GPV_NECESSARIO",
                    title="Fusível gPV obrigatório para 3+ strings em paralelo",
                    detail=(
                        f"Arranjo possui {max_par} strings em paralelo no mesmo MPPT sem fusível gPV especificado "
                        f"(mínimo recomendado 1,5 × Isc = {min_gpv:.2f} A)."
                    ),
                    norm_ref=NORMATIVE_SOURCES["gpv_fuse_factor"]["norm_ref"],
                    severity="hard_blocker",
                    source_rule="gpv_fuse_required",
                    uncertainty=NORMATIVE_SOURCES["gpv_fuse_factor"]["uncertainty"],
                )
            )
        if has_low_fuse:
            pronto.append(
                EngineeringFinding(
                    code="FUSIVEL_GPV_INSUFICIENTE",
                    title="Fusível gPV abaixo de 1,5 × Isc",
                    detail=(
                        "Abaixo de 1,4 × Isc. Redimensione o fusível. A confirmação não dispensa este piso."
                        if below_legacy else
                        f"Entre 1,4 e 1,5 × Isc. Piso recomendado de 1,5 × Isc ({min_gpv:.2f} A). Confirmar com o RT."
                    ),
                    norm_ref=NORMATIVE_SOURCES["gpv_fuse_factor"]["norm_ref"],
                    severity="pronto_blocker",
                    source_rule="gpv_below_floor" if below_legacy else "gpv_fuse_min",
                    uncertainty=NORMATIVE_SOURCES["gpv_fuse_factor"]["uncertainty"],
                )
            )
        if has_coord_fuse:
            hard.append(
                EngineeringFinding(
                    code="FUSIVEL_GPV_COORDENACAO",
                    title="Fusível gPV acima do limite de coordenação",
                    detail=f"Fusível gPV excede o limite coordenado ({max_gpv:.2f} A)." + (" Verifique 2,4 × Isc, módulo e cabo." if is_ess else ""),
                    norm_ref=NORMATIVE_SOURCES["gpv_fuse_factor"]["norm_ref"],
                    severity="hard_blocker",
                    source_rule="gpv_fuse_max",
                )
            )

    # 4. Ampacidade CC e quedas de tensão CC (3,00%) / CA (2,00%)
    if dc.dc_ampacity_corrected_a is not None and dc.dc_design_current_a > dc.dc_ampacity_corrected_a + EPS:
        hard.append(
            EngineeringFinding(
                code="AMPACIDADE_CC_EXCEDIDA",
                title="Corrente de projeto CC excede ampacidade do cabo",
                detail=(
                    f"I_proj,CC = {dc.dc_design_current_a:.2f} A > Iz_CC = {dc.dc_ampacity_corrected_a:.2f} A."
                ),
                norm_ref="ABNT NBR 16612 / ABNT NBR 16690",
                severity="hard_blocker",
                source_rule="dc_ampacity",
            )
        )
    if dc.dc_voltage_drop_percent > 3.00 + EPS:
        hard.append(
            EngineeringFinding(
                code="QUEDA_TENSAO_CC_EXCEDIDA",
                title="Queda de tensão CC acima de 3,00%",
                detail=f"ΔV_CC = {dc.dc_voltage_drop_percent:.2f}% > 3,00%.",
                norm_ref=NORMATIVE_SOURCES["voltage_drop"]["norm_ref"],
                severity="hard_blocker",
                source_rule="dc_voltage_drop",
            )
        )
    if ac.ac_voltage_drop_percent > 2.00 + EPS:
        hard.append(
            EngineeringFinding(
                code="QUEDA_TENSAO_CA_EXCEDIDA",
                title="Queda de tensão CA acima de 2,00%",
                detail=f"ΔV_CA = {ac.ac_voltage_drop_percent:.2f}% > 2,00%.",
                norm_ref=NORMATIVE_SOURCES["voltage_drop"]["norm_ref"],
                severity="hard_blocker",
                source_rule="ac_voltage_drop",
            )
        )

    # 5. DPS CC / CA por parâmetros reais
    if dc.dc_spd_ucpv_v is not None and dc.dc_spd_ucpv_v < 1.1 * dc.voc_max_corrected_v - EPS:
        hard.append(
            EngineeringFinding(
                code="DPS_CC_UCPV_BAIXA",
                title="Ucpv do DPS CC insuficiente",
                detail=(
                    f"Ucpv = {dc.dc_spd_ucpv_v:.1f} V < 1,1 × Voc_max = {1.1 * dc.voc_max_corrected_v:.1f} V."
                ),
                norm_ref=NORMATIVE_SOURCES["dps"]["norm_ref"],
                severity="hard_blocker",
                source_rule="dps_dc_ucpv",
            )
        )
    if (
        dc.dc_spd_in_ka is not None
        and dc.dc_spd_imax_ka is not None
        and dc.dc_spd_imax_ka < dc.dc_spd_in_ka - EPS
    ):
        hard.append(
            EngineeringFinding(
                code="DPS_CC_IMAX_MENOR_IN",
                title="DPS CC com Imax menor que In",
                detail=f"Imax = {dc.dc_spd_imax_ka:g} kA < In = {dc.dc_spd_in_ka:g} kA.",
                norm_ref=NORMATIVE_SOURCES["dps"]["norm_ref"],
                severity="hard_blocker",
                source_rule="dps_dc_imax",
            )
        )
    v_phase = _phase_voltage_v(eng)
    ac_dps_bad = (
        (ac.ac_spd_uc_v is not None and ac.ac_spd_uc_v < v_phase - EPS)
        or (
            ac.ac_spd_in_ka is not None
            and ac.ac_spd_imax_ka is not None
            and ac.ac_spd_imax_ka < ac.ac_spd_in_ka - EPS
        )
    )
    if ac_dps_bad:
        hard.append(
            EngineeringFinding(
                code="DPS_CA_INCOMPATIVEL",
                title="DPS CA incompatível com tensão de fase ou Imax < In",
                detail=(
                    f"Uc = {ac.ac_spd_uc_v} V (mín. {v_phase:.1f} V), "
                    f"In = {ac.ac_spd_in_ka} kA, Imax = {ac.ac_spd_imax_ka} kA."
                ),
                norm_ref=NORMATIVE_SOURCES["dps"]["norm_ref"],
                severity="hard_blocker",
                source_rule="dps_ac_params",
            )
        )
    if (
        (is_ess and any((v or 0) <= 0 for v in (
            dc.dc_spd_in_ka, dc.dc_spd_imax_ka, ac.ac_spd_in_ka, ac.ac_spd_imax_ka
        )))
        or not dc.dc_spd_ucpv_v
        or not ac.ac_spd_uc_v
        or dc.dc_spd_in_ka is None
        or dc.dc_spd_imax_ka is None
        or ac.ac_spd_in_ka is None
        or ac.ac_spd_imax_ka is None
    ):
        pronto.append(
            EngineeringFinding(
                code="DPS_PARAMETROS_AUSENTES",
                title="Parâmetros reais de DPS CC/CA incompletos",
                detail="Informe Uc, Ucpv (V), In e Imax (kA) dos DPS CC e CA para liberar exportação como pronto.",
                norm_ref=NORMATIVE_SOURCES["dps"]["norm_ref"],
                severity="pronto_blocker",
                source_rule="dps_params_required",
                uncertainty=NORMATIVE_SOURCES["dps"]["uncertainty"],
            )
        )

    # 6. Aterramento (NDU 001 v7.0 p. 54 — <= 20,0 Ω, sem texto fixo "R <= 10 Ω")
    if eng.grounding_measured_ohm is None:
        pronto.append(
            EngineeringFinding(
                code="ATERRAMENTO_NAO_MEDIDO",
                title="Resistência de aterramento não medida/registrada",
                detail="Registre a medição em campo (limite NDU 001 v7.0 p. 54: ≤ 20,0 Ω).",
                norm_ref=NORMATIVE_SOURCES["grounding"]["norm_ref"],
                severity="pronto_blocker",
                source_rule="grounding_measured_required",
                uncertainty=NORMATIVE_SOURCES["grounding"]["uncertainty"],
            )
        )
    elif eng.grounding_measured_ohm > 20.0 + EPS:
        hard.append(
            EngineeringFinding(
                code="ATERRAMENTO_R_EXCEDIDA",
                title="Resistência de aterramento acima de 20,0 Ω",
                detail=f"R medida = {eng.grounding_measured_ohm:.2f} Ω > 20,0 Ω (NDU 001 v7.0 p. 54).",
                norm_ref=NORMATIVE_SOURCES["grounding"]["norm_ref"],
                severity="hard_blocker",
                source_rule="grounding_resistance_max",
            )
        )

    # 7. Curto-circuito Icu e seletividade/coordenação CA
    if ac.short_circuit_icu_ka is None or ac.presumed_fault_ka is None:
        pronto.append(
            EngineeringFinding(
                code="CURTO_CIRCUITO_NAO_INFORMADO",
                title="Icu ou corrente de curto-circuito presumida não informada",
                detail=(
                    "Sem Icc presumido e Icu do disjuntor CA não é possível confirmar a capacidade de interrupção."
                ),
                norm_ref=NORMATIVE_SOURCES["short_circuit_selectivity"]["norm_ref"],
                severity="pronto_blocker",
                source_rule="short_circuit_required",
                uncertainty=NORMATIVE_SOURCES["short_circuit_selectivity"]["uncertainty"],
            )
        )
    elif ac.short_circuit_icu_ka < ac.presumed_fault_ka - EPS:
        hard.append(
            EngineeringFinding(
                code="CURTO_CIRCUITO_ICU_INSUFICIENTE",
                title="Capacidade de interrupção Icu inferior à Icc presumida",
                detail=f"Icu = {ac.short_circuit_icu_ka:g} kA < Icc = {ac.presumed_fault_ka:g} kA.",
                norm_ref=NORMATIVE_SOURCES["short_circuit_selectivity"]["norm_ref"],
                severity="hard_blocker",
                source_rule="ac_icu_vs_fault",
            )
        )

    if ac.entrance_breaker_a is not None and ac.ac_breaker_rating_a > ac.entrance_breaker_a:
        hard.append(
            EngineeringFinding(
                code="SELETIVIDADE_CA_VIOLADA",
                title="Disjuntor FV superior ao disjuntor geral da entrada",
                detail=(
                    f"Disjuntor CA FV ({ac.ac_breaker_rating_a} A) > disjuntor geral ({ac.entrance_breaker_a} A)."
                ),
                norm_ref=NORMATIVE_SOURCES["short_circuit_selectivity"]["norm_ref"],
                severity="hard_blocker",
                source_rule="ac_selectivity",
            )
        )
    if ac.ac_breaker_rating_a > 0 and not (
        ac.design_ac_current_a <= ac.ac_breaker_rating_a + EPS
        and ac.ac_breaker_rating_a <= ac.ac_ampacity_corrected_a + EPS
    ):
        hard.append(
            EngineeringFinding(
                code="COORDENACAO_CA_VIOLADA",
                title="Coordenação CA Ib ≤ In ≤ Iz violada",
                detail=(
                    f"Ib_proj = {ac.design_ac_current_a:g} A, In = {ac.ac_breaker_rating_a:g} A, "
                    f"Iz_CA = {ac.ac_ampacity_corrected_a:g} A."
                ),
                norm_ref=NORMATIVE_SOURCES["short_circuit_selectivity"]["norm_ref"],
                severity="hard_blocker",
                source_rule="ac_ib_in_iz",
            )
        )

    # 8. Limites ESS Tabela 5, potência disponível e compatibilidade de fase
    if is_ess:
        from app.services.bt_entry import POLES
        from app.services.utility_modules.energisa import connection

        network = {"220/127": "127/220", "254": "127/254"}.get(grid, grid or "127/220")
        match = connection("ESS", network, POLES.get(conn_type))
        if not match and network == "127/254":
            hard.append(EngineeringFinding(
                code="LIGACAO_ESS_254", title="Ligação fora da Tabela 8 (ESS)",
                detail="Rede de 254 V prevista somente para mono ou bifásico.",
                norm_ref="NDU 013 v9.0 · Tabela 8", severity="hard_blocker", source_rule="ess_table8_limit",
            ))
        if match and eng.inverter_power_kw > match[3] + EPS:
            table, _, _, max_kw = match
            hard.append(
                EngineeringFinding(
                    code=f"LIMITE_TABELA{table}_ESS",
                    title=f"Potência do inversor excede limite da Tabela {table} (ESS)",
                    detail=f"{conn_type} {network} V: {eng.inverter_power_kw:.2f} kW > {max_kw:.2f} kW.",
                    norm_ref=f"NDU 013 v9.0 §8.2 Tabela {table}",
                    severity="hard_blocker",
                    source_rule=f"ess_table{table}_limit",
                )
            )
    if ac.available_power_kw is not None and eng.inverter_power_kw > ac.available_power_kw + EPS:
        hard.append(
            EngineeringFinding(
                code="POTENCIA_DISPONIVEL_EXCEDIDA",
                title="Potência do inversor excede potência disponibilizada",
                detail=f"{eng.inverter_power_kw:.2f} kW > {ac.available_power_kw:.2f} kW disponibilizados.",
                norm_ref="REN ANEEL 1.000/2021 / NDU 013 v9.0",
                severity="hard_blocker",
                source_rule="available_power_limit",
            )
        )
    if conn_type == "Trifásico" and eq.inverter_phase and "Trifásico" not in eq.inverter_phase:
        hard.append(
            EngineeringFinding(
                code="FASE_INVERSOR_INCOMPATIVEL",
                title="Inversor incompatível com ligação trifásica",
                detail=f"Inversor '{eq.inverter_phase}' conectado em padrão Trifásico.",
                norm_ref=NORMATIVE_SOURCES["ess_table5"]["norm_ref"],
                severity="hard_blocker",
                source_rule="inverter_phase_match",
            )
        )

    # 9. Prova documental de equipamentos e status INMETRO
    if not eq.module_has_datasheet or not eq.inverter_has_datasheet:
        pronto.append(
            EngineeringFinding(
                code="EQUIPAMENTO_SEM_DATASHEET",
                title="Datasheet oficial pendente",
                detail="Anexe o datasheet PDF de módulo e inversor na Biblioteca para liberar pronto.",
                norm_ref=NORMATIVE_SOURCES["equipment_docs"]["norm_ref"],
                severity="pronto_blocker",
                source_rule="datasheet_required",
            )
        )
    if not eq.module_has_inmetro or not eq.inverter_has_inmetro:
        pronto.append(
            EngineeringFinding(
                code="EQUIPAMENTO_SEM_INMETRO",
                title="Certificado INMETRO pendente",
                detail="Anexe o certificado INMETRO válido (Portarias 140/2022 e 515/2023) de módulo e inversor.",
                norm_ref=NORMATIVE_SOURCES["equipment_docs"]["norm_ref"],
                severity="pronto_blocker",
                source_rule="inmetro_cert_required",
            )
        )
    for label, status in (("módulo", eq.module_inmetro_status), ("inversor", eq.inverter_inmetro_status)):
        if status and status.strip().lower() in INACTIVE_INMETRO_STATUSES:
            hard.append(
                EngineeringFinding(
                    code="INMETRO_NAO_ATIVO",
                    title=f"Registro INMETRO não ativo ({label})",
                    detail=f"Status informado para o {label}: '{status}'.",
                    norm_ref=NORMATIVE_SOURCES["equipment_docs"]["norm_ref"],
                    severity="hard_blocker",
                    source_rule="inmetro_active",
                )
            )
    for label, proj_model, doc_model, doc, cfg_key in (
        ("módulo", eq.module_model, eq.module_doc_model, mod_doc, "module_doc_id"),
        ("inversor", eq.inverter_model, eq.inverter_doc_model, inv_doc, "inverter_doc_id"),
    ):
        if (doc is not None or doc_model) and not _models_compatible(proj_model, doc_model):
            is_auto_global_fallback = bool(
                doc is not None
                and getattr(doc, "integrador_id", None) is None
                and not cfg_dict.get(cfg_key)
                and not cfg_dict.get("official_forms")
            )
            finding = EngineeringFinding(
                code="EQUIPAMENTO_MODELO_DIVERGENTE",
                title=f"Modelo da ficha vinculada diverge do projeto ({label})",
                detail=f"Projeto: '{proj_model}' vs Ficha: '{doc_model}'.",
                norm_ref=NORMATIVE_SOURCES["equipment_docs"]["norm_ref"],
                severity="pronto_blocker" if is_auto_global_fallback else "hard_blocker",
                source_rule="doc_model_match",
            )
            if is_auto_global_fallback:
                pronto.append(finding)
            else:
                hard.append(finding)

    return hard, pronto, alerts
