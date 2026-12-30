"""Módulo declarativo Cemig-D (ESTACIONADO — honestidade de ausências, sem renderer novo nesta rodada)."""
from __future__ import annotations

FORCE_STUDY_ONLY = True
ID = "cemig/nd-5-30-estacionado"
CODES = {"Cemig-D": "CEMIG"}
BY_SLUG = {"cemig-d": "CEMIG"}
ENTRY_REFERENCE = "Cemig ND-5.30 (Jun/2025) · Módulo estacionado"
ICP = "Assinatura digital do RT exigida pelo Sistema APR Web Cemig (PDF / EXCEL / ZIP até 20 MB)."
PROXY = (
    "Procuração do titular exigida quando solicitante ≠ titular no APR Web Cemig "
    "(verificar exigência de assinatura digital gov.br/ICP-Brasil ou reconhecimento de firma + RG/CPF)."
)
PLATE = (
    "Placa metálica ou PVC ≥ 1 mm: Modelo 1 (25 × 18 cm) ou Modelo 2 (20 × 14,4 cm). "
    "PROIBIDO adesivo, PROIBIDA logomarca/propaganda da integradora e PROIBIDO furar caixa metálica (ND-5.30 §5.4)."
)
NORMS = (
    "Cemig ND-5.30 (Jun/2025 — Conexão de Microgeração em BT, módulo estacionado)",
    "Cemig Cartilha Orientação RTs Micro-GD & Manual Sistema APR Web (p. 24: desenho somente cor preta)",
)
DELIVERABLES = {
    "formularios_apr_web": "ausente — preenchimento direto no Sistema APR Web / Agência Virtual Cemig",
    "prancha_dub": "pendente_documento — módulo estacionado (sem renderer oficial Cemig nesta rodada; desenho exige somente cor preta)",
    "placa_advertencia": "estudo sem logomarca/propaganda da integradora (ND-5.30 §5.4)",
}
TABLES = {"CEMIG": {"redes": ["127/220", "220/380"]}}
MANIFEST = {
    "id": ID,
    "normas": list(NORMS),
    "siglas": CODES,
    "fontes": [
        "specs/unifilar/cemig-d.json (tipo_evidencia=pendente_documento)",
        "docs/auditoria_unifilar/01_padroes_4_grandes_concessionarias.md",
    ],
}

STRICT_STUDY_BLOCKING = False
INCLUDES_EXCEL_MEMORIAL = False
INCLUDES_SEPARATE_COMPENSATION_PDF = False
FORCES_ICP_ART = False
REQUIRES_MANUAL_COORDS_IN_ART = False
SHOW_STUDY_BANNER = False
FORBIDS_INTEGRATOR_BRAND_ON_PLAQUE = True

PROHIBITED_BOXES = {"CM-1", "CM-13", "CM-19"}


def available_grids(code: str) -> list[str]:
    return ["127/220", "220/380"]


def entry_voltage(code: str, grid: str | None, poles: int) -> int:
    if not grid:
        grid = "127/220"
    ln, ll = map(int, grid.split("/"))
    return ln if poles == 1 else ll


def notices(code: str) -> list[str]:
    return [
        "MÓDULO ESTACIONADO (Cemig-D): foco atual é SP. Prancha CAD permanece em pendente_documento (sem Carimbo Oficial / sem Apto para protocolo).",
        "Sistema APR Web Manual p. 24: projetos elétricos e DUB devem ser apresentados SOMENTE NA COR PRETA.",
        "ND-5.30 §5.4: placa metálica ou PVC ≥ 1 mm sem adesivo, sem logomarca/propaganda da integradora e sem furar caixa metálica.",
        "Cartilha RT Micro-GD Itens 8–9 pp. 5–6: caixas CM-1, CM-13 e CM-19 são PROIBIDAS para MMGD (usar CM-2/CM-14 ≤ 125 A ou CM-3 125–200 A).",
        "Cartilha RT Micro-GD Item 3 p. 3: coordenadas UTM SIRGAS 2000 com erro ≤ 100 m (principal causa de reprovação).",
    ]


def review_entry(project, code: str, config: dict, poles: int, warnings: list[str], errors: list[str]) -> tuple[str, str]:
    return "", ""


