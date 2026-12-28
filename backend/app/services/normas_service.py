from __future__ import annotations

import hmac
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext
from app.core.config import settings
from app.core.permissions import (
    PERM_GLOBAL_NORMA_CREATE,
    PERM_GLOBAL_NORMA_DELETE,
    PERM_GLOBAL_NORMA_EDIT,
    PERM_GLOBAL_RULE_MANAGE,
)
from app.models.normas import (
    Concessionaria,
    NormaConcessionariaDocumento,
    NormaConcessionariaRegra,
)
from app.schemas.normas import (
    NORMA_CATEGORIA_LABELS,
    NORMA_STATUS_LABELS,
    ConcessionariaNormasSummary,
    NormaDocumentoResponse,
    NormasConcessionariasListResponse,
    NormasDocumentosListResponse,
    NormasKpiResumo,
    RegrasProjetoSchema,
    RegrasProjetoUpdateRequest,
)
from app.services.audit_service import record_audit_log
from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES
from app.services.normas_seed import VERIFIED_DATE_STR
from app.services.storage_service import (
    delete_private_file,
    read_norma_file_bytes,
    save_norma_uploaded_file,
)

CATEGORY_ORDER: list[str] = [
    "norma_mmgd",
    "padrao_entrada",
    "memorial",
    "formularios",
    "procuracao",
    "cad_unifilar",
    "termos_vistoria",
    "portal_canal",
]

GROUP_FILTER_ALIASES: dict[str, set[str]] = {
    "cpfl": {"grupo cpfl energia"},
    "energisa": {"grupo energisa"},
    "neoenergia": {"grupo neoenergia"},
    "equatorial": {"grupo equatorial energia"},
    "enel": {"grupo enel brasil"},
    "cemig": {"cemig"},
    "copel": {"copel"},
    "celesc": {"celesc"},
    "light": {"light"},
    "edp": {"grupo edp brasil"},
    "outras / regionais": {
        "concessionarias regionais aneel",
        "cooperativas permissionarias",
        "independentes norte",
    },
    "outras": {
        "concessionarias regionais aneel",
        "cooperativas permissionarias",
        "independentes norte",
    },
    "regionais": {
        "concessionarias regionais aneel",
        "cooperativas permissionarias",
        "independentes norte",
    },
    "cooperativas": {"cooperativas permissionarias"},
}

GROUP_CHIP_ORDER: list[str] = [
    "CPFL",
    "Energisa",
    "Neoenergia",
    "Equatorial",
    "Enel",
    "Cemig",
    "Copel",
    "Celesc",
    "Light",
    "EDP",
    "Outras / Regionais",
]


def _norm_text(value: str | None) -> str:
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(stripped.lower().split())


def _matches_grupo(grupo_economico: str, filtro: str | None) -> bool:
    if not filtro:
        return True
    key = _norm_text(filtro)
    if key in {"todas", "todas 64", "all", "todos"}:
        return True
    actual = _norm_text(grupo_economico)
    if key == actual or key in actual:
        return True
    aliases = GROUP_FILTER_ALIASES.get(key)
    if aliases and actual in aliases:
        return True
    return False


def _active_utilities():
    """Excluir fichas desativadas sem remover seus registros e vínculos históricos."""
    return select(Concessionaria).where(Concessionaria.utility_key.in_(list(CONCESSIONARIAS_CAD_RULES)))


def _ensure_seeded_if_empty(db: Session) -> None:
    count = db.execute(select(Concessionaria.id).limit(1)).scalar_one_or_none()
    if count is None:
        raise HTTPException(503, "Biblioteca em preparação. Solicite a inicialização à plataforma.")


def resolve_concessionaria(db: Session, ref: str) -> Concessionaria | None:
    """Localiza concessionária por ID (slug), utility_key, sigla ou nome oficial (case/acento-insensível)."""
    _ensure_seeded_if_empty(db)
    raw = (ref or "").strip()
    if not raw:
        return None

    direct = db.execute(
        _active_utilities().where(
            or_(
                Concessionaria.id == raw,
                Concessionaria.utility_key == raw,
                Concessionaria.sigla == raw,
            )
        )
    ).scalar_one_or_none()
    if direct is not None:
        return direct

    target = _norm_text(raw)
    all_rows = db.execute(_active_utilities()).scalars().all()
    for row in all_rows:
        if target in {
            _norm_text(row.id),
            _norm_text(row.utility_key),
            _norm_text(row.sigla),
            _norm_text(row.nome_oficial),
        }:
            return row
    if "energisa" in target or target in {"enf", "emg", "cflo", "borborema"}:
        return None
    # Fallback parcial útil para strings compostas (ex.: "Cemig Distribuição - MG")
    for row in all_rows:
        if row.grupo_economico == "Grupo Energisa":
            continue
        if _norm_text(row.utility_key) in target or target in _norm_text(row.nome_oficial):
            return row
    return None


_SERVER_VERIF_TAG_RE = re.compile(r"\s*\[verificacao-servidor:sha256=([a-f0-9]{64}):sig=([a-f0-9]{32})\]")
_ANY_SERVER_TAG_RE = re.compile(r"\s*\[verificacao-servidor:[^\]]*\]")
_SHA256_RE = re.compile(r"[a-f0-9]{64}")


def _strip_server_verification_tag(text: str | None) -> str:
    if not text:
        return ""
    return _ANY_SERVER_TAG_RE.sub("", text).strip()


def _sign_norma_verification(storage_key: str, url_oficial: str, revisao: str, sha256_hex: str) -> str:
    import hashlib

    key = (settings.jwt_secret_key or "").encode("utf-8")
    msg = f"autosolar:norma-verified:v1:{storage_key}|{url_oficial}|{revisao}|{sha256_hex}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()[:32]


def _attach_server_verification_tag(
    base_obs: str,
    *,
    storage_key: str,
    url_oficial: str,
    revisao: str,
    sha256_hex: str,
) -> str:
    clean_base = _strip_server_verification_tag(base_obs)
    sig = _sign_norma_verification(storage_key, url_oficial.strip(), revisao.strip(), sha256_hex.lower())
    tag = f"[verificacao-servidor:sha256={sha256_hex.lower()}:sig={sig}]"
    return f"{clean_base}\n{tag}" if clean_base else tag


def _extract_verified_upload_hash(doc: NormaConcessionariaDocumento) -> str | None:
    if not doc.storage_key or not doc.url_oficial or not doc.url_oficial.strip().startswith("https://"):
        return None
    clean_rev = (doc.revisao or "").strip()
    if not clean_rev or not doc.observacao_verificacao:
        return None
    match = _SERVER_VERIF_TAG_RE.search(doc.observacao_verificacao)
    if not match:
        return None
    sha_hex, sig = match.group(1).lower(), match.group(2).lower()
    expected = _sign_norma_verification(doc.storage_key, doc.url_oficial.strip(), clean_rev, sha_hex)
    return sha_hex if hmac.compare_digest(sig, expected) else None


def _lookup_verified_catalog_hash(
    *,
    url_oficial: str | None,
    revisao: str | None,
    concessionaria_id: str | None = None,
    doc_id: str | None = None,
) -> str | None:
    from app.services.normas_seed import get_seeded_doc_metadata

    clean_url = (url_oficial or "").strip()
    clean_rev = (revisao or "").strip()
    if not clean_url.startswith("https://") or not clean_rev:
        return None

    seeded_map = get_seeded_doc_metadata()
    if doc_id and doc_id in seeded_map:
        entry = seeded_map[doc_id]
        digest = str(entry.get("versao_hash") or "").strip().lower()
        if (
            _SHA256_RE.fullmatch(digest)
            and entry.get("concessionaria_id") == concessionaria_id
            and (entry.get("url_oficial") or "").strip() == clean_url
            and (entry.get("revisao") or "").strip() == clean_rev
        ):
            return digest
        return None

    for entry in seeded_map.values():
        digest = str(entry.get("versao_hash") or "").strip().lower()
        if not _SHA256_RE.fullmatch(digest):
            continue
        if (entry.get("url_oficial") or "").strip() != clean_url:
            continue
        if (entry.get("revisao") or "").strip() != clean_rev:
            continue
        entry_conc = entry.get("concessionaria_id")
        if entry_conc == concessionaria_id:
            return digest
    return None


