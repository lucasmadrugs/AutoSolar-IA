"""Módulo declarativo Grupo EDP Brasil (foco EDP SP) — PT.DT.PDN.00059 Versão 08."""
from __future__ import annotations

FORCE_STUDY_ONLY = True
ID = "edp/pt-dt-pdn-00059-v8"
CODES = {
    "EDP SP": "EDP-SP",
    "EDP ES": "EDP-ES",
}
BY_SLUG = {
    "edp-sp": "EDP-SP",
    "edp-es": "EDP-ES",
}
ENTRY_REFERENCE = "PT.DT.PDN.00059 Versão 08 (Abr/2026)"
ICP = "Assinatura digital ICP-Brasil ou gov.br exigida pelo Portal EDP Online."
PROXY = (
    "Procuração exigida quando solicitante ≠ titular (Portal EDP Online): "
    "firma reconhecida em cartório ou assinatura digital ICP-Brasil/gov.br + documento de identificação."
)
PLATE = (
    "3 placas 25 × 15 cm em PVC sem adesivo (Desenho 004, §5.8), com rua e número obrigatórios, "
    "na medição e nos postes de derivação e manobra mais próximo."
)
NORMS = (
    "EDP PT.DT.PDN.00059 Versão 08 (início vigência 14/04/2026 — Conexão Microgeração BT SP/ES)",
    "EDP PT.DT.PDN.00058 Versão 08 (16/08/2024 — referência de exclusão MT)",
)
DELIVERABLES = {
    "anexo_c001": "folha de conferência (template editável Anexo C-001 ausente no repositório; formulários na norma a partir p. 23)",
    "diagrama_blocos": "exigido conforme PT.DT.PDN.00059 Item 3.3",
    "prancha_unifilar": "conforme_texto_norma (Anexo B Desenho 002 p. 20 · carimbo AutoSolar)",
    "placas_3x": "3 placas 250 × 150 mm PVC sem adesivo com endereço (rua e número obrigatórios, §5.8)",
    "procuracao": "condicional — solicitante ≠ titular (firma reconhecida em cartório ou digital)",
}
TABLES = {
    "EDP-SP": {"redes": ["127/220"]},
    "EDP-ES": {"redes": ["220/380"]},
}
MANIFEST = {
    "id": ID,
    "normas": list(NORMS),
    "siglas": CODES,
    "fontes": [
        "specs/unifilar/edp-sp.json (SHA-256 9bd37810...2c816e)",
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
    return ["127/220", "220/380"]


def entry_voltage(code: str, grid: str | None, poles: int) -> int:
    if not grid:
        grid = "220/380" if code == "EDP-ES" else "127/220"
    ln, ll = map(int, grid.split("/"))
    return ln if poles == 1 else ll


def notices(code: str) -> list[str]:
    expected = "220/380 V" if code == "EDP-ES" else "127/220 V"
    return [
        f"PT.DT.PDN.00059 v8: rede conferida para {code} = {expected}; excluída a configuração em delta 120/240 V.",
        "PT.DT.PDN.00059 §5.5.3: conferir maior corrente entre carga e geração contra o disjuntor geral.",
        "PT.DT.PDN.00059 §5.8 / Desenho 004: 3 placas 25 × 15 cm em PVC sem adesivo com rua e número obrigatórios.",
        "Item 3.3: Diagrama de Blocos exigido junto ao Unifilar; anti-ilhamento em até 2 s (p. 12).",
    ]


def review_entry(project, code: str, config: dict, poles: int, warnings: list[str], errors: list[str]) -> tuple[str, str]:
    return "", ""


def _expected_grid(code: str) -> str:
    return "220/380" if code == "EDP-ES" else "127/220"


def scope_errors(project, code: str, data: dict) -> list[str]:
    errs: list[str] = []
    if float(project.inverter_power_kw or 0.0) > 75.0:
        errs.append("PT.DT.PDN.00059 v8 / PT.DT.PDN.00058 · Potência acima de 75 kW (MT) fora do escopo BT.")
    grid = data.get("grid_voltage")
    if grid == "120/240":
        errs.append("PT.DT.PDN.00059 v8 · Configuração em delta 120/240 V excluída do padrão BT da EDP SP.")
    elif grid and grid != _expected_grid(code):
        errs.append(
            f"PT.DT.PDN.00059 v8 · Tensão {grid} V fora do cenário BT conferido para {code} ({_expected_grid(code)} V)."
        )
    if data.get("zero_grid") or data.get("bess"):
        errs.append("PT.DT.PDN.00059 v8 · Zero Grid ou armazenamento (BESS) fora do escopo automático do Desenho 002.")
    return errs


def severe_errors(project, code: str, cfg: dict, entry, checks) -> list[str]:
    errs = list(scope_errors(project, code, cfg))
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
            "codigo": "EDP_ESCOPO",
            "titulo": "Fora do escopo declarado EDP (PT.DT.PDN.00059 v8)",
            "o_que_falta": err,
            "por_que_exigido": "Cenário BT auditado: 127/220 V (EDP SP) ou 220/380 V (EDP ES), excluindo delta 120/240 V e MT > 75 kW.",
            "norma_ref": "PT.DT.PDN.00059 v8",
            "severidade": "erro_grave",
            "etapa_destino": "cliente_uc" if "Tensão" in err or "delta" in err else "equipamentos",
            "subetapa_destino": None,
            "campo_destino": "grid_voltage" if "Tensão" in err or "delta" in err else None,
        })

    addr = (project.installation_address or "").strip()
    if not addr or not any(ch.isdigit() for ch in addr):
        findings.append({
            "codigo": "EDP_PLACA_ENDERECO_OBRIGATORIO",
            "titulo": "Endereço com rua e número obrigatório nas 3 placas EDP (§5.8)",
            "o_que_falta": "Informe rua e número completos no endereço da instalação (Etapa 1) para constar nas 3 placas de advertência.",
            "por_que_exigido": "PT.DT.PDN.00059 §5.8 e Desenho 004 exigem rua e número gravados nas 3 placas PVC (medição + postes derivação e manobra).",
            "norma_ref": "PT.DT.PDN.00059 v8 §5.8 / Desenho 004",
            "severidade": "pendencia",
            "etapa_destino": "cliente_uc",
            "subetapa_destino": None,
            "campo_destino": "installation_address",
        })

    findings.append({
        "codigo": "EDP_DIAGRAMA_BLOCOS",
        "titulo": "Anexar Diagrama de Blocos junto ao Unifilar (Item 3.3)",
        "o_que_falta": "Confirme e anexe o Diagrama de Blocos complementar no Portal EDP Online.",
        "por_que_exigido": "PT.DT.PDN.00059 v8 Item 3.3 exige Diagrama de Blocos acompanhando o Unifilar (Desenho 002).",
        "norma_ref": "PT.DT.PDN.00059 v8 Item 3.3",
        "severidade": "pendencia",
        "etapa_destino": "diagramas",
        "subetapa_destino": None,
        "campo_destino": None,
    })

    findings.append({
        "codigo": "EDP_ANEXO_C001_TEMPLATE",
        "titulo": "Template editável do Anexo C-001 ausente no repositório",
        "o_que_falta": "Use a folha de conferência gerada para preencher o formulário oficial no Portal EDP Online (formulários da PT.DT.PDN.00059 v8 a partir da p. 23).",
        "por_que_exigido": "O arquivo editável oficial Anexo C-001 não está versionado no repositório; nenhum formulário genérico substitui o oficial.",
        "norma_ref": "PT.DT.PDN.00059 v8 p. 23",
        "severidade": "pendencia",
        "etapa_destino": "documentos_concessionaria",
        "subetapa_destino": "edp_anexo_c001",
        "campo_destino": None,
    })
    return findings


