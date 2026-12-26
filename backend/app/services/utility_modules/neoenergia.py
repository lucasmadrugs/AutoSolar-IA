"""Módulo declarativo Grupo Neoenergia (foco Elektro) — DIS-NOR-031 Rev. 02 / DIS-NOR-030 Rev. 07."""
from __future__ import annotations

from .neo_gd import profiles
from .neo_gd.validation import extra_scope, exceptional_grid

ID = "neoenergia/dis-nor-031-rev02"
CODES = {
    "Neoenergia Elektro": "NEO-ELEKTRO",
    "Neoenergia Coelba": "NEO-COELBA",
    "Neoenergia Celpe": "NEO-CELPE",
    "Neoenergia Cosern": "NEO-COSERN",
    "Neoenergia Brasília": "NEO-BSB",
}
BY_SLUG = {
    "neoenergia-elektro": "NEO-ELEKTRO",
    "neoenergia-coelba": "NEO-COELBA",
    "neoenergia-celpe": "NEO-CELPE",
    "neoenergia-cosern": "NEO-COSERN",
    "neoenergia-brasilia": "NEO-BSB",
}
ENTRY_REFERENCE = "DIS-NOR-031 Rev. 02 / DIS-NOR-030 Rev. 07"
ICP = "Confirmar forma de assinatura no portal local. Conferir a ART/TRT emitida e quitada."
PROXY = (
    "Procuração exigida quando solicitante ≠ titular no Portal GD Neoenergia "
    "(conferir autenticação em cartório e representação)."
)
PLATE = "Placa 25 × 18 cm em PVC, aço inox ou alumínio (Figura 1, §7.11) + placa 10 × 5 cm se houver 2 medidores unidirecionais."
NORMS = (
    "Neoenergia DIS-NOR-031 Rev. 02 (16/05/2025 — Conexão MMGD BT)",
    "Neoenergia DIS-NOR-030 Rev. 07 (Fornecimento BT — Tab. 2 e Tab. 3)",
    "Neoenergia Cartilha MMGD (31 págs — conferência de projeto e Portal GD)",
)
DELIVERABLES = {
    "portal_gd_passo1": "folha de transcrição/conferência — modelos oficiais residem atrás do login do Portal GD Neoenergia",
    "prancha_unifilar": "conforme_texto_norma com conflito declarado de ordem DJ geral × medidor (Portal GD gera unifilar próprio)",
    "procuracao": "condicional — solicitante ≠ titular",
}
TABLES = {
    "NEO-ELEKTRO": {"redes": ["127/220"], "tabela_entrada": "Tabela 3 (p. 63 / Nota 18)"},
    "NEO-COELBA": {"redes": ["127/220"], "tabela_entrada": "Tabela 1"},
    "NEO-CELPE": {"redes": ["220/380"], "tabela_entrada": "Tabela 2"},
    "NEO-COSERN": {"redes": ["220/380"], "tabela_entrada": "Tabela 2"},
    "NEO-BSB": {"redes": ["220/380"], "tabela_entrada": "Tabela 2 + DIS-ETE-145"},
}
MANIFEST = {
    "id": ID,
    "normas": list(NORMS),
    "siglas": CODES,
    "fontes": [
        "specs/unifilar/neoenergia-elektro.json (SHA-256 2c6a55ee...ab218c)",
        "docs/auditoria_unifilar/01_padroes_4_grandes_concessionarias.md",
        "docs/auditoria_unifilar/07_neoenergia_b.md",
    ],
}

STRICT_STUDY_BLOCKING = False
INCLUDES_EXCEL_MEMORIAL = False
INCLUDES_SEPARATE_COMPENSATION_PDF = True
FORCES_ICP_ART = False
REQUIRES_MANUAL_COORDS_IN_ART = False
SHOW_STUDY_BANNER = False

MAX_PHASE_UNBALANCE_A = 63.0
TABELA_2_CODES = {"NEO-CELPE", "NEO-COSERN", "NEO-BSB"}


