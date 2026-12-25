"""Módulo declarativo Grupo CPFL Energia — ENER-15303-2025-RE-NOR v13.0 / GED 13 v44.0 / GED 15578."""
from __future__ import annotations

ID = "cpfl/ged-15303-v13"
CODES = {
    "CPFL Paulista": "CPFL-P",
    "CPFL Piratininga": "CPFL-PIR",
    "CPFL Santa Cruz": "CPFL-SC",
    "RGE Sul": "RGE",
}
BY_SLUG = {
    "cpfl-paulista": "CPFL-P",
    "cpfl-piratininga": "CPFL-PIR",
    "cpfl-santa-cruz": "CPFL-SC",
    "rge-sul": "RGE",
}
ENTRY_REFERENCE = "ENER-15303-2025-RE-NOR v13.0 / DIST-13-2025-RE-NOR (GED 13 v44.0)"
ICP = "Assinatura digital ICP-Brasil ou gov.br exigida pelo Portal Projetos Particulares CPFL."
PROXY = (
    "Procuração exigida quando solicitante ≠ titular (GED 15303 pp. 20–22): "
    "firma reconhecida em cartório ou assinatura digital ICP-Brasil/gov.br + documento do titular."
)
PLATE = "Mínimo de 2 placas 13 × 13 cm em aço inox ou alumínio anodizado (GED 15303 Anexo C)."
NORMS = (
    "CPFL ENER-15303-2025-RE-NOR v13.0 (GED 15303 — Conexão MMGD)",
    "CPFL DIST-13-2025-RE-NOR v44.0 (GED 13 — Fornecimento BT)",
    "CPFL GED 15578 v1.7 (Padrão de Entrada MMGD — limite 120 A medição direta / 38 kW Tab. 1A / 66 kW Tab. 1B)",
    "Portaria INMETRO nº 515/2023 (Proteção contra arco elétrico AFCI em inversores)",
)
DELIVERABLES = {
    "anexo_e": "folha de conferência (template oficial .docx/.pdf ausente no repositório)",
    "anexo_f": "folha de conferência — substitui memorial genérico (template oficial ausente no repositório)",
    "anexo_g": "condicional — apenas com rateio/beneficiárias (template oficial ausente no repositório)",
    "anexo_h": "condicional — apenas inversor monofásico em ligação trifásica (GED 13 / Anexo H)",
    "prancha_unifilar": "conforme_texto_norma (Anexo B.1 + B.3 + Placa Anexo C · carimbo AutoSolar)",
    "procuracao": "condicional — solicitante ≠ titular (cartório ou ICP-Brasil/gov.br)",
}
TABLES = {
    "CPFL-P": {"redes": ["127/220", "220/380"], "categorias_ref": ["A1", "A2", "B1", "B2", "C1", "C2", "C3", "C4"]},
    "CPFL-PIR": {"redes": ["127/220", "220/380"], "categorias_ref": ["A1", "A2", "B1", "B2", "C1", "C2", "C3", "C4"]},
    "CPFL-SC": {"redes": ["127/220", "220/380"], "categorias_ref": ["A1", "A2", "B1", "B2", "C1", "C2", "C3", "C4"]},
    "RGE": {"redes": ["220/380", "127/220"], "categorias_ref": ["A1", "B1", "C7", "C8", "C9"]},
}
MANIFEST = {
    "id": ID,
    "normas": list(NORMS),
    "siglas": CODES,
    "fontes": [
        "specs/unifilar/cpfl-paulista.json (SHA-256 f73816e2...3c21f)",
        "docs/auditoria_unifilar/padroes/cpfl_ged15303.json",
        "docs/auditoria_unifilar/01_padroes_4_grandes_concessionarias.md",
    ],
}

# Flags polimórficas (sem quebrar compatibilidade com testes de dossiê CPFL existentes)
STRICT_STUDY_BLOCKING = False
INCLUDES_EXCEL_MEMORIAL = False
INCLUDES_SEPARATE_COMPENSATION_PDF = False
FORCES_ICP_ART = False
REQUIRES_MANUAL_COORDS_IN_ART = False
SHOW_STUDY_BANNER = False

# Limite conservador de desequilíbrio para inversor monofásico em UC trifásica (corrente de fase em A)
MAX_UNBALANCED_CURRENT_A = 66.0


def available_grids(code: str) -> list[str]:
    return list(TABLES.get(code, {}).get("redes", ["127/220", "220/380"]))


