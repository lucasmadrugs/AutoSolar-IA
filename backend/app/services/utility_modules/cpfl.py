"""Módulo declarativo Grupo CPFL Energia — ENER-15303-2025-RE-NOR v13.0 / DIST-13-2026-RE-NOR v46.0 (tab. conf. v44.0)."""
from __future__ import annotations

from .cpfl_gd import FILES, HASHES, PORTAL_MIRROR_PDF, installed_power_kw
from .cpfl_gd.categories import CATEGORIES, check_anexo_h, resolve_inverter_connection_kind, total_inverters_nominal_kw
from .cpfl_gd.profiles import G2_CURRENCY_WARNING, PROFILES, configure_manifest, is_rge_study, is_sp_automatic
from .cpfl_gd.validation import (
    CPFL_STUDY_PENDING_REASON,
    RGE_STUDY_PENDING_REASON,
    evaluate_findings as _evaluate_findings,
    out_of_scope_reasons,
    scope_errors as _scope_errors,
    severe_errors as _severe_errors,
)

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
ENTRY_REFERENCE = "ENER-15303-2025-RE-NOR v13.0 / DIST-13-2026-RE-NOR (GED 13 v46.0, tab. conf. v44.0)"
ICP = (
    "Assinatura digital com certificado de validade (ICP-Brasil/gov.br) ou física idêntica ao documento pessoal "
    "(Cartilha GD CPFL Out/2024 pp. 12 e 15)."
)
PROXY = (
    "Procuração Pública ou Particular exigida quando solicitante ≠ titular "
    "(Cartilha GD CPFL Out/2024 pp. 12 e 15): assinatura igual ao documento pessoal enviado; "
    "assinatura digital apenas com certificado de validade (proibida assinatura recortada/colada)."
)
PLATE = (
    "Mínimo de 2 placas 13 × 13 cm em aço inox, alumínio anodizado ou material não metálico resistente a UV, "
    "com gravação indelével (GED 15303 v13.0 §6.14 p. 30 e Anexo C p. 50)."
)
NORMS = (
    "CPFL ENER-15303-2025-RE-NOR v13.0 (22/12/2025 — Conexão MMGD)",
    "CPFL DIST-13-2026-RE-NOR v46.0 (19/03/2026 — Fornecimento BT; tabelas A1–C11 conferidas nos recortes v44.0)",
    "CPFL GED 15578 v1.7 (Padrão de Entrada MMGD — medição direta até C3 38 kVA em 127/220 V e C10 66 kVA em 220/380 V)",
    "Portarias INMETRO nº 140/2022 e nº 515/2023 (Proteção AFCI em inversores ≤ 75 kW)",
)
DELIVERABLES = {
    "anexo_e": f"modelo oficial preenchido ({FILES['anexo_e']} — Res. ANEEL 3.354)",
    "anexo_f": f"modelo oficial preenchido ({FILES['anexo_f']} — substitui memorial genérico; dispensado no Serviço 60 em tela)",
    "anexo_g1": f"condicional — apenas com beneficiárias ({FILES['anexo_g1']})",
    "anexo_g2": f"condicional — alteração posterior ({FILES['anexo_g2']} · alerta v1.9)",
    "espelho_servico_60": f"estudo assistido ({PORTAL_MIRROR_PDF} — sem prints autenticados)",
    "prancha_unifilar": "conforme_texto_norma (Anexo B.1 + B.3 + Placa Anexo C 13 × 13 cm · carimbo AutoSolar)",
    "procuracao": "condicional — solicitante ≠ titular (Pública ou Particular · Cartilha Out/2024)",
}
TABLES = {
    code: {
        "redes": list(profile.grids),
        "categorias_ref": [
            c.code for c in CATEGORIES.values() if c.grid_voltage in profile.grids
        ],
    }
    for code, profile in PROFILES.items()
}
MANIFEST = {
    "id": ID,
    "normas": list(NORMS),
    "siglas": CODES,
    "fontes": [
        "backend/assets/modelos_oficiais/cpfl/ged15303-v13/manifesto.json",
        "specs/unifilar/cpfl-paulista.json (SHA-256 f73816e2...3c21f)",
        "docs/auditoria_unifilar/padroes/cpfl_ged15303.json",
        "docs/auditoria_unifilar/01_padroes_4_grandes_concessionarias.md",
    ],
}

