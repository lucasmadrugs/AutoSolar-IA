"""Validações bloqueantes e pendências do Grupo CPFL Energia (escopo BT, Anexo H, beneficiárias, AFCI/NBR e PF/PJ)."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from app.services.invoice_parser import valid_document

from . import installed_power_kw
from .categories import (
    CATEGORIES,
    check_anexo_h,
    infer_category_from_entry,
    resolve_inverter_connection_kind,
    total_inverters_nominal_kw,
    validate_category_compatibility,
)
from .profiles import G2_CURRENCY_WARNING, is_rge_study

CPFL_STUDY_PENDING_REASON = (
    "CPFL_PROVA_EXTERNA_PENDENTE · Pacote de estudo/revisão no escopo BT · "
    "apto_para_protocolo permanece falso até validação externa com prints reais do Serviço 60 "
    "e projeto CPFL real aprovado/revisado por integrador."
)
RGE_STUDY_PENDING_REASON = (
    "CPFL_RGE_ESTUDO · RGE Sul mantida em perfil de estudo isolado; não pode ser marcada pronta neste PR."
)


def _digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))


def is_company_holder(project: Any) -> bool | None:
    """GED 15303 v13, p. 20. Só o CPF válido permite dispensar os documentos de PJ."""
    document = str(getattr(project, "client_document", "") or "").strip()
    return len(_digits(document)) == 14 if valid_document(document) else None


def _decimal_places(value: Any) -> int:
    try:
        d = Decimal(str(value)).normalize()
    except (InvalidOperation, ValueError):
        return 0
    exp = d.as_tuple().exponent
    return max(0, -exp) if isinstance(exp, int) else 0


def _guided_state(project: Any) -> dict[str, Any]:
    hom = getattr(project, "homologation_config", None) or {}
    raw = hom.get("guided_flow")
    return dict(raw) if isinstance(raw, dict) else {}


def _cpfl_extra_fields(project: Any, extra_fields: dict[str, Any] | None = None) -> dict[str, Any]:
    if extra_fields is not None:
        return dict(extra_fields)
    state = _guided_state(project)
    mf = state.get("module_fields") or {}
    if isinstance(mf.get("cpfl/ged-15303-v13"), dict):
        return dict(mf["cpfl/ged-15303-v13"])
    return {k: v for k, v in mf.items() if not isinstance(v, dict)}


def out_of_scope_reasons(
    project: Any,
    code: str,
    cfg: dict[str, Any],
    extra_fields: dict[str, Any] | None = None,
) -> list[tuple[str, str, str]]:
    """Lista (codigo, norma_ref, mensagem) para os 10 cenários explicitamente fora do fluxo automático BT."""
    extra = _cpfl_extra_fields(project, extra_fields)
    enq = str(extra.get("cpfl_enquadramento") or "bt_micro_padrao")
    sizing = getattr(project, "sizing_details", None) or {}
    total_inv_kw = total_inverters_nominal_kw(project)
    subgroup = str(cfg.get("subgroup") or "")
    grid = str(cfg.get("grid_voltage") or "")
    rating = cfg.get("entrance_breaker_a")
    cat_code = str(extra.get("cpfl_categoria_ged13") or "").strip().upper()
    cat = CATEGORIES.get(cat_code)
    reasons: list[tuple[str, str, str]] = []

    def add(key: str, norm: str, msg: str) -> None:
        if not any(r[0] == key for r in reasons):
            reasons.append((key, norm, msg))

    # 1. MT / minigeração
    is_group_a = subgroup.strip().upper().startswith("GRUPO A") or subgroup.strip().upper().startswith("A") and len(subgroup.strip()) <= 3
    if total_inv_kw > 75.0 or is_group_a or enq == "mt_minigeracao":
        add(
            "MT_MINIGERACAO",
            "GED 15303 v13.0 §6.16 / Anexo B.2",
            "MT / minigeração (> 75 kW ou Grupo A) fora do escopo automático BT.",
        )

    # 2. Zero Grid / SCRPI
    if cfg.get("zero_grid") or cfg.get("scrpi") or enq == "zero_grid_scrpi":
        add(
            "ZERO_GRID_SCRPI",
            "GED 15303 v13.0 Anexo I",
            "Controle de exportação / Zero Grid (SCRPI) fora do escopo automático BT.",
        )

    # 3. LPI
    if enq == "lpi":
        add(
            "LPI",
            "GED 15303 v13.0 (Limitação de Potência Injetável)",
            "Limitação de Potência Injetável (LPI) fora do escopo automático BT.",
        )

    # 4. EMUC / medição coletiva ou agrupada
    if cfg.get("emuc") or cfg.get("multiple_units") or enq == "emuc":
        add(
            "EMUC",
            "GED 119 / Cartilha GD CPFL Out/2024 p. 30",
            "Medição coletiva/agrupada (EMUC) exige desenho de todos os medidores — fora do escopo automático.",
        )

    # 5. Expansão / aumento de potência
    if enq == "expansao_aumento" or cfg.get("existing_generation"):
        add(
            "EXPANSAO_AUMENTO",
            "GED 15303 v13.0 §6.8",
            "Expansão ou aumento de potência em geração existente fora do escopo automático BT.",
        )

    # 6. Medição indireta
    over_direct_kw = (grid == "127/220" and total_inv_kw > 38.0) or (grid == "220/380" and total_inv_kw > 66.0) or total_inv_kw > 66.0
    if (
        cfg.get("indirect_metering")
        or (rating and int(rating) > 100)
        or (cat and not cat.direct_metering)
        or over_direct_kw
        or enq == "medicao_indireta"
    ):
        add(
            "MEDICAO_INDIRETA",
            "GED 13 v46.0 Tab. 1C / item 6.8 / §6.12.3",
            "Medição indireta obrigatória (acima de 38 kVA em 127/220 V, 66 kVA em 220/380 V, DJ > 100 A ou C4–C6/C11) — fora do escopo BT medição direta.",
        )

    # 7. Ligação nova / reforma de padrão
    if enq == "ligacao_nova_reforma":
        add(
            "LIGACAO_NOVA_REFORMA",
            "GED 13 v46.0 §6.2 q / §6.5.1",
            "Ligação nova ou reforma de padrão de entrada fora do escopo automático BT.",
        )

    # 8. Múltiplos inversores
    inv_qty = int(sizing.get("inverter_quantity") or 1)
    if inv_qty > 1 or enq == "multiplos_inversores":
        add(
            "MULTIPLOS_INVERSORES",
            "GED 15303 v13.0 Anexo H Nota 3 (escopo BT automático)",
            "Múltiplos inversores fora do fluxo automático (escopo BT: 1 inversor string).",
        )

    # 9. Microinversores
    inv_type = str(sizing.get("inverter_type") or "").strip().lower()
    if inv_type == "micro" or enq == "microinversor":
        add(
            "MICROINVERSOR",
            "GED 15303 v13.0 (escopo BT automático)",
            "Microinversores fora do fluxo automático (escopo BT: 1 inversor string).",
        )

    # 10. Armazenamento (SAE / BESS)
    if cfg.get("bess") or enq == "bess":
        add(
            "BESS_SAE",
            "GED 15303 v13.0 §6.15.3 / Norma CPFL 19397",
            "Armazenamento de energia (SAE / baterias) fora do escopo automático BT.",
        )

    return reasons


def scope_errors(project: Any, code: str, data: dict[str, Any]) -> list[str]:
    """Bloqueios de exportação por violação elétrica ou de escopo grave citando norma."""
    blocking_keys = {"MT_MINIGERACAO", "ZERO_GRID_SCRPI", "EMUC", "MEDICAO_INDIRETA", "BESS_SAE"}
    return [
        f"{norm} · {msg}"
        for key, norm, msg in out_of_scope_reasons(project, code, data)
        if key in blocking_keys
    ]


def validate_beneficiaries(
    project: Any,
    cfg: dict[str, Any],
    extra: dict[str, Any],
    *,
    is_alteration: bool = False,
    check_concession: bool = True,
) -> list[str]:
    """Valida regras oficiais CPFL para Anexo G.1 (conexão inicial) e G.2 (alteração)."""
    allocations = list(cfg.get("credit_allocations") or [])
    remote = bool(cfg.get("remote_self_consumption", False))
    if not allocations and not remote and not is_alteration:
        return []
    errors: list[str] = []
    if not allocations:
        return ["Anexo G · Informe ao menos uma UC beneficiária para o rateio."]
    annex, limit = ("G.2", 20) if is_alteration else ("G.1", 88)
    if len(allocations) > limit:
        return [f"Anexo {annex} · O formulário oficial suporta no máximo {limit} UCs beneficiárias."]
    total_pct = Decimal(0)
    max_decimals = 4 if is_alteration else 2
    holder_digits = _digits(getattr(project, "client_document", ""))
    seen = set()
    for idx, row in enumerate(allocations, start=1):
        if not isinstance(row, dict):
            return [f"Anexo {annex} · Beneficiária #{idx} inválida."]
        uc = str(row.get("uc_number") or "").strip()
        if not uc or uc in seen:
            errors.append(f"Anexo {annex} · UC #{idx} ausente ou duplicada.")
        seen.add(uc)
        try:
            pct = Decimal(str(row.get("percentage")))
        except InvalidOperation:
            pct = Decimal(0)
        if not pct.is_finite() or not 0 < pct <= 100:
            errors.append(f"Anexo {annex} · Percentual inválido na linha {idx}.")
            continue
        total_pct += pct
        if _decimal_places(pct) > max_decimals:
            errors.append(
                f"GED 15303 Anexo {'G.2' if is_alteration else 'G.1'} · Beneficiária #{idx} tem mais de "
                f"{max_decimals} casas decimais ({pct})."
            )
        row_doc = _digits(row.get("document") or "")
        if remote and holder_digits and row_doc:
            same_owner = (
                holder_digits == row_doc
                if len(holder_digits) == 11
                else (len(holder_digits) == 14 and len(row_doc) == 14 and holder_digits[:8] == row_doc[:8])
            )
            if not same_owner:
                errors.append(
                    f"GED 15303 Anexo {'G.2' if is_alteration else 'G.1'} · Beneficiária #{idx} diverge da "
                    "titularidade (mesmo CPF ou mesma raiz CNPJ exigidos em autoconsumo remoto)."
                )
    if total_pct != 100:
        errors.append(
            f"GED 15303 Anexo {'G.2' if is_alteration else 'G.1'} · Soma dos percentuais das beneficiárias "
            f"é {total_pct}% (exigido exatamente 100,00%)."
        )
    if check_concession and extra.get("cpfl_beneficiarias_mesma_concessao") is not True:
        errors.append(
            f"GED 15303 Anexo {annex} · Confirme que todas as UCs beneficiárias estão na mesma área de concessão."
        )
    return errors


def severe_errors(project: Any, code: str, cfg: dict[str, Any], entry: Any, checks: list[Any]) -> list[str]:
    """Erros graves CPFL que bloqueiam exportação citando norma e item."""
    errs = list(scope_errors(project, code, cfg))
    extra = _cpfl_extra_fields(project)

    # Categoria GED 13 e Anexo H
    cat_code = str(extra.get("cpfl_categoria_ged13") or "").strip().upper()
    if cat_code:
        errs.extend(
            validate_category_compatibility(
                cat_code,
                getattr(project, "connection_type", None),
                cfg.get("grid_voltage"),
                cfg.get("entrance_breaker_a"),
            )
        )
        inv_kind = resolve_inverter_connection_kind(
            getattr(project, "connection_type", None),
            cfg.get("inverter_phases"),
            (getattr(project, "sizing_details", None) or {}).get("inverter_phase"),
        )
        h_res = check_anexo_h(cat_code, inv_kind, total_inverters_nominal_kw(project))
        if h_res["error"]:
            errs.append(h_res["error"])
    else:
        inferred = infer_category_from_entry(
            getattr(project, "connection_type", None),
            cfg.get("grid_voltage"),
            cfg.get("entrance_breaker_a"),
        )
        if inferred is not None:
            inv_kind = resolve_inverter_connection_kind(
                getattr(project, "connection_type", None),
                cfg.get("inverter_phases"),
                (getattr(project, "sizing_details", None) or {}).get("inverter_phase"),
            )
            h_res = check_anexo_h(inferred.code, inv_kind, total_inverters_nominal_kw(project))
            if h_res["error"]:
                errs.append(h_res["error"])

    # Dispensa de inversão de fluxo (REN 1.000 art. 73-A III)
    if extra.get("cpfl_dispensa_inversao_fluxo"):
        p_inst = installed_power_kw(project)
        has_benef = bool(cfg.get("remote_self_consumption") or (cfg.get("credit_allocations") or []))
        if p_inst > 7.5 + 1e-6 or has_benef:
            errs.append(
                "REN ANEEL 1.000/2021 art. 73-A III (Anexo E item 4.5.3) · Dispensa da análise de inversão "
                "de fluxo só é permitida em autoconsumo local com potência instalada ≤ 7,5 kW."
            )

    if entry and entry.errors:
        errs.extend(f"ENER-15303-2025-RE-NOR v13.0 / GED 13 v46.0 · {item}" for item in entry.errors)

    severe_codes = {"POWER_LIMIT", "ELECTRICAL_NORMS", "MPPT_CURRENT", "CREDIT_ALLOCATION", "BT_ENTRY"}
    for item in checks:
        if item.status == "error" and (item.code in severe_codes or item.code.startswith("BOM_")):
            errs.append(f"ENER-15303-2025-RE-NOR v13.0 / GED 13 v46.0 · {item.title}. {item.detail}")

    return errs


def evaluate_findings(
    project: Any,
    code: str,
    cfg: dict[str, Any],
    site: Any,
    extra_fields: dict[str, Any],
    entry: Any,
    checks: list[Any],
) -> list[dict[str, Any]]:
    """Pendências e erros graves estruturados do Grupo CPFL para a Revisão final."""
    findings: list[dict[str, Any]] = []
    extra = _cpfl_extra_fields(project, extra_fields)
    state = _guided_state(project)
    uploads = state.get("uploads") or {}
    is_alteration = bool(state.get("credit_change_requested", False))

    if is_rge_study(code):
        findings.append({
            "codigo": "CPFL_RGE_ESTUDO",
            "titulo": "RGE Sul mantida em perfil de estudo isolado",
            "o_que_falta": "Validar normas complementares locais do RS (GED 150217) e exceções municipais de tensão (§6.3).",
            "por_que_exigido": "Mesma norma unificada (GED 15303) não autoriza copiar particularidades SP para a RGE Sul.",
            "norma_ref": "GED 15303 v13.0 / GED 13 §6.3",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_rge_estudo",
            "campo_destino": None,
        })
        return findings

    # 1. Fora de escopo (todos os 10 casos)
    for key, norm_ref, msg in out_of_scope_reasons(project, code, cfg, extra):
        findings.append({
            "codigo": f"CPFL_FORA_ESCOPO_{key}",
            "titulo": f"Fora do escopo declarado CPFL BT ({key.replace('_', ' ').lower()})",
            "o_que_falta": msg,
            "por_que_exigido": "Escopo automático BT suportado: até 75 kW em medição direta (A1–A4, B1–B3, C1–C3, C7–C10), 1 inversor string.",
            "norma_ref": norm_ref,
            "severidade": "erro_grave",
            "etapa_destino": "cliente_uc" if key == "MEDICAO_INDIRETA" else (
                "equipamentos" if key in {"MT_MINIGERACAO", "MULTIPLOS_INVERSORES", "MICROINVERSOR"} else "documentos_concessionaria"
            ),
            "subetapa_destino": None if key in {"MT_MINIGERACAO", "MEDICAO_INDIRETA", "MULTIPLOS_INVERSORES", "MICROINVERSOR"} else "cpfl_anexo_e",
            "campo_destino": "entrance_breaker_a" if key == "MEDICAO_INDIRETA" else "cpfl_enquadramento",
        })

    # 2. Categoria GED 13 + Anexo H
    cat_code = str(extra.get("cpfl_categoria_ged13") or "").strip().upper()
    if cat_code:
        for compat_err in validate_category_compatibility(
            cat_code,
            getattr(project, "connection_type", None),
            cfg.get("grid_voltage"),
            cfg.get("entrance_breaker_a"),
        ):
            findings.append({
                "codigo": "CPFL_CATEGORIA_INCOMPATIVEL",
                "titulo": "Categoria GED 13 incompatível com a entrada da UC",
                "o_que_falta": compat_err,
                "por_que_exigido": "A categoria define disjuntor, ramal, medição direta/indireta e limite do Anexo H.",
                "norma_ref": "GED 13 v46.0 (tab. conf. v44.0)",
                "severidade": "erro_grave",
                "etapa_destino": "documentos_concessionaria",
                "subetapa_destino": "cpfl_anexo_f",
                "campo_destino": "cpfl_categoria_ged13",
            })
        inv_kind = resolve_inverter_connection_kind(
            getattr(project, "connection_type", None),
            cfg.get("inverter_phases"),
            (getattr(project, "sizing_details", None) or {}).get("inverter_phase"),
        )
        h_res = check_anexo_h(cat_code, inv_kind, total_inverters_nominal_kw(project))
        if h_res["error"]:
            findings.append({
                "codigo": "CPFL_ANEXO_H_LIMITE",
                "titulo": "Limite do Anexo H excedido ou ligação de inversor não admitida",
                "o_que_falta": h_res["error"],
                "por_que_exigido": "O Anexo H limita a somatória nominal de todos os inversores por categoria GED 13 e tipo de ligação.",
                "norma_ref": "GED 15303 v13.0 Anexo H (pp. 56–57)",
                "severidade": "erro_grave",
                "etapa_destino": "documentos_concessionaria",
                "subetapa_destino": "cpfl_anexo_f",
                "campo_destino": "cpfl_categoria_ged13",
            })

    # 3. Beneficiárias (Anexo G.1 / G.2)
    for b_err in validate_beneficiaries(project, cfg, extra, is_alteration=is_alteration):
        findings.append({
            "codigo": "CPFL_BENEFICIARIAS_ANEXO_G",
            "titulo": "Pendência no rateio de beneficiárias (Anexo G)",
            "o_que_falta": b_err,
            "por_que_exigido": "Regras oficiais do Anexo G.1 (conexão inicial) e G.2 (alteração posterior).",
            "norma_ref": "GED 15303 v13.0 Anexo G.1 / G.2",
            "severidade": "erro_grave" if "100,00%" in b_err or "titularidade" in b_err else "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_anexo_g",
            "campo_destino": "credit_allocations",
        })
    if is_alteration and (cfg.get("credit_allocations") or []):
        findings.append({
            "codigo": "CPFL_G2_VIGENCIA_ALERTA",
            "titulo": "Conferir vigência do Anexo G.2 (v1.9 de 30/06/2023)",
            "o_que_falta": G2_CURRENCY_WARNING,
            "por_que_exigido": "O modelo G.2 disponível é anterior à GED 15303 v13.0.",
            "norma_ref": "GED 15303 Anexo G.2 v1.9",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_anexo_g",
            "campo_destino": None,
        })

    # 4. AFCI / INMETRO / certificado do fabricante
    if not extra.get("cpfl_afci_verificado"):
        findings.append({
            "codigo": "CPFL_AFCI_INMETRO",
            "titulo": "Conferência de proteção AFCI / Registro INMETRO do inversor",
            "o_que_falta": "Confirme no modelo exato do inversor a proteção AFCI (Portarias INMETRO 140/2022 e 515/2023).",
            "por_que_exigido": "Exigência verificada na análise técnica de inversores até 75 kW no Portal Projetos Particulares.",
            "norma_ref": "Portaria INMETRO 140/2022 e 515/2023 · GED 15303",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_complementares",
            "campo_destino": "cpfl_afci_verificado",
        })

    p_inst = installed_power_kw(project)
    # A confirmação legada de NBR não comprova o envio do certificado.
    if not (uploads.get("cpfl_certificado_inversor") or {}).get("file_url"):
        findings.append({
            "codigo": "CPFL_CERTIFICADO_INVERSOR",
            "titulo": "Certificado de conformidade do inversor pendente",
            "o_que_falta": "Anexe o certificado do fabricante para o inversor utilizado, com os ensaios executados.",
            "por_que_exigido": "A GED exige o certificado e não dispensa inversores de até 10 kW.",
            "norma_ref": "GED 15303 v13.0 §6.8.6, p. 12",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_complementares",
            "campo_destino": "cpfl_certificado_inversor",
        })

    # 5. Certidão CREA/CFT + PF/PJ
    if not (uploads.get("cpfl_certidao_rt") or {}).get("file_url"):
        findings.append({
            "codigo": "CPFL_CERTIDAO_RT",
            "titulo": "Certidão de Registro Profissional e Anotações (CREA/CFT) pendente",
            "o_que_falta": "Anexe a Certidão de Registro Profissional e Anotações do RT emitida pelo CREA ou CFT.",
            "por_que_exigido": "GED 15303 v13.0 p. 10 exige comprovação da atribuição profissional (art. 8º Res. CONFEA 218/73 ou geração).",
            "norma_ref": "GED 15303 v13.0 p. 10",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_complementares",
            "campo_destino": "cpfl_certidao_rt",
        })

    if not (uploads.get("identificacao_titular") or {}).get("file_url"):
        findings.append({
            "codigo": "CPFL_ID_TITULAR",
            "titulo": "Documento de identificação do titular pendente",
            "o_que_falta": "Anexe RG/CNH do titular (PF) ou do representante legal (PJ).",
            "por_que_exigido": "Conferência de titularidade e assinatura no Portal Projetos Particulares.",
            "norma_ref": "Cartilha GD CPFL Out/2024 pp. 12 e 15",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_complementares",
            "campo_destino": "identificacao_titular",
        })

    is_pj = is_company_holder(project)
    if is_pj is None:
        findings.append({
            "codigo": "CPFL_TITULARIDADE_PENDENTE",
            "titulo": "Verificar se o titular precisa apresentar contrato social",
            "o_que_falta": "Informe um CPF/CNPJ válido do titular em Cliente/UC.",
            "por_que_exigido": "O contrato ou estatuto social e a ata são exigidos para pessoa jurídica.",
            "norma_ref": "GED 15303 v13.0 p. 20",
            "severidade": "pendencia",
            "etapa_destino": "cliente_uc",
            "campo_destino": "client_document",
        })
    elif is_pj and not (uploads.get("cpfl_contrato_social_pj") or {}).get("file_url"):
        findings.append({
            "codigo": "CPFL_CONTRATO_SOCIAL_PJ",
            "titulo": "Contrato ou Estatuto Social (PJ) pendente",
            "o_que_falta": "Anexe Contrato/Estatuto Social e ata/documento que comprova poderes do representante legal.",
            "por_que_exigido": "Obrigatório para titulares Pessoa Jurídica (CNPJ).",
            "norma_ref": "GED 15303 v13.0 p. 20",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_complementares",
            "campo_destino": "cpfl_contrato_social_pj",
        })

    # 6. Dispensa inversão de fluxo inválida
    if extra.get("cpfl_dispensa_inversao_fluxo"):
        has_benef = bool(cfg.get("remote_self_consumption") or (cfg.get("credit_allocations") or []))
        if p_inst > 7.5 + 1e-6 or has_benef:
            findings.append({
                "codigo": "CPFL_DISPENSA_INVERSAO_INVALIDA",
                "titulo": "Dispensa de análise de inversão de fluxo (4.5.3) não aplicável",
                "o_que_falta": "Desmarque a opção 4.5.3: ela vale apenas para autoconsumo local com potência instalada ≤ 7,5 kW.",
                "por_que_exigido": "REN ANEEL 1.000/2021 art. 73-A III e Termo 6 do Anexo E oficial.",
                "norma_ref": "REN ANEEL 1.000/2021 art. 73-A III",
                "severidade": "erro_grave",
                "etapa_destino": "documentos_concessionaria",
                "subetapa_destino": "cpfl_anexo_e",
                "campo_destino": "cpfl_dispensa_inversao_fluxo",
            })

    # 7. Pendência externa honesta (mantém apto_para_protocolo = False)
    findings.append({
        "codigo": "CPFL_PROVA_EXTERNA_PENDENTE",
        "titulo": "Validação externa pendente (Serviço 60 e projeto real aprovado)",
        "o_que_falta": "Anexar prints reais do Portal Projetos Particulares (Serviço 60) e validar 1 projeto CPFL aprovado antes de liberar 'apto para protocolo'.",
        "por_que_exigido": "Política de prontidão honesta: nenhum módulo fica 'apto' sem prova externa real.",
        "norma_ref": "Governança normativa AutoSolar · CPFL",
        "severidade": "pendencia",
        "etapa_destino": "documentos_concessionaria",
        "subetapa_destino": "cpfl_anexo_e",
        "campo_destino": None,
    })
    return findings