def entry_voltage(code: str, grid: str | None, poles: int) -> int:
    if not grid:
        grid = "220/380" if code == "RGE" else "127/220"
    ln, ll = map(int, grid.split("/"))
    return ln if poles == 1 else ll


def notices(code: str) -> list[str]:
    items = [
        "GED 15303 v13.0: Anexo F substitui o Memorial Descritivo genérico — não anexar os dois duplicados no portal.",
        "GED 15578: DSV CA dispensado em BT com inversor; medição direta limitada a 120 A (38 kW Tab. 1A / 66 kW Tab. 1B).",
        "GED 15303 Anexo C: mínimo 2 placas 13 × 13 cm em aço inox ou alumínio anodizado (rebites na medição + parafusos/cintas no ponto de entrega).",
        "Cartilha GD CPFL p. 30: em medição coletiva/agrupada, representar TODOS os medidores existentes no local.",
    ]
    if code == "RGE":
        items.append("GED 13 §6.3 (RGE Sul): confirmar município e rede de exceção 127/220 V quando aplicável.")
    return items


def review_entry(project, code: str, config: dict, poles: int, warnings: list[str], errors: list[str]) -> tuple[str, str]:
    """Mantém bt_entry compatível com a contagem exata das provas de entrada (erros específicos vão em severe_errors/evaluate_findings)."""
    return "", ""


def _mono_in_trifasico_unbalance_a(project, cfg: dict) -> float | None:
    if project.connection_type != "Trifásico":
        return None
    inv_phase = str((project.sizing_details or {}).get("inverter_phase") or "").lower()
    inv_phases_cfg = str(cfg.get("inverter_phases") or "")
    is_mono_inv = inv_phase.startswith("mono") or inv_phases_cfg in ("L1", "L2", "L3")
    if not is_mono_inv:
        return None
    grid = str(cfg.get("grid_voltage") or "127/220")
    v_fn = int(grid.split("/")[0]) if "/" in grid else 127
    return round((float(project.inverter_power_kw or 0.0) * 1000.0) / max(float(v_fn), 1.0), 2)


def scope_errors(project, code: str, data: dict) -> list[str]:
    errs: list[str] = []
    if float(project.inverter_power_kw or 0.0) > 75.0:
        errs.append("GED 15303 v13.0 · Potência acima de 75 kW (minigeração / Anexo B.2 em MT) fora do escopo BT.")
    if float(project.inverter_power_kw or 0.0) > 66.0:
        errs.append("GED 15578 Tab. 1B · Potência acima de 66 kW exige medição indireta com 3 TCs + chave de aferição.")
    rating = data.get("entrance_breaker_a")
    if rating and int(rating) > 100:
        errs.append("GED 13 v44.0 §6.12.3 · Disjuntor geral acima de 100 A exige revisão de seccionamento e medição indireta.")
    if data.get("zero_grid"):
        errs.append("GED 15303 Anexo I · Controle de exportação / SCRPI (Zero Grid) fora do escopo automático B.1.")
    if data.get("bess"):
        errs.append("GED 15303 · Armazenamento (BESS) fora do escopo automático da prancha B.1.")
    if data.get("emuc"):
        errs.append("Cartilha GD CPFL p. 30 · Medição coletiva/agrupada (EMUC) exige desenho de todos os medidores existentes.")
    return errs


def severe_errors(project, code: str, cfg: dict, entry, checks) -> list[str]:
    """Erros graves CPFL que bloqueiam exportação citando norma e item."""
    errs = list(scope_errors(project, code, cfg))
    unbalance = _mono_in_trifasico_unbalance_a(project, cfg)
    if unbalance is not None:
        rating = cfg.get("entrance_breaker_a")
        limit_a = min(MAX_UNBALANCED_CURRENT_A, float(rating)) if rating else MAX_UNBALANCED_CURRENT_A
        if unbalance > limit_a:
            errs.append(
                f"GED 15303 Anexo H / GED 13 · Desequilíbrio de {unbalance:.1f} A (inversor monofásico em UC trifásica) "
                f"excede o limite aplicável de {limit_a:.0f} A."
            )
    if entry and entry.errors:
        errs.extend(f"{ENTRY_REFERENCE} · {item}" for item in entry.errors)
    severe_codes = {"POWER_LIMIT", "ELECTRICAL_NORMS", "MPPT_CURRENT", "CREDIT_ALLOCATION", "BT_ENTRY"}
    for item in checks:
        if item.status == "error" and (item.code in severe_codes or item.code.startswith("BOM_")):
            errs.append(f"{ENTRY_REFERENCE} · {item.title}. {item.detail}")
    return errs