def available_grids(code: str) -> list[str]:
    # Retorna ambas as redes padrão para que bt_entry valide e gere erro explícito se divergir da Tabela 2 / Tabela 3
    return ["127/220", "220/380"]


def entry_voltage(code: str, grid: str | None, poles: int) -> int:
    if not grid:
        grid = "220/380" if code in TABELA_2_CODES else "127/220"
    ln, ll = map(int, grid.split("/"))
    return ln if poles == 1 else ll


def notices(code: str) -> list[str]:
    profile = profiles.PROFILES[code]
    if not profile.automatic:
        return ["Somente estudo. " + profile.entry, profile.portal, profile.designer, profile.documents]
    return [
        *profiles.DEADLINES,
        "PORTAL GD NEOENERGIA: modelos oficiais (Formulário, Memorial e Unifilar automático) ficam atrás do login do Portal GD; a plataforma gera folha de transcrição/conferência do Passo 1.",
        "CONFLITO NÃO RESOLVIDO: DIS-NOR-031 Rev. 02 §7.8.3 posiciona DJ geral antes do medidor, enquanto DIS-NOR-030 Rev. 07 §6.12.1.1 posiciona depois — confirmar por escrito com a distribuidora.",
        "DIS-NOR-031 Rev. 02 §7.7.1 p. 17: PROIBIDO inversor monofásico em sistema trifásico.",
        "DIS-NOR-031 Rev. 02 §7.6 pp. 16–17: desequilíbrio máximo entre fases = 63 A.",
        "DIS-NOR-031 Rev. 02 §7.8 pp. 18–23: anti-ilhamento ≤ 2 s, reconexão ≥ 180 s e injeção CC ≤ 0,5% em 1 s.",
    ]


def review_entry(project, code: str, config: dict, poles: int, warnings: list[str], errors: list[str]) -> tuple[str, str]:
    return "", ""


def _is_mono_inverter_in_trifasico(project, cfg: dict) -> bool:
    if project.connection_type != "Trifásico":
        return False
    inv_phase = str((project.sizing_details or {}).get("inverter_phase") or "").lower()
    inv_phases_cfg = str(cfg.get("inverter_phases") or "")
    return inv_phase.startswith("mono") or inv_phases_cfg in ("L1", "L2", "L3")


def _estimated_unbalance_a(project, cfg: dict) -> float:
    """Estima desequilíbrio entre fases quando inversor não é trifásico balanceado em UC trifásica/bifásica."""
    inv_phases_cfg = str(cfg.get("inverter_phases") or "")
    inv_phase = str((project.sizing_details or {}).get("inverter_phase") or "").lower()
    grid = str(cfg.get("grid_voltage") or ("220/380" if project.utility_company in ("Neoenergia Celpe", "Neoenergia Cosern", "Neoenergia Brasília") else "127/220"))
    v_fn, v_ff = (map(int, grid.split("/")) if "/" in grid else (127, 220))
    p_w = float(project.inverter_power_kw or 0.0) * 1000.0
    if project.connection_type == "Trifásico" and (inv_phases_cfg in ("L1-L2", "L1-L3", "L2-L3") or inv_phase.startswith("bif")):
        return round(p_w / max(float(v_ff), 1.0), 2)
    if project.connection_type == "Trifásico" and (inv_phases_cfg in ("L1", "L2", "L3") or inv_phase.startswith("mono")):
        return round(p_w / max(float(v_fn), 1.0), 2)
    return 0.0