def _classify_norma_metadata(doc: NormaConcessionariaDocumento) -> tuple[str, float | None, str, str | None]:
    """Lê aplicabilidade estruturada (seed determinístico) e hash verificado por catálogo ou upload assinado pelo servidor."""
    from app.services.normas_seed import get_seeded_doc_metadata

    seeded = get_seeded_doc_metadata().get(doc.id)
    verified_hash = _extract_verified_upload_hash(doc) or _lookup_verified_catalog_hash(
        url_oficial=doc.url_oficial,
        revisao=doc.revisao,
        concessionaria_id=doc.concessionaria_id,
        doc_id=doc.id,
    )

    seeded_matches = (
        seeded is not None
        and seeded.get("concessionaria_id") == doc.concessionaria_id
        and (seeded.get("url_oficial") or "").strip() == (doc.url_oficial or "").strip()
    )
    if seeded_matches and seeded is not None:
        nivel = str(seeded.get("nivel_tensao") or "todos")
        potencia_max = seeded.get("potencia_max_kw")
        aplicabilidade = str(seeded.get("aplicabilidade") or "").strip() or (
            "BT até 75 kW" if nivel == "BT" else ("MT / minigeração (> 75 kW)" if nivel == "MT" else "Geral / confirmar no portal")
        )
        return nivel, potencia_max, aplicabilidade, verified_hash

    return "todos", None, "Confirmar aplicabilidade no portal", verified_hash


def _has_verified_evidence(
    *,
    url_oficial: str | None,
    revisao: str | None,
    ultima_verificacao_em: datetime | None,
    versao_hash: str | None,
) -> bool:
    digest = (versao_hash or "").strip().lower()
    return bool(
        url_oficial
        and url_oficial.strip().startswith("https://")
        and (revisao or "").strip()
        and ultima_verificacao_em is not None
        and _SHA256_RE.fullmatch(digest)
    )


def _matches_norma_applicability(
    doc: NormaDocumentoResponse,
    *,
    concessionaria_id: str | None = None,
    nivel_tensao: str | None = None,
    potencia_kw: float | None = None,
    aplicabilidade: str | None = None,
) -> bool:
    if concessionaria_id and doc.concessionaria_id is not None and doc.concessionaria_id != concessionaria_id:
        return False
    if nivel_tensao:
        nt = nivel_tensao.strip().upper()
        if nt == "BT":
            if doc.nivel_tensao not in {"BT", "BT/MT"}:
                return False
        elif nt == "MT":
            if doc.nivel_tensao not in {"MT", "BT/MT"}:
                return False
    if potencia_kw is not None:
        if potencia_kw <= 75.0 and doc.nivel_tensao == "MT":
            return False
        if doc.potencia_max_kw is not None and potencia_kw > doc.potencia_max_kw:
            return False
    if aplicabilidade:
        if _norm_text(aplicabilidade) not in _norm_text(f"{doc.aplicabilidade} {doc.nivel_tensao} {doc.codigo_norma} {doc.titulo}"):
            return False
    return True


def _effective_status_for_doc(doc: NormaConcessionariaDocumento) -> tuple[str, str, float | None, str, str | None]:
    nivel_tensao, potencia_max_kw, aplicabilidade, versao_hash = _classify_norma_metadata(doc)
    effective_status = doc.status_verificacao
    if effective_status == "oficial_verificado" and not _has_verified_evidence(
        url_oficial=doc.url_oficial,
        revisao=doc.revisao,
        ultima_verificacao_em=doc.ultima_verificacao_em,
        versao_hash=versao_hash,
    ):
        if doc.storage_key:
            effective_status = "arquivo_proprio"
        elif doc.url_oficial:
            effective_status = "link_portal_sem_pdf"
        else:
            effective_status = "pendente_upload_manual"
    return effective_status, nivel_tensao, potencia_max_kw, aplicabilidade, versao_hash


