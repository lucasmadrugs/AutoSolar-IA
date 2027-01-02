"""Módulo declarativo Grupo Enel Brasil (foco Enel SP) — GRI-EDBR-CNC-GRI-0005 Rev. 05."""
from __future__ import annotations

FORCE_STUDY_ONLY = True
ID = "enel/gri-edbr-cnc-gri-0005-v05"
CODES = {
    "Enel SP": "ENEL-SP",
    "Enel RJ": "ENEL-RJ",
    "Enel CE": "ENEL-CE",
}
BY_SLUG = {
    "enel-sp": "ENEL-SP",
    "enel-rj": "ENEL-RJ",
    "enel-ce": "ENEL-CE",
}
ENTRY_REFERENCE = "GRI-EDBR-CNC-GRI-0005 Rev. 05"
ICP = "Assinatura digital ICP-Brasil ou gov.br exigida pelo Portal GD Enel."
PROXY = (
    "Procuração do titular exigida quando solicitante ≠ titular (Portal GD Enel): "
    "assinatura digital gov.br / ICP-Brasil ou documento assinado com RG/CPF (PJ exige Contrato Social atualizado)."
)
PLATE = "Etiqueta interna sem perfurar caixa (preferencial) ou placa 25 × 18 cm (Figura 3, §7.7.1 pp. 39–40)."
NORMS = (
    "Enel Grids Brasil GRI-EDBR-CNC-GRI-0005 Rev. 05 (30/07/2024 — Conexão MMGD SP/RJ/CE)",
    "Padrão BT local CNC-OMBR-MAT-24-1569-EDBR (pendente confirmação no acervo)",
)
DELIVERABLES = {
    "anexo_a": "folha de conferência (template oficial editável v05 ausente; formulário A.2 do acervo é revisão anterior)",
    "diagrama_blocos": "exigido em conjunto com o Diagrama Unifilar (GRI-EDBR-CNC-GRI-0005)",
    "prancha_unifilar": "conforme_texto_norma (Anexo B, Desenho 01 Forma 1 com inversor · carimbo AutoSolar)",
    "procuracao": "condicional — solicitante ≠ titular (PJ exige Contrato Social atualizado)",
}
TABLES = {
    "ENEL-SP": {"redes": ["127/220"]},
    "ENEL-RJ": {"redes": ["127/220"]},
    "ENEL-CE": {"redes": ["220/380"]},
}
MANIFEST = {
    "id": ID,
    "normas": list(NORMS),
    "siglas": CODES,
    "fontes": [
        "specs/unifilar/enel-sp.json (SHA-256 aa2bbd9d...742b9)",
        "docs/auditoria_unifilar/08_lote_3.md",
    ],
}

STRICT_STUDY_BLOCKING = False
INCLUDES_EXCEL_MEMORIAL = False
INCLUDES_SEPARATE_COMPENSATION_PDF = False
FORCES_ICP_ART = False
REQUIRES_MANUAL_COORDS_IN_ART = False
SHOW_STUDY_BANNER = False


def available_grids(code: str) -> list[str]:
    # Retorna ambas as redes padrão para que bt_entry valide a rede contra o cenário da distribuidora
    return ["127/220", "220/380"]


def entry_voltage(code: str, grid: str | None, poles: int) -> int:
    if not grid:
        grid = "220/380" if code == "ENEL-CE" else "127/220"
    ln, ll = map(int, grid.split("/"))
    return ln if poles == 1 else ll


def notices(code: str) -> list[str]:
    expected = "220/380 V" if code == "ENEL-CE" else "127/220 V"
    return [
        f"GRI-EDBR-CNC-GRI-0005 Rev. 05 (Tab. 5 p. 19): rede conferida para {code} = {expected}. Exclui secundário reticulado e Zero Grid.",
        "GRI-EDBR-CNC-GRI-0005 §7.4.4.2 p. 29 / Desenho 01 Forma 1: DSV CA dispensado em BT com inversor (indicado apenas na forma sem inversor).",
        "Obrigatório apresentar Diagrama de Blocos junto ao Diagrama Unifilar.",
        "§7.7.1 pp. 39–40 (Figura 3): preferir etiqueta interna sem perfurar caixa; confirmar alternativa 25 × 18 cm antes da fabricação.",
        "Divergência registrada: código 'ET 0005' não foi evidenciado no repositório; norma auditada no acervo é GRI-EDBR-CNC-GRI-0005 Rev. 05.",
    ]