def scope_errors(project, code: str, data: dict) -> list[str]:
    errs = extra_scope(project, code, data)
    if float(project.inverter_power_kw or 0.0) > 75.0:
        errs.append("DIS-NOR-031 Rev. 02 / DIS-NOR-033 Rev. 05 · Potência acima de 75 kW (MT) fora do escopo BT.")
    if _is_mono_inverter_in_trifasico(project, data):
        errs.append(
            "DIS-NOR-031 Rev. 02 §7.7.1 p. 17 · Inversor monofásico em ligação trifásica é PROIBIDO no Grupo Neoenergia."
        )
    unbal = _estimated_unbalance_a(project, data)
    if unbal > MAX_PHASE_UNBALANCE_A:
        errs.append(
            f"DIS-NOR-031 Rev. 02 §7.6 pp. 16–17 · Desequilíbrio entre fases estimado em {unbal:.1f} A excede o limite máximo de 63 A."
        )
    grid = data.get("grid_voltage")
    if grid:
        if code == "NEO-ELEKTRO" and grid != "127/220" and not exceptional_grid(project, grid):
            errs.append("DIS-NOR-030 Rev. 07 Tab. 3 / Nota 18 · Rede fora do estudo Elektro 220/127 V (documentar exceção local 380/220 V).")
        elif code in TABELA_2_CODES and grid != "220/380":
            errs.append(f"DIS-NOR-030 Rev. 07 Tab. 2 · Rede {grid} V incompatível com {code} (esperado 220/380 V).")
    if data.get("zero_grid") or data.get("bess"):
        errs.append("DIS-NOR-031 Rev. 02 §7.12 Fig. 6 · Controle de exportação (SCRPI / Zero Grid) e BESS exigem Anexo I específico.")
    return errs


def severe_cad_errors(project, code, config, layout):
    return scope_errors(project, code, config)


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
        is_mono_3f = "monofásico em ligação trifásica" in err.lower()
        is_unbal = "desequilíbrio" in err.lower()
        findings.append({
            "codigo": "NEO_MONO_EM_TRIFASICO" if is_mono_3f else ("NEO_DESEQUILIBRIO_63A" if is_unbal else "NEO_ESCOPO"),
            "titulo": (
                "Proibido inversor monofásico em ligação trifásica (DIS-NOR-031 §7.7.1)"
                if is_mono_3f
                else ("Desequilíbrio entre fases acima de 63 A (DIS-NOR-031 §7.6)" if is_unbal else "Fora do escopo declarado Neoenergia")
            ),
            "o_que_falta": err,
            "por_que_exigido": "Violação direta da DIS-NOR-031 Rev. 02 — bloqueia a exportação até readequação do inversor/ligação.",
            "norma_ref": "DIS-NOR-031 Rev. 02 §7.7.1 / §7.6",
            "severidade": "erro_grave",
            "etapa_destino": "cliente_uc" if "Rede" in err or "fases" in err else "equipamentos",
            "subetapa_destino": None,
            "campo_destino": "inverter_phases" if (is_mono_3f or is_unbal) else ("grid_voltage" if "Rede" in err else None),
        })

    if code != profiles.ELEKTRO:
        return findings
    if not str(extra_fields.get("neo_ordem") or "").strip() or extra_fields.get("neo_diagrama") is not True:
        findings.append({
            "codigo": "NEO_CONFLITO_ORDEM_DJ_MEDIDOR",
            "titulo": "Conflito normativo não resolvido: ordem Disjuntor Geral × Medidor",
            "o_que_falta": (
                "Confirme por escrito com a distribuidora se o disjuntor geral precede o medidor "
                "(DIS-NOR-031 Rev. 02 §7.8.3) ou fica após o medidor (DIS-NOR-030 Rev. 07 §6.12.1.1)."
            ),
            "por_que_exigido": "A plataforma não escolhe um lado em silêncio diante de conflito aberto entre as duas normas vigentes da Neoenergia.",
            "norma_ref": "DIS-NOR-031 Rev. 02 §7.8.3 vs DIS-NOR-030 Rev. 07 §6.12.1.1",
            "severidade": "pendencia",
            "etapa_destino": "diagramas",
            "subetapa_destino": None,
            "campo_destino": None,
        })

    if not extra_fields.get("neo_protecoes_78_conferidas"):
        findings.append({
            "codigo": "NEO_PROTECOES_78",
            "titulo": "Conferência de anti-ilhamento (≤ 2 s), reconexão (≥ 180 s) e injeção CC (≤ 0,5%)",
            "o_que_falta": "Confirme os parâmetros de interface do inversor na subetapa 4.3 (DIS-NOR-031 §7.8).",
            "por_que_exigido": "Requisitos de proteção obrigatórios para conexão BT no Grupo Neoenergia.",
            "norma_ref": "DIS-NOR-031 Rev. 02 §7.8 pp. 18–23",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "neoenergia_complementares",
            "campo_destino": "neo_protecoes_78_conferidas",
        })

    if extra_fields.get("neo_reanexo") is not True:
        findings.append({
            "codigo": "NEO_PORTAL_GD_EXTERNO",
            "titulo": "Modelos oficiais do Portal GD",
            "o_que_falta": "Baixe, confira, assine e reanexe os arquivos oficiais na etapa 4.6.",
            "por_que_exigido": "O unifilar simplificado é complementar ao completo do projetista.",
            "norma_ref": "Cartilha Elektro p. 8",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "neo_oficiais",
        })
    return findings