def scope_errors(project, code: str, data: dict) -> list[str]:
    errs: list[str] = []
    if float(project.inverter_power_kw or 0.0) > 75.0:
        errs.append("Cemig ND-5.31 · Potência acima de 75 kW (MT) fora do escopo BT.")
    return errs


def severe_errors(project, code: str, cfg: dict, entry, checks) -> list[str]:
    errs = list(scope_errors(project, code, cfg))
    raw_hom = project.homologation_config if isinstance(project.homologation_config, dict) else {}
    gf = raw_hom.get("guided_flow") if isinstance(raw_hom.get("guided_flow"), dict) else {}
    mod_fields = ((gf.get("module_fields") or {}).get(ID) or {}) if isinstance(gf, dict) else {}
    caixa = str(mod_fields.get("cemig_tipo_caixa") or "").upper()
    if caixa in PROHIBITED_BOXES:
        errs.append(
            f"Cemig Cartilha RT Micro-GD Itens 8–9 pp. 5–6 / ND-5.30 · Caixa de medição {caixa} é PROIBIDA para microgeração."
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
    caixa = str(extra_fields.get("cemig_tipo_caixa") or "").upper()
    if caixa in PROHIBITED_BOXES:
        findings.append({
            "codigo": "CEMIG_CAIXA_PROIBIDA",
            "titulo": f"Caixa de medição {caixa} proibida pela Cemig",
            "o_que_falta": f"Substitua a caixa {caixa} por CM-2 / CM-14 (≤ 125 A) ou CM-3 (125–200 A) antes do protocolo.",
            "por_que_exigido": "Caixas CM-1, CM-13 e CM-19 não são aceitas para conexão de microgeração na Cemig-D.",
            "norma_ref": "Cemig Cartilha RT Micro-GD Itens 8–9 pp. 5–6 / ND-5.30",
            "severidade": "erro_grave",
            "etapa_destino": "documentos_concessionaria",
            "subetapa_destino": "cemig_estacionado_conferencia",
            "campo_destino": "cemig_tipo_caixa",
        })

    findings.append({
        "codigo": "CEMIG_MODULO_ESTACIONADO",
        "titulo": "Módulo Cemig-D estacionado — sem prancha oficial nem templates no repositório",
        "o_que_falta": (
            "Gere o DUB somente na cor preta (APR Web p. 24), represente todos os módulos/inversores e todas as UCs "
            "no mesmo número predial, e substitua os formulários diretamente no Sistema APR Web."
        ),
        "por_que_exigido": "Módulo estacionado nesta rodada (foco SP); nenhum selo 'Apto para protocolo' ou 'Carimbo Oficial' é exibido.",
        "norma_ref": "Cemig ND-5.30 (Jun/2025) · APR Web p. 24",
        "severidade": "pendencia",
        "etapa_destino": "documentos_concessionaria",
        "subetapa_destino": "cemig_estacionado_conferencia",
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
            grupo="Cemig (Estacionado)",
            distribuidoras=dict(CODES),
            normas=[
                NormaReferencia(
                    codigo="ND-5.30",
                    titulo="Conexão de Microgeração Distribuída em Baixa Tensão (Cemig-D)",
                    revisao="Jun/2025",
                    vigencia="Jun/2025 (PDF bruto não versionado em assets/modelos_norma)",
                    vigencia_confirmada=False,
                    evidencia="docs/auditoria_unifilar/01_padroes_4_grandes_concessionarias.md · specs/unifilar/cemig-d.json",
                    divergencia="Módulo estacionado: PDF de recortes ausente em backend/assets/modelos_norma/ e renderer dedicado não construído nesta rodada.",
                ),
            ],
            fontes=list(MANIFEST["fontes"]),
            status_modulo="estacionado",
            promessa_honesta=(
                "Módulo Cemig-D ESTACIONADO nesta rodada (foco de lançamento SP). Declara explicitamente a ausência "
                "de templates oficiais e de renderer CAD dedicado (prancha permanece em pendente_documento), proíbe "
                "logomarca da integradora na placa (§5.4) e bloqueia caixas proibidas CM-1/CM-13/CM-19."
            ),
        ),
        escopo=EscopoDeclarado(
            resumo_suportado="Somente conferência preliminar BT até 75 kW (módulo estacionado — sem prancha dedicada Cemig nem protocolo pronto).",
            ligacoes_suportadas=["Monofásico", "Bifásico", "Trifásico"],
            tensoes_suportadas={"CEMIG": ["127/220", "220/380"]},
            potencia_min_kw=0.0,
            potencia_max_kw=75.0,
            topologias_suportadas=["conferencia_preliminar_bt"],
            fora_de_escopo=[
                ForaDeEscopoItem(
                    codigo="caixas_proibidas_cm",
                    descricao="Caixas CM-1, CM-13 e CM-19 são proibidas para microgeração na Cemig-D.",
                    acao_bloqueio="bloquear_exportacao",
                    norma_ref="Cartilha RT Micro-GD Itens 8–9 pp. 5–6",
                ),
                ForaDeEscopoItem(
                    codigo="renderer_cemig_estacionado",
                    descricao="Renderer CAD dedicado Cemig (somente cor preta + carimbo ND-2.6) estacionado para fase futura.",
                    acao_bloqueio="marcar_fora_do_escopo",
                    norma_ref="ND-5.30 Anexo 1 / APR Web p. 24",
                ),
            ],
        ),
        subetapas=[
            SubetapaDocumento(
                id="cemig_estacionado_conferencia",
                ordem=1,
                codigo="4.1",
                titulo="Conferência Cemig-D (APR Web · ND-5.30 — Módulo Estacionado)",
                descricao=(
                    "Declara ausência de templates e renderer oficial nesta rodada; confere caixa de medição "
                    "(proibidas CM-1/13/19), precisão UTM ≤ 100 m e exigência de DUB somente em cor preta."
                ),
                quando_se_aplica="Sempre aplicável em projetos Cemig-D.",
                aplicabilidade="sempre",
                campos_ids=["uc_number", "cemig_tipo_caixa", "cemig_todas_ucs_mesmo_imovel"],
                documentos_ids=["cemig_conferencia_doc", "cemig_procuracao_doc"],
                uploads_ids=["procuracao_assinada", "art_assinada"],
                observacoes_norma=notices("CEMIG"),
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
                norma_ref="ND-5.30",
                etapa_origem="cliente_uc",
            ),
            CampoManifesto(
                id="cemig_tipo_caixa",
                canonico=False,
                rotulo="Tipo de caixa de medição no padrão Cemig",
                tipo="select",
                origem="manual",
                opcoes=[
                    CampoOpcao(valor="CM-2", rotulo="CM-2 (≤ 125 A — permitida)"),
                    CampoOpcao(valor="CM-14", rotulo="CM-14 (≤ 125 A — permitida)"),
                    CampoOpcao(valor="CM-3", rotulo="CM-3 (125–200 A — permitida)"),
                    CampoOpcao(valor="CM-1", rotulo="CM-1 (PROIBIDA para MMGD)"),
                    CampoOpcao(valor="CM-13", rotulo="CM-13 (PROIBIDA para MMGD)"),
                    CampoOpcao(valor="CM-19", rotulo="CM-19 (PROIBIDA para MMGD)"),
                ],
                obrigatorio_quando="sempre",
                norma_ref="Cartilha RT Micro-GD Itens 8–9 pp. 5–6",
                etapa_origem="documentos_concessionaria",
            ),
            CampoManifesto(
                id="cemig_todas_ucs_mesmo_imovel",
                canonico=False,
                rotulo="Todas as UCs existentes no mesmo número predial levantadas para o DUB",
                tipo="boolean",
                origem="manual",
                obrigatorio_quando="sempre",
                norma_ref="Cartilha RT Micro-GD Item 2 p. 3",
                etapa_origem="documentos_concessionaria",
            ),
        ],
        documentos=[
            DocumentoManifesto(
                id="cemig_conferencia_doc",
                nome_oficial="Folha de Conferência Preliminar Cemig-D (APR Web / ND-5.30)",
                anexo_correspondente="APR Web · ND-5.30",
                aplicabilidade="sempre",
                status_template="ausente",
                declaracao_ausencia=(
                    "Módulo Cemig-D estacionado: formulários oficiais e prancha DUB dedicada (somente cor preta) "
                    "não são gerados automaticamente nesta rodada."
                ),
                adapter_gerador="module_conference_pdf",
                nome_arquivo_saida="Conferencia_Cemig_ND530.pdf",
                assinatura_exigida=ICP,
                nao_substitui=["Formulários do Sistema APR Web Cemig", "DUB oficial somente em cor preta"],
                norma_ref="ND-5.30 Jun/2025 · APR Web p. 24",
            ),
            DocumentoManifesto(
                id="cemig_procuracao_doc",
                nome_oficial="Procuração do Titular (Cemig-D)",
                anexo_correspondente="Procuração",
                aplicabilidade="solicitante_diferente_titular",
                status_template="generico_estudo",
                declaracao_ausencia="Minuta particular de referência; conferir exigências do APR Web.",
                adapter_gerador="procuracao",
                nome_arquivo_saida="06_Procuracao_Cliente.pdf",
                assinatura_exigida="Titular da UC.",
                norma_ref="Sistema APR Web Cemig",
            ),
        ],
        validacoes=[
            ValidacaoManifesto(
                codigo="CEMIG_CAIXA_PROIBIDA",
                titulo="Caixas CM-1, CM-13 e CM-19 proibidas",
                severidade="erro_grave",
                norma_ref="Cartilha RT Micro-GD Itens 8–9 pp. 5–6",
                etapa_destino="documentos_concessionaria",
                subetapa_destino="cemig_estacionado_conferencia",
                campo_destino="cemig_tipo_caixa",
                descricao="Bloqueia exportação quando caixa proibida é declarada.",
            ),
        ],
        diagramas=RequisitosDiagrama(
            tipos_exigidos=["DUB / Diagrama Elétrico ND-5.30 Anexo 1 (SOMENTE COR PRETA — APR Web p. 24)"],
            formato_folha_padrao="A3",
            versao_dxf="AC1024",
            regra_cor="somente_preto",
            dsv_obrigatorio_bt_com_inversor=False,
            dsv_regra="DSV dispensado em BT com inversor (Fig. 3 p. 28); exigido apenas sem inversor (Fig. 4 p. 32).",
            placa_advertencia=PlacaAdvertenciaSpec(
                dimensoes_mm="250 × 180 mm (Modelo 1) ou 200 × 144 mm (Modelo 2 para caixa)",
                texto="CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA",
                material="Metálica ou PVC rígido ≥ 1 mm (sem adesivo)",
                quantidade_minima=1,
                fixacao="Sem furar caixa metálica e sem qualquer logomarca/propaganda da integradora",
                proibicoes=["Adesivo", "Logomarca ou propaganda da integradora", "Furar caixa metálica"],
                exige_endereco=False,
                norma_ref="ND-5.30 §5.4 Figuras 10–11 pp. 48–49",
                confirmada=True,
            ),
            renderer_adapter=None,
            regras_graficas=[
                "Apresentação SOMENTE NA COR PRETA (Manual APR Web p. 24).",
                "Medidor bidirecional ANTES do disjuntor de entrada (ND-5.30 Fig. 3 p. 28 e Anexo 1 p. 55).",
                "Representar todos os módulos, todos os inversores e todas as UCs no mesmo número predial.",
            ],
        ),
        protocolo=InstrucoesProtocolo(
            canal_portal="Sistema APR Web Cemig / Agência Virtual",
            portal_url="https://www.cemig.com.br/normas-tecnicas/normas-tecnicas-de-conexao/",
            ordem_upload=[
                "1. Solicitação no Sistema APR Web (PDF/EXCEL/ZIP até 20 MB; Agência Virtual até 3 MB)",
                "2. DUB / Diagrama Elétrico somente em cor preta",
                "3. ART/TRT assinada + Certificados INMETRO + Procuração (quando terceiro)",
            ],
            nomes_esperados=["Conferencia_Cemig_ND530.pdf", "04_ART_TRT_Emitida.pdf"],
            passos_externos_integrador=[
                "Elaborar o DUB em cor preta conforme ND-5.30 Anexo 1 e Manual APR Web p. 24.",
                "Conferir erro máximo de 100 m nas coordenadas UTM (Cartilha RT Item 3 p. 3).",
                "Protocolar diretamente no Sistema APR Web Cemig.",
            ],
            prazos_criticos=["Módulo estacionado para fase futura (fora do lançamento inicial SP)."],
            procuracao_regra="Obrigatória somente quando solicitante ≠ titular.",
            procuracao_exige_cartorio_ou_icp=PROXY,
        ),
    )
