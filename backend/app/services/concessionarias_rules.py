from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConcessionariaCadRule:
    """Regras paramétricas de simbologia, carimbo e notas obrigatórias por concessionária."""

    utility_key: str
    display_name: str
    norm_code: str
    stamp_header: str
    stamp_layout: str  # "CPFL_GED13" | "ENEL_PADRAO" | "CEMIG_ND530" | "ABNT_PADRAO"
    default_sheet: str  # "A3" | "A4"
    meter_label: str
    main_breaker_label: str
    entrance_pattern_label: str
    requires_visible_ac_disconnect: bool
    visible_disconnect_label: str
    warning_plaque_text: str
    mandatory_notes: tuple[str, ...]


CONCESSIONARIAS_CAD_RULES: dict[str, ConcessionariaCadRule] = {
    "CPFL": ConcessionariaCadRule(
        utility_key="CPFL",
        display_name="CPFL Paulista / Piratininga",
        norm_code="GED 13 / GED 15303",
        stamp_header="DIAGRAMA UNIFILAR — MICROGERAÇÃO DISTRIBUÍDA (CPFL GED 13)",
        stamp_layout="CPFL_GED13",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nELETRÔNICO (CPFL)",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO CPFL",
        entrance_pattern_label="PADRÃO DE ENTRADA CPFL (GED 13)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA GED 13 (250x180mm): CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. PARALELISMO PERMANENTE (GED 13): Sistema em paralelismo permanente com a rede BT CPFL, dotado de proteção anti-ilhamento certificada (NBR IEC 62116 / INMETRO), impedindo energização da rede em falta de tensão.",
            "2. PLACA DE ADVERTÊNCIA: Instalar placa rígida indelével (250x180mm) junto ao padrão de entrada/medição com os dizeres: 'CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA'.",
            "3. MEDIÇÃO BIDIRECIONAL: Padrão de medição adequado para medidor bidirecional eletrônico CPFL conforme GED 13, com disjuntor termomagnético geral e aterramento interligado (R <= 10 Ohms).",
            "4. NORMAS APLICÁVEIS: Projeto e execução em conformidade com GED 13, GED 15303, ABNT NBR 5410, ABNT NBR 16690, ABNT NBR 16612, PRODIST Módulo 3, REN ANEEL 1000/2021 e Lei 14.300/2022.",
        ),
    ),
    "Enel": ConcessionariaCadRule(
        utility_key="Enel",
        display_name="Enel Distribuição (SP / RJ / CE)",
        norm_code="CNC-OMBR-MAT-18-0115 / NT-BR",
        stamp_header="DIAGRAMA UNIFILAR — MICROGERAÇÃO ON-GRID (PADRÃO ENEL)",
        stamp_layout="ENEL_PADRAO",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nPADRÃO ENEL",
        main_breaker_label="DISJUNTOR GERAL\nCAIXA ENEL",
        entrance_pattern_label="PADRÃO DE ENTRADA ENEL (BT)",
        requires_visible_ac_disconnect=True,
        visible_disconnect_label="SECCIONADORA VISÍVEL CA\n(BLOQUEIO LOTO)",
        warning_plaque_text="PLACA SINALIZAÇÃO ENEL: ATENÇÃO - SISTEMA FOTOVOLTAICO CONECTADO À REDE (DUPLA ALIMENTAÇÃO)",
        mandatory_notes=(
            "1. PROTEÇÃO ANTI-ILHAMENTO (ENEL): Inversor interativo com funções ANSI 27/59/81O/81U e anti-ilhamento ativo conforme NBR IEC 62116, IEEE 1547 e registro ativo no INMETRO.",
            "2. SECCIONAMENTO VISÍVEL: Dispositivo de seccionamento CA acessível com possibilidade de bloqueio mecânico (cadeado/LOTO) instalado conforme critério técnico da Enel Distribuição.",
            "3. SINALIZAÇÃO E ATERRAMENTO: Fixar etiqueta/placa de advertência de dupla alimentação no QGBT e na caixa de medição; equipotencialização completa das massas metálicas conforme NBR 5410.",
            "4. CONFORMIDADE NORMATIVA: ABNT NBR 5410, ABNT NBR 16690, PRODIST Módulo 3, REN ANEEL 1000/2021, Lei 14.300/2022 e normas técnicas vigentes da Enel Distribuição.",
        ),
    ),
    "Cemig": ConcessionariaCadRule(
        utility_key="Cemig",
        display_name="Cemig Distribuição S.A.",
        norm_code="ND 5.30 / ND 5.1 / ND 5.2",
        stamp_header="DIAGRAMA UNIFILAR — MICROGERAÇÃO DISTRIBUÍDA (CEMIG ND 5.30)",
        stamp_layout="CEMIG_ND530",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nCEMIG (CM)",
        main_breaker_label="DPG — DISJUNTOR DE\nPROTEÇÃO GERAL (ND 5.1)",
        entrance_pattern_label="PADRÃO DE ENTRADA CEMIG (CAIXA CM - ND 5.1)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA ND 5.30: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA CEMIG ND 5.30: Conexão de microgeração distribuída em baixa tensão em conformidade integral com a ND 5.30 (Requisitos para Conexão de Acessantes Produtores) e padrão de entrada ND 5.1.",
            "2. DISJUNTOR DE PROTEÇÃO GERAL (DPG): Disjuntor termomagnético no padrão de entrada (Caixa CM) coordenado com o disjuntor de proteção da interface CA do inversor fotovoltaico.",
            "3. PROTEÇÃO DE INTERFACE: Inversor certificado pelo INMETRO com proteção integrada contra subtensão (27), sobretensão (59), sub/sobrefrequência (81U/81O) e anti-ilhamento (NBR IEC 62116).",
            "4. SINALIZAÇÃO E ATERRAMENTO: Placa de advertência ND 5.30 junto à caixa de medição CM e malha de aterramento conforme ND 5.1, ABNT NBR 5410 e ABNT NBR 16690.",
        ),
    ),
    "Energisa": ConcessionariaCadRule(
        utility_key="Energisa",
        display_name="Grupo Energisa",
        norm_code="NDU 013 / NDU 001",
        stamp_header="DIAGRAMA UNIFILAR — MICROGERAÇÃO DISTRIBUÍDA (ENERGISA NDU 013)",
        stamp_layout="ABNT_PADRAO",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nENERGISA",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO NDU 001",
        entrance_pattern_label="PADRÃO DE ENTRADA ENERGISA (NDU 001)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA NDU 013: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA ENERGISA NDU 013: Projeto elaborado conforme NDU 013 (Critérios para Conexão de Micro e Minigeração Distribuída ao Sistema Elétrico em Baixa Tensão) e NDU 001.",
            "2. PROTEÇÃO ANTI-ILHAMENTO: Inversor homologado pelo INMETRO com desconexão automática em caso de ausência de tensão ou anomalia de frequência na rede da Energisa.",
            "3. PLACA DE ADVERTÊNCIA E ATERRAMENTO: Sinalização indelével na caixa de medição e aterramento equipotencializado atendendo ABNT NBR 5410 e ABNT NBR 16690.",
            "4. REGULAÇÃO FEDERAL: Atendimento ao PRODIST Módulo 3, REN ANEEL 1000/2021 e Lei nº 14.300/2022.",
        ),
    ),
    "Neoenergia": ConcessionariaCadRule(
        utility_key="Neoenergia",
        display_name="Grupo Neoenergia (Coelba/Celpe/Cosern/Elektro)",
        norm_code="DIS-NOR-030 / NOR.DISTRIBU-ENGE-0021",
        stamp_header="DIAGRAMA UNIFILAR — MICROGERAÇÃO DISTRIBUÍDA (NEOENERGIA)",
        stamp_layout="ABNT_PADRAO",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nNEOENERGIA",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO NEOENERGIA",
        entrance_pattern_label="PADRÃO DE ENTRADA NEOENERGIA (DIS-NOR-030)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA NEOENERGIA: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA NEOENERGIA (DIS-NOR-030): Sistema fotovoltaico conectado à rede BT conforme padrão técnico do Grupo Neoenergia (Coelba, Celpe, Cosern, Elektro e Brasília).",
            "2. ANTI-ILHAMENTO E INMETRO: Inversor com certificado INMETRO e proteção contra ilhamento conforme NBR IEC 62116, desconectando automaticamente em falhas da rede.",
            "3. SINALIZAÇÃO E PROTEÇÕES: Placa de advertência no ponto de medição, DPS Classe II CC/CA e aterramento interligado segundo ABNT NBR 5410 e ABNT NBR 16690.",
            "4. REGULAÇÃO: PRODIST Módulo 3, REN ANEEL 1000/2021 e Lei Federal nº 14.300/2022.",
        ),
    ),
    "Copel": ConcessionariaCadRule(
        utility_key="Copel",
        display_name="Copel Distribuição S.A.",
        norm_code="NTC 905200 / NTC 901100",
        stamp_header="DIAGRAMA UNIFILAR — MICROGERAÇÃO DISTRIBUÍDA (COPEL NTC 905200)",
        stamp_layout="ABNT_PADRAO",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nCOPEL",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO NTC 901100",
        entrance_pattern_label="PADRÃO DE ENTRADA COPEL (NTC 901100)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA NTC 905200: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA COPEL NTC 905200: Microgeração distribuída em paralelismo permanente conforme NTC 905200 (Acesso de Micro e Minigeração Distribuída) e padrão de entrada NTC 901100.",
            "2. PROTEÇÃO DE INTERFACE: Inversor registrado no INMETRO com funções de proteção 27/59/81O/81U e anti-ilhamento conforme ABNT NBR IEC 62116.",
            "3. PLACA DE ADVERTÊNCIA E ATERRAMENTO: Instalar placa de advertência permanente junto à medição Copel; sistema de aterramento conforme NTC 901100, NBR 5410 e NBR 16690.",
            "4. CONFORMIDADE: PRODIST Módulo 3, REN ANEEL 1000/2021 e Lei nº 14.300/2022.",
        ),
    ),
    "Celesc": ConcessionariaCadRule(
        utility_key="Celesc",
        display_name="Celesc Distribuição S.A.",
        norm_code="I-321.0001 / E-321.0001",
        stamp_header="DIAGRAMA UNIFILAR — MICROGERAÇÃO DISTRIBUÍDA (CELESC I-321.0001)",
        stamp_layout="ABNT_PADRAO",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nCELESC",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO CELESC",
        entrance_pattern_label="PADRÃO DE ENTRADA CELESC (E-321.0001)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA CELESC: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA CELESC I-321.0001: Sistema de microgeração fotovoltaica projetado segundo Instrução Normativa I-321.0001 e Especificação E-321.0001 da Celesc Distribuição.",
            "2. PROTEÇÃO E QUALIDADE: Inversor com registro INMETRO, proteção anti-ilhamento (NBR IEC 62116) e coordenação com disjuntor de entrada em rede BT Celesc.",
            "3. SINALIZAÇÃO E SEGURANÇA: Placa de advertência na caixa de medição/QGBT e aterramento conforme ABNT NBR 5410 e ABNT NBR 16690.",
            "4. REGULAÇÃO: PRODIST Módulo 3, REN ANEEL 1000/2021 e Lei nº 14.300/2022.",
        ),
    ),
    "Equatorial": ConcessionariaCadRule(
        utility_key="Equatorial",
        display_name="Grupo Equatorial Energia",
        norm_code="NT.00020.EQTL",
        stamp_header="DIAGRAMA UNIFILAR — MICROGERAÇÃO DISTRIBUÍDA (EQUATORIAL NT.00020)",
        stamp_layout="ABNT_PADRAO",
        default_sheet="A3",
        meter_label="MEDIDOR BIDIRECIONAL\nEQUATORIAL",
        main_breaker_label="DISJUNTOR GERAL\nPADRÃO EQUATORIAL",
        entrance_pattern_label="PADRÃO DE ENTRADA EQUATORIAL (NT.00001)",
        requires_visible_ac_disconnect=False,
        visible_disconnect_label="SECCIONAMENTO CA",
        warning_plaque_text="PLACA ADVERTÊNCIA NT.00020.EQTL: CUIDADO - RISCO DE CHOQUE ELÉTRICO - GERAÇÃO PRÓPRIA",
        mandatory_notes=(
            "1. NORMA EQUATORIAL NT.00020.EQTL: Projeto de microgeração conectada à rede de distribuição BT em conformidade com NT.00020.EQTL (Equatorial PA/MA/PI/AL/RS/GO).",
            "2. PROTEÇÃO ANTI-ILHAMENTO: Inversor homologado INMETRO com desligamento automático em perda de referência de rede (NBR IEC 62116).",
            "3. SINALIZAÇÃO E ATERRAMENTO: Placa de advertência no padrão de entrada, DPS Classe II CC/CA e equipotencialização conforme ABNT NBR 5410 e ABNT NBR 16690.",
            "4. REGULAÇÃO: PRODIST Módulo 3, REN ANEEL 1000/2021 e Lei nº 14.300/2022.",
        ),
    ),
}


def get_concessionaria_rule(utility_company: str) -> ConcessionariaCadRule:
    return CONCESSIONARIAS_CAD_RULES.get(utility_company, CONCESSIONARIAS_CAD_RULES["CPFL"])
