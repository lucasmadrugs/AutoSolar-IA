from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Literal

from app.schemas.concessionarias import (
    ConcessionariaDetailResponse,
    ConcessionariasListResponse,
    ConcessionariaSummaryResponse,
    DeliveryActionTab,
    DeliveryCategory,
    DeliveryRequirementLevel,
    DiagramLibraryResponse,
    DiagramModelTemplateInfo,
    UtilityDeliveryRequirementInfo,
)

ABNT_DIAGRAM_STANDARDS: list[dict[str, str]] = [
    {
        "code": "ABNT NBR 16690:2019",
        "title": "Instalações elétricas de arranjos fotovoltaicos — Requisitos de projeto",
        "scope": "Strings CC, proteção contra sobrecorrente/surtos (DPS CC), seccionamento CC, aterramento funcional e equipotencialização.",
    },
    {
        "code": "ABNT NBR 5410:2004",
        "title": "Instalações elétricas de baixa tensão",
        "scope": "Dimensionamento de condutores CA (ampacidade, queda de tensão ≤ 2%), proteções (disjuntor termomagnético, DPS CA), cores de fios e esquema multifilar.",
    },
    {
        "code": "ABNT NBR 5444 / IEC 60617",
        "title": "Símbolos gráficos para instalações elétricas prediais e diagramas",
        "scope": "Simbologia vetorial normalizada para arranjo FV, inversor CC/CA, disjuntores, seccionadoras, DPS, medidor bidirecional e aterramento.",
    },
    {
        "code": "ABNT NBR 16612:2020",
        "title": "Cabos de potência para sistemas fotovoltaicos, não halogenados, isolados",
        "scope": "Especificação dos cabos solares 0,6/1 kV CA / 1,8 kV CC resistentes a UV e temperatura 90°C/120°C.",
    },
    {
        "code": "ABNT NBR IEC 62116 / NBR 16149",
        "title": "Procedimento de ensaio de anti-ilhamento e interface com a rede",
        "scope": "Proteções integradas ANSI 27/59/81O/81U e desconexão automática em falta da rede da concessionária.",
    },
    {
        "code": "ANEEL REN 1.000/2021 · REN 1.059/2023 · PRODIST Mód. 3",
        "title": "Regras de Prestação do Serviço Público e Acesso de Micro/Minigeração",
        "scope": "Prazos de orçamento de conexão (15 dias s/ obra), vistoria (7 dias úteis), Lei 14.300/2022 e documentação mínima padronizada.",
    },
]


@dataclass(frozen=True)
class DeliveryRequirementSpec:
    code: str
    title: str
    category: DeliveryCategory
    requirement_level: DeliveryRequirementLevel
    norm_ref: str
    description: str
    action_tab: DeliveryActionTab | None = None
    auto_check_source: str = "manual_only"


@dataclass(frozen=True)
class ConcessionariaCadRule:
    """Cadastro completo da concessionária brasileira: regras CAD (Unifilar/Multifilar), elétricas e checklist de entregas."""

    utility_key: str
    short_name: str
    display_name: str
    group_name: str
    states: tuple[str, ...]
    region: str  # "N" | "NE" | "CO" | "SE" | "S"
    aneel_type: Literal["Concessionária", "Permissionária"]
    norm_code: str
    norm_title: str
    stamp_header: str
    stamp_layout: str
    default_sheet: Literal["A3", "A4"]
    meter_label: str
    main_breaker_label: str
    entrance_pattern_label: str
    requires_visible_ac_disconnect: bool
    visible_disconnect_label: str
    warning_plaque_text: str
    mandatory_notes: tuple[str, ...]
    hsp: float
    v_mono: int
    v_tri: int
    default_tariff_brl_kwh: float
    fio_b_share: float
    portal_name: str
    portal_url: str
    budget_deadline_days: int
    inspection_deadline_days: int
    diagram_unifilar_note: str
    diagram_multifilar_note: str
    delivery_requirements: tuple[DeliveryRequirementSpec, ...]
    keywords: tuple[str, ...] = ()
    cnpj_prefix: str = ""


def _normalize_search(text: str) -> str:
    trans = str.maketrans(
        "áàâãäéèêëíìîïóòôõöúùûüçÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇ",
        "aaaaaeeeeiiiiooooouuuucAAAAAEEEEIIIIOOOOOUUUUC",
    )
    return " ".join(text.translate(trans).lower().replace("-", " ").replace("/", " ").split())


def _build_deliveries(
    *,
    form_title: str,
    form_norm: str,
    form_desc: str,
    diagram_title: str,
    diagram_norm: str,
    diagram_desc: str,
    portal_name: str,
    requires_visible_dsv: bool = False,
    requires_location_croqui: bool = True,
    requires_multifilar_recommended: bool = True,
    extra_items: tuple[DeliveryRequirementSpec, ...] = (),
) -> tuple[DeliveryRequirementSpec, ...]:
    items: list[DeliveryRequirementSpec] = [
        DeliveryRequirementSpec(
            code="formulario_acesso",
            title=form_title,
            category="documentacao_tecnica",
            requirement_level="obrigatorio",
            norm_ref=form_norm,
            description=form_desc,
            action_tab="homologacao",
            auto_check_source="uc_and_form_ready",
        ),
        DeliveryRequirementSpec(
            code="diagrama_unifilar",
            title=diagram_title,
            category="projeto_cad",
            requirement_level="obrigatorio",
            norm_ref=diagram_norm,
            description=diagram_desc,
            action_tab="cad",
            auto_check_source="cad_ready",
        ),
        DeliveryRequirementSpec(
            code="diagrama_multifilar",
            title="Diagrama Multifilar Completo (CC + CA + Aterramento PE)",
            category="projeto_cad",
            requirement_level="recomendado" if requires_multifilar_recommended else "condicional",
            norm_ref="ABNT NBR 5410 · ABNT NBR 16690 · IEC 60617",
            description="Detalha condutores individuais (+CC/-CC, fases L1/L2/L3, Neutro N e PE), polos dos disjuntores, DPS e barramentos para instalação e vistoria.",
            action_tab="cad",
            auto_check_source="cad_ready",
        ),
        DeliveryRequirementSpec(
            code="memorial_descritivo",
            title="Memorial Descritivo Técnico e de Cálculo",
            category="documentacao_tecnica",
            requirement_level="obrigatorio",
            norm_ref=f"{form_norm} · ABNT NBR 16690 / NBR 5410",
            description="Memória de cálculo de strings, Voc máx corrigido, ampacidade, queda de tensão (≤ 2%), proteções CC/CA e estimativa de geração.",
            action_tab="homologacao",
            auto_check_source="memorial_power_ok",
        ),
        DeliveryRequirementSpec(
            code="art_trt",
            title="ART (CREA) ou TRT (CFT) de Projeto e Execução — Assinada e Quitada",
            category="registro_profissional",
            requirement_level="obrigatorio",
            norm_ref="Leis 5.194/1966 e 13.639/2018 · REN 1.000/2021",
            description="Anotação/Termo de Responsabilidade Técnica compatível com a potência instalada (kWp/kW), endereço da UC e comprovante de pagamento.",
            action_tab="art",
            auto_check_source="art_profile_ready",
        ),
        DeliveryRequirementSpec(
            code="certificados_inmetro",
            title="Certificados de Conformidade INMETRO e Datasheets (Inversor e Módulos)",
            category="documentacao_tecnica",
            requirement_level="obrigatorio",
            norm_ref="Portaria INMETRO nº 140/2022 · NBR IEC 62116",
            description="Registro ativo no INMETRO do inversor (anti-ilhamento) e folha de dados técnicos dos módulos fotovoltaicos vinculados ao dossiê.",
            action_tab="homologacao",
            auto_check_source="inmetro_docs_linked",
        ),
        DeliveryRequirementSpec(
            code="procuracao_cliente",
            title="Procuração Simples / Autorização Assinada pelo Titular da UC",
            category="documentos_cliente",
            requirement_level="obrigatorio",
            norm_ref="REN ANEEL 1.000/2021",
            description="Instrumento de procuração outorgando poderes ao integrador/RT para protocolar e acompanhar o orçamento de conexão junto à concessionária.",
            action_tab="homologacao",
            auto_check_source="client_doc_ready",
        ),
        DeliveryRequirementSpec(
            code="doc_identidade_fatura",
            title="RG/CNH (PF) ou Contrato Social (PJ) + Última Fatura de Energia",
            category="documentos_cliente",
            requirement_level="obrigatorio",
            norm_ref="REN ANEEL 1.000/2021 · Conferência de Titularidade",
            description="Documento oficial com foto do titular da UC (ou representante legal PJ) e fatura recente comprovando nº da UC e padrão de entrada.",
            action_tab="tecnico",
            auto_check_source="invoice_attached",
        ),
        DeliveryRequirementSpec(
            code="foto_padrao_disjuntor",
            title="Registro Fotográfico do Padrão de Entrada, Medidor e Disjuntor Geral",
            category="campo_vistoria",
            requirement_level="obrigatorio",
            norm_ref=form_norm,
            description="Fotos nítidas da fachada/padrão de medição e do disjuntor geral com corrente nominal (A) legível para conferência da potência disponibilizada.",
            action_tab="homologacao",
            auto_check_source="photos_uploaded",
        ),
        DeliveryRequirementSpec(
            code="placa_advertencia",
            title="Placa de Advertência de Geração Própria Instalada no Padrão",
            category="campo_vistoria",
            requirement_level="obrigatorio",
            norm_ref=f"{form_norm} · ABNT NBR 16690",
            description="Placa rígida indelével junto à caixa de medição: 'CUIDADO — RISCO DE CHOQUE ELÉTRICO — GERAÇÃO PRÓPRIA' (arte gerada no dossiê).",
            action_tab="homologacao",
            auto_check_source="plaque_ready",
        ),
    ]

    if requires_location_croqui:
        items.append(
            DeliveryRequirementSpec(
                code="croqui_localizacao",
                title="Croqui / Planta de Localização com Coordenadas Geográficas (Lat/Long)",
                category="documentacao_tecnica",
                requirement_level="obrigatorio",
                norm_ref=form_norm,
                description="Indicação da localização da UC com coordenadas geográficas (WGS-84/UTM) e ponto de conexão no poste/padrão (incluído no Memorial).",
                action_tab="homologacao",
                auto_check_source="coords_ready",
            )
        )

    if requires_visible_dsv:
        items.append(
            DeliveryRequirementSpec(
                code="seccionamento_visivel_dsv",
                title="Dispositivo de Seccionamento Visível CA (DSV) com Bloqueio LOTO",
                category="campo_vistoria",
                requirement_level="obrigatorio",
                norm_ref=form_norm,
                description="Chave seccionadora CA acessível e com travamento por cadeado (LOTO) especificada no Unifilar/Multifilar conforme exigência da distribuidora.",
                action_tab="cad",
                auto_check_source="cad_ready",
            )
        )

    items.extend(extra_items)

    items.extend(
        [
            DeliveryRequirementSpec(
                code="lista_rateio",
                title="Lista de Rateio de Créditos (Autoconsumo Remoto / Múltiplas UCs)",
                category="documentos_cliente",
                requirement_level="condicional",
                norm_ref="Lei 14.300/2022 · REN ANEEL 1.000/2021",
                description="Obrigatória somente se houver compensação em outras UCs da mesma titularidade/concessionária (percentuais devem somar 100%).",
                action_tab="homologacao",
                auto_check_source="credit_allocation_if_remote",
            ),
            DeliveryRequirementSpec(
                code="protocolo_portal",
                title=f"Protocolo Digital e Acompanhamento no {portal_name}",
                category="protocolo",
                requirement_level="obrigatorio",
                norm_ref="ANEEL REN 1.000/2021 (Arts. 64 e 91)",
                description="Submeter o Dossiê (.ZIP ou PDF Único) no portal da concessionária, registrar o número de protocolo e acompanhar orçamento e vistoria.",
                action_tab="homologacao",
                auto_check_source="manual_only",
            ),
        ]
    )
    return tuple(items)


# ======================================================================================
# CONSTRUTORES POR GRUPO ECONÔMICO / NORMA TÉCNICA OFICIAL BRASILEIRA
# ======================================================================================

