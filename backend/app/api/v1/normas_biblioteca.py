from __future__ import annotations

import unicodedata
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext, get_current_integrador
from app.core.database import get_db
from app.schemas.normas import (
    ConcessionariaNormasSummary,
    NormaDocumentoResponse,
    NormasConcessionariasListResponse,
    NormasDocumentosListResponse,
    RegrasProjetoUpdateRequest,
)
from app.services.normas_service import (
    create_norma_documento,
    delete_norma_documento,
    get_norma_file_download,
    list_concessionarias_with_normas,
    list_normas_documentos,
    update_norma_documento,
    upsert_concessionaria_regras,
)

router = APIRouter(prefix="/biblioteca/normas", tags=["Biblioteca — Normas & Concessionárias"])


def _safe_content_disposition(disposition: str, filename: str) -> str:
    ascii_name = (
        unicodedata.normalize("NFKD", filename)
        .encode("ascii", "ignore")
        .decode("ascii")
        .replace('"', "")
        .replace("\r", "")
        .replace("\n", "")
        .strip()
        or "documento.pdf"
    )
    utf8_quoted = quote(filename, safe="")
    return f'{disposition}; filename="{ascii_name}"; filename*=UTF-8\'\'{utf8_quoted}'


@router.get("", response_model=NormasDocumentosListResponse)
def get_normas_documentos(
    concessionaria_id: str | None = Query(default=None),
    grupo: str | None = Query(default=None),
    uf: str | None = Query(default=None),
    categoria: str | None = Query(default=None),
    status: str | None = Query(default=None),
    busca: str | None = Query(default=None),
    incluir_nacionais: bool = Query(default=True),
    nivel_tensao: str | None = Query(default=None),
    potencia_kw: float | None = Query(default=None, ge=0),
    aplicabilidade: str | None = Query(default=None),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> NormasDocumentosListResponse:
    return list_normas_documentos(
        db,
        ctx,
        concessionaria_id=concessionaria_id,
        grupo=grupo,
        uf=uf,
        categoria=categoria,
        status_filter=status,
        busca=busca,
        incluir_nacionais=incluir_nacionais,
        nivel_tensao=nivel_tensao,
        potencia_kw=potencia_kw,
        aplicabilidade=aplicabilidade,
    )


@router.get("/concessionarias", response_model=NormasConcessionariasListResponse)
def get_normas_concessionarias(
    concessionaria_id: str | None = Query(default=None),
    grupo: str | None = Query(default=None),
    uf: str | None = Query(default=None),
    categoria: str | None = Query(default=None),
    status: str | None = Query(default=None),
    busca: str | None = Query(default=None),
    apenas_pendencias: bool = Query(default=False),
    apenas_no_cofre: bool = Query(default=False),
    nivel_tensao: str | None = Query(default=None),
    potencia_kw: float | None = Query(default=None, ge=0),
    aplicabilidade: str | None = Query(default=None),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> NormasConcessionariasListResponse:
    return list_concessionarias_with_normas(
        db,
        ctx,
        concessionaria_id=concessionaria_id,
        grupo=grupo,
        uf=uf,
        categoria=categoria,
        status_filter=status,
        busca=busca,
        apenas_pendencias=apenas_pendencias,
        apenas_no_cofre=apenas_no_cofre,
        nivel_tensao=nivel_tensao,
        potencia_kw=potencia_kw,
        aplicabilidade=aplicabilidade,
    )


@router.post("", response_model=NormaDocumentoResponse, status_code=201)
async def post_norma_documento(
    concessionaria_id: str | None = Form(default=None),
    categoria: str = Form(...),
    titulo: str = Form(...),
    codigo_norma: str = Form(default=""),
    revisao: str = Form(default=""),
    data_publicacao: str = Form(default=""),
    formato: str = Form(default="PDF"),
    url_oficial: str | None = Form(default=None),
    resumo_exigencias: str = Form(default=""),
    notas_praticas: str = Form(default=""),
    status_verificacao: str | None = Form(default=None),
    observacao_verificacao: str = Form(default=""),
    escopo: str = Form(default="privado"),
    arquivo: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> NormaDocumentoResponse:
    return await create_norma_documento(
        db,
        ctx,
        concessionaria_id=concessionaria_id,
        categoria=categoria,
        titulo=titulo,
        codigo_norma=codigo_norma,
        revisao=revisao,
        data_publicacao=data_publicacao,
        formato=formato,
        url_oficial=url_oficial,
        resumo_exigencias=resumo_exigencias,
        notas_praticas=notas_praticas,
        status_verificacao=status_verificacao,
        observacao_verificacao=observacao_verificacao,
        escopo=escopo,
        arquivo=arquivo,
    )


@router.put("/{doc_id}", response_model=NormaDocumentoResponse)
async def put_norma_documento(
    doc_id: str,
    categoria: str | None = Form(default=None),
    titulo: str | None = Form(default=None),
    codigo_norma: str | None = Form(default=None),
    revisao: str | None = Form(default=None),
    data_publicacao: str | None = Form(default=None),
    formato: str | None = Form(default=None),
    url_oficial: str | None = Form(default=None),
    resumo_exigencias: str | None = Form(default=None),
    notas_praticas: str | None = Form(default=None),
    status_verificacao: str | None = Form(default=None),
    observacao_verificacao: str | None = Form(default=None),
    remover_arquivo: bool = Form(default=False),
    arquivo: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> NormaDocumentoResponse:
    return await update_norma_documento(
        db,
        ctx,
        doc_id,
        categoria=categoria,
        titulo=titulo,
        codigo_norma=codigo_norma,
        revisao=revisao,
        data_publicacao=data_publicacao,
        formato=formato,
        url_oficial=url_oficial,
        resumo_exigencias=resumo_exigencias,
        notas_praticas=notas_praticas,
        status_verificacao=status_verificacao,
        observacao_verificacao=observacao_verificacao,
        remover_arquivo=remover_arquivo,
        arquivo=arquivo,
    )


@router.delete("/{doc_id}")
def delete_norma_documento_endpoint(
    doc_id: str,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> dict:
    return delete_norma_documento(db, ctx, doc_id)


@router.put("/concessionarias/{concessionaria_id}/regras", response_model=ConcessionariaNormasSummary)
def put_concessionaria_regras(
    concessionaria_id: str,
    payload: RegrasProjetoUpdateRequest,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> ConcessionariaNormasSummary:
    return upsert_concessionaria_regras(db, ctx, concessionaria_id, payload)


@router.get("/arquivos/{doc_id}")
def get_norma_arquivo(
    doc_id: str,
    download: bool = Query(default=False),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> Response:
    raw_bytes, content_type, filename = get_norma_file_download(db, ctx, doc_id)
    is_inline_viewable = (
        content_type in {"application/pdf", "image/png", "image/jpeg", "image/webp"}
        and not download
    )
    disposition = "inline" if is_inline_viewable else "attachment"
    return Response(
        content=raw_bytes,
        media_type=content_type,
        headers={
            "Content-Disposition": _safe_content_disposition(disposition, filename),
            "Content-Security-Policy": "sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
