"""Fontes públicas verificadas em 26/12/2026 UTC. Os hashes identificam as edições consultadas."""
from dataclasses import dataclass

VERSION = "neo-gd/1"
ELEKTRO = "NEO-ELEKTRO"
SOURCES = {
    "031": {
        "url": "https://www.neoenergia.com/documents/d/rn/dis-nor-031?download=true",
        "sha256": "2c6a55ee6737ec1ef2b43d45a28beafa75719e7614402584e430a55b35ab218c",
    },
    "030": {
        "url": "https://www.neoenergia.com/documents/d/bahia/dis-nor-030-rev07",
        "sha256": "45eaeea05addc18024c53088fc41c7a6b1f3580f96af9ae7f671d753c5e0cc3e",
    },
    "cartilha": {
        "url": "https://www.neoenergia.com/documents/d/sp/cartilha_mmgd_interativa_elektro_a4-pdf",
        "sha256": "947a8ab29b85592c6aa351ebb51fe4432ff677a2b6e5b7d03f6510ad72f5547b",
    },
    "motivos": {
        "url": "https://www.neoenergia.com/documents/d/sp/neoenergia_mmgd_02_reprovacao-projeto-nekt-pdf",
        "sha256": "23ddaf48c0a2bbab6713ecb8fc2e5b120b686211e7144140bb25c8ea0197287c",
    },
}


@dataclass(frozen=True)
class Distributor:
    name: str
    channel: str
    grids: tuple[str, ...]
    entry: str
    designer: str
    documents: str
    automatic: bool = False

    @property
    def portal(self):
        return f"https://gdneoenergia{self.channel}.neoenergia.com/"


PROFILES = {
    ELEKTRO: Distributor(
        "Elektro", "elektro", ("127/220", "220/380"), "Tabela 3 e nota 18. Exceção local 220/380.",
        "Confirmar perfil, cadastro do projetista e representação no Portal GD.",
        "Formulário, memorial, unifilar simplificado e lista do portal. Anexar também o completo.", True,
    ),
    "NEO-COELBA": Distributor(
        "Coelba", "coelba", ("127/220", "220/380"), "Tabela 1. Rede 127/220 M0–M1, B0, B2, T0–T5. Rede 220/380 M2–M3, T6–T12. Confirmar enquadramento local.",
        "Validar cadastro do projetista na Coelba.", "Conferir modelos e regras de envio da Bahia.",
    ),
    "NEO-CELPE": Distributor(
        "Pernambuco", "pernambuco", ("220/380",), "Tabela 2, M2–M3 e T6–T12. Confirmar caixa e categoria locais.",
        "Validar cadastro no portal de Pernambuco.", "Confirmar anexos atuais da antiga Celpe.",
    ),
    "NEO-COSERN": Distributor(
        "Cosern", "cosern", ("220/380",), "Tabela 2, M2–M3 e T6–T12. Confirmar ramal e categoria no RN.",
        "Validar cadastro do projetista na Cosern.", "Confirmar modelos, assinaturas e canal do RN.",
    ),
    "NEO-BSB": Distributor(
        "Brasília", "brasilia", ("220/380",), "Tabela 2, M2–M3 e T6–T12. Verificar DIS-ETE-145 e caixa local.",
        "Confirmar habilitação do projetista no DF.",
        "Conferir edição da planilha, FSA Micro <=10, FSA Micro >10, FSA Mini, MD, DU, Dados, Modelos e config.",
    ),
}