def _serialize_documento(
    doc: NormaConcessionariaDocumento,
    ctx: CurrentIntegradorContext,
    conc_map: dict[str, Concessionaria],
) -> NormaDocumentoResponse:
    conc = conc_map.get(doc.concessionaria_id or "")
    is_global = doc.tenant_id is None
    can_edit = (
        ctx.has_platform_permission(PERM_GLOBAL_NORMA_EDIT)
        if is_global
        else (doc.tenant_id == ctx.integrador_id)
    )
    can_delete = (
        ctx.has_platform_permission(PERM_GLOBAL_NORMA_DELETE)
        if is_global
        else (doc.tenant_id == ctx.integrador_id)
    )
    has_file = bool(doc.storage_key)
    effective_status, nivel_tensao, potencia_max_kw, aplicabilidade, versao_hash = _effective_status_for_doc(doc)

    return NormaDocumentoResponse(
        id=doc.id,
        tenant_id=doc.tenant_id,
        escopo="global" if is_global else "privado",
        concessionaria_id=doc.concessionaria_id,
        concessionaria_sigla=conc.sigla if conc else "Nacional (Federal/ABNT)",
        concessionaria_utility_key=conc.utility_key if conc else None,
        categoria=doc.categoria,  # type: ignore[arg-type]
        categoria_label=NORMA_CATEGORIA_LABELS.get(doc.categoria, doc.categoria),
        titulo=doc.titulo,
        codigo_norma=doc.codigo_norma or "",
        revisao=doc.revisao or "",
        data_publicacao=doc.data_publicacao or "",
        formato=doc.formato or "PDF",
        url_oficial=doc.url_oficial,
        has_uploaded_file=has_file,
        arquivo_url=f"/api/biblioteca/normas/arquivos/{doc.id}" if has_file else None,
        original_filename=doc.original_filename,
        file_size=doc.file_size or 0,
        resumo_exigencias=doc.resumo_exigencias or "",
        notas_praticas=doc.notas_praticas or "",
        status_verificacao=effective_status,  # type: ignore[arg-type]
        status_label=NORMA_STATUS_LABELS.get(effective_status, effective_status),
        nivel_tensao=nivel_tensao,  # type: ignore[arg-type]
        potencia_max_kw=potencia_max_kw,
        aplicabilidade=aplicabilidade,
        versao_hash=versao_hash,
        ultima_verificacao_em=doc.ultima_verificacao_em,
        observacao_verificacao=_strip_server_verification_tag(doc.observacao_verificacao),
        pode_editar=can_edit,
        pode_excluir=can_delete,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


def _merge_regras(
    global_rule: NormaConcessionariaRegra | None,
    tenant_rule: NormaConcessionariaRegra | None,
) -> tuple[RegrasProjetoSchema, bool]:
    merged: dict[str, Any] = {}
    if global_rule and isinstance(global_rule.regras_json, dict):
        merged.update(global_rule.regras_json)
    has_custom = tenant_rule is not None and isinstance(tenant_rule.regras_json, dict)
    if has_custom and tenant_rule is not None:
        merged.update(tenant_rule.regras_json)
    return RegrasProjetoSchema.model_validate(merged), has_custom


def _doc_matches_search(
    doc: NormaDocumentoResponse,
    query_norm: str,
    conc: Concessionaria | None = None,
) -> bool:
    if not query_norm:
        return True
    haystack_parts = [
        doc.titulo,
        doc.codigo_norma,
        doc.revisao,
        doc.categoria_label,
        doc.resumo_exigencias,
        doc.notas_praticas,
        doc.observacao_verificacao,
        doc.status_label,
        doc.formato,
    ]
    if conc is not None:
        haystack_parts.extend(
            [
                conc.sigla,
                conc.utility_key,
                conc.nome_oficial,
                conc.grupo_economico,
                " ".join(conc.ufs or []),
                conc.canal_tecnico,
            ]
        )
    return query_norm in _norm_text(" ".join(haystack_parts))


def _conc_metadata_matches_search(
    conc: Concessionaria,
    regras: RegrasProjetoSchema,
    query_norm: str,
) -> bool:
    if not query_norm:
        return True
    haystack = " ".join(
        [
            conc.sigla,
            conc.utility_key,
            conc.nome_oficial,
            conc.grupo_economico,
            " ".join(conc.ufs or []),
            conc.regiao,
            conc.canal_tecnico,
            regras.assinatura_aceita,
            regras.regras_inversao_fluxo,
            regras.obs_padrao_entrada,
            regras.notas_personalizadas,
            " ".join(regras.pegadinhas_reprovacao),
            " ".join(regras.formatos_aceitos),
        ]
    )
    return query_norm in _norm_text(haystack)


def _category_sort_key(doc: NormaDocumentoResponse) -> tuple[int, int, str]:
    cat_idx = CATEGORY_ORDER.index(doc.categoria) if doc.categoria in CATEGORY_ORDER else 99
    scope_idx = 0 if doc.escopo == "global" else 1
    return (cat_idx, scope_idx, doc.titulo.lower())


def list_concessionarias_with_normas(
    db: Session,
    ctx: CurrentIntegradorContext,
    *,
    grupo: str | None = None,
    uf: str | None = None,
    categoria: str | None = None,
    status_filter: str | None = None,
    busca: str | None = None,
    apenas_pendencias: bool = False,
    apenas_no_cofre: bool = False,
    concessionaria_id: str | None = None,
    nivel_tensao: str | None = None,
    potencia_kw: float | None = None,
    aplicabilidade: str | None = None,
) -> NormasConcessionariasListResponse:
    _ensure_seeded_if_empty(db)

    all_concs = db.execute(
        _active_utilities().order_by(Concessionaria.sigla.asc())
    ).scalars().all()
    conc_map = {c.id: c for c in all_concs}

    all_docs = db.execute(
        select(NormaConcessionariaDocumento).where(
            or_(
                NormaConcessionariaDocumento.tenant_id.is_(None),
                NormaConcessionariaDocumento.tenant_id == ctx.integrador_id,
            )
        )
    ).scalars().all()

    all_docs = [d for d in all_docs if d.concessionaria_id is None or d.concessionaria_id in conc_map]
    all_rules = db.execute(
        select(NormaConcessionariaRegra).where(
            or_(
                NormaConcessionariaRegra.tenant_id.is_(None),
                NormaConcessionariaRegra.tenant_id == ctx.integrador_id,
            )
        )
    ).scalars().all()

    global_rules_by_conc: dict[str, NormaConcessionariaRegra] = {}
    tenant_rules_by_conc: dict[str, NormaConcessionariaRegra] = {}
    for rule_row in all_rules:
        if rule_row.tenant_id is None:
            global_rules_by_conc[rule_row.concessionaria_id] = rule_row
        else:
            tenant_rules_by_conc[rule_row.concessionaria_id] = rule_row

    national_docs_all: list[NormaDocumentoResponse] = []
    docs_by_conc_all: dict[str, list[NormaDocumentoResponse]] = defaultdict(list)
    serialized_all: list[NormaDocumentoResponse] = []

    for doc in all_docs:
        serialized = _serialize_documento(doc, ctx, conc_map)
        serialized_all.append(serialized)
        if doc.concessionaria_id is None:
            national_docs_all.append(serialized)
        else:
            docs_by_conc_all[doc.concessionaria_id].append(serialized)

    national_docs_all.sort(key=_category_sort_key)

    # KPIs globais (sempre refletindo o status efetivo visível para o integrador autenticado)
    status_counter: Counter[str] = Counter()
    concs_with_verified_pdf: set[str] = set()
    concs_with_local_vault: set[str] = set()
    unique_vault_keys: set[str] = set()
    for doc, serialized in zip(all_docs, serialized_all):
        eff_status = serialized.status_verificacao
        status_counter[eff_status] += 1
        if doc.storage_key:
            unique_vault_keys.add(doc.storage_key)
            if doc.concessionaria_id:
                concs_with_local_vault.add(doc.concessionaria_id)
        if doc.concessionaria_id and (
            eff_status in {"oficial_verificado", "arquivo_proprio"} or doc.storage_key
        ):
            concs_with_verified_pdf.add(doc.concessionaria_id)

    kpis = NormasKpiResumo(
        total_concessionarias=len(all_concs),
        total_documentos=len(all_docs),
        documentos_nacionais=len(national_docs_all),
        verificados=status_counter["oficial_verificado"],
        links_oficiais=status_counter["link_portal_sem_pdf"],
        pendentes_pdf=status_counter["pendente_upload_manual"] + status_counter["revisao_antiga"],
        arquivos_proprios=status_counter["arquivo_proprio"],
        revisao_antiga=status_counter["revisao_antiga"],
        concessionarias_com_pdf_oficial=len(concs_with_verified_pdf),
        arquivos_no_cofre=len(unique_vault_keys),
        concessionarias_com_arquivo_local=len(concs_with_local_vault),
    )

    all_ufs = sorted({u for c in all_concs for u in (c.ufs or [])})

    # Filtros opcionais
    target_conc_id: str | None = None
    if concessionaria_id:
        resolved = resolve_concessionaria(db, concessionaria_id)
        if resolved is None:
            return NormasConcessionariasListResponse(
                kpis=kpis,
                grupos=GROUP_CHIP_ORDER,
                ufs=all_ufs,
                base_nacional=national_docs_all,
                concessionarias=[],
            )
        target_conc_id = resolved.id

    query_norm = _norm_text(busca)
    uf_norm = (uf or "").strip().upper()
    cat_filter = (categoria or "").strip()
    if cat_filter.lower() in {"", "todos", "all"}:
        cat_filter = ""
    st_filter = (status_filter or "").strip()
    if st_filter.lower() in {"", "todos", "all"}:
        st_filter = ""
    has_app_filter = bool((nivel_tensao or "").strip() or potencia_kw is not None or (aplicabilidade or "").strip())

    # Filtra Base Nacional quando busca/categoria/status/cofre/aplicabilidade foi aplicado
    filtered_national = []
    for ndoc in national_docs_all:
        if cat_filter and ndoc.categoria != cat_filter:
            continue
        if st_filter and ndoc.status_verificacao != st_filter:
            continue
        if apenas_no_cofre and not ndoc.has_uploaded_file:
            continue
        if has_app_filter and not _matches_norma_applicability(
            ndoc,
            nivel_tensao=nivel_tensao,
            potencia_kw=potencia_kw,
            aplicabilidade=aplicabilidade,
        ):
            continue
        if query_norm and not _doc_matches_search(ndoc, query_norm, None):
            continue
        filtered_national.append(ndoc)

    # Monta resumo por concessionária
    summaries: list[ConcessionariaNormasSummary] = []
    for conc in all_concs:
        if target_conc_id and conc.id != target_conc_id:
            continue
        if not _matches_grupo(conc.grupo_economico, grupo):
            continue
        if uf_norm and uf_norm not in [u.upper() for u in (conc.ufs or [])]:
            continue

        conc_docs_full = sorted(docs_by_conc_all.get(conc.id, []), key=_category_sort_key)
        regras_schema, has_custom_regras = _merge_regras(
            global_rules_by_conc.get(conc.id),
            tenant_rules_by_conc.get(conc.id),
        )

        # Estatísticas reais da concessionária (sobre o conjunto completo dela)
        verificados_cnt = sum(1 for d in conc_docs_full if d.status_verificacao == "oficial_verificado")
        links_cnt = sum(1 for d in conc_docs_full if d.status_verificacao == "link_portal_sem_pdf")
        pendentes_cnt = sum(
            1 for d in conc_docs_full if d.status_verificacao in {"pendente_upload_manual", "revisao_antiga"}
        )
        proprios_cnt = sum(1 for d in conc_docs_full if d.status_verificacao == "arquivo_proprio")
        local_vault_cnt = sum(1 for d in conc_docs_full if d.has_uploaded_file)
        covered_categories = {
            d.categoria
            for d in conc_docs_full
            if d.has_uploaded_file
            or d.status_verificacao in {"oficial_verificado", "link_portal_sem_pdf", "arquivo_proprio"}
        }

        if apenas_pendencias and pendentes_cnt == 0:
            continue
        if apenas_no_cofre and local_vault_cnt == 0:
            continue

        # Aplica filtros de categoria/status/busca/aplicabilidade nos documentos internos
        conc_meta_hit = _conc_metadata_matches_search(conc, regras_schema, query_norm)
        filtered_docs: list[NormaDocumentoResponse] = []
        for doc in conc_docs_full:
            if cat_filter and doc.categoria != cat_filter:
                continue
            if st_filter and doc.status_verificacao != st_filter:
                continue
            if apenas_pendencias and doc.status_verificacao not in {"pendente_upload_manual", "revisao_antiga"}:
                continue
            if apenas_no_cofre and not doc.has_uploaded_file:
                continue
            if has_app_filter and not _matches_norma_applicability(
                doc,
                concessionaria_id=conc.id,
                nivel_tensao=nivel_tensao,
                potencia_kw=potencia_kw,
                aplicabilidade=aplicabilidade,
            ):
                continue
            if query_norm and not conc_meta_hit and not _doc_matches_search(doc, query_norm, conc):
                continue
            filtered_docs.append(doc)

        if (cat_filter or st_filter or query_norm or apenas_pendencias or apenas_no_cofre or has_app_filter) and not filtered_docs:
            # Se a busca bateu no cabeçalho da concessionária (ex.: "Cemig") e não há filtro excludente, mantém
            if not (
                query_norm
                and conc_meta_hit
                and not cat_filter
                and not st_filter
                and not apenas_pendencias
                and not apenas_no_cofre
                and not has_app_filter
            ):
                continue
            filtered_docs = conc_docs_full

        summaries.append(
            ConcessionariaNormasSummary(
                id=conc.id,
                utility_key=conc.utility_key,
                sigla=conc.sigla,
                nome_oficial=conc.nome_oficial,
                grupo_economico=conc.grupo_economico,
                ufs=list(conc.ufs or []),
                regiao=conc.regiao,
                tipo_agente=conc.tipo_agente,
                url_portal_gd=conc.url_portal_gd or "",
                url_pagina_normas=conc.url_pagina_normas or "",
                canal_tecnico=conc.canal_tecnico or "",
                ultima_verificacao_em=conc.ultima_verificacao_em,
                total_docs=len(conc_docs_full),
                verificados_count=verificados_cnt,
                links_oficiais_count=links_cnt,
                pendentes_count=pendentes_cnt,
                proprios_count=proprios_cnt,
                arquivos_locais_count=local_vault_cnt,
                categorias_cobertas=len(covered_categories),
                total_categorias=8,
                has_regras_personalizadas=has_custom_regras,
                regras_projeto=regras_schema,
                documentos=filtered_docs,
            )
        )

    # Ordenação intuitiva: primeiro quem já tem arquivos disponíveis no cofre, depois mais verificações
    summaries.sort(
        key=lambda item: (
            -item.arquivos_locais_count,
            -item.verificados_count,
            -item.categorias_cobertas,
            item.sigla.lower(),
        )
    )

    return NormasConcessionariasListResponse(
        kpis=kpis,
        grupos=GROUP_CHIP_ORDER,
        ufs=all_ufs,
        base_nacional=filtered_national if (query_norm or cat_filter or st_filter or apenas_no_cofre or has_app_filter) else national_docs_all,
        concessionarias=summaries,
    )


def list_normas_documentos(
    db: Session,
    ctx: CurrentIntegradorContext,
    *,
    concessionaria_id: str | None = None,
    grupo: str | None = None,
    uf: str | None = None,
    categoria: str | None = None,
    status_filter: str | None = None,
    busca: str | None = None,
    incluir_nacionais: bool = True,
    nivel_tensao: str | None = None,
    potencia_kw: float | None = None,
    aplicabilidade: str | None = None,
) -> NormasDocumentosListResponse:
    _ensure_seeded_if_empty(db)

    all_concs = db.execute(_active_utilities()).scalars().all()
    conc_map = {c.id: c for c in all_concs}

    target_conc_id: str | None = None
    only_nacional = False
    if concessionaria_id:
        if _norm_text(concessionaria_id) in {"nacional", "base_nacional", "federal"}:
            only_nacional = True
        else:
            resolved = resolve_concessionaria(db, concessionaria_id)
            if resolved is None:
                return NormasDocumentosListResponse(total=0, items=[])
            target_conc_id = resolved.id

    docs = db.execute(
        select(NormaConcessionariaDocumento).where(
            or_(
                NormaConcessionariaDocumento.tenant_id.is_(None),
                NormaConcessionariaDocumento.tenant_id == ctx.integrador_id,
            )
        )
    ).scalars().all()

    query_norm = _norm_text(busca)
    uf_norm = (uf or "").strip().upper()
    cat_filter = (categoria or "").strip()
    if cat_filter.lower() in {"", "todos", "all"}:
        cat_filter = ""
    st_filter = (status_filter or "").strip()
    if st_filter.lower() in {"", "todos", "all"}:
        st_filter = ""
    has_app_filter = bool((nivel_tensao or "").strip() or potencia_kw is not None or (aplicabilidade or "").strip())

    items: list[NormaDocumentoResponse] = []
    for doc in docs:
        is_national = doc.concessionaria_id is None
        if not is_national and doc.concessionaria_id not in conc_map:
            continue
        if only_nacional and not is_national:
            continue
        if is_national and not incluir_nacionais and not only_nacional:
            continue
        if target_conc_id and not is_national and doc.concessionaria_id != target_conc_id:
            continue
        if target_conc_id and is_national and not incluir_nacionais:
            continue

        conc = conc_map.get(doc.concessionaria_id or "")
        if not is_national and conc is not None:
            if not _matches_grupo(conc.grupo_economico, grupo):
                continue
            if uf_norm and uf_norm not in [u.upper() for u in (conc.ufs or [])]:
                continue
        elif is_national and (grupo or uf_norm) and not incluir_nacionais:
            continue

        if cat_filter and doc.categoria != cat_filter:
            continue

        serialized = _serialize_documento(doc, ctx, conc_map)
        if st_filter and serialized.status_verificacao != st_filter:
            continue
        if has_app_filter and not _matches_norma_applicability(
            serialized,
            concessionaria_id=target_conc_id,
            nivel_tensao=nivel_tensao,
            potencia_kw=potencia_kw,
            aplicabilidade=aplicabilidade,
        ):
            continue
        if query_norm and not _doc_matches_search(serialized, query_norm, conc):
            continue
        items.append(serialized)

    items.sort(
        key=lambda d: (
            0 if d.concessionaria_id is None else 1,
            (d.concessionaria_sigla or "").lower(),
            _category_sort_key(d),
        )
    )
    return NormasDocumentosListResponse(total=len(items), items=items)


def _validate_categoria(categoria: str) -> str:
    clean = (categoria or "").strip()
    if clean not in NORMA_CATEGORIA_LABELS:
        raise HTTPException(
            status_code=400,
            detail=f"Categoria inválida: '{categoria}'. Use uma das 8 categorias oficiais.",
        )
    return clean


def _validate_status(status_verificacao: str) -> str:
    clean = (status_verificacao or "").strip()
    if clean not in NORMA_STATUS_LABELS:
        raise HTTPException(
            status_code=400,
            detail=f"Status de verificação inválido: '{status_verificacao}'.",
        )
    return clean


def _validate_url(url_oficial: str | None) -> str | None:
    if not url_oficial or not url_oficial.strip():
        return None
    cleaned = url_oficial.strip()
    if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
        raise HTTPException(
            status_code=400,
            detail="URL oficial inválida: informe um endereço completo iniciado por https:// ou http://.",
        )
    return cleaned[:700]


async def create_norma_documento(
    db: Session,
    ctx: CurrentIntegradorContext,
    *,
    concessionaria_id: str | None,
    categoria: str,
    titulo: str,
    codigo_norma: str = "",
    revisao: str = "",
    data_publicacao: str = "",
    formato: str = "PDF",
    url_oficial: str | None = None,
    resumo_exigencias: str = "",
    notas_praticas: str = "",
    status_verificacao: str | None = None,
    observacao_verificacao: str = "",
    escopo: str = "privado",
    arquivo: UploadFile | None = None,
) -> NormaDocumentoResponse:
    _ensure_seeded_if_empty(db)

    clean_cat = _validate_categoria(categoria)
    clean_title = (titulo or "").strip()
    if len(clean_title) < 3:
        raise HTTPException(status_code=400, detail="Informe um título válido (mínimo 3 caracteres).")

    clean_scope = (escopo or "privado").strip().lower()
    if clean_scope not in {"global", "privado"}:
        raise HTTPException(status_code=400, detail="Escopo inválido. Use 'global' ou 'privado'.")
    if clean_scope == "global" and not ctx.has_platform_permission(PERM_GLOBAL_NORMA_CREATE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Somente usuários com permissão de plataforma podem publicar documentos no acervo global.",
        )
    tenant_id: str | None = None if clean_scope == "global" else ctx.integrador_id

    conc: Concessionaria | None = None
    resolved_conc_id: str | None = None
    conc_slug = "nacional"
    if concessionaria_id and _norm_text(concessionaria_id) not in {"", "nacional", "base_nacional", "none", "null"}:
        conc = resolve_concessionaria(db, concessionaria_id)
        if conc is None:
            raise HTTPException(status_code=404, detail="Concessionária não encontrada.")
        resolved_conc_id = conc.id
        conc_slug = conc.id

    clean_url = _validate_url(url_oficial)

    upload_meta: dict[str, Any] | None = None
    if arquivo is not None and (arquivo.filename or "").strip():
        upload_meta = await save_norma_uploaded_file(
            arquivo,
            db=db,
            scope=clean_scope,
            tenant_id=tenant_id,
            concessionaria_slug=conc_slug,
        )

    now_utc = datetime.now(timezone.utc)
    if status_verificacao:
        clean_status = _validate_status(status_verificacao)
    elif upload_meta is not None:
        clean_status = "arquivo_proprio"
    elif clean_url:
        clean_status = "link_portal_sem_pdf"
    else:
        clean_status = "pendente_upload_manual"

    clean_revisao = (revisao or "").strip()[:80]
    clean_obs = _strip_server_verification_tag(observacao_verificacao)
    if clean_status == "oficial_verificado":
        via_upload = upload_meta is not None
        verified_hash = (
            str(upload_meta["sha256"])
            if upload_meta is not None
            else _lookup_verified_catalog_hash(
                url_oficial=clean_url,
                revisao=clean_revisao,
                concessionaria_id=resolved_conc_id,
            )
        )
        if not _has_verified_evidence(
            url_oficial=clean_url,
            revisao=clean_revisao,
            ultima_verificacao_em=now_utc,
            versao_hash=verified_hash,
        ):
            if upload_meta is not None:
                delete_private_file(upload_meta["storage_key"], missing_ok=True)
            raise HTTPException(
                status_code=422,
                detail=(
                    "Status 'oficial_verificado' exige URL oficial https://, revisão e arquivo oficial enviado "
                    "(hash calculado pelo servidor) ou fonte oficial verificada do catálogo."
                ),
            )
        if via_upload and upload_meta is not None and clean_url and verified_hash:
            clean_obs = _attach_server_verification_tag(
                clean_obs,
                storage_key=upload_meta["storage_key"],
                url_oficial=clean_url,
                revisao=clean_revisao,
                sha256_hex=verified_hash,
            )

    resolved_formato = upload_meta["formato"] if upload_meta else (formato or "PDF").strip().upper()[:24]

    doc = NormaConcessionariaDocumento(
        tenant_id=tenant_id,
        concessionaria_id=resolved_conc_id,
        categoria=clean_cat,
        titulo=clean_title[:240],
        codigo_norma=(codigo_norma or "").strip()[:120],
        revisao=clean_revisao,
        data_publicacao=(data_publicacao or "").strip()[:40],
        formato=resolved_formato,
        url_oficial=clean_url,
        storage_key=upload_meta["storage_key"] if upload_meta else None,
        original_filename=upload_meta["original_filename"] if upload_meta else None,
        content_type=upload_meta["content_type"] if upload_meta else None,
        file_size=upload_meta["file_size"] if upload_meta else 0,
        resumo_exigencias=(resumo_exigencias or "").strip(),
        notas_praticas=(notas_praticas or "").strip(),
        status_verificacao=clean_status,
        ultima_verificacao_em=now_utc,
        observacao_verificacao=clean_obs,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="GLOBAL_NORMA_DOCUMENTO_CRIADO" if clean_scope == "global" else "NORMA_DOCUMENTO_CRIADO",
        entidade="normas_concessionaria_documentos",
        entidade_id=doc.id,
        ip=ctx.client_ip,
        detalhes={
            "escopo": clean_scope,
            "platform_role": ctx.platform_role if clean_scope == "global" else None,
            "concessionaria_id": resolved_conc_id,
            "categoria": clean_cat,
            "has_file": upload_meta is not None,
        },
    )

    conc_map = {conc.id: conc} if conc else {}
    return _serialize_documento(doc, ctx, conc_map)


def _get_manageable_doc_or_error(
    db: Session,
    ctx: CurrentIntegradorContext,
    doc_id: str,
    *,
    required_global_permission: str,
) -> NormaConcessionariaDocumento:
    doc = db.execute(
        select(NormaConcessionariaDocumento).where(NormaConcessionariaDocumento.id == doc_id)
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Documento normativo não encontrado.")

    if doc.tenant_id is None:
        if not ctx.has_platform_permission(required_global_permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permissão de plataforma insuficiente para alterar ou excluir documentos globais do sistema.",
            )
    elif doc.tenant_id != ctx.integrador_id:
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            acao="CROSS_TENANT_ACCESS_BLOCKED",
            entidade="normas_concessionaria_documentos",
            entidade_id=doc_id,
            ip=ctx.client_ip,
            detalhes={"motivo": "Tentativa de alteração de documento normativo de outro tenant"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado (Multi-Tenant): este documento pertence a outro integrador.",
        )
    return doc


async def update_norma_documento(
    db: Session,
    ctx: CurrentIntegradorContext,
    doc_id: str,
    *,
    categoria: str | None = None,
    titulo: str | None = None,
    codigo_norma: str | None = None,
    revisao: str | None = None,
    data_publicacao: str | None = None,
    formato: str | None = None,
    url_oficial: str | None = None,
    resumo_exigencias: str | None = None,
    notas_praticas: str | None = None,
    status_verificacao: str | None = None,
    observacao_verificacao: str | None = None,
    remover_arquivo: bool = False,
    arquivo: UploadFile | None = None,
) -> NormaDocumentoResponse:
    doc = _get_manageable_doc_or_error(
        db,
        ctx,
        doc_id,
        required_global_permission=PERM_GLOBAL_NORMA_EDIT,
    )

    prev_url = (doc.url_oficial or "").strip()
    prev_revisao = (doc.revisao or "").strip()
    prev_was_verified = doc.status_verificacao == "oficial_verificado"
    prev_upload_hash = _extract_verified_upload_hash(doc)
    raw_obs = observacao_verificacao if observacao_verificacao is not None else doc.observacao_verificacao
    base_obs = _strip_server_verification_tag(raw_obs)

    if categoria is not None:
        doc.categoria = _validate_categoria(categoria)
    if titulo is not None:
        clean_title = titulo.strip()
        if len(clean_title) < 3:
            raise HTTPException(status_code=400, detail="Título muito curto (mínimo 3 caracteres).")
        doc.titulo = clean_title[:240]
    if codigo_norma is not None:
        doc.codigo_norma = codigo_norma.strip()[:120]
    if revisao is not None:
        doc.revisao = revisao.strip()[:80]
    if data_publicacao is not None:
        doc.data_publicacao = data_publicacao.strip()[:40]
    if formato is not None and formato.strip():
        doc.formato = formato.strip().upper()[:24]
    if url_oficial is not None:
        doc.url_oficial = _validate_url(url_oficial)
    if resumo_exigencias is not None:
        doc.resumo_exigencias = resumo_exigencias.strip()
    if notas_praticas is not None:
        doc.notas_praticas = notas_praticas.strip()

    old_key = doc.storage_key
    new_upload_performed = False
    new_upload_sha256: str | None = None
    new_upload_key: str | None = None
    if arquivo is not None and (arquivo.filename or "").strip():
        scope = "global" if doc.tenant_id is None else "privado"
        upload_meta = await save_norma_uploaded_file(
            arquivo,
            db=db,
            scope=scope,
            tenant_id=doc.tenant_id,
            concessionaria_slug=doc.concessionaria_id or "nacional",
        )
        new_upload_key = upload_meta["storage_key"]
        new_upload_sha256 = str(upload_meta["sha256"])
        doc.storage_key = new_upload_key
        doc.original_filename = upload_meta["original_filename"]
        doc.content_type = upload_meta["content_type"]
        doc.file_size = upload_meta["file_size"]
        doc.formato = upload_meta["formato"]
        new_upload_performed = True
    elif remover_arquivo and old_key:
        doc.storage_key = None
        doc.original_filename = None
        doc.content_type = None
        doc.file_size = 0

    url_changed = (doc.url_oficial or "").strip() != prev_url
    revisao_changed = (doc.revisao or "").strip() != prev_revisao
    source_changed = url_changed or revisao_changed or (remover_arquivo and bool(old_key)) or new_upload_performed

    now_utc = datetime.now(timezone.utc)
    if status_verificacao is not None:
        clean_status = _validate_status(status_verificacao)
        if clean_status == "oficial_verificado":
            via_upload = False
            verified_hash: str | None = None
            if new_upload_performed and new_upload_sha256:
                verified_hash = new_upload_sha256
                via_upload = True
            elif not source_changed and prev_upload_hash and doc.storage_key:
                verified_hash = prev_upload_hash
                via_upload = True
            else:
                verified_hash = _lookup_verified_catalog_hash(
                    url_oficial=doc.url_oficial,
                    revisao=doc.revisao,
                    concessionaria_id=doc.concessionaria_id,
                    doc_id=doc.id,
                )
            if not _has_verified_evidence(
                url_oficial=doc.url_oficial,
                revisao=doc.revisao,
                ultima_verificacao_em=now_utc,
                versao_hash=verified_hash,
            ):
                if new_upload_key:
                    delete_private_file(new_upload_key, missing_ok=True)
                db.rollback()
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "Alterar URL oficial ou revisão exige revalidação com arquivo oficial enviado "
                        "(hash calculado pelo servidor) ou fonte oficial verificada para manter 'oficial_verificado'."
                    ),
                )
            doc.status_verificacao = "oficial_verificado"
            if via_upload and doc.storage_key and doc.url_oficial and verified_hash:
                doc.observacao_verificacao = _attach_server_verification_tag(
                    base_obs,
                    storage_key=doc.storage_key,
                    url_oficial=doc.url_oficial,
                    revisao=doc.revisao or "",
                    sha256_hex=verified_hash,
                )
            else:
                doc.observacao_verificacao = base_obs
        else:
            doc.status_verificacao = clean_status
            doc.observacao_verificacao = base_obs
    elif prev_was_verified:
        if source_changed:
            # Trocar URL, revisão ou arquivo sem revalidar remove imediatamente o selo oficial_verificado.
            if doc.storage_key:
                doc.status_verificacao = "arquivo_proprio"
            elif doc.url_oficial:
                doc.status_verificacao = "link_portal_sem_pdf"
            else:
                doc.status_verificacao = "pendente_upload_manual"
            doc.observacao_verificacao = base_obs
        elif prev_upload_hash and doc.storage_key and doc.url_oficial:
            doc.observacao_verificacao = _attach_server_verification_tag(
                base_obs,
                storage_key=doc.storage_key,
                url_oficial=doc.url_oficial,
                revisao=doc.revisao or "",
                sha256_hex=prev_upload_hash,
            )
        else:
            doc.observacao_verificacao = base_obs
    else:
        doc.observacao_verificacao = base_obs
        if new_upload_performed and doc.status_verificacao in {"pendente_upload_manual", "link_portal_sem_pdf"}:
            doc.status_verificacao = "arquivo_proprio"

    doc.ultima_verificacao_em = now_utc
    db.commit()
    db.refresh(doc)

    if old_key and old_key != doc.storage_key and (new_upload_performed or remover_arquivo):
        refs = db.execute(
            select(NormaConcessionariaDocumento.id).where(
                NormaConcessionariaDocumento.storage_key == old_key,
                NormaConcessionariaDocumento.id != doc.id,
            ).limit(1)
        ).scalar_one_or_none()
        if refs is None:
            delete_private_file(old_key)

    is_global = doc.tenant_id is None
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="GLOBAL_NORMA_DOCUMENTO_ATUALIZADO" if is_global else "NORMA_DOCUMENTO_ATUALIZADO",
        entidade="normas_concessionaria_documentos",
        entidade_id=doc.id,
        ip=ctx.client_ip,
        detalhes={
            "escopo": "global" if is_global else "privado",
            "platform_role": ctx.platform_role if is_global else None,
            "new_upload": new_upload_performed,
            "status": doc.status_verificacao,
        },
    )

    conc_map: dict[str, Concessionaria] = {}
    if doc.concessionaria_id:
        conc = db.execute(
            _active_utilities().where(Concessionaria.id == doc.concessionaria_id)
        ).scalar_one_or_none()
        if conc:
            conc_map[conc.id] = conc
    return _serialize_documento(doc, ctx, conc_map)