# Flags polimórficas
STRICT_STUDY_BLOCKING = False
INCLUDES_EXCEL_MEMORIAL = False
INCLUDES_SEPARATE_COMPENSATION_PDF = False
FORCES_ICP_ART = False
REQUIRES_MANUAL_COORDS_IN_ART = False
SHOW_STUDY_BANNER = False
FORCE_STUDY_ONLY = True  # apto_para_protocolo permanece False até prova externa (Serviço 60 + projeto real)


def available_grids(code: str) -> list[str]:
    profile = PROFILES.get(code)
    return list(profile.grids) if profile else ["127/220", "220/380"]


def entry_voltage(code: str, grid: str | None, poles: int) -> int:
    profile = PROFILES.get(code)
    if not grid:
        grid = profile.default_grid if profile else ("220/380" if code == "RGE" else "127/220")
    ln, ll = map(int, grid.split("/"))
    return ln if poles == 1 else ll


def notices(code: str) -> list[str]:
    profile = PROFILES.get(code)
    if profile and not profile.automatic:
        return [
            profile.study_note,
            profile.grid_exceptions,
            "GED 15303 v13.0 Anexo H (pp. 56–57): soma nominal dos inversores limitada por categoria GED 13 e ligação (FN/FF/FFFN).",
        ]
    items = [
        "GED 15303 v13.0 §6.8.3 (pp. 10–11): Anexo F substitui o Memorial Descritivo genérico — nunca anexar os dois duplicados. No Serviço 60 BT é dispensado quando preenchido em tela.",
        "GED 15303 v13.0 Anexo E: formulário único unificado (Resolução Homologatória ANEEL nº 3.354 de 23/07/2024).",
        "GED 13 v46.0 (tab. conf. v44.0): medição direta até C3 (38 kVA, 100 A) em 127/220 V e até C10 (66 kVA, 100 A) em 220/380 V; C4–C6 e C11 exigem medição indireta (Caixa Tipo H + 3 TCs).",
        "GED 15303 v13.0 Anexo H (pp. 56–57): teto da soma nominal dos inversores por categoria e ligação (FN/FF/FFFN).",
        PLATE,
        "GED 15303 v13.0 §6.8.6 exige certificado do fabricante com os ensaios do inversor. Até 75 kW, conferir também registro INMETRO e proteção AFCI.",
        G2_CURRENCY_WARNING,
        CPFL_STUDY_PENDING_REASON,
    ]
    if profile:
        items.append(profile.grid_exceptions)
    return items


def available_modalities(slug: str) -> list[dict]:
    """Modalidades de compensação declaradas pelo módulo CPFL (SP automático vs RGE estudo)."""
    code = BY_SLUG.get(slug)
    if not is_sp_automatic(code):
        return []
    return [
        {
            "id": "local",
            "rotulo": "Autoconsumo local",
            "aplicavel": True,
            "nota": "Sem beneficiárias: Anexo G.1 não se aplica e some da jornada. Até 7,5 kW pode solicitar dispensa da análise de inversão de fluxo (Anexo E item 4.5.3 / Termo 6).",
        },
        {
            "id": "remoto",
            "rotulo": "Autoconsumo remoto (mesmo CPF ou raiz CNPJ)",
            "aplicavel": True,
            "nota": "Anexo G.1 oficial: soma exata de 100%, máx. 2 casas decimais, até 88 UCs na mesma área de concessão e mesma titularidade.",
        },
        {
            "id": "compartilhada",
            "rotulo": "Geração compartilhada / EMUC / múltiplas UCs",
            "aplicavel": False,
            "nota": "Fora do fluxo automático BT padrão (exige instrumento jurídico e/ou desenho de todos os medidores do agrupamento).",
        },
    ]


