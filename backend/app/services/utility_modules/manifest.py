"""Contrato único do Manifesto Declarativo por Concessionária (motor transversal)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

EtapaFluxoId = Literal[
    "visao_geral",
    "cliente_uc",
    "equipamentos",
    "rt_art",
    "documentos_concessionaria",
    "diagramas",
    "revisao_final",
    "dossie",
    "proposta",
]

EtapaDestinoId = Literal[
    "cliente_uc",
    "equipamentos",
    "rt_art",
    "documentos_concessionaria",
    "diagramas",
    "revisao_final",
]

SeveridadePendencia = Literal["erro_grave", "pendencia"]
StatusTemplateDocumento = Literal["oficial_preenchido", "generico_estudo", "ausente", "portal_externo"]
StatusModulo = Literal["referencia", "ativo_sp", "estacionado", "generico"]


class NormaReferencia(BaseModel):
    codigo: str
    titulo: str
    revisao: str
    vigencia: str
    vigencia_confirmada: bool = False
    evidencia: str
    divergencia: str | None = None


class IdentidadeManifesto(BaseModel):
    id: str
    grupo: str
    distribuidoras: dict[str, str]  # chave_canonica -> sigla
    normas: list[NormaReferencia]
    fontes: list[str]
    status_modulo: StatusModulo
    promessa_honesta: str
    divergencias_registradas: dict[str, str] = Field(default_factory=dict)


class ForaDeEscopoItem(BaseModel):
    codigo: str
    descricao: str
    acao_bloqueio: Literal["bloquear_exportacao", "marcar_fora_do_escopo"] = "bloquear_exportacao"
    norma_ref: str


class EscopoDeclarado(BaseModel):
    resumo_suportado: str
    ligacoes_suportadas: list[str]
    tensoes_suportadas: dict[str, list[str]]
    potencia_min_kw: float = 0.0
    potencia_max_kw: float = 75.0
    topologias_suportadas: list[str]
    fora_de_escopo: list[ForaDeEscopoItem]


class SubetapaDocumento(BaseModel):
    id: str
    ordem: int
    codigo: str
    titulo: str
    descricao: str
    quando_se_aplica: str
    aplicabilidade: str = "sempre"
    campos_ids: list[str] = Field(default_factory=list)
    documentos_ids: list[str] = Field(default_factory=list)
    uploads_ids: list[str] = Field(default_factory=list)
    observacoes_norma: list[str] = Field(default_factory=list)


class CampoOpcao(BaseModel):
    valor: str
    rotulo: str


class CampoManifesto(BaseModel):
    id: str
    canonico: bool
    rotulo: str
    tipo: Literal["text", "number", "select", "boolean", "upload", "coords", "credit_allocations", "textarea"]
    origem: Literal["fatura", "equipamento", "calculo", "manual", "upload", "perfil_rt"]
    editavel: bool = True
    opcoes: list[CampoOpcao] = Field(default_factory=list)
    obrigatorio_quando: str | None = None
    validacao_formato: str | None = None
    norma_ref: str
    etapa_origem: EtapaDestinoId = "documentos_concessionaria"
    dica: str | None = None


class TemplateOficialMeta(BaseModel):
    arquivo: str
    versao: str
    hash_sha256: str
    origem: str


class DocumentoManifesto(BaseModel):
    id: str
    nome_oficial: str
    anexo_correspondente: str
    aplicabilidade: str = "sempre"
    status_template: StatusTemplateDocumento
    template_oficial: TemplateOficialMeta | None = None
    declaracao_ausencia: str | None = None
    adapter_gerador: str | None = None
    nome_arquivo_saida: str
    preservar_nome_oficial: bool = False
    assinatura_exigida: str
    substitui: list[str] = Field(default_factory=list)
    nao_substitui: list[str] = Field(default_factory=list)
    norma_ref: str


class ValidacaoManifesto(BaseModel):
    codigo: str
    titulo: str
    severidade: SeveridadePendencia
    norma_ref: str
    etapa_destino: EtapaDestinoId
    subetapa_destino: str | None = None
    campo_destino: str | None = None
    descricao: str


class PlacaAdvertenciaSpec(BaseModel):
    dimensoes_mm: str
    texto: str
    material: str
    quantidade_minima: int = 1
    fixacao: str
    proibicoes: list[str] = Field(default_factory=list)
    exige_endereco: bool = False
    norma_ref: str
    confirmada: bool = False


class RequisitosDiagrama(BaseModel):
    tipos_exigidos: list[str]
    tipos_condicionais: dict[str, str] = Field(default_factory=dict)
    formato_folha_padrao: Literal["A1", "A2", "A3", "A4"] = "A3"
    versao_dxf: Literal["AC1024", "AC1021"] = "AC1024"
    regra_cor: Literal["padrao_cad", "somente_preto"] = "padrao_cad"
    dsv_obrigatorio_bt_com_inversor: bool = False
    dsv_regra: str
    placa_advertencia: PlacaAdvertenciaSpec
    renderer_adapter: str | None = None
    regras_graficas: list[str] = Field(default_factory=list)


class InstrucoesProtocolo(BaseModel):
    canal_portal: str
    portal_url: str | None = None
    ordem_upload: list[str] = Field(default_factory=list)
    nomes_esperados: list[str] = Field(default_factory=list)
    passos_externos_integrador: list[str] = Field(default_factory=list)
    prazos_criticos: list[str] = Field(default_factory=list)
    procuracao_regra: str
    procuracao_exige_cartorio_ou_icp: str


class ManifestoModulo(BaseModel):
    identidade: IdentidadeManifesto
    escopo: EscopoDeclarado
    subetapas: list[SubetapaDocumento]
    campos: list[CampoManifesto]
    documentos: list[DocumentoManifesto]
    validacoes: list[ValidacaoManifesto]
    diagramas: RequisitosDiagrama
    protocolo: InstrucoesProtocolo


FaseExigenciaId = Literal["antes_comprar_instalar", "instalacao", "vistoria"]
NivelExigencia = Literal["obrigatorio", "recomendado", "condicional"]
CategoriaExigencia = Literal[
    "equipamento",
    "documentacao",
    "padrao_entrada",
    "sinalizacao",
    "protecao",
    "vistoria",
    "seguranca",
]
StatusGuiaExigencias = Literal["validado_norma_oficial", "pendente_levantamento"]
ModeloPlacaVisual = Literal["cpfl_quadrada_13x13", "enel_adesivo_ou_retangular"]


class FonteOficialNorma(BaseModel):
    """Citação verificada de norma técnica ou portaria oficial vigente."""

    norma: str = Field(..., min_length=1)
    versao: str = Field(..., min_length=1)
    item: str = Field(..., min_length=1)
    pagina: str = Field(..., min_length=1)
    url_oficial: str | None = None


class ItemExigenciaConcessionaria(BaseModel):
    """Exigência operacional de campo vinculada a pelo menos uma fonte oficial."""

    id: str
    fase: FaseExigenciaId
    titulo: str
    resumo: str
    obrigatoriedade: NivelExigencia
    quando_aplica: str
    categoria: CategoriaExigencia
    fontes: list[FonteOficialNorma] = Field(..., min_length=1)


class PlacaAdvertenciaGuia(BaseModel):
    """Especificação normativa verificada da placa ou etiqueta de advertência."""

    titulo: str
    modelo_visual: ModeloPlacaVisual
    texto_linhas: list[str]
    dimensoes: str
    material: str
    quantidade_minima: int
    fixacao: str
    proibicoes: list[str] = Field(default_factory=list)
    observacao_divergencia: str | None = None
    fontes: list[FonteOficialNorma] = Field(..., min_length=1)


class PontoAusenteNaNorma(BaseModel):
    """Tópico verificado e conscientemente omitido por não constar na norma oficial."""

    topico: str
    constatacao: str
    normas_verificadas: list[str]


class CanalEmailExigencias(BaseModel):
    """Estado real do canal de envio por e-mail da guia de exigências."""

    disponivel: bool = False
    status: Literal["pendente", "disponivel"] = "pendente"
    motivo: str


class GuiaExigenciasConcessionaria(BaseModel):
    """Guia declarativo isolado por distribuidora ('O que a concessionária exige')."""

    status: StatusGuiaExigencias
    modulo_id: str
    distribuidora_chave: str
    distribuidora_codigo: str
    distribuidora_nome: str
    escopo_validado: str
    aviso_honesto: str
    data_validacao: str | None = None
    normas_base: list[FonteOficialNorma] = Field(default_factory=list)
    placa_advertencia: PlacaAdvertenciaGuia | None = None
    itens: list[ItemExigenciaConcessionaria] = Field(default_factory=list)
    pontos_nao_previstos_na_norma: list[PontoAusenteNaNorma] = Field(default_factory=list)
    envio_email: CanalEmailExigencias


def default_email_channel_status() -> CanalEmailExigencias:
    """Retorna o estado real atual do envio de guias por e-mail (restrito a eventos de conta)."""
    return CanalEmailExigencias(
        disponivel=False,
        status="pendente",
        motivo=(
            "Envio por e-mail pendente: o canal transacional da plataforma segue restrito a "
            "eventos de conta (recuperação de senha) e aguarda definição de remetente/domínio "
            "para envio de guias de exigências."
        ),
    )


def build_pending_requirements_guide(
    utility_key: str,
    code: str,
    display_name: str,
    modulo_id: str,
    *,
    aviso_custom: str | None = None,
) -> GuiaExigenciasConcessionaria:
    """Retorna um guia honestamente vazio para distribuidoras ainda sem validação item a item."""
    return GuiaExigenciasConcessionaria(
        status="pendente_levantamento",
        modulo_id=modulo_id,
        distribuidora_chave=utility_key,
        distribuidora_codigo=code,
        distribuidora_nome=display_name,
        escopo_validado="Levantamento normativo pendente",
        aviso_honesto=aviso_custom
        or (
            "As exigências de campo desta distribuidora ainda não foram validadas item a item "
            "na norma oficial vigente. Nenhum requisito foi importado de outra concessionária."
        ),
        data_validacao=None,
        normas_base=[],
        placa_advertencia=None,
        itens=[],
        pontos_nao_previstos_na_norma=[],
        envio_email=default_email_channel_status(),
    )


APLICABILIDADE_MOTIVOS: dict[str, str] = {
    "potencia_lte_10": "Aplicável apenas para potência de geração ≤ 10 kW.",
    "potencia_gt_10": "Aplicável apenas para potência de geração acima de 10 kW.",
    "potencia_10_a_75": "Aplicável apenas para potência de geração entre 10 kW e 75 kW.",
    "potencia_gt_75": "Aplicável apenas para minigeração acima de 75 kW.",
    "tem_beneficiarias_ou_rateio": "Não aplicável sem UCs beneficiárias ou solicitação de alteração de rateio.",
    "beneficiarias_gt_7": "Aplicável apenas quando houver mais de 7 UCs beneficiárias.",
    "solicitante_diferente_titular": "Não aplicável quando o próprio titular assina e protocola a solicitação.",
    "inversor_mono_em_trifasico": "Aplicável apenas quando houver inversor monofásico em ligação trifásica.",
    "grupo_a": "Aplicável apenas para unidades do Grupo A / Média Tensão.",
    "grupo_b": "Aplicável apenas para unidades do Grupo B / Baixa Tensão até 75 kW.",
    "zero_grid": "Aplicável apenas quando houver controle de exportação (Zero Grid / SCRPI).",
    "bess": "Aplicável apenas quando houver armazenamento de energia (SAE / baterias).",
    "emuc": "Aplicável apenas para agrupamento / múltiplas UCs (EMUC).",
    "medicao_indireta": "Aplicável apenas para medição indireta (disjuntor > 100 A ou TC/TP).",
    "geracao_sem_inversor": "Aplicável apenas para geradores sem inversor.",
    "dois_medidores_unidirecionais": "Aplicável apenas quando a UC utilizar dois medidores unidirecionais.",
}


def avaliar_aplicabilidade(condicao: str | None, ctx: dict[str, Any]) -> bool:
    """Avalia uma condição declarativa de aplicabilidade de forma determinística no backend."""
    if not condicao or condicao == "sempre":
        return True
    power = float(ctx.get("inverter_power_kw") or 0.0)
    conn = str(ctx.get("connection_type") or "")
    inv_phase = str(ctx.get("inverter_phase") or "")
    from app.services.canonical_source import is_grupo_b_subgroup as _is_grupo_b

    subgroup = str(ctx.get("subgroup") or "Grupo B")
    beneficiaries = int(ctx.get("beneficiaries_count") or 0)
    remote = bool(ctx.get("remote_self_consumption"))
    credit_change = bool(ctx.get("credit_change_requested"))
    raw_holder = ctx.get("applicant_is_holder")
    applicant_is_holder = True if raw_holder is None else bool(raw_holder)
    entrance_breaker = int(ctx.get("entrance_breaker_a") or 0)

    predicates: dict[str, bool] = {
        "sempre": True,
        "potencia_lte_10": power <= 10.0,
        "potencia_gt_10": power > 10.0,
        "potencia_10_a_75": 10.0 < power <= 75.0,
        "potencia_gt_75": power > 75.0,
        "tem_beneficiarias_ou_rateio": remote or beneficiaries > 0 or credit_change,
        "beneficiarias_gt_7": beneficiaries > 7,
        "solicitante_diferente_titular": not applicant_is_holder,
        "inversor_mono_em_trifasico": conn == "Trifásico" and (
            "Monofásico" in inv_phase or str(ctx.get("inverter_phases") or "") in ("L1", "L2", "L3")
        ),
        "grupo_a": (not _is_grupo_b(subgroup)) or power > 75.0,
        "grupo_b": _is_grupo_b(subgroup) and power <= 75.0,
        "zero_grid": bool(ctx.get("zero_grid") or ctx.get("scrpi")),
        "bess": bool(ctx.get("bess")),
        "emuc": bool(ctx.get("emuc") or ctx.get("multiple_units")),
        "medicao_indireta": bool(ctx.get("indirect_metering")) or entrance_breaker > 100,
        "geracao_sem_inversor": bool(ctx.get("sem_inversor")),
        "dois_medidores_unidirecionais": bool(ctx.get("two_unidirectional_meters")),
    }
    if condicao not in predicates:
        raise ValueError(f"Condição de aplicabilidade desconhecida: {condicao}")
    return predicates[condicao]


def explicar_nao_aplicabilidade(condicao: str | None) -> str:
    if not condicao:
        return "Não aplicável ao escopo atual."
    return APLICABILIDADE_MOTIVOS.get(condicao, f"Condição '{condicao}' não atendida para este projeto.")


def build_generic_fallback_manifest(rule: Any) -> ManifestoModulo:
    """Manifesto honesto de fallback para distribuidoras sem módulo normativo dedicado."""
    utility_key = getattr(rule, "utility_key", "UNIVERSAL_ABNT")
    short = getattr(rule, "short_name", utility_key)
    norm_code = getattr(rule, "norm_code", "ABNT NBR 16690 / REN 1.000")
    portal_name = getattr(rule, "portal_name", "Portal GD da Distribuidora")
    portal_url = getattr(rule, "portal_url", None)

    return ManifestoModulo(
        identidade=IdentidadeManifesto(
            id=f"generico/{utility_key.lower().replace(' ', '-')}",
            grupo=getattr(rule, "group_name", "Distribuidora sem módulo dedicado"),
            distribuidoras={utility_key: short},
            normas=[
                NormaReferencia(
                    codigo=norm_code,
                    titulo=getattr(rule, "norm_title", "Norma técnica da distribuidora"),
                    revisao="Conferir no portal oficial",
                    vigencia="Não confirmada automaticamente",
                    vigencia_confirmada=False,
                    evidencia="Cadastro geral em concessionarias_rules.py (sem módulo normativo dedicado).",
                )
            ],
            fontes=[u for u in [portal_url] if u] or ["backend/app/services/concessionarias_rules.py"],
            status_modulo="generico",
            promessa_honesta=(
                f"{utility_key} ainda não possui módulo normativo dedicado. Os documentos gerados são minutas de estudo "
                "baseadas na ABNT NBR 16690 e REN ANEEL 1.000/2021; substitua pelos formulários oficiais da distribuidora."
            ),
        ),
        escopo=EscopoDeclarado(
            resumo_suportado="Estudo preliminar BT até 75 kW sem validação normativa dedicada desta distribuidora.",
            ligacoes_suportadas=["Monofásico", "Bifásico", "Trifásico"],
            tensoes_suportadas={short: ["127/220", "220/380"]},
            potencia_min_kw=0.0,
            potencia_max_kw=75.0,
            topologias_suportadas=["estudo_bt_generico"],
            fora_de_escopo=[
                ForaDeEscopoItem(
                    codigo="modulo_dedicado_ausente",
                    descricao="Distribuidora sem módulo normativo auditado; validação de protocolo depende do RT.",
                    acao_bloqueio="marcar_fora_do_escopo",
                    norma_ref=norm_code,
                ),
                ForaDeEscopoItem(
                    codigo="minigeracao_gt_75",
                    descricao="Potência acima de 75 kW (Minigeração / Grupo A).",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="Lei 14.300/2022 · REN ANEEL 1.000/2021",
                ),
            ],
        ),
        subetapas=[
            SubetapaDocumento(
                id="sub_formulario_estudo",
                ordem=1,
                codigo="4.1",
                titulo="Formulário de Solicitação de Acesso (estudo)",
                descricao="Dados da UC, modalidade de compensação e confirmação do padrão de entrada.",
                quando_se_aplica="Sempre aplicável.",
                aplicabilidade="sempre",
                campos_ids=["uc_number", "consumer_class", "subgroup", "remote_self_consumption"],
                documentos_ids=["formulario_acesso_estudo", "memorial_estudo"],
            ),
            SubetapaDocumento(
                id="sub_rateio_estudo",
                ordem=2,
                codigo="4.2",
                titulo="Lista de Rateio de Créditos (SCEE)",
                descricao="UCs beneficiárias e percentuais somando 100% quando houver autoconsumo remoto.",
                quando_se_aplica="Somente quando houver UCs beneficiárias ou autoconsumo remoto.",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                campos_ids=["credit_allocations"],
                documentos_ids=["rateio_estudo"],
            ),
            SubetapaDocumento(
                id="sub_documentos_complementares",
                ordem=3,
                codigo="4.3",
                titulo="Procuração e Certificados INMETRO",
                descricao="Procuração do titular (quando terceiro protocola) e certificados INMETRO dos equipamentos.",
                quando_se_aplica="Procuração apenas se solicitante ≠ titular; INMETRO sempre.",
                aplicabilidade="sempre",
                campos_ids=["applicant_is_holder"],
                documentos_ids=["procuracao_estudo", "datasheets_inmetro"],
                uploads_ids=["procuracao_assinada"],
            ),
        ],
        campos=[
            CampoManifesto(
                id="uc_number",
                canonico=True,
                editavel=False,
                rotulo="Número da Unidade Consumidora (UC)",
                tipo="text",
                origem="fatura",
                obrigatorio_quando="sempre",
                norma_ref="REN ANEEL 1.000/2021",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="consumer_class",
                canonico=True,
                editavel=False,
                rotulo="Classe de consumo",
                tipo="select",
                origem="fatura",
                obrigatorio_quando="sempre",
                norma_ref="REN ANEEL 1.000/2021",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="subgroup",
                canonico=True,
                editavel=False,
                rotulo="Subgrupo tarifário",
                tipo="select",
                origem="fatura",
                obrigatorio_quando="sempre",
                norma_ref="REN ANEEL 1.000/2021",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="remote_self_consumption",
                canonico=True,
                editavel=False,
                rotulo="Modalidade com UCs beneficiárias / autoconsumo remoto",
                tipo="boolean",
                origem="manual",
                norma_ref="Lei 14.300/2022",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="credit_allocations",
                canonico=True,
                editavel=False,
                rotulo="Rateio de créditos entre UCs beneficiárias",
                tipo="credit_allocations",
                origem="manual",
                obrigatorio_quando="tem_beneficiarias_ou_rateio",
                validacao_formato="percentual_0_100_soma_100",
                norma_ref="REN ANEEL 1.000/2021",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="applicant_is_holder",
                canonico=True,
                editavel=False,
                rotulo="O próprio titular assina e protocola a solicitação",
                tipo="boolean",
                origem="manual",
                norma_ref="REN ANEEL 1.000/2021",
                etapa_origem="documentos_concessionaria",
            ),
        ],
        documentos=[
            DocumentoManifesto(
                id="formulario_acesso_estudo",
                nome_oficial=f"Formulário de Solicitação de Acesso ({short})",
                anexo_correspondente="Formulário de Acesso",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia="Template oficial desta distribuidora não está versionado no repositório; gerado modelo de estudo.",
                adapter_gerador="access_form",
                nome_arquivo_saida="01_Formulario_Solicitacao_Acesso.pdf",
                assinatura_exigida="Titular ou procurador + RT (revisão obrigatória)",
                nao_substitui=["Formulário oficial do portal da distribuidora"],
                norma_ref=norm_code,
            ),
            DocumentoManifesto(
                id="memorial_estudo",
                nome_oficial="Memorial Descritivo Técnico e de Cálculo",
                anexo_correspondente="Memorial Descritivo",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia="Memorial genérico NBR 16690/5410 para revisão do RT; confirmar se a distribuidora exige modelo próprio.",
                adapter_gerador="memorial",
                nome_arquivo_saida="02_Memorial_Descritivo_Tecnico.pdf",
                assinatura_exigida="Responsável Técnico (CREA/CFT)",
                norma_ref=norm_code,
            ),
            DocumentoManifesto(
                id="rateio_estudo",
                nome_oficial="Lista de Rateio de Créditos (SCEE)",
                anexo_correspondente="Anexo de Compensação",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                status_template="generico_estudo",
                declaracao_ausencia="Incluído no formulário de estudo; conferir modelo próprio de rateio no portal da distribuidora.",
                adapter_gerador="access_form",
                nome_arquivo_saida="01_Formulario_Solicitacao_Acesso.pdf",
                assinatura_exigida="Titular da UC geradora",
                norma_ref="Lei 14.300/2022 · REN 1.000/2021",
            ),
            DocumentoManifesto(
                id="procuracao_estudo",
                nome_oficial="Procuração do Titular da UC",
                anexo_correspondente="Procuração",
                aplicabilidade="solicitante_diferente_titular",
                status_template="generico_estudo",
                declaracao_ausencia="Minuta particular de estudo; confirmar exigência de firma reconhecida ou assinatura gov.br/ICP-Brasil.",
                adapter_gerador="procuracao",
                nome_arquivo_saida="06_Procuracao_Cliente.pdf",
                assinatura_exigida="Titular da UC",
                norma_ref=norm_code,
            ),
            DocumentoManifesto(
                id="datasheets_inmetro",
                nome_oficial="Datasheets e Certificados INMETRO",
                anexo_correspondente="Certificação de Equipamentos",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia="Anexe os certificados oficiais emitidos pelo INMETRO na biblioteca de equipamentos.",
                adapter_gerador="datasheets",
                nome_arquivo_saida="05_Datasheets_e_Inmetro.pdf",
                assinatura_exigida="Não se aplica (documentos do fabricante/INMETRO)",
                norma_ref="Portaria INMETRO 140/2022 e 515/2023",
            ),
        ],
        validacoes=[
            ValidacaoManifesto(
                codigo="POWER_LIMIT",
                titulo="Potência de geração compatível com disjuntor geral",
                severidade="erro_grave",
                norma_ref="REN ANEEL 1.000/2021 · Lei 14.300/2022",
                etapa_destino="cliente_uc",
                campo_destino="entrance_breaker_a",
                descricao="A potência nominal do inversor não pode exceder a potência disponibilizada pelo disjuntor geral da UC.",
            ),
            ValidacaoManifesto(
                codigo="ELECTRICAL_NORMS",
                titulo="Tensão máxima CC (Voc) e quedas de tensão dentro do limite",
                severidade="erro_grave",
                norma_ref="ABNT NBR 16690 · ABNT NBR 5410",
                etapa_destino="equipamentos",
                descricao="Voc corrigida pela temperatura mínima e quedas de tensão CC/CA dentro dos limites normativos.",
            ),
        ],
        diagramas=RequisitosDiagrama(
            tipos_exigidos=["unifilar"],
            formato_folha_padrao=getattr(rule, "default_sheet", "A3"),
            versao_dxf="AC1024",
            regra_cor="padrao_cad",
            dsv_obrigatorio_bt_com_inversor=bool(getattr(rule, "requires_visible_ac_disconnect", False)),
            dsv_regra="Conferir na norma vigente da distribuidora se há exigência de DSV externo.",
            placa_advertencia=PlacaAdvertenciaSpec(
                dimensoes_mm="250 × 180 mm (referência genérica)",
                texto="CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA",
                material="Confirmar material e espessura na norma da distribuidora",
                quantidade_minima=1,
                fixacao="Junto ao padrão de entrada",
                norma_ref=norm_code,
                confirmada=False,
            ),
            renderer_adapter=None,
            regras_graficas=["Base Universal ABNT; confirmar carimbo e requisitos gráficos no portal da distribuidora."],
        ),
        protocolo=InstrucoesProtocolo(
            canal_portal=portal_name,
            portal_url=portal_url,
            ordem_upload=[
                "01_Formulario_Solicitacao_Acesso.pdf",
                "02_Memorial_Descritivo_Tecnico.pdf",
                "03_Diagrama_Unifilar.pdf",
                "04_ART_TRT_Emitida.pdf",
                "05_Datasheets_e_Inmetro.pdf",
                "06_Procuracao_Cliente.pdf",
                "07_Placa_Advertencia_Padrao.pdf",
            ],
            passos_externos_integrador=[
                "Baixar e conferir formulários oficiais atualizados diretamente no portal da distribuidora.",
                "Emitir e assinar a ART/TRT oficial no CREA/CFT antes do protocolo.",
                "Colher assinatura do titular (e procuração se terceiro) e protocolar no portal da distribuidora.",
            ],
            prazos_criticos=[
                f"Prazo regulatório de orçamento de conexão: {getattr(rule, 'budget_deadline_days', 15)} dias.",
                f"Prazo regulatório de vistoria: {getattr(rule, 'inspection_deadline_days', 7)} dias úteis.",
            ],
            procuracao_regra="Obrigatória quando o protocolo ou assinatura não for feito pelo titular da UC.",
            procuracao_exige_cartorio_ou_icp="Confirmar no portal da distribuidora (gov.br / ICP-Brasil ou firma reconhecida).",
        ),
    )