def delete_norma_documento(
    db: Session,
    ctx: CurrentIntegradorContext,
    doc_id: str,
) -> dict[str, Any]:
    doc = _get_manageable_doc_or_error(
        db,
        ctx,
        doc_id,
        required_global_permission=PERM_GLOBAL_NORMA_DELETE,
    )
    is_global = doc.tenant_id is None
    storage_key = doc.storage_key
    concessionaria_id = doc.concessionaria_id
    db.delete(doc)
    db.commit()

    if storage_key:
        still_referenced = db.execute(
            select(NormaConcessionariaDocumento.id).where(
                NormaConcessionariaDocumento.storage_key == storage_key,
            ).limit(1)
        ).scalar_one_or_none()
        if still_referenced is None:
            delete_private_file(storage_key)

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="GLOBAL_NORMA_DOCUMENTO_EXCLUIDO" if is_global else "NORMA_DOCUMENTO_EXCLUIDO",
        entidade="normas_concessionaria_documentos",
        entidade_id=doc_id,
        ip=ctx.client_ip,
        detalhes={
            "escopo": "global" if is_global else "privado",
            "platform_role": ctx.platform_role if is_global else None,
            "concessionaria_id": concessionaria_id,
        },
    )
    return {"deleted": True, "id": doc_id}


