"""Módulo declarativo Grupo Equatorial (ESTACIONADO — NT.00020.EQTL Rev. 07, somente honestidade)."""
from __future__ import annotations

FORCE_STUDY_ONLY = True
ID = "equatorial/nt-00020-rev07-estacionado"
CODES = {
    "Equatorial GO": "EQTL-GO",
    "Equatorial PA": "EQTL-PA",
    "Equatorial MA": "EQTL-MA",
    "Equatorial PI": "EQTL-PI",
    "Equatorial AL": "EQTL-AL",
    "Equatorial AP": "EQTL-AP",
    "CEEE Equatorial": "EQTL-CEEE",
}
BY_SLUG = {
    "equatorial-go": "EQTL-GO",
    "equatorial-pa": "EQTL-PA",
    "equatorial-ma": "EQTL-MA",
    "equatorial-pi": "EQTL-PI",
    "equatorial-al": "EQTL-AL",
    "equatorial-ap": "EQTL-AP",
    "ceee-equatorial": "EQTL-CEEE",
}
ENTRY_REFERENCE = "NT.00020.EQTL Rev. 07 (27/10/2026) · Módulo estacionado"
ICP = "Assinatura digital do RT + substituição pelos Anexos editáveis I, II e III da Rev. 07."
PROXY = (
    "Procuração registrada/autenticada em cartório exigida quando solicitante ≠ titular "
    "(NT.00020.EQTL Rev. 07 pp. 79–80)."
)
PLATE = "Placa 25 × 18 cm (Figura 3 / Anexo III), espessura 2 mm (p. 53) em fonte Arial Black."
NORMS = (
    "Equatorial NT.00020.EQTL Rev. 07 (homologada 30/10/2026 — Conexão MMGD 7 distribuidoras, módulo estacionado)",
    "Equatorial NT.00001.EQTL Rev. 09 (Padrão de Entrada BT — Tabelas 1, 2 e 8 CEEE)",
)
DELIVERABLES = {
    "anexos_i_ii_rev07": "ausente — planilha no acervo corresponde à Rev. 06; obter Anexos I e II editáveis da Rev. 07",
    "anexo_iii_memorial": "parcial — completar carga instalada, fator de potência e proteções D2/D3/D5 (p. 45)",
    "prancha_unifilar": "conforme_texto_norma (estudo Figura 5 + Desenho 2 em DXF AC1021 · carimbo AutoSolar · não protocolar sem revisão)",
    "procuracao": "condicional — procuração registrada (pp. 79–80)",
}
TABLES = {
    "EQTL-GO": {"redes": ["220/380"]},
    "EQTL-MA": {"redes": ["220/380"]},
    "EQTL-PI": {"redes": ["220/380"]},
    "EQTL-AL": {"redes": ["220/380"]},
    "EQTL-PA": {"redes": ["127/220"]},
    "EQTL-AP": {"redes": ["127/220"]},
    "EQTL-CEEE": {"redes": ["127/220", "220/380"]},
}
MANIFEST = {
    "id": ID,
    "normas": list(NORMS),
    "siglas": CODES,
    "fontes": [
        "docs/auditoria_unifilar/09_lote_4_equatorial.md",
        "specs/unifilar/equatorial-pa.json (SHA-256 06036932...c26b)",
    ],
}

STRICT_STUDY_BLOCKING = False
INCLUDES_EXCEL_MEMORIAL = False
INCLUDES_SEPARATE_COMPENSATION_PDF = False
FORCES_ICP_ART = False
REQUIRES_MANUAL_COORDS_IN_ART = False
SHOW_STUDY_BANNER = False
GROUNDING_SPEC = (
    "Conferir neutro na caixa de medição e haste da entrada (NT.00001, pp. 24–25). "
    "Dimensionar separadamente a malha de geração e o BEP (Anexo III, §8.5)."
)

TABELA_1_CODES = {"EQTL-GO", "EQTL-MA", "EQTL-PI", "EQTL-AL"}


def available_grids(code: str) -> list[str]:
    return ["127/220", "220/380"]


def entry_voltage(code: str, grid: str | None, poles: int) -> int:
    if not grid:
        grid = "220/380" if code in TABELA_1_CODES else "127/220"
    ln, ll = map(int, grid.split("/"))
    return ln if poles == 1 else ll