def _make_cpfl(
    key: str,
    short: str,
    display: str,
    states: tuple[str, ...],
    region: str,
    hsp: float,
    v_tri: int,
    tariff: float,
    cnpj_prefix: str,
    keywords: tuple[str, ...],
    portal_url: str = "https://www.cpfl.com.br/geracao-distribuida",
) -> ConcessionariaCadRule:
    return ConcessionariaCadRule(
        utility_key=key,
        short_name=short,
        display_name=display,
        group_name="Grupo CPFL Energia",
        states=states,
        region=region,
        aneel_type="Concessionária",
        norm_code="GED 15303 / GED 13",
        norm_title="Conexão de Micro e Minigeração Distribuída sob Sistema de Compensação (CPFL / RGE)",
        stamp_header=f"DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA ({short.upper()} · GED 15303)",
        stamp_layout="CPFL_GED15303",
        default_sheet="A3",
        meter_label=f"MEDIDOR BIDIRECIONAL\nELETRÔNICO ({short.upper()})",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO GED 13",
        entrance_pattern_label=f"PADRÃO DE ENTRADA {short.upper()} (GED 13)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA GED 15303 (250x180mm): CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            f"1. PARALELISMO PERMANENTE ({short} · GED 15303): Sistema em paralelismo permanente com a rede BT, dotado de proteção anti-ilhamento certificada (NBR IEC 62116 / Portaria INMETRO 140/2022).",
            "2. PLACA DE ADVERTÊNCIA: Instalar placa rígida indelével (250x180mm) junto ao padrão de entrada/medição com os dizeres: 'CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA'.",
            "3. MEDIÇÃO BIDIRECIONAL (GED 13): Padrão de entrada adequado para medição bidirecional eletrônica CPFL/RGE, com disjuntor termomagnético geral e aterramento interligado (R <= 10 Ohms).",
            "4. NORMAS APLICÁVEIS: GED 15303, GED 13, ABNT NBR 5410, ABNT NBR 16690, ABNT NBR 16612, PRODIST Módulo 3, REN ANEEL 1.000/2021 (1.059/2023) e Lei 14.300/2022.",
        ),
        hsp=hsp,
        v_mono=220,
        v_tri=v_tri,
        default_tariff_brl_kwh=tariff,
        fio_b_share=0.28,
        portal_name="Portal Projetos Particulares CPFL / RGE",
        portal_url=portal_url,
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Exige selo padrão CPFL/GED 15303 com potência CC/CA, dados do inversor (INMETRO), proteção CA, disjuntor do padrão GED 13, medidor bidirecional e nota de paralelismo permanente.",
        diagram_multifilar_note="Representação completa dos polos CC (+/-/PE), String Box com DPS Classe II CC, inversor, fases CA (L1/L2/L3), Neutro, PE/BEP, disjuntor multipolar e medidor bidirecional.",
        delivery_requirements=_build_deliveries(
            form_title="Formulário de Solicitação de Acesso CPFL (Anexo E — GED 15303)",
            form_norm="GED 15303 · Cartilha GD CPFL",
            form_desc="Anexo E preenchido e assinado pelo titular ou procurador + dados técnicos do inversor e módulos.",
            diagram_title="Diagrama Unifilar Padrão CPFL (GED 15303 / GED 13)",
            diagram_norm="GED 15303 · ABNT NBR 16690",
            diagram_desc="Unifilar com selo CPFL, indicação do padrão GED 13, proteção CA, medidor bidirecional e placa 250x180mm.",
            portal_name="Portal Projetos Particulares CPFL / RGE",
            extra_items=(
                DeliveryRequirementSpec(
                    code="cpfl_anexo_g",
                    title="Anexo G — Termo de Adesão / Rateio (quando aplicável)",
                    category="documentos_cliente",
                    requirement_level="condicional",
                    norm_ref="GED 15303 · CPFL",
                    description="Necessário em geração compartilhada, consórcio, cooperativa ou condomínio (EMUC).",
                    action_tab="homologacao",
                    auto_check_source="credit_allocation_if_remote",
                ),
            ),
        ),
        keywords=keywords,
        cnpj_prefix=cnpj_prefix,
    )


def _make_enel(
    key: str,
    short: str,
    display: str,
    states: tuple[str, ...],
    region: str,
    hsp: float,
    v_tri: int,
    tariff: float,
    cnpj_prefix: str,
    keywords: tuple[str, ...],
    portal_url: str = "https://www.enel.com.br/pt-saopaulo/Para_Voce/geracao-distribuida.html",
) -> ConcessionariaCadRule:
    return ConcessionariaCadRule(
        utility_key=key,
        short_name=short,
        display_name=display,
        group_name="Grupo Enel Brasil",
        states=states,
        region=region,
        aneel_type="Concessionária",
        norm_code="GRI-EDBR-CNC-GRI-0005 / NT-6.012",
        norm_title="Conexão de Micro e Minigeração Distribuída à Rede de Distribuição Enel Brasil",
        stamp_header=f"DIAGRAMA ELÉTRICO — MICROGERAÇÃO ON-GRID ({short.upper()} · GRI-0005)",
        stamp_layout="ENEL_PADRAO",
        default_sheet="A3",
        meter_label=f"MEDIDOR BIDIRECIONAL\nPADRÃO {short.upper()}",
        main_breaker_label="DISJUNTOR GERAL\nCAIXA ENEL",
        entrance_pattern_label=f"PADRÃO DE ENTRADA {short.upper()} (BT)",
        requires_visible_ac_disconnect=True,
        visible_disconnect_label="SECCIONADORA VISÍVEL CA\n(BLOQUEIO LOTO)",
        warning_plaque_text="PLACA SINALIZAÇÃO ENEL: ATENÇÃO - SISTEMA FOTOVOLTAICO CONECTADO À REDE (DUPLA ALIMENTAÇÃO)",
        mandatory_notes=(
            f"1. PROTEÇÃO ANTI-ILHAMENTO ({short}): Inversor interativo com funções ANSI 27/59/81O/81U e anti-ilhamento ativo conforme ABNT NBR IEC 62116, IEEE 1547 e registro ativo INMETRO.",
            "2. SECCIONAMENTO VISÍVEL (DSV): Dispositivo de seccionamento CA acessível com bloqueio mecânico (cadeado/LOTO) conforme critério técnico vigente da Enel Distribuição.",
            "3. SINALIZAÇÃO E ATERRAMENTO: Fixar etiqueta/placa indelével de dupla alimentação no QGBT e na caixa de medição; equipotencialização completa das massas metálicas conforme ABNT NBR 5410.",
            "4. CONFORMIDADE NORMATIVA: GRI-EDBR-CNC-GRI-0005, ABNT NBR 5410, ABNT NBR 16690, PRODIST Módulo 3, REN ANEEL 1.000/2021 e Lei 14.300/2022.",
        ),
        hsp=hsp,
        v_mono=220,
        v_tri=v_tri,
        default_tariff_brl_kwh=tariff,
        fio_b_share=0.29,
        portal_name=f"Portal GD {short}",
        portal_url=portal_url,
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Selo Enel Brasil (GRI-0005) destacando proteção anti-ilhamento, dispositivo de seccionamento visível (DSV/LOTO) quando aplicável, disjuntor CA e padrão de medição Enel.",
        diagram_multifilar_note="Esquema multifilar detalhando todos os condutores CC/CA, ligação do DSV multipolar com travamento LOTO, DPS Classe II CC/CA e equipotencialização BEP.",
        delivery_requirements=_build_deliveries(
            form_title=f"Formulário de Solicitação de Acesso {short} (Anexo GRI-0005)",
            form_norm="GRI-EDBR-CNC-GRI-0005 · Enel",
            form_desc="Formulário oficial Enel com nº da instalação/cliente, coordenadas e características técnicas da microgeração.",
            diagram_title=f"Diagrama Unifilar Padrão {short} (com DSV / LOTO)",
            diagram_norm="GRI-EDBR-CNC-GRI-0005 · ABNT NBR 16690",
            diagram_desc="Diagrama unifilar completo com selo Enel, identificação de cabos, proteções, anti-ilhamento e seccionamento visível CA.",
            portal_name=f"Portal GD {short}",
            requires_visible_dsv=True,
        ),
        keywords=keywords,
        cnpj_prefix=cnpj_prefix,
    )


def _make_equatorial(
    key: str,
    short: str,
    display: str,
    states: tuple[str, ...],
    region: str,
    hsp: float,
    v_tri: int,
    tariff: float,
    cnpj_prefix: str,
    keywords: tuple[str, ...],
    portal_url: str = "https://www.equatorialenergia.com.br/",
) -> ConcessionariaCadRule:
    return ConcessionariaCadRule(
        utility_key=key,
        short_name=short,
        display_name=display,
        group_name="Grupo Equatorial Energia",
        states=states,
        region=region,
        aneel_type="Concessionária",
        norm_code="NT.00020.EQTL",
        norm_title="Conexão de Micro e Minigeração Distribuída ao Sistema de Distribuição (Grupo Equatorial)",
        stamp_header=f"DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA ({short.upper()} · NT.00020.EQTL)",
        stamp_layout="EQUATORIAL_NT00020",
        default_sheet="A3",
        meter_label=f"MEDIDOR BIDIRECIONAL\n{short.upper()}",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO NT.00001",
        entrance_pattern_label=f"PADRÃO DE ENTRADA {short.upper()} (NT.00001.EQTL)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA NT.00020.EQTL: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            f"1. NORMA EQUATORIAL NT.00020.EQTL ({short}): Conexão de microgeração distribuída em baixa tensão conforme NT.00020.EQTL e padrão de entrada NT.00001.EQTL.",
            "2. PROTEÇÃO ANTI-ILHAMENTO: Inversor homologado INMETRO (Portaria 140/2022) com desconexão automática em falta de rede (NBR IEC 62116).",
            "3. SINALIZAÇÃO E COORDENADAS: Instalar placa de advertência permanente na caixa de medição; informar coordenadas geográficas (WGS-84) no memorial/croqui.",
            "4. REGULAÇÃO: ABNT NBR 5410, ABNT NBR 16690, PRODIST Módulo 3, REN ANEEL 1.000/2021 e Lei nº 14.300/2022.",
        ),
        hsp=hsp,
        v_mono=220,
        v_tri=v_tri,
        default_tariff_brl_kwh=tariff,
        fio_b_share=0.33,
        portal_name=f"Portal GD {short} (Equatorial)",
        portal_url=portal_url,
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Padrão unificado Equatorial NT.00020.EQTL exigindo especificação completa de módulos, inversor, proteções CC/CA, padrão NT.00001 e aterramento.",
        diagram_multifilar_note="Detalhamento multifilar completo (+CC/-CC/PE e fases CA/N/PE), barramentos QGBT/BEP e esquema do padrão de medição bidirecional Equatorial.",
        delivery_requirements=_build_deliveries(
            form_title=f"Formulário de Solicitação de Acesso {short} (Anexo I — NT.00020.EQTL)",
            form_norm="NT.00020.EQTL · Grupo Equatorial",
            form_desc="Formulário padrão Equatorial com conta contrato/UC, dados do acessante, inversor, módulos e coordenadas.",
            diagram_title=f"Diagrama Unifilar Padrão {short} (NT.00020.EQTL)",
            diagram_norm="NT.00020.EQTL · ABNT NBR 16690",
            diagram_desc="Diagrama unifilar com selo técnico Equatorial, potências CC/CA, seções de condutores e proteção geral.",
            portal_name=f"Portal GD {short} (Equatorial)",
            requires_location_croqui=True,
        ),
        keywords=keywords,
        cnpj_prefix=cnpj_prefix,
    )


def _make_neoenergia(
    key: str,
    short: str,
    display: str,
    states: tuple[str, ...],
    region: str,
    hsp: float,
    v_tri: int,
    tariff: float,
    cnpj_prefix: str,
    keywords: tuple[str, ...],
    portal_url: str = "https://www.neoenergia.com/",
) -> ConcessionariaCadRule:
    return ConcessionariaCadRule(
        utility_key=key,
        short_name=short,
        display_name=display,
        group_name="Grupo Neoenergia",
        states=states,
        region=region,
        aneel_type="Concessionária",
        norm_code="DIS-NOR-031 / DIS-NOR-030",
        norm_title="Conexão de Microgeradores ao Sistema de Distribuição (Grupo Neoenergia)",
        stamp_header=f"DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA ({short.upper()} · DIS-NOR-031)",
        stamp_layout="NEOENERGIA_DISNOR031",
        default_sheet="A3",
        meter_label=f"MEDIDOR BIDIRECIONAL\n{short.upper()}",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO DIS-NOR-030",
        entrance_pattern_label=f"PADRÃO DE ENTRADA {short.upper()} (DIS-NOR-030)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA DIS-NOR-031: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            f"1. NORMA NEOENERGIA DIS-NOR-031 ({short}): Conexão de microgeração distribuída (<= 75 kW) conforme norma unificada DIS-NOR-031 e padrão de entrada BT DIS-NOR-030.",
            "2. ANTI-ILHAMENTO E INMETRO: Inversor com registro ativo INMETRO (Portaria 140/2022) e proteção contra ilhamento segundo ABNT NBR IEC 62116.",
            "3. SINALIZAÇÃO E PROTEÇÕES: Placa de advertência no ponto de medição, DPS Classe II CC/CA e aterramento equipotencializado conforme ABNT NBR 5410 e NBR 16690.",
            "4. REGULAÇÃO: PRODIST Módulo 3, REN ANEEL 1.000/2021 (1.059/2023) e Lei Federal nº 14.300/2022.",
        ),
        hsp=hsp,
        v_mono=220,
        v_tri=v_tri,
        default_tariff_brl_kwh=tariff,
        fio_b_share=0.30,
        portal_name=f"Portal do Integrador {short}",
        portal_url=portal_url,
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Modelo unificado Neoenergia DIS-NOR-031 contemplando padrão BT DIS-NOR-030, proteção geral, inversor homologado, strings FV e nota de paralelismo.",
        diagram_multifilar_note="Diagrama multifilar com todas as fases, neutro, aterramento PE/BEP, DPS Classe II CC/CA e cabeamento solar NBR 16612.",
        delivery_requirements=_build_deliveries(
            form_title=f"Formulário de Solicitação de Acesso {short} (DIS-NOR-031)",
            form_norm="DIS-NOR-031 · Grupo Neoenergia",
            form_desc="Formulário digital/Anexo da DIS-NOR-031 com conta contrato, potência instalada e modalidade de compensação.",
            diagram_title=f"Diagrama Unifilar Padrão {short} (DIS-NOR-031)",
            diagram_norm="DIS-NOR-031 · ABNT NBR 16690",
            diagram_desc="Unifilar técnico assinado pelo RT com selo Neoenergia, dados dos módulos/inversor e padrão DIS-NOR-030.",
            portal_name=f"Portal do Integrador {short}",
        ),
        keywords=keywords,
        cnpj_prefix=cnpj_prefix,
    )


