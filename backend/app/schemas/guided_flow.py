"""Schemas do Motor Transversal de Fluxo Guiado Universal."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.services.utility_modules.manifest import (
    DocumentoManifesto,
    EtapaDestinoId,
    EtapaFluxoId,
    ManifestoModulo,
    SeveridadePendencia,
)

EstadoEtapa = Literal["bloqueada", "disponivel", "em_andamento", "concluida", "incompleta", "desatualizada"]
EstadoProntidao = Literal[
    "bloqueado_erro_grave",
    "fora_do_escopo",
    "pendente_revisao",
    "estudo_com_pendencias",
    "apto_para_protocolo",
]
EstadoFluxo = Literal[
    "rascunho",
    "estudo_com_pendencias",
    "pronto_para_conferencia",
    "conferido_escopo_validado",
    "exportado_assinatura_protocolo",
]


class ProximaAcaoPayload(BaseModel):
    titulo: str
    descricao: str
    etapa_destino: EtapaFluxoId
    subetapa_destino: str | None = None
    campo_destino: str | None = None


class EtapaResumo(BaseModel):
    """Estado da etapa no stepper. Pendências nomeadas vão em
    ``GuidedFlowResponse.pendencias_por_etapa[id]``; ``motivos`` cobre a
    incompletude sem pendência correspondente (ex.: dossiê não gerado,
    revisão não confirmada), para etapa incompleta nunca ficar muda."""

    id: EtapaFluxoId
    numero: int | None = None
    titulo: str
    descricao_curta: str
    estado: EstadoEtapa
    desbloqueada: bool
    visitada: bool
    concluida: bool = False  # Independente da indicação visual de etapa atual.
    opcional: bool = False
    motivos: list[str] = Field(default_factory=list)  # Só quando incompleta e sem pendência nomeada.


class CampoResolvido(BaseModel):
    id: str
    canonico: bool
    rotulo: str
    tipo: str
    origem: str
    editavel: bool
    valor: Any = None
    preenchido: bool = False
    obrigatorio: bool = False
    opcoes: list[dict[str, str]] = Field(default_factory=list)
    validacao_formato: str | None = None
    norma_ref: str
    etapa_origem: EtapaDestinoId
    dica: str | None = None


class DocumentoAvaliado(BaseModel):
    documento: DocumentoManifesto
    aplicavel: bool
    motivo_nao_aplicavel: str | None = None
    desatualizado: bool = False
    pode_gerar_previa: bool = False


class UploadStatusItem(BaseModel):
    doc_kind: str
    rotulo: str
    enviado: bool
    aplicavel: bool = True
    motivo_nao_aplicavel: str | None = None
    original_filename: str | None = None
    file_url: str | None = None
    uploaded_at: str | None = None


class SubetapaAvaliada(BaseModel):
    id: str
    ordem: int
    codigo: str
    titulo: str
    descricao: str
    quando_se_aplica: str
    aplicavel: bool
    motivo_nao_aplicavel: str | None = None
    campos: list[CampoResolvido] = Field(default_factory=list)
    documentos: list[DocumentoAvaliado] = Field(default_factory=list)
    uploads: list[UploadStatusItem] = Field(default_factory=list)
    observacoes_norma: list[str] = Field(default_factory=list)


class PendenciaItem(BaseModel):
    """Pendência nomeada: listada na Revisão final, na barreira de exportação
    e agrupada por etapa em ``pendencias_por_etapa`` para o stepper mostrar
    o que falta na etapa ativa/incompleta, com link ao campo."""

    codigo: str
    titulo: str
    o_que_falta: str
    por_que_exigido: str
    norma_ref: str
    severidade: SeveridadePendencia
    etapa_destino: EtapaDestinoId
    subetapa_destino: str | None = None
    campo_destino: str | None = None
    grupo_etapa: str


class RevisaoFinalPayload(BaseModel):
    avisos_equipamentos: list[str] = Field(default_factory=list)
    estado_prontidao: EstadoProntidao
    rotulo_prontidao: str
    apto_para_protocolo: bool
    fora_do_escopo: bool
    bloqueado_exportacao_estudo: bool
    motivos_pronto: list[str] = Field(default_factory=list)
    bloqueado_exportacao_pronto: bool
    bloqueios_exportacao: list[str] = Field(default_factory=list)
    total_erros_graves: int = 0
    total_pendencias: int = 0
    pendencias: list[PendenciaItem] = Field(default_factory=list)
    artefatos_desatualizados: list[str] = Field(default_factory=list)
    revisao_concluida: bool = False


class AvisoTrocaConcessionaria(BaseModel):
    anterior: str
    atual: str
    campos_descartados: list[str] = Field(default_factory=list)
    mensagem: str
    ocorrido_em: str


class InvalidationStatus(BaseModel):
    base_fingerprint: str
    generated_fingerprints: dict[str, str] = Field(default_factory=dict)
    desatualizados: list[str] = Field(default_factory=list)


class CoordenadasSirgasPayload(BaseModel):
    datum: str = "SIRGAS 2000"
    confirmada: bool = False
    source: str = "manual"
    latitude_str: str = ""
    longitude_str: str = ""
    decimal: dict[str, float] | None = None
    gms: dict[str, str] | None = None
    utm: dict[str, Any] | None = None
    erro: str | None = None


class EssConfirmation(BaseModel, extra="forbid"):
    item: str = Field(max_length=40)
    choice: str = Field(max_length=40)
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    reference: str | None = Field(default=None, max_length=100)


class GuidedFlowResponse(BaseModel):
    ess_review: dict[str, Any] | None = None
    project_id: str
    project_versao: int = 1
    project_code: str
    utility_company: str
    revisao_distribuidora_pendente: bool = False
    etapa_atual: EtapaFluxoId
    subetapa_atual: str | None = None
    maior_etapa_desbloqueada: int
    etapas: list[EtapaResumo]
    manifesto: ManifestoModulo
    subetapas_avaliadas: list[SubetapaAvaliada]
    coordenadas_sirgas: CoordenadasSirgasPayload
    applicant_is_holder: bool = True
    credit_change_requested: bool = False
    neo_review: dict | None = None
    neo_portal: dict[str, Any] | None = None
    cpfl_portal: dict[str, Any] | None = None
    module_fields: dict[str, Any] = Field(default_factory=dict)
    uploads: dict[str, UploadStatusItem] = Field(default_factory=dict)
    invalidation: InvalidationStatus
    aviso_troca_concessionaria: AvisoTrocaConcessionaria | None = None
    revisao_final: RevisaoFinalPayload
    estado_fluxo: EstadoFluxo = "estudo_com_pendencias"
    rotulo_estado_fluxo: str = "Estudo com pendências"
    honest_status: dict[str, str] = Field(default_factory=dict)
    proxima_acao: ProximaAcaoPayload | None = None
    consequencia_estado: str = ""
    pendencias_por_etapa: dict[str, list[PendenciaItem]] = Field(default_factory=dict)


class GuidedFlowStateUpdate(BaseModel):
    etapa_atual: EtapaFluxoId | None = None
    subetapa_atual: str | None = None
    avancar: bool = False
    marcar_revisao_concluida: bool | None = None
    applicant_is_holder: bool | None = None
    credit_change_requested: bool | None = None
    neo_confirm_hash: str | None = Field(None, pattern="^[a-f0-9]{64}$")
    module_fields: dict[str, Any] | None = None
    latitude: str | None = None
    longitude: str | None = None
    coordenada_confirmada: bool | None = None
    dispensar_aviso_troca: bool = False
    versao_base: int | None = Field(default=None, ge=1)
    mutation_id: str | None = Field(default=None, max_length=128)
    draft_mode: bool = False


class CoordinatesConvertRequest(BaseModel):
    latitude: str
    longitude: str
    confirmada: bool = False