def review_entry(project, code: str, config: dict, poles: int, warnings: list[str], errors: list[str]) -> tuple[str, str]:
    return "", ""


def _expected_grid(code: str) -> str:
    return "220/380" if code == "ENEL-CE" else "127/220"


def scope_errors(project, code: str, data: dict) -> list[str]:
    errs: list[str] = []
    if float(project.inverter_power_kw or 0.0) > 75.0:
        errs.append("GRI-EDBR-CNC-GRI-0005 Rev. 05 · Potência acima de 75 kW (minigeração MT) fora do escopo BT.")
    grid = data.get("grid_voltage")
    expected = _expected_grid(code)
    if grid and grid != expected:
        errs.append(
            f"GRI-EDBR-CNC-GRI-0005 Rev. 05 Tab. 5 · Tensão {grid} V fora do cenário BT conferido para {code} ({expected} V)."
        )
    if data.get("zero_grid"):
        errs.append("GRI-EDBR-CNC-GRI-0005 Rev. 05 · Zero Grid / controle de exportação fora do escopo automático do Desenho 01 Forma 1.")
    if data.get("bess"):
        errs.append("GRI-EDBR-CNC-GRI-0005 Rev. 05 · Armazenamento (baterias/BESS) fora do escopo automático do Desenho 01 Forma 1.")
    return errs


def severe_errors(project, code: str, cfg: dict, entry, checks) -> list[str]:
    errs = list(scope_errors(project, code, cfg))
    raw_hom = project.homologation_config if isinstance(project.homologation_config, dict) else {}
    gf = raw_hom.get("guided_flow") if isinstance(raw_hom.get("guided_flow"), dict) else {}
    mod_fields = ((gf.get("module_fields") or {}).get(ID) or {}) if isinstance(gf, dict) else {}
    if mod_fields.get("enel_rede_reticulada") == "sim":
        errs.append(
            "GRI-EDBR-CNC-GRI-0005 Rev. 05 Tab. 5 · Rede secundária reticulada (subterrânea) exige consulta prévia específica junto à Enel."
        )
    if entry and entry.errors:
        errs.extend(f"{ENTRY_REFERENCE} · {item}" for item in entry.errors)
    severe_codes = {"POWER_LIMIT", "ELECTRICAL_NORMS", "MPPT_CURRENT", "CREDIT_ALLOCATION", "BT_ENTRY"}
    for item in checks:
        if item.status == "error" and (item.code in severe_codes or item.code.startswith("BOM_")):
            errs.append(f"{ENTRY_REFERENCE} · {item.title}. {item.detail}")
    return errs