def _make_energisa(
    key: str,
    short: str,
    display: str,
    states: tuple[str, ...],
    region: str,
    hsp: float,
    v_tri: int,
    tariff: float,
    cnpj_prefix: str,
    keywords: tuple[str, ...],
    portal_url: str = "https://www.energisa.com.br/",
) -> ConcessionariaCadRule:
    return ConcessionariaCadRule(
        utility_key=key,
        short_name=short,
        display_name=display,
        group_name="Grupo Energisa",
        states=states,
        region=region,
        aneel_type="Concessionária",
        norm_code="NDU 013 / NDU 001",
        norm_title="Critérios para Acesso de Micro e Minigeração Distribuída em Baixa Tensão (Grupo Energisa)",
        stamp_header=f"DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA ({short.upper()} · NDU 013)",
        stamp_layout="ENERGISA_NDU013",
        default_sheet="A3",
        meter_label=f"MEDIDOR BIDIRECIONAL\n{short.upper()}",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO NDU 001",
        entrance_pattern_label=f"PADRÃO DE ENTRADA {short.upper()} (NDU 001)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA NDU 013: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            f"1. NORMA ENERGISA NDU 013 ({short}): Projeto elaborado conforme NDU 013 (Critérios para Conexão de Micro e Minigeração Distribuída em BT) e NDU 001.",
            "2. PROTEÇÃO ANTI-ILHAMENTO: Inversor homologado INMETRO (Portaria 140/2022) com desconexão automática em ausência de tensão ou anomalia de frequência.",
            "3. PLACA DE ADVERTÊNCIA E ATERRAMENTO: Sinalização indelével na caixa de medição e aterramento equipotencializado atendendo ABNT NBR 5410 e NBR 16690.",
            "4. REGULAÇÃO FEDERAL: PRODIST Módulo 3, REN ANEEL 1.000/2021 e Lei nº 14.300/2022.",
        ),
        hsp=hsp,
        v_mono=220,
        v_tri=v_tri,
        default_tariff_brl_kwh=tariff,
        fio_b_share=0.32,
        portal_name=f"Portal GD {short} (Energisa)",
        portal_url=portal_url,
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Modelo unificado Energisa NDU 013 com selo técnico, dados da UC, inversor, módulos, proteção CA/CC e padrão de entrada NDU 001.",
        diagram_multifilar_note="Esquema multifilar detalhado das ligações CC (+/-/PE) e CA (fases, neutro, PE/BEP) para execução em campo e vistoria Energisa.",
        delivery_requirements=_build_deliveries(
            form_title=f"Formulário de Solicitação de Acesso {short} (Anexo I — NDU 013)",
            form_norm="NDU 013 · Grupo Energisa",
            form_desc="Formulário NDU 013 com nº da UC, coordenadas geográficas, dados de geração e assinatura do titular/procurador.",
            diagram_title=f"Diagrama Unifilar Padrão {short} (NDU 013 / NDU 001)",
            diagram_norm="NDU 013 · ABNT NBR 16690",
            diagram_desc="Diagrama unifilar conforme anexos orientativos da NDU 013 contendo proteções, cabeamento e medição bidirecional.",
            portal_name=f"Portal GD {short} (Energisa)",
        ),
        keywords=keywords,
        cnpj_prefix=cnpj_prefix,
    )


def _make_edp(
    key: str,
    short: str,
    display: str,
    states: tuple[str, ...],
    hsp: float,
    tariff: float,
    cnpj_prefix: str,
    keywords: tuple[str, ...],
) -> ConcessionariaCadRule:
    return ConcessionariaCadRule(
        utility_key=key,
        short_name=short,
        display_name=display,
        group_name="Grupo EDP Brasil",
        states=states,
        region="SE",
        aneel_type="Concessionária",
        norm_code="PT.DT.PDN.03.10.002 / PT.DT.PDN.00059",
        norm_title="Conexão de Microgeração Distribuída ao Sistema de Distribuição BT (EDP Brasil)",
        stamp_header=f"DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA ({short.upper()} · PT.DT.PDN)",
        stamp_layout="EDP_PDN",
        default_sheet="A3",
        meter_label=f"MEDIDOR BIDIRECIONAL\n{short.upper()}",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO EDP",
        entrance_pattern_label=f"PADRÃO DE ENTRADA {short.upper()} (PT.DT.PDN)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA EDP: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            f"1. NORMA EDP ({short}): Projeto conforme PT.DT.PDN.03.10.002 / PT.DT.PDN.00059 para conexão de microgeração distribuída em BT.",
            "2. PROTEÇÃO E ANTI-ILHAMENTO: Inversor com registro INMETRO (Portaria 140/2022) e desconexão automática conforme ABNT NBR IEC 62116.",
            "3. SINALIZAÇÃO E ATERRAMENTO: Placa de advertência no padrão de entrada EDP e aterramento equipotencializado conforme NBR 5410 e NBR 16690.",
            "4. REGULAÇÃO: PRODIST Módulo 3, REN ANEEL 1.000/2021 e Lei nº 14.300/2022.",
        ),
        hsp=hsp,
        v_mono=220,
        v_tri=220,
        default_tariff_brl_kwh=tariff,
        fio_b_share=0.29,
        portal_name=f"EDP Online — Portal GD ({short})",
        portal_url="https://www.edp.com.br/",
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Modelo EDP PT.DT.PDN com identificação da instalação, disjuntor de entrada, proteções CC/CA, inversor homologado e aterramento.",
        diagram_multifilar_note="Diagrama multifilar completo com condutores individuais CC/CA, DPS Classe II e esquema do padrão de medição EDP.",
        delivery_requirements=_build_deliveries(
            form_title=f"Formulário de Acesso GD {short} (PT.DT.PDN.00059)",
            form_norm="PT.DT.PDN.03.10.002 · EDP Brasil",
            form_desc="Formulário digital de solicitação de acesso no EDP Online com dados da instalação, inversor e módulos.",
            diagram_title=f"Diagrama Unifilar Padrão {short} (PT.DT.PDN)",
            diagram_norm="PT.DT.PDN.03.10.002 · ABNT NBR 16690",
            diagram_desc="Unifilar assinado pelo RT com especificação das proteções, cabos, padrão de entrada e carimbo EDP.",
            portal_name=f"EDP Online — Portal GD ({short})",
        ),
        keywords=keywords,
        cnpj_prefix=cnpj_prefix,
    )


def _make_regional_utility(
    *,
    key: str,
    short: str,
    display: str,
    group_name: str,
    states: tuple[str, ...],
    region: str,
    aneel_type: Literal["Concessionária", "Permissionária"],
    norm_code: str,
    norm_title: str,
    hsp: float,
    v_mono: int,
    v_tri: int,
    tariff: float,
    fio_b: float,
    portal_name: str,
    portal_url: str,
    keywords: tuple[str, ...],
    cnpj_prefix: str = "",
    stamp_layout: str = "ABNT_PADRAO",
    requires_visible_dsv: bool = False,
) -> ConcessionariaCadRule:
    return ConcessionariaCadRule(
        utility_key=key,
        short_name=short,
        display_name=display,
        group_name=group_name,
        states=states,
        region=region,
        aneel_type=aneel_type,
        norm_code=norm_code,
        norm_title=norm_title,
        stamp_header=f"DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA ({short.upper()} · {norm_code.split('/')[0].strip()})",
        stamp_layout=stamp_layout,
        default_sheet="A3",
        meter_label=f"MEDIDOR BIDIRECIONAL\n{short.upper()}",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO DE ENTRADA",
        entrance_pattern_label=f"PADRÃO DE ENTRADA {short.upper()} (BT)",
        requires_visible_ac_disconnect=requires_visible_dsv,
        visible_disconnect_label="SECCIONADORA VISÍVEL CA" if requires_visible_dsv else "SECCIONAMENTO CA",
        warning_plaque_text=f"PLACA ADVERTÊNCIA {short.upper()}: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            f"1. NORMA APLICÁVEL ({short}): Microgeração distribuída projetada em conformidade com {norm_code}, ABNT NBR 16690 e ABNT NBR 5410.",
            "2. PROTEÇÃO ANTI-ILHAMENTO: Inversor interativo com registro ativo no INMETRO (Portaria 140/2022) e anti-ilhamento conforme ABNT NBR IEC 62116.",
            "3. SINALIZAÇÃO E ATERRAMENTO: Instalar placa de advertência permanente no padrão de medição e equipotencializar massas metálicas ao BEP.",
            "4. REGULAÇÃO FEDERAL: Atendimento integral ao PRODIST Módulo 3, REN ANEEL 1.000/2021 (1.059/2023) e Lei Federal nº 14.300/2022.",
        ),
        hsp=hsp,
        v_mono=v_mono,
        v_tri=v_tri,
        default_tariff_brl_kwh=tariff,
        fio_b_share=fio_b,
        portal_name=portal_name,
        portal_url=portal_url,
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note=f"Unifilar em padrão ABNT NBR 16690 / NBR 5444 adaptado à {short} ({norm_code}), com carimbo técnico completo e notas normativas.",
        diagram_multifilar_note=f"Multifilar completo ABNT NBR 5410 / IEC 60617 para {short}, exibindo todos os condutores CC/CA, polos dos disjuntores, DPS e aterramento.",
        delivery_requirements=_build_deliveries(
            form_title=f"Formulário de Solicitação de Acesso — {short} ({norm_code.split('/')[0].strip()})",
            form_norm=f"{norm_code} · ANEEL REN 1.000/2021",
            form_desc=f"Formulário padrão de orçamento de conexão da {short} (ou Anexo padrão ANEEL/PRODIST Módulo 3).",
            diagram_title=f"Diagrama Unifilar Padrão ABNT / {short}",
            diagram_norm=f"{norm_code} · ABNT NBR 16690",
            diagram_desc=f"Diagrama unifilar com carimbo técnico preenchido para {short}, proteções CC/CA, cabos e medidor bidirecional.",
            portal_name=portal_name,
            requires_visible_dsv=requires_visible_dsv,
        ),
        keywords=keywords,
        cnpj_prefix=cnpj_prefix,
    )


# ======================================================================================
# REGISTRO SINCRONIZADO DE TODAS AS CONCESSIONÁRIAS DO BRASIL (27 UFs) + PERMISSIONÁRIAS
# ======================================================================================