def manifest_for_code(code):
    return profiles.configure(_base_manifest(), code)


def get_manifest():
    return manifest_for_code(profiles.ELEKTRO)


def _base_manifest():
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
            grupo="Grupo Neoenergia (Elektro)",
            distribuidoras=dict(CODES),
            normas=[
                NormaReferencia(
                    codigo="DIS-NOR-031",
                    titulo="Conexão de Micro e Minigeração Distribuída em Baixa Tensão",
                    revisao="Rev. 02",
                    vigencia="Rev. 02 consultada no site da distribuidora",
                    vigencia_confirmada=False,
                    evidencia="specs/unifilar/neoenergia-elektro.json · SHA-256 2c6a55ee...ab218c",
                    divergencia="Conflito aberto: DIS-NOR-031 §7.8.3 (DJ antes do medidor) vs DIS-NOR-030 §6.12.1.1 (DJ depois).",
                ),
                NormaReferencia(
                    codigo="DIS-NOR-030",
                    titulo="Fornecimento de Energia Elétrica em Tensão Secundária de Distribuição",
                    revisao="Rev. 07",
                    vigencia="Rev. 07 consultada no site da distribuidora",
                    vigencia_confirmada=False,
                    evidencia="specs/unifilar/neoenergia-elektro.json · SHA-256 45eaeea0...0cc3e",
                ),
            ],
            fontes=list(MANIFEST["fontes"]),
            status_modulo="ativo_sp",
            promessa_honesta=(
                "Módulo declarativo Neoenergia / Elektro (DIS-NOR-031 Rev. 02). Os modelos oficiais ficam atrás "
                "do login no Portal GD: a plataforma organiza os campos do Passo 1 com saída pronta para transcrição/conferência, "
                "aplica bloqueios normativos (1F em 3F proibido, desequilíbrio ≤ 63 A) e declara explicitamente o conflito DJ × medidor."
            ),
            divergencias_registradas={
                "ordem_dj_medidor": "Conflito não resolvido entre DIS-NOR-031 §7.8.3 e DIS-NOR-030 §6.12.1.1 — confirmar com a Elektro.",
                "portal_gd_passos_2_3": "Passos 2 e 3 do Portal GD Neoenergia dependem de captura manual pelo dono (fora desta entrega).",
            },
        ),
        escopo=EscopoDeclarado(
            resumo_suportado="Microgeração BT até 75 kW, Elektro/Coelba 127/220 V (Tab. 3), Celpe/Cosern/Brasília 220/380 V (Tab. 2), sem 1F em 3F e sem SCRPI/BESS.",
            ligacoes_suportadas=["Bifásico", "Trifásico"],
            tensoes_suportadas={
                "NEO-ELEKTRO": ["127/220"],
                "NEO-COELBA": ["127/220"],
                "NEO-CELPE": ["220/380"],
                "NEO-COSERN": ["220/380"],
                "NEO-BSB": ["220/380"],
            },
            potencia_min_kw=0.0,
            potencia_max_kw=75.0,
            topologias_suportadas=["inversor_string_unico_bt_sem_1f_em_3f"],
            fora_de_escopo=[
                ForaDeEscopoItem(
                    codigo="inversor_mono_em_trifasico",
                    descricao="Inversor monofásico em ligação trifásica é PROIBIDO.",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="DIS-NOR-031 Rev. 02 §7.7.1 p. 17",
                ),
                ForaDeEscopoItem(
                    codigo="desequilibrio_gt_63a",
                    descricao="Desequilíbrio entre fases acima de 63 A.",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="DIS-NOR-031 Rev. 02 §7.6 pp. 16–17",
                ),
                ForaDeEscopoItem(
                    codigo="scrpi_bess",
                    descricao="Zero Grid / SCRPI com armazenamento (Fig. 6 + Anexo I).",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="DIS-NOR-031 Rev. 02 §7.12 Fig. 6",
                ),
                ForaDeEscopoItem(
                    codigo="rural_ou_excecao_380_elektro",
                    descricao="Categorias rurais ou exceção 380/220 V na Elektro (Tab. 4 / Nota 18).",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="DIS-NOR-030 Rev. 07 Nota 18 e Tab. 4",
                ),
            ],
        ),
        subetapas=[
            SubetapaDocumento(
                id="neoenergia_portal_gd_passo1",
                ordem=1,
                codigo="4.1",
                titulo="Portal GD Neoenergia — Campos do Passo 1 (Transcrição / Conferência)",
                descricao=(
                    "Os modelos oficiais ficam atrás do login no Portal GD Neoenergia. Preencha os campos do Passo 1 "
                    "(CNAE, coordenadas GMS SIRGAS2000, carga instalada, FP, ramal, corrente de interrupção, tecnologia e declarações) "
                    "para gerar a folha pronta de transcrição/conferência."
                ),
                quando_se_aplica="Sempre aplicável em projetos Neoenergia / Elektro.",
                aplicabilidade="sempre",
                campos_ids=[
                    "uc_number",
                    "coordenadas_gms_sirgas",
                    "neo_cnae",
                    "neo_carga_instalada_kw",
                    "neo_fator_potencia",
                    "neo_tipo_ramal",
                    "neo_corrente_interrupcao_ka",
                    "neo_tecnologia_conexao",
                    "neo_declaracoes_portal_gd",
                ],
                documentos_ids=["neoenergia_passo1_transcricao"],
                observacoes_norma=[
                    "A plataforma NÃO promete gerar anexo oficial do Portal GD (acesso restrito por login).",
                    "Coordenadas GMS SIRGAS 2000 vêm automaticamente da fonte única confirmada na Etapa 1.",
                ],
            ),
            SubetapaDocumento(
                id="neoenergia_compensacao",
                ordem=2,
                codigo="4.2",
                titulo="UCs de Compensação / Rateio (Portal GD)",
                descricao="Relação de UCs beneficiárias e percentuais de rateio para transcrição no Portal GD.",
                quando_se_aplica="Somente quando houver UCs beneficiárias / autoconsumo remoto.",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                campos_ids=["credit_allocations"],
                documentos_ids=["neoenergia_compensacao_doc"],
            ),
            SubetapaDocumento(
                id="neoenergia_complementares",
                ordem=3,
                codigo="4.3",
                titulo="ART/TRT · Procuração · Proteções §7.8 (Anti-ilhamento / Reconexão)",
                descricao="Conferência das proteções de interface §7.8, ART/TRT, certificados INMETRO e procuração condicional.",
                quando_se_aplica="ART/TRT e proteções sempre; procuração somente quando solicitante ≠ titular.",
                aplicabilidade="sempre",
                campos_ids=["applicant_is_holder", "neo_protecoes_78_conferidas"],
                documentos_ids=["neoenergia_unifilar_doc", "neoenergia_procuracao_doc"],
                uploads_ids=["procuracao_assinada", "art_assinada", "identificacao_titular"],
                observacoes_norma=[
                    "DIS-NOR-031 §7.8 pp. 18–23: anti-ilhamento ≤ 2 s, reconexão ≥ 180 s, injeção CC ≤ 0,5% em 1 s.",
                    PROXY,
                ],
            ),
        ],
        campos=[
            CampoManifesto(
                id="uc_number",
                canonico=True,
                rotulo="Código da Unidade Consumidora (UC)",
                tipo="text",
                origem="fatura",
                editavel=False,
                obrigatorio_quando="sempre",
                norma_ref="Portal GD Neoenergia · Passo 1",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="coordenadas_gms_sirgas",
                canonico=True,
                rotulo="Coordenadas GMS SIRGAS 2000 (fonte única)",
                tipo="coords",
                origem="fatura",
                editavel=False,
                obrigatorio_quando="sempre",
                norma_ref="Portal GD Neoenergia · Passo 1",
                etapa_origem="cliente_uc",
                dica="Convertido automaticamente do pino SIRGAS 2000 confirmado na Etapa 1.",
            ),
            CampoManifesto(
                id="neo_cnae",
                canonico=False,
                rotulo="CNAE da atividade, se solicitado",
                tipo="text",
                origem="manual",
                obrigatorio_quando="sempre",
                validacao_formato="cnae",
                norma_ref="Portal GD Neoenergia · Passo 1",
                etapa_origem="documentos_concessionaria",
                dica="Ex.: 4711-3/02 (comercial/industrial) ou 0000 (residencial).",
            ),
            CampoManifesto(
                id="neo_carga_instalada_kw",
                canonico=False,
                rotulo="Carga instalada declarada da UC (kW)",
                tipo="number",
                origem="manual",
                obrigatorio_quando="sempre",
                validacao_formato="numero_positivo",
                norma_ref="Portal GD Neoenergia · Passo 1 / DIS-NOR-030",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="neo_fator_potencia",
                canonico=False,
                rotulo="Fator de potência (FP)",
                tipo="text",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="Portal GD Neoenergia · Passo 1",
                etapa_origem="documentos_concessionaria",
                dica="Ex.: 0,92 (mínimo regulatório).",
            ),
            CampoManifesto(
                id="neo_tipo_ramal",
                canonico=False,
                rotulo="Tipo de ramal de entrada",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="aereo", rotulo="Ramal aéreo"),
                    CampoOpcao(valor="subterraneo", rotulo="Ramal subterrâneo"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="Portal GD Neoenergia · Passo 1 / DIS-NOR-030",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="neo_corrente_interrupcao_ka",
                canonico=False,
                rotulo="Corrente de interrupção nominal do disjuntor geral (kA)",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="3 kA", rotulo="3 kA"),
                    CampoOpcao(valor="4.5 kA", rotulo="4,5 kA"),
                    CampoOpcao(valor="6 kA", rotulo="6 kA"),
                    CampoOpcao(valor="10 kA", rotulo="10 kA"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="Portal GD Neoenergia · Passo 1",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="neo_tecnologia_conexao",
                canonico=False,
                rotulo="Tecnologia de conexão / fonte",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="fv_inversor_ongrid", rotulo="Solar Fotovoltaica — Inversor On-Grid"),
                    CampoOpcao(valor="fv_microinversor", rotulo="Solar Fotovoltaica — Microinversor (fora do escopo CAD automático)"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="Portal GD Neoenergia · Passo 1",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="neo_declaracoes_portal_gd",
                canonico=False,
                rotulo="Declarações do Passo 1 conferidas (ciência de veracidade, ausência de outra GD não informada e conformidade técnica)",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="Portal GD Neoenergia · Passo 1",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="credit_allocations",
                canonico=True,
                rotulo="UCs de compensação / rateio",
                tipo="credit_allocations",
                origem="manual",
                editavel=False,
                obrigatorio_quando="tem_beneficiarias_ou_rateio",
                norma_ref="Portal GD Neoenergia · Compensação",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="applicant_is_holder",
                canonico=True,
                rotulo="Solicitante é o próprio titular da UC?",
                tipo="boolean",
                origem="manual",
                editavel=False,
                norma_ref="Portal GD Neoenergia",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="neo_protecoes_78_conferidas",
                canonico=False,
                rotulo="Proteções §7.8 verificadas (anti-ilhamento ≤ 2 s, reconexão ≥ 180 s, injeção CC ≤ 0,5%)",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="DIS-NOR-031 Rev. 02 §7.8 pp. 18–23",
                etapa_origem="documentos_concessionaria",
            ),
        ],
        documentos=[
            DocumentoManifesto(
                id="neoenergia_passo1_transcricao",
                nome_oficial="Folha de Transcrição — Portal GD Neoenergia (Passo 1)",
                anexo_correspondente="Portal GD · Passo 1",
                aplicabilidade="sempre",
                status_template="portal_externo",
                declaracao_ausencia=(
                    "Os formulários oficiais e o gerador de unifilar residem atrás do login no Portal GD Neoenergia. "
                    "Esta saída é exclusivamente uma folha de conferência/transcrição dos campos do Passo 1 — não substitui o protocolo no portal."
                ),
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_Neoenergia_Portal_GD_Passo1.pdf",
                assinatura_exigida="Preenchimento autenticado no Portal GD + assinatura do RT/titular.",
                nao_substitui=["Formulários oficiais gerados no Portal GD Neoenergia", "Projeto MMGD (.xlsm) oficial"],
                norma_ref="DIS-NOR-031 Rev. 02 · Portal GD Neoenergia",
            ),
            DocumentoManifesto(
                id="neoenergia_compensacao_doc",
                nome_oficial="Conferência de UCs de Compensação (Portal GD)",
                anexo_correspondente="Compensação SCEE",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                status_template="portal_externo",
                declaracao_ausencia="Transcrever a relação de beneficiárias diretamente no Portal GD Neoenergia.",
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_Neoenergia_Compensacao.pdf",
                assinatura_exigida="Titular da UC geradora ou procurador.",
                norma_ref="Portal GD Neoenergia",
            ),
            DocumentoManifesto(
                id="neoenergia_unifilar_doc",
                nome_oficial="Diagrama Unifilar de Estudo (conflito DJ × Medidor declarado)",
                anexo_correspondente="DIS-NOR-031 · Estudo BT",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia=(
                    "O Portal GD Neoenergia gera unifilar próprio. A prancha de estudo destaca o conflito aberto "
                    "entre DIS-NOR-031 §7.8.3 e DIS-NOR-030 §6.12.1.1 sobre a ordem DJ geral × medidor."
                ),
                adapter_gerador="unifilar_cad",
                nome_arquivo_saida="03_Diagrama_Unifilar.dxf + 03_Diagrama_Unifilar.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Unifilar oficial do Portal GD quando exigido"],
                norma_ref="DIS-NOR-031 Rev. 02 / DIS-NOR-030 Rev. 07",
            ),
            DocumentoManifesto(
                id="neoenergia_procuracao_doc",
                nome_oficial="Procuração do Titular (Neoenergia)",
                anexo_correspondente="Procuração",
                aplicabilidade="solicitante_diferente_titular",
                status_template="generico_estudo",
                declaracao_ausencia="Minuta particular de referência; conferir exigência de firma reconhecida ou digital no Portal GD.",
                adapter_gerador="procuracao",
                nome_arquivo_saida="06_Procuracao_Cliente.pdf",
                assinatura_exigida="Titular da UC.",
                norma_ref="Portal GD Neoenergia",
            ),
        ],
        validacoes=[
            ValidacaoManifesto(
                codigo="NEO_PROIBE_MONO_EM_3F",
                titulo="Inversor monofásico em ligação trifásica é proibido",
                severidade="erro_grave",
                norma_ref="DIS-NOR-031 Rev. 02 §7.7.1 p. 17",
                etapa_destino="cliente_uc",
                campo_destino="inverter_phases",
                descricao="Proibidos inversores monofásicos em sistemas trifásicos no Grupo Neoenergia.",
            ),
            ValidacaoManifesto(
                codigo="NEO_DESEQUILIBRIO_MAX_63A",
                titulo="Desequilíbrio máximo entre fases (63 A)",
                severidade="erro_grave",
                norma_ref="DIS-NOR-031 Rev. 02 §7.6 pp. 16–17",
                etapa_destino="cliente_uc",
                campo_destino="inverter_phases",
                descricao="Obrigatório declarar fases de todos os inversores; desequilíbrio máximo permitido = 63 A.",
            ),
            ValidacaoManifesto(
                codigo="NEO_CONFLITO_DJ_MEDIDOR",
                titulo="Conflito aberto: ordem Disjuntor Geral × Medidor",
                severidade="pendencia",
                norma_ref="DIS-NOR-031 Rev. 02 §7.8.3 vs DIS-NOR-030 Rev. 07 §6.12.1.1",
                etapa_destino="diagramas",
                descricao="Conflito normativo não resolvido entre as duas normas — exige confirmação expressa com a distribuidora.",
            ),
        ],
        diagramas=RequisitosDiagrama(
            tipos_exigidos=["Diagrama Unifilar BT (estudo com conflito DJ × medidor sinalizado; Portal GD gera versão automática)"],
            formato_folha_padrao="A3",
            versao_dxf="AC1024",
            regra_cor="padrao_cad",
            dsv_obrigatorio_bt_com_inversor=False,
            dsv_regra="DSV dispensado em BT com inversor (DIS-NOR-031).",
            placa_advertencia=PlacaAdvertenciaSpec(
                dimensoes_mm="250 × 180 mm (25 × 18 cm · Figura 1) + 100 × 50 mm se 2 medidores unidirecionais",
                texto="CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA",
                material="PVC, aço inoxidável ou alumínio",
                quantidade_minima=1,
                fixacao="Instalar no ponto de conexão junto ao padrão de entrada (placa adicional 10 × 5 cm se 2 medidores)",
                proibicoes=[],
                exige_endereco=False,
                norma_ref="DIS-NOR-031 Rev. 02 §7.11 Figura 1 p. 27",
                confirmada=True,
            ),
            renderer_adapter="engine.unifilar.overrides.neoenergia.render",
            regras_graficas=[
                "Conflito aberto: DIS-NOR-031 §7.8.3 (DJ antes do medidor) vs DIS-NOR-030 §6.12.1.1 (DJ depois).",
                "DPS em caixa própria a jusante da medição e da proteção do alimentador (DIS-NOR-030 §6.12.16).",
                "Proibido inversor monofásico em ligação trifásica; desequilíbrio ≤ 63 A.",
            ],
        ),
        protocolo=InstrucoesProtocolo(
            canal_portal="Portal GD Neoenergia (área logada)",
            portal_url="https://www.neoenergia.com/",
            ordem_upload=[
                "1. Acessar o Portal GD Neoenergia com login do projetista/acessante",
                "2. Transcrever os campos do Passo 1 usando a folha de conferência (CNAE, GMS SIRGAS2000, carga, FP, ramal, kA, tecnologia, declarações)",
                "3. Conferir os Passos 2 e 3 no Portal GD (captura futura pelo integrador/dono)",
                "4. Anexar ART/TRT assinada, certificados INMETRO, procuração (se terceiro) e confirmar ordem DJ × medidor",
            ],
            nomes_esperados=[
                "Conferencia_Neoenergia_Portal_GD_Passo1.pdf",
                "03_Diagrama_Unifilar.pdf",
                "04_ART_TRT_Emitida.pdf",
                "05_Datasheets_e_Inmetro.pdf",
            ],
            passos_externos_integrador=[
                "Fazer login no Portal GD Neoenergia e transcrever os dados do Passo 1.",
                "Obter confirmação por escrito da Elektro sobre a ordem Disjuntor Geral × Medidor (§7.8.3 vs §6.12.1.1).",
                "Validar os ensaios/certificados de anti-ilhamento ≤ 2 s, reconexão ≥ 180 s e injeção CC ≤ 0,5%.",
            ],
            prazos_criticos=["Passos 2 e 3 do Portal GD Neoenergia são dependência manual externa do dono."],
            procuracao_regra="Obrigatória somente quando solicitante ≠ titular da UC.",
            procuracao_exige_cartorio_ou_icp=PROXY,
        ),
    )