def review_entry(project, code: str, config: dict, poles: int, warnings: list[str], errors: list[str]) -> tuple[str, str]:
    """Retorna DPS de entrada e potência instalada canônica min(módulos, inversores) para bt_entry."""
    grid = str(config.get("grid_voltage") or (PROFILES[code].default_grid if code in PROFILES else "127/220"))
    spd = "Tipo II / 275 V (In ≥ 5 kA, Imáx ≥ 12 kA, Up ≤ 1,5 kV)"
    if grid == "127/220":
        spd = "Tipo II / 175 V ou 275 V (In ≥ 5 kA, Imáx ≥ 12 kA, Up ≤ 1,5 kV)"
    p_inst = installed_power_kw(project)
    installed = f"{p_inst:.2f} kW (menor entre módulos e inversor)".replace(".", ",") if p_inst > 0 else ""
    return spd, installed


def scope_errors(project, code: str, data: dict) -> list[str]:
    return _scope_errors(project, code, data)


def severe_errors(project, code: str, cfg: dict, entry, checks) -> list[str]:
    return _severe_errors(project, code, cfg, entry, checks)


def evaluate_findings(project, code: str, cfg: dict, site, extra_fields: dict, entry, checks) -> list[dict]:
    return _evaluate_findings(project, code, cfg, site, extra_fields, entry, checks)