_ALL_UTILITIES_LIST: list[ConcessionariaCadRule] = [
    # 1. GRUPO CPFL ENERGIA (4 concessionárias)
    _make_cpfl(
        "CPFL Paulista", "CPFL Paulista", "CPFL Paulista — Cia. Paulista de Força e Luz",
        ("SP",), "SE", 4.88, 220, 0.91, "33050196",
        ("cpfl paulista", "companhia paulista de forca e luz", "cpfl"),
    ),
    _make_cpfl(
        "CPFL Piratininga", "CPFL Piratininga", "CPFL Piratininga — Cia. Piratininga de Força e Luz",
        ("SP",), "SE", 4.86, 220, 0.92, "04172213",
        ("cpfl piratininga", "piratininga"),
    ),
    _make_cpfl(
        "CPFL Santa Cruz", "CPFL Santa Cruz", "CPFL Santa Cruz — Cia. Luz e Força Santa Cruz",
        ("SP", "PR", "MG"), "SE", 5.06, 220, 0.93, "53859112",
        ("cpfl santa cruz", "santa cruz energia", "luz e forca santa cruz"),
    ),
    _make_cpfl(
        "RGE Sul", "RGE Sul", "RGE Sul Distribuidora de Energia S.A. (Grupo CPFL)",
        ("RS",), "S", 4.66, 380, 0.90, "02016440",
        ("rge sul", "rge distribuidora", "rio grande energia"),
        portal_url="https://www.rge-rs.com.br/",
    ),

    # 2. GRUPO ENEL BRASIL (3 concessionárias)
    _make_enel(
        "Enel SP", "Enel SP", "Enel Distribuição São Paulo (antiga Eletropaulo)",
        ("SP",), "SE", 4.68, 220, 0.93, "61695227",
        ("enel sp", "enel distribuicao sao paulo", "eletropaulo", "enel sao paulo"),
        portal_url="https://www.enel.com.br/pt-saopaulo.html",
    ),
    _make_enel(
        "Enel RJ", "Enel RJ", "Enel Distribuição Rio (antiga Ampla)",
        ("RJ",), "SE", 4.94, 220, 1.02, "33050071",
        ("enel rj", "enel distribuicao rio", "ampla energia", "enel rio"),
        portal_url="https://www.enel.com.br/pt-rio.html",
    ),
    _make_enel(
        "Enel CE", "Enel CE", "Enel Distribuição Ceará (antiga Coelce)",
        ("CE",), "NE", 5.76, 380, 0.98, "07047251",
        ("enel ce", "enel distribuicao ceara", "coelce", "enel ceara"),
        portal_url="https://www.enel.com.br/pt-ceara.html",
    ),

    # 3. CEMIG (MG)
    ConcessionariaCadRule(
        utility_key="Cemig-D",
        short_name="Cemig-D",
        display_name="Cemig Distribuição S.A.",
        group_name="Cemig",
        states=("MG",),
        region="SE",
        aneel_type="Concessionária",
        norm_code="ND 5.30 / ND 5.1 / ND 5.2",
        norm_title="Requisitos para a Conexão de Geração Distribuída ao Sistema de Distribuição Cemig D (BT)",
        stamp_header="DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA (CEMIG ND 5.30)",
        stamp_layout="CEMIG_ND530",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nCEMIG (CAIXA CM)",
        main_breaker_label="DPG — DISJUNTOR DE\nPROTEÇÃO GERAL (ND 5.1)",
        entrance_pattern_label="PADRÃO DE ENTRADA CEMIG (CAIXA CM - ND 5.1)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA ND 5.30: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA CEMIG ND 5.30: Conexão de microgeração distribuída em baixa tensão conforme ND 5.30 (Rev. vigente) e padrão de entrada ND 5.1 / ND 5.2.",
            "2. DISJUNTOR DE PROTEÇÃO GERAL (DPG): Disjuntor termomagnético no padrão de entrada (Caixa CM) coordenado com o disjuntor de proteção CA do inversor fotovoltaico.",
            "3. PROTEÇÃO DE INTERFACE: Inversor certificado INMETRO (Portaria 140/2022) com funções ANSI 27/59/81U/81O e anti-ilhamento (NBR IEC 62116).",
            "4. SINALIZAÇÃO E ATERRAMENTO: Placa de advertência ND 5.30 junto à caixa de medição CM e malha de aterramento conforme ND 5.1, ABNT NBR 5410 e ABNT NBR 16690.",
        ),
        hsp=5.34,
        v_mono=220,
        v_tri=220,
        default_tariff_brl_kwh=0.98,
        fio_b_share=0.31,
        portal_name="Portal APRWEB / Cemig Atende GD",
        portal_url="https://www.cemig.com.br/geracao-distribuida/",
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Selo técnico Cemig ND 5.30 exigindo nomenclatura DPG (Disjuntor de Proteção Geral), Caixa CM (ND 5.1), ramal de ligação, inversor homologado e placa de advertência.",
        diagram_multifilar_note="Multifilar completo com ligação das fases, neutro e aterramento na Caixa CM / DPG, proteções CC/CA e barramentos conforme ND 5.30 e NBR 5410.",
        delivery_requirements=_build_deliveries(
            form_title="Formulário de Solicitação de Acesso Cemig (ND 5.30 / APRWEB)",
            form_norm="ND 5.30 · Cemig-D",
            form_desc="Formulário ND 5.30 preenchido no portal APRWEB com nº da instalação, carga instalada e dados dos inversores/módulos.",
            diagram_title="Diagrama Unifilar Básico/Completo Padrão Cemig (ND 5.30)",
            diagram_norm="ND 5.30 · ND 5.1 · ABNT NBR 16690",
            diagram_desc="Diagrama unifilar com indicação explícita do DPG, Caixa CM (ND 5.1), cabos, proteções CC/CA e carimbo Cemig.",
            portal_name="Portal APRWEB / Cemig Atende GD",
            requires_location_croqui=True,
        ),
        keywords=("cemig", "cemig d", "cemig distribuicao", "companhia energetica de minas"),
        cnpj_prefix="06981180",
    ),

    # 4. GRUPO EQUATORIAL ENERGIA (7 concessionárias)
    _make_equatorial(
        "Equatorial PA", "Equatorial PA", "Equatorial Pará Distribuidora de Energia S.A. (antiga Celpa)",
        ("PA",), "N", 4.96, 220, 1.04, "04895728",
        ("equatorial pa", "equatorial para", "celpa"),
        portal_url="https://pa.equatorialenergia.com.br/",
    ),
    _make_equatorial(
        "Equatorial MA", "Equatorial MA", "Equatorial Maranhão Distribuidora de Energia S.A. (antiga Cemar)",
        ("MA",), "NE", 5.48, 380, 0.99, "06272793",
        ("equatorial ma", "equatorial maranhao", "cemar"),
        portal_url="https://ma.equatorialenergia.com.br/",
    ),
    _make_equatorial(
        "Equatorial PI", "Equatorial PI", "Equatorial Piauí Distribuidora de Energia S.A. (antiga Cepisa)",
        ("PI",), "NE", 5.82, 380, 1.01, "06840748",
        ("equatorial pi", "equatorial piaui", "cepisa"),
        portal_url="https://pi.equatorialenergia.com.br/",
    ),
    _make_equatorial(
        "Equatorial AL", "Equatorial AL", "Equatorial Alagoas Distribuidora de Energia S.A. (antiga Ceal)",
        ("AL",), "NE", 5.56, 380, 0.98, "12272084",
        ("equatorial al", "equatorial alagoas", "ceal"),
        portal_url="https://al.equatorialenergia.com.br/",
    ),
    _make_equatorial(
        "Equatorial GO", "Equatorial GO", "Equatorial Goiás Distribuidora de Energia S.A. (antiga Enel GO / Celg)",
        ("GO",), "CO", 5.46, 380, 0.95, "01543032",
        ("equatorial go", "equatorial goias", "celg", "enel goias"),
        portal_url="https://go.equatorialenergia.com.br/",
    ),
    _make_equatorial(
        "Equatorial AP", "Equatorial AP (CEA)", "CEA Equatorial — Cia. de Eletricidade do Amapá",
        ("AP",), "N", 4.98, 220, 0.94, "05965546",
        ("equatorial ap", "equatorial amapa", "cea equatorial", "eletricidade do amapa"),
        portal_url="https://ap.equatorialenergia.com.br/",
    ),
    _make_equatorial(
        "CEEE Equatorial", "CEEE Equatorial", "CEEE Equatorial — Cia. Estadual de Distribuição de Energia Elétrica (RS)",
        ("RS",), "S", 4.64, 220, 0.92, "08467115",
        ("ceee equatorial", "ceee d", "ceee"),
        portal_url="https://ceee.equatorialenergia.com.br/",
    ),

    # 5. GRUPO NEOENERGIA (5 concessionárias)
    _make_neoenergia(
        "Neoenergia Coelba", "Neoenergia Coelba", "Neoenergia Coelba — Cia. de Eletricidade do Estado da Bahia",
        ("BA",), "NE", 5.72, 220, 0.97, "15139629",
        ("neoenergia coelba", "coelba", "eletricidade do estado da bahia"),
        portal_url="https://www.neoenergia.com/web/bahia",
    ),
    _make_neoenergia(
        "Neoenergia Celpe", "Neoenergia Celpe", "Neoenergia Pernambuco (Celpe)",
        ("PE",), "NE", 5.68, 380, 0.99, "10835932",
        ("neoenergia celpe", "neoenergia pernambuco", "celpe"),
        portal_url="https://www.neoenergia.com/web/pernambuco",
    ),
    _make_neoenergia(
        "Neoenergia Cosern", "Neoenergia Cosern", "Neoenergia Cosern — Cia. Energética do Rio Grande do Norte",
        ("RN",), "NE", 5.84, 380, 0.96, "08324196",
        ("neoenergia cosern", "cosern"),
        portal_url="https://www.neoenergia.com/web/rn",
    ),
    _make_neoenergia(
        "Neoenergia Elektro", "Neoenergia Elektro", "Neoenergia Elektro — Elektro Redes S.A.",
        ("SP", "MS"), "SE", 5.04, 220, 0.93, "02328280",
        ("neoenergia elektro", "elektro", "elektro redes"),
        portal_url="https://www.neoenergia.com/web/sp",
    ),
    _make_neoenergia(
        "Neoenergia Brasília", "Neoenergia Brasília", "Neoenergia Distribuição Brasília (antiga CEB-D)",
        ("DF",), "CO", 5.42, 380, 0.91, "07522669",
        ("neoenergia brasilia", "ceb distribuicao", "ceb d"),
        portal_url="https://www.neoenergia.com/web/brasilia",
    ),

    # 6. GRUPO ENERGISA (10 concessionárias — inclui Nova Friburgo incorporada à Minas Rio)
    _make_energisa(
        "Energisa Minas Rio", "Energisa Minas Rio", "Energisa Minas Rio — Distribuidora de Energia S.A. (incl. Nova Friburgo)",
        ("MG", "RJ", "SP"), "SE", 5.08, 220, 0.97, "19527639",
        ("energisa minas rio", "energisa minas gerais", "energisa nova friburgo", "cataguazes leopoldina"),
    ),
    _make_energisa(
        "Energisa MT", "Energisa MT", "Energisa Mato Grosso — Distribuidora de Energia S.A.",
        ("MT",), "CO", 5.38, 220, 1.02, "03467321",
        ("energisa mt", "energisa mato grosso", "cemat"),
    ),
    _make_energisa(
        "Energisa MS", "Energisa MS", "Energisa Mato Grosso do Sul — Distribuidora de Energia S.A.",
        ("MS",), "CO", 5.32, 220, 0.99, "15413826",
        ("energisa ms", "energisa mato grosso do sul", "enersul"),
    ),
    _make_energisa(
        "Energisa PB", "Energisa PB", "Energisa Paraíba — Distribuidora de Energia S.A.",
        ("PB",), "NE", 5.78, 380, 0.95, "09095183",
        ("energisa pb", "energisa paraiba", "saelpa"),
    ),
    _make_energisa(
        "Energisa Borborema", "Energisa Borborema", "Energisa Borborema — Distribuidora de Energia S.A. (Campina Grande/PB)",
        ("PB",), "NE", 5.76, 380, 0.94, "08826596",
        ("energisa borborema", "celb", "borborema"),
    ),
    _make_energisa(
        "Energisa SE", "Energisa SE", "Energisa Sergipe — Distribuidora de Energia S.A.",
        ("SE",), "NE", 5.58, 220, 0.96, "13017462",
        ("energisa se", "energisa sergipe", "energipe"),
    ),
    _make_energisa(
        "Energisa TO", "Energisa TO", "Energisa Tocantins — Distribuidora de Energia S.A.",
        ("TO",), "N", 5.44, 380, 0.98, "25086034",
        ("energisa to", "energisa tocantins", "celtins"),
    ),
    _make_energisa(
        "Energisa Sul-Sudeste", "Energisa Sul-Sudeste", "Energisa Sul-Sudeste — Distribuidora de Energia S.A.",
        ("SP", "PR", "MG"), "SE", 5.06, 220, 0.94, "07282377",
        ("energisa sul sudeste", "energisa sp", "caiua", "ede vp", "bragantina"),
    ),
    _make_energisa(
        "Energisa RO", "Energisa RO", "Energisa Rondônia — Distribuidora de Energia S.A. (antiga Ceron)",
        ("RO",), "N", 4.92, 220, 0.97, "05914650",
        ("energisa ro", "energisa rondonia", "ceron"),
    ),
    _make_energisa(
        "Energisa AC", "Energisa AC", "Energisa Acre — Distribuidora de Energia S.A. (antiga Eletroacre)",
        ("AC",), "N", 4.78, 220, 0.99, "04065033",
        ("energisa ac", "energisa acre", "eletroacre"),
    ),

    # 7. COPEL (PR)
    ConcessionariaCadRule(
        utility_key="Copel-DIS",
        short_name="Copel-DIS",
        display_name="Copel Distribuição S.A.",
        group_name="Copel",
        states=("PR",),
        region="S",
        aneel_type="Concessionária",
        norm_code="NTC 905200 / NTC 901100",
        norm_title="Acesso de Micro e Minigeração Distribuída ao Sistema da Copel",
        stamp_header="DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA (COPEL NTC 905200)",
        stamp_layout="COPEL_NTC905200",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nCOPEL",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO NTC 901100",
        entrance_pattern_label="PADRÃO DE ENTRADA COPEL (NTC 901100)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA NTC 905200: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA COPEL NTC 905200: Microgeração distribuída em paralelismo permanente conforme NTC 905200 e padrão de entrada BT NTC 901100.",
            "2. PROTEÇÃO DE INTERFACE: Inversor registrado no INMETRO (Portaria 140/2022) com proteções 27/59/81O/81U e anti-ilhamento ABNT NBR IEC 62116.",
            "3. PLACA DE ADVERTÊNCIA E ATERRAMENTO: Instalar placa permanente junto à medição Copel; sistema de aterramento conforme NTC 901100, NBR 5410 e NBR 16690.",
            "4. CONFORMIDADE: PRODIST Módulo 3, REN ANEEL 1.000/2021 e Lei nº 14.300/2022.",
        ),
        hsp=4.72,
        v_mono=220,
        v_tri=220,
        default_tariff_brl_kwh=0.87,
        fio_b_share=0.27,
        portal_name="Copel Portal GD / Sistema SOL",
        portal_url="https://www.copel.com/site/copel-distribuicao/geracao-distribuida/",
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Selo padrão Copel NTC 905200 integrando padrão de entrada NTC 901100, proteção CA/CC, arranjo FV, inversor INMETRO e notas de paralelismo.",
        diagram_multifilar_note="Diagrama multifilar completo (CC + CA + PE) detalhando cada condutor, disjuntor multipolar e DPS conforme NBR 5410 e NTC 905200.",
        delivery_requirements=_build_deliveries(
            form_title="Solicitação de Acesso Copel (Portal SOL — NTC 905200)",
            form_norm="NTC 905200 · Copel-DIS",
            form_desc="Cadastro eletrônico no Portal SOL da Copel com nº da UC, coordenadas e ficha técnica do sistema.",
            diagram_title="Diagrama Unifilar Padrão Copel (NTC 905200 / NTC 901100)",
            diagram_norm="NTC 905200 · ABNT NBR 16690",
            diagram_desc="Diagrama unifilar completo com selo Copel, dados do inversor, disjuntor NTC 901100 e aterramento.",
            portal_name="Copel Portal GD / Sistema SOL",
        ),
        keywords=("copel", "copel dis", "copel distribuicao", "companhia paranaense de energia"),
        cnpj_prefix="04368898",
    ),

    # 8. CELESC (SC)
    ConcessionariaCadRule(
        utility_key="Celesc-DIS",
        short_name="Celesc-DIS",
        display_name="Celesc Distribuição S.A.",
        group_name="Celesc",
        states=("SC",),
        region="S",
        aneel_type="Concessionária",
        norm_code="I-432.0004 / I-321.0001 / E-321.0001",
        norm_title="Conexão de Micro e Minigeração Distribuída ao Sistema de Distribuição da Celesc",
        stamp_header="DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA (CELESC I-432.0004)",
        stamp_layout="CELESC_I432",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nCELESC",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO E-321.0001",
        entrance_pattern_label="PADRÃO DE ENTRADA CELESC (E-321.0001)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA CELESC: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA CELESC I-432.0004 / I-321.0001: Microgeração fotovoltaica projetada segundo Instrução Normativa I-432.0004 e Especificação de Padrão E-321.0001.",
            "2. PROTEÇÃO E QUALIDADE: Inversor com registro INMETRO (Portaria 140/2022), proteção anti-ilhamento (NBR IEC 62116) e coordenação com disjuntor geral BT Celesc.",
            "3. SINALIZAÇÃO E SEGURANÇA: Placa de advertência na caixa de medição/QGBT e aterramento conforme ABNT NBR 5410 e ABNT NBR 16690.",
            "4. REGULAÇÃO: PRODIST Módulo 3, REN ANEEL 1.000/2021 e Lei nº 14.300/2022.",
        ),
        hsp=4.55,
        v_mono=220,
        v_tri=380,
        default_tariff_brl_kwh=0.84,
        fio_b_share=0.26,
        portal_name="Celesc PEPWeb — Portal GD",
        portal_url="https://www.celesc.com.br/geracao-distribuida",
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Selo técnico Celesc (I-432.0004 / E-321.0001) compatível com rede 220/380V SC, incluindo strings, inversor INMETRO, DPS CC/CA e medição bidirecional.",
        diagram_multifilar_note="Esquema multifilar 220/380V completo com fases L1/L2/L3, neutro N, condutor PE/BEP e circuito CC dos arranjos FV.",
        delivery_requirements=_build_deliveries(
            form_title="Formulário de Acesso Celesc (PEPWeb — I-432.0004)",
            form_norm="I-432.0004 · Celesc-DIS",
            form_desc="Solicitação de acesso preenchida no PEPWeb Celesc com nº da UC, potência de geração e padrão E-321.0001.",
            diagram_title="Diagrama Unifilar Padrão Celesc (I-432.0004 / I-321.0001)",
            diagram_norm="I-432.0004 · ABNT NBR 16690",
            diagram_desc="Diagrama unifilar com selo Celesc, proteções, seção dos condutores e identificação da medição bidirecional.",
            portal_name="Celesc PEPWeb — Portal GD",
        ),
        keywords=("celesc", "celesc dis", "celesc distribuicao", "centrais eletricas de santa catarina"),
        cnpj_prefix="08336783",
    ),

    # 9. LIGHT (RJ)
    ConcessionariaCadRule(
        utility_key="Light",
        short_name="Light",
        display_name="Light Serviços de Eletricidade S.A. (RJ)",
        group_name="Light",
        states=("RJ",),
        region="SE",
        aneel_type="Concessionária",
        norm_code="DTE/DTP 01/2012 / RECON-BT",
        norm_title="Requisitos Técnicos para Conexão de Micro e Minigeração Distribuída — Light (RJ)",
        stamp_header="DIAGRAMA ELÉTRICO — MICROGERAÇÃO DISTRIBUÍDA (LIGHT · RECON-BT)",
        stamp_layout="LIGHT_RECON",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nLIGHT (RECON-BT)",
        main_breaker_label="DISJUNTOR GERAL\nCAIXA LIGHT (RECON-BT)",
        entrance_pattern_label="PADRÃO DE ENTRADA LIGHT (RECON-BT)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA LIGHT: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA LIGHT (DTE/DTP 01/2012 · RECON-BT): Microgeração distribuída em paralelismo permanente na rede BT da Light conforme RECON-BT vigente.",
            "2. PROTEÇÃO ANTI-ILHAMENTO: Inversor homologado INMETRO (Portaria 140/2022) com proteções ANSI 27/59/81O/81U e anti-ilhamento ABNT NBR IEC 62116.",
            "3. SINALIZAÇÃO E PONTO DE DERIVAÇÃO: Indicar claramente ponto de conexão no PC/QGBT, instalar placa de advertência e aterramento conforme NBR 5410 / NBR 16690.",
            "4. REGULAÇÃO: PRODIST Módulo 3, REN ANEEL 1.000/2021 e Lei nº 14.300/2022.",
        ),
        hsp=4.94,
        v_mono=220,
        v_tri=220,
        default_tariff_brl_kwh=1.05,
        fio_b_share=0.30,
        portal_name="Light Virtual — Portal GD",
        portal_url="https://www.light.com.br/",
        budget_deadline_days=15,
        inspection_deadline_days=7,
        diagram_unifilar_note="Modelo Light (RECON-BT / DTE-DTP 01/2012) indicando PC/Caixa de Medição Light, disjuntor geral, ponto de derivação, proteções CC/CA e inversor INMETRO.",
        diagram_multifilar_note="Diagrama multifilar detalhado das ligações CC/CA, neutro, terra/BEP e proteções no PC/QGBT padrão RECON-BT.",
        delivery_requirements=_build_deliveries(
            form_title="Formulário de Solicitação de Acesso Light (DTE/DTP · RECON-BT)",
            form_norm="DTE/DTP 01/2012 · RECON-BT Light",
            form_desc="Formulário oficial Light com nº da instalação/código do cliente, demanda do PC e especificações da usina.",
            diagram_title="Diagrama Unifilar Padrão Light (RECON-BT)",
            diagram_norm="RECON-BT · ABNT NBR 16690",
            diagram_desc="Diagrama unifilar completo com carimbo Light, indicação do PC, proteção CA/CC e aterramento.",
            portal_name="Light Virtual — Portal GD",
        ),
        keywords=("light", "light servicos de eletricidade", "light rj"),
        cnpj_prefix="60444437",
    ),

    # 10. GRUPO EDP BRASIL (2 concessionárias)
    _make_edp(
        "EDP SP", "EDP SP", "EDP São Paulo Distribuição de Energia S.A.",
        ("SP",), 4.86, 0.90, "02302100",
        ("edp sp", "edp sao paulo", "bandeirante energia"),
    ),
    _make_edp(
        "EDP ES", "EDP ES", "EDP Espírito Santo Distribuição de Energia S.A.",
        ("ES",), 5.18, 0.94, "28152650",
        ("edp es", "edp espirito santo", "escelsa"),
    ),

    # 11. REGIÃO NORTE — INDEPENDENTES (2 concessionárias)
    _make_regional_utility(
        key="Amazonas Energia",
        short="Amazonas Energia",
        display="Amazonas Energia S.A.",
        group_name="Independentes Norte",
        states=("AM",),
        region="N",
        aneel_type="Concessionária",
        norm_code="NDEE-03 / NTD-MMGD",
        norm_title="Norma Técnica de Micro e Minigeração Distribuída — Amazonas Energia",
        hsp=4.68, v_mono=220, v_tri=220, tariff=1.03, fio_b=0.33,
        portal_name="Portal GD Amazonas Energia",
        portal_url="https://www.amazonasenergia.com/",
        keywords=("amazonas energia", "eletrobras amazonas", "manaus energia"),
        cnpj_prefix="02341467",
    ),
    _make_regional_utility(
        key="Roraima Energia",
        short="Roraima Energia",
        display="Roraima Energia S.A.",
        group_name="Independentes Norte",
        states=("RR",),
        region="N",
        aneel_type="Concessionária",
        norm_code="NTD-MMGD / NT-BT RR",
        norm_title="Norma Técnica de Acesso de Micro e Minigeração Distribuída — Roraima Energia",
        hsp=5.16, v_mono=220, v_tri=220, tariff=0.96, fio_b=0.32,
        portal_name="Portal GD Roraima Energia",
        portal_url="https://www.roraimaenergia.com.br/",
        keywords=("roraima energia", "boa vista energia", "cer roraima"),
        cnpj_prefix="02341470",
    ),

    # 12. DEMAIS CONCESSIONÁRIAS REGIONAIS & MUNICIPAIS ANEEL (17 concessionárias oficiais)
    _make_regional_utility(
        key="Sulgipe",
        short="Sulgipe",
        display="Sulgipe — Cia. Sul Sergipana de Eletricidade",
        group_name="Concessionárias Regionais ANEEL",
        states=("SE", "BA"),
        region="NE",
        aneel_type="Concessionária",
        norm_code="NTD-GD Sulgipe / ABNT NBR 16690",
        norm_title="Norma de Acesso de Microgeração Distribuída — Sulgipe",
        hsp=5.56, v_mono=220, v_tri=220, tariff=0.95, fio_b=0.31,
        portal_name="Portal de Serviços Sulgipe",
        portal_url="https://www.sulgipe.com.br/",
        keywords=("sulgipe", "sul sergipana"),
        cnpj_prefix="13255658",
    ),
    _make_regional_utility(
        key="ELFSM",
        short="ELFSM (Santa Maria)",
        display="Empresa Luz e Força Santa Maria S.A. (ES)",
        group_name="Concessionárias Regionais ANEEL",
        states=("ES",),
        region="SE",
        aneel_type="Concessionária",
        norm_code="NT-GD ELFSM / ABNT NBR 16690",
        norm_title="Requisitos de Conexão de Microgeração Distribuída — Santa Maria (ELFSM)",
        hsp=5.14, v_mono=220, v_tri=220, tariff=0.92, fio_b=0.29,
        portal_name="Portal GD Santa Maria (ELFSM)",
        portal_url="https://www.elfsm.com.br/",
        keywords=("elfsm", "santa maria", "luz e forca santa maria"),
        cnpj_prefix="27485069",
    ),
    _make_regional_utility(
        key="DMED",
        short="DMED (Poços de Caldas)",
        display="DME Distribuição S.A. — Poços de Caldas (MG)",
        group_name="Concessionárias Regionais ANEEL",
        states=("MG",),
        region="SE",
        aneel_type="Concessionária",
        norm_code="ND-GD DMED / Ref. ND 5.30",
        norm_title="Norma de Conexão de Micro e Minigeração Distribuída — DMED",
        hsp=5.12, v_mono=220, v_tri=220, tariff=0.91, fio_b=0.28,
        portal_name="Portal DMED — Geração Distribuída",
        portal_url="https://www.dmepc.com.br/",
        keywords=("dmed", "dme distribuicao", "pocos de caldas"),
        cnpj_prefix="23664303",
    ),
    _make_regional_utility(
        key="Cocel",
        short="Cocel (Campo Largo)",
        display="Cocel — Cia. Campolarguense de Energia (PR)",
        group_name="Concessionárias Regionais ANEEL",
        states=("PR",),
        region="S",
        aneel_type="Concessionária",
        norm_code="NTC-GD Cocel / Ref. NTC 905200",
        norm_title="Norma Técnica de Microgeração Distribuída — Cocel",
        hsp=4.52, v_mono=220, v_tri=220, tariff=0.86, fio_b=0.27,
        portal_name="Portal GD Cocel",
        portal_url="https://www.cocel.com.br/",
        keywords=("cocel", "campolarguense"),
        cnpj_prefix="76109034",
    ),
    _make_regional_utility(
        key="Forcel",
        short="Forcel (Coronel Vivida)",
        display="Forcel — Força e Luz Coronel Vivida Ltda. (PR)",
        group_name="Concessionárias Regionais ANEEL",
        states=("PR",),
        region="S",
        aneel_type="Concessionária",
        norm_code="NTC-GD Forcel / Ref. NTC 905200",
        norm_title="Norma Técnica de Microgeração Distribuída — Forcel",
        hsp=4.74, v_mono=220, v_tri=220, tariff=0.88, fio_b=0.27,
        portal_name="Portal GD Forcel",
        portal_url="https://www.forcel.com.br/",
        keywords=("forcel", "coronel vivida"),
        cnpj_prefix="75933996",
    ),
    _make_regional_utility(
        key="CHESP",
        short="CHESP (Ceres/GO)",
        display="CHESP — Cia. Hidroelétrica São Patrício (GO)",
        group_name="Concessionárias Regionais ANEEL",
        states=("GO",),
        region="CO",
        aneel_type="Concessionária",
        norm_code="NTD-GD CHESP / ABNT NBR 16690",
        norm_title="Norma de Acesso de Micro e Minigeração Distribuída — CHESP",
        hsp=5.46, v_mono=220, v_tri=380, tariff=0.93, fio_b=0.30,
        portal_name="Portal GD CHESP",
        portal_url="https://www.chesp.com.br/",
        keywords=("chesp", "sao patricio"),
        cnpj_prefix="01053901",
    ),
    _make_regional_utility(
        key="Eletrocar",
        short="Eletrocar (Carazinho)",
        display="Eletrocar — Centrais Elétricas de Carazinho S.A. (RS)",
        group_name="Concessionárias Regionais ANEEL",
        states=("RS",),
        region="S",
        aneel_type="Concessionária",
        norm_code="RIC-BT RS / NT-GD Eletrocar",
        norm_title="Regulamento de Instalações Consumidoras e Acesso GD — Eletrocar",
        hsp=4.70, v_mono=220, v_tri=380, tariff=0.91, fio_b=0.28,
        portal_name="Portal GD Eletrocar",
        portal_url="https://www.eletrocar.com.br/",
        keywords=("eletrocar", "carazinho"),
        cnpj_prefix="88446034",
    ),
    _make_regional_utility(
        key="Hidropan",
        short="Hidropan (Panambi)",
        display="Hidropan — Hidroelétrica Panambi S.A. (RS)",
        group_name="Concessionárias Regionais ANEEL",
        states=("RS",),
        region="S",
        aneel_type="Concessionária",
        norm_code="RIC-BT RS / NT-GD Hidropan",
        norm_title="Norma de Conexão de Microgeração Distribuída — Hidropan",
        hsp=4.72, v_mono=220, v_tri=380, tariff=0.90, fio_b=0.28,
        portal_name="Portal GD Hidropan",
        portal_url="https://www.hidropan.com.br/",
        keywords=("hidropan", "panambi"),
        cnpj_prefix="92217942",
    ),
    _make_regional_utility(
        key="Demei",
        short="Demei (Ijuí)",
        display="DEMEI — Depto. Municipal de Energia de Ijuí (RS)",
        group_name="Concessionárias Regionais ANEEL",
        states=("RS",),
        region="S",
        aneel_type="Concessionária",
        norm_code="RIC-BT RS / NT-GD DEMEI",
        norm_title="Norma de Acesso de Microgeração Distribuída — DEMEI Ijuí",
        hsp=4.74, v_mono=220, v_tri=380, tariff=0.89, fio_b=0.28,
        portal_name="Portal GD DEMEI",
        portal_url="https://www.demei.com.br/",
        keywords=("demei", "ijui"),
        cnpj_prefix="88505722",
    ),
    _make_regional_utility(
        key="Mux Energia",
        short="Mux Energia",
        display="Muxfeldt Marin & Cia. Ltda. — Mux Energia (RS)",
        group_name="Concessionárias Regionais ANEEL",
        states=("RS",),
        region="S",
        aneel_type="Concessionária",
        norm_code="RIC-BT RS / NT-GD Mux",
        norm_title="Norma Técnica de Microgeração Distribuída — Mux Energia",
        hsp=4.68, v_mono=220, v_tri=380, tariff=0.90, fio_b=0.28,
        portal_name="Portal GD Mux Energia",
        portal_url="https://www.muxenergia.com.br/",
        keywords=("mux energia", "muxfeldt"),
        cnpj_prefix="97648497",
    ),
    _make_regional_utility(
        key="Nova Palma (UHENPAL)",
        short="Nova Palma (UHENPAL)",
        display="Nova Palma Energia — Usina Hidroelétrica Nova Palma Ltda. (RS)",
        group_name="Concessionárias Regionais ANEEL",
        states=("RS",),
        region="S",
        aneel_type="Concessionária",
        norm_code="RIC-BT RS / NT-GD UHENPAL",
        norm_title="Norma de Acesso de Microgeração Distribuída — Nova Palma Energia",
        hsp=4.68, v_mono=220, v_tri=380, tariff=0.91, fio_b=0.28,
        portal_name="Portal GD Nova Palma",
        portal_url="https://www.novapalmaenergia.com.br/",
        keywords=("nova palma", "uhenpal"),
        cnpj_prefix="95591723",
    ),
    _make_regional_utility(
        key="EFLUL",
        short="EFLUL (Urussanga)",
        display="EFLUL — Empresa Força e Luz de Urussanga Ltda. (SC)",
        group_name="Concessionárias Regionais ANEEL",
        states=("SC",),
        region="S",
        aneel_type="Concessionária",
        norm_code="NT-GD EFLUL / Ref. Celesc",
        norm_title="Norma de Acesso de Microgeração Distribuída — EFLUL",
        hsp=4.56, v_mono=220, v_tri=380, tariff=0.85, fio_b=0.26,
        portal_name="Portal GD EFLUL",
        portal_url="https://www.eflul.com.br/",
        keywords=("eflul", "urussanga"),
        cnpj_prefix="86531514",
    ),
    _make_regional_utility(
        key="EFLJC",
        short="EFLJC (João Cesa)",
        display="EFLJC — Empresa Força e Luz João Cesa Ltda. (SC)",
        group_name="Concessionárias Regionais ANEEL",
        states=("SC",),
        region="S",
        aneel_type="Concessionária",
        norm_code="NT-GD EFLJC / Ref. Celesc",
        norm_title="Norma de Acesso de Microgeração Distribuída — João Cesa",
        hsp=4.56, v_mono=220, v_tri=380, tariff=0.85, fio_b=0.26,
        portal_name="Portal GD João Cesa (EFLJC)",
        portal_url="https://www.efljc.com.br/",
        keywords=("efljc", "joao cesa"),
        cnpj_prefix="83647990",
    ),
    _make_regional_utility(
        key="DCELT",
        short="DCELT (Içara/SC)",
        display="DCELT Energia — Distribuidora Catarinense de Energia Elétrica (SC)",
        group_name="Concessionárias Regionais ANEEL",
        states=("SC",),
        region="S",
        aneel_type="Concessionária",
        norm_code="NT-GD DCELT / Ref. Celesc",
        norm_title="Norma Técnica de Microgeração Distribuída — DCELT Energia",
        hsp=4.58, v_mono=220, v_tri=380, tariff=0.86, fio_b=0.26,
        portal_name="Portal GD DCELT",
        portal_url="https://www.dcelt.com.br/",
        keywords=("dcelt", "catarinense de energia"),
        cnpj_prefix="07587800",
    ),
    _make_regional_utility(
        key="CooperAliança",
        short="CooperAliança",
        display="CooperAliança — Cooperativa Aliança (Içara/SC)",
        group_name="Concessionárias Regionais ANEEL",
        states=("SC",),
        region="S",
        aneel_type="Concessionária",
        norm_code="NT-GD CooperAliança / Ref. Celesc",
        norm_title="Norma de Acesso de Microgeração Distribuída — CooperAliança",
        hsp=4.58, v_mono=220, v_tri=380, tariff=0.85, fio_b=0.26,
        portal_name="Portal GD CooperAliança",
        portal_url="https://www.cooperalianca.com.br/",
        keywords=("cooperalianca", "cooperativa alianca"),
        cnpj_prefix="83647958",
    ),
    _make_regional_utility(
        key="Ienergia",
        short="Ienergia",
        display="Ienergia — Empresa Força e Luz de Igrejinha / Ienergia (SC)",
        group_name="Concessionárias Regionais ANEEL",
        states=("SC",),
        region="S",
        aneel_type="Concessionária",
        norm_code="NT-GD Ienergia / Ref. Celesc",
        norm_title="Norma de Acesso de Microgeração Distribuída — Ienergia",
        hsp=4.55, v_mono=220, v_tri=380, tariff=0.85, fio_b=0.26,
        portal_name="Portal GD Ienergia",
        portal_url="https://www.ienergia.com.br/",
        keywords=("ienergia",),
        cnpj_prefix="83647933",
    ),
    _make_regional_utility(
        key="CFLO (Energisa)",
        short="CFLO / Bragança (Ref.)",
        display="Concessionárias Municipais / Padrão Nacional ANEEL (Genérico)",
        group_name="Concessionárias Regionais ANEEL",
        states=("SP", "MG", "PR", "SC", "RS", "GO", "BA", "SE", "ES", "MS", "MT", "RJ"),
        region="SE",
        aneel_type="Concessionária",
        norm_code="PRODIST Mód. 3 / ABNT NBR 16690",
        norm_title="Padrão Nacional ANEEL REN 1.000/2021 para Distribuidoras Locais",
        hsp=5.10, v_mono=220, v_tri=220, tariff=0.92, fio_b=0.29,
        portal_name="Portal GD da Concessionária Local",
        portal_url="https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida",
        keywords=("generico aneel", "padrao nacional aneel"),
    ),

    # 13. PRINCIPAIS COOPERATIVAS PERMISSIONÁRIAS ANEEL (12 permissionárias de destaque)
    _make_regional_utility(
        key="CERTEL",
        short="CERTEL (RS)",
        display="CERTEL Energia — Cooperativa Regional de Desenvolvimento Teutônia (RS)",
        group_name="Cooperativas Permissionárias",
        states=("RS",),
        region="S",
        aneel_type="Permissionária",
        norm_code="RIC-BT FECOERGS / NT-GD CERTEL",
        norm_title="Norma de Microgeração Distribuída — CERTEL Energia",
        hsp=4.64, v_mono=220, v_tri=380, tariff=0.89, fio_b=0.27,
        portal_name="Portal GD CERTEL",
        portal_url="https://www.certel.com.br/",
        keywords=("certel", "teutonia"),
    ),
    _make_regional_utility(
        key="COPREL",
        short="COPREL (RS)",
        display="COPREL Cooperativa de Energia (Ibirubá/RS)",
        group_name="Cooperativas Permissionárias",
        states=("RS",),
        region="S",
        aneel_type="Permissionária",
        norm_code="RIC-BT FECOERGS / NT-GD COPREL",
        norm_title="Norma de Microgeração Distribuída — COPREL",
        hsp=4.70, v_mono=220, v_tri=380, tariff=0.90, fio_b=0.27,
        portal_name="Portal GD COPREL",
        portal_url="https://www.coprel.com.br/",
        keywords=("coprel",),
    ),
    _make_regional_utility(
        key="CERFOX",
        short="CERFOX (RS)",
        display="CERFOX — Cooperativa de Distribuição de Energia Fontoura Xavier (RS)",
        group_name="Cooperativas Permissionárias",
        states=("RS",),
        region="S",
        aneel_type="Permissionária",
        norm_code="RIC-BT FECOERGS / NT-GD CERFOX",
        norm_title="Norma de Microgeração Distribuída — CERFOX",
        hsp=4.68, v_mono=220, v_tri=380, tariff=0.90, fio_b=0.27,
        portal_name="Portal GD CERFOX",
        portal_url="https://www.cerfox.com.br/",
        keywords=("cerfox",),
    ),
    _make_regional_utility(
        key="CERMISSÕES",
        short="CERMISSÕES (RS)",
        display="CERMISSÕES — Cooperativa de Distribuição de Energia das Missões (RS)",
        group_name="Cooperativas Permissionárias",
        states=("RS",),
        region="S",
        aneel_type="Permissionária",
        norm_code="RIC-BT FECOERGS / NT-GD CERMISSÕES",
        norm_title="Norma de Microgeração Distribuída — CERMISSÕES",
        hsp=4.76, v_mono=220, v_tri=380, tariff=0.90, fio_b=0.27,
        portal_name="Portal GD CERMISSÕES",
        portal_url="https://www.cermissoes.com.br/",
        keywords=("cermissoes",),
    ),
    _make_regional_utility(
        key="CRERAL",
        short="CRERAL (RS)",
        display="CRERAL — Cooperativa Regional de Eletrificação Rural do Alto Uruguai (RS)",
        group_name="Cooperativas Permissionárias",
        states=("RS",),
        region="S",
        aneel_type="Permissionária",
        norm_code="RIC-BT FECOERGS / NT-GD CRERAL",
        norm_title="Norma de Microgeração Distribuída — CRERAL",
        hsp=4.72, v_mono=220, v_tri=380, tariff=0.89, fio_b=0.27,
        portal_name="Portal GD CRERAL",
        portal_url="https://www.creral.com.br/",
        keywords=("creral",),
    ),
    _make_regional_utility(
        key="COOPERA",
        short="COOPERA (SC)",
        display="COOPERA — Cooperativa Pioneira de Eletrificação (Forquilhinha/SC)",
        group_name="Cooperativas Permissionárias",
        states=("SC",),
        region="S",
        aneel_type="Permissionária",
        norm_code="NT-GD FECOERUSC / COOPERA",
        norm_title="Norma de Microgeração Distribuída — COOPERA",
        hsp=4.56, v_mono=220, v_tri=380, tariff=0.84, fio_b=0.26,
        portal_name="Portal GD COOPERA",
        portal_url="https://www.coopera.com.br/",
        keywords=("coopera",),
    ),
    _make_regional_utility(
        key="CERBRANORTE",
        short="CERBRANORTE (SC)",
        display="CERBRANORTE — Cooperativa de Eletrificação Braço do Norte (SC)",
        group_name="Cooperativas Permissionárias",
        states=("SC",),
        region="S",
        aneel_type="Permissionária",
        norm_code="NT-GD FECOERUSC / CERBRANORTE",
        norm_title="Norma de Microgeração Distribuída — CERBRANORTE",
        hsp=4.55, v_mono=220, v_tri=380, tariff=0.84, fio_b=0.26,
        portal_name="Portal GD CERBRANORTE",
        portal_url="https://www.cerbranorte.com.br/",
        keywords=("cerbranorte",),
    ),
    _make_regional_utility(
        key="CERMOFUL",
        short="CERMOFUL (SC)",
        display="CERMOFUL Energia — Cooperativa Fumacense de Eletricidade (SC)",
        group_name="Cooperativas Permissionárias",
        states=("SC",),
        region="S",
        aneel_type="Permissionária",
        norm_code="NT-GD FECOERUSC / CERMOFUL",
        norm_title="Norma de Microgeração Distribuída — CERMOFUL",
        hsp=4.56, v_mono=220, v_tri=380, tariff=0.84, fio_b=0.26,
        portal_name="Portal GD CERMOFUL",
        portal_url="https://www.cermoful.com.br/",
        keywords=("cermoful",),
    ),
    _make_regional_utility(
        key="CERSUL",
        short="CERSUL (SC)",
        display="CERSUL — Cooperativa de Distribuição de Energia Elétrica do Sul (SC)",
        group_name="Cooperativas Permissionárias",
        states=("SC",),
        region="S",
        aneel_type="Permissionária",
        norm_code="NT-GD FECOERUSC / CERSUL",
        norm_title="Norma de Microgeração Distribuída — CERSUL",
        hsp=4.58, v_mono=220, v_tri=380, tariff=0.85, fio_b=0.26,
        portal_name="Portal GD CERSUL",
        portal_url="https://www.cersul.com.br/",
        keywords=("cersul",),
    ),
    _make_regional_utility(
        key="CERIM",
        short="CERIM (SP)",
        display="CERIM — Cooperativa de Eletrificação e Desenvolvimento da Região de Itu-Mairinque (SP)",
        group_name="Cooperativas Permissionárias",
        states=("SP",),
        region="SE",
        aneel_type="Permissionária",
        norm_code="NT-GD CERIM / ABNT NBR 16690",
        norm_title="Norma de Microgeração Distribuída — CERIM",
        hsp=4.90, v_mono=220, v_tri=220, tariff=0.91, fio_b=0.28,
        portal_name="Portal GD CERIM",
        portal_url="https://www.cerim.com.br/",
        keywords=("cerim", "itu mairinque"),
    ),
    _make_regional_utility(
        key="CERRP",
        short="CERRP (SP)",
        display="CERRP — Cooperativa de Eletrificação Rural da Região de Promissão (SP)",
        group_name="Cooperativas Permissionárias",
        states=("SP",),
        region="SE",
        aneel_type="Permissionária",
        norm_code="NT-GD CERRP / ABNT NBR 16690",
        norm_title="Norma de Microgeração Distribuída — CERRP",
        hsp=5.12, v_mono=220, v_tri=220, tariff=0.92, fio_b=0.28,
        portal_name="Portal GD CERRP",
        portal_url="https://www.cerrp.com.br/",
        keywords=("cerrp", "promissao"),
    ),
    _make_regional_utility(
        key="CERCOS",
        short="CERCOS (SE)",
        display="CERCOS — Cooperativa de Eletrificação e Desenvolvimento Rural Centro Sul de Sergipe",
        group_name="Cooperativas Permissionárias",
        states=("SE",),
        region="NE",
        aneel_type="Permissionária",
        norm_code="NT-GD CERCOS / ABNT NBR 16690",
        norm_title="Norma de Microgeração Distribuída — CERCOS",
        hsp=5.56, v_mono=220, v_tri=220, tariff=0.94, fio_b=0.30,
        portal_name="Portal GD CERCOS",
        portal_url="https://www.cercos.com.br/",
        keywords=("cercos",),
    ),
]