def upsert_concessionaria_regras(
    db: Session,
    ctx: CurrentIntegradorContext,
    concessionaria_id: str,
    payload: RegrasProjetoUpdateRequest,
) -> ConcessionariaNormasSummary:
    conc = resolve_concessionaria(db, concessionaria_id)
    if conc is None:
        raise HTTPException(status_code=404, detail="Concessionária não encontrada.")

    if payload.escopo == "global" and not ctx.has_platform_permission(PERM_GLOBAL_RULE_MANAGE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permissão de plataforma insuficiente para atualizar o checklist global da concessionária.",
        )

    target_tenant_id: str | None = None if payload.escopo == "global" else ctx.integrador_id

    stmt = select(NormaConcessionariaRegra).where(
        NormaConcessionariaRegra.concessionaria_id == conc.id,
        NormaConcessionariaRegra.tenant_id.is_(None)
        if target_tenant_id is None
        else NormaConcessionariaRegra.tenant_id == target_tenant_id,
    )
    existing = db.execute(stmt).scalar_one_or_none()

    regras_data = RegrasProjetoSchema.model_validate(payload.model_dump(exclude={"escopo"})).model_dump()
    now = datetime.now(timezone.utc)
    if existing is None:
        existing = NormaConcessionariaRegra(
            concessionaria_id=conc.id,
            tenant_id=target_tenant_id,
            regras_json=regras_data,
            ultima_verificacao_em=now,
        )
        db.add(existing)
    else:
        existing.regras_json = regras_data
        existing.ultima_verificacao_em = now

    db.commit()

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="GLOBAL_NORMA_REGRAS_ATUALIZADAS" if payload.escopo == "global" else "NORMA_REGRAS_ATUALIZADAS",
        entidade="normas_concessionaria_regras",
        entidade_id=conc.id,
        ip=ctx.client_ip,
        detalhes={
            "escopo": payload.escopo,
            "platform_role": ctx.platform_role if payload.escopo == "global" else None,
            "concessionaria": conc.utility_key,
        },
    )

    resp = list_concessionarias_with_normas(db, ctx, concessionaria_id=conc.id)
    return resp.concessionarias[0]


