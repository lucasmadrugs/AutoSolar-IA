"""Conferência humana ESS. Matriz de evidências e limites em docs/energisa-ndu013-v9.md."""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timezone

from fastapi import HTTPException

from app.services.utility_modules import energisa, energisa_anexos

POLICY = "ESS-2 · 2026-12-26"
STUDY_NOTICE = (
    "Energisa Sul-Sudeste · somente estudo e revisão nesta fase. "
    "As confirmações não liberam o pacote pronto para protocolo."
)
EVIDENCE = {
    "ensaio": "ess_ensaio",
    "certificado": "ess_certificado",
    "prancha": "ess_prancha",
    "assinatura": "ess_assinatura",
}
PROFILE_FIELDS = (
    "id",
    "company_name",
    "cnpj",
    "address",
    "logo_url",
    "signature_url",
    "engineer_name",
    "professional_title",
    "registration_number",
    "rnp",
    "phone",
    "email",
    "proposal_branding",
)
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
        "vigencia": energisa.ALERTS["vigencia_013"],
        "vigencia_confirmada": False,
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


def require_integrator(role):
    # O cadastro cria o administrador da integradora. Um perfil técnico não é um vínculo de usuário.
    if role != "admin":
        raise HTTPException(403, "Somente o administrador da integradora pode registrar esta conferência.")


def profile_digest(profile):
    return digest({k: getattr(profile, k, None) for k in PROFILE_FIELDS})


def evidence_key(project, kind, upload):
    if not isinstance(upload, dict) or upload.get("doc_kind") != kind:
        return None
    prefix = f"tenants/{project.integrador_id}/projetos/{project.id}/{kind}/"
    key = upload.get("storage_key")
    if isinstance(key, str) and re.fullmatch(re.escape(prefix) + r"[a-f0-9]{32}\.pdf", key):
        return key
    return None


def pending_deletes(project, state):
    """A fila privada só admite versões substituídas deste projeto. Nunca remover o anexo vigente."""
    if not isinstance(state, dict) or "ess_pending_deletes" not in state:
        return []
    keys = state["ess_pending_deletes"]
    uploads = state.get("uploads", {})
    if not isinstance(uploads, dict) or any(not isinstance(meta, dict) for meta in uploads.values()):
        raise HTTPException(422, "Confira as referências de limpeza do projeto.")
    current = [meta.get("storage_key") for meta in uploads.values()]
    prefix = re.escape(f"tenants/{project.integrador_id}/projetos/{project.id}/")
    kinds = "|".join(EVIDENCE.values())
    if not isinstance(keys, list) or any(
        not isinstance(key, str)
        or key in current
        or not re.fullmatch(prefix + rf"({kinds})/[a-f0-9]{{32}}\.pdf", key)
        for key in keys
    ):
        raise HTTPException(422, "Confira as referências de limpeza do projeto.")
    return keys


def metadata_digest(entry):
    """Confere o vínculo dos metadados salvos. Não autentica o conteúdo do PDF."""
    return digest([entry[k] for k in ("doc_kind", "storage_key", "sha256", "file_size")])


def evidence_for(project, kind, uploads, *, verify_file=False):
    entry = uploads.get(kind)
    result = {"kind": kind, "sha256": None, "present": bool(entry)}
    key = evidence_key(project, kind, entry)
    if not key or not re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256"))):
        return result
    result["stored_sha256"] = entry["sha256"]
    if type(entry.get("file_size")) is not int or entry["file_size"] <= 0:
        return result
    # Versões anteriores já registravam tipo, tamanho e SHA-256 no JSON protegido.
    if "metadata_digest" in entry and entry["metadata_digest"] != metadata_digest(entry):
        return result
    if verify_file:
        from app.services.storage_service import read_private_file_bytes

        try:
            raw = read_private_file_bytes(key)
        except Exception:
            return result
        if not raw or len(raw) != entry["file_size"] or hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            return result
    result["sha256"] = entry["sha256"]
    return result