CONCESSIONARIAS_CAD_RULES: dict[str, ConcessionariaCadRule] = {
    item.utility_key: item for item in _ALL_UTILITIES_LIST
}

# Aliases legados e nomes alternativos (100% retrocompatibilidade com projetos antigos e testes)
LEGACY_UTILITY_ALIASES: dict[str, str] = {
    "CPFL": "CPFL Paulista",
    "Enel": "Enel SP",
    "Cemig": "Cemig-D",
    "Energisa": "Energisa MT",
    "Neoenergia": "Neoenergia Coelba",
    "Copel": "Copel-DIS",
    "Celesc": "Celesc-DIS",
    "Equatorial": "Equatorial GO",
    "RGE": "RGE Sul",
    "Coelba": "Neoenergia Coelba",
    "Celpe": "Neoenergia Celpe",
    "Cosern": "Neoenergia Cosern",
    "Elektro": "Neoenergia Elektro",
    "CEB": "Neoenergia Brasília",
    "CEEE": "CEEE Equatorial",
    "CEA": "Equatorial AP",
    "Celpa": "Equatorial PA",
    "Cemar": "Equatorial MA",
    "Cepisa": "Equatorial PI",
    "Ceal": "Equatorial AL",
    "Celg": "Equatorial GO",
    "EDP": "EDP SP",
    "Santa Maria": "ELFSM",
    "Energisa Nova Friburgo": "Energisa Minas Rio",
}