def get_norma_file_download(
    db: Session,
    ctx: CurrentIntegradorContext,
    doc_id: str,
) -> tuple[bytes, str, str]:
    doc = db.execute(
        select(NormaConcessionariaDocumento).where(NormaConcessionariaDocumento.id == doc_id)
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Documento normativo não encontrado.")

    if doc.tenant_id is not None and doc.tenant_id != ctx.integrador_id:
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            acao="CROSS_TENANT_ACCESS_BLOCKED",
            entidade="normas_concessionaria_documentos",
            entidade_id=doc_id,
            ip=ctx.client_ip,
            detalhes={"motivo": "Tentativa de download de arquivo normativo de outro integrador"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado (Multi-Tenant): arquivo privado de outro integrador.",
        )

    if not doc.storage_key:
        raise HTTPException(
            status_code=404,
            detail="Este registro ainda não possui arquivo anexado no cofre privado.",
        )

    raw_bytes = read_norma_file_bytes(doc.storage_key, tenant_id=doc.tenant_id)
    if raw_bytes is None:
        raise HTTPException(
            status_code=404,
            detail="Arquivo não localizado no cofre de armazenamento.",
        )

    suffix = Path(doc.storage_key).suffix or (".pdf" if doc.formato == "PDF" else "")
    filename = Path(doc.original_filename or f"{doc.id}{suffix}").name
    content_type = doc.content_type or "application/octet-stream"
    if not raw_bytes or (doc.file_size and len(raw_bytes) != doc.file_size):
        raise HTTPException(502, "O arquivo está vazio ou incompleto. Verifique o anexo.")
    if content_type == "application/pdf" or filename.lower().endswith(".pdf"):
        from app.core.file_security import validate_pdf_bytes, MAX_PDF_PAGES_NORMA
        try:
            content_type = validate_pdf_bytes(raw_bytes, max_pages=MAX_PDF_PAGES_NORMA)
        except HTTPException as exc:
            raise HTTPException(502, "O anexo recebido não é um PDF válido para exibição.") from exc

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="NORMA_ARQUIVO_ACESSADO",
        entidade="normas_concessionaria_documentos",
        entidade_id=doc.id,
        ip=ctx.client_ip,
        detalhes={"filename": filename, "escopo": "global" if doc.tenant_id is None else "privado"},
    )
    return raw_bytes, content_type, filename


