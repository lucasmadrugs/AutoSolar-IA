"""Conferência humana ESS. Matriz de evidências e limites em docs/energisa-ndu013-v9.md."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from fastapi import HTTPException

from app.services.utility_modules import energisa, energisa_anexos

POLICY = "ESS-1 · 2026-12-25"
PRACTICE = "Prática relatada · confirmar com RT"
OPEN = "Interpretação a conferir"
OFFICIAL = "Exigência documental · conferência humana"
PORTAL = "Preserve o nome original de cada arquivo gerado pelo portal. Se foi renomeado, recupere o original."
DEADLINES = [
    "Triagem em 5 dias úteis.",
    "Orçamento em 15 dias sem obra ou 30 dias com obra.",
    "Vistoria e medição em 5 dias úteis.",
    "Pendência em 3 dias úteis. Nova vistoria em até 120 dias.",
]
DPS = (
    "Sugestão de projeto para DPS CA Tipo II 275 Vca, In 10 kA e Imáx 20 kA, "
    "ou variante dimensionada. No CC, Classe II com Ucpv ≥ Voc máxima e segundo DPS acima de 10 m."
)
GPV = "Recomendação gPV de 1,5 × Isc até o menor limite entre 2,4 × Isc, ficha do módulo e cabo. A NDU não fixa o fator."


def is_ess(name):
    from app.services.concessionarias_rules import resolve_utility_key

    return resolve_utility_key(name) == "Energisa Sul-Sudeste"


def sources():
    forms = energisa_anexos.MANIFEST
    return {
        "policy": POLICY,
        "norm": energisa.NORMS[0],
        "source": energisa.MANIFEST["fontes"][0],
        "sha256": energisa.MANIFEST["sha256_ndu013"],
        "excerpt": "backend/assets/modelos_norma/modelo_diagrama_norma_energisa_sul_sudeste.pdf",
        "excerpt_sha256": "9795c1128f11033bbe93f4aca73f95ff1e0dc2e93b41bca6dcd95a4d83d7c1e7",
        "templates": {k: forms[k] for k in ("xlsm", "pdf", "listas_sha256")},
    }


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()
    ).hexdigest()


def revision():
    return digest(sources())


def build_ess_review(project, profile, eng):
    if not is_ess(getattr(project, "utility_company", None)):
        return None
    cfg = getattr(project, "homologation_config", None) or {}
    state = cfg.get("guided_flow") or {}
    receipts = state.get("ess_confirmations") or {}
    rev = revision()
    # O cálculo já cobre BOM, documentos e configuração. Incluir dados civis,
    # RT e anexos, excluindo navegação, artefatos gerados e os próprios aceites.
    fp = digest(
        {
            "revision": rev,
            "engineering": eng.input_fingerprint,
            "project": {
                k: getattr(project, k, None)
                for k in (
                    "id",
                    "client_name",
                    "client_document",
                    "installation_address",
                    "uc_number",
                    "connection_type",
                    "grid_voltage",
                    "canonical_data",
                    "art_config",
                )
            },
            "rt": [getattr(profile, k, None) for k in ("id", "engineer_name", "registration_number", "rnp")],
            "flow": {
                k: state.get(k)
                for k in ("module_fields", "uploads", "applicant_is_holder", "credit_change_requested")
            },
            "config": {k: v for k, v in cfg.items() if k != "guided_flow"},
        }
    )
    items = []
    errors = []
    notices = [
        PORTAL,
        "Prática de integradores — separar fatura, foto do padrão e fichas técnicas. A ordem sugerida dos anexos deve ser conferida no portal.",
        DPS,
        GPV,
    ]

    def add(key, title, text, level, choices=None):
        choices = choices or {"confirmar": "Confirmo a conferência deste item"}
        old = receipts.get(key) or {}
        choice = old.get("choice")
        valid = bool(
            old.get("fingerprint") == fp
            and old.get("text") == text
            and old.get("at")
            and old.get("by")
            and choice in choices
            and old.get("declaration") == choices[choice]
            and (choice != "gov_br_aceite" or old.get("reference"))
        )
        items.append(
            {
                "id": key,
                "code": "ENERGISA_ANEXO_III_CONTINUACAO" if key == "continuacao" else "ESS_" + key.upper(),
                "title": title,
                "text": text,
                "level": level,
                "choices": choices,
                "confirmed": valid,
                "stale": bool(old and not valid),
                "choice": choice if valid else None,
                "at": old.get("at") if valid else None,
                "by": old.get("by") if valid else None,
            }
        )

    add(
        "portal",
        "Portal WSGPE",
        "Conferi os campos, a ordem de envio e os nomes originais dos arquivos gerados pelo portal, sem renomeá-los.",
        OPEN,
    )
    add(
        "desenhos",
        "Desenhos e cotas",
        "Conferi cotas e detalhes nas imagens da NDU, o padrão do unifilar e o diagrama de blocos completo.",
        OPEN,
    )
    add(
        "placa",
        "Placa de advertência",
        "Conferi junto ao padrão ou caixa a placa em PVC ou acrílico de pelo menos 1 mm, sem adesivo, com tinta anticorrosiva e o texto CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA. 25 × 18 cm é apenas referência.",
        OFFICIAL,
    )
    add(
        "ensaio",
        "Documentos e equipamentos",
        "Conferi ART/TRT emitida, memorial, relatório de ensaio do inversor em português e certificação INMETRO/ILAC. Titular, potências e modelos coincidem entre projeto, fichas, certificados e documentos.",
        OFFICIAL,
    )
    add(
        "interpretacoes",
        "Outras dúvidas de interpretação",
        "Conferi com o RT as interpretações pendentes, inclusive a vigência da norma e a aplicação do dispositivo de seccionamento visível (DSV). Não restam dúvidas aplicáveis sem esclarecimento.",
        OPEN,
    )
    if not state.get("applicant_is_holder", True):
        add(
            "procuracao",
            "Procuração",
            "Conferi a validade, a assinatura e os poderes do representante para este pedido.",
            OFFICIAL,
        )
    if eng.inverter_power_kw > 10:
        add(
            "prancha",
            "Prancha acima de 10 kW",
            "Conferi planta UTM, unifilar/trifilar aplicável e vista frontal com placa no modelo e formato A1.",
            OFFICIAL,
        )
        add(
            "assinatura",
            "Assinatura do RT acima de 10 kW",
            "Confira o PDF assinado pelo RT. O gov.br só pode ser usado com aceite expresso registrado para este projeto.",
            OFFICIAL,
            {
                "icp_brasil": "Conferi a assinatura ICP-Brasil do RT no PDF",
                "gov_br_aceite": "Conferi a assinatura gov.br do RT e o aceite expresso da concessionária/RT para esta exceção",
            },
        )
    rows = cfg.get("credit_allocations") or []
    if rows or cfg.get("remote_self_consumption") or state.get("credit_change_requested"):
        add(
            "compensacao",
            "Anexo III",
            "Conferi contratos ativos, mesma titularidade no autoconsumo remoto e substituição do pedido anterior. Alterações exigem antecedência de 30 dias. O saldo permanece na geradora.",
            OFFICIAL,
        )
        if rows:
            from app.services.utility_modules.energisa_anexos.compensation import (
                allocation_summary,
            )

            balance, errors = allocation_summary(row["percentage"] for row in rows)
            if not errors:
                notices.append(
                    f"Saldo na geradora após o rateio de créditos — {balance:.2f}%.".replace(".", ",", 1)
                )
        if len(rows) > energisa_anexos.MANIFEST["pdf"]["linhas_uteis"]:
            add(
                "continuacao",
                "Continuação do Anexo III",
                "Confirmei com a distribuidora o formato de continuação além das linhas do formulário.",
                OPEN,
            )
    grid = eng.frozen_inputs.get("grid_voltage") or cfg.get("grid_voltage")
    if grid in ("127/254", "254"):
        add(
            "rede_254",
            "Rede de 254 V",
            "Confirmei com a ESS a rede, categoria, tensão de placa e padrão de entrada específico da Tabela 8.",
            OPEN,
        )
    ac, dc = eng.ac_circuit, eng.dc_circuit
    values = ((getattr(project, "sizing_details", None) or {}).get("bom") or {}).get("values") or {}
    if (
        values.get("ac_class") != "II"
        or values.get("dc_class") != "II"
        or (ac.ac_spd_uc_v, ac.ac_spd_in_ka, ac.ac_spd_imax_ka) != (275, 10, 20)
        or (dc.dc_spd_ucpv_v or 0) < dc.voc_max_corrected_v
        or dc.dc_cable_distance_m > 10
    ):
        text = "Confirmei com o RT a seleção e coordenação da variante de DPS."
        if dc.dc_cable_distance_m > 10:
            text += " Conferi com o RT o segundo DPS no trecho CC acima de 10 m ou a solução dimensionada."
        add("dps", "Dimensionamento dos DPS", text, PRACTICE)
    for finding in eng.pronto_blockers:
        if finding.code == "FUSIVEL_GPV_INSUFICIENTE":
            add("gpv", "Coordenação gPV", finding.detail + " Confirmei a seleção com o RT.", PRACTICE)
            break
    changed = (
        state.get("ess_revision", rev) != rev
        or bool(state.get("generated_fingerprints") and not state.get("ess_revision"))
        or any(receipts[i["id"]].get("revision") != rev for i in items if i["stale"])
    )
    return {
        "allocation_errors": errors,
        "fingerprint": fp,
        "sources": sources(),
        "revision_changed": changed,
        "notices": notices,
        "items": items,
    }


def effective_pronto(eng, report):
    accepted = report and any(i["id"] == "gpv" and i["confirmed"] for i in report["items"])
    return [f for f in eng.pronto_blockers if not (accepted and f.code == "FUSIVEL_GPV_INSUFICIENTE")]


def confirmation(report, payload, user_id):
    if not report:
        raise HTTPException(422, "Conferência exclusiva da Energisa Sul-Sudeste.")
    if payload.fingerprint != report["fingerprint"]:
        raise HTTPException(409, "Os dados mudaram. Reabra a revisão antes de confirmar.")
    item = next((i for i in report["items"] if i["id"] == payload.item), None)
    if not item or payload.choice not in item["choices"]:
        raise HTTPException(422, "Item ou declaração não aplicável.")
    ref = (payload.reference or "").strip()
    if payload.choice == "gov_br_aceite" and len(ref) < 3:
        raise HTTPException(422, "Informe a referência do aceite expresso para gov.br.")
    return {
        "item": payload.item,
        "text": item["text"],
        "choice": payload.choice,
        "declaration": item["choices"][payload.choice],
        "by": user_id,
        "at": datetime.now(timezone.utc).isoformat(),
        "fingerprint": report["fingerprint"],
        "revision": digest(report["sources"]),
        "reference": ref if payload.choice == "gov_br_aceite" else None,
    }