def notices(code: str) -> list[str]:
    return [
        "MÓDULO ESTACIONADO (Grupo Equatorial — não atua em SP): prancha de estudo Figura 5/Desenho 2 em DXF AC1021 com carimbo AutoSolar; nunca exibe 'Apto para protocolo'.",
        "NT.00020.EQTL Rev. 07: obter Anexos editáveis I e II da revisão 07 (a planilha do acervo corresponde à revisão 06).",
        "NT.00020.EQTL p. 45: aplicar fator de potência real da UC para confirmar a potência disponibilizada em kW.",
        "NT.00020.EQTL pp. 79–80: representação por terceiros exige procuração registrada/autenticada.",
    ]


def review_entry(project, code: str, config: dict, poles: int, warnings: list[str], errors: list[str]) -> tuple[str, str]:
    return "", ""


def scope_errors(project, code: str, data: dict) -> list[str]:
    errs: list[str] = []
    if float(project.inverter_power_kw or 0.0) > 75.0:
        errs.append("NT.00020.EQTL Rev. 07 · Potência acima de 75 kW (MT) fora do escopo BT.")
    grid = data.get("grid_voltage")
    if grid:
        expected = "220/380" if code in TABELA_1_CODES else "127/220"
        if grid != expected:
            errs.append(f"NT.00001.EQTL pp. 19–20 · Rede {grid} V fora da ficha BT conferida para {code} ({expected} V).")
    if data.get("bess") or data.get("zero_grid"):
        errs.append("NT.00020.EQTL Rev. 07 · BESS ou controle de exportação fora do escopo da Figura 5.")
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
            "codigo": "EQTL_ESCOPO",
            "titulo": "Fora do escopo declarado Equatorial (NT.00020.EQTL Rev. 07)",
            "o_que_falta": err,
            "por_que_exigido": "Escopo BT urbano radial com medição direta, 1 inversor string, sem transformador/BESS/Zero Grid.",
            "norma_ref": "NT.00020.EQTL Rev. 07 / NT.00001.EQTL",
            "severidade": "erro_grave",
            "etapa_destino": "cliente_uc" if "Rede" in err else "equipamentos",
            "subetapa_destino": None,
            "campo_destino": "grid_voltage" if "Rede" in err else None,
        })

    findings.append({
        "codigo": "EQTL_ANEXOS_REV07_AUSENTES",
        "titulo": "Módulo Equatorial estacionado — Anexos editáveis I/II Rev. 07 ausentes e FP/D2/D3/D5 pendentes",
        "o_que_falta": (
            "Obtenha os Anexos editáveis I e II da revisão 07 no portal Equatorial (acervo tem apenas Rev. 06), "
            "aplique o fator de potência da UC (p. 45) e complete D2, D3, D5, cargas e DPS no Anexo III."
        ),
        "por_que_exigido": "Módulo estacionado nesta rodada (foco SP); pacote é estritamente de estudo para revisão do RT.",
        "norma_ref": "NT.00020.EQTL Rev. 07 pp. 45, 79–80",
        "severidade": "pendencia",
        "etapa_destino": "documentos_concessionaria",
        "subetapa_destino": "equatorial_estacionado_conferencia",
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
            grupo="Grupo Equatorial (Estacionado)",
            distribuidoras=dict(CODES),
            normas=[
                NormaReferencia(
                    codigo="NT.00020.EQTL",
                    titulo="Conexão de Micro e Minigeração Distribuída ao Sistema de Distribuição (Grupo Equatorial)",
                    revisao="Rev. 07",
                    vigencia="Homologada em 30/10/2026 (vigência web pendente)",
                    vigencia_confirmada=False,
                    evidencia="docs/auditoria_unifilar/09_lote_4_equatorial.md · SHA-256 06036932...c26b",
                    divergencia="Planilha do acervo é Rev. 06; faltam Anexos editáveis I e II da Rev. 07.",
                ),
            ],
            fontes=list(MANIFEST["fontes"]),
            status_modulo="estacionado",
            promessa_honesta=(
                "Módulo Equatorial ESTACIONADO nesta rodada (7 distribuidoras: GO, PA, MA, PI, AL, AP e CEEE/RS — "
                "não atua em SP). Mantém prancha de estudo Figura 5/Desenho 2 (DXF AC1021, carimbo AutoSolar) e declara "
                "explicitamente ausência dos Anexos editáveis Rev. 07, exigência de FP (p. 45) e procuração registrada (pp. 79–80)."
            ),
        ),
        escopo=EscopoDeclarado(
            resumo_suportado="Estudo BT urbano radial até 75 kW, medição direta, 1 inversor string (módulo estacionado — não protocolar como finalizado).",
            ligacoes_suportadas=["Monofásico", "Bifásico", "Trifásico"],
            tensoes_suportadas={k: v["redes"] for k, v in TABLES.items()},
            potencia_min_kw=0.0,
            potencia_max_kw=75.0,
            topologias_suportadas=["inversor_string_unico_bt_figura_5"],
            fora_de_escopo=[
                ForaDeEscopoItem(
                    codigo="anexos_rev07_ausentes",
                    descricao="Anexos editáveis I e II da Rev. 07 não estão versionados (apenas Rev. 06 de referência).",
                    acao_bloqueio="marcar_fora_do_escopo",
                    norma_ref="NT.00020.EQTL Rev. 07",
                ),
                ForaDeEscopoItem(
                    codigo="bess_zero_grid_rural",
                    descricao="Rural, transformador de acoplamento, BESS, medição indireta e reticulado fora da Figura 5.",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="NT.00020.EQTL Rev. 07 Figura 5",
                ),
            ],
        ),
        subetapas=[
            SubetapaDocumento(
                id="equatorial_estacionado_conferencia",
                ordem=1,
                codigo="4.1",
                titulo="Conferência Equatorial (NT.00020 Rev. 07 — Módulo Estacionado)",
                descricao=(
                    "Declara ausência dos Anexos editáveis I e II da Rev. 07 e registra fator de potência da UC (p. 45) "
                    "e procuração registrada (pp. 79–80)."
                ),
                quando_se_aplica="Sempre aplicável nas 7 distribuidoras do Grupo Equatorial.",
                aplicabilidade="sempre",
                campos_ids=["uc_number", "eqtl_fator_potencia_uc", "eqtl_d2_d3_d5_conferidos"],
                documentos_ids=["eqtl_conferencia_doc", "eqtl_procuracao_doc"],
                uploads_ids=["procuracao_assinada", "art_assinada"],
                observacoes_norma=notices("EQTL-PA"),
            ),
        ],
        campos=[
            CampoManifesto(
                id="uc_number",
                canonico=True,
                rotulo="Número da Conta Contrato / UC",
                tipo="text",
                origem="fatura",
                editavel=False,
                obrigatorio_quando="sempre",
                norma_ref="NT.00020.EQTL Rev. 07",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="eqtl_fator_potencia_uc",
                canonico=False,
                rotulo="Fator de potência real da UC (NT.00020 p. 45)",
                tipo="text",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="NT.00020.EQTL Rev. 07 p. 45",
                etapa_origem="documentos_concessionaria",
                dica="Necessário para confirmar a potência disponibilizada em kW.",
            ),
            CampoManifesto(
                id="eqtl_d2_d3_d5_conferidos",
                canonico=False,
                rotulo="Proteções D2, D3, D5, cargas e DPS do quadro completados no Anexo III",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="NT.00020.EQTL Rev. 07 Anexo III",
                etapa_origem="documentos_concessionaria",
            ),
        ],
        documentos=[
            DocumentoManifesto(
                id="eqtl_conferencia_doc",
                nome_oficial="Folha de Conferência Equatorial (NT.00020.EQTL Rev. 07)",
                anexo_correspondente="Anexos I, II e III · Rev. 07",
                aplicabilidade="sempre",
                status_template="ausente",
                declaracao_ausencia=(
                    "Módulo Equatorial estacionado: a planilha do acervo corresponde à revisão 06. "
                    "Baixe os Anexos I, II e III editáveis da revisão 07 diretamente no portal Equatorial."
                ),
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_Equatorial_NT00020_Rev07.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Anexos I, II e III oficiais da NT.00020.EQTL Rev. 07"],
                norma_ref="NT.00020.EQTL Rev. 07",
            ),
            DocumentoManifesto(
                id="eqtl_procuracao_doc",
                nome_oficial="Procuração Registrada / Autenticada (Equatorial)",
                anexo_correspondente="Procuração · pp. 79–80",
                aplicabilidade="solicitante_diferente_titular",
                status_template="generico_estudo",
                declaracao_ausencia="Minuta de referência; Equatorial exige procuração registrada/autenticada (NT.00020 pp. 79–80).",
                adapter_gerador="procuracao",
                nome_arquivo_saida="06_Procuracao_Cliente.pdf",
                assinatura_exigida="Titular da UC (registrada/autenticada).",
                norma_ref="NT.00020.EQTL Rev. 07 pp. 79–80",
            ),
        ],
        validacoes=[
            ValidacaoManifesto(
                codigo="EQTL_REDE_FORA_FICHA",
                titulo="Tensão nominal fora da ficha BT Equatorial",
                severidade="erro_grave",
                norma_ref="NT.00001.EQTL pp. 19–20",
                etapa_destino="cliente_uc",
                campo_destino="grid_voltage",
                descricao="GO/MA/PI/AL operam em 220/380 V; PA/AP/CEEE cenário conferido em 127/220 V.",
            ),
        ],
        diagramas=RequisitosDiagrama(
            tipos_exigidos=[
                "Diagrama Unifilar Figura 5 (estudo em DXF AC1021 / AutoCAD 2007)",
                "Diagrama de Blocos Desenho 2 (p. 87)",
            ],
            formato_folha_padrao="A3",
            versao_dxf="AC1021",
            regra_cor="padrao_cad",
            dsv_obrigatorio_bt_com_inversor=False,
            dsv_regra="Conferir seccionamento conforme Figura 5 da NT.00020.EQTL Rev. 07.",
            placa_advertencia=PlacaAdvertenciaSpec(
                dimensoes_mm="250 × 180 mm (25 × 18 cm)",
                texto="CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA",
                material="Espessura 2 mm (p. 53 e Anexo III) · fonte Arial Black na fabricação",
                quantidade_minima=1,
                fixacao="Conforme Figura 3 e Anexo III da NT.00020.EQTL Rev. 07",
                proibicoes=[],
                exige_endereco=False,
                norma_ref="NT.00020.EQTL Rev. 07 Figura 3 / p. 53 / Anexo III",
                confirmada=False,
            ),
            renderer_adapter="engine.unifilar.overrides.equatorial.render",
            regras_graficas=[
                "DXF salvo na versão AC1021 (AutoCAD 2007).",
                "Completar D2, D3, D5, cargas, fusíveis e DPS do quadro antes de protocolar.",
                "Carimbo AutoSolar — não protocolar como projeto finalizado sem revisão do RT.",
            ],
        ),
        protocolo=InstrucoesProtocolo(
            canal_portal="Portal GD Equatorial (por distribuidora estadual)",
            portal_url="https://al.equatorialenergia.com.br/",
            ordem_upload=[
                "1. Anexos I e II editáveis da NT.00020.EQTL Rev. 07",
                "2. Anexo III (Memorial Descritivo completo com FP e D2/D3/D5)",
                "3. Unifilar Figura 5 + Blocos Desenho 2 (PDF / DXF AC1021)",
                "4. ART/TRT + Certificados INMETRO + Procuração registrada (se terceiro)",
            ],
            nomes_esperados=["Conferencia_Equatorial_NT00020_Rev07.pdf", "03_Diagrama_Unifilar.dxf"],
            passos_externos_integrador=[
                "Baixar os Anexos I e II editáveis da revisão 07 no portal estadual Equatorial.",
                "Confirmar o fator de potência da UC (p. 45) e a tabela municipal da CEEE (Tab. 8 pp. 39–40).",
                "Providenciar procuração registrada/autenticada em caso de representação por terceiros (pp. 79–80).",
            ],
            prazos_criticos=["Módulo estacionado para fase futura (fora do lançamento inicial SP)."],
            procuracao_regra="Obrigatória e registrada quando solicitante ≠ titular (pp. 79–80).",
            procuracao_exige_cartorio_ou_icp=PROXY,
        ),
    )