_NORMALIZED_KEY_INDEX: dict[str, str] = {}
for _k, _rule in CONCESSIONARIAS_CAD_RULES.items():
    _NORMALIZED_KEY_INDEX[_normalize_search(_k)] = _k
    _NORMALIZED_KEY_INDEX[_normalize_search(_rule.short_name)] = _k
    _NORMALIZED_KEY_INDEX[_normalize_search(_rule.display_name)] = _k
for _alias, _target in LEGACY_UTILITY_ALIASES.items():
    _NORMALIZED_KEY_INDEX[_normalize_search(_alias)] = _target


def resolve_utility_key(raw_utility: str | None) -> str:
    """Resolve qualquer sigla, nome completo ou alias legado para a chave canônica da concessionária."""
    if not raw_utility or not raw_utility.strip():
        return "CPFL Paulista"
    cleaned = raw_utility.strip()
    if cleaned in CONCESSIONARIAS_CAD_RULES:
        return cleaned
    if cleaned in LEGACY_UTILITY_ALIASES:
        return LEGACY_UTILITY_ALIASES[cleaned]
    norm = _normalize_search(cleaned)
    if norm in _NORMALIZED_KEY_INDEX:
        return _NORMALIZED_KEY_INDEX[norm]
    # Busca parcial por keyword
    for key, rule in CONCESSIONARIAS_CAD_RULES.items():
        if norm in _normalize_search(rule.display_name) or any(norm == _normalize_search(kw) for kw in rule.keywords):
            return key
    return "CPFL Paulista"