def _base_manifest(code: str):
    from .manifest import (
        EscopoDeclarado,
        ForaDeEscopoItem,
        IdentidadeManifesto,
        InstrucoesProtocolo,
        ManifestoModulo,
        NormaReferencia,
        PlacaAdvertenciaSpec,
        RequisitosDiagrama,
        ValidacaoManifesto,
    )

    slug = next(slug for slug, sigla in BY_SLUG.items() if sigla == code)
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
                    vigencia="22/12/2025 (PDF integral pendente de upload manual — WAF Cloudflare)",
                    vigencia_confirmada=False,
                    evidencia=f"specs/unifilar/{slug}.json · SHA-256 f73816e2...3c21f",
                ),
                NormaReferencia(
                    codigo="DIST-13-2026-RE-NOR (GED 13)",
                    titulo="Fornecimento em Tensão Secundária de Distribuição",
                    revisao="v46.0",
                    vigencia="19/03/2026 (tabelas A1–C11 conferidas nos recortes locais v44.0 de 04/08/2025)",
                    vigencia_confirmada=False,
                    evidencia=f"specs/unifilar/{slug}.json · SHA-256 f3f9516e...8d17a",
                    divergencia="Recortes locais em disco pertencem à v44.0; fontes públicas de 2026 confirmam v46.0 com mesmas faixas A1–C11.",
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
            fontes=[source.replace("cpfl-paulista.json", f"{slug}.json") for source in MANIFEST["fontes"]],
            status_modulo="ativo_sp",
            promessa_honesta=(
                "Módulo CPFL SP (Paulista, Piratininga e Santa Cruz) com modelos oficiais versionados "
                "(Anexo E único Res. 3.354, Anexo F substituindo memorial genérico, Anexo G.1 condicional e G.2 v1.9 com alerta), "
                "tabela completa GED 13 (A1–C11), matriz Anexo H (18×3) e prancha unifilar BT (mono/bi/tri) com placa 13 × 13 cm. "
                "Estudo sujeito à conferência dos anexos e à validação externa. O pacote grátis não inclui os editáveis E, F e G."
            ),
        ),
        escopo=EscopoDeclarado(
            resumo_suportado="Microgeração BT existente medição direta até 75 kW (C3 38 kVA em 127/220 V; C10 66 kVA em 220/380 V; DJ ≤ 100 A), 1 inversor string.",
            ligacoes_suportadas=["Monofásico", "Bifásico", "Trifásico"],
            tensoes_suportadas={code: available_grids(code) for code in CODES.values()},
            potencia_min_kw=0.0,
            potencia_max_kw=75.0,
            topologias_suportadas=["inversor_string_unico_bt_medicao_direta"],
            fora_de_escopo=[
                ForaDeEscopoItem(codigo="mt_minigeracao", descricao="MT / minigeração (> 75 kW ou Grupo A).", acao_bloqueio="bloquear_exportacao", norma_ref="GED 15303 v13.0 §6.16 / Anexo B.2"),
                ForaDeEscopoItem(codigo="zero_grid_scrpi", descricao="Zero Grid / SCRPI.", acao_bloqueio="bloquear_exportacao", norma_ref="GED 15303 v13.0 Anexo I"),
                ForaDeEscopoItem(codigo="lpi", descricao="Limitação de Potência Injetável (LPI).", acao_bloqueio="marcar_fora_do_escopo", norma_ref="GED 15303 v13.0"),
                ForaDeEscopoItem(codigo="emuc", descricao="Medição coletiva / agrupada (EMUC).", acao_bloqueio="bloquear_exportacao", norma_ref="GED 119 / Cartilha GD CPFL p. 30"),
                ForaDeEscopoItem(codigo="expansao_aumento", descricao="Expansão / aumento de potência em geração existente.", acao_bloqueio="marcar_fora_do_escopo", norma_ref="GED 15303 v13.0 §6.8"),
                ForaDeEscopoItem(codigo="medicao_indireta", descricao="Medição indireta (> 38 kVA em 127/220 V, > 66 kVA em 220/380 V, DJ > 100 A ou C4–C6/C11).", acao_bloqueio="bloquear_exportacao", norma_ref="GED 13 v46.0 Tab. 1C / item 6.8 / §6.12.3"),
                ForaDeEscopoItem(codigo="ligacao_nova_reforma", descricao="Ligação nova ou reforma de padrão de entrada.", acao_bloqueio="marcar_fora_do_escopo", norma_ref="GED 13 v46.0 §6.2 q / §6.5.1"),
                ForaDeEscopoItem(codigo="multiplos_inversores", descricao="Múltiplos inversores.", acao_bloqueio="marcar_fora_do_escopo", norma_ref="Escopo BT automático (1 inversor string)"),
                ForaDeEscopoItem(codigo="microinversor", descricao="Microinversores.", acao_bloqueio="marcar_fora_do_escopo", norma_ref="Escopo BT automático (1 inversor string)"),
                ForaDeEscopoItem(codigo="bess", descricao="Armazenamento de energia (SAE / baterias).", acao_bloqueio="bloquear_exportacao", norma_ref="GED 15303 v13.0 §6.15.3 / Norma CPFL 19397"),
            ],
        ),
        subetapas=[],
        campos=[],
        documentos=[],
        validacoes=[
            ValidacaoManifesto(
                codigo="CPFL_MEDICAO_INDIRETA",
                titulo="Medição indireta obrigatória (C4–C6, C11, DJ > 100 A ou acima de 38/66 kW)",
                severidade="erro_grave",
                norma_ref="GED 13 v46.0 Tab. 1C / item 6.8 / §6.12.3",
                etapa_destino="cliente_uc",
                campo_destino="entrance_breaker_a",
                descricao="Medição direta permitida até 38 kVA (127/220 V) ou 66 kVA (220/380 V); acima exige Caixa Tipo H + 3 TCs.",
            ),
            ValidacaoManifesto(
                codigo="CPFL_ANEXO_H_LIMITE",
                titulo="Teto da soma dos inversores por categoria GED 13 (Anexo H)",
                severidade="erro_grave",
                norma_ref="GED 15303 v13.0 Anexo H (pp. 56–57)",
                etapa_destino="documentos_concessionaria",
                subetapa_destino="cpfl_anexo_f",
                campo_destino="cpfl_categoria_ged13",
                descricao="Valida a matriz exata 18×3 (FN, FF, FFFN) sobre a somatória nominal dos inversores.",
            ),
            ValidacaoManifesto(
                codigo="CPFL_AFCI_INMETRO_NBR",
                titulo="AFCI, INMETRO do modelo exato e certificado do inversor",
                severidade="pendencia",
                norma_ref="Portarias INMETRO 140/2022 e 515/2023 · GED 15303 v13.0 §6.8.6",
                etapa_destino="documentos_concessionaria",
                subetapa_destino="cpfl_complementares",
                campo_destino="cpfl_afci_verificado",
                descricao="Exige AFCI até 75 kW e certificado do fabricante com os ensaios executados.",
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
                material="Aço inoxidável, alumínio anodizado ou material não metálico resistente a UV, com gravação indelével",
                quantidade_minima=2,
                fixacao="Mínimo 2 placas: tampa da caixa de medição e ponto de entrega (§6.14 p. 30 e Anexo C)",
                proibicoes=["Adesivo comum sem gravação indelével"],
                exige_endereco=False,
                norma_ref="ENER-15303-2025-RE-NOR v13.0 §6.14 e Anexo C",
                confirmada=True,
            ),
            renderer_adapter="engine.unifilar.overrides.cpfl.render",
            regras_graficas=[
                "Ordem no padrão BT: Medidor bidirecional → Disjuntor geral (GED 13 §6.12 e Desenho 14).",
                "DPS de entrada Tipo II (175 V ou 275 V em 127/220 V; 275 V em 220/380 V), In ≥ 5 kA, Imáx ≥ 12 kA, Up ≤ 1,5 kV.",
                "Potência instalada exibida = min(Σ módulos, Σ inversores), idêntica à ART/TRT."
                if is_rge_study(code) else
                "Potência instalada exibida = min(Σ módulos, Σ inversores), idêntica ao Anexo E, Anexo F e ART/TRT.",
                "Em medição coletiva/agrupada, representar todos os medidores existentes no local.",
            ],
        ),
        protocolo=InstrucoesProtocolo(
            canal_portal="Portal Projetos Particulares CPFL (Serviço 60 BT)",
            portal_url="https://servicosonline.cpfl.com.br/projetosparticulares/",
            ordem_upload=[],
            nomes_esperados=[],
            passos_externos_integrador=[
                "Acessar o Portal Projetos Particulares com o login do Responsável Técnico cadastrado.",
                "Conferir no AutoSolar os anexos preenchidos em Documentos e as pendências antes do envio pelo RT.",
                "Anexar unifilar, ART/TRT + Certidão CREA/CFT, INMETRO/AFCI, certificado do fabricante do inversor, identificação/procuração e G.1 se houver beneficiárias.",
            ],
            prazos_criticos=[
                "Checagem documental inicial de até 5 dias úteis no portal (conferir versão vigente da GED 15303 / GED 13 antes do protocolo).",
                G2_CURRENCY_WARNING,
            ],
            procuracao_regra="Obrigatória somente quando solicitante ≠ titular da UC.",
            procuracao_exige_cartorio_ou_icp=PROXY,
        ),
    )


def manifest_for_code(code: str):
    """Retorna o manifesto especializado para CPFL Paulista/Piratininga/Santa Cruz ou RGE Sul (estudo)."""
    return configure_manifest(_base_manifest(code), code)


def get_manifest():
    """Retorna o manifesto padrão CPFL Paulista (contratos globais de módulo)."""
    return manifest_for_code("CPFL-P")


def get_requirements_guide(code: str, utility_key: str):
    """Retorna o guia de exigências de campo exclusivo da distribuidora CPFL informada."""
    from .cpfl_gd.requirements import build_requirements_guide

    return build_requirements_guide(code, utility_key)