def evaluate_findings(project, code: str, cfg: dict, site, extra_fields: dict, entry, checks) -> list[dict]:
    """Pendências e erros graves estruturados do Grupo CPFL para a Revisão final."""
    findings: list[dict] = []
    for err in scope_errors(project, code, cfg):
        findings.append({
            "codigo": "CPFL_ESCOPO",
            "titulo": "Fora do escopo declarado CPFL (GED 15303 / GED 13 / GED 15578)",
            "o_que_falta": err,
            "por_que_exigido": "Escopo BT medição direta suportado: até 66 kW (DJ ≤ 100 A), sem SCRPI/BESS/EMUC.",
            "norma_ref": "GED 15303 v13.0 / GED 13 v44.0 / GED 15578",
            "severidade": "erro_grave",
            "etapa_destino": "cliente_uc" if "Disjuntor" in err else "equipamentos",
            "subetapa_destino": None,
            "campo_destino": "entrance_breaker_a" if "Disjuntor" in err else None,
        })

    unbalance = _mono_in_trifasico_unbalance_a(project, cfg)
    if unbalance is not None:
        rating = cfg.get("entrance_breaker_a")
        limit_a = min(MAX_UNBALANCED_CURRENT_A, float(rating)) if rating else MAX_UNBALANCED_CURRENT_A
        over = unbalance > limit_a
        findings.append({
            "codigo": "CPFL_ANEXO_H_DESEQUILIBRIO",
            "titulo": (
                "Desequilíbrio acima do limite (inversor monofásico em UC trifásica)"
                if over
                else "Anexo H obrigatório: inversor monofásico em ligação trifásica"
            ),
            "o_que_falta": (
                f"Corrente estimada de desequilíbrio por fase: {unbalance:.1f} A (limite verificado: {limit_a:.0f} A). "
                "Preencha a categoria GED 13 e a fase de conexão na subetapa 4.4 (Anexo H)."
            ),
            "por_que_exigido": "A CPFL admite inversor monofásico em ligação trifásica apenas mediante verificação de categoria GED 13 e equilíbrio no Anexo H.",
            "norma_ref": "GED 15303 v13.0 Anexo H / GED 13 v44.0",
            "severidade": "erro_grave" if over else "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_anexo_h",
            "campo_destino": "cpfl_categoria_ged13",
        })

    if float(project.inverter_power_kw or 0.0) > 38.0 and str(cfg.get("grid_voltage") or "") == "127/220":
        findings.append({
            "codigo": "CPFL_TABELA_1A_38KW",
            "titulo": "Conferir enquadramento de medição direta acima de 38 kW (GED 15578)",
            "o_que_falta": "Acima de 38 kW em 127/220 V (Tab. 1A), confirme se o padrão comporta medição direta (até 66 kW Tab. 1B) ou exige 3 TCs + chave de aferição.",
            "por_que_exigido": "GED 15578 define limites de medição direta em 120 A (Multi 100 / Pedestal 100 / Caixa Tipo E).",
            "norma_ref": "GED 15578 v1.7 Tab. 1A / 1B",
            "severidade": "pendencia",
            "etapa_destino": "cliente_uc",
            "subetapa_destino": None,
            "campo_destino": "entrance_breaker_a",
        })

    if not extra_fields.get("cpfl_afci_verificado"):
        findings.append({
            "codigo": "CPFL_AFCI_INMETRO",
            "titulo": "Conferência de proteção AFCI / Registro INMETRO do inversor",
            "o_que_falta": "Confirme que o inversor selecionado atende à Portaria INMETRO 140/2022 e requisitos AFCI (Portaria 515/2023) exigidos na análise CPFL.",
            "por_que_exigido": "Exigência regulatória verificada na análise de equipamentos no Portal Projetos Particulares.",
            "norma_ref": "Portaria INMETRO 140/2022 e 515/2023 · GED 15303",
            "severidade": "pendencia",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cpfl_complementares",
            "campo_destino": "cpfl_afci_verificado",
        })

    findings.append({
        "codigo": "CPFL_TEMPLATES_AUSENTES",
        "titulo": "Modelos oficiais editáveis CPFL (Anexos E, F, G, H) ausentes no repositório",
        "o_que_falta": "Use a folha de conferência gerada para preencher os Anexos oficiais E, F (que substitui o memorial genérico), G e H baixados do Portal Projetos Particulares CPFL.",
        "por_que_exigido": "A plataforma não entrega formulário genérico disfarçado de modelo oficial; a ausência do template oficial é declarada explicitamente.",
        "norma_ref": "ENER-15303-2025-RE-NOR v13.0",
        "severidade": "pendencia",
        "etapa_destino": "documentos_concessionaria",
        "subetapa_destino": "cpfl_anexo_e",
        "campo_destino": None,
    })
    return findings