def get_manifest():
    from .manifest import (
        CampoManifesto,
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
            grupo="Grupo EDP Brasil",
            distribuidoras=dict(CODES),
            normas=[
                NormaReferencia(
                    codigo="PT.DT.PDN.00059",
                    titulo="Conexão de Microgeração Distribuída em Baixa Tensão (EDP SP / EDP ES)",
                    revisao="Versão 08",
                    vigencia="Início 14/04/2026 (fim condicionado · vigência web pendente)",
                    vigencia_confirmada=False,
                    evidencia="specs/unifilar/edp-sp.json · SHA-256 9bd37810...2c816e",
                    divergencia="Arquivo editável 'Anexo C-001' não encontrado no repositório; formulários da norma auditada iniciam na p. 23.",
                ),
            ],
            fontes=list(MANIFEST["fontes"]),
            status_modulo="ativo_sp",
            promessa_honesta=(
                "Módulo declarativo EDP SP/ES baseado na PT.DT.PDN.00059 v8 (Abr/2026). "
                "Template editável do Anexo C-001 não está no repositório: a plataforma gera folha de conferência rotulada, "
                "prancha A3 funcional (Desenho 002) e 3 placas 25 × 15 cm com endereço obrigatório (§5.8)."
            ),
            divergencias_registradas={
                "anexo_c001": "Arquivo editável Anexo C-001 não está no repositório; norma auditada traz formulários a partir da p. 23.",
                "padrao_bt_individual": "Obter padrão BT individual da EDP SP (PT.DT.PDN.00028 trata de central geradora).",
            },
        ),
        escopo=EscopoDeclarado(
            resumo_suportado="Microgeração BT com inversor até 75 kW, rede 127/220 V (EDP SP) ou 220/380 V (EDP ES), sem delta 120/240 V.",
            ligacoes_suportadas=["Bifásico", "Trifásico"],
            tensoes_suportadas={"EDP-SP": ["127/220"], "EDP-ES": ["220/380"]},
            potencia_min_kw=0.0,
            potencia_max_kw=75.0,
            topologias_suportadas=["inversor_string_unico_bt_medicao_direta"],
            fora_de_escopo=[
                ForaDeEscopoItem(
                    codigo="delta_120_240",
                    descricao="Rede em delta 120/240 V excluída do padrão BT conferido da EDP SP.",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="PT.DT.PDN.00059 v8 · specs/unifilar/edp-sp.json",
                ),
                ForaDeEscopoItem(
                    codigo="minigeracao_mt",
                    descricao="Minigeração > 75 kW / Média Tensão (PT.DT.PDN.00058).",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="PT.DT.PDN.00058 v8",
                ),
            ],
        ),
        subetapas=[
            SubetapaDocumento(
                id="edp_anexo_c001",
                ordem=1,
                codigo="4.1",
                titulo="Anexo C-001 — Formulário de Solicitação de Acesso (EDP)",
                descricao="Dados da UC, carga/geração (§5.5.3) e endereço completo para transcrição no Portal EDP Online.",
                quando_se_aplica="Sempre aplicável em projetos EDP SP / EDP ES.",
                aplicabilidade="sempre",
                campos_ids=["uc_number", "edp_maior_corrente_conferida", "edp_anti_ilhamento_2s"],
                documentos_ids=["edp_anexo_c001_doc"],
                observacoes_norma=[
                    "Nenhum alias genérico 'EDP' → 'EDP SP' é aceito: selecione explicitamente EDP SP ou EDP ES.",
                ],
            ),
            SubetapaDocumento(
                id="edp_blocos_unifilar",
                ordem=2,
                codigo="4.2",
                titulo="Diagrama de Blocos, Unifilar (Desenho 002) e 3 Placas PVC",
                descricao="Unifilar vertical BT (Desenho 002 p. 20), Diagrama de Blocos (Item 3.3) e 3 placas 25 × 15 cm com rua e número.",
                quando_se_aplica="Sempre aplicável.",
                aplicabilidade="sempre",
                campos_ids=["edp_diagrama_blocos_confirmado", "edp_placas_endereco_confirmado"],
                documentos_ids=["edp_unifilar_blocos_doc"],
                observacoes_norma=[PLATE],
            ),
            SubetapaDocumento(
                id="edp_rateio",
                ordem=3,
                codigo="4.3",
                titulo="Rateio de Créditos / Beneficiárias",
                descricao="Lista de UCs beneficiárias para compensação na EDP.",
                quando_se_aplica="Somente quando houver UCs beneficiárias / autoconsumo remoto.",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                campos_ids=["credit_allocations"],
                documentos_ids=["edp_rateio_doc"],
            ),
            SubetapaDocumento(
                id="edp_complementares",
                ordem=4,
                codigo="4.4",
                titulo="ART/TRT · Procuração (Firma Reconhecida / Digital) · INMETRO",
                descricao="ART/TRT, procuração com firma reconhecida/ICP quando terceiro e certificados INMETRO.",
                quando_se_aplica="ART/TRT e INMETRO sempre; procuração somente quando solicitante ≠ titular.",
                aplicabilidade="sempre",
                campos_ids=["applicant_is_holder"],
                documentos_ids=["edp_procuracao_doc"],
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
                norma_ref="PT.DT.PDN.00059 v8",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="edp_maior_corrente_conferida",
                canonico=False,
                rotulo="Conferido padrão individual pela maior corrente entre carga e geração (§5.5.3)",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="PT.DT.PDN.00059 v8 §5.5.3",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="edp_anti_ilhamento_2s",
                canonico=False,
                rotulo="Interrupção automática / anti-ilhamento ≤ 2 s verificada no inversor (p. 12)",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="PT.DT.PDN.00059 v8 p. 12",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="edp_diagrama_blocos_confirmado",
                canonico=False,
                rotulo="Diagrama de Blocos (Item 3.3) preparado para anexo",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="PT.DT.PDN.00059 v8 Item 3.3",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="edp_placas_endereco_confirmado",
                canonico=False,
                rotulo="3 placas PVC 25 × 15 cm com rua e número confirmadas (§5.8)",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="PT.DT.PDN.00059 v8 §5.8 / Desenho 004",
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
                norma_ref="PT.DT.PDN.00059 v8",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="applicant_is_holder",
                canonico=True,
                rotulo="Solicitante é o titular da UC?",
                tipo="boolean",
                origem="manual",
                editavel=False,
                norma_ref="Portal EDP Online",
                etapa_origem="documentos_concessionaria",
            ),
        ],
        documentos=[
            DocumentoManifesto(
                id="edp_anexo_c001_doc",
                nome_oficial="Anexo C-001 — Formulário de Solicitação de Acesso (EDP)",
                anexo_correspondente="Anexo C-001 / Formulários p. 23",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia=(
                    "Template editável do Anexo C-001 não está versionado no repositório. "
                    "Baixe a folha de conferência rotulada para preenchimento no Portal EDP Online."
                ),
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_EDP_Anexo_C001.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Formulário oficial Anexo C-001 do Portal EDP Online"],
                norma_ref="PT.DT.PDN.00059 v8 p. 23",
            ),
            DocumentoManifesto(
                id="edp_unifilar_blocos_doc",
                nome_oficial="Diagrama Unifilar (Desenho 002) + Diagrama de Blocos (Item 3.3)",
                anexo_correspondente="Anexo B · Desenho 002",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia="Prancha unifilar A3 funcional gerada; anexar Diagrama de Blocos complementar (Item 3.3).",
                adapter_gerador="unifilar_cad",
                nome_arquivo_saida="03_Diagrama_Unifilar.dxf + 03_Diagrama_Unifilar.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Diagrama de Blocos assinado pelo RT"],
                norma_ref="PT.DT.PDN.00059 v8 p. 20 / Item 3.3",
            ),
            DocumentoManifesto(
                id="edp_rateio_doc",
                nome_oficial="Lista de Rateio de Créditos (EDP)",
                anexo_correspondente="Rateio SCEE",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                status_template="generico_estudo",
                declaracao_ausencia="Preencher tabela oficial de rateio no Portal EDP Online.",
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_EDP_Rateio.pdf",
                assinatura_exigida="Titular ou procurador.",
                norma_ref="REN 1.000/2021 · Portal EDP Online",
            ),
            DocumentoManifesto(
                id="edp_procuracao_doc",
                nome_oficial="Procuração com Firma Reconhecida / Digital (EDP)",
                anexo_correspondente="Procuração",
                aplicabilidade="solicitante_diferente_titular",
                status_template="generico_estudo",
                declaracao_ausencia="Minuta particular de referência; requer firma reconhecida em cartório ou assinatura digital ICP-Brasil/gov.br.",
                adapter_gerador="procuracao",
                nome_arquivo_saida="06_Procuracao_Cliente.pdf",
                assinatura_exigida="Titular da UC (firma reconhecida ou digital).",
                norma_ref="Portal EDP Online",
            ),
        ],
        validacoes=[
            ValidacaoManifesto(
                codigo="EDP_DELTA_PROIBIDO",
                titulo="Configuração em delta 120/240 V fora do escopo EDP SP",
                severidade="erro_grave",
                norma_ref="PT.DT.PDN.00059 v8",
                etapa_destino="cliente_uc",
                campo_destino="grid_voltage",
                descricao="EDP SP opera no cenário BT 127/220 V; delta 120/240 V é excluído.",
            ),
            ValidacaoManifesto(
                codigo="EDP_CORRENTE_MAIOR_DJ",
                titulo="Corrente por fase acima do disjuntor geral (§5.5.3)",
                severidade="erro_grave",
                norma_ref="PT.DT.PDN.00059 v8 §5.5.3",
                etapa_destino="cliente_uc",
                campo_destino="entrance_breaker_a",
                descricao="Conferir maior corrente entre carga e geração contra o disjuntor geral.",
            ),
        ],
        diagramas=RequisitosDiagrama(
            tipos_exigidos=[
                "Diagrama Unifilar BT (Anexo B, Desenho 002 p. 20)",
                "Diagrama de Blocos (Item 3.3)",
            ],
            formato_folha_padrao="A3",
            versao_dxf="AC1024",
            regra_cor="padrao_cad",
            dsv_obrigatorio_bt_com_inversor=False,
            dsv_regra="DSV CA dispensado em BT para sistemas com inversor (Desenho 002 p. 20).",
            placa_advertencia=PlacaAdvertenciaSpec(
                dimensoes_mm="250 × 150 mm (25 × 15 cm)",
                texto="CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA (+ rua e número obrigatórios)",
                material="PVC rígido sem adesivo",
                quantidade_minima=3,
                fixacao="3 placas: na medição, no poste de derivação e no poste de manobra mais próximo",
                proibicoes=["Adesivo comum", "Omitir rua e número da UC"],
                exige_endereco=True,
                norma_ref="PT.DT.PDN.00059 v8 §5.8 / Desenho 004",
                confirmada=True,
            ),
            renderer_adapter="engine.unifilar.overrides.light_edp.render",
            regras_graficas=[
                "Fluxo vertical rede → geração (Desenho 002, p. 20).",
                "Medidor bidirecional antes do disjuntor geral; proteção termomagnética próxima à central.",
                "3 placas 25 × 15 cm com endereço completo (rua e número).",
            ],
        ),
        protocolo=InstrucoesProtocolo(
            canal_portal="Portal EDP Online",
            portal_url="https://www.edp.com.br/normas-e-padroes-tecnicos/",
            ordem_upload=[
                "1. Anexo C-001 / Formulário preenchido no Portal EDP Online",
                "2. Diagrama Unifilar (Desenho 002) + Diagrama de Blocos (Item 3.3)",
                "3. ART/TRT assinada + Certificados INMETRO",
                "4. Procuração com firma reconhecida ou digital (quando solicitante ≠ titular)",
            ],
            nomes_esperados=[
                "01_Formulario_Solicitacao_Acesso.pdf",
                "03_Diagrama_Unifilar.pdf",
                "04_ART_TRT_Emitida.pdf",
                "05_Datasheets_e_Inmetro.pdf",
            ],
            passos_externos_integrador=[
                "Preencher o formulário oficial (Anexo C-001 / p. 23) diretamente no Portal EDP Online usando a folha de conferência.",
                "Anexar Diagrama de Blocos e providenciar as 3 placas 25 × 15 cm com endereço completo.",
                "Providenciar procuração com firma reconhecida ou assinatura digital quando terceiro.",
            ],
            prazos_criticos=["PT.DT.PDN.00059 v8 com início em 14/04/2026 e fim condicionado — confirmar revisão vigente no portal."],
            procuracao_regra="Obrigatória somente quando solicitante ≠ titular da UC.",
            procuracao_exige_cartorio_ou_icp=PROXY,
        ),
    )
