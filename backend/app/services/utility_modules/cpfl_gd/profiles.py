"""Perfis por distribuidora do Grupo CPFL Energia — Paulista/Piratininga/Santa Cruz vs RGE Sul (estudo)."""
from __future__ import annotations

from dataclasses import dataclass

from . import CPFL_ENQUADRAMENTO_OPTIONS, CPFL_UPLOADS, FILES, HASHES, PORTAL_MIRROR_PDF, RGE_CODE
from .categories import CATEGORIES


@dataclass(frozen=True)
class CpflDistributorProfile:
    code: str
    name: str
    uf_note: str
    grids: tuple[str, ...]
    default_grid: str
    grid_exceptions: str
    g2_email: str
    portal_url: str
    automatic: bool
    study_note: str = ""


PROFILES: dict[str, CpflDistributorProfile] = {
    "CPFL-P": CpflDistributorProfile(
        code="CPFL-P",
        name="CPFL Paulista",
        uf_note="SP",
        grids=("127/220", "220/380"),
        default_grid="127/220",
        grid_exceptions="220/380 V exclusivamente em Lins e Piratininga (GED 13 §6.3).",
        g2_email="comercialgd@cpfl.com.br",
        portal_url="https://servicosonline.cpfl.com.br/projetosparticulares/",
        automatic=True,
    ),
    "CPFL-PIR": CpflDistributorProfile(
        code="CPFL-PIR",
        name="CPFL Piratininga",
        uf_note="SP",
        grids=("127/220", "220/380"),
        default_grid="127/220",
        grid_exceptions="Confirmar classe de tensão secundária local na fatura (GED 13 §6.3).",
        g2_email="anexogpira@cpfl.com.br",
        portal_url="https://servicosonline.cpfl.com.br/projetosparticulares/",
        automatic=True,
    ),
    "CPFL-SC": CpflDistributorProfile(
        code="CPFL-SC",
        name="CPFL Santa Cruz",
        uf_note="SP/PR/MG",
        grids=("127/220", "220/380"),
        default_grid="127/220",
        grid_exceptions="Confirmar classe de tensão secundária local na fatura (GED 13 §6.3).",
        g2_email="anexogsanta@cpfl.com.br",
        portal_url="https://servicosonline.cpfl.com.br/projetosparticulares/",
        automatic=True,
    ),
    RGE_CODE: CpflDistributorProfile(
        code=RGE_CODE,
        name="RGE Sul",
        uf_note="RS",
        grids=("220/380", "127/220"),
        default_grid="220/380",
        grid_exceptions=(
            "Padrão RS é 220/380 V; exceção 127/220 V ou mista em Canoas, General Câmara, "
            "Nova Santa Rita e São Leopoldo (GED 13 §6.3 — confirmar com a RGE)."
        ),
        g2_email="microgeracaorge@cpfl.com.br",
        portal_url="https://servicosonline.cpfl.com.br/projetosparticulares/",
        automatic=False,
        study_note=(
            "RGE Sul em perfil de estudo isolado. Embora integre a GED 15303 v13.0, "
            "particularidades locais do RS (como GED 150217 e exceções municipais §6.3) "
            "não são copiadas das distribuidoras SP e o módulo não fica pronto neste PR."
        ),
    ),
}

G2_CURRENCY_WARNING = (
    "Anexo G.2 (GED15303_Anexo_G.2.docx): rodapé indica Versão 1.9 — 30/06/2023 "
    "(anterior à GED 15303 v13.0 de 22/12/2025). Embora ainda seja a última URL indexada "
    "em cpfl.com.br, confirme a versão vigente no portal antes de protocolar alteração posterior."
)


def is_sp_automatic(code: str | None) -> bool:
    prof = PROFILES.get(str(code or ""))
    return bool(prof and prof.automatic)


def is_rge_study(code: str | None) -> bool:
    return str(code or "") == RGE_CODE