def evaluate_findings(project, code: str, cfg: dict, site, extra_fields: dict, entry, checks) -> list[dict]:
    findings: list[dict] = []
    for err in scope_errors(project, code, cfg):
        findings.append({
            "codigo": "ENEL_ESCOPO",
            "titulo": "Fora do escopo declarado Enel (GRI-EDBR-CNC-GRI-0005 v05)",
            "o_que_falta": err,
            "por_que_exigido": "Cenário BT auditado: rede 127/220 V (SP/RJ) ou 220/380 V (CE), sem secundário reticulado, sem Zero Grid e sem bateria.",
            "norma_ref": "GRI-EDBR-CNC-GRI-0005 Rev. 05",
            "severidade": "erro_grave",
            "etapa_destino": "cliente_uc" if "Tensão" in err else "equipamentos",
            "subetapa_destino": None,
            "campo_destino": "grid_voltage" if "Tensão" in err else None,
        })

    if extra_fields.get("enel_rede_reticulada") == "sim":
        findings.append({
            "codigo": "ENEL_SECUNDARIO_RETICULADO",
            "titulo": "Rede secundária reticulada (subterrânea) fora do escopo automático",
            "o_que_falta": "UC em secundário reticulado exige consulta prévia específica junto à Enel SP.",
            "por_que_exigido": "specs/unifilar/enel-sp.json exclui explicitamente secundário reticulado do Desenho 01 Forma 1.",
            "norma_ref": "GRI-EDBR-CNC-GRI-0005 Rev. 05 Tab. 5",
            "severidade": "erro_grave",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "enel_anexo_a",
            "campo_destino": "enel_rede_reticulada",
        })

    findings.append({
        "codigo": "ENEL_DIAGRAMA_BLOCOS",
        "titulo": "Anexar Diagrama de Blocos junto ao Diagrama Unifilar",
        "o_que_falta": "Garanta que o Diagrama de Blocos de geração, carga e proteção acompanhe o Diagrama Unifilar no Portal GD Enel.",
        "por_que_exigido": "Exigência da GRI-EDBR-CNC-GRI-0005 e principal motivo de devolução no Portal GD Enel.",
        "norma_ref": "GRI-EDBR-CNC-GRI-0005 Rev. 05",
        "severidade": "pendencia",
        "etapa_destino": "diagramas",
        "subetapa_destino": None,
        "campo_destino": None,
    })

    findings.append({
        "codigo": "ENEL_ANEXO_A_TEMPLATE",
        "titulo": "Template oficial editável do Anexo A (v05) ausente no repositório",
        "o_que_falta": "Utilize a folha de conferência para preencher o Anexo A vigente dentro do Portal GD Enel (o Anexo A.2 catalogado é revisão antiga).",
        "por_que_exigido": "A plataforma declara explicitamente a ausência de modelo editável oficial vigente; ET 0005 não está evidenciada no repo.",
        "norma_ref": "GRI-EDBR-CNC-GRI-0005 Rev. 05",
        "severidade": "pendencia",
        "etapa_destino": "documentos_concessionaria",
        "subetapa_destino": "enel_anexo_a",
        "campo_destino": None,
    })
    return findings