# DIS-NOR-030 rev. 07, tabela 3. Carga em kW (M/B), demanda em kVA (T).
# As lacunas da própria tabela não autorizam a extrapolação de outra categoria.
CATEGORIES = {
    "127/220": {
        "M1": (5.1, 10, 63), "B0": (0, 11, 50), "B1": (11.1, 13, 63),
        "T0": (0, 19, 50), "T1": (19.1, 24, 63), "T2": (24.1, 38, 100),
        "T3": (38.1, 47, 125), "T4": (47.1, 57, 150), "T5": (57.1, 75, 200),
    },
    "220/380": {
        "M3": (10.1, 15, 63), "T6": (0, 21, 32), "T7": (21.2, 26, 40),
        "T8": (26.1, 33, 50), "T9": (33.1, 40, 63), "T10": (40.1, 52, 80),
        "T11": (52.1, 66, 100), "T12": (66.1, 75, 125),
    },
}

DEADLINES = [
    "Expectativas da cartilha Elektro, sujeitas à análise da distribuidora.",
    "Orçamento de conexão de microgeração em 15 dias sem obras ou 30 com obras.",
    "Vistoria e conexão BT em 5 dias úteis a partir do marco aplicável.",
    "Conferência em até 5 dias úteis. Solicitar nova vistoria até 120 dias após receber o relatório de reprovação. Confirmar prazo do relatório.",
]

STAGES = ("Coleta", "Pronto para portal", "Protocolado", "Conferência", "Orçamento",
          "Vistoria", "Medidor/conexão", "Devolutiva", "Correção", "Reenvio")

UPLOADS = {
    "neo_formulario": "Formulário oficial assinado",
    "neo_memorial": "Memorial oficial conferido e assinado",
    "neo_simplificado": "Unifilar simplificado oficial conferido e assinado",
    "neo_lista": "Lista oficial de compensação conferida",
    "neo_contrato": "Contrato social ou estatuto (PJ)",
    "neo_ficha_modulo": "Datasheet do módulo exato",
    "neo_ficha_inversor": "Datasheet do inversor exato",
    "neo_registro_modulo": "Consulta INMETRO do módulo exato",
    "neo_registro_inversor": "INMETRO ou certificado do inversor na tensão de conexão",
}

SPECIAL = (
    "MT ou minigeração", "Barramento comum", "Transformador particular ou subestação",
    "Condomínio ou múltiplas unidades", "Geração compartilhada", "Medição indireta",
    "Aumento de carga", "Troca de titularidade", "Tarifa branca com impacto",
    "Zero-grid ou SCRPI", "Bateria ou armazenamento", "Padrão rural ou especial",
)