def generate_auditoria_markdown(db: Session) -> str:
    """Gera o relatório docs/auditoria_normas_concessionarias.md diretamente do banco oficial."""
    _ensure_seeded_if_empty(db)

    concs = db.execute(
        _active_utilities().order_by(Concessionaria.grupo_economico.asc(), Concessionaria.sigla.asc())
    ).scalars().all()
    global_docs = db.execute(
        select(NormaConcessionariaDocumento).where(NormaConcessionariaDocumento.tenant_id.is_(None))
    ).scalars().all()

    active_ids = {c.id for c in concs}
    global_docs = [d for d in global_docs if d.concessionaria_id is None or d.concessionaria_id in active_ids]
    national_docs = [d for d in global_docs if d.concessionaria_id is None]
    docs_by_conc: dict[str, list[NormaConcessionariaDocumento]] = defaultdict(list)
    for d in global_docs:
        if d.concessionaria_id:
            docs_by_conc[d.concessionaria_id].append(d)

    effective_status_by_id = {d.id: _effective_status_for_doc(d)[0] for d in global_docs}
    status_counts = Counter(effective_status_by_id[d.id] for d in global_docs)

    high_verified: list[tuple[Concessionaria, int, int, int]] = []
    partial_verified: list[tuple[Concessionaria, int, int, int]] = []
    manual_heavy: list[tuple[Concessionaria, int, int, int]] = []

    for c in concs:
        cdocs = docs_by_conc.get(c.id, [])
        verif = sum(1 for d in cdocs if effective_status_by_id[d.id] == "oficial_verificado")
        links = sum(1 for d in cdocs if effective_status_by_id[d.id] == "link_portal_sem_pdf")
        pend = sum(1 for d in cdocs if effective_status_by_id[d.id] in {"pendente_upload_manual", "revisao_antiga"})
        if pend == 0 and verif >= 3:
            high_verified.append((c, verif, links, pend))
        elif verif >= 1 or links >= 4:
            partial_verified.append((c, verif, links, pend))
        else:
            manual_heavy.append((c, verif, links, pend))

    lines: list[str] = [
        "# Auditoria Oficial — Normas & Concessionárias (AutoSolar IA)",
        "",
        f"**Data da Verificação:** `{VERIFIED_DATE_STR}`  ",
        "**Protocolo:** Anti-Alucinação Estrito (somente códigos, revisões e URLs confirmados em fontes oficiais públicas; portais com login/CAPTCHA ou sem PDF direto foram marcados transparentemente como `link_portal_sem_pdf` ou `pendente_upload_manual`).",
        "",
        "---",
        "",
        "## 1. Resumo Executivo da Cobertura",
        "",
        "| Indicador | Quantidade | Observação |",
        "| --- | ---: | --- |",
        f"| Concessionárias e permissionárias mapeadas | **{len(concs)}** | 100% reutilizando `utility_key` existente em `CONCESSIONARIAS_CAD_RULES` |",
        f"| Total de registros normativos cadastrados | **{len(global_docs)}** | {len(national_docs)} Base Regulatória Nacional + {len(global_docs) - len(national_docs)} (64 × 8 categorias) |",
        f"| `oficial_verificado` (PDF/DOCX/XLSX/URL direta confirmada) | **{status_counts['oficial_verificado']}** | Link oficial direto ou documento público verificado |",
        f"| `link_portal_sem_pdf` (página oficial/portal autenticado) | **{status_counts['link_portal_sem_pdf']}** | Portal confirmado; arquivo exige download autenticado ou seleção de anexo na página |",
        f"| `pendente_upload_manual` (sem link público aberto) | **{status_counts['pendente_upload_manual']}** | Necessário baixar no portal da distribuidora e anexar no cofre do AutoSolar IA |",
        f"| `revisao_antiga` (norma histórica / verificar vigência) | **{status_counts['revisao_antiga']}** | Documento público encontrado com revisão anterior à REN 1.059/2023; confirmar atualização |",
        f"| Concessionárias sem pendências de upload e >= 3 arquivos diretos | **{len(high_verified)}** | Cobertura imediata de normas e modelos diretos |",
        f"| Concessionárias com cobertura mista (links oficiais + pendências) | **{len(partial_verified)}** | Portais oficiais mapeados com indicação exata dos anexos pendentes |",
        f"| Concessionárias dependentes de upload manual (cooperativas/regionais) | **{len(manual_heavy)}** | Sem PDFs abertos em indexação pública; canal técnico/portal registrado |",
        "",
        "---",
        "",
        "## 2. Base Regulatória Nacional (Obrigatória para todas as distribuidoras)",
        "",
        "| Código | Título | Status | Fonte Oficial |",
        "| --- | --- | --- | --- |",
    ]
    for nd in national_docs:
        url_cell = f"[Abrir fonte]({nd.url_oficial})" if nd.url_oficial else "Upload local / ABNT"
        lines.append(f"| `{nd.codigo_norma}` | {nd.titulo} | `{effective_status_by_id[nd.id]}` | {url_cell} |")

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Classificação das Concessionárias por Cobertura Verificada",
            "",
            f"### 3.1. Alta Cobertura Oficial Direta ({len(high_verified)} concessionárias — 0 pendências manuais)",
            "",
            "| Concessionária | Grupo Econômico | UFs | Verificados (Diretos) | Links de Portal | Pendências | Portal GD |",
            "| --- | --- | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for c, verif, links, pend in sorted(high_verified, key=lambda x: (-x[1], x[0].sigla)):
        portal = f"[Portal]({c.url_portal_gd})" if c.url_portal_gd else "—"
        lines.append(
            f"| **{c.sigla}** (`{c.utility_key}`) | {c.grupo_economico} | {', '.join(c.ufs)} | {verif} | {links} | {pend} | {portal} |"
        )

    lines.extend(
        [
            "",
            f"### 3.2. Cobertura Parcial / Portal Oficial Confirmado ({len(partial_verified)} concessionárias)",
            "",
            "| Concessionária | Grupo Econômico | UFs | Verificados | Links de Portal | Pendentes/Revisão | Portal GD |",
            "| --- | --- | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for c, verif, links, pend in sorted(partial_verified, key=lambda x: (-x[1], -x[2], x[0].sigla)):
        portal = f"[Portal]({c.url_portal_gd})" if c.url_portal_gd else "—"
        lines.append(
            f"| **{c.sigla}** (`{c.utility_key}`) | {c.grupo_economico} | {', '.join(c.ufs)} | {verif} | {links} | {pend} | {portal} |"
        )

    if manual_heavy:
        lines.extend(
            [
                "",
                f"### 3.3. Dependentes de Coleta/Upload Manual ({len(manual_heavy)} concessionárias/permissionárias)",
                "",
                "| Concessionária | Grupo Econômico | UFs | Verificados | Links de Portal | Pendentes/Revisão | Canal / Portal |",
                "| --- | --- | --- | ---: | ---: | ---: | --- |",
            ]
        )
        for c, verif, links, pend in sorted(manual_heavy, key=lambda x: x[0].sigla):
            portal = f"[Portal]({c.url_portal_gd})" if c.url_portal_gd else (c.canal_tecnico or "—")
            lines.append(
                f"| **{c.sigla}** (`{c.utility_key}`) | {c.grupo_economico} | {', '.join(c.ufs)} | {verif} | {links} | {pend} | {portal} |"
            )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Links Diretos Oficiais Confirmados (`oficial_verificado`)",
            "",
        ]
    )
    by_group: dict[str, list[Concessionaria]] = defaultdict(list)
    for c in concs:
        by_group[c.grupo_economico].append(c)

    for grp in sorted(by_group.keys()):
        grp_entries: list[str] = []
        for c in by_group[grp]:
            verified_docs = [
                d
                for d in docs_by_conc.get(c.id, [])
                if effective_status_by_id[d.id] == "oficial_verificado" and d.url_oficial
            ]
            if not verified_docs:
                continue
            grp_entries.append(f"#### {c.sigla} ({', '.join(c.ufs)})")
            for vd in verified_docs:
                code_str = f" `{vd.codigo_norma}`" if vd.codigo_norma else ""
                rev_str = f" ({vd.revisao})" if vd.revisao else ""
                grp_entries.append(
                    f"- **{NORMA_CATEGORIA_LABELS.get(vd.categoria, vd.categoria)}**{code_str}{rev_str} — [{vd.titulo}]({vd.url_oficial}) `[{vd.formato}]`"
                )
            grp_entries.append("")
        if grp_entries:
            lines.append(f"### {grp}")
            lines.append("")
            lines.extend(grp_entries)

    lines.extend(
        [
            "---",
            "",
            "## 5. Itens Pendentes de Upload Manual ou Revisão (`pendente_upload_manual` / `revisao_antiga`)",
            "",
            "Use o botão **`Anexar / Atualizar PDF`** na aba **Biblioteca → Normas & Concessionárias** (ou filtre por **`Somente c/ pendências`**) para subir o arquivo oficial assim que baixado no portal autenticado da distribuidora.",
            "",
            "| Concessionária | Categoria | Status | Código / Norma | Ação Recomendada (`observacao_verificacao`) |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for c in concs:
        for d in docs_by_conc.get(c.id, []):
            if d.status_verificacao in {"pendente_upload_manual", "revisao_antiga"}:
                obs = (d.observacao_verificacao or d.resumo_exigencias).replace("\n", " ").replace("|", "/")
                code = d.codigo_norma or "—"
                lines.append(
                    f"| **{c.sigla}** ({', '.join(c.ufs)}) | {NORMA_CATEGORIA_LABELS.get(d.categoria, d.categoria)} | `{d.status_verificacao}` | {code} | {obs} |"
                )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Fontes Oficiais Consultadas (`2026-12-17`)",
            "",
            "- **Legislação Federal / ANEEL / INMETRO:** Planalto (`planalto.gov.br`), Ministério de Minas e Energia (`gov.br/mme`), ANEEL (`gov.br/aneel`), INMETRO (`inmetro.gov.br`) e Catálogo ABNT (`abntcatalogo.com.br`).",
            "- **Grupo CPFL Energia (Paulista, Piratininga, Santa Cruz, RGE):** `cpfl.com.br` (GED 15303, GED 13, Formulário GED 15303, Portal Projetos Particulares).",
            "- **Grupo Energisa (9 distribuidoras):** `energisa.com.br` (NDU-013, NDU-001, Portal de Projetos / ACESSANTE).",
            "- **Grupo Neoenergia (Coelba, Celpe, Cosern, Elektro, Brasília):** `neoenergia.com` (NOR.DISTRIBU-ENGE-0021 / DIS-NOR-012 / DIS-NOR-030, Portais GD regionais).",
            "- **Grupo Equatorial Energia (AL, AP, GO, MA, PA, PI, CEEE-D):** `equatorialenergia.com.br` (NT.00020.EQTL, NT.00001.EQTL, anexos oficiais de procuração e formulários).",
            "- **Grupo Enel Brasil (SP, RJ, CE):** `enel.com.br` (Portal de Projetos Enel, normas LIG BT / NDGD).",
            "- **Cemig Distribuição (MG):** `cemig.com.br` (ND 5.30, ND 5.1, Portal Cemig Atende / APRweb).",
            "- **Copel Distribuição (PR):** `copel.com` (NTC 905200, NTC 901100, Portal GD Copel).",
            "- **Celesc Distribuição (SC):** `celesc.com.br` / `conecte.celesc.com.br` (I-432.0004, E-321.0001 — downloads internos via sistema PEPWeb/Conecte).",
            "- **Light (RJ):** `light.com.br` (RECON-BT, Portais GD Light).",
            "- **Grupo EDP Brasil (SP, ES):** `edp.com.br` (PT.DT.PDN.03.10.023, EDP Online Projetos).",
            "- **Distribuidoras Regionais & Cooperativas Permissionárias:** Portais oficiais de Amazonas Energia (Âmbar AM), Roraima Energia (Âmbar RR), ELFSM, DMED, Eletrocar, Hidropan, Demei, Mux Energia, Nova Palma, DCELT, EFLUL, EFLJC, CooperAliança, CHESP, Cocel, Sulgipe, Forcel, Ienergia, FECOERGS (Certel, Certaja, Coprel, Creral, Creluz, Ceriluz, Cerfox, Cermissões) e FECOERUSC/SP/SE (Cermoful, Cergal, Ceral, CERIM, CERRP, CERCOS).",
            "",
            "---",
            "",
            "## 7. Auditoria Complementar — Dados Legados da Biblioteca Técnica (Revisão Pré-Produção)",
            "",
            "1. **Divergência visual `201` vs `67` em Modelos de Diagramas (Esclarecida na UI):**",
            f"   - A biblioteca tem {3 * (len(concs) + 1)} modelos em {len(concs) + 1} padrões, incluindo o Universal ABNT.",
            "2. **Datasheets compartilhados/divergentes em `backend/app/services/equipment_catalog.py` (requer substituição pelos PDFs específicos antes de produção):**",
            "   - **Trina Vertex N 610W (`TSM-610NEG19RC.20`), Vertex N 585W e Vertex N 700W (`TSM-700NEG21C.20`):** atualmente apontam para `official_trina_vertex_s_plus.pdf` (`Vertex S+ 515W NEG18R.28`, família diferente).",
            "   - **Growatt MOD 8KTL3-X LV (8,0 kW trifásico):** aponta para `official_growatt_min_2500_6000tl_x.pdf` (família MIN monofásica 2,5–6 kW).",
            "   - **Sungrow SG8.0RS (8,0 kW):** aponta para `official_sungrow_sg3_5rs.pdf` (família 3–5 kW); **SG25CX-P2 / SG75CX-P2** compartilham `official_sungrow_sg50cx_p2.pdf`.",
            "   - **Deye SUN-8K-G03 / 10K-G04-LV / 12K-G04-LV / 15K-G05-LV:** compartilham o arquivo `official_deye_string_4_12k_g05.pdf`.",
            "3. **Numerações e PDFs INMETRO do catálogo padrão (`equipment_catalog.py` / `equipment_library.py`):**",
            "   - Os 55 itens pré-cadastrados utilizam numerações de registro de referência no seed (ex.: `007412/2024`, `008115/2024`, `003812/2023`) vinculadas a PDFs-resumo gerados localmente (`inmetro_*.pdf`) e **não** às portarias/certificados originais baixados do portal `registro.inmetro.gov.br` (PBE Fotovoltaico). Recomenda-se validar cada número no portal oficial do INMETRO e substituir pelo extrato/certificado oficial antes de protocolar projetos reais em produção.",
            "",
        ]
    )
    return "\n".join(lines)