def configure_manifest(manifest, code: str):
    """Especializa o manifesto para a distribuidora ativa (SP BT automático vs RGE Sul estudo)."""
    from ..manifest import (
        CampoManifesto,
        CampoOpcao,
        DocumentoManifesto,
        SubetapaDocumento,
        TemplateOficialMeta,
    )

    profile = PROFILES[code]
    manifest.identidade.distribuidoras = {
        k: v for k, v in manifest.identidade.distribuidoras.items() if v == code
    }
    manifest.escopo.tensoes_suportadas = {code: list(profile.grids)}
    manifest.protocolo.portal_url = profile.portal_url
    manifest.protocolo.canal_portal = f"Portal Projetos Particulares — {profile.name} (Serviço 60 BT)"

    if not profile.automatic:
        manifest.identidade.id = f"{manifest.identidade.id}/rge"
        manifest.identidade.grupo = "RGE Sul (Grupo CPFL Energia — Estudo)"
        manifest.identidade.status_modulo = "estacionado"
        manifest.identidade.promessa_honesta = profile.study_note
        manifest.identidade.divergencias_registradas = {
            "escopo_rs": "Particularidades locais do RS não verificadas neste recorte SP; RGE mantida em estudo."
        }
        manifest.escopo.resumo_suportado = (
            "Somente estudo (RS). Rede padrão 220/380 V; exceções municipais Canoas, General Câmara, "
            "Nova Santa Rita e São Leopoldo (GED 13 §6.3)."
        )
        manifest.escopo.fora_de_escopo = [
            *manifest.escopo.fora_de_escopo,
        ]
        manifest.documentos = [
            DocumentoManifesto(
                id="cpfl_rge_prancha_estudo",
                nome_oficial="Diagrama Unifilar de Estudo BT (RGE Sul)",
                anexo_correspondente="Anexo B.1 / B.3 (estudo)",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia=profile.study_note,
                adapter_gerador="unifilar_cad",
                nome_arquivo_saida="03_Diagrama_Unifilar.dxf + 03_Diagrama_Unifilar.pdf",
                assinatura_exigida="Responsável Técnico (conferir exigência local RGE).",
                norma_ref="ENER-15303-2025-RE-NOR v13.0 · GED 13 §6.3",
            )
        ]
        manifest.campos = [
            CampoManifesto(
                id="cpfl_categoria_ged13",
                canonico=False,
                rotulo="Categoria de atendimento (GED 13 — referência de estudo)",
                tipo="select",
                origem="manual",
                opcoes=[CampoOpcao(valor=c.code, rotulo=c.label) for c in CATEGORIES.values()],
                obrigatorio_quando=None,
                norma_ref="GED 13 v46.0 (tab. conf. v44.0) · Anexo H",
                etapa_origem="documentos_concessionaria",
            ),
        ]
        manifest.subetapas = [
            SubetapaDocumento(
                id="cpfl_anexo_e",
                ordem=1,
                codigo="Estudo",
                titulo="RGE Sul · perfil em estudo",
                descricao=profile.study_note,
                quando_se_aplica="RGE Sul (RS)",
                aplicabilidade="sempre",
                campos_ids=["cpfl_categoria_ged13"],
                documentos_ids=["cpfl_rge_prancha_estudo"],
                observacoes_norma=[profile.grid_exceptions, G2_CURRENCY_WARNING],
            )
        ]
        manifest.protocolo.prazos_criticos = [
            "Confirmar prazos e normas complementares locais da RGE Sul (GED 150217) antes do protocolo."
        ]
        manifest.protocolo.passos_externos_integrador = [
            "Confirmar município/tensão de exceção (§6.3) e requisitos locais no portal RGE antes de protocolar."
        ]
        return manifest

    # Distribuidoras SP (Paulista, Piratininga, Santa Cruz) — modelos oficiais versionados
    manifest.identidade.grupo = f"Grupo CPFL Energia · {profile.name}"
    manifest.documentos = [
        DocumentoManifesto(
            id="cpfl_anexo_e_doc",
            nome_oficial="Anexo E — Formulário Único de Solicitação de Orçamento de Conexão",
            anexo_correspondente="Anexo E (Res. ANEEL 3.354)",
            aplicabilidade="sempre",
            status_template="oficial_preenchido",
            template_oficial=TemplateOficialMeta(
                arquivo=FILES["anexo_e"],
                versao="Res. Homologatória ANEEL 3.354 (23/07/2024)",
                hash_sha256=HASHES["anexo_e"],
                origem="Fornecido pelo Lucas (28/12/2026) · conferido contra índice cpfl.com.br/mini-e-microgeracao",
            ),
            adapter_gerador="cpfl_anexo_e",
            nome_arquivo_saida=FILES["anexo_e"],
            preservar_nome_oficial=True,
            assinatura_exigida="Titular da UC ou procurador legal (assinatura digital com certificado de validade ou física idêntica ao documento).",
            substitui=["formulario_generico"],
            nao_substitui=["Conferência final no Portal Projetos Particulares (Serviço 60)"],
            norma_ref="ENER-15303-2025-RE-NOR v13.0 · Anexo E",
        ),
        DocumentoManifesto(
            id="cpfl_anexo_f_doc",
            nome_oficial="Anexo F — Dados para Registro MMGD (substitui o memorial genérico)",
            anexo_correspondente="Anexo F",
            aplicabilidade="sempre",
            status_template="oficial_preenchido",
            template_oficial=TemplateOficialMeta(
                arquivo=FILES["anexo_f"],
                versao="GED 15303 (modificado 07/01/2025)",
                hash_sha256=HASHES["anexo_f"],
                origem="https://www.cpfl.com.br/sites/cpfl/files/2025-01/Formul%C3%A1rio%20Anexo%20F%20-%20GED%2015303.xlsx",
            ),
            adapter_gerador="cpfl_anexo_f",
            nome_arquivo_saida=FILES["anexo_f"],
            preservar_nome_oficial=True,
            assinatura_exigida="Conferido pelo Responsável Técnico (sem macro).",
            substitui=["memorial_generico"],
            nao_substitui=["Conferência dos campos estruturados do Serviço 60"],
            norma_ref="ENER-15303-2025-RE-NOR v13.0 §6.8.3 (pp. 10–11) · Anexo F",
        ),
        DocumentoManifesto(
            id="cpfl_anexo_g1_doc",
            nome_oficial="Anexo G.1 — Cadastro de Beneficiárias SCEE (conexão inicial)",
            anexo_correspondente="Anexo G.1",
            aplicabilidade="tem_beneficiarias_ou_rateio",
            status_template="oficial_preenchido",
            template_oficial=TemplateOficialMeta(
                arquivo=FILES["anexo_g1"],
                versao="GED 15303 (modificado 22/03/2023)",
                hash_sha256=HASHES["anexo_g1"],
                origem="Fornecido pelo Lucas (28/12/2026) · conferido contra índice cpfl.com.br/mini-e-microgeracao",
            ),
            adapter_gerador="cpfl_anexo_g1",
            nome_arquivo_saida=FILES["anexo_g1"],
            preservar_nome_oficial=True,
            assinatura_exigida="Titular da UC geradora ou procurador legal.",
            norma_ref="ENER-15303-2025-RE-NOR v13.0 · Anexo G.1",
        ),
        DocumentoManifesto(
            id="cpfl_anexo_g2_doc",
            nome_oficial="Anexo G.2 — Alteração de Beneficiárias (pós-conexão)",
            anexo_correspondente="Anexo G.2 (v1.9 — alerta vigência)",
            aplicabilidade="tem_beneficiarias_ou_rateio",
            status_template="oficial_preenchido",
            template_oficial=TemplateOficialMeta(
                arquivo=FILES["anexo_g2"],
                versao="v1.9 (30/06/2023 — anterior à v13.0, confirmar no portal)",
                hash_sha256=HASHES["anexo_g2"],
                origem="https://www.cpfl.com.br/sites/cpfl/files/2023-07/GED15303_Anexo_G.2.docx",
            ),
            adapter_gerador="cpfl_anexo_g2",
            nome_arquivo_saida=FILES["anexo_g2"],
            preservar_nome_oficial=True,
            assinatura_exigida=f"Titular ou representante legal — enviar para {profile.g2_email} (somente alteração posterior).",
            norma_ref="ENER-15303-2025-RE-NOR v13.0 · Anexo G.2",
        ),
        DocumentoManifesto(
            id="cpfl_portal_mirror_doc",
            nome_oficial="Espelho Assistido — Portal Projetos Particulares (Serviço 60 BT)",
            anexo_correspondente="Espelho Serviço 60",
            aplicabilidade="sempre",
            status_template="generico_estudo",
            declaracao_ausencia=(
                "Não há prints autenticados do Serviço 60 neste despacho. O espelho contém somente campos "
                "comprovados pela GED 15303 v13.0, Anexos E/F/G.1 e guia público 'Site PP Modernizado - Serviço 60'."
            ),
            adapter_gerador="cpfl_portal_mirror",
            nome_arquivo_saida=PORTAL_MIRROR_PDF,
            assinatura_exigida="Uso interno para transcrição em nova aba pelo RT cadastrado.",
            norma_ref="Guia CPFL Serviço 60 / GED 15303 v13.0 §6.8.3",
        ),
        DocumentoManifesto(
            id="cpfl_prancha_b1",
            nome_oficial="Diagrama Unifilar Funcional BT (Anexo B.1 + Notas B.3)",
            anexo_correspondente="Anexo B.1 / B.3",
            aplicabilidade="sempre",
            status_template="generico_estudo",
            declaracao_ausencia="Adaptação funcional conforme texto da norma (carimbo AutoSolar); revisão visual final pelo RT.",
            adapter_gerador="unifilar_cad",
            nome_arquivo_saida="03_Diagrama_Unifilar.dxf + 03_Diagrama_Unifilar.pdf",
            assinatura_exigida="Responsável Técnico (CREA/CFT).",
            nao_substitui=["Prancha assinada pelo RT"],
            norma_ref="ENER-15303-2025-RE-NOR v13.0 · Anexo B.1/B.3",
        ),
        DocumentoManifesto(
            id="cpfl_procuracao_doc",
            nome_oficial="Procuração do Titular (Pública ou Particular)",
            anexo_correspondente="Procuração",
            aplicabilidade="solicitante_diferente_titular",
            status_template="generico_estudo",
            declaracao_ausencia=(
                "Minuta particular de referência. Cartilha Informativa GD CPFL (Out/2024 pp. 12 e 15): "
                "aceita Procuração Pública ou Particular; assinatura igual ao documento pessoal enviado "
                "ou digital acompanhada de certificado de validade (proibida assinatura recortada/colada)."
            ),
            adapter_gerador="procuracao",
            nome_arquivo_saida="06_Procuracao_Cliente.pdf",
            assinatura_exigida="Titular da UC (Pública ou Particular — assinatura idêntica ao doc. pessoal ou digital com certificado).",
            norma_ref="Cartilha GD CPFL Out/2024 pp. 12 e 15",
        ),
    ]
    manifest.campos = [
        CampoManifesto(
            id="uc_number", canonico=True, rotulo="Número da Instalação / UC", tipo="text",
            origem="fatura", editavel=False, obrigatorio_quando="sempre",
            norma_ref="GED 15303 Anexo E", etapa_origem="cliente_uc",
        ),
        CampoManifesto(
            id="consumer_class", canonico=True, rotulo="Classe de consumo", tipo="select",
            origem="fatura", editavel=False, obrigatorio_quando="sempre",
            norma_ref="GED 15303 Anexo E", etapa_origem="cliente_uc",
        ),
        CampoManifesto(
            id="cpfl_enquadramento", canonico=False, rotulo="Enquadramento da instalação (CPFL BT)",
            tipo="select", origem="manual",
            opcoes=[CampoOpcao(valor=val, rotulo=label) for val, label in CPFL_ENQUADRAMENTO_OPTIONS],
            obrigatorio_quando=None,
            norma_ref="GED 15303 v13.0 / GED 13 v46.0",
            etapa_origem="documentos_concessionaria",
            dica="Marque se o projeto fugir do escopo BT automático (1 inversor string, medição direta ≤ 75 kW).",
        ),
        CampoManifesto(
            id="cpfl_categoria_ged13", canonico=False, rotulo="Categoria de atendimento (GED 13 — A1 a C11)",
            tipo="select", origem="manual",
            opcoes=[CampoOpcao(valor=c.code, rotulo=c.label) for c in CATEGORIES.values()],
            obrigatorio_quando="sempre",
            norma_ref="GED 13 v46.0 (tab. conf. v44.0) · Anexo H",
            etapa_origem="documentos_concessionaria",
            dica="Define ramal, caixa, medição direta/indireta e teto da soma dos inversores no Anexo H.",
        ),
        CampoManifesto(
            id="cpfl_tipo_atendimento", canonico=False, rotulo="Tipo de atendimento do ramal (Anexo F 2.2)",
            tipo="select", origem="manual",
            opcoes=[CampoOpcao(valor="Aéreo", rotulo="Aéreo"), CampoOpcao(valor="Subterrâneo", rotulo="Subterrâneo")],
            obrigatorio_quando=None,
            norma_ref="GED 15303 Anexo F item 2.2",
            etapa_origem="documentos_concessionaria",
        ),
        CampoManifesto(
            id="cpfl_dispensa_inversao_fluxo", canonico=False,
            rotulo="Solicitar dispensa de análise de inversão de fluxo (Anexo E item 4.5.3 / Termo 6)",
            tipo="boolean", origem="manual", obrigatorio_quando=None,
            norma_ref="REN ANEEL 1.000/2021 art. 73-A III · Anexo E",
            etapa_origem="documentos_concessionaria",
            dica="Apenas autoconsumo local com potência instalada ≤ 7,5 kW. Opção irrevogável no protocolo.",
        ),
        CampoManifesto(
            id="cpfl_data_operacao", canonico=False,
            rotulo="Data pretendida para operação (DD/MM/AAAA — Anexo F 3.10)",
            tipo="text", origem="manual", obrigatorio_quando=None,
            validacao_formato="data_br",
            norma_ref="GED 15303 Anexo F item 3.10",
            etapa_origem="documentos_concessionaria",
        ),
        CampoManifesto(
            id="credit_allocations", canonico=True, rotulo="Lista de UCs beneficiárias (Rateio)",
            tipo="credit_allocations", origem="manual", editavel=False,
            obrigatorio_quando="tem_beneficiarias_ou_rateio",
            norma_ref="GED 15303 Anexo G.1", etapa_origem="documentos_concessionaria",
        ),
        CampoManifesto(
            id="cpfl_beneficiarias_mesma_concessao", canonico=False,
            rotulo="Confirmo que todas as UCs beneficiárias estão na mesma área de concessão",
            tipo="boolean", origem="manual", obrigatorio_quando="tem_beneficiarias_ou_rateio",
            norma_ref="GED 15303 Anexo G.1 instrução f",
            etapa_origem="documentos_concessionaria",
        ),
        CampoManifesto(
            id="applicant_is_holder", canonico=True, rotulo="Solicitante é o próprio titular da UC?",
            tipo="boolean", origem="manual", editavel=False,
            norma_ref="Cartilha GD CPFL Out/2024 pp. 12 e 15",
            etapa_origem="documentos_concessionaria",
        ),
        CampoManifesto(
            id="cpfl_afci_verificado", canonico=False,
            rotulo="Confirmo proteção AFCI (Portaria INMETRO 140/2022 e 515/2023) no modelo exato do inversor",
            tipo="boolean", origem="manual", obrigatorio_quando="sempre",
            norma_ref="Portaria INMETRO 140/2022 e 515/2023 · GED 15303",
            etapa_origem="documentos_concessionaria",
        ),
        CampoManifesto(
            id="cpfl_certificados_nbr_10kw", canonico=False,
            rotulo="Confirmo declarações/certificados NBR 16149:2013, 16150:2013 e IEC 62116:2012 (> 10 kW)",
            tipo="boolean", origem="manual", obrigatorio_quando="potencia_gt_10",
            norma_ref="Cartilha GD CPFL Out/2024 pp. 27–28",
            etapa_origem="documentos_concessionaria",
        ),
    ]
    from .native import native_fields
    e_fields, f_fields, g_fields = native_fields()
    manifest.campos.extend([*e_fields, *f_fields, *g_fields])
    manifest.subetapas = [
        SubetapaDocumento(
            id="cpfl_anexo_e",
            ordem=1,
            codigo="4.1",
            titulo="Anexo E — Solicitação de Orçamento de Conexão (oficial único)",
            descricao=(
                "Formulário único unificado (Resolução Homologatória ANEEL nº 3.354 de 23/07/2024), "
                "preenchido diretamente da fonte única sem alterar layout nem controles XML."
            ),
            quando_se_aplica="Sempre aplicável em projetos CPFL BT.",
            aplicabilidade="sempre",
            campos_ids=["uc_number", "consumer_class", "cpfl_enquadramento", "cpfl_dispensa_inversao_fluxo", *(c.id for c in e_fields)],
            documentos_ids=["cpfl_anexo_e_doc", "cpfl_portal_mirror_doc"],
            observacoes_norma=[
                "Formulário único substitui a divisão legada E.1/E.2/E.3.",
                "Item 4.5.3 / Termo 6 (dispensa inversão de fluxo) aplica-se apenas a autoconsumo local ≤ 7,5 kW.",
            ],
        ),
        SubetapaDocumento(
            id="cpfl_anexo_f",
            ordem=2,
            codigo="4.2",
            titulo="Anexo F — Dados Técnicos (substitui o memorial genérico)",
            descricao=(
                "Planilha oficial preenchida nas células de entrada preservando estilos, mesclagens e aba oculta. "
                "Preencha só o que falta. Confira os dados no arquivo exportado."
            ),
            quando_se_aplica="Sempre aplicável (substitui o memorial descritivo genérico).",
            aplicabilidade="sempre",
            campos_ids=["cpfl_categoria_ged13", "cpfl_tipo_atendimento", "cpfl_data_operacao", *(c.id for c in f_fields)],
            documentos_ids=["cpfl_anexo_f_doc"],
            observacoes_norma=[
                "GED 15303 v13.0 §6.8.3 (pp. 10–11): Anexo F substitui o memorial descritivo; no Serviço 60 é preenchido em tela.",
                "GED 13 §6.12.2: DPS Tipo II, In ≥ 5 kA, Imáx ≥ 12 kA, Up ≤ 1,5 kV (175 V ou 275 V em 127/220 V; 275 V em 220/380 V).",
                "Anexo H (pp. 56–57): validado automaticamente sobre a soma nominal dos inversores para a categoria selecionada.",
            ],
        ),
        SubetapaDocumento(
            id="cpfl_anexo_g",
            ordem=3,
            codigo="4.3",
            titulo="Anexo G.1 / G.2 — Beneficiárias SCEE (Rateio)",
            descricao=(
                "G.1 oficial preenchido apenas na conexão inicial com beneficiárias (soma 100%, máx. 2 casas, mesma concessão). "
                "G.2 apenas para alteração posterior via e-mail."
            ),
            quando_se_aplica="Somente quando houver UCs beneficiárias / autoconsumo remoto.",
            aplicabilidade="tem_beneficiarias_ou_rateio",
            campos_ids=["credit_allocations", "cpfl_beneficiarias_mesma_concessao", *(c.id for c in g_fields)],
            documentos_ids=["cpfl_anexo_g1_doc", "cpfl_anexo_g2_doc"],
            observacoes_norma=[
                "Sem beneficiárias, esta subetapa some da jornada e o dossiê registra Anexo G como não aplicável.",
                G2_CURRENCY_WARNING,
            ],
        ),
        SubetapaDocumento(
            id="cpfl_complementares",
            ordem=4,
            codigo="4.4",
            titulo="ART/TRT · Certidão CREA/CFT · PF/PJ · Procuração · AFCI / NBR",
            descricao="Conferência documental por PF/PJ, certidão do RT, procuração pública ou particular quando terceiro, AFCI/INMETRO e certificados > 10 kW.",
            quando_se_aplica="ART/TRT, Certidão RT, identificação e AFCI sempre; Contrato Social em PJ; Procuração se solicitante ≠ titular; NBR > 10 kW.",
            aplicabilidade="sempre",
            campos_ids=["applicant_is_holder", "cpfl_afci_verificado", "cpfl_certificados_nbr_10kw"],
            documentos_ids=["cpfl_prancha_b1", "cpfl_procuracao_doc"],
            uploads_ids=["identificacao_titular", "procuracao_assinada", "art_assinada", *CPFL_UPLOADS.keys()],
            observacoes_norma=[
                "GED 15303 v13.0 p. 10: anexar Certidão de Registro Profissional e Anotações (CREA/CFT) do RT.",
                "Cartilha GD CPFL Out/2024 pp. 12 e 15: Procuração Pública ou Particular; assinatura digital com certificado de validade.",
                profile.grid_exceptions,
            ],
        ),
    ]
    manifest.protocolo.ordem_upload = [
        "1. Abrir o Portal Projetos Particulares (Serviço 60 BT) com o login do RT cadastrado",
        "2. Preencher dados da UC e guia 'Dados complementares de geração' (equivalente ao Anexo F — dispensa upload duplicado)",
        "3. Anexar Anexo E oficial assinado (ou confirmar declarações no portal) e Diagrama Unifilar (.PDF/.DXF)",
        "4. Anexar ART/TRT assinada e quitada + Certidão CREA/CFT + Certificado INMETRO/AFCI (e NBR 16149/16150/62116 se > 10 kW)",
        "5. Se houver beneficiárias: anexar Anexo G.1 (conexão inicial) — nunca enviar G.1 vazio",
        "6. Identificação do titular (PF: RG/CNH; PJ: Contrato/Estatuto + doc. rep.) e Procuração Pública/Particular quando terceiro",
    ]
    manifest.protocolo.nomes_esperados = [
        FILES["anexo_e"],
        FILES["anexo_f"],
        "03_Diagrama_Unifilar.pdf",
        "03_Diagrama_Unifilar.dxf",
        "04_ART_TRT_Emitida.pdf",
        "05_Datasheets_e_Inmetro.pdf",
        PORTAL_MIRROR_PDF,
    ]
    return manifest