UNIVERSAL_ABNT_CAD_RULE = ConcessionariaCadRule(
    utility_key="UNIVERSAL_ABNT",
    short_name="Universal ABNT",
    display_name="Modelo Universal ABNT — Padrão Nacional (Micro e Minigeração)",
    group_name="Padrão Nacional ABNT / ANEEL",
    states=("BR",),
    region="BR",
    aneel_type="Concessionária",
    norm_code="ABNT NBR 16690 / NBR 5410",
    norm_title="Padrão Nacional Universal de Diagramas Unifilares e Multifilares para SFVCR",
    stamp_header="PROJETO ELÉTRICO FOTOVOLTAICO — MODELO UNIVERSAL ABNT",
    stamp_layout="Carimbo Técnico Universal ABNT (NBR 10068)",
    default_sheet="A3",
    meter_label="MEDIDOR BIDIRECIONAL\n(PADRÃO CONCESSIONÁRIA)",
    main_breaker_label="DISJUNTOR GERAL\nDO PADRÃO (DPG)",
    entrance_pattern_label="PADRÃO DE ENTRADA BT\n(CONFORME CONCESSIONÁRIA LOCAL)",
    requires_visible_ac_disconnect=False,
    visible_disconnect_label="CHAVE SECCIONADORA\nVISÍVEL CA (SE EXIGIDO)",
    warning_plaque_text="CUIDADO — RISCO DE CHOQUE ELÉTRICO — GERAÇÃO PRÓPRIA (ABNT NBR 16690)",
    mandatory_notes=(
        "1. Projeto elaborado em conformidade integral com ABNT NBR 16690:2019, ABNT NBR 5410:2004, ABNT NBR 5444 / IEC 60617 e ABNT NBR 16612:2020.",
        "2. Inversor interativo certificado pelo INMETRO (Portaria nº 140/2022) com proteção anti-ilhamento conforme ABNT NBR IEC 62116 / NBR 16149 (ANSI 27/59/81O/81U).",
        "3. Condutores CC solares 1,8 kV resistentes a UV e condutores CA isolação 0,6/1 kV com queda de tensão máxima <= 2%.",
        "4. Proteção contra surtos (DPS Classe II CC e CA) e equipotencialização das estruturas metálicas no BEP com resistência de aterramento <= 10 Ohms.",
        "5. Instalar placa de advertência de geração própria junto ao padrão de entrada e ao quadro de distribuição conforme ANEEL REN 1.000/2021.",
    ),
    hsp=5.15,
    v_mono=220,
    v_tri=380,
    default_tariff_brl_kwh=0.92,
    fio_b_share=0.28,
    portal_name="ANEEL / ABNT Padrão Nacional",
    portal_url="https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida",
    budget_deadline_days=15,
    inspection_deadline_days=7,
    diagram_unifilar_note="Modelo universal compatível com qualquer distribuidora ou permissionária brasileira, estruturado segundo ABNT NBR 16690, NBR 5410, IEC 60617 e ANEEL REN 1.000/2021.",
    diagram_multifilar_note="Esquema multifilar universal completo (CC polarizado + CA Fases/Neutro/PE + BEP) segundo ABNT NBR 5410 e NBR 16690 para montagem de quadros e vistoria.",
    delivery_requirements=(),
    keywords=("universal", "abnt", "padrao nacional", "nbr 16690", "nbr 5410", "aneel"),
)


