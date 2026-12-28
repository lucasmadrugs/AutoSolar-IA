from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

NormaCategoria = Literal[
    "norma_mmgd",
    "padrao_entrada",
    "memorial",
    "formularios",
    "procuracao",
    "cad_unifilar",
    "termos_vistoria",
    "portal_canal",
]

NormaStatusVerificacao = Literal[
    "oficial_verificado",
    "link_portal_sem_pdf",
    "pendente_upload_manual",
    "arquivo_proprio",
    "revisao_antiga",
]

NormaFormato = Literal[
    "PDF",
    "DOCX",
    "XLSX",
    "XLSM",
    "ODT",
    "DWG/DXF",
    "PNG",
    "ZIP",
    "PORTAL",
]

NormaEscopo = Literal["global", "privado"]

NORMA_CATEGORIA_LABELS: dict[str, str] = {
    "norma_mmgd": "Norma MMGD",
    "padrao_entrada": "Padrão de Entrada",
    "memorial": "Memorial Descritivo",
    "formularios": "Formulários",
    "procuracao": "Procuração",
    "cad_unifilar": "CAD / Unifilar",
    "termos_vistoria": "Termos & Vistoria",
    "portal_canal": "Portal & Canal",
}

NORMA_STATUS_LABELS: dict[str, str] = {
    "oficial_verificado": "Oficial Verificado",
    "link_portal_sem_pdf": "Link Oficial",
    "pendente_upload_manual": "Pendente Upload",
    "arquivo_proprio": "Arquivo Próprio",
    "revisao_antiga": "Revisão Antiga",
}


class RegrasProjetoSchema(BaseModel):
    formatos_aceitos: list[str] = Field(default_factory=lambda: ["PDF"])
    assinatura_aceita: str = Field(
        default="Confirmar no Portal GD da distribuidora a exigência de assinatura digital (gov.br / ICP-Brasil) ou manuscrita."
    )
    exige_modelo_memorial_proprio: bool = False
    exige_modelo_procuracao_proprio: bool = False
    exige_reconhecimento_firma: bool | None = None
    exige_dwg_dxf: bool = False
    exige_dsv_ca: bool = False
    atencao_inversao_fluxo: bool = True
    regras_inversao_fluxo: str = Field(
        default="Sujeito à análise de inversão de fluxo (REN ANEEL 1.059/2023 · Art. 73-A)."
    )
    obs_padrao_entrada: str = Field(default="")
    pegadinhas_reprovacao: list[str] = Field(default_factory=list)
    notas_personalizadas: str = Field(default="")


class RegrasProjetoUpdateRequest(RegrasProjetoSchema):
    escopo: NormaEscopo = "privado"


class NormaDocumentoResponse(BaseModel):
    id: str
    tenant_id: str | None = None
    escopo: NormaEscopo
    concessionaria_id: str | None = None
    concessionaria_sigla: str | None = None
    concessionaria_utility_key: str | None = None
    categoria: NormaCategoria
    categoria_label: str
    titulo: str
    codigo_norma: str
    revisao: str
    data_publicacao: str
    formato: str
    url_oficial: str | None = None
    has_uploaded_file: bool = False
    arquivo_url: str | None = None
    original_filename: str | None = None
    file_size: int = 0
    resumo_exigencias: str
    notas_praticas: str = ""
    status_verificacao: NormaStatusVerificacao
    status_label: str
    nivel_tensao: Literal["BT", "MT", "BT/MT", "todos"] = "todos"
    potencia_max_kw: float | None = None
    aplicabilidade: str = ""
    versao_hash: str | None = None
    ultima_verificacao_em: datetime | None = None
    observacao_verificacao: str = ""
    pode_editar: bool = False
    pode_excluir: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ConcessionariaNormasSummary(BaseModel):
    id: str
    utility_key: str
    sigla: str
    nome_oficial: str
    grupo_economico: str
    ufs: list[str]
    regiao: str
    tipo_agente: str
    url_portal_gd: str
    url_pagina_normas: str
    canal_tecnico: str
    ultima_verificacao_em: datetime | None = None
    total_docs: int = 0
    verificados_count: int = 0
    links_oficiais_count: int = 0
    pendentes_count: int = 0
    proprios_count: int = 0
    arquivos_locais_count: int = 0
    categorias_cobertas: int = 0
    total_categorias: int = 8
    has_regras_personalizadas: bool = False
    regras_projeto: RegrasProjetoSchema = Field(default_factory=RegrasProjetoSchema)
    documentos: list[NormaDocumentoResponse] = Field(default_factory=list)


class NormasKpiResumo(BaseModel):
    total_concessionarias: int
    total_documentos: int
    documentos_nacionais: int
    verificados: int
    links_oficiais: int
    pendentes_pdf: int
    arquivos_proprios: int
    revisao_antiga: int
    concessionarias_com_pdf_oficial: int
    arquivos_no_cofre: int = 0
    concessionarias_com_arquivo_local: int = 0


class NormasConcessionariasListResponse(BaseModel):
    kpis: NormasKpiResumo
    grupos: list[str]
    ufs: list[str]
    base_nacional: list[NormaDocumentoResponse]
    concessionarias: list[ConcessionariaNormasSummary]


class NormasDocumentosListResponse(BaseModel):
    total: int
    items: list[NormaDocumentoResponse]