# O rótulo descreve a conferência interna. Os dados cadastrais continuam na fonte única.
SURVEY = {
    "neo_escopo": ("Enquadramento da instalação", ("BT convencional", *SPECIAL)),
    "neo_categoria": ("Categoria real de entrada", tuple(k for table in CATEGORIES.values() for k in table)),
    "neo_demanda_kva": ("Demanda trifásica (kVA)", "number"),
    "neo_carga_cadastro": ("Carga cadastrada na distribuidora (kW)", "number"),
    "neo_bitola": ("Bitola do ramal em campo (mm²)", "number"),
    "neo_rede_excecao": ("Evidência da rede excepcional em São João da Boa Vista", "text"),
    "neo_fatura": ("Titular, documento, UC, classe e endereço coincidem com a fatura", "boolean"),
    "neo_email": ("E-mail conferido com o cadastro do solicitante", "boolean"),
    "neo_regularizacao": ("Referência da regularização de e-mail ou carga, se divergentes", "text"),
    "neo_padrao": ("Padrão, ramal e disjuntor iguais ao pedido, sem troca irregular", "boolean"),
    "neo_acesso": ("Acesso livre ao padrão e ao inversor", "boolean"),
    "neo_placa": ("Placa instalada e conferida", "boolean"),
}
TECHNICAL = {
    "neo_area_conferida": ("Área total do arranjo conferida com quantidade e dimensões dos módulos", "boolean"),
    "neo_layout": ("Layout do arranjo e localização do inversor", "textarea"),
    "neo_conexao": ("Ponto de conexão e seccionamento visível ou dispensa justificada", "textarea"),
    "neo_dps": ("Justificativa de DPS CC e CA", "textarea"),
    "neo_gpv": ("Justificativa dos fusíveis gPV ou da dispensa", "textarea"),
    "neo_terra": ("Aterramento, aterramento do neutro e inspeção", "textarea"),
    "neo_reconexao_s": ("Tempo de reconexão (s)", "number"),
    "neo_anti_s": ("Tempo de anti-ilhamento (s)", "number"),
    "neo_ordem": ("Evidência escrita da ordem medidor → disjuntor geral (referência e data)", "text"),
    "neo_desequilibrio": ("Evidência e decisão do RT para desequilíbrio entre fases", "text"),
    "neo_criterio_certificado": ("Acima de 10 kW, fonte e decisão do RT sobre certificado do inversor", "text"),
    "neo_fim": ("Data prevista de conclusão (DD/MM/AAAA)", "text"),
}
REVIEW = {
    "neo_versao": ("Versão ou data dos modelos conferidos no portal", "text"),
    "neo_projetista": ("Cadastro do projetista e poderes de representação verificados", "boolean"),
    "neo_art_kw": ("Potência declarada na ART/TRT (kW)", "number"),
    "neo_quitacao": ("Conferi a ART/TRT de projeto e execução e os requisitos de assinatura e quitação aplicáveis no portal", "boolean"),
    "neo_conferencia": ("Conferi modelos exatos, tensão, registro ativo ou certificado aplicável, campos, anexos e assinaturas", "boolean"),
    "neo_diagrama": ("Conferi o unifilar completo e a evidência escrita da ordem medidor → disjuntor", "boolean"),
    "neo_reanexo": ("Conferi os modelos e reanexei os arquivos nos campos corretos do portal", "boolean"),
    "neo_parecer": ("Referência da conferência, condições locais e exigências do portal", "textarea"),
}
TRACKING = {
    "neo_etapa": ("Situação do pedido", STAGES),
    "neo_protocolo": ("Número do protocolo", "text"),
    "neo_devolutiva": ("Texto real da devolutiva, somente se recebida", "textarea"),
    "neo_correcao": ("Correção efetuada e referência do reenvio", "textarea"),
}

BRASILIA_MAP = {
    "sha256": "cfbe898c6671569e679a9b5f518ee271f7ca8fb7a5934b891a21c40d1bd7fe8a",
    "uso": "Histórico, sem execução ou importação da lista de inversores",
    "abas": ["FSA Micro <=10", "FSA Micro >10", "FSA Mini", "MD", "DU", "Dados", "Modelos", "config"],
}