def get_concessionaria_rule(utility_company: str | None, *, preserve_legacy_key: bool = True) -> ConcessionariaCadRule:
    """Retorna a regra técnica completa da concessionária (com retrocompatibilidade para os 8 aliases legados e Modelo Universal ABNT)."""
    raw = (utility_company or "").strip()
    if _normalize_search(raw) in ("universal", "universal_abnt", "universal abnt", "modelo universal", "modelo universal abnt"):
        return UNIVERSAL_ABNT_CAD_RULE
    canonical_key = resolve_utility_key(raw)
    rule = CONCESSIONARIAS_CAD_RULES[canonical_key]
    if preserve_legacy_key and raw in ("CPFL", "Enel", "Cemig", "Energisa", "Neoenergia", "Copel", "Celesc", "Equatorial"):
        return dataclasses.replace(rule, utility_key=raw)
    return rule


def get_universal_diagram_models() -> list[DiagramModelTemplateInfo]:
    """Retorna os 3 modelos universais ABNT (Unifilar Simplificado, Unifilar Completo e Multifilar Completo)."""
    return get_utility_diagram_models(UNIVERSAL_ABNT_CAD_RULE)


def get_utility_diagram_models(rule: ConcessionariaCadRule) -> list[DiagramModelTemplateInfo]:
    """Gera o catálogo oficial de modelos Unifilar (Simplificado/Completo) e Multifilar da concessionária."""
    slug = _normalize_search(rule.utility_key).replace(" ", "_")
    base_abnt = [
        "ABNT NBR 16690",
        "ABNT NBR 5410",
        "ABNT NBR 5444 / IEC 60617",
        "ABNT NBR IEC 62116",
    ]
    dsv_item = [f"Seccionadora Visível CA ({rule.visible_disconnect_label.replace(chr(10), ' ')})"] if rule.requires_visible_ac_disconnect else []

    return [
        DiagramModelTemplateInfo(
            model_id=f"{slug}_unifilar_simplificado",
            utility_key=rule.utility_key,
            utility_name=rule.short_name,
            diagram_type="simplified",
            diagram_type_label="Unifilar Simplificado",
            title=f"Modelo {rule.short_name} — Unifilar Simplificado ({rule.norm_code.split('/')[0].strip()})",
            norm_reference=f"{rule.norm_code} · ABNT NBR 16690 · IEC 60617",
            abnt_norms=base_abnt,
            sheet_format=rule.default_sheet,
            stamp_layout=rule.stamp_layout,
            recommended_for="Entrada rápida de Orçamento de Conexão em microgeração BT (fluxo principal limpo).",
            requires_visible_ac_disconnect=rule.requires_visible_ac_disconnect,
            required_elements=[
                "Arranjo Fotovoltaico (kWp total e quantidade de módulos)",
                "Inversor Interativo On-Grid (kW, tensão nominal e anti-ilhamento INMETRO)",
                "Proteção CA (Disjuntor termomagnético multipolar Curva C)",
                *dsv_item,
                "Quadro Geral (QGBT) + Padrão de Entrada / Disjuntor Geral",
                f"Medidor Bidirecional ({rule.short_name}) + Rede BT",
                f"Carimbo Oficial {rule.stamp_layout} + Notas Obrigatórias ({rule.norm_code})",
            ],
            utility_specific_notes=rule.diagram_unifilar_note,
        ),
        DiagramModelTemplateInfo(
            model_id=f"{slug}_unifilar_completo",
            utility_key=rule.utility_key,
            utility_name=rule.short_name,
            diagram_type="complete",
            diagram_type_label="Unifilar Completo (NBR 16690)",
            title=f"Modelo {rule.short_name} — Unifilar Completo NBR 16690 ({rule.norm_code.split('/')[0].strip()})",
            norm_reference=f"{rule.norm_code} · ABNT NBR 16690 · ABNT NBR 5410 · NBR 16612",
            abnt_norms=[*base_abnt, "ABNT NBR 16612"],
            sheet_format=rule.default_sheet,
            stamp_layout=rule.stamp_layout,
            recommended_for="Homologação completa de microgeração até 75 kW exigindo detalhamento de strings, DPS e aterramento.",
            requires_visible_ac_disconnect=rule.requires_visible_ac_disconnect,
            required_elements=[
                "Divisão por Strings CC e alocação por MPPT (Vmpp, Voc, Imp)",
                "String Box CC (Seccionadora CC sob carga, DPS Classe II 1000V e fusíveis gPV quando aplicável)",
                "Inversor Interativo (fases, frequência 60 Hz, ANSI 27/59/81O/81U, anti-ilhamento)",
                "Quadro de Proteção CA (Disjuntor termomagnético + DPS Classe II CA)",
                *dsv_item,
                "Dimensionamento de Condutores CC/CA (mm², isolação, eletroduto e ΔV%)",
                "Malha de Aterramento e BEP (equipotencialização NBR 5410 / NBR 16690)",
                "Placa de Advertência de Geração Própria + Carimbo Oficial + Notas da Norma",
            ],
            utility_specific_notes=rule.diagram_unifilar_note,
        ),
        DiagramModelTemplateInfo(
            model_id=f"{slug}_multifilar_completo",
            utility_key=rule.utility_key,
            utility_name=rule.short_name,
            diagram_type="multifilar",
            diagram_type_label="Multifilar Completo (CC + CA + PE)",
            title=f"Modelo {rule.short_name} — Multifilar Completo ABNT NBR 5410/16690",
            norm_reference=f"{rule.norm_code} · ABNT NBR 5410 · ABNT NBR 16690 · IEC 60617",
            abnt_norms=[*base_abnt, "ABNT NBR 16612"],
            sheet_format="A3",
            stamp_layout=rule.stamp_layout,
            recommended_for="Montagem de quadros (String Box, QCA, QGBT), vistoria técnica rigorosa e documentação as-built.",
            requires_visible_ac_disconnect=rule.requires_visible_ac_disconnect,
            required_elements=[
                "Condutores CC individuais polarizados (+CC vermelho / -CC preto / PE verde)",
                "String Box CC Multifilar: Chave Seccionadora 2P/4P + DPS CC em configuração Y (+ / - / PE)",
                "Conexão individual das fases CA (L1 / L2 / L3), Neutro (N azul) e Proteção (PE verde)",
                "Polos individuais do Disjuntor CA com acoplamento mecânico (somente fases)",
                "Ligação real Fase/Neutro → DPS Classe II CA → Barramento BEP/PE",
                *dsv_item,
                "Barramentos QGBT (Fases, Barr. N, BEP), DPG multipolar e Medidor Bidirecional multi-terminal",
                "Tabela de Cores e Identificação de Condutores (ABNT NBR 5410) + Carimbo Oficial",
            ],
            utility_specific_notes=rule.diagram_multifilar_note,
        ),
    ]


def to_summary_response(rule: ConcessionariaCadRule) -> ConcessionariaSummaryResponse:
    mandatory_count = sum(1 for d in rule.delivery_requirements if d.requirement_level == "obrigatorio")
    return ConcessionariaSummaryResponse(
        utility_key=rule.utility_key,
        short_name=rule.short_name,
        display_name=rule.display_name,
        group_name=rule.group_name,
        states=list(rule.states),
        region=rule.region,
        aneel_type=rule.aneel_type,
        norm_code=rule.norm_code,
        norm_title=rule.norm_title,
        stamp_layout=rule.stamp_layout,
        default_sheet=rule.default_sheet,
        hsp=rule.hsp,
        v_mono=rule.v_mono,
        v_tri=rule.v_tri,
        default_tariff_brl_kwh=rule.default_tariff_brl_kwh,
        fio_b_share=rule.fio_b_share,
        requires_visible_ac_disconnect=rule.requires_visible_ac_disconnect,
        portal_name=rule.portal_name,
        portal_url=rule.portal_url,
        budget_deadline_days=rule.budget_deadline_days,
        inspection_deadline_days=rule.inspection_deadline_days,
        diagram_models_count=3,
        mandatory_deliverables_count=mandatory_count,
        total_deliverables_count=len(rule.delivery_requirements),
    )


def to_detail_response(rule: ConcessionariaCadRule) -> ConcessionariaDetailResponse:
    summary = to_summary_response(rule)
    return ConcessionariaDetailResponse(
        **summary.model_dump(),
        meter_label=rule.meter_label,
        main_breaker_label=rule.main_breaker_label,
        entrance_pattern_label=rule.entrance_pattern_label,
        visible_disconnect_label=rule.visible_disconnect_label,
        warning_plaque_text=rule.warning_plaque_text,
        mandatory_notes=list(rule.mandatory_notes),
        diagram_models=get_utility_diagram_models(rule),
        delivery_requirements=[
            UtilityDeliveryRequirementInfo(
                code=item.code,
                title=item.title,
                category=item.category,
                requirement_level=item.requirement_level,
                norm_ref=item.norm_ref,
                description=item.description,
                action_tab=item.action_tab,
                auto_check_source=item.auto_check_source,
            )
            for item in rule.delivery_requirements
        ],
    )


def list_concessionarias(
    *,
    q: str | None = None,
    uf: str | None = None,
    group: str | None = None,
) -> ConcessionariasListResponse:
    all_rules = list(CONCESSIONARIAS_CAD_RULES.values())
    filtered = all_rules

    if uf and uf.strip() and uf.strip().upper() != "ALL":
        uf_upper = uf.strip().upper()
        filtered = [r for r in filtered if uf_upper in r.states]

    if group and group.strip() and group.strip().upper() != "ALL":
        grp_norm = _normalize_search(group)
        filtered = [r for r in filtered if _normalize_search(r.group_name) == grp_norm]

    if q and q.strip():
        qn = _normalize_search(q)
        tokens = [t for t in qn.split() if t]

        def _matches(rule: ConcessionariaCadRule) -> bool:
            haystack = _normalize_search(
                " ".join(
                    [
                        rule.utility_key,
                        rule.short_name,
                        rule.display_name,
                        rule.group_name,
                        rule.norm_code,
                        rule.norm_title,
                        " ".join(rule.states),
                        " ".join(rule.keywords),
                    ]
                )
            )
            return all(tok in haystack for tok in tokens)

        filtered = [r for r in filtered if _matches(r)]

    all_states = sorted({st for r in all_rules for st in r.states})
    all_groups = list(dict.fromkeys(r.group_name for r in all_rules))

    return ConcessionariasListResponse(
        total=len(filtered),
        states_covered=len(all_states),
        groups=all_groups,
        states=all_states,
        items=[to_summary_response(r) for r in filtered],
    )


def list_diagram_library(
    *,
    utility: str | None = None,
    diagram_type: str | None = None,
    q: str | None = None,
) -> DiagramLibraryResponse:
    universal_models = get_universal_diagram_models()
    if diagram_type and diagram_type.strip() and diagram_type.strip().upper() != "ALL":
        dt_u = diagram_type.strip().lower()
        universal_models = [m for m in universal_models if m.diagram_type == dt_u]

    rules = list(CONCESSIONARIAS_CAD_RULES.values())
    if utility and utility.strip() and utility.strip().upper() != "ALL":
        if _normalize_search(utility) in ("universal", "universal_abnt", "universal abnt", "modelo universal"):
            rules = []
        else:
            canonical = resolve_utility_key(utility)
            rules = [CONCESSIONARIAS_CAD_RULES[canonical]]

    models: list[DiagramModelTemplateInfo] = []
    for r in rules:
        models.extend(get_utility_diagram_models(r))

    if diagram_type and diagram_type.strip() and diagram_type.strip().upper() != "ALL":
        dt = diagram_type.strip().lower()
        models = [m for m in models if m.diagram_type == dt]

    if q and q.strip():
        qn = _normalize_search(q)
        tokens = [t for t in qn.split() if t]
        models = [
            m
            for m in models
            if all(
                tok
                in _normalize_search(
                    f"{m.utility_key} {m.utility_name} {m.title} {m.norm_reference} {m.diagram_type_label} {m.utility_specific_notes}"
                )
                for tok in tokens
            )
        ]

    return DiagramLibraryResponse(
        total_utilities=len(CONCESSIONARIAS_CAD_RULES),
        total_models=len(models),
        abnt_reference_standards=ABNT_DIAGRAM_STANDARDS,
        universal_models=universal_models,
        models=models,
    )