def applicability(project, snap=None):
    from app.services.canonical_source import read_canonical_source

    snap = snap or read_canonical_source(project)
    cfg = getattr(project, "homologation_config", None) or {}
    forms = cfg.get("official_forms") or {}
    # Sem beneficiárias, o formulário efetivo mantém a modalidade escolhida no rascunho.
    modality = snap.modality if cfg.get("credit_allocations") else forms.get("modality") or "local"
    return snap.applicant.role == "titular", modality


def checked_state(cfg):
    message = "Dados de revisão ou rateio inconsistentes. Confira o projeto antes de prosseguir."
    if not isinstance(cfg, dict) or not isinstance(cfg.get("official_forms") or {}, dict):
        raise HTTPException(422, message)
    state = cfg.get("guided_flow", {})
    if not isinstance(state, dict) or not isinstance(state.get("uploads", {}), dict):
        raise HTTPException(422, message)
    if any(not isinstance(value, dict) for value in state.get("uploads", {}).values()):
        raise HTTPException(422, message)
    receipts = state.get("ess_confirmations", {})
    if not isinstance(receipts, dict) or any(
        not isinstance(value, dict) or any(v is not None and not isinstance(v, str) for v in value.values())
        for value in receipts.values()
    ):
        raise HTTPException(422, message)
    rows = cfg.get("credit_allocations", [])
    if not isinstance(rows, list) or any(
        not isinstance(row, dict)
        or type(row.get("percentage")) not in (float, int)
        or abs(row["percentage"]) > 100
        or not math.isfinite(row["percentage"])
        for row in rows
    ):
        raise HTTPException(422, message)
    return state, receipts