def get_manifest():
    from .manifest import (
        CampoManifesto,
        CampoOpcao,
        DocumentoManifesto,
        EscopoDeclarado,
        ForaDeEscopoItem,
        IdentidadeManifesto,
        InstrucoesProtocolo,
        ManifestoModulo,
        NormaReferencia,
        PlacaAdvertenciaSpec,
        RequisitosDiagrama,
        SubetapaDocumento,
        ValidacaoManifesto,
    )

    return ManifestoModulo(
        identidade=IdentidadeManifesto(
            id=ID,
            grupo="Grupo Enel Brasil",
            distribuidoras=dict(CODES),
            normas=[
                NormaReferencia(
                    codigo="GRI-EDBR-CNC-GRI-0005",
                    titulo="Conexão de Micro e Minigeração Distribuída ao Sistema Elétrico Enel Grids Brasil",
                    revisao="Rev. 05",
                    vigencia="30/07/2024 (vigência externa pendente de revalidação web)",
                    vigencia_confirmada=False,
                    evidencia="specs/unifilar/enel-sp.json · SHA-256 aa2bbd9d...742b9",
                    divergencia="Referência 'ET 0005' citada externamente não está evidenciada no repositório; utilizada GRI-EDBR-CNC-GRI-0005 Rev. 05.",
                ),
            ],
            fontes=list(MANIFEST["fontes"]),
            status_modulo="ativo_sp",
            promessa_honesta=(
                "Módulo declarativo Enel SP/RJ/CE baseado em GRI-EDBR-CNC-GRI-0005 Rev. 05 (ET 0005 não evidenciada no repo). "
                "Template editável vigente do Anexo A não está no repositório; a plataforma gera folha de conferência rotulada, "
                "prancha A3 funcional sem DSV em BT com inversor (§7.4.4.2) e exige confirmação de padrão BT e etiqueta."
            ),
            divergencias_registradas={
                "et_0005": "ET 0005 não encontrada no repositório; adotada GRI-EDBR-CNC-GRI-0005 Rev. 05 auditada em 18/12/2026.",
                "dsv_bt": "Corrigido seed antigo que marcava exige_dsv_ca=True; §7.4.4.2 p. 29 indica DSV apenas na forma sem inversor.",
            },
        ),
        escopo=EscopoDeclarado(
            resumo_suportado="Microgeração BT com inversor até 75 kW, medição direta, rede 127/220 V (SP/RJ) ou 220/380 V (CE), sem reticulado/Zero Grid/BESS.",
            ligacoes_suportadas=["Bifásico", "Trifásico"],
            tensoes_suportadas={"ENEL-SP": ["127/220"], "ENEL-RJ": ["127/220"], "ENEL-CE": ["220/380"]},
            potencia_min_kw=0.0,
            potencia_max_kw=75.0,
            topologias_suportadas=["inversor_string_unico_bt_sem_bateria"],
            fora_de_escopo=[
                ForaDeEscopoItem(
                    codigo="rede_reticulada",
                    descricao="Secundário reticulado (subterrâneo) excluído do Desenho 01 Forma 1.",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05 Tab. 5",
                ),
                ForaDeEscopoItem(
                    codigo="zero_grid",
                    descricao="Zero Grid / controle de exportação fora do escopo automático.",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05",
                ),
                ForaDeEscopoItem(
                    codigo="bess",
                    descricao="Sistemas com armazenamento/bateria fora do Desenho 01 Forma 1.",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05 p. 44",
                ),
            ],
        ),
        subetapas=[
            SubetapaDocumento(
                id="enel_anexo_a",
                ordem=1,
                codigo="4.1",
                titulo="Anexo A — Formulário de Solicitação de Acesso (Enel)",
                descricao=(
                    "Reúne dados da UC, confirmação de rede radial (não reticulada) e enquadramento BT "
                    "para transcrição no Anexo A vigente do Portal GD Enel."
                ),
                quando_se_aplica="Sempre aplicável em projetos Enel SP/RJ/CE.",
                aplicabilidade="sempre",
                campos_ids=["uc_number", "enel_rede_reticulada", "enel_tipo_titular"],
                documentos_ids=["enel_anexo_a_doc"],
                observacoes_norma=[
                    "Nenhum alias genérico 'Enel' → 'Enel SP' é aceito: selecione explicitamente Enel SP, Enel RJ ou Enel CE.",
                ],
            ),
            SubetapaDocumento(
                id="enel_blocos_unifilar",
                ordem=2,
                codigo="4.2",
                titulo="Diagrama de Blocos e Unifilar (Desenho 01 Forma 1)",
                descricao=(
                    "Declara a exigência conjunta de Diagrama de Blocos + Unifilar BT com inversor (sem DSV CA em BT "
                    "conforme §7.4.4.2 p. 29) e confirmação do padrão BT local."
                ),
                quando_se_aplica="Sempre aplicável.",
                aplicabilidade="sempre",
                campos_ids=["enel_diagrama_blocos_confirmado", "enel_padrao_bt_confirmado"],
                documentos_ids=["enel_unifilar_blocos_doc"],
                observacoes_norma=[
                    "GRI-EDBR-CNC-GRI-0005 §7.4.4.2 p. 29: DSV CA somente na forma sem inversor (dispensado em microgeração FV com inversor).",
                ],
            ),
            SubetapaDocumento(
                id="enel_rateio",
                ordem=3,
                codigo="4.3",
                titulo="Rateio de Créditos / Beneficiárias",
                descricao="Lista de UCs beneficiárias para compensação no Portal GD Enel.",
                quando_se_aplica="Somente quando houver UCs beneficiárias / autoconsumo remoto.",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                campos_ids=["credit_allocations"],
                documentos_ids=["enel_rateio_doc"],
            ),
            SubetapaDocumento(
                id="enel_complementares",
                ordem=4,
                codigo="4.4",
                titulo="ART/TRT · Procuração · Identificação PF/PJ · INMETRO",
                descricao="ART/TRT, procuração quando terceiro e Contrato Social atualizado quando titular PJ.",
                quando_se_aplica="ART/TRT e INMETRO sempre; procuração quando solicitante ≠ titular.",
                aplicabilidade="sempre",
                campos_ids=["applicant_is_holder"],
                documentos_ids=["enel_procuracao_doc"],
                uploads_ids=["procuracao_assinada", "art_assinada", "identificacao_titular"],
                observacoes_norma=[PROXY],
            ),
        ],
        campos=[
            CampoManifesto(
                id="uc_number",
                canonico=True,
                rotulo="Número da Instalação / UC",
                tipo="text",
                origem="fatura",
                editavel=False,
                obrigatorio_quando="sempre",
                norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="enel_rede_reticulada",
                canonico=False,
                rotulo="A UC está em rede secundária reticulada (subterrânea)?",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="nao", rotulo="Não — rede BT aérea/radial"),
                    CampoOpcao(valor="sim", rotulo="Sim — secundário reticulado (fora do escopo automático)"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05 Tab. 5",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="enel_tipo_titular",
                canonico=False,
                rotulo="Natureza do titular (PF / PJ)",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="PF", rotulo="Pessoa Física (RG/CNH + CPF)"),
                    CampoOpcao(valor="PJ", rotulo="Pessoa Jurídica (exige Contrato Social atualizado)"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="Portal GD Enel",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="enel_diagrama_blocos_confirmado",
                canonico=False,
                rotulo="Diagrama de Blocos de geração, carga e proteção conferido para envio",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="enel_padrao_bt_confirmado",
                canonico=False,
                rotulo="Padrão BT local (CNC-OMBR-MAT-24-1569-EDBR) e etiqueta conferidos",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="GRI-EDBR-CNC-GRI-0005 §7.7.1",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="credit_allocations",
                canonico=True,
                rotulo="UCs beneficiárias / rateio",
                tipo="credit_allocations",
                origem="manual",
                editavel=False,
                obrigatorio_quando="tem_beneficiarias_ou_rateio",
                norma_ref="GRI-EDBR-CNC-GRI-0005",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="applicant_is_holder",
                canonico=True,
                rotulo="Solicitante é o titular da UC?",
                tipo="boolean",
                origem="manual",
                editavel=False,
                norma_ref="Portal GD Enel",
                etapa_origem="documentos_concessionaria",
            ),
        ],
        documentos=[
            DocumentoManifesto(
                id="enel_anexo_a_doc",
                nome_oficial="Anexo A — Formulário de Solicitação de Acesso (Enel)",
                anexo_correspondente="Anexo A",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia=(
                    "Template editável vigente do Anexo A (GRI-EDBR-CNC-GRI-0005 v05) não está no repositório "
                    "(apenas referência antiga Anexo A.2). Baixe a folha de conferência para preenchimento no Portal GD Enel."
                ),
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_Enel_Anexo_A.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Anexo A oficial vigente do Portal GD Enel"],
                norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05",
            ),
            DocumentoManifesto(
                id="enel_unifilar_blocos_doc",
                nome_oficial="Diagrama Unifilar (Desenho 01 Forma 1) + Diagrama de Blocos",
                anexo_correspondente="Anexo B · Desenho 01 Forma 1",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia="Prancha unifilar A3 funcional gerada; anexar Diagrama de Blocos complementar conforme exigência Enel.",
                adapter_gerador="unifilar_cad",
                nome_arquivo_saida="03_Diagrama_Unifilar.dxf + 03_Diagrama_Unifilar.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Diagrama de Blocos assinado pelo RT"],
                norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05 p. 44",
            ),
            DocumentoManifesto(
                id="enel_rateio_doc",
                nome_oficial="Termo de Rateio de Créditos (Enel)",
                anexo_correspondente="Rateio SCEE",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                status_template="generico_estudo",
                declaracao_ausencia="Baixar termo oficial de rateio dentro da área logada do Portal GD Enel.",
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_Enel_Rateio.pdf",
                assinatura_exigida="Titular da UC geradora ou procurador.",
                norma_ref="REN 1.000/2021 · Portal GD Enel",
            ),
            DocumentoManifesto(
                id="enel_procuracao_doc",
                nome_oficial="Procuração do Titular (Enel)",
                anexo_correspondente="Procuração",
                aplicabilidade="solicitante_diferente_titular",
                status_template="generico_estudo",
                declaracao_ausencia="Minuta particular de referência; para PJ anexar Contrato Social atualizado.",
                adapter_gerador="procuracao",
                nome_arquivo_saida="06_Procuracao_Cliente.pdf",
                assinatura_exigida="Titular da UC (gov.br / ICP-Brasil ou assinada com documento).",
                norma_ref="Portal GD Enel",
            ),
        ],
        validacoes=[
            ValidacaoManifesto(
                codigo="ENEL_REDE_INVALIDA",
                titulo="Tensão nominal incompatível com distribuidora Enel",
                severidade="erro_grave",
                norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05 Tab. 5",
                etapa_destino="cliente_uc",
                campo_destino="grid_voltage",
                descricao="Enel SP/RJ opera no cenário BT 127/220 V; Enel CE em 220/380 V.",
            ),
            ValidacaoManifesto(
                codigo="ENEL_RETICULADO_OU_ZERO_GRID",
                titulo="Secundário reticulado, Zero Grid ou BESS fora do escopo automático",
                severidade="erro_grave",
                norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05",
                etapa_destino="documentos_concessionaria",
                subetapa_destino="enel_anexo_a",
                campo_destino="enel_rede_reticulada",
                descricao="Cenários especiais exigem análise específica fora do Desenho 01 Forma 1.",
            ),
        ],
        diagramas=RequisitosDiagrama(
            tipos_exigidos=[
                "Diagrama Unifilar BT (Anexo B, Desenho 01 Forma 1 com inversor)",
                "Diagrama de Blocos (geração, carga e proteção)",
            ],
            formato_folha_padrao="A3",
            versao_dxf="AC1024",
            regra_cor="padrao_cad",
            dsv_obrigatorio_bt_com_inversor=False,
            dsv_regra="DSV CA exigido apenas na forma SEM inversor (§7.4.4.2 p. 29); dispensado para microgeração FV com inversor.",
            placa_advertencia=PlacaAdvertenciaSpec(
                dimensoes_mm="250 × 180 mm (alternativa Figura 3) ou etiqueta interna sem perfurar caixa",
                texto="CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA",
                material="Etiqueta interna preferencial sem perfurar caixa (confirmar alternativas pp. 39–40)",
                quantidade_minima=1,
                fixacao="Preferir etiqueta interna sem perfuração; conferir §7.7.1 pp. 39–40 antes de fabricar",
                proibicoes=["Perfurar caixa de medição metálica/policarbonato sem autorização"],
                exige_endereco=False,
                norma_ref="GRI-EDBR-CNC-GRI-0005 Rev. 05 §7.7.1 Figura 3 pp. 39–40",
                confirmada=False,
            ),
            renderer_adapter="engine.unifilar.overrides.enel.render",
            regras_graficas=[
                "Fluxo horizontal rede → geração (Desenho 01 Forma 1, p. 44).",
                "Medidor bidirecional antes do disjuntor geral; DPS na instalação interna.",
                "Diagrama de Blocos obrigatório junto ao Unifilar.",
            ],
        ),
        protocolo=InstrucoesProtocolo(
            canal_portal="Portal GD Enel (enel.com.br)",
            portal_url="https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html",
            ordem_upload=[
                "1. Anexo A preenchido no Portal GD Enel",
                "2. Diagrama Unifilar + Diagrama de Blocos (PDF)",
                "3. ART/TRT assinada + Certificados INMETRO",
                "4. Procuração + RG/CPF (ou Contrato Social PJ) quando solicitante ≠ titular",
                "5. Termo de Rateio (quando houver beneficiárias)",
            ],
            nomes_esperados=[
                "01_Formulario_Solicitacao_Acesso.pdf",
                "03_Diagrama_Unifilar.pdf",
                "04_ART_TRT_Emitida.pdf",
                "05_Datasheets_e_Inmetro.pdf",
            ],
            passos_externos_integrador=[
                "Acessar o Portal GD da distribuidora estadual específica (Enel SP, RJ ou CE).",
                "Preencher o Anexo A vigente com apoio da folha de conferência e anexar o Diagrama de Blocos.",
                "Conferir o padrão BT local (CNC-OMBR-MAT-24-1569-EDBR) e material da etiqueta (§7.7.1).",
            ],
            prazos_criticos=["Revalidar vigência da GRI-EDBR-CNC-GRI-0005 no portal estadual antes do protocolo."],
            procuracao_regra="Obrigatória quando solicitante ≠ titular; PJ exige Contrato Social atualizado.",
            procuracao_exige_cartorio_ou_icp=PROXY,
        ),
    )


def get_requirements_guide(code: str, utility_key: str):
    """Retorna o guia de exigências de campo exclusivo da distribuidora Enel informada."""
    from .enel_gd.requirements import build_requirements_guide

    return build_requirements_guide(code, utility_key)