def configure(manifest, code):
    from ..manifest import CampoManifesto, CampoOpcao, SubetapaDocumento

    profile = PROFILES[code]
    identity = manifest.identidade
    identity.distribuidoras = {name: value for name, value in identity.distribuidoras.items() if value == code}
    for norm in identity.normas:
        ref = SOURCES[norm.codigo[-3:]]
        norm.evidencia = f"{ref['url']} · SHA-256 {ref['sha256']}"
    identity.grupo = f"Neoenergia {profile.name}"
    identity.fontes = [f"{name} · {d['url']} · SHA-256 {d['sha256']}" for name, d in SOURCES.items()
                       if name in ("030", "031") or profile.automatic]
    identity.fontes.append(profile.portal)
    portal = manifest.protocolo
    portal.portal_url = profile.portal
    portal.canal_portal = f"Portal GD {profile.name}"
    portal.prazos_criticos = DEADLINES if profile.automatic else ["Confirmar prazos no portal local."]
    portal.passos_externos_integrador = [profile.designer, profile.documents]
    portal.ordem_upload = [profile.designer, profile.documents, "Conferir, assinar e reanexar sem alterar nomes oficiais."]
    manifest.escopo.resumo_suportado = profile.entry
    manifest.escopo.tensoes_suportadas = {code: list(profile.grids)}
    if not profile.automatic:
        identity.id = f"{identity.id}/{code.lower()}"
        identity.status_modulo = "estacionado"
        identity.promessa_honesta = f"Somente estudo em {profile.name}. {profile.entry} {profile.documents}"
        identity.divergencias_registradas = {"local": "Confirmar regras e documentos específicos."}
        manifest.escopo.ligacoes_suportadas = []
        portal.nomes_esperados = []
        portal.procuracao_regra = "Confirmar a representação no canal local."
        portal.procuracao_exige_cartorio_ou_icp = "Confirmação local pendente."
        manifest.validacoes = []
        manifest.escopo.fora_de_escopo = [item for item in manifest.escopo.fora_de_escopo if "elektro" not in item.codigo]
        manifest.diagramas.tipos_exigidos = []
        manifest.diagramas.tipos_condicionais = {}
        manifest.diagramas.regras_graficas = [profile.entry, profile.documents]
        manifest.documentos = []
        manifest.campos = []
        manifest.subetapas = [SubetapaDocumento(
            id="neo_estudo", ordem=1, codigo="4.1", titulo=f"{profile.name} · estudo",
            descricao=identity.promessa_honesta, quando_se_aplica="Aguardando validação local",
            observacoes_norma=[profile.portal, profile.designer, profile.documents],
        )]
        return manifest

    portal.nomes_esperados.extend(["08_Lista_Compensacao_Neoenergia.pdf", "09_Conferencia_Portal_e_Blocos.pdf"])
    manifest.escopo.ligacoes_suportadas = ["Monofásico", "Bifásico", "Trifásico"]
    manifest.escopo.resumo_suportado = "Elektro BT, até 75 kW, um inversor string. " + profile.entry
    manifest.subetapas[0].descricao = "Transcrever a fonte única. Confirmar no portal CNAE, tecnologia, kA e datum, caso solicitados."
    for field in manifest.campos:
        if field.id in ("neo_cnae", "neo_corrente_interrupcao_ka", "neo_tecnologia_conexao"):
            field.obrigatorio_quando = None
            field.dica = "Opcional. Confirmar no portal real."
            field.norma_ref = "Campo de apoio sem obrigatoriedade confirmada"
    for idx, (key, title, detail, items, uploads) in enumerate([
        ("campo", "Fatura e padrão real", "Conferir em campo. Demanda somente para trifásico.", SURVEY, []),
        ("protecao", "Arranjo e proteções", "Registrar evidências e decisões técnicas.", TECHNICAL, []),
        ("oficiais", "Modelos oficiais e conferência interna",
         "Baixe no portal, confira, obtenha as assinaturas aplicáveis e reanexe nos campos correspondentes. Preserve os nomes. "
         "O simplificado não substitui o unifilar completo do projetista. Envie o contrato social somente para PJ.",
         REVIEW, list(UPLOADS)),
        ("andamento", "Acompanhamento", "Registre eventos reais. " + " ".join(DEADLINES), TRACKING, []),
    ], start=4):
        manifest.subetapas.append(SubetapaDocumento(
            id=f"neo_{key}", ordem=idx, codigo=f"4.{idx}", titulo=title, descricao=detail,
            quando_se_aplica="Elektro BT", campos_ids=list(items), uploads_ids=uploads,
            observacoes_norma=[profile.portal],
        ))
        for name, (label, kind) in items.items():
            select = isinstance(kind, tuple)
            manifest.campos.append(CampoManifesto(
                id=name, rotulo=label, canonico=False, origem="manual", tipo="select" if select else kind,
                opcoes=[CampoOpcao(valor=v, rotulo=v) for v in kind] if select else [],
                norma_ref="Conferência de projeto · Elektro",
                obrigatorio_quando=None if items is TRACKING or name in OPTIONAL else "sempre",
            ))
    return manifest


OPTIONAL = {"neo_demanda_kva", "neo_rede_excecao", "neo_regularizacao", "neo_desequilibrio",
            "neo_criterio_certificado", "neo_email"}