def build_ess_review(project, profile, eng, *, verify_files=False):
    if not is_ess(getattr(project, "utility_company", None)):
        return None
    cfg = getattr(project, "homologation_config", None) or {}
    state, receipts = checked_state(cfg)
    from app.services.canonical_source import read_canonical_source

    snap = read_canonical_source(project)
    holder, modality = applicability(project, snap)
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
            "rt": profile_digest(profile),
            "contacts": snap.contacts.model_dump(),
            "applicant": snap.applicant.model_dump(),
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
        evidence = (
            evidence_for(project, EVIDENCE[key], state.get("uploads", {}), verify_file=verify_files)
            if key in EVIDENCE
            else None
        )
        old = receipts.get(key) or {}
        choice = old.get("choice")
        try:
            dated = datetime.fromisoformat(old.get("at") or "").tzinfo is not None
        except ValueError:
            dated = False
        valid = bool(
            old.get("fingerprint") == fp
            and old.get("text") == text
            and old.get("revision") == rev
            and old.get("role") == "admin"
            and old.get("item") == key
            and (
                not evidence
                or (
                    evidence["sha256"]
                    and old.get("evidence_sha256") == evidence["sha256"]
                    and old.get("evidence_kind") == evidence["kind"]
                )
            )
            and dated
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
                "actor_name": old.get("actor_name") if valid else None,
                "role": old.get("role") if valid else None,
                "reference": old.get("reference") if valid else None,
                "evidence": evidence,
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
        "Relatório de ensaio em português",
        "Conferi o modelo do inversor e o relatório em português anexado para esta revisão.",
        "Conferência documental do produto",
    )
    add(
        "certificado",
        "Certificação do inversor",
        "Conferi o certificado do laboratório acreditado pelo INMETRO ou no âmbito do ILAC MRA, o modelo e a tensão de conexão.",
        OFFICIAL,
        {
            "inmetro": "Conferi o certificado INMETRO",
            "ilac": "Conferi a acreditação ILAC MRA e os dados nominais",
        },
    )
    if not holder:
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
    if (
        modality != "local"
        or rows
        or cfg.get("remote_self_consumption")
        or state.get("credit_change_requested")
    ):
        add(
            "compensacao",
            "Anexo III",
            f"Modalidade {modality}. Conferi contratos ativos, mesma titularidade no autoconsumo remoto e substituição do pedido anterior. Alterações exigem antecedência de 30 dias. O saldo permanece na geradora.",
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
    scope_notice = ""
    if grid in ("127/254", "254") or project.connection_type == "Monofásico":
        scope_notice = (
            "Este padrão está fora do escopo de desenho da ESS. Nenhuma declaração libera a prancha."
        )
    if grid in ("127/254", "254"):
        add(
            "rede_254",
            "Rede de 254 V",
            "Confirmei com a ESS a rede, categoria, tensão de placa e padrão de entrada específico da Tabela 8.",
            OPEN,
        )
    ac, dc = eng.ac_circuit, eng.dc_circuit
    values = ((getattr(project, "sizing_details", None) or {}).get("bom") or {}).get("values") or {}
    # Triagem do produto baseada na referência CA. Não é mínimo normativo para CC.
    low_dc = (dc.dc_spd_in_ka or 0) < 10 or (dc.dc_spd_imax_ka or 0) < 20
    if (
        low_dc
        or values.get("ac_class") != "II"
        or values.get("dc_class") != "II"
        or (ac.ac_spd_uc_v, ac.ac_spd_in_ka, ac.ac_spd_imax_ka) != (275, 10, 20)
        or (dc.dc_spd_ucpv_v or 0) < dc.voc_max_corrected_v
        or dc.dc_cable_distance_m > 10
    ):
        text = "Confirmei com o RT a seleção e coordenação da variante de DPS."
        if low_dc:
            text += " Revise In e Imáx do DPS CC com a ficha. A NDU não fixa aqui os valores da sugestão CA."
        if dc.dc_cable_distance_m > 10:
            text += " Conferi com o RT o segundo DPS no trecho CC acima de 10 m ou a solução dimensionada."
        add("dps", "Dimensionamento dos DPS", text, PRACTICE)
    for finding in eng.pronto_blockers:
        if can_review_gpv(finding):
            add("gpv", "Coordenação gPV", finding.detail + " Confirmei a seleção com o RT.", PRACTICE)
            break
    changed = (
        state.get("ess_revision", rev) != rev
        or bool(state.get("generated_fingerprints") and not state.get("ess_revision"))
        or any(receipts[i["id"]].get("revision") != rev for i in items if i["stale"])
    )
    return {
        "study_only": True,
        "notice": STUDY_NOTICE,
        "scope_notice": scope_notice,
        "allocation_errors": errors,
        "fingerprint": fp,
        "sources": sources(),
        "revision_changed": changed,
        "notices": notices,
        "items": items,
    }


def can_review_gpv(finding):
    return finding.code == "FUSIVEL_GPV_INSUFICIENTE" and finding.source_rule == "gpv_fuse_min"


def effective_pronto(eng, report):
    accepted = report and any(i["id"] == "gpv" and i["confirmed"] for i in report["items"])
    return [f for f in eng.pronto_blockers if not (accepted and can_review_gpv(f))]


def confirmation(report, payload, user_id, role, actor_name):
    require_integrator(role)
    if not report:
        raise HTTPException(422, "Conferência exclusiva da Energisa Sul-Sudeste.")
    if payload.fingerprint != report["fingerprint"]:
        raise HTTPException(409, "Os dados mudaram. Reabra a revisão antes de confirmar.")
    item = next((i for i in report["items"] if i["id"] == payload.item), None)
    if not item or payload.choice not in item["choices"]:
        raise HTTPException(422, "Item ou declaração não aplicável.")
    evidence = item["evidence"] or {}
    if evidence and not evidence.get("sha256"):
        raise HTTPException(422, "Anexe o PDF deste item e confira sua integridade antes de confirmar.")
    if payload.item == "compensacao" and report["allocation_errors"]:
        raise HTTPException(422, "Corrija o rateio antes de confirmar.")
    ref = (payload.reference or "").strip()
    if payload.choice == "gov_br_aceite" and len(ref) < 3:
        raise HTTPException(422, "Informe a referência do aceite expresso para gov.br.")
    return {
        "item": payload.item,
        "text": item["text"],
        "choice": payload.choice,
        "declaration": item["choices"][payload.choice],
        "by": user_id,
        "role": role,
        "actor_name": actor_name,
        "evidence_sha256": evidence.get("sha256"),
        "evidence_kind": evidence.get("kind"),
        "at": datetime.now(timezone.utc).isoformat(),
        "fingerprint": report["fingerprint"],
        "revision": digest(report["sources"]),
        "reference": ref if payload.choice == "gov_br_aceite" else None,
    }