def get_manifest():
    """Retorna o ManifestoModulo completo do Grupo CPFL Energia."""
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
            grupo="Grupo CPFL Energia",
            distribuidoras=dict(CODES),
            normas=[
                NormaReferencia(
                    codigo="ENER-15303-2025-RE-NOR (GED 15303)",
                    titulo="Conexão de Micro e Minigeração Distribuída sob Sistema de Compensação",
                    revisao="v13.0",
                    vigencia="22/12/2025 (vigência externa pendente de revalidação web)",
                    vigencia_confirmada=False,
                    evidencia="specs/unifilar/cpfl-paulista.json · SHA-256 f73816e2...3c21f",
                ),
                NormaReferencia(
                    codigo="DIST-13-2025-RE-NOR (GED 13)",
                    titulo="Fornecimento em Tensão Secundária de Distribuição",
                    revisao="v44.0",
                    vigencia="2025 (vigência externa pendente)",
                    vigencia_confirmada=False,
                    evidencia="specs/unifilar/cpfl-paulista.json · SHA-256 f3f9516e...8d17a",
                ),
                NormaReferencia(
                    codigo="GED 15578",
                    titulo="Padrão de Entrada para Micro e Minigeração Distribuída",
                    revisao="v1.7",
                    vigencia="27/02/2018 (referência verificada na auditoria)",
                    vigencia_confirmada=False,
                    evidencia="docs/auditoria_unifilar/01_padroes_4_grandes_concessionarias.md",
                ),
            ],
            fontes=list(MANIFEST["fontes"]),
            status_modulo="ativo_sp",
            promessa_honesta=(
                "Módulo declarativo CPFL (GED 15303 v13.0 / GED 13 v44.0 / GED 15578) com prancha A3 funcional "
                "(Monofásico, Bifásico e Trifásico) e placa Anexo C 13 × 13 cm. Os arquivos editáveis oficiais "
                "dos Anexos E, F, G e H não estão no repositório: o AutoSolar gera folha de conferência rotulada "
                "e alerta que o Anexo F substitui o memorial genérico."
            ),
        ),
        escopo=EscopoDeclarado(
            resumo_suportado="Microgeração BT medição direta até 66 kW (DJ geral ≤ 100 A), 1 inversor string, Monofásico/Bifásico/Trifásico.",
            ligacoes_suportadas=["Monofásico", "Bifásico", "Trifásico"],
            tensoes_suportadas={code: available_grids(code) for code in CODES.values()},
            potencia_min_kw=0.0,
            potencia_max_kw=66.0,
            topologias_suportadas=["inversor_string_unico_bt_medicao_direta"],
            fora_de_escopo=[
                ForaDeEscopoItem(
                    codigo="dj_gt_100a",
                    descricao="Disjuntor geral > 100 A (exige revisão de seccionamento e medição indireta).",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="GED 13 v44.0 §6.12.3",
                ),
                ForaDeEscopoItem(
                    codigo="potencia_gt_66kw",
                    descricao="Potência > 66 kW (medição indireta obrigatória com 3 TCs + chave de aferição).",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="GED 15578 v1.7 Tab. 1B",
                ),
                ForaDeEscopoItem(
                    codigo="minigeracao_mt",
                    descricao="Minigeração > 75 kW / Média Tensão (Anexo B.2).",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="GED 15303 v13.0 Anexo B.2",
                ),
                ForaDeEscopoItem(
                    codigo="scrpi_zero_grid",
                    descricao="Zero Grid / SCRPI (Anexo I).",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="GED 15303 Anexo I",
                ),
                ForaDeEscopoItem(
                    codigo="medicao_coletiva_emuc",
                    descricao="Medição coletiva/agrupada (exige representação de todos os medidores no unifilar).",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="Cartilha GD CPFL Out/2024 p. 30",
                ),
            ],
        ),
        subetapas=[
            SubetapaDocumento(
                id="cpfl_anexo_e",
                ordem=1,
                codigo="4.1",
                titulo="Anexo E — Formulário de Solicitação de Acesso",
                descricao=(
                    "Formulário oficial por faixa de potência (E.1 ≤ 10 kW, E.2 entre 10 e 75 kW, E.3 > 75 kW). "
                    "O arquivo editável oficial não está no repositório; use a folha de conferência gerada."
                ),
                quando_se_aplica="Sempre aplicável em projetos CPFL / RGE.",
                aplicabilidade="sempre",
                campos_ids=["uc_number", "consumer_class", "cpfl_faixa_anexo_e"],
                documentos_ids=["cpfl_anexo_e_doc"],
                observacoes_norma=[
                    "GED 15303 v13.0: selecione o formulário E.1 (≤ 10 kW) ou E.2 (> 10 kW até 75 kW) no Portal Projetos Particulares.",
                ],
            ),
            SubetapaDocumento(
                id="cpfl_anexo_f",
                ordem=2,
                codigo="4.2",
                titulo="Anexo F — Memorial / Dados Técnicos (substitui o memorial genérico)",
                descricao=(
                    "Reúne dados técnicos de módulos, inversores, proteções, padrão de entrada e DPS. "
                    "Na CPFL, o Anexo F oficial substitui o memorial descritivo genérico — não envie os dois duplicados."
                ),
                quando_se_aplica="Sempre aplicável (substitui o memorial descritivo genérico na CPFL).",
                aplicabilidade="sempre",
                campos_ids=["cpfl_categoria_ged13", "cpfl_tipo_padrao_entrada", "cpfl_medicao_agrupada"],
                documentos_ids=["cpfl_anexo_f_doc"],
                observacoes_norma=[
                    "GED 15303: o Anexo F substitui o memorial descritivo genérico.",
                    "GED 13 §6.12.2: DPS de entrada Tipo II / 275 V (In ≥ 5 kA, Imáx ≥ 12 kA, Up ≤ 1,5 kV) no compartimento do DJ.",
                ],
            ),
            SubetapaDocumento(
                id="cpfl_anexo_g",
                ordem=3,
                codigo="4.3",
                titulo="Anexo G — Lista de Rateio de Créditos (Beneficiárias)",
                descricao="Distribuição percentual dos créditos entre UCs beneficiárias (soma exata de 100%).",
                quando_se_aplica="Somente quando houver UCs beneficiárias / autoconsumo remoto.",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                campos_ids=["credit_allocations"],
                documentos_ids=["cpfl_anexo_g_doc"],
                observacoes_norma=[
                    "Sem beneficiárias, esta subetapa não se aplica e o dossiê registra o Anexo G como não aplicável.",
                ],
            ),
            SubetapaDocumento(
                id="cpfl_anexo_h",
                ordem=4,
                codigo="4.4",
                titulo="Anexo H — Inversor Monofásico em Ligação Trifásica",
                descricao=(
                    "Declaração de fase de conexão, categoria GED 13 e verificação de desequilíbrio de corrente "
                    "quando inversor monofásico é conectado em UC trifásica."
                ),
                quando_se_aplica="Somente quando inversor monofásico for instalado em ligação trifásica.",
                aplicabilidade="inversor_mono_em_trifasico",
                campos_ids=["cpfl_categoria_ged13", "cpfl_fase_conexao_anexo_h", "cpfl_justificativa_equilibrio"],
                documentos_ids=["cpfl_anexo_h_doc"],
                observacoes_norma=[
                    "GED 15303 Anexo H / GED 13: inversor monofásico em ligação trifásica só é admitido respeitando tabela de categorias e limite de desequilíbrio.",
                ],
            ),
            SubetapaDocumento(
                id="cpfl_complementares",
                ordem=5,
                codigo="4.5",
                titulo="ART/TRT · Procuração (Cartório / ICP) · INMETRO / AFCI",
                descricao="Conferência da ART/TRT, procuração registrada/digital quando terceiro, registro INMETRO e proteção AFCI.",
                quando_se_aplica="ART/TRT e INMETRO sempre; procuração somente quando solicitante ≠ titular.",
                aplicabilidade="sempre",
                campos_ids=["applicant_is_holder", "cpfl_afci_verificado"],
                documentos_ids=["cpfl_prancha_b1", "cpfl_procuracao_doc"],
                uploads_ids=["procuracao_assinada", "art_assinada", "identificacao_titular"],
                observacoes_norma=[PROXY, "Portaria INMETRO 515/2023: conferir conformidade AFCI no certificado do inversor."],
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
                norma_ref="GED 15303 Anexo E",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="consumer_class",
                canonico=True,
                rotulo="Classe de consumo",
                tipo="select",
                origem="fatura",
                editavel=False,
                obrigatorio_quando="sempre",
                norma_ref="GED 15303 Anexo E",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="cpfl_faixa_anexo_e",
                canonico=False,
                rotulo="Faixa do Anexo E (E.1 ≤ 10 kW / E.2 10–75 kW)",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="E.1", rotulo="Anexo E.1 — Microgeração ≤ 10 kW"),
                    CampoOpcao(valor="E.2", rotulo="Anexo E.2 — Microgeração > 10 kW até 75 kW"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="GED 15303 v13.0 Anexo E",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="cpfl_categoria_ged13",
                canonico=False,
                rotulo="Categoria de atendimento (GED 13)",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="A1", rotulo="A1 — Monofásico"),
                    CampoOpcao(valor="A2", rotulo="A2 — Monofásico"),
                    CampoOpcao(valor="B1", rotulo="B1 — Bifásico"),
                    CampoOpcao(valor="B2", rotulo="B2 — Bifásico"),
                    CampoOpcao(valor="C1", rotulo="C1 — Trifásico"),
                    CampoOpcao(valor="C2", rotulo="C2 — Trifásico"),
                    CampoOpcao(valor="C3", rotulo="C3 — Trifásico"),
                    CampoOpcao(valor="C4", rotulo="C4 — Trifásico"),
                    CampoOpcao(valor="C7", rotulo="C7 — Trifásico (RGE 220/380 V)"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="GED 13 v44.0 · Anexo H",
                etapa_origem="documentos_concessionaria",
                dica="Conforme tabela de categorias da GED 13 e disjuntor geral levantado em campo.",
            ),
            CampoManifesto(
                id="cpfl_tipo_padrao_entrada",
                canonico=False,
                rotulo="Tipo de caixa / padrão de entrada (GED 15578)",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="Multi 100 / Tipo E (direta)", rotulo="Multi 100 / Pedestal 100 / Tipo E (medição direta ≤ 120 A)"),
                    CampoOpcao(valor="Multi 200 / M4+T (indireta 3 TCs)", rotulo="Multi 200 / Híbrido / M4+T (medição indireta com 3 TCs)"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="GED 15578 v1.7",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="cpfl_medicao_agrupada",
                canonico=False,
                rotulo="UC em medição coletiva / agrupada?",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="individual", rotulo="Entrada individual (medidor único)"),
                    CampoOpcao(valor="agrupada", rotulo="Medição coletiva / agrupada (exige representar todos os medidores)"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="Cartilha GD CPFL Out/2024 p. 30",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="credit_allocations",
                canonico=True,
                rotulo="Lista de UCs beneficiárias (Rateio)",
                tipo="credit_allocations",
                origem="manual",
                editavel=False,
                obrigatorio_quando="tem_beneficiarias_ou_rateio",
                norma_ref="GED 15303 Anexo G",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="cpfl_fase_conexao_anexo_h",
                canonico=False,
                rotulo="Fase de conexão do inversor monofásico (Anexo H)",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="L1-N", rotulo="Fase A / L1-N"),
                    CampoOpcao(valor="L2-N", rotulo="Fase B / L2-N"),
                    CampoOpcao(valor="L3-N", rotulo="Fase C / L3-N"),
                ],
                obrigatorio_quando="inversor_mono_em_trifasico",
                norma_ref="GED 15303 Anexo H",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="cpfl_justificativa_equilibrio",
                canonico=False,
                rotulo="Observação de equilíbrio de carga / Anexo H",
                tipo="textarea",
                origem="manual",
                obrigatorio_quando="inversor_mono_em_trifasico",
                norma_ref="GED 15303 Anexo H / GED 13",
                etapa_origem="documentos_concessionaria",
                dica="Descreva a distribuição de carga entre fases conforme Anexo H.",
            ),
            CampoManifesto(
                id="applicant_is_holder",
                canonico=True,
                rotulo="Solicitante é o próprio titular da UC?",
                tipo="boolean",
                origem="manual",
                editavel=False,
                norma_ref="GED 15303 pp. 20–22",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="cpfl_afci_verificado",
                canonico=False,
                rotulo="Proteção AFCI (Portaria INMETRO 515/2023) conferida no inversor",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="Portaria INMETRO 515/2023 · GED 15303",
                etapa_origem="documentos_concessionaria",
            ),
        ],
        documentos=[
            DocumentoManifesto(
                id="cpfl_anexo_e_doc",
                nome_oficial="Anexo E — Formulário de Solicitação de Acesso (CPFL)",
                anexo_correspondente="Anexo E (E.1 / E.2)",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia=(
                    "Template oficial editável do Anexo E (GED 15303 v13.0) não está versionado no repositório. "
                    "Baixe a folha de conferência rotulada e transcreva para o formulário oficial do Portal Projetos Particulares."
                ),
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_CPFL_Anexo_E.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Anexo E oficial do Portal Projetos Particulares CPFL"],
                norma_ref="ENER-15303-2025-RE-NOR v13.0 · Anexo E",
            ),
            DocumentoManifesto(
                id="cpfl_anexo_f_doc",
                nome_oficial="Anexo F — Memorial / Dados Técnicos (CPFL)",
                anexo_correspondente="Anexo F",
                aplicabilidade="sempre",
                status_template="generico_estudo",
                declaracao_ausencia=(
                    "Template oficial editável do Anexo F não está no repositório. "
                    "Na CPFL, o Anexo F oficial substitui o memorial descritivo genérico — não envie ambos duplicados."
                ),
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_CPFL_Anexo_F.pdf",
                assinatura_exigida=ICP,
                substitui=["memorial_generico"],
                nao_substitui=["Anexo F oficial editável da CPFL"],
                norma_ref="ENER-15303-2025-RE-NOR v13.0 · Anexo F",
            ),
            DocumentoManifesto(
                id="cpfl_anexo_g_doc",
                nome_oficial="Anexo G — Lista de Rateio de Créditos (CPFL)",
                anexo_correspondente="Anexo G",
                aplicabilidade="tem_beneficiarias_ou_rateio",
                status_template="generico_estudo",
                declaracao_ausencia=(
                    "Template oficial editável do Anexo G não está no repositório. "
                    "Aplicável apenas quando houver UCs beneficiárias."
                ),
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_CPFL_Anexo_G.pdf",
                assinatura_exigida="Titular da UC geradora ou procurador legal.",
                nao_substitui=["Anexo G oficial editável da CPFL"],
                norma_ref="ENER-15303-2025-RE-NOR v13.0 · Anexo G",
            ),
            DocumentoManifesto(
                id="cpfl_anexo_h_doc",
                nome_oficial="Anexo H — Inversor Monofásico em Ligação Trifásica (CPFL)",
                anexo_correspondente="Anexo H",
                aplicabilidade="inversor_mono_em_trifasico",
                status_template="generico_estudo",
                declaracao_ausencia=(
                    "Template oficial editável do Anexo H não está no repositório. "
                    "Use esta folha de conferência com categoria GED 13 e desequilíbrio calculado."
                ),
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_CPFL_Anexo_H.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Anexo H oficial editável da CPFL"],
                norma_ref="ENER-15303-2025-RE-NOR v13.0 · Anexo H",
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
                assinatura_exigida=ICP,
                nao_substitui=["Prancha assinada pelo RT"],
                norma_ref="ENER-15303-2025-RE-NOR v13.0 · Anexo B.1/B.3",
            ),
            DocumentoManifesto(
                id="cpfl_procuracao_doc",
                nome_oficial="Procuração do Titular (quando solicitante ≠ titular)",
                anexo_correspondente="Procuração",
                aplicabilidade="solicitante_diferente_titular",
                status_template="generico_estudo",
                declaracao_ausencia="Minuta particular de referência; exige firma reconhecida em cartório ou assinatura digital ICP-Brasil/gov.br.",
                adapter_gerador="procuracao",
                nome_arquivo_saida="06_Procuracao_Cliente.pdf",
                assinatura_exigida="Titular da UC (cartório ou ICP-Brasil/gov.br).",
                norma_ref="GED 15303 pp. 20–22",
            ),
        ],
        validacoes=[
            ValidacaoManifesto(
                codigo="CPFL_DJ_GT_100A",
                titulo="Disjuntor geral acima de 100 A",
                severidade="erro_grave",
                norma_ref="GED 13 v44.0 §6.12.3",
                etapa_destino="cliente_uc",
                campo_destino="entrance_breaker_a",
                descricao="Acima de 100 A exige revisão de seccionamento e medição indireta.",
            ),
            ValidacaoManifesto(
                codigo="CPFL_MEDICAO_INDIRETA_66KW",
                titulo="Potência acima de 66 kW (medição indireta obrigatória)",
                severidade="erro_grave",
                norma_ref="GED 15578 v1.7 Tab. 1B",
                etapa_destino="equipamentos",
                descricao="Medição direta limitada a 120 A (38 kW Tab. 1A / 66 kW Tab. 1B); acima disso exige 3 TCs + chave de aferição.",
            ),
            ValidacaoManifesto(
                codigo="CPFL_DESEQUILIBRIO_ANEXO_H",
                titulo="Inversor monofásico em ligação trifásica (Anexo H)",
                severidade="erro_grave",
                norma_ref="GED 15303 v13.0 Anexo H / GED 13",
                etapa_destino="documentos_concessionaria",
                subetapa_destino="cpfl_anexo_h",
                campo_destino="cpfl_categoria_ged13",
                descricao="Exige Anexo H e bloqueia quando desequilíbrio por fase excede o limite aplicável.",
            ),
        ],
        diagramas=RequisitosDiagrama(
            tipos_exigidos=["Diagrama Unifilar Funcional BT (Anexo B.1 + Notas B.3)"],
            tipos_condicionais={"agrupada": "Representar TODOS os medidores do agrupamento (Cartilha GD p. 30)"},
            formato_folha_padrao="A3",
            versao_dxf="AC1024",
            regra_cor="padrao_cad",
            dsv_obrigatorio_bt_com_inversor=False,
            dsv_regra="DSV CA dispensado em BT para sistemas com inversor (GED 15578).",
            placa_advertencia=PlacaAdvertenciaSpec(
                dimensoes_mm="130 × 130 mm (13 × 13 cm)",
                texto="CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA",
                material="Aço inoxidável ou alumínio anodizado com gravação indelével",
                quantidade_minima=2,
                fixacao="Mínimo 2 placas: rebitar na tampa do medidor e fixar com parafusos/cintas no ponto de entrega",
                proibicoes=["Adesivo comum sem gravação indelével"],
                exige_endereco=False,
                norma_ref="ENER-15303-2025-RE-NOR v13.0 §6.14 e Anexo C",
                confirmada=True,
            ),
            renderer_adapter="engine.unifilar.overrides.cpfl.render",
            regras_graficas=[
                "Ordem no padrão BT: Medidor bidirecional → Disjuntor geral (GED 13 Desenho 14).",
                "DPS de entrada Tipo II / 275 V (In ≥ 5 kA, Imáx ≥ 12 kA, Up ≤ 1,5 kV) no compartimento do DJ.",
                "Em medição coletiva/agrupada, representar todos os medidores existentes no local.",
            ],
        ),
        protocolo=InstrucoesProtocolo(
            canal_portal="Portal Projetos Particulares CPFL / RGE",
            portal_url="https://www.cpfl.com.br/mini-e-microgeracao",
            ordem_upload=[
                "1. Anexo E oficial preenchido (E.1 ≤ 10 kW ou E.2 10–75 kW)",
                "2. Anexo F oficial preenchido (substitui o memorial descritivo genérico)",
                "3. Diagrama Unifilar (.PDF e .DWG/.DXF quando solicitado)",
                "4. ART/TRT assinada e quitada + Certificados INMETRO (com AFCI)",
                "5. Anexo G (se houver beneficiárias) e Anexo H (se inversor monofásico em ligação trifásica)",
                "6. Procuração (cartório ou ICP-Brasil/gov.br) + RG/CNPJ quando solicitante ≠ titular",
            ],
            nomes_esperados=[
                "Anexo_E_CPFL.pdf",
                "Anexo_F_CPFL.pdf",
                "03_Diagrama_Unifilar.pdf",
                "04_ART_TRT_Emitida.pdf",
                "05_Datasheets_e_Inmetro.pdf",
            ],
            passos_externos_integrador=[
                "Baixar e preencher os modelos editáveis oficiais (Anexos E, F, G, H) no Portal Projetos Particulares usando a folha de conferência.",
                "Emitir e assinar a ART/TRT e os formulários com certificado ICP-Brasil/gov.br.",
                "Protocolar diretamente no Portal Projetos Particulares da CPFL/RGE.",
            ],
            prazos_criticos=[
                "Confirmar vigência atual da ENER-15303 e exceções municipais de tensão da GED 13 §6.3 antes do protocolo.",
            ],
            procuracao_regra="Obrigatória somente quando solicitante ≠ titular da UC.",
            procuracao_exige_cartorio_ou_icp=PROXY,
        ),
    )
