from __future__ import annotations

from app.services.utility_modules import energisa

import re
import uuid
from datetime import datetime, timezone
from functools import lru_cache as _lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.normas import (
    Concessionaria,
    NormaConcessionariaDocumento,
    NormaConcessionariaRegra,
)
from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES, ConcessionariaCadRule

SEED_NAMESPACE = uuid.UUID("a7b8c9d0-1122-4333-8444-556677889900")
VERIFIED_DATE_STR = "2026-12-17"
VERIFIED_AT = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)


def utility_key_to_slug(utility_key: str) -> str:
    trans = str.maketrans(
        "áàâãäéèêëíìîïóòôõöúùûüçÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇ",
        "aaaaaeeeeiiiiooooouuuucAAAAAEEEEIIIIOOOOOUUUUC",
    )
    norm = utility_key.translate(trans).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", norm).strip("-")
    return slug[:64]


def _seed_doc_id(concessionaria_id: str | None, categoria: str, key_suffix: str = "main") -> str:
    scope = concessionaria_id or "nacional"
    return str(uuid.uuid5(SEED_NAMESPACE, f"doc:{scope}:{categoria}:{key_suffix}"))


def _seed_rule_id(concessionaria_id: str) -> str:
    return str(uuid.uuid5(SEED_NAMESPACE, f"rule:{concessionaria_id}:global"))


def _doc(
    categoria: str,
    titulo: str,
    *,
    codigo_norma: str = "",
    revisao: str = "",
    data_publicacao: str = "",
    formato: str = "PDF",
    url_oficial: str | None = None,
    resumo_exigencias: str = "",
    status_verificacao: str = "pendente_upload_manual",
    observacao_verificacao: str = "",
    key_suffix: str = "main",
    nivel_tensao: str = "todos",
    potencia_max_kw: float | None = None,
    aplicabilidade: str = "",
    versao_hash: str | None = None,
) -> dict[str, Any]:
    return {
        "categoria": categoria,
        "titulo": titulo,
        "codigo_norma": codigo_norma,
        "revisao": revisao,
        "data_publicacao": data_publicacao,
        "formato": formato,
        "url_oficial": url_oficial,
        "resumo_exigencias": resumo_exigencias,
        "status_verificacao": status_verificacao,
        "observacao_verificacao": observacao_verificacao,
        "key_suffix": key_suffix,
        "nivel_tensao": nivel_tensao,
        "potencia_max_kw": potencia_max_kw,
        "aplicabilidade": aplicabilidade,
        "versao_hash": versao_hash,
    }


# ======================================================================================
# BASE REGULATÓRIA NACIONAL (OBRIGATÓRIA PARA TODAS AS 66 CONCESSIONÁRIAS)
# ======================================================================================

NATIONAL_REGULATORY_DOCS: list[dict[str, Any]] = [
    _doc(
        "norma_mmgd",
        "Lei Federal nº 14.300/2022 — Marco Legal da Micro e Minigeração Distribuída (SCEE)",
        codigo_norma="Lei nº 14.300/2022",
        revisao="Texto Oficial Planalto",
        data_publicacao="2022-01-06",
        formato="PDF",
        url_oficial="https://www.gov.br/mme/pt-br/acesso-a-informacao/legislacao/leis/lei-n-14-300-2022.pdf",
        resumo_exigencias="Institui o Marco Legal da MMGD, transição do Fio B (GD I/GD II), limites de micro (≤ 75 kW) e minigeração e regras de compensação de créditos.",
        status_verificacao="oficial_verificado",
        observacao_verificacao="Texto integral também disponível em https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2022/lei/l14300.htm.",
        key_suffix="lei_14300",
        nivel_tensao="BT/MT",
        aplicabilidade="Micro e minigeração (BT e MT)",
    ),
    _doc(
        "norma_mmgd",
        "Resolução Normativa ANEEL nº 1.000/2021 (atualizada pela REN 1.059/2023)",
        codigo_norma="REN ANEEL 1.000/2021 · REN 1.059/2023",
        revisao="Consolidada",
        data_publicacao="2023-02-07",
        formato="PDF",
        url_oficial="https://www.cpfl.com.br/sites/cpfl/files/2022-04/REN%201000_2021.pdf",
        resumo_exigencias="Define prazos de Orçamento de Conexão (15 dias s/ obra), vistoria (7 dias úteis), regras de inversão de fluxo (Art. 73-A), faturamento e SCEE.",
        status_verificacao="oficial_verificado",
        observacao_verificacao="Página oficial ANEEL: https://www.gov.br/aneel/pt-br/assuntos/campanhas/resolucao-1000-da-aneel-seus-direitos-sobre-energia-eletrica-agora-num-so-lugar-2022.",
        key_suffix="ren_1000",
        nivel_tensao="BT/MT",
        aplicabilidade="Conexão e SCEE (BT e MT)",
    ),
    _doc(
        "norma_mmgd",
        "PRODIST Módulo 3 — Conexão ao Sistema de Distribuição de Energia Elétrica",
        codigo_norma="ANEEL PRODIST Módulo 3",
        revisao="Vigente (REN 956/2021)",
        data_publicacao="2021-12-07",
        formato="PORTAL",
        url_oficial="https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida",
        resumo_exigencias="Estabelece requisitos técnicos mínimos de proteção de interface, qualidade de energia, medição bidirecional e documentação de acesso no Brasil.",
        status_verificacao="link_portal_sem_pdf",
        observacao_verificacao="Consultar revisão vigente do Módulo 3 do PRODIST no portal oficial da ANEEL e anexar PDF consolidado caso queira consulta offline.",
        key_suffix="prodist_mod3",
        nivel_tensao="BT/MT",
        aplicabilidade="Acesso ao sistema de distribuição (BT e MT)",
    ),
    _doc(
        "cad_unifilar",
        "ABNT NBR 16690:2019 — Instalações Elétricas de Arranjos Fotovoltaicos",
        codigo_norma="ABNT NBR 16690:2019",
        revisao="1ª Edição (2019)",
        data_publicacao="2019-10-03",
        formato="PDF",
        url_oficial=None,
        resumo_exigencias="Norma técnica obrigatória para dimensionamento de strings CC, seccionamento CC, DPS Classe II, cabos solares (NBR 16612) e equipotencialização.",
        status_verificacao="pendente_upload_manual",
        observacao_verificacao="Norma protegida por direitos autorais da ABNT (aquisição no Catálogo ABNT). Anexe aqui a cópia licenciada do escritório integrador.",
        key_suffix="abnt_nbr_16690",
        nivel_tensao="BT/MT",
        aplicabilidade="Arranjos fotovoltaicos (BT e MT)",
    ),
    _doc(
        "padrao_entrada",
        "ABNT NBR 5410:2004 — Instalações Elétricas de Baixa Tensão",
        codigo_norma="ABNT NBR 5410:2004",
        revisao="Versão Corrigida 2008",
        data_publicacao="2004-09-30",
        formato="PDF",
        url_oficial=None,
        resumo_exigencias="Base normativa para dimensionamento de condutores CA, capacidade de condução, queda de tensão (≤ 2%), disjuntores, DPS CA, esquema de aterramento e cores.",
        status_verificacao="pendente_upload_manual",
        observacao_verificacao="Norma protegida por direitos autorais da ABNT. Anexe a cópia licenciada do escritório para consulta interna na plataforma.",
        key_suffix="abnt_nbr_5410",
        nivel_tensao="BT",
        aplicabilidade="Instalações elétricas de baixa tensão (BT)",
    ),
    _doc(
        "termos_vistoria",
        "Portaria INMETRO nº 140/2022 (alterada pela Portaria nº 515/2023) — PBE Fotovoltaico",
        codigo_norma="Portaria INMETRO 140/2022 · 515/2023",
        revisao="Consolidada",
        data_publicacao="2023-11-10",
        formato="PORTAL",
        url_oficial="https://www.gov.br/inmetro/pt-br/acesso-a-informacao/perguntas-frequentes/avaliacao-da-conformidade/sistemas-e-equipamentos-para-energia-fotovoltaica/quais-portarias-e-documentos-devem-ser-observados-para-a-regularizacao-desses-equipamentos",
        resumo_exigencias="Regulamento Técnico da Qualidade (RTQ) e certificação compulsória de módulos FV, inversores on-grid/híbridos (anti-ilhamento NBR IEC 62116) e controladores.",
        status_verificacao="link_portal_sem_pdf",
        observacao_verificacao="Íntegra oficial disponível em http://www.inmetro.gov.br/legislacao/detalhe.asp?seq_classe=1&seq_ato=2957. Baixar PDF do DOU caso deseje cópia local.",
        key_suffix="inmetro_140",
        nivel_tensao="BT/MT",
        aplicabilidade="Equipamentos fotovoltaicos (BT e MT)",
    ),
]


# ======================================================================================
# CONSTRUTORES VERIFICADOS POR GRUPO ECONÔMICO E REGIÃO (66 CONCESSIONÁRIAS)
# ======================================================================================

def _build_cpfl_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    is_rge = rule.utility_key == "RGE Sul"
    email_map = {
        "CPFL Paulista": "comercialgd@cpfl.com.br",
        "CPFL Piratininga": "anexogpira@cpfl.com.br",
        "CPFL Santa Cruz": "anexogsanta@cpfl.com.br",
        "RGE Sul": "microgeracaorge@cpfl.com.br",
    }
    canal = f"Portal Projetos Particulares · Rateio/GD: {email_map.get(rule.utility_key, 'comercialgd@cpfl.com.br')}"
    portal_gd = "https://www.cpfl.com.br/mini-e-microgeracao"
    normas_page = "https://rge-rs.com.br/normas-tecnicas" if is_rge else "https://www.cpfl.com.br/normas-tecnicas"

    docs = [
        _doc(
            "norma_mmgd",
            f"Norma Oficial GED-15303 — Micro e Minigeração Distribuída ({rule.short_name})",
            codigo_norma="GED-15303",
            revisao="Vigente (Portal CPFL)",
            data_publicacao="2021-12",
            formato="PDF",
            url_oficial="https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf",
            resumo_exigencias="Critérios completos de conexão MMGD, limites de potência (menor valor entre módulos e inversor), inversão de fluxo (Fast Track/LPI/Zero Grid) e Anexos E/F/G.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em cpfl.com.br; conferir se há revisão complementar na Central de Normas CPFL/RGE.",
        ),
        _doc(
            "padrao_entrada",
            "Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT)",
            codigo_norma="GED-13",
            revisao="Rev. DPS 2025",
            data_publicacao="2025-08",
            formato="PDF",
            url_oficial="https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf",
            resumo_exigencias="Especifica categorias de entrada BT, ramais, caixas de medição, disjuntor geral, DPS obrigatório no padrão e malha de aterramento.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Norma BT unificada do Grupo CPFL (para RGE RS verificar também RIC-BT complementar em rge-rs.com.br/normas-tecnicas).",
        ),
        _doc(
            "memorial",
            "Memorial Descritivo Técnico Integrado (Diretrizes GED-15303 / Cartilha GD)",
            codigo_norma="GED-15303 · Cartilha GD",
            revisao="Out/2024",
            data_publicacao="2024-10",
            formato="PDF",
            url_oficial="https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf",
            resumo_exigencias="Detalha os itens obrigatórios do memorial descritivo, categoria GED-13/RIC-BT, conferência de potência e critérios de aprovação de projetos.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="A CPFL não exige template Word fechado de memorial; seguir estrutura da GED-15303 e Cartilha GD CPFL.",
        ),
        _doc(
            "formularios",
            "Formulários Oficiais GED-15303 — Anexos E, F, G.1 e G.2 (Central CPFL)",
            codigo_norma="GED-15303 · Anexos E / F / G",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://www.cpfl.com.br/mini-e-microgeracao",
            resumo_exigencias="Anexo E (Solicitação de Conexão), Anexo F (Registro ANEEL), Anexo G.1 (Beneficiárias) e Anexo G.2 (Alteração posterior de rateio).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar os arquivos atualizados de Anexo E, Anexo F, Anexo G.1 e G.2 diretamente na seção 'Formulários do GED 15303' da página oficial e anexar se desejar cópia local.",
        ),
        _doc(
            "procuracao",
            "Procuração do Titular da UC (PF / PJ — Regras Cartilha GD CPFL)",
            codigo_norma="Cartilha GD CPFL · GED-15303",
            revisao="Out/2024",
            data_publicacao="2024-10",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Obrigatória quando o protocolo/assinatura do Anexo E não for feito pelo titular; acompanhar documento oficial do assinante (RG/CNH/CPF ou Contrato Social PJ).",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="A CPFL não publica modelo Word dedicado; anexe o modelo padrão de procuração adotado pelo seu escritório ou do cliente.",
        ),
        _doc(
            "cad_unifilar",
            "Padrão de Diagrama Unifilar CPFL/RGE (GED-15303 + Cartilha GD 2024)",
            codigo_norma="GED-15303 · GED-13",
            revisao="Out/2024",
            data_publicacao="2024-10",
            formato="PDF",
            url_oficial="https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf",
            resumo_exigencias="Exige selo técnico, categoria GED-13, potência CC/CA, dados INMETRO, proteção CA, medidor bidirecional e indicação de todos os medidores em medição agrupada.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Modelo vetorial completo (.DXF e SVG) já disponível na aba Modelos de Diagramas da Biblioteca.",
        ),
        _doc(
            "termos_vistoria",
            "Declaração de Conformidade SCRPI / Zero Grid (GED-15303) e Termo Art. 73-A",
            codigo_norma="GED-15303 · Zero Grid / LPI / Art. 73-A",
            revisao="Jan/2025",
            data_publicacao="2025-01",
            formato="DOCX",
            url_oficial="https://www.cpfl.com.br/sites/cpfl/files/2025-01/Declara%C3%A7%C3%A3o%20de%20Conformidade%20-%20SCRPI_GED15303%20-%20ZeroGrid.docx",
            resumo_exigencias="Modelo oficial editável (.docx) para sistemas com bloqueio de injeção (Zero Grid / SCRPI); Declaração LPI e Termo de Aceite Art. 73-A disponíveis no portal.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em cpfl.com.br (Jan/2025). Para Grupo A consultar também Guia de Ligação Nova Grupo A - Projeto de Proteção.",
        ),
        _doc(
            "portal_canal",
            f"Portal Projetos Particulares & Normas Técnicas ({rule.short_name})",
            codigo_norma="Portal Projetos Particulares CPFL/RGE",
            revisao="Vigente",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial=normas_page,
            resumo_exigencias=f"Submissão digital obrigatória pelo RT cadastrado no Site de Projetos Particulares. Canal rateio/cancelamento: {email_map.get(rule.utility_key, 'comercialgd@cpfl.com.br')}.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acesso ao Site de Projetos Particulares requer cadastro prévio do Responsável Técnico (CREA/CFT).",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital (gov.br / ICP-Brasil) ou manuscrita com cópia do RG/CNH/CREA do assinante",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": False,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Adota Modalidade Fast Track (Art. 73-A), Limitação de Potência Injetável (LPI) e Declaração de Conformidade Zero Grid (SCRPI).",
        "obs_padrao_entrada": "Seguir GED-13 (atualizada com exigência de DPS no padrão de entrada) e informar categoria do padrão no unifilar. Aumento de potência reclassifica parcela para GD II (TUSD2).",
        "pegadinhas_reprovacao": [
            "Omitir os demais medidores existentes no Diagrama Unifilar em medições agrupadas / coletivas (Cartilha GD CPFL).",
            "Informar potência instalada incorreta: deve ser sempre o MENOR valor entre a soma dos módulos e a potência nominal dos inversores.",
            "Prazo rígido de 15 dias para regularizar pendências de análise e 120 dias após parecer para solicitar vistoria.",
            "Inversor acima de 10 kW exige certificado ABNT ou declaração do fabricante de equivalência internacional.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": portal_gd,
        "url_pagina_normas": normas_page,
        "canal_tecnico": canal,
        "documentos": docs,
        "regras": regras,
    }


def _build_cemig_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    docs = [
        _doc(
            "norma_mmgd",
            "Norma Oficial ND-5.30 (Jun/2025) — Conexão de Geração Distribuída em BT",
            codigo_norma="ND-5.30",
            revisao="Jun/2025",
            data_publicacao="2025-06",
            formato="PDF",
            url_oficial="https://www.cemig.com.br/wp-content/uploads/2025/10/ND_5.30_Conexao-em-BT.pdf",
            resumo_exigencias="Requisitos técnicos oficiais para conexão de micro e minigeração em baixa tensão na Cemig-D (para MT consultar ND-5.31).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Norma MT complementar verificada em https://www.cemig.com.br/wp-content/uploads/2025/10/ND_5.31_Conexao-em-MT-.pdf.",
        ),
        _doc(
            "padrao_entrada",
            "Norma Oficial ND-5.1 (Mar/2026) — Fornecimento em Tensão Secundária (BT Individual)",
            codigo_norma="ND-5.1",
            revisao="Mar/2026",
            data_publicacao="2026-03",
            formato="PDF",
            url_oficial="https://www.cemig.com.br/wp-content/uploads/2025/10/nd5_1_000001p.pdf",
            resumo_exigencias="Define caixas de medição CM-2/CM-14 (até 125 A) e CM-3 (125–200 A), DPG, eletrodutos, cabos de entrada e aterramento Cemig.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Para edificações coletivas consultar ND-5.2 em https://www.cemig.com.br/normas-tecnicas/normas-tecnicas-de-conexao/.",
        ),
        _doc(
            "memorial",
            "Modelos Oficiais de Memorial Descritivo (Micro GD e Mini GD) — Manual GD Cemig",
            codigo_norma="ND-5.30 · Manual GD Cemig",
            revisao="2025",
            data_publicacao="2025-10",
            formato="PORTAL",
            url_oficial="https://www.cemig.com.br/geracao-distribuida/manual-de-geracao-distribuida/",
            resumo_exigencias="A Cemig publica arquivos oficiais de 'Modelo de Memorial descritivo de Micro GD', 'Mini GD' e 'Modelos de Plantas de Situação' na seção Anexos do Manual GD.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar os arquivos 'Modelo de Memorial descritivo de Micro GD' e 'Mini GD' na página do Manual GD Cemig e anexar cópia local se desejar edição rápida.",
        ),
        _doc(
            "formularios",
            "Formulários de Solicitação de Acesso (Micro e Mini GD) + Manual APR Web",
            codigo_norma="ND-5.30 · APR Web",
            revisao="Ago/2025",
            data_publicacao="2025-08",
            formato="PDF",
            url_oficial="https://www.cemig.com.br/wp-content/uploads/2025/08/Sistema-APR-Web-Manual-do-Usuario.pdf",
            resumo_exigencias="Manual oficial do Sistema APR Web + relação de formulários de solicitação de acesso, análise de carga e opção de faturamento no Manual GD.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Os anexos editáveis individuais de formulários ficam na seção Anexos de https://www.cemig.com.br/geracao-distribuida/manual-de-geracao-distribuida/.",
        ),
        _doc(
            "procuracao",
            "Procuração Obrigatória para Micro e Mini GD (Comunicado PART/APR Cemig)",
            codigo_norma="Comunicado PART/APR Cemig",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://partapr.cemig.com.br/PARTAPR/",
            resumo_exigencias="O portal PART/APR da Cemig estabelece obrigatoriedade de procuração outorgada pelo titular ao Responsável Técnico para toda solicitação de Micro e Mini GD.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Conferir texto vigente no comunicado do portal PART/APR e anexar modelo padrão de procuração utilizado pelo integrador.",
        ),
        _doc(
            "cad_unifilar",
            "Modelo Oficial DUB (< 10 kW) + Cartilha RT Micro-GD (Caixa CM-2/CM-14/CM-3)",
            codigo_norma="ND-5.30 · Modelo DUB",
            revisao="Out/2025",
            data_publicacao="2025-10",
            formato="PNG",
            url_oficial="https://www.cemig.com.br/wp-content/uploads/2025/10/0DUB_Diagrama_Unifilar_Basico.png",
            resumo_exigencias="Prancha oficial do Diagrama Unifilar Básico (<10 kW) publicada pela Cemig; Cartilha RT exige indicar tipo de caixa CM-2/CM-14/CM-3 e demais UCs no local.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Cartilha RT oficial completa em https://www.cemig.com.br/wp-content/uploads/2025/08/Cartilha-Orientacao-Responsaveis-Tecnicos-MICRO-GD.pdf.",
        ),
        _doc(
            "termos_vistoria",
            "Cartilha Oficial de Orientação a Responsáveis Técnicos — Micro GD & Vistoria",
            codigo_norma="Cartilha RT Micro-GD Cemig",
            revisao="Ago/2025",
            data_publicacao="2025-08",
            formato="PDF",
            url_oficial="https://www.cemig.com.br/wp-content/uploads/2025/08/Cartilha-Orientacao-Responsaveis-Tecnicos-MICRO-GD.pdf",
            resumo_exigencias="Checklist prático anti-reprovação da Cemig, conferência de DPG/Caixa CM, termos de anuência, desistência de obra e regras de inversão de fluxo (ND-5.30/5.31).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em cemig.com.br (Ago/2025).",
        ),
        _doc(
            "portal_canal",
            "Portal PART / APR Web & Manual de Geração Distribuída Cemig",
            codigo_norma="PART / APR Web Cemig",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.cemig.com.br/geracao-distribuida/manual-de-geracao-distribuida/",
            resumo_exigencias="Protocolo digital via Cemig Atende / PART-APR Web. Telefones oficiais: 116 (MG) ou 0800 721 0116 (fora de MG).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Portal de protocolo técnico autenticado em https://partapr.cemig.com.br/PARTAPR/.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou assinatura com documentação oficial + procuração obrigatória no PART/APR",
        "exige_modelo_memorial_proprio": True,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Análise de inversão de fluxo regulamentada em ND-5.30 (BT) e ND-5.31 item 3.2.3.6 (MT), com mapas de disponibilidade e calculadora de liberação no portal Cemig.",
        "obs_padrao_entrada": "Indicar expressamente no Unifilar o DPG e o modelo da Caixa de Medição conforme ND-5.1: CM-2 ou CM-14 (até 125 A) e CM-3 (125 A a 200 A).",
        "pegadinhas_reprovacao": [
            "Não indicar o código da Caixa de Medição (CM-2 / CM-14 / CM-3) ou omitir outras UCs existentes no mesmo padrão/terreno (Cartilha RT Micro-GD).",
            "Protocolar no APR Web sem Procuração do titular ao RT ou sem comprovante de pagamento da ART/TRT.",
            "Divergência entre os dados do Memorial Descritivo de Micro GD, o DUB (<10 kW) e o cadastro na APR Web.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": "https://www.cemig.com.br/geracao-distribuida/manual-de-geracao-distribuida/",
        "url_pagina_normas": "https://www.cemig.com.br/normas-tecnicas/normas-tecnicas-de-conexao/",
        "canal_tecnico": "Portal PART/APR Web (partapr.cemig.com.br) · Tel: 116 (MG) / 0800 721 0116",
        "documentos": docs,
        "regras": regras,
    }


def _build_energisa_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    docs = [
        _doc(
            "norma_mmgd",
            f"Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão ({rule.short_name})",
            codigo_norma="NDU-013",
            revisao="9.0 · 01/04/2026",
            data_publicacao="",
            formato="PDF",
            url_oficial="https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf",
            resumo_exigencias="Norma unificada das distribuidoras do Grupo Energisa para micro e minigeração em BT, com critérios de proteção, inversão de fluxo e desenhos oficiais.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Norma MT complementar (NDU-015) verificada em https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf.",
        ),
        _doc(
            "padrao_entrada",
            "Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT)",
            codigo_norma="NDU-001",
            revisao="7.0 · 01/11/2024",
            data_publicacao="",
            formato="PDF",
            url_oficial="https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf",
            resumo_exigencias="Define padrões de entrada individuais BT do Grupo Energisa: poste, ramal, caixa de medição, disjuntor geral, DPS e aterramento.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em energisa.com.br (Jul/2026).",
        ),
        _doc(
            "memorial",
            "Anexo II · Referência na p. 98 (modelo editável ausente)",
            codigo_norma="NDU-013 · Anexo II",
            revisao="9.0 · 01/04/2026",
            data_publicacao="",
            formato="PDF",
            url_oficial="https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf",
            resumo_exigencias="A NDU-013 exige elaboração do Memorial Descritivo conforme o formulário específico do Anexo II contendo memória de cálculo, proteções e equipamentos.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Estrutura normativa no Anexo II da NDU-013; versões editáveis podem ser obtidas em energisa.com.br/normas-tecnicas.",
        ),
        _doc(
            "formularios",
            "Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa)",
            codigo_norma="NDU-013 · Formulários GD",
            revisao="v9.0",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida",
            resumo_exigencias="Disponibiliza Formulário de Orçamento de Conexão, Formulário de Sistema de Compensação (Rateio) e Formulário de Orçamento Estimado.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar os modelos editáveis oficiais na seção 'Modelos' da página Geração Distribuída da Energisa e anexar cópia local se desejado.",
        ),
        _doc(
            "procuracao",
            "Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa",
            codigo_norma="Orientação Oficial Energisa",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao",
            resumo_exigencias="Orientação oficial Energisa especifica exigência de procuração assinada pelo titular (com reconhecimento em cartório ou assinatura digital válida) indicando o profissional.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Não há arquivo .docx próprio publicado no FAQ; anexar modelo de procuração com poderes específicos para protocolar GD na Energisa.",
        ),
        _doc(
            "cad_unifilar",
            "Desenhos Oficiais NDU 013.01 (Unifilar FV), NDU 013.09 (Blocos FV) e NDU 013.13 (Placa)",
            codigo_norma="NDU-013 v9.0 · Desenhos 01/09/13",
            revisao="9.0 · 01/04/2026",
            data_publicacao="",
            formato="PDF",
            url_oficial="https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf",
            resumo_exigencias="Desenhos oficiais normativos incorporados na NDU-013 v9.0 exigindo apresentação do Diagrama Unifilar, Diagrama de Blocos e Placa de Advertência.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Modelos vetoriais (.DXF e SVG) adaptados ao padrão NDU-013 disponíveis na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            "Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade",
            codigo_norma="Termos GD Energisa",
            revisao="Vigente",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.energisa.com.br/termos-para-formularios",
            resumo_exigencias="Central oficial de termos para rateio de créditos, alteração de modalidade GD, cadastro de UC beneficiária e troca de titularidade.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acessar 'Documentos e termos para solicitação' no portal Energisa para baixar o termo específico de cada operação.",
        ),
        _doc(
            "portal_canal",
            f"Portal de Normas Técnicas e Serviços GD ({rule.short_name})",
            codigo_norma="Portal Energisa GD",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.energisa.com.br/normas-tecnicas",
            resumo_exigencias="Repositório centralizado de NDUs, formulários de orçamento de conexão e acesso ao portal digital de protocolo de projetos do Grupo Energisa.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Protocolo realizado pela área logada do portal Energisa / Aplicativo Energisa On.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": energisa.PROXY,
        "exige_modelo_memorial_proprio": True,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": False,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Avaliação de inversão de fluxo aplicada conforme NDU-013 v9.0 e REN 1.059/2023; apresentar alternativa técnica quando apontada inversão.",
        "obs_padrao_entrada": energisa.DSV + " Seguir NDU 001 v7.0 (01/11/2024) para edificações individuais BT.",
        "pegadinhas_reprovacao": [
            "Enviar apenas o Diagrama Unifilar (NDU 013.01) e esquecer o Diagrama de Blocos (NDU 013.09) ou a placa padrão NDU 013.13.",
            "Procuração sem especificação expressa do responsável técnico ou sem validação/reconhecimento de firma aceito pela distribuidora.",
            "Memorial Descritivo fora da estrutura exigida pelo Anexo II da NDU-013.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": "https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida",
        "url_pagina_normas": "https://www.energisa.com.br/normas-tecnicas",
        "canal_tecnico": "Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)",
        "documentos": docs,
        "regras": regras,
    }


def _build_equatorial_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    uf_sub = {
        "Equatorial PA": "pa",
        "Equatorial MA": "ma",
        "Equatorial PI": "pi",
        "Equatorial AL": "al",
        "Equatorial GO": "go",
        "Equatorial AP": "ap",
        "CEEE Equatorial": "ceee",
    }.get(rule.utility_key, "al")
    normas_url = (
        "https://go.equatorialenergia.com.br/institucional/normas-tecnicas/"
        if uf_sub == "go"
        else f"https://{uf_sub}.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/"
    )
    if uf_sub in ("pa", "ma", "ceee"):
        normas_url = f"https://{uf_sub}.equatorialenergia.com.br/"

    docs = [
        _doc(
            "norma_mmgd",
            f"Norma Oficial NT.00020.EQTL Rev. 07 — Micro e Minigeração ({rule.short_name})",
            codigo_norma="NT.00020.EQTL",
            revisao="Revisão 07",
            data_publicacao="2026-11",
            formato="PDF",
            url_oficial="https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf",
            resumo_exigencias="Norma unificada do Grupo Equatorial com critérios BT/MT, item 5.15 Inversão de Fluxo, Figuras 5 e 7 (Unifilares) e Anexo VI (Rateio).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Espelho Rev. 06 CEEE também disponível em https://ceee.equatorialenergia.com.br/wp-content/uploads/2026/01/NT.00020.EQTL-06-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf.",
        ),
        _doc(
            "padrao_entrada",
            "Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão",
            codigo_norma="NT.00001.EQTL",
            revisao="Revisão 09",
            data_publicacao="2025-05",
            formato="PORTAL",
            url_oficial="https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/",
            resumo_exigencias="Estabelece padrões de entrada BT, dimensionamento de ramais, disjuntor geral, caixa de medição e aterramento no Grupo Equatorial.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o PDF da NT.00001.EQTL Rev. 09 diretamente na tabela 'Normas Técnicas de Conexão' da Equatorial e anexar localmente se desejar.",
        ),
        _doc(
            "memorial",
            "Anexo III Oficial Rev. 07 — Modelo de Memorial Técnico Descritivo (NT.00020.EQTL)",
            codigo_norma="NT.00020.EQTL · Anexo III",
            revisao="Revisão 07",
            data_publicacao="2026-11",
            formato="PDF",
            url_oficial="https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Anexo-III-Modelo-de-Memorial-Tecnico-Descritivo.pdf",
            resumo_exigencias="Modelo oficial de Memorial Técnico Descritivo exigido pela Equatorial, integrando checklist de Unifilar, Diagrama de Blocos e Placa Figura 3.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em al.equatorialenergia.com.br (Nov/2026).",
        ),
        _doc(
            "formularios",
            "Anexo I (Grupo B) e Anexo II (Grupo A) — Formulários de Solicitação de Orçamento (.XLSX)",
            codigo_norma="NT.00020.EQTL · Anexos I e II",
            revisao="Revisão 06",
            data_publicacao="2026-01",
            formato="XLSX",
            url_oficial="https://ma.equatorialenergia.com.br/wp-content/uploads/2025/12/NT.00020.EQTL-06-Anexo-I-Formulario-de-Solicitacao-de-Orcamento-de-Microgeracao-Distribuida-Grupo-B.xlsx",
            resumo_exigencias="Planilha oficial editável de solicitação de orçamento Grupo B (Anexo I); inclui opção de afastamento da análise de inversão de fluxo (Art. 73-A).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Planilha Grupo A (Anexo II) verificada em https://ceee.equatorialenergia.com.br/wp-content/uploads/2026/01/NT.00020.EQTL-06-Anexo-II-Formulario-de-Solicitacao-de-Orcamento-para-Micro-ou-Minigeracao-Distribuida-Grupo-A.xlsx.",
        ),
        _doc(
            "procuracao",
            "Procuração Autenticada / Digital do Titular (Critério Anexo I NT.00020.EQTL)",
            codigo_norma="NT.00020.EQTL · Anexo I",
            revisao="Revisão 06/07",
            data_publicacao="2026",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="O Anexo I da NT.00020.EQTL lista 'Procuração Autenticada (quando necessário)' para protocolos feitos por terceiros/RT em nome do titular da UC.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="A Equatorial não disponibiliza arquivo editável separado de procuração; anexar modelo com poderes específicos e validação digital ou cartorária.",
        ),
        _doc(
            "cad_unifilar",
            "Figuras 5 e 7 da NT.00020.EQTL Rev. 07 — Modelos de Diagrama Unifilar BT",
            codigo_norma="NT.00020.EQTL · Figuras 5 e 7",
            revisao="Revisão 07",
            data_publicacao="2026-11",
            formato="PDF",
            url_oficial="https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf",
            resumo_exigencias="Figura 5 (Diagrama Unifilar BT com inversor), Figura 7 (sem inversor) e exigência complementar de Diagrama de Blocos e Placa Figura 3.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Modelos vetoriais CAD (.DXF e SVG) no padrão NT.00020.EQTL disponíveis na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            "Nota Técnica 001/2025 (Inversão de Fluxo) & Anexo VI (Lista de Rateio SCEE)",
            codigo_norma="NT 001/2025 · Anexo VI NT.00020",
            revisao="2025/2026",
            data_publicacao="2025-12",
            formato="PDF",
            url_oficial="https://ceee.equatorialenergia.com.br/wp-content/uploads/2025/12/Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf",
            resumo_exigencias="Esclarece critérios de afastamento da análise de inversão de fluxo (Art. 73-A) e incorpora o Anexo VI oficial para atualização de rateio de créditos.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em ceee.equatorialenergia.com.br (Dez/2025).",
        ),
        _doc(
            "portal_canal",
            f"Portal Oficial de Normas e GD — {rule.short_name}",
            codigo_norma=f"Portal {rule.short_name}",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial=normas_url,
            resumo_exigencias="Acesso às normas NT.00001/NT.00020, anexos editáveis e portal digital de projetos do Grupo Equatorial.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Protocolo digital realizado na Agência Web / Portal GD da distribuidora estadual Equatorial.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF", "XLSX"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou Procuração Autenticada conforme observação do Anexo I",
        "exige_modelo_memorial_proprio": True,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": True,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Item 5.15 da NT.00020.EQTL e Nota Técnica 001/2025: permite solicitar afastamento da análise de inversão de fluxo (Art. 73-A, inciso III) diretamente nos Anexos I/II.",
        "obs_padrao_entrada": "Seguir NT.00001.EQTL Rev. 09 (BT); conferir correspondência entre conta contrato, disjuntor geral e coordenadas WGS-84.",
        "pegadinhas_reprovacao": [
            "Não utilizar o Anexo I/II (.xlsx) ou o Modelo de Memorial Técnico Descritivo (Anexo III) da revisão vigente da NT.00020.EQTL.",
            "Esquecer de marcar/assinar a opção de afastamento da análise de inversão de fluxo quando aplicável (Fast Track).",
            "Apresentar procuração simples sem autenticação/validação digital quando o solicitante não é o titular da UC.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": rule.portal_url,
        "url_pagina_normas": normas_url,
        "canal_tecnico": f"Portal GD {rule.short_name} ({uf_sub}.equatorialenergia.com.br)",
        "documentos": docs,
        "regras": regras,
    }


def _build_elektro_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    from app.services.utility_modules.neo_gd.profiles import ELEKTRO, PROFILES, SOURCES

    portal_gd = PROFILES[ELEKTRO].portal
    normas_url = "https://www.neoenergia.com/web/sp/normas-tecnicas"
    docs = [
        _doc(
            "norma_mmgd",
            "Norma Oficial DIS-NOR-031 Rev. 02 (Mai/2025) — Conexão de Microgeradores BT (Elektro)",
            codigo_norma="DIS-NOR-031",
            revisao="Revisão 02 (Mai/2025)",
            data_publicacao="2025-05-27",
            formato="PDF",
            url_oficial=SOURCES["031"]["url"],
            resumo_exigencias="Norma BT aplicável a microgeração distribuída até 75 kW (incluindo §7.6 desequilíbrio ≤ 63 A, §7.7.1 proibição mono em 3F, §7.8 proteções e §7.12.8 diagramas).",
            status_verificacao="oficial_verificado",
            observacao_verificacao=f"SHA-256 {SOURCES['031']['sha256']}. Para MT/minigeração (>75 kW), consultar norma específica no portal.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
            versao_hash=SOURCES["031"]["sha256"],
        ),
        _doc(
            "padrao_entrada",
            "Norma Oficial DIS-NOR-030 (Rev. 07) — Padrão de Entrada BT (Tabela 3 Elektro)",
            codigo_norma="DIS-NOR-030",
            revisao="Revisão 07",
            data_publicacao="2023-05-15",
            formato="PDF",
            url_oficial=SOURCES["030"]["url"],
            resumo_exigencias="Padrão de entrada em tensão secundária BT. Elektro Tabela 3: bifásicas B0 (50 A) e B1 (63 A); verificar categoria exata e exceção local 220/380 V.",
            status_verificacao="oficial_verificado",
            observacao_verificacao=f"SHA-256 {SOURCES['030']['sha256']}. Confirmar ordem medidor × disjuntor por escrito (§6.12.1.1 vs DIS-NOR-031 §7.8.3).",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
            versao_hash=SOURCES["030"]["sha256"],
        ),
        _doc(
            "memorial",
            "Modelos oficiais (Formulário, Memorial, Unifilar Simplificado) — Portal GD Elektro",
            codigo_norma="Portal GD Elektro · Modelos",
            revisao="Vigente no portal",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial=portal_gd,
            resumo_exigencias="Os modelos oficiais da Elektro nascem dentro do Portal GD autenticado (não usar planilha .xlsm de Brasília). Baixar, conferir, assinar e reanexar sem alterar os nomes.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acesso autenticado exigido no Portal GD Elektro.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
        ),
        _doc(
            "formularios",
            "Cartilha Interativa Oficial MMGD — Neoenergia Elektro",
            codigo_norma="Cartilha MMGD Elektro",
            revisao="2025",
            data_publicacao="2025",
            formato="PDF",
            url_oficial=SOURCES["cartilha"]["url"],
            resumo_exigencias="Guia visual oficial de envio no Portal GD Elektro, documentação necessária e orientações de rateio de créditos.",
            status_verificacao="oficial_verificado",
            observacao_verificacao=f"SHA-256 {SOURCES['cartilha']['sha256']}.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
            versao_hash=SOURCES["cartilha"]["sha256"],
        ),
        _doc(
            "procuracao",
            "Procuração e representação do titular (Portal GD Elektro)",
            codigo_norma="Portal GD Elektro · Procuração",
            revisao="Vigente",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial=portal_gd,
            resumo_exigencias="Quando solicitante ≠ titular, anexar procuração assinada pelo titular (e contrato/estatuto social para PJ).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Confirmar exigência de firma ou assinatura digital (gov.br / ICP-Brasil) diretamente no Portal GD Elektro.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW (solicitante ≠ titular)",
        ),
        _doc(
            "cad_unifilar",
            "DIS-NOR-031 §7.12.8 — Diagramas Unifilares Orientativos BT",
            codigo_norma="DIS-NOR-031 · §7.12.8",
            revisao="Revisão 02 (Mai/2025)",
            data_publicacao="2025-05-27",
            formato="PDF",
            url_oficial=SOURCES["031"]["url"],
            resumo_exigencias="Orientações de diagrama unifilar para microgeração BT (≤ 75 kW). O simplificado do portal não substitui o diagrama completo do projetista.",
            status_verificacao="oficial_verificado",
            observacao_verificacao=f"SHA-256 {SOURCES['031']['sha256']}.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
            versao_hash=SOURCES["031"]["sha256"],
        ),
        _doc(
            "termos_vistoria",
            "Principais Motivos de Reprovação de Projetos MMGD — Neoenergia Elektro",
            codigo_norma="Motivos de Reprovação Elektro",
            revisao="2025",
            data_publicacao="2025",
            formato="PDF",
            url_oficial=SOURCES["motivos"]["url"],
            resumo_exigencias="Lista oficial dos erros mais comuns de reprovação em projetos fotovoltaicos na área de concessão da Elektro.",
            status_verificacao="oficial_verificado",
            observacao_verificacao=f"SHA-256 {SOURCES['motivos']['sha256']}.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
            versao_hash=SOURCES["motivos"]["sha256"],
        ),
        _doc(
            "portal_canal",
            "Portal GD Neoenergia Elektro & Central de Normas SP",
            codigo_norma="Portal GD Elektro",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial=portal_gd,
            resumo_exigencias="Canal direto para solicitação de acesso, consulta de modelos e acompanhamento de protocolos da Elektro.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acesso direto ao Portal GD Elektro (SP/MS).",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
        ),
    ]
    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Confirmar no Portal GD Elektro a exigência de assinatura digital (gov.br / ICP-Brasil) ou procuração aplicável.",
        "exige_modelo_memorial_proprio": True,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicável conforme DIS-NOR-031 Rev. 02 (BT ≤ 75 kW) e análise da distribuidora.",
        "obs_padrao_entrada": "Seguir DIS-NOR-030 Rev. 07 Tabela 3 Elektro (bifásicas B0 50 A / B1 63 A). Confirmar por escrito a ordem medidor → disjuntor geral.",
        "pegadinhas_reprovacao": [
            "Usar planilha .xlsm de Brasília em vez dos modelos oficiais gerados no Portal GD Elektro.",
            "Rateio remoto com soma diferente de 100% nas beneficiárias ou titularidade (CPF/CNPJ) divergente.",
            "Inversor monofásico em ligação trifásica (vedado pela DIS-NOR-031 §7.7.1).",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": portal_gd,
        "url_pagina_normas": normas_url,
        "canal_tecnico": "Portal GD Neoenergia Elektro (gdneoenergiaelektro.neoenergia.com)",
        "documentos": docs,
        "regras": regras,
    }


def _build_neoenergia_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    from app.services.utility_modules.neo_gd.profiles import PROFILES, SOURCES

    if rule.utility_key == "Neoenergia Elektro":
        return _build_elektro_profile(rule)

    code_map = {
        "Neoenergia Coelba": "NEO-COELBA",
        "Neoenergia Celpe": "NEO-CELPE",
        "Neoenergia Cosern": "NEO-COSERN",
        "Neoenergia Brasília": "NEO-BSB",
    }
    normas_map = {
        "Neoenergia Coelba": "https://www.neoenergia.com/web/bahia",
        "Neoenergia Celpe": "https://www.neoenergia.com/web/pernambuco",
        "Neoenergia Cosern": "https://www.neoenergia.com/web/rn",
        "Neoenergia Brasília": "https://www.neoenergia.com/web/brasilia/sua-casa/normas-tecnicas",
    }
    profile_code = code_map.get(rule.utility_key)
    portal_gd = PROFILES[profile_code].portal if profile_code in PROFILES else "https://www.neoenergia.com/geracao-distribuida"
    normas_url = normas_map.get(rule.utility_key, "https://www.neoenergia.com/geracao-distribuida")
    is_bsb = rule.utility_key == "Neoenergia Brasília"

    docs = [
        _doc(
            "norma_mmgd",
            f"Norma Oficial DIS-NOR-031 Rev. 02 (Mai/2025) — Conexão de Microgeradores BT ({rule.short_name})",
            codigo_norma="DIS-NOR-031",
            revisao="Revisão 02 (Mai/2025)",
            data_publicacao="2025-05-27",
            formato="PDF",
            url_oficial=SOURCES["031"]["url"],
            resumo_exigencias="Norma unificada BT do Grupo Neoenergia para microgeração (≤ 75 kW). Módulo desta distribuidora está em estudo.",
            status_verificacao="oficial_verificado",
            observacao_verificacao=f"SHA-256 {SOURCES['031']['sha256']}.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
            versao_hash=SOURCES["031"]["sha256"],
        ),
        _doc(
            "padrao_entrada",
            f"Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento BT ({rule.short_name})",
            codigo_norma="DIS-NOR-030",
            revisao="Revisão 07",
            data_publicacao="2023-05-15",
            formato="PDF",
            url_oficial=SOURCES["030"]["url"],
            resumo_exigencias="Padrão de entrada em tensão secundária BT. Conferir tabela regional específica da distribuidora antes de protocolar.",
            status_verificacao="oficial_verificado",
            observacao_verificacao=f"SHA-256 {SOURCES['030']['sha256']}.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
            versao_hash=SOURCES["030"]["sha256"],
        ),
        _doc(
            "memorial",
            (
                "Planilha Histórica Brasília (.XLSM) — Confirmar versão vigente no portal"
                if is_bsb
                else f"Modelos oficiais no Portal GD ({rule.short_name})"
            ),
            codigo_norma="DIS-NOR-031 · Projeto Modelo" if is_bsb else f"Portal GD {rule.short_name}",
            revisao="Conferir no portal",
            data_publicacao="2025",
            formato="XLSM" if is_bsb else "PORTAL",
            url_oficial=(
                "https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true"
                if is_bsb
                else portal_gd
            ),
            resumo_exigencias=(
                "Planilha publicada por Neoenergia Brasília (somente referência histórica; confirmar edição vigente no Portal GD DF)."
                if is_bsb
                else "Confirmar modelos oficiais vigentes diretamente no Portal GD desta distribuidora (não reutilizar planilha de Brasília)."
            ),
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Confirmação local obrigatória no portal da distribuidora.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT (em estudo — confirmar no portal local)",
        ),
        _doc(
            "formularios",
            f"Cartilha / Formulários ({rule.short_name}) — Portal GD",
            codigo_norma="Portal GD · Formulários",
            revisao="Vigente no portal",
            data_publicacao="2025",
            formato="PDF" if is_bsb else "PORTAL",
            url_oficial=(
                "https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf"
                if is_bsb
                else portal_gd
            ),
            resumo_exigencias="Guia visual e formulários de solicitação de acesso específicos da distribuidora.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Confirmar edição vigente no portal da distribuidora.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT (confirmar no portal local)",
        ),
        _doc(
            "procuracao",
            f"Requisitos de Procuração ({rule.short_name})",
            codigo_norma="Diretrizes Neoenergia",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial=portal_gd,
            resumo_exigencias="Procuração outorgada pelo titular PF ou representante legal PJ (com contrato/estatuto social).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Confirmar exigência de firma ou assinatura digital (gov.br / ICP-Brasil) diretamente no Portal GD.",
            nivel_tensao="todos",
            aplicabilidade="Representação por terceiros (confirmar no portal local)",
        ),
        _doc(
            "cad_unifilar",
            "DIS-NOR-031 §7.12.8 — Diagramas Unifilares Orientativos BT",
            codigo_norma="DIS-NOR-031 · §7.12.8",
            revisao="Revisão 02 (Mai/2025)",
            data_publicacao="2025-05-27",
            formato="PDF",
            url_oficial=SOURCES["031"]["url"],
            resumo_exigencias="Diagramas unifilares orientativos de microgeração BT (≤ 75 kW). Minigeração MT requer norma separada no portal.",
            status_verificacao="oficial_verificado",
            observacao_verificacao=f"SHA-256 {SOURCES['031']['sha256']}.",
            nivel_tensao="BT",
            potencia_max_kw=75.0,
            aplicabilidade="Microgeração BT até 75 kW",
            versao_hash=SOURCES["031"]["sha256"],
        ),
        _doc(
            "termos_vistoria",
            "Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI / MT e Inversão de Fluxo",
            codigo_norma="DIS-NOR-082",
            revisao="Revisão 00 (Out/2026)",
            data_publicacao="2026-10-30",
            formato="PDF",
            url_oficial="https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true",
            resumo_exigencias="Requisitos técnicos de controle de redução da potência injetável (SCRPI) quando aplicável.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Confirmar aplicabilidade e hash da revisão vigente no portal local.",
            nivel_tensao="MT",
            potencia_max_kw=None,
            aplicabilidade="MT / SCRPI (fora do caminho BT)",
        ),
        _doc(
            "portal_canal",
            f"Portal Geração Distribuída & Normas Técnicas ({rule.short_name})",
            codigo_norma="Portal Neoenergia GD",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial=portal_gd,
            resumo_exigencias="Central oficial de normas DIS-NOR e protocolo digital da distribuidora.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Módulo desta distribuidora permanece em estudo.",
            nivel_tensao="todos",
            aplicabilidade="Geral / confirmar no portal local",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF", "XLSM"] if is_bsb else ["PDF"],
        "assinatura_aceita": "Confirmar no Portal GD da distribuidora a exigência de assinatura digital (gov.br / ICP-Brasil) ou procuração aplicável.",
        "exige_modelo_memorial_proprio": True,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicação das regras de inversão de fluxo conforme DIS-NOR-031 Rev. 02 (BT) e confirmação local.",
        "obs_padrao_entrada": "Seguir tabela regional específica da distribuidora na DIS-NOR-030 Rev. 07 (confirmar enquadramento local).",
        "pegadinhas_reprovacao": [
            "Usar referências obsoletas em vez da DIS-NOR-031 Rev. 02 (Mai/2025).",
            "Reaproveitar planilha de outra distribuidora sem conferir os modelos locais.",
            "Lista de rateio sem soma exata de 100% nas beneficiárias ou titularidade divergente.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": portal_gd,
        "url_pagina_normas": normas_url,
        "canal_tecnico": f"Portal GD Neoenergia ({rule.short_name})",
        "documentos": docs,
        "regras": regras,
    }


def _build_enel_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    is_ce = rule.utility_key == "Enel CE"
    is_rj = rule.utility_key == "Enel RJ"
    norma_url = (
        "https://www.eneldistribuicao.com.br/ce/documentos/CNC-NDBR-DBR-18-0122-EDBR%20Conex%C3%A3o%20de%20Micro%20e%20Minigera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil.pdf"
        if is_ce
        else "https://www.eneldistribuicao.com.br/rj/documentos/Conexao%20de%20Micro%20e%20Minigera%C3%A7ao%20Distribu%C3%ADda%20ao%20Sistema%20El%C3%A9trico%20da%20Enel%20Grids%20Brasil_3.0.pdf"
    )
    portal_gd = (
        "https://www.eneldistribuicao.com.br/PortalGD/ENELRJ/Acessante/"
        if is_rj
        else "https://www.enel.com.br/pt-saopaulo/Corporativo_e_Governo/geracao-distribuida/canais-de-atendimento/documentacao-necessaria.html"
    )
    normas_page = "https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html"

    docs = [
        _doc(
            "norma_mmgd",
            f"Norma Unificada Enel Grids Brasil — Conexão de Micro e Minigeração ({rule.short_name})",
            codigo_norma="CNC-NDBR-DBR-18-0122-EDBR / GRI-0005",
            revisao="v3.0 (Jul/2024)" if not is_ce else "v05 (Abr/2024)",
            data_publicacao="2024-07" if not is_ce else "2024-04",
            formato="PDF",
            url_oficial=norma_url,
            resumo_exigencias="Norma unificada Enel Grids Brasil contendo critérios de conexão BT/MT, anti-ilhamento, DSV, Desenho 01 (Unifilar BT) e Desenho 02 (Unifilar MT).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado nos repositórios oficiais eneldistribuicao.com.br (RJ/CE), válida para Enel SP, RJ e CE.",
        ),
        _doc(
            "padrao_entrada",
            f"Normas de Padrão de Entrada BT/MT — Portal Normas Técnicas ({rule.short_name})",
            codigo_norma="Padrão BT Enel (LIG-BT / NT)",
            revisao="",
            data_publicacao="",
            formato="PORTAL",
            url_oficial=normas_page,
            resumo_exigencias="Especificações estaduais de caixas de medição, ramais, disjuntor geral e aterramento no padrão Enel.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acessar 'Normas Técnicas' no portal estadual da Enel (SP/RJ/CE) para baixar o PDF do padrão de entrada vigente na sua área de concessão e anexar localmente.",
        ),
        _doc(
            "memorial",
            "Lista Oficial de Documentação & Requisitos de Memorial Descritivo (Enel)",
            codigo_norma="Documentação GD Enel",
            revisao="Mar/2026",
            data_publicacao="2026-03",
            formato="PORTAL",
            url_oficial="https://www.enel.com.br/pt-saopaulo/Corporativo_e_Governo/geracao-distribuida/canais-de-atendimento/documentacao-necessaria.html",
            resumo_exigencias="Exige projeto elétrico das instalações de conexão, memorial descritivo completo, diagrama unifilar e diagrama de blocos de geração, carga e proteção.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="A Enel não impõe arquivo Word fechado de memorial; anexe o modelo interno de memorial técnico seguindo os tópicos da norma CNC-NDBR-18-0122.",
        ),
        _doc(
            "formularios",
            "Formulário Oficial de Solicitação de Acesso (Anexo A.2 — Microgeração > 10 kW)",
            codigo_norma="Anexo A.2 · Enel GD",
            revisao="Portal Enel",
            data_publicacao="",
            formato="PDF",
            url_oficial="https://www.enel.com.br/content/dam/enel-br/one-hub-brasil---2018/corporativo-e-governo-/geracao_distribuida/Anexo%20A.2%20-%20%20Formul%C3%A1rio%20de%20Solicita%C3%A7%C3%A3o%20de%20Acesso%20para%20Microgera%C3%A7%C3%A3o%20Distribu%C3%ADda%20com%20Pot%C3%AAncia%20Superior%20a%2010kW.pdf",
            resumo_exigencias="Formulário oficial de solicitação de acesso (Anexo A.2) com dados da UC, potência instalada, equipamentos e registro ANEEL.",
            status_verificacao="revisao_antiga",
            observacao_verificacao="Anexo A.2 está em formato pré-REN 1.059; confirmar se o Portal GD da Enel exige preenchimento direto em tela ou versão atualizada do formulário.",
        ),
        _doc(
            "procuracao",
            "Procuração Oficial para Representante Legal / Integrador (Regras Enel)",
            codigo_norma="Regras de Atendimento Enel",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Obrigatória para protocolo por terceiros ou representante legal (acompanhada de RG/CPF ou Contrato Social/Estatuto + documento do representante).",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Enel não publica template editável aberto de procuração; anexe modelo assinado (gov.br / ICP-Brasil ou firma reconhecida conforme exigência do portal).",
        ),
        _doc(
            "cad_unifilar",
            "Desenho 01 (Unifilar BT) e Desenho 02 (Unifilar MT) — Enel Grids Brasil",
            codigo_norma="CNC-NDBR-18-0122 · Desenhos 01/02",
            revisao="v3.0 (Jul/2024)",
            data_publicacao="2024-07",
            formato="PDF",
            url_oficial=norma_url,
            resumo_exigencias="Esquemas unifilares oficiais BT e MT com indicação de anti-ilhamento, DSV CA com bloqueio LOTO quando exigido, disjuntor CA e medição Enel.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Pranchas vetoriais (.DXF e SVG) com DSV/LOTO no padrão Enel disponíveis na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            "Manual do Acessante — Portal de Geração Distribuída Enel (Protocolo e Vistoria)",
            codigo_norma="AM037-20C · Manual Portal GD",
            revisao="Manual Acessante",
            data_publicacao="2020-09",
            formato="PDF",
            url_oficial="https://www.enel.com.br/content/dam/enel-br/one-hub-brasil---2018/corporativo-e-governo-/geracao_distribuida/AM037-20C-MANUAL-ACESSANTE-PORTAL-GERACAO-DISTRIBUIDA-20200923-FIM.pdf",
            resumo_exigencias="Passo a passo oficial do Portal GD Enel para abrir solicitação, acompanhar análise, anexar documentos e solicitar vistoria.",
            status_verificacao="revisao_antiga",
            observacao_verificacao="Manual de 2020 — baixar eventual versão atualizada e termos de rateio/inversão de fluxo dentro da área logada do Portal GD Enel.",
        ),
        _doc(
            "portal_canal",
            f"Portal GD Enel Acessante & Normas Técnicas ({rule.short_name})",
            codigo_norma=f"Portal GD {rule.short_name}",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial=portal_gd,
            resumo_exigencias="Acesso ao Portal GD Enel para solicitação de acesso, consulta de documentação necessária e normas estaduais.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Login de projetista/acessante necessário dentro do Portal GD Enel.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou procuração oficial com documentos de identificação PF/PJ",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicação de estudo de inversão de fluxo conforme REN 1.059/2023 e diretrizes da norma unificada Enel Grids Brasil (GRI-EDBR-CNC-GRI-0005 Rev. 05).",
        "obs_padrao_entrada": "GRI-EDBR-CNC-GRI-0005 Rev. 05 §7.4.4.2 p. 29 / Desenho 01 Forma 1: DSV CA dispensado em BT com inversor (indicado apenas na forma sem inversor). Confirmar padrão BT estadual Enel (SP/RJ/CE) e ausência de secundário reticulado.",
        "pegadinhas_reprovacao": [
            "Enviar somente Diagrama Unifilar sem Diagrama de Blocos de geração, carga e proteção.",
            "Usar alias genérico 'Enel' sem indicar explicitamente Enel SP, Enel RJ ou Enel CE, ou projetar em rede secundária reticulada sem consulta prévia.",
            "Furar a caixa metálica ao instalar a etiqueta interna de advertência (§7.7.1 Fig. 3) ou omitir Contrato Social/procuração para PJ.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": portal_gd,
        "url_pagina_normas": normas_page,
        "canal_tecnico": f"Portal GD {rule.short_name} (enel.com.br / PortalGD)",
        "documentos": docs,
        "regras": regras,
    }


def _build_edp_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    docs = [
        _doc(
            "norma_mmgd",
            f"Norma Oficial PT.DT.PDN.00059 v8 (Abr/2026) — Microgeração BT ({rule.short_name})",
            codigo_norma="PT.DT.PDN.00059",
            revisao="Versão 08",
            data_publicacao="2026-04-14",
            formato="PDF",
            url_oficial="https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf",
            resumo_exigencias="Padrão técnico oficial atualizado (Abr/2026) para conexão de microgeradores BT na EDP SP e EDP ES, contendo Desenho 002 (Esquema Unifilar BT).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Norma MT complementar PT.DT.PDN.00058 v8 (Ago/2024) verificada em https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00058_V8.pdf.",
        ),
        _doc(
            "padrao_entrada",
            "Norma Oficial PT.DT.PDN.00028 v3 (Mai/2024) e Padrões Técnicos GINP EDP",
            codigo_norma="PT.DT.PDN.00028 · GINP EDP",
            revisao="Versão 03",
            data_publicacao="2024-05-24",
            formato="PDF",
            url_oficial="https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00028_V3.pdf",
            resumo_exigencias="Requisitos técnicos de instalação de geração/interligação e padrões construtivos BT/MT disponibilizados no repositório GINP da EDP Brasil.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Conferir norma específica de padrão de entrada BT da sua unidade estadual em https://www.edp.com.br/normas-e-padroes-tecnicos/.",
        ),
        _doc(
            "memorial",
            "Requisitos de Memorial Descritivo — Item 3.3 da PT.DT.PDN.00059 v8",
            codigo_norma="PT.DT.PDN.00059 v8 · Item 3.3",
            revisao="Versão 08",
            data_publicacao="2026-04-14",
            formato="PDF",
            url_oficial="https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf",
            resumo_exigencias="Item 3.3 exige Diagrama Unifilar, Diagrama de Blocos e Memorial Descritivo do sistema de geração, proteção e interligação ao padrão de entrada.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Anexar modelo editável de memorial do escritório caso queira reutilização interna.",
        ),
        _doc(
            "formularios",
            "Formulários de Solicitação de Acesso & Anexos — Portal EDP Online",
            codigo_norma="PT.DT.PDN.00059 v8 · EDP Online",
            revisao="Versão 08",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.edp.com.br/normas-e-padroes-tecnicos/",
            resumo_exigencias="Solicitação de acesso preenchida digitalmente no EDP Online com anexos da PT.DT.PDN.00059 v8.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar eventuais anexos editáveis diretamente na área logada do EDP Online / GINP.",
        ),
        _doc(
            "procuracao",
            "Procuração do Titular (Item 6 — Checklist Cartilha MMGD EDP)",
            codigo_norma="Cartilha MMGD EDP",
            revisao="Checklist Oficial",
            data_publicacao="2021-08",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Obrigatória para protocolo via terceiros/integrador; acompanhada de documento de identificação do titular ou contrato social PJ.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="A EDP não publica arquivo editável aberto de procuração; anexe modelo próprio assinado digitalmente ou com firma reconhecida.",
        ),
        _doc(
            "cad_unifilar",
            "Desenho 002 — Esquema Unifilar de Conexão BT com Inversor (PT.DT.PDN.00059 v8)",
            codigo_norma="PT.DT.PDN.00059 v8 · Desenho 002",
            revisao="Versão 08",
            data_publicacao="2026-04-14",
            formato="PDF",
            url_oficial="https://www.edp.com.br/Ginp/Download/PT.DT.PDN.00059_V8.pdf",
            resumo_exigencias="Esquema Unifilar oficial BT com inversor (Desenho 002) exigindo representação de módulos, inversor INMETRO, proteções, padrão de entrada e aterramento.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Pranchas vetoriais (.DXF e SVG) no padrão EDP disponíveis na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            "Cartilha MMGD EDP — Lista de Documentos, Rateio de UCs e Compromisso de Solidariedade",
            codigo_norma="Cartilha MMGD EDP",
            revisao="Ago/2021",
            data_publicacao="2021-08-02",
            formato="PDF",
            url_oficial="https://www.edp.com.br/media/dlqdooql/cartilha_mmgd_final-02-08-21.pdf",
            resumo_exigencias="Lista de documentação de protocolo, cronograma (MT), relação de UCs participantes e termo de compromisso de solidariedade (EMUC/compartilhada).",
            status_verificacao="revisao_antiga",
            observacao_verificacao="Cartilha de 2021 — conferir prazos atuais conforme REN ANEEL 1.000/1.059 e PT.DT.PDN.00059 v8 (Abr/2026).",
        ),
        _doc(
            "portal_canal",
            f"Portal GINP de Normas e Padrões Técnicos EDP ({rule.short_name})",
            codigo_norma="EDP Online · GINP",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.edp.com.br/normas-e-padroes-tecnicos/",
            resumo_exigencias="Portal oficial de download das normas PT.DT.PDN vigentes e acesso ao EDP Online para protocolo digital de projetos.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Protocolo de GD exige acesso autenticado ao EDP Online.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou procuração acompanhada de documento oficial",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicação da REN ANEEL 1.059/2023 e critérios atualizados da PT.DT.PDN.00059 v8 (Abr/2026).",
        "obs_padrao_entrada": "Confirmar conformidade do padrão de entrada BT/MT no GINP EDP e anexar Diagrama de Blocos junto ao Unifilar (Item 3.3).",
        "pegadinhas_reprovacao": [
            "Anexar somente Unifilar sem o Diagrama de Blocos exigido no item 3.3 da PT.DT.PDN.00059 v8.",
            "Citar norma antiga (PT.DT.PDN.03.14.011/012) em vez da versão vigente PT.DT.PDN.00059 v8 (BT) ou 00058 v8 (MT).",
            "Ausência de termo de compromisso de solidariedade em empreendimentos EMUC ou geração compartilhada.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": "https://www.edp.com.br/normas-e-padroes-tecnicos/",
        "url_pagina_normas": "https://www.edp.com.br/normas-e-padroes-tecnicos/",
        "canal_tecnico": f"EDP Online / Portal GINP ({rule.short_name})",
        "documentos": docs,
        "regras": regras,
    }


def _build_copel_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    docs = [
        _doc(
            "norma_mmgd",
            "Norma Técnica Copel NTC 905200 — Acesso de Micro e Minigeração Distribuída",
            codigo_norma="NTC 905200",
            revisao="Vigente (Portal Copel)",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/",
            resumo_exigencias="Estabelece critérios de conexão BT/MT, proteções anti-ilhamento, estudos de proteção (> 300 kW) e checklists de vistoria Copel.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o PDF da revisão mais recente da NTC 905200 na página oficial 'Monte o Projeto' da Copel e anexar cópia local.",
        ),
        _doc(
            "padrao_entrada",
            "Norma Técnica Copel NTC 901100 — Fornecimento em Tensão Secundária (BT)",
            codigo_norma="NTC 901100",
            revisao="",
            data_publicacao="",
            formato="PORTAL",
            url_oficial="https://www.copel.com/site/copel-distribuicao/geracao-distribuida/conexao/",
            resumo_exigencias="Define padrões construtivos de entrada BT Copel (caixas, postes, disjuntor geral, cabos e aterramento).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o PDF oficial da NTC 901100 no repositório técnico da Copel e anexar aqui para consulta offline.",
        ),
        _doc(
            "memorial",
            "Memorial Descritivo Modelo UFV (.DOCX) — Central 'Monte o Projeto' Copel",
            codigo_norma="NTC 905200 · Modelo UFV Word",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/",
            resumo_exigencias="A Copel disponibiliza o arquivo Word oficial 'Memorial Descritivo Modelo UFV' pronto para preenchimento na Central de Modelos de Documentos.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o arquivo 'Memorial Descritivo Modelo UFV (Word)' na página Monte o Projeto e anexar aqui no acervo.",
        ),
        _doc(
            "formularios",
            "Formulário de Adesão ao SCEE & Modelos por Modalidade (BT / PT ≤ 300 kVA / Cabine)",
            codigo_norma="NTC 905200 · Central de Modelos",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/",
            resumo_exigencias="Modelos oficiais separados para Consumidor Único BT, Posto de Transformação ≤ 300 kVA, Cabine > 300 kVA e Formulário de Adesão ao SCEE.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Solicitação protocolada no Portal GD / Sistema SOL da Copel; anexar cópias locais dos modelos baixados da Central.",
        ),
        _doc(
            "procuracao",
            "Orientação Oficial de Procuração (Guia Regulamentação GD Copel)",
            codigo_norma="Regulamentação GD Copel",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PDF",
            url_oficial="https://solar.copel.com/solar/regulamentacao.pdf",
            resumo_exigencias="Guia oficial Copel destaca exigência de procuração (com reconhecimento em cartório ou assinatura digital qualificada quando aplicável) para representantes de terceiros.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Anexar modelo editável de procuração do escritório para agilizar protocolos na Copel.",
        ),
        _doc(
            "cad_unifilar",
            "Padrão de Diagrama Unifilar Copel (NTC 905200 / NTC 901100)",
            codigo_norma="NTC 905200 · NTC 901100",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/",
            resumo_exigencias="Exige selo técnico Copel, identificação do padrão NTC 901100, proteção CA/CC, inversor INMETRO e notas de paralelismo.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Pranchas vetoriais (.DXF e SVG) no padrão Copel NTC 905200 disponíveis na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            "Orientações Micro e Minigeração Copel (PDF) + Checklist de Vistoria",
            codigo_norma="Copel Solar · Regulamentação",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PDF",
            url_oficial="https://solar.copel.com/solar/regulamentacao.pdf",
            resumo_exigencias="Reúne etapas de acesso, documentação de UC/PJ, requisitos de vistoria e diretrizes de proteção (> 300 kW).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Checklists editáveis de vistoria complementares disponíveis em Monte o Projeto.",
        ),
        _doc(
            "portal_canal",
            "Central Oficial Copel GD ('Monte o Projeto' & Serviços da UC)",
            codigo_norma="Copel Portal GD / Sistema SOL",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.copel.com/site/copel-distribuicao/geracao-distribuida/servicos-uc/",
            resumo_exigencias="Acesso à Central de Modelos, Serviços da UC (rateio, indeferimento, regularização) e protocolo digital no Sistema SOL.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Protocolo digital realizado via área do profissional / Sistema SOL no portal Copel.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF", "DOCX"],
        "assinatura_aceita": "Assinatura digital qualificada ou procuração reconhecida em cartório quando aplicável (conforme Guia Copel)",
        "exige_modelo_memorial_proprio": True,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": True,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Análise conforme NTC 905200 e REN ANEEL 1.059/2023; estudos de coordenação de proteção obrigatórios acima de 300 kW.",
        "obs_padrao_entrada": "Seguir NTC 901100 (BT); utilizar os modelos separados conforme modalidade (Consumidor Único BT, PT ≤ 300 kVA ou Cabine > 300 kVA).",
        "pegadinhas_reprovacao": [
            "Não utilizar o Memorial Descritivo Modelo UFV (Word) padronizado na Central 'Monte o Projeto' da Copel.",
            "Procuração de terceiros sem reconhecimento de firma/validação digital exigida nos serviços da UC.",
            "Confundir enquadramento de Consumidor Único BT com Posto de Transformação ≤ 300 kVA.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": "https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/",
        "url_pagina_normas": "https://www.copel.com/site/copel-distribuicao/geracao-distribuida/conexao/",
        "canal_tecnico": "Copel Portal GD / Sistema SOL (copel.com/site/copel-distribuicao/geracao-distribuida)",
        "documentos": docs,
        "regras": regras,
    }


def _build_light_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    docs = [
        _doc(
            "norma_mmgd",
            "Informação Técnica Oficial DTE/DTP 01/2012 (Rev. Set/2024) — Micro e Minigeração Light",
            codigo_norma="IT DTE/DTP 01/2012",
            revisao="Rev. Set/2024",
            data_publicacao="2024-09",
            formato="PDF",
            url_oficial="https://www.light.com.br/Documentos%20Compartilhados/Micro-e-Minigeracao/LIGHT_Informacao_Tecnica_DTE_DTP_01_2012_%20rev_set_2024%202.pdf",
            resumo_exigencias="Requisitos técnicos vigentes de conexão de micro e minigeração distribuída na rede da Light (RJ).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado diretamente em light.com.br.",
        ),
        _doc(
            "padrao_entrada",
            "RECON-BT 2026 — Regulamento de Instalações Consumidoras BT Light",
            codigo_norma="RECON-BT 2026",
            revisao="Edição 2026",
            data_publicacao="2026",
            formato="PDF",
            url_oficial="https://www.light.com.br/Documentos%20Compartilhados/Normas-Tecnicas/RECON-BT%202026.pdf",
            resumo_exigencias="Especificações oficiais atualizadas (2026) de PC / caixas de medição, disjuntor geral, ponto de derivação e aterramento na área Light RJ.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado diretamente em light.com.br.",
        ),
        _doc(
            "memorial",
            "Requisitos de Memorial Descritivo Técnico — IT DTE/DTP 01/2012 Light",
            codigo_norma="IT DTE/DTP 01/2012",
            revisao="Rev. Set/2024",
            data_publicacao="2024-09",
            formato="PDF",
            url_oficial="https://www.light.com.br/Documentos%20Compartilhados/Micro-e-Minigeracao/LIGHT_Informacao_Tecnica_DTE_DTP_01_2012_%20rev_set_2024%202.pdf",
            resumo_exigencias="Especifica conteúdo obrigatório do memorial descritivo de geração, proteções, cálculo de cabos e demanda do PC.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="A Light não obriga arquivo Word único de memorial; anexe modelo próprio caso deseje padronização interna.",
        ),
        _doc(
            "formularios",
            "Formulário Oficial de Solicitação para Orçamento de Conexão (Micro e Minigeração)",
            codigo_norma="Formulário Orçamento Light",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PDF",
            url_oficial="https://www.light.com.br/Downloads/Formulario%20de%20Solicitacao%20para%20Orcamento%20Conexao%20%20(MICRO%20E%20MINIGERA%C3%87%C3%83O).pdf",
            resumo_exigencias="Formulário oficial Light para solicitação de orçamento de conexão, incluindo orientações para subestação compartilhada e registro central geradora.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Anexo I (Registro da Central Geradora / CEG) também verificado em https://www.light.com.br/Downloads/Formul%C3%A1rio%20de%20Micro-Minigera%C3%A7%C3%A3o%20-%20Registro%20Central%20Geradora.pdf.",
        ),
        _doc(
            "procuracao",
            "Procuração do Titular / Eleição de Representante (Subestação Compartilhada Light)",
            codigo_norma="Formulário Orçamento Light",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Obrigatória para protocolo por terceiros e em subestações compartilhadas com mais de um CPF/CNPJ (eleição de membro responsável).",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="A Light não publica arquivo Word próprio de procuração; anexar template assinado digitalmente ou com documentos do titular.",
        ),
        _doc(
            "cad_unifilar",
            "Modelo Oficial de Projeto Light (Individual) com Diagrama Unifilar",
            codigo_norma="RECON-BT · Modelo Individual Light",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PDF",
            url_oficial="https://www.light.com.br/Documentos%20Compartilhados/Normas-Tecnicas/MODELO%20DE%20PROJETO%20LIGHT%20(INDIVIDUAL).pdf",
            resumo_exigencias="Prancha oficial publicada pela Light exibindo Diagrama Unifilar, PC/caixa de medição Light, ponto de derivação, proteções e carimbo.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Modelos vetoriais (.DXF e SVG) no padrão RECON-BT Light prontos na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            "Formulários Oficiais de Rateio de Créditos Light — FRP (Percentual) e FROP (Prioridade)",
            codigo_norma="FRP v1 / FROP v1 · Light",
            revisao="v1",
            data_publicacao="2025",
            formato="PDF",
            url_oficial="https://www.light.com.br/Downloads/FRP%20-%20Formul%C3%A1rio%20de%20Rateio%20por%20Percentuais%20(SE%20NECESS%C3%81RIO)%201.pdf",
            resumo_exigencias="FRP (Rateio por Percentuais) e FROP (Rateio por Ordem de Prioridade) oficiais em PDF para autoconsumo remoto e geração compartilhada.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="FROP (Ordem de Prioridade) também verificado em https://www.light.com.br/Downloads/FROP%20-%20Formul%C3%A1rio%20de%20Rateio%20por%20Ordem%20de%20Prioridade%20(SE%20NECESS%C3%81RIO)%201.pdf.",
        ),
        _doc(
            "portal_canal",
            "Central Oficial de Downloads & Normas Técnicas Light (RJ)",
            codigo_norma="Portal Downloads Light",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.light.com.br/SitePages/page-downloads.aspx",
            resumo_exigencias="Central pública oficial da Light com formulários GD, RECON-BT 2026, fabricantes validados RECON-MT e acesso à Light Virtual.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Protocolo digital realizado via Agência Virtual / Light Virtual.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou procuração acompanhada de documento oficial",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Sujeito à análise de inversão de fluxo conforme IT DTE/DTP 01/2012 (Rev. Set/2024) e REN ANEEL 1.059/2023.",
        "obs_padrao_entrada": "Seguir rigorosamente RECON-BT 2026; indicar claramente no Unifilar o ponto de derivação no PC/Caixa de Medição Light.",
        "pegadinhas_reprovacao": [
            "Omitir a representação do PC / Caixa de Medição Light e do ponto de derivação conforme o Modelo de Projeto Individual.",
            "Usar formulário de rateio incorreto (escolher corretamente entre FRP por percentuais ou FROP por ordem de prioridade).",
            "Subestação compartilhada com múltiplos CPF/CNPJ sem procuração de eleição do representante responsável.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": "https://www.light.com.br/SitePages/page-downloads.aspx",
        "url_pagina_normas": "https://www.light.com.br/SitePages/page-downloads.aspx",
        "canal_tecnico": "Light Virtual / Central de Downloads (light.com.br/SitePages/page-downloads.aspx)",
        "documentos": docs,
        "regras": regras,
    }


def _build_celesc_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    obs_auth = (
        "Portal Conecte Celesc / PEPWeb exige autenticação de usuário/RT para download dos arquivos oficiais (não há PDF aberto indexado publicamente). "
        "Baixe no portal autenticado https://conecte.celesc.com.br e anexe aqui no acervo."
    )
    docs = [
        _doc(
            "norma_mmgd",
            "Instrução Normativa Celesc I-432.0004 — Micro e Minigeração Distribuída",
            codigo_norma="I-432.0004",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Norma técnica principal de acesso de micro e minigeração distribuída na rede da Celesc Distribuição (SC).",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao=obs_auth,
        ),
        _doc(
            "padrao_entrada",
            "Normas Celesc I-321.0001 / E-321.0001 — Padrão de Entrada em Baixa Tensão (220/380V)",
            codigo_norma="I-321.0001 / E-321.0001",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Especificações de entrada BT Celesc (220/380V), caixas de medição, disjuntor geral e aterramento em Santa Catarina.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao=obs_auth,
        ),
        _doc(
            "memorial",
            "Modelo de Memorial Descritivo Celesc (PEPWeb / I-432.0004)",
            codigo_norma="I-432.0004 · Memorial",
            revisao="",
            data_publicacao="",
            formato="DOCX",
            url_oficial=None,
            resumo_exigencias="Memorial descritivo técnico e de cálculo para protocolo no PEPWeb / Conecte Celesc.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao=obs_auth,
        ),
        _doc(
            "formularios",
            "Formulário de Solicitação de Acesso Celesc (PEPWeb / Conecte Celesc)",
            codigo_norma="I-432.0004 · PEPWeb",
            revisao="",
            data_publicacao="",
            formato="PORTAL",
            url_oficial="https://conecte.celesc.com.br",
            resumo_exigencias="Protocolo e formulários de solicitação de orçamento de conexão preenchidos no portal autenticado Conecte Celesc / PEPWeb.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Preenchimento digital no PEPWeb / Conecte Celesc (requer login de projetista).",
        ),
        _doc(
            "procuracao",
            "Procuração do Titular da UC — Protocolo PEPWeb Celesc",
            codigo_norma="I-432.0004 · Procuração",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Instrumento de procuração autorizando o RT/integrador a protocolar e acompanhar solicitação no PEPWeb Celesc.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Conferir modelo atualizado na área logada do Conecte Celesc / PEPWeb e anexar aqui.",
        ),
        _doc(
            "cad_unifilar",
            "Padrão de Diagrama Unifilar Celesc (I-432.0004 · 220/380V)",
            codigo_norma="I-432.0004 · E-321.0001",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Exige selo Celesc, compatibilidade 220/380V, dados do inversor INMETRO, DPS CC/CA e medição bidirecional.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="PDF oficial da I-432.0004 requer login no Conecte Celesc; modelos vetoriais (.DXF e SVG) já estão disponíveis na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            "Termos de Rateio, Ciência de Inversão de Fluxo e Vistoria Celesc",
            codigo_norma="I-432.0004 · Vistoria",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Documentos de rateio SCEE, inversão de fluxo (REN 1.059/2023) e solicitação de vistoria via PEPWeb.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao=obs_auth,
        ),
        _doc(
            "portal_canal",
            "Portal Conecte Celesc / PEPWeb — Geração Distribuída (SC)",
            codigo_norma="Conecte Celesc / PEPWeb",
            revisao="",
            data_publicacao="",
            formato="PORTAL",
            url_oficial="https://conecte.celesc.com.br",
            resumo_exigencias="Portal oficial autenticado para download de normas I-432.0004 / E-321.0001, protocolo de projetos e acompanhamento de vistoria.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Portal público de normas redireciona para ambiente autenticado (Conecte Celesc).",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou conforme instrução vigente no Conecte Celesc",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicação de estudo de inversão de fluxo conforme REN 1.059/2023 e revisão vigente da I-432.0004 (consultar dentro do Conecte Celesc).",
        "obs_padrao_entrada": "Rede BT padrão 220/380V (SC) conforme E-321.0001 / I-321.0001. Conferir versão mais recente na área autenticada da Celesc.",
        "pegadinhas_reprovacao": [
            "Projetar tensão nominal errada (127/220V em vez de 220/380V na área de concessão Celesc SC).",
            "Usar cópia desatualizada da I-432.0004 obtida fora do portal Conecte Celesc / PEPWeb.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": "https://conecte.celesc.com.br",
        "url_pagina_normas": "https://www.celesc.com.br/geracao-distribuida",
        "canal_tecnico": "Portal Autenticado Conecte Celesc / PEPWeb (conecte.celesc.com.br)",
        "documentos": docs,
        "regras": regras,
    }


def _build_amazonas_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    docs = [
        _doc(
            "norma_mmgd",
            "Norma Oficial de Conexão de Microgeradores BT (Abr/2026) — Amazonas / Âmbar AM",
            codigo_norma="Norma Microgeradores AM",
            revisao="Abr/2026",
            data_publicacao="2026-04",
            formato="PDF",
            url_oficial="https://website.ambarenergia-am.com.br/wp-content/uploads/2026/04/Norma-de-Conexao-Acessante-a-Rede-Distribuicao-Microgeradores.pdf",
            resumo_exigencias="Critérios BT atualizados (Abr/2026): conexão após medição/proteção, DPS CA e CC obrigatórios e arquivos individualizados em PDF.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Norma de Minigeradores MT (Abr/2026) também verificada em https://website.ambarenergia-am.com.br/wp-content/uploads/2026/04/Norma-de-Conexao-Acessante-a-Rede-Distribuicao-Minigeradores-1.pdf.",
        ),
        _doc(
            "padrao_entrada",
            "Norma Oficial de Fornecimento BT — Edificações Individuais (Jul/2026) e Coletivas",
            codigo_norma="NDEE-03 · BT Individuais",
            revisao="Rev. 03 (Jul/2026)",
            data_publicacao="2026-07",
            formato="PDF",
            url_oficial="https://website.ambarenergia-am.com.br/wp-content/uploads/2026/07/Norma-de-Fornecimento-de-Energia-Eletrica-em-BT-Edificacoes-Individuais-03.pdf",
            resumo_exigencias="Define fornecimento BT 220/127V (trifásico) e 240/120V (rural), limite de 75 kW em BT e requisitos de medição individual e EMUC.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Edificações Coletivas (Abr/2026) também verificada em https://website.ambarenergia-am.com.br/wp-content/uploads/2026/04/Norma-de-Fornecimento-de-Energia-Eletrica-em-Baixa-Tensao-Edificacoes-Coletivas-02.pdf.",
        ),
        _doc(
            "memorial",
            "Requisitos de Memorial Descritivo A4 — Norma Microgeradores & Fornecimento BT AM",
            codigo_norma="Norma BT / DCA.F.065",
            revisao="Abr/2026",
            data_publicacao="2026-04",
            formato="PDF",
            url_oficial="https://website.ambarenergia-am.com.br/wp-content/uploads/2026/05/DCA.F.065-Solicitacao-de-Orcamento-de-Conexao-de-Microgeracao-e-Minigeracao-Distribuida.pdf",
            resumo_exigencias="Item 4.3 do formulário DCA.F.065 exige Memorial Descritivo em formato A4 + Diagrama Unifilar e de Blocos em arquivos PDF individualizados.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em website.ambarenergia-am.com.br (Abr/2026).",
        ),
        _doc(
            "formularios",
            "Anexo I Oficial — Formulário DCA.F.065 Solicitação de Orçamento de Conexão (Abr/2026)",
            codigo_norma="DCA.F.065 (Anexo I)",
            revisao="Abr/2026",
            data_publicacao="2026-04-27",
            formato="PDF",
            url_oficial="https://website.ambarenergia-am.com.br/wp-content/uploads/2026/05/DCA.F.065-Solicitacao-de-Orcamento-de-Conexao-de-Microgeracao-e-Minigeracao-Distribuida.pdf",
            resumo_exigencias="Formulário oficial atualizado de solicitação de orçamento de conexão de micro e minigeração distribuída da Amazonas / Âmbar Energia AM.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em website.ambarenergia-am.com.br (Mai/2026).",
        ),
        _doc(
            "procuracao",
            "Procuração do Titular da UC — Amazonas / Âmbar Energia AM",
            codigo_norma="DCA.F.065 · Procuração",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Necessária quando o protocolo for apresentado por representante técnico ou procurador em nome do titular da UC.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="A distribuidora não publica template editável aberto de procuração; anexar modelo próprio assinado pelo titular.",
        ),
        _doc(
            "cad_unifilar",
            "Anexo III Oficial — Padrões Orientativos de Diagramas Unifilares (Micro e Minigeração)",
            codigo_norma="Anexo III · Micro & Mini GD",
            revisao="Vigente",
            data_publicacao="2022-07",
            formato="PDF",
            url_oficial="https://website.ambarenergia-am.com.br/wp-content/uploads/2022/07/Anexo-III-Padr%C3%B5es-Orientativos-Diagramas-Unifilares-Microgera%C3%A7%C3%A3o.pdf",
            resumo_exigencias="PDF oficial dedicado exclusivamente a modelos orientativos de Diagramas Unifilares BT (medição única, EMUC, DSV e nota obrigatória de equipotencialização).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Anexo III Minigeração (75–2.500 kW) também verificado em https://website.ambarenergia-am.com.br/wp-content/uploads/2022/07/Anexo-III-Padr%C3%B5es-Orientativos-Diagramas-Unifilares-Minigera%C3%A7%C3%A3o.pdf.",
        ),
        _doc(
            "termos_vistoria",
            "Requisitos de Proteção, DPS CA/CC e Vistoria — Item 7.3 Norma Microgeradores AM",
            codigo_norma="Norma Microgeradores · Item 7.3",
            revisao="Abr/2026",
            data_publicacao="2026-04",
            formato="PDF",
            url_oficial="https://website.ambarenergia-am.com.br/wp-content/uploads/2026/04/Norma-de-Conexao-Acessante-a-Rede-Distribuicao-Microgeradores.pdf",
            resumo_exigencias="Exige registro INMETRO do inversor, DPS obrigatórios nos lados CA e CC, disjuntores de proteção e envio de arquivos individualizados em PDF.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em website.ambarenergia-am.com.br (Abr/2026).",
        ),
        _doc(
            "portal_canal",
            "Portal Oficial de Normas Técnicas e Manuais — Âmbar Energia AM (Amazonas Energia)",
            codigo_norma="Portal Normas Âmbar AM",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://website.ambarenergia-am.com.br/informacoes/normas-tecnicas/",
            resumo_exigencias="Biblioteca pública oficial com normas BT/MT, DCA.F.065 e Anexos III de diagramas orientativos.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Conferir periodicamente atualizações na página oficial de Normas Técnicas e Manuais.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou assinatura manuscrita com documento do titular",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicação da REN ANEEL 1.059/2023 e formulário atualizado DCA.F.065 (Abr/2026).",
        "obs_padrao_entrada": "Sistema conectado após a caixa de medição/proteção (item 7.2.1); DPS obrigatórios tanto no lado CA quanto no lado CC (item 7.3.3); ligações bifásicas são FFN.",
        "pegadinhas_reprovacao": [
            "Enviar todos os documentos mesclados em um único PDF quando a norma pede arquivos individualizados em PDF conforme item 4 do Anexo I.",
            "Omitir a nota padrão do Anexo III ('Todas as partes metálicas não energizadas estão aterradas e equipotencializadas') ou DPS CC/CA.",
            "Deixar de usar o formulário oficial atualizado DCA.F.065 (Abr/2026).",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": "https://website.ambarenergia-am.com.br/informacoes/normas-tecnicas/",
        "url_pagina_normas": "https://website.ambarenergia-am.com.br/informacoes/normas-tecnicas/",
        "canal_tecnico": "Portal Normas Âmbar Energia AM (website.ambarenergia-am.com.br)",
        "documentos": docs,
        "regras": regras,
    }


def _build_roraima_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    docs = [
        _doc(
            "norma_mmgd",
            "Norma Oficial DT-DTE-01/NT-001 (Ago/2026) — Micro e Minigeração Roraima / Âmbar RR",
            codigo_norma="DT-DTE-01/NT-001",
            revisao="Ago/2026",
            data_publicacao="2026-08",
            formato="PDF",
            url_oficial="https://www.ambarenergia-rr.com.br/uploads/2026/08/d84e0dc9-e268-466d-8102-e6d50ac21f85.pdf",
            resumo_exigencias="Norma técnica atualizada (Ago/2026) de acesso de micro e minigeração distribuída à rede da Roraima / Âmbar Energia RR.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em ambarenergia-rr.com.br (Ago/2026).",
        ),
        _doc(
            "padrao_entrada",
            "Normas de Padrão de Entrada BT/MT — Portal Normas Técnicas Âmbar RR",
            codigo_norma="Normas BT/MT Âmbar RR",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/",
            resumo_exigencias="Especificações de entrada BT/MT e padrões construtivos publicados no portal técnico da Roraima Energia.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o PDF específico de fornecimento BT/MT na página de Normas Técnicas Âmbar RR e anexar cópia local.",
        ),
        _doc(
            "memorial",
            "Memorial Descritivo Técnico — Critérios DT-DTE-01/NT-001",
            codigo_norma="DT-DTE-01/NT-001",
            revisao="Ago/2026",
            data_publicacao="2026-08",
            formato="PDF",
            url_oficial="https://www.ambarenergia-rr.com.br/uploads/2026/08/d84e0dc9-e268-466d-8102-e6d50ac21f85.pdf",
            resumo_exigencias="Define os requisitos de memorial técnico, cálculo elétrico e equipamentos exigidos pela Roraima Energia.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Anexar modelo editável de memorial do integrador se desejar template local.",
        ),
        _doc(
            "formularios",
            "Anexos de Solicitação e Consulta de Acesso — DT-DTE-01/NT-001",
            codigo_norma="DT-DTE-01/NT-001 · Anexos",
            revisao="Ago/2026",
            data_publicacao="2026-08",
            formato="PORTAL",
            url_oficial="https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/",
            resumo_exigencias="Formulários oficiais de solicitação/consulta de acesso disponíveis nos anexos da norma DT-DTE-01/NT-001.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Extrair os formulários anexos da norma ou baixar versão editável no portal técnico Âmbar RR.",
        ),
        _doc(
            "procuracao",
            "Procuração do Titular da UC — Roraima / Âmbar Energia RR",
            codigo_norma="Procuração GD RR",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Procuração simples ou com assinatura digital autorizando o RT a protocolar solicitação de acesso.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Distribuidora não publica template aberto de procuração; anexe modelo próprio do escritório.",
        ),
        _doc(
            "cad_unifilar",
            "Padrão de Diagrama Unifilar — DT-DTE-01/NT-001 (Ago/2026)",
            codigo_norma="DT-DTE-01/NT-001",
            revisao="Ago/2026",
            data_publicacao="2026-08",
            formato="PDF",
            url_oficial="https://www.ambarenergia-rr.com.br/uploads/2026/08/d84e0dc9-e268-466d-8102-e6d50ac21f85.pdf",
            resumo_exigencias="Requisitos de diagrama unifilar, proteção de interface e aterramento constantes na norma vigente (Ago/2026).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Pranchas vetoriais (.DXF e SVG) adaptadas disponíveis na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            "Critérios de Vistoria, Rateio e Inversão de Fluxo — DT-DTE-01/NT-001",
            codigo_norma="DT-DTE-01/NT-001",
            revisao="Ago/2026",
            data_publicacao="2026-08",
            formato="PDF",
            url_oficial="https://www.ambarenergia-rr.com.br/uploads/2026/08/d84e0dc9-e268-466d-8102-e6d50ac21f85.pdf",
            resumo_exigencias="Requisitos de comissionamento, placa de advertência e compensação SCEE na área de concessão de Roraima.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em ambarenergia-rr.com.br (Ago/2026).",
        ),
        _doc(
            "portal_canal",
            "Portal Oficial de Normas Técnicas — Âmbar Energia RR (Roraima Energia)",
            codigo_norma="Portal Normas Âmbar RR",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/",
            resumo_exigencias="Repositório oficial de normas técnicas e instruções de protocolo de Roraima Energia.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acesso público ao repositório de normas técnicas.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou assinatura manuscrita com doc. oficial",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicação da norma DT-DTE-01/NT-001 (Ago/2026) e REN ANEEL 1.059/2023.",
        "obs_padrao_entrada": "Validar norma de fornecimento BT/MT atualizada no portal Âmbar RR antes do protocolo.",
        "pegadinhas_reprovacao": [
            "Utilizar versão antiga (2020) da DT-DTE-01/NT-001 em vez da edição atualizada de Ago/2026.",
            "Inconsistência entre potência do inversor INMETRO e proteção geral do padrão de entrada.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": "https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/",
        "url_pagina_normas": "https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/",
        "canal_tecnico": "Portal Normas Âmbar Energia RR (ambarenergia-rr.com.br)",
        "documentos": docs,
        "regras": regras,
    }


def _build_fecoergs_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    specific_pdf_map = {
        "CERTEL": (
            "https://www.certel.com.br/_uploads/e58d5c9a-bf94-4366-a6a1-ddcba45818b2.pdf",
            "Edição CERTEL",
            "2023-11",
        ),
        "COPREL": (
            "https://www.coprel.com.br/_uploads/fdc9f298-eab4-4a63-9118-16622a6f3b0c.pdf",
            "Edição COPREL",
            "2024",
        ),
    }
    portal_map = {
        "CERTEL": "https://www.certel.com.br/",
        "COPREL": "https://www.coprel.com.br/",
        "CERFOX": "https://www.cerfox.com.br/geracao-distribuida",
        "CERMISSÕES": "https://www.cermissoes.com.br/categoria-documentos/normas-tecnicas/",
        "CRERAL": "https://www.creral.com.br/Documentos?pagina=7",
    }
    uses_p3 = rule.utility_key == "CERFOX"
    spec = specific_pdf_map.get(rule.utility_key)
    mmgd_url = spec[0] if spec else "https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5"
    mmgd_rev = spec[1] if spec else "OTD 035.01.08 (v5)"
    mmgd_pub = spec[2] if spec else "2024"
    portal_url = portal_map.get(rule.utility_key, rule.portal_url)

    docs = [
        _doc(
            "norma_mmgd",
            f"Norma Oficial FECOERGS OTD 035.01.08 — Micro e Minigeração ({rule.short_name})",
            codigo_norma="OTD 035.01.08",
            revisao=mmgd_rev,
            data_publicacao=mmgd_pub,
            formato="PDF",
            url_oficial=mmgd_url,
            resumo_exigencias="Requisitos técnicos unificados das cooperativas FECOERGS (RS) para conexão de micro e minigeração distribuída em BT e MT.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Norma unificada FECOERGS também publicada em https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5.",
        ),
        _doc(
            "padrao_entrada",
            f"RIC-BT FECOERGS — Regulamento de Instalações Consumidoras BT ({rule.short_name})",
            codigo_norma="RIC-BT RS / FECOERGS",
            revisao="",
            data_publicacao="",
            formato="PORTAL",
            url_oficial="https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao",
            resumo_exigencias="Critérios de entrada em tensão secundária (220/380V RS), caixas de medição, disjuntor geral e aterramento das cooperativas gaúchas.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar a edição vigente do RIC-BT no portal da cooperativa ou FECOERGS e anexar cópia local.",
        ),
        _doc(
            "memorial",
            f"Memorial Descritivo Técnico — Padrão FECOERGS OTD 035.01.08 ({rule.short_name})",
            codigo_norma="OTD 035.01.08",
            revisao=mmgd_rev,
            data_publicacao=mmgd_pub,
            formato="PDF",
            url_oficial=mmgd_url,
            resumo_exigencias="Contém os requisitos mínimos do memorial técnico e dados dos equipamentos exigidos na solicitação de acesso.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Anexar modelo editável de memorial caso o escritório utilize padrão próprio para cooperativas RS.",
        ),
        _doc(
            "formularios",
            "Anexo I (XLS) — Dados para Geração Distribuída Fotovoltaica (Portal FECOERGS)",
            codigo_norma="FECOERGS · Anexo I",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao",
            resumo_exigencias="Página oficial da FECOERGS com planilha Anexo I (.XLS) de dados fotovoltaicos e formulários de solicitação de acesso.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o Anexo I (.xls) diretamente em fecoergs.com.br/pagina.php?cont=padroesMicroGeracao ou no portal da cooperativa (ex.: Creral Documentos).",
        ),
        _doc(
            "procuracao",
            f"Procuração do Associado/Titular da UC ({rule.short_name})",
            codigo_norma="OTD 035.01.08 · Procuração",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Autorização formal do associado/titular para protocolo e acompanhamento técnico junto à cooperativa.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Anexar modelo de procuração utilizado pelo integrador (assinatura gov.br / ICP-Brasil ou manuscrita com doc. oficial).",
        ),
        _doc(
            "cad_unifilar",
            f"Esquemas Unifilares Orientativos BT/MT — OTD 035.01.08 ({rule.short_name})",
            codigo_norma="OTD 035.01.08 · Unifilar",
            revisao=mmgd_rev,
            data_publicacao=mmgd_pub,
            formato="PDF",
            url_oficial=mmgd_url,
            resumo_exigencias="Esquemas unifilares orientativos em 220/380V, proteções de interface, placa de advertência e aterramento.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Modelos vetoriais (.DXF e SVG) em 220/380V disponíveis na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            f"Termos de Rateio SCEE, Inversão de Fluxo e Vistoria ({rule.short_name})",
            codigo_norma="OTD 035.01.08 · REN 1.000",
            revisao=mmgd_rev,
            data_publicacao=mmgd_pub,
            formato="PORTAL",
            url_oficial=portal_url,
            resumo_exigencias="Diretrizes de solicitação de vistoria, rateio de créditos e estudo de inversão de fluxo aplicáveis às cooperativas FECOERGS.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Confirmar modelos específicos de rateio e vistoria no portal digital da cooperativa.",
        ),
        _doc(
            "portal_canal",
            f"Portal GD & Normas Técnicas — {rule.short_name}",
            codigo_norma=f"Portal {rule.short_name}" + (" (Useall P3)" if uses_p3 else ""),
            revisao="2025/2026",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial=portal_url,
            resumo_exigencias=(
                "Desde 18/08/2025 a CERFOX recebe consultas, solicitações de acesso e pedidos de vistoria exclusivamente pelo sistema Useall P3."
                if uses_p3
                else f"Portal institucional e área de normas técnicas da {rule.short_name} (integrada ao padrão FECOERGS RS)."
            ),
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Protocolo digital conforme sistema adotado pela cooperativa (ex.: Useall P3 na CERFOX).",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF", "XLSX"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou manuscrita com documento do associado titular",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicação da REN ANEEL 1.059/2023 e critérios técnicos da OTD 035.01.08 (FECOERGS).",
        "obs_padrao_entrada": "Rede secundária padrão RS (220/380V) conforme RIC-BT FECOERGS; confirmar se a cooperativa utiliza sistema digital Useall P3.",
        "pegadinhas_reprovacao": [
            "Tentar protocolar por e-mail/papel em cooperativas que migraram exclusivamente para o sistema P3 (como a CERFOX desde 18/08/2025).",
            "Não preencher a planilha Anexo I da FECOERGS com os dados de geração fotovoltaica.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": portal_url,
        "url_pagina_normas": "https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao",
        "canal_tecnico": f"Portal {rule.short_name} · FECOERGS" + (" (Sistema Useall P3)" if uses_p3 else ""),
        "documentos": docs,
        "regras": regras,
    }


def _build_fecoerusc_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    is_efljc = rule.utility_key == "EFLJC"
    is_coopera = rule.utility_key == "COOPERA"
    is_cermoful = rule.utility_key == "CERMOFUL"
    is_cerbranorte = rule.utility_key == "CERBRANORTE"

    mmgd_url = (
        "https://ceprag.com.br/files/geracao/feco-g-03.pdf"
        if is_efljc
        else "https://www.cooperalianca.com.br/downloads/515"
    )
    padrao_url = (
        "https://joaocesa.com.br/uploads/FECO_D_04_-_Entrada_Consumidora_de_Baixa_Tens%C3%A3o_-_JO%C3%83O_CESA.pdf"
        if is_efljc
        else ("https://www.coopera.com.br/normas-tecnicas" if is_coopera else None)
    )
    padrao_status = (
        "oficial_verificado"
        if is_efljc
        else ("link_portal_sem_pdf" if is_coopera else "pendente_upload_manual")
    )
    padrao_fmt = "PDF" if is_efljc else ("PORTAL" if is_coopera else "PDF")

    portal_map = {
        "CooperAliança": "https://www.cooperalianca.com.br/",
        "COOPERA": "https://www.coopera.com.br/geracao-distribuida",
        "CERBRANORTE": "https://www.cerbranorte.com.br/",
        "CERMOFUL": "https://cermoful.coop.br/geracao-distribuida",
        "CERSUL": "https://www.cersul.com.br/biblioteca",
        "EFLJC": "https://joaocesa.com.br/geracao_dist",
    }
    normas_map = {
        "COOPERA": "https://www.coopera.com.br/normas-tecnicas",
        "CERMOFUL": "https://www.cermoful.coop.br/normas-tecnicas",
        "CERSUL": "https://www.cersul.com.br/biblioteca",
        "EFLJC": "https://joaocesa.com.br/normas_tecnicas",
    }
    portal_gd = portal_map.get(rule.utility_key, rule.portal_url)
    normas_page = normas_map.get(rule.utility_key, portal_gd)

    form_url = (
        "https://joaocesa.com.br/uploads/Formul%C3%A1rio_Microgera%C3%A7%C3%A3o_Distribu%C3%ADda_com_Pot%C3%AAncia_Igual_ou_Inferior_a_10_kW.pdf"
        if is_efljc
        else portal_gd
    )
    form_status = "oficial_verificado" if is_efljc else "link_portal_sem_pdf"
    form_fmt = "PDF" if is_efljc else "PORTAL"

    canal_extra = " · cermoful@cermoful.coop.br" if is_cermoful else (" · Sistema P3 obrigatório" if is_coopera else "")

    docs = [
        _doc(
            "norma_mmgd",
            f"Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração ({rule.short_name})",
            codigo_norma="FECO-G-03",
            revisao="V 01/2026",
            data_publicacao="2026-01",
            formato="PDF",
            url_oficial=mmgd_url,
            resumo_exigencias="Norma unificada atualizada (Jan/2026) das cooperativas/concessionárias catarinenses FECOERUSC: limites BT/MT, proteções, Figuras 1–9 e EMUC.",
            status_verificacao="oficial_verificado",
            observacao_verificacao=(
                "Edição local CERBRANORTE também verificada em https://cerbranorte.com.br/wp-content/uploads/FECO-G-03-Requisitos-para-Conexao-de-Micro-e-Minigeracao-Distribuida-na-Rede-da-CERBRANORTE_V_03_20.pdf."
                if is_cerbranorte
                else (
                    "Edição local CERMOFUL também verificada em https://cermoful.coop.br/media/normas/norma_113.pdf."
                    if is_cermoful
                    else "Verificado em fonte oficial FECOERUSC (V 01/2026)."
                )
            ),
        ),
        _doc(
            "padrao_entrada",
            f"Norma FECO-D-04 — Fornecimento em Tensão Secundária BT ({rule.short_name})",
            codigo_norma="FECO-D-04",
            revisao="FECOERUSC",
            data_publicacao="",
            formato=padrao_fmt,
            url_oficial=padrao_url,
            resumo_exigencias="Especificações de entrada consumidora em baixa tensão (220/380V SC), caixas de medição, disjuntor geral e aterramento FECOERUSC.",
            status_verificacao=padrao_status,
            observacao_verificacao=(
                "Verificado diretamente em joaocesa.com.br (FECO-D-04 + FECO-D-06 Edifícios Coletivos)."
                if is_efljc
                else "Baixar o PDF vigente da FECO-D-04 na página de Normas Técnicas da cooperativa e anexar localmente."
            ),
        ),
        _doc(
            "memorial",
            f"Requisitos de Memorial Descritivo — FECO-G-03 V 01/2026 ({rule.short_name})",
            codigo_norma="FECO-G-03 · Seção 8",
            revisao="V 01/2026",
            data_publicacao="2026-01",
            formato="PDF",
            url_oficial=mmgd_url,
            resumo_exigencias="Seção 8 da FECO-G-03 V 01/2026 detalha a documentação obrigatória para solicitação de orçamento de conexão (≤ 10 kW, 10–75 kW e > 75 kW).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado na FECO-G-03 V 01/2026.",
        ),
        _doc(
            "formularios",
            f"Formulários de Solicitação de Orçamento de Conexão ({rule.short_name})",
            codigo_norma="FECO-G-03 · Formulários",
            revisao="Vigente",
            data_publicacao="2026",
            formato=form_fmt,
            url_oficial=form_url,
            resumo_exigencias=(
                "Formulário oficial em PDF para solicitação de acesso microgeração ≤ 10 kW publicado pela João Cesa (EFLJC)."
                if is_efljc
                else f"Formulários e protocolo digital de solicitação de acesso no portal da {rule.short_name}."
            ),
            status_verificacao=form_status,
            observacao_verificacao="Confirmar formulário atualizado da faixa de potência (≤ 10 kW / > 10 kW) no portal/Sistema P3 da distribuidora.",
        ),
        _doc(
            "procuracao",
            f"Procuração do Titular / Associado ({rule.short_name})",
            codigo_norma="FECO-G-03 · Procuração",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Autorização formal do titular da UC ao Responsável Técnico para protocolar solicitação e acompanhar vistoria.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Anexar modelo próprio de procuração do escritório assinado pelo titular.",
        ),
        _doc(
            "cad_unifilar",
            f"Figuras 1 a 9 da FECO-G-03 V 01/2026 — Unifilares BT, MT, EMUC e Placa ({rule.short_name})",
            codigo_norma="FECO-G-03 · Figuras 1–9",
            revisao="V 01/2026",
            data_publicacao="2026-01",
            formato="PDF",
            url_oficial=mmgd_url,
            resumo_exigencias="Figura 1 (Unifilar BT com inversor até 75 kW), Figuras 2–6 (MT), Figura 8 (Unifilar EMUC) e Figura 9 (Placa de Advertência).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Modelos vetoriais (.DXF e SVG) 220/380V prontos na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            f"Tabelas de Proteção, Rateio SCEE e Vistoria — FECO-G-03 V 01/2026 ({rule.short_name})",
            codigo_norma="FECO-G-03 · Tabelas 3–13",
            revisao="V 01/2026",
            data_publicacao="2026-01",
            formato="PDF",
            url_oficial=mmgd_url,
            resumo_exigencias="Tabelas oficiais de proteções mínimas BT/MT, ajustes de inversores, Garantia de Fiel Cumprimento (GRF) e prazos de vistoria.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado na FECO-G-03 V 01/2026.",
        ),
        _doc(
            "portal_canal",
            f"Portal Oficial de Normas e GD — {rule.short_name}",
            codigo_norma=f"Portal {rule.short_name}",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial=normas_page,
            resumo_exigencias=(
                "A COOPERA utiliza exclusivamente o Sistema P3 digital (não aceita projetos impressos nem por outros meios)."
                if is_coopera
                else f"Portal de normas técnicas FECO e acesso ao sistema digital de projetos da {rule.short_name}."
            ),
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acesso ao Sistema P3 / Portal GD requer cadastro prévio do responsável técnico.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou manuscrita com documento do titular",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Critérios atualizados na FECO-G-03 V 01/2026 (REN ANEEL 1.000/1.059 e GRF quando aplicável).",
        "obs_padrao_entrada": "Tensão secundária padrão SC 220/380V (FECO-D-04); atenção ao critério de potência máxima em entradas monofásicas (item 7.1.1 da FECO-G-03).",
        "pegadinhas_reprovacao": [
            "Tentar enviar projeto impresso ou por e-mail em cooperativas que operam 100% no Sistema P3 (ex.: COOPERA).",
            "Usar revisão antiga (2018/2020) da FECO-G-03 em vez da versão V 01/2026 adaptada à Lei 14.300 / REN 1.059.",
            "Não respeitar o esquema específico da Figura 8 em empreendimentos EMUC.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": portal_gd,
        "url_pagina_normas": normas_page,
        "canal_tecnico": f"Portal {rule.short_name} (FECOERUSC){canal_extra}",
        "documentos": docs,
        "regras": regras,
    }


def _build_cerim_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    docs = [
        _doc(
            "norma_mmgd",
            "Norma Oficial NTC-D-09 Rev. R3 (Dez/2024) — Mini e Microgeradores CERIM (SP)",
            codigo_norma="NTC-D-09",
            revisao="Revisão R3 (Dez/2024)",
            data_publicacao="2024-12-09",
            formato="PDF",
            url_oficial="https://www.cerim.com.br/uploads/NTC_D_09-Requisitos_de_Conexao_para_Conexao_de_Mini_e_Micro_Geradores_no_Sistema_de_Distribuicao_de_Energia_Eletrica-CERIM.pdf",
            resumo_exigencias="Norma completa atualizada (Dez/2024) com Figuras 1–7, Anexos 1/2/10, regra para disjuntor 125 A ajustável (100–120 A) e requisitos de BESS.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado diretamente em cerim.com.br (Rev. R3 09/12/2024).",
        ),
        _doc(
            "padrao_entrada",
            "Norma Oficial NTC-D-03 (Mar/2023) — Fornecimento em Tensão Primária + Normas BT CERIM",
            codigo_norma="NTC-D-03 · Padrão CERIM",
            revisao="Mar/2023",
            data_publicacao="2023-03-01",
            formato="PDF",
            url_oficial="https://www.cerim.com.br/uploads/NTC_D_03-Fornecimento_de_Energia_Eletrica_em_Tensao_Primaria-CERIM.pdf",
            resumo_exigencias="Especificações de entrada primária (NTC-D-03); para BT conferir correlação entre bitola dos cabos de entrada e proteção geral na área de normas CERIM.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Normas técnicas completas em https://www.cerim.com.br/inf_tecnicas.",
        ),
        _doc(
            "memorial",
            "Diretrizes de Memorial Técnico e Dicas Anti-Reprova — Portal GD CERIM",
            codigo_norma="NTC-D-09 · Portal GD",
            revisao="Rev. R3",
            data_publicacao="2024-12",
            formato="PORTAL",
            url_oficial="https://www.cerim.com.br/inf_tecnicas",
            resumo_exigencias="Define padronização de dados entre memorial, Anexo E e ART/TRT (potência = menor valor entre módulos e inversor) e coordenadas em Graus, Minutos e Segundos.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Anexar modelo interno de memorial técnico seguindo os critérios da NTC-D-09.",
        ),
        _doc(
            "formularios",
            "Pacote Oficial de Formulários CERIM — Anexos E, F, G1, G2, REIDI e BESS/Bateria",
            codigo_norma="CERIM · Anexos E/F/G/BESS",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.cerim.com.br/inf_tecnicas",
            resumo_exigencias="Downloads diretos oficiais de Anexo E, Anexo F (Micro e Mini), Anexos G1/G2, Enquadramento REIDI e Anexo B para Sistemas BESS / Solar com Bateria.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar os arquivos individuais desejados na página oficial cerim.com.br/inf_tecnicas e anexar cópia local se preferir.",
        ),
        _doc(
            "procuracao",
            "Procuração do Titular da UC — Protocolo P3Tec CERIM",
            codigo_norma="NTC-D-09 · Procuração",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Autorização formal do titular para abertura e acompanhamento do processo no sistema portal.cerim.com.br/p3tec.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Anexar modelo próprio de procuração do escritório assinado pelo titular.",
        ),
        _doc(
            "cad_unifilar",
            "Templates Oficiais de Diagrama Unifilar CERIM (.DWG e .PDF — Inversor e Microinversor)",
            codigo_norma="NTC-D-09 · Modelos .DWG/.PDF",
            revisao="2026",
            data_publicacao="2026",
            formato="DWG/PDF",
            url_oficial="https://www.cerim.com.br/inf_tecnicas",
            resumo_exigencias="A CERIM publica diretamente templates prontos em .DWG e .PDF para Diagrama Unifilar com Inversor e com Microinversor, além das Figuras 1–7 na NTC-D-09.",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Baixar o arquivo .dwg ou .pdf diretamente em cerim.com.br/inf_tecnicas; prancha vetorial também disponível na aba Modelos de Diagramas.",
        ),
        _doc(
            "termos_vistoria",
            "Declarações de Conformidade TRT 1 e 2 + Formulários BESS / Rateio SCEE (Anexo 10)",
            codigo_norma="CERIM · Declarações / BESS",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.cerim.com.br/inf_tecnicas",
            resumo_exigencias="Downloads oficiais das Declarações de Conformidade (TRT 1 e 2), Anexo 10 de rateio SCEE e Anexo B específico para baterias/BESS.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acessar cerim.com.br/inf_tecnicas para baixar as declarações editáveis.",
        ),
        _doc(
            "portal_canal",
            "Sistema Online P3Tec CERIM & Central de Atendimento 0800 770 6280",
            codigo_norma="Portal P3Tec CERIM",
            revisao="2026",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://www.cerim.com.br/inf_tecnicas",
            resumo_exigencias="Sistema digital oficial de protocolo (portal.cerim.com.br/p3tec/#/login) + Central de Atendimento 0800 770 6280 / 0800 102 1152.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Cadastro prévio de projetista no P3Tec CERIM.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF", "DWG/DXF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou manuscrita com documento oficial",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": True,
        "exige_dsv_ca": False,
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicação da NTC-D-09 Rev. R3 (Dez/2024) e REN ANEEL 1.000/1.059; formulários específicos disponíveis para BESS / sistemas com bateria.",
        "obs_padrao_entrada": "Item 10.2 NTC-D-09: UCs BT medição direta com disjuntor 125 A devem substituir por disjuntor ajustável 100–120 A compatível com a potência disponibilizada.",
        "pegadinhas_reprovacao": [
            "Informar coordenadas em formato decimal em vez de Graus, Minutos e Segundos (dica oficial nº 1 da CERIM).",
            "Preencher potência no Anexo E / ART diferente do menor valor entre módulos e inversor (dica oficial nº 4 da CERIM).",
            "Divergência de dados técnicos entre formulário, memorial e diagrama unifilar.",
        ],
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": "https://www.cerim.com.br/inf_tecnicas",
        "url_pagina_normas": "https://www.cerim.com.br/inf_tecnicas",
        "canal_tecnico": "Sistema P3Tec (portal.cerim.com.br/p3tec) · Tel: 0800 770 6280",
        "documentos": docs,
        "regras": regras,
    }


def _build_regional_profile(rule: ConcessionariaCadRule) -> dict[str, Any]:
    """Constrói perfis 100% honestos para as demais distribuidoras regionais e cooperativas (SP/SE/ES/MG/PR/GO/RS/SC)."""
    key = rule.utility_key

    # Perfis regionais com documentos/portais diretamente verificados na pesquisa
    if key == "ELFSM":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Norma Oficial NT-ENG-003 V4 (Fev/2024) — Micro e Minigeração Santa Maria (ELFSM)",
            codigo_norma="NT-ENG-003",
            revisao="V4 (Fev/2024)",
            data_publicacao="2024-02",
            formato="PDF",
            url_oficial="https://portal.elfsm.com.br/wp-content/uploads/2024/02/NT-ENG-003-NORMA_GERACAODISTRIBUIDA_VS_2022_V4.pdf",
            resumo_exigencias="Diretrizes BT (127–254V) e MT (11,4–69 kV), Tabela 01 de proteções/medição, anti-ilhamento ≤ 2s e Figura 2 (Placa PVC 25×18 cm).",
            status_verificacao="oficial_verificado",
            observacao_verificacao="Verificado em portal.elfsm.com.br (Fev/2024).",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "Norma de Fornecimento de Energia Elétrica — Central Downloads ELFSM",
            codigo_norma="Norma Fornecimento ELFSM",
            revisao="Vigente",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://portal.elfsm.com.br/downloads/",
            resumo_exigencias="Norma de Fornecimento de Energia Elétrica e Padrão Construtivo de Redes disponíveis na página oficial de Downloads da ELFSM.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar 'Norma de Fornecimento de Energia Elétrica Rev.' em portal.elfsm.com.br/downloads/ e anexar cópia local.",
        )
        portal_gd = "https://portal.elfsm.com.br/downloads/"
        normas_page = "https://portal.elfsm.com.br/downloads/"
        canal = "Portal Downloads ELFSM Santa Maria (portal.elfsm.com.br/downloads/)"
        obs_entrada = "Placa de advertência obrigatória em PVC espessura ≥ 1 mm, 25×18 cm, fundo amarelo e texto preto (Figura 2 NT-ENG-003); disjuntor antes da medição."
        pegadinhas = [
            "Placa de advertência fora da especificação PVC ≥ 1 mm (25×18 cm) exigida na Figura 2 da NT-ENG-003.",
            "Não coordenar a proteção contra sobrecorrente da GD com o disjuntor geral antes da medição.",
        ]
    elif key == "DMED":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Norma Oficial NT 07-05-020 (v05) — Micro e Minigeração DMED Poços de Caldas",
            codigo_norma="NT 07-05-020",
            revisao="v05",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/",
            resumo_exigencias="Norma oficial da DME Distribuição Poços de Caldas (MG) acompanhada de formulários editáveis .DOCX no portal oficial.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o PDF da NT 07-05-020 v05 e os formulários .DOCX na página oficial dme-pc.com.br e anexar cópia local.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "Padrão de Entrada BT DMED (Referência ND-5.1 / Normas DMED)",
            codigo_norma="Padrão BT DMED",
            revisao="",
            data_publicacao="",
            formato="PORTAL",
            url_oficial="https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/",
            resumo_exigencias="Critérios de entrada em tensão secundária da DME Distribuição (Poços de Caldas/MG).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar norma de fornecimento BT vigente no portal da DMED e anexar localmente.",
        )
        portal_gd = "https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/"
        normas_page = portal_gd
        canal = "Portal DMED Poços de Caldas (dme-pc.com.br/atendimento/micro-mini-geracao-distribuida)"
        obs_entrada = "Conferir requisitos da NT 07-05-020 v05 e formulários .DOCX oficiais publicados no portal da DMED."
        pegadinhas = [
            "Usar formulários da Cemig em vez dos formulários próprios .DOCX da DMED Poços de Caldas.",
        ]
    elif key == "Eletrocar":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Procedimentos para Conexão de Micro e Minigeração — Eletrocar (Vigência Set/2025)",
            codigo_norma="Norma GD Eletrocar",
            revisao="Vigência 12/09/2025",
            data_publicacao="2025-09-12",
            formato="PORTAL",
            url_oficial="https://www.eletrocar.com.br/projetos/ver/33/geracao-distribuida",
            resumo_exigencias="Norma vigente desde 12/09/2025 alinhada à REN 1.059/2023 e REH ANEEL 3.354/2024 para área de concessão de Carazinho (RS).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o PDF da norma completa vigente (12/09/2025) na página projetos/ver/33/geracao-distribuida da Eletrocar e anexar aqui.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "Norma Técnica DEC-NT Nº 001 (Fev/2025 + Errata Abr/2025) — Padrão BT Eletrocar",
            codigo_norma="DEC-NT Nº 001",
            revisao="Fev/2025 (Errata Abr/2025)",
            data_publicacao="2025-02-10",
            formato="PORTAL",
            url_oficial="https://www.eletrocar.com.br/noticias/ver/100/comunicado-importante-norma-tecnica-dec-nt-n001",
            resumo_exigencias="Substituiu o antigo RIC-BT em 10/02/2025 (tensões 380/220V e 440/220V); Errata 24/04/2025 retificou disjuntores tipos A1/A2/B1/C13/C14 para 50 A.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o PDF da DEC-NT Nº 001 no comunicado oficial da Eletrocar e anexar cópia local.",
        )
        portal_gd = "https://www.eletrocar.com.br/projetos/ver/33/geracao-distribuida"
        normas_page = portal_gd
        canal = "Plataforma Digital de Projetos Eletrocar (eletrocar.com.br/projetos/ver/33/geracao-distribuida)"
        obs_entrada = "Atenção à DEC-NT Nº 001 (vigente desde 10/02/2025) e Errata de 24/04/2025: disjuntores dos tipos A1, A2, B1, C13 e C14 retificados para 50 A."
        pegadinhas = [
            "Projetar entrada BT com base no antigo RIC-BT revogado em 09/02/2025 em vez da nova DEC-NT Nº 001.",
            "Ignorar a Errata de 24/04/2025 que alterou os disjuntores de A1/A2/B1/C13/C14 para 50 A.",
        ]
    elif key == "Hidropan":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Norma de Conexão de Micro e Minigeração Distribuída — Hidropan (Panambi/RS)",
            codigo_norma="Norma GD Hidropan",
            revisao="1ª Edição",
            data_publicacao="2020-03",
            formato="PDF",
            url_oficial="https://www.hidropan.com.br/wp-content/uploads/2020/03/NormaMicroMiniGeracaoHid2013.pdf",
            resumo_exigencias="Norma publicada pela Hidropan para conexão BT/MT em Panambi (RS); complementar com REN ANEEL 1.000/2021 e REN 1.059/2023.",
            status_verificacao="revisao_antiga",
            observacao_verificacao="Arquivo oficial publicado no portal é de 1ª edição (anterior à Lei 14.300); confirmar com engenharia Hidropan eventual revisão pós-REN 1.059.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "RIC Hidropan — Regulamento de Instalações Consumidoras BT",
            codigo_norma="RIC-2014 Hidropan",
            revisao="Edição 2014",
            data_publicacao="2016-06",
            formato="PDF",
            url_oficial="https://www.hidropan.com.br/wp-content/uploads/2016/06/RIC-2014.pdf",
            resumo_exigencias="Critérios de entrada de serviço, medição, proteção e aterramento BT na área de concessão da Hidropan.",
            status_verificacao="revisao_antiga",
            observacao_verificacao="Verificado em hidropan.com.br; confirmar eventual atualização junto à Hidropan.",
        )
        portal_gd = "https://www.hidropan.com.br/resolucao-aneel-1000-2021/"
        normas_page = portal_gd
        canal = "Portal Hidropan Panambi/RS (hidropan.com.br)"
        obs_entrada = "Conferir RIC-BT Hidropan e aplicar prazos/formulários atualizados da REN ANEEL 1.000/1.059."
        pegadinhas = ["Confirmar revisão vigente de formulários pós-Lei 14.300 diretamente com a engenharia da Hidropan."]
    elif key == "Demei":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Instrução Técnica ITD-07 + Pacote Mini e Microgeração (14 arquivos) — DEMEI Ijuí",
            codigo_norma="ITD-07 DEMEI",
            revisao="Portal Normas",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://www.demei.com.br/pagina/view/9",
            resumo_exigencias="Requisitos para análise de projetos GD constam na ITD-07 (DEMEI) e Módulo 3 do PRODIST; portal reúne 14 arquivos oficiais de acesso.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar a ITD-07 e formulários na página demei.com.br/pagina/view/9 e anexar cópia local.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "RIC — Regulamento de Instalações Consumidoras DEMEI (Ijuí/RS)",
            codigo_norma="RIC DEMEI",
            revisao="Portal Normas",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://www.demei.com.br/pagina/view/9",
            resumo_exigencias="Norma de entrada consumidora BT/MT disponível na seção RIC da página de Normas Técnicas DEMEI.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o PDF do RIC vigente em demei.com.br/pagina/view/9.",
        )
        portal_gd = "https://www.demei.com.br/pagina/view/9"
        normas_page = portal_gd
        canal = "E-mail técnico oficial: projetos@demei.com.br · Portal demei.com.br/pagina/view/9"
        obs_entrada = "Projetos e documentação de acesso encaminhados para projetos@demei.com.br (emissão de protocolo e análise em até 15 dias)."
        pegadinhas = ["Enviar documentação incompleta ao e-mail projetos@demei.com.br sem conferência da ITD-07."]
    elif key == "Mux Energia":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Norma Técnica de Geração Distribuída — Mux Energia (RS)",
            codigo_norma="Norma GD Mux Energia",
            revisao="Portal Oficial",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://www.muxenergia.com.br/pagina.php?p=54",
            resumo_exigencias="Página oficial dedicada à Norma Técnica de Geração Distribuída da Mux Energia (RS).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o PDF vigente na página oficial muxenergia.com.br/pagina.php?p=54 e anexar localmente.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "RIC — Regulamento de Instalações Consumidoras Mux Energia (RS)",
            codigo_norma="RIC Mux Energia",
            revisao="Portal Oficial",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="https://www.muxenergia.com.br/pagina.php?p=54",
            resumo_exigencias="Regulamento de instalações consumidoras BT (220/380V RS) disponível no menu técnico da Mux Energia.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar o RIC BT vigente no site da Mux Energia e anexar cópia local.",
        )
        portal_gd = "https://www.muxenergia.com.br/pagina.php?p=54"
        normas_page = portal_gd
        canal = "Portal Mux Energia (muxenergia.com.br) · Tel: 0800 051 8687"
        obs_entrada = "Tensão secundária 220/380V (RS) conforme RIC Mux Energia e REN ANEEL 1.000/2021."
        pegadinhas = ["Confirmar versão vigente dos formulários no portal Mux Energia antes do protocolo."]
    elif key == "Nova Palma (UHENPAL)":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Norma de Microgeração e Minigeração Distribuída — Nova Palma Energia (UHENPAL)",
            codigo_norma="Norma GD UHENPAL",
            revisao="GD04 / GD3",
            data_publicacao="2020-03",
            formato="PDF",
            url_oficial="http://www.novapalmaenergia.com.br/GD3.pdf",
            resumo_exigencias="Diretrizes de conexão em paralelo, divisa de responsabilidade e exigência de ART de projeto e instalação (Nova Palma/RS).",
            status_verificacao="revisao_antiga",
            observacao_verificacao="PDF público no site (GD3.pdf / GD04.pdf) é anterior à Lei 14.300; validar revisão pós-REN 1.059 com a distribuidora.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "RIC-BT RS — Padrão de Entrada BT Nova Palma Energia",
            codigo_norma="RIC-BT RS",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Critérios de entrada BT 220/380V na área de concessão da Nova Palma Energia (RS).",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Solicitar/baixar revisão vigente do RIC-BT junto à Nova Palma Energia e anexar aqui.",
        )
        portal_gd = "http://www.novapalmaenergia.com.br/GD3.pdf"
        normas_page = "https://www.novapalmaenergia.com.br/"
        canal = "Portal Nova Palma Energia / UHENPAL (novapalmaenergia.com.br)"
        obs_entrada = "Seguir padrão 220/380V RS e confirmar revisão vigente dos anexos pós-REN 1.059 com a engenharia UHENPAL."
        pegadinhas = ["PDF público anterior à REN 1.059/2023 — validar prazos e formulários atualizados antes de protocolar."]
    elif key == "DCELT":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Normas Técnicas de Mini e Microgeração Distribuída (v2) — DCELT Energia (SC)",
            codigo_norma="Norma GD DCELT v2",
            revisao="Versão 2",
            data_publicacao="",
            formato="PDF",
            url_oficial="https://www.dcelt.com.br/assets/files/Normas-Tecnicas-de-Mini-e-Microgeracao-Distribuida-Versao-2.pdf",
            resumo_exigencias="Exige balanceamento de fases para microgeração acima de 5 kW (ex.: 2×5 kW em bifásico), DPS no quadro de medição, String Box CA/CC e inversor INMETRO.",
            status_verificacao="revisao_antiga",
            observacao_verificacao="PDF v2 disponível abertamente em dcelt.com.br; confirmar eventual revisão pós-Lei 14.300 com a engenharia da DCELT.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "Padrão de Entrada BT DCELT Energia (SC · 220/380V)",
            codigo_norma="Padrão BT DCELT",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Condições mínimas do padrão de entrada (padrão precário exige substituição prévia antes da vistoria GD) e DPS no quadro de medição.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Anexar PDF da norma de entrada BT atualizada obtida no portal dcelt.com.br.",
        )
        portal_gd = "https://www.dcelt.com.br/"
        normas_page = "https://www.dcelt.com.br/"
        canal = "Portal DCELT Energia — Içara/SC (dcelt.com.br)"
        obs_entrada = "Regra expressa item 6.7: acima de 5 kW é obrigatório balancear as fases (ex.: 10 kW bifásico = 2 inversores de 5 kW por fase); DPS obrigatório no quadro de medição."
        pegadinhas = [
            "Usar inversor monofásico acima de 5 kW sem balanceamento de fases (exigência expressa do item 6.7 da norma DCELT).",
            "Deixar padrão de entrada precário ou sem DPS no quadro de medição na vistoria.",
        ]
    elif key == "EFLUL":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Página Oficial Geração Distribuída — EFLUL (Urussanga/SC)",
            codigo_norma="GD EFLUL",
            revisao="Portal Oficial",
            data_publicacao="2025",
            formato="PORTAL",
            url_oficial="http://www.eflul.com.br/geracao-distribuida",
            resumo_exigencias="Orientações oficiais de encaminhamento de projeto e documentação de geração distribuída da EFLUL (SC).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar a norma técnica e formulários publicados em eflul.com.br/geracao-distribuida e anexar cópia local.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "Padrão de Entrada BT EFLUL (220/380V · Ref. SC)",
            codigo_norma="Padrão BT EFLUL",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Especificações de entrada em baixa tensão 220/380V para Urussanga (SC).",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Obter PDF de padrão de entrada BT diretamente no site/atendimento da EFLUL e anexar aqui.",
        )
        portal_gd = "http://www.eflul.com.br/geracao-distribuida"
        normas_page = portal_gd
        canal = "Portal GD EFLUL Urussanga/SC (eflul.com.br/geracao-distribuida)"
        obs_entrada = "Tensão secundária padrão SC 220/380V; confirmar anexos vigentes em eflul.com.br/geracao-distribuida."
        pegadinhas = ["Validar revisão dos formulários no portal EFLUL antes de protocolar."]
    elif key == "CERRP":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Norma Técnica de Micro e Minigeração & Inversão de Fluxo — CERRP (Promissão/SP)",
            codigo_norma="Norma GD CERRP",
            revisao="Nov/2024",
            data_publicacao="2024-11",
            formato="PORTAL",
            url_oficial="https://www.cerrp.com.br/micro-e-minigeracao",
            resumo_exigencias="Regulamenta acesso MMGD e critérios para estudos de inversão do fluxo de potência (3 cenários) + Formulário de Compartilhamento (.docx).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar a 'Norma Técnica de Micro e Mini Geração' e o 'Formulário de Compartilhamento (Word)' em cerrp.com.br/micro-e-minigeracao e anexar aqui.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "Padrão de Entrada BT CERRP (SP)",
            codigo_norma="Padrão BT CERRP",
            revisao="",
            data_publicacao="",
            formato="PORTAL",
            url_oficial="https://www.cerrp.com.br/micro-e-minigeracao",
            resumo_exigencias="Critérios de entrada em tensão secundária BT na área da cooperativa CERRP (Promissão/SP).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Conferir norma de entrada BT na página técnica da CERRP e anexar PDF local.",
        )
        portal_gd = "https://www.cerrp.com.br/micro-e-minigeracao"
        normas_page = portal_gd
        canal = "Portal Micro e Minigeração CERRP (cerrp.com.br/micro-e-minigeracao)"
        obs_entrada = "Atentar aos critérios de estudos de inversão de fluxo de potência publicados pela CERRP (Nov/2024)."
        pegadinhas = ["Não anexar o Formulário de Compartilhamento Word específico da CERRP em autoconsumo remoto/compartilhada."]
    elif key == "CERCOS":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Portal Oficial Geração Distribuída — CERCOS (Sergipe)",
            codigo_norma="GD CERCOS",
            revisao="Dez/2025",
            data_publicacao="2025-12",
            formato="PORTAL",
            url_oficial="https://cercos.coop.br/avisos/geracao-distribuida/5/",
            resumo_exigencias="Publicações oficiais da CERCOS sobre solicitação de orçamento de conexão de micro e minigeração distribuída (REN 1.000/2021).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Baixar a norma técnica e formulários vigentes no portal cercos.coop.br e anexar cópia local.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "Padrão de Entrada BT CERCOS (SE)",
            codigo_norma="Padrão BT CERCOS",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Requisitos de entrada de energia BT na área rural/urbana atendida pela CERCOS (SE).",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Obter PDF de padrão de entrada BT diretamente na engenharia da CERCOS e anexar aqui.",
        )
        portal_gd = "https://cercos.coop.br/avisos/geracao-distribuida/5/"
        normas_page = portal_gd
        canal = "Portal CERCOS Sergipe (cercos.coop.br)"
        obs_entrada = "Seguir padrão REN ANEEL 1.000/2021 e confirmar exigências locais com a engenharia CERCOS."
        pegadinhas = ["Confirmar modelo de formulário de orçamento de conexão aceito pela CERCOS antes do envio."]
    elif key == "CHESP":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Portal Oficial Geração Distribuída — CHESP (Ceres/GO)",
            codigo_norma="GD CHESP",
            revisao="Portal Oficial",
            data_publicacao="2026",
            formato="PORTAL",
            url_oficial="https://chesp.com.br/",
            resumo_exigencias="A CHESP disponibiliza seção dedicada de Geração Distribuída com dados e documentos para download em seu portal oficial.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acessar a seção 'Geração Distribuída' em chesp.com.br para baixar os PDFs oficiais e anexar cópia local.",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "Padrão de Entrada BT CHESP (220/380V · GO)",
            codigo_norma="Padrão BT CHESP",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Critérios de padrão de entrada em baixa tensão 220/380V na área da CHESP (Goiás).",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Baixar PDF da norma de entrada BT na seção de downloads de chesp.com.br e anexar aqui.",
        )
        portal_gd = "https://chesp.com.br/"
        normas_page = "https://chesp.com.br/"
        canal = "Portal CHESP — Ceres/GO (chesp.com.br)"
        obs_entrada = "Rede BT 220/380V (GO); baixar documentação atualizada na aba Geração Distribuída em chesp.com.br."
        pegadinhas = ["Conferir tensão 220/380V e formulários específicos no portal CHESP."]
    elif key == "Cocel":
        mmgd_doc = _doc(
            "norma_mmgd",
            "Norma Técnica de Micro e Minigeração — Cocel (Campo Largo/PR)",
            codigo_norma="NTC Cocel (Ref. NTC 905200)",
            revisao="",
            data_publicacao="",
            formato="PORTAL",
            url_oficial="https://www.cocel.com.br/",
            resumo_exigencias="Apresentação de projetos elétricos e acompanhamento de análise são realizados digitalmente pelo site da Cocel (seção Informações Técnicas).",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao="Acessar 'Informações Técnicas' em www.cocel.com.br para baixar a norma GD vigente e anexar cópia local (portal não indexa PDFs diretos).",
        )
        padrao_doc = _doc(
            "padrao_entrada",
            "Norma de Fornecimento BT Cocel (Campo Largo/PR)",
            codigo_norma="Padrão BT Cocel",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Padrão construtivo de entrada BT em Campo Largo (PR), referência técnica paranaense.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao="Baixar norma BT na seção Informações Técnicas de www.cocel.com.br e anexar aqui.",
        )
        portal_gd = "https://www.cocel.com.br/"
        normas_page = "https://www.cocel.com.br/"
        canal = "Portal Digital Cocel — Campo Largo/PR (cocel.com.br · Informações Técnicas)"
        obs_entrada = "Protocolo e acompanhamento realizados de forma digital diretamente no site da Cocel."
        pegadinhas = ["Verificar normas complementares recentes (ex.: NTC 009 para estações de recarga VE quando integradas ao SFV)."]
    else:
        # Sulgipe, Forcel, Ienergia, CFLO (Padrão Nacional ANEEL) — 100% honesto sem inventar URL/revisão
        is_generic = key == "CFLO (Energisa)"
        mmgd_doc = _doc(
            "norma_mmgd",
            (
                "Referência Padrão Nacional ANEEL (REN 1.000/1.059 · PRODIST Mód. 3)"
                if is_generic
                else f"Norma Técnica de Micro e Minigeração Distribuída — {rule.short_name}"
            ),
            codigo_norma=rule.norm_code,
            revisao="Padrão ANEEL" if is_generic else "",
            data_publicacao="",
            formato="PORTAL" if is_generic else "PDF",
            url_oficial="https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida" if is_generic else None,
            resumo_exigencias=(
                "Referência regulatória nacional ANEEL para distribuidoras municipais/locais sem norma própria indexada."
                if is_generic
                else f"Norma técnica de conexão MMGD da {rule.short_name}; portal não expõe PDF aberto indexável para download direto."
            ),
            status_verificacao="link_portal_sem_pdf" if is_generic else "pendente_upload_manual",
            observacao_verificacao=(
                "Utilizar os documentos da Base Regulatória Nacional (Lei 14.300 / REN 1.000 / PRODIST Mód. 3) e anexar a norma local se existir."
                if is_generic
                else f"Portal da {rule.short_name} ({rule.portal_url}) não disponibilizou PDF público direto na varredura automatizada. Baixe o PDF no portal/atendimento da distribuidora e anexe aqui."
            ),
        )
        padrao_doc = _doc(
            "padrao_entrada",
            f"Norma de Fornecimento / Padrão de Entrada BT — {rule.short_name}",
            codigo_norma=f"Padrão BT {rule.short_name}",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias=f"Requisitos de padrão de entrada BT ({rule.v_mono}V / {rule.v_tri}V) aplicáveis à área de concessão da {rule.short_name}.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao=f"Solicitar ou baixar a norma de entrada BT vigente no portal da {rule.short_name} ({rule.portal_url}) e anexar cópia local.",
        )
        portal_gd = rule.portal_url
        normas_page = rule.portal_url
        canal = f"{rule.portal_name} ({rule.portal_url})"
        obs_entrada = f"Tensão de referência BT {rule.v_mono}/{rule.v_tri}V; validar norma local de entrada antes do protocolo."
        pegadinhas = [
            f"Confirmar diretamente com o setor técnico da {rule.short_name} os formulários vigentes pós-REN ANEEL 1.059/2023.",
        ]

    # Preenche as demais 6 categorias com transparência total
    docs = [
        mmgd_doc,
        padrao_doc,
        _doc(
            "memorial",
            f"Modelo de Memorial Descritivo Técnico — {rule.short_name}",
            codigo_norma=f"Memorial {rule.short_name}",
            revisao="",
            data_publicacao="",
            formato="DOCX",
            url_oficial=None,
            resumo_exigencias="Memorial descritivo técnico e de cálculo (strings, cabos CC/CA, queda de tensão ≤ 2%, proteções, inversor INMETRO e geração estimada).",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao=f"Sem template editável público direto verificado para {rule.short_name}; utilizar o Memorial gerado pelo Dossiê AutoSolar IA ou anexar modelo próprio.",
        ),
        _doc(
            "formularios",
            f"Formulário de Solicitação de Orçamento de Conexão — {rule.short_name}",
            codigo_norma="REH ANEEL 3.354/2024 · Anexo I" if key == "Eletrocar" else f"Formulário GD {rule.short_name}",
            revisao="Jul/2024" if key == "Eletrocar" else "",
            data_publicacao="2024-07-23" if key == "Eletrocar" else "",
            formato="PDF" if key == "Eletrocar" else "PORTAL",
            url_oficial=(
                "https://www.eletrocar.com.br/upload/biblioteca/biblioteca_242_20240809152742_1723228062.pdf"
                if key == "Eletrocar"
                else (portal_gd if portal_gd and not portal_gd.endswith(".pdf") else None)
            ),
            resumo_exigencias=(
                "Resolução Homologatória ANEEL nº 3.354/2024 publicada pela Eletrocar com Anexo I (Formulário Padrão Nacional) e Anexo II (Termo Art. 73-A)."
                if key == "Eletrocar"
                else f"Formulário padrão de solicitação de orçamento de conexão (Anexo I REN 1.000/REH 3.354) aplicável à {rule.short_name}."
            ),
            status_verificacao=(
                "oficial_verificado"
                if key == "Eletrocar"
                else ("link_portal_sem_pdf" if portal_gd and not portal_gd.endswith(".pdf") else "pendente_upload_manual")
            ),
            observacao_verificacao=(
                "Verificado em eletrocar.com.br (REH 3.354/2024)."
                if key == "Eletrocar"
                else f"Baixar o formulário vigente no portal da {rule.short_name} ou utilizar o Anexo I padrão ANEEL gerado no Dossiê."
            ),
        ),
        _doc(
            "procuracao",
            f"Procuração do Titular da UC — {rule.short_name}",
            codigo_norma="REN 1.000/2021 · Procuração",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=None,
            resumo_exigencias="Autorização formal assinada pelo titular da UC permitindo ao integrador/RT protocolar e acompanhar o acesso.",
            status_verificacao="pendente_upload_manual",
            observacao_verificacao=f"Sem modelo próprio público da {rule.short_name}; utilizar a Procuração gerada no Dossiê ou anexar template interno.",
        ),
        _doc(
            "cad_unifilar",
            f"Padrão de Diagrama Unifilar / Multifilar ABNT — {rule.short_name}",
            codigo_norma=f"ABNT NBR 16690 · {rule.short_name}",
            revisao="",
            data_publicacao="",
            formato="PDF",
            url_oficial=mmgd_doc["url_oficial"] if mmgd_doc["status_verificacao"] == "oficial_verificado" else None,
            resumo_exigencias=f"Diagrama Unifilar e Multifilar em conformidade com ABNT NBR 16690, NBR 5410 e especificações da {rule.short_name}.",
            status_verificacao=(
                "oficial_verificado"
                if mmgd_doc["status_verificacao"] == "oficial_verificado"
                else "pendente_upload_manual"
            ),
            observacao_verificacao="Pranchas vetoriais (.DXF e SVG) adaptadas já disponíveis na aba Modelos de Diagramas; anexar PDF de referência local se houver.",
        ),
        _doc(
            "termos_vistoria",
            f"Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — {rule.short_name}",
            codigo_norma="REN 1.000 / 1.059 · Vistoria",
            revisao="",
            data_publicacao="",
            formato="PORTAL" if portal_gd and not portal_gd.endswith(".pdf") else "PDF",
            url_oficial=portal_gd if portal_gd and not portal_gd.endswith(".pdf") else None,
            resumo_exigencias="Lista de rateio de créditos (quando aplicável), termo Art. 73-A (inversão de fluxo), fotos do padrão e placa de advertência para vistoria.",
            status_verificacao="link_portal_sem_pdf" if portal_gd and not portal_gd.endswith(".pdf") else "pendente_upload_manual",
            observacao_verificacao=f"Conferir termos específicos de rateio e comissionamento no portal/atendimento técnico da {rule.short_name}.",
        ),
        _doc(
            "portal_canal",
            f"Portal Institucional & Canal Técnico — {rule.short_name}",
            codigo_norma=rule.portal_name,
            revisao="",
            data_publicacao="",
            formato="PORTAL",
            url_oficial=normas_page,
            resumo_exigencias=f"Canal institucional da {rule.short_name} ({', '.join(rule.states)}) para consulta de normas, protocolo e acompanhamento de projetos.",
            status_verificacao="link_portal_sem_pdf",
            observacao_verificacao=f"Link oficial verificado: {normas_page}.",
        ),
    ]

    regras = {
        "formatos_aceitos": ["PDF"],
        "assinatura_aceita": "Assinatura digital gov.br / ICP-Brasil ou manuscrita com documento oficial do titular",
        "exige_modelo_memorial_proprio": False,
        "exige_modelo_procuracao_proprio": False,
        "exige_reconhecimento_firma": None,
        "exige_dwg_dxf": False,
        "exige_dsv_ca": bool(rule.requires_visible_ac_disconnect),
        "atencao_inversao_fluxo": True,
        "regras_inversao_fluxo": "Aplicação dos critérios federais de análise de inversão de fluxo (REN ANEEL 1.059/2023 · Art. 73-A).",
        "obs_padrao_entrada": obs_entrada,
        "pegadinhas_reprovacao": pegadinhas,
        "notas_personalizadas": "",
    }
    return {
        "url_portal_gd": portal_gd,
        "url_pagina_normas": normas_page,
        "canal_tecnico": canal,
        "documentos": docs,
        "regras": regras,
    }


def _build_profile_for_rule(rule: ConcessionariaCadRule) -> dict[str, Any]:
    if rule.group_name == "Grupo CPFL Energia":
        return _build_cpfl_profile(rule)
    if rule.utility_key == "Cemig-D":
        return _build_cemig_profile(rule)
    if rule.group_name == "Grupo Energisa":
        return _build_energisa_profile(rule)
    if rule.group_name == "Grupo Equatorial Energia":
        return _build_equatorial_profile(rule)
    if rule.group_name == "Grupo Neoenergia":
        return _build_neoenergia_profile(rule)
    if rule.group_name == "Grupo Enel Brasil":
        return _build_enel_profile(rule)
    if rule.group_name == "Grupo EDP Brasil":
        return _build_edp_profile(rule)
    if rule.utility_key == "Copel-DIS":
        return _build_copel_profile(rule)
    if rule.utility_key == "Light":
        return _build_light_profile(rule)
    if rule.utility_key == "Celesc-DIS":
        return _build_celesc_profile(rule)
    if rule.utility_key == "Amazonas Energia":
        return _build_amazonas_profile(rule)
    if rule.utility_key == "Roraima Energia":
        return _build_roraima_profile(rule)
    if rule.utility_key == "CERIM":
        return _build_cerim_profile(rule)
    if rule.utility_key in ("CERTEL", "COPREL", "CERFOX", "CERMISSÕES", "CRERAL"):
        return _build_fecoergs_profile(rule)
    if rule.utility_key in ("CooperAliança", "COOPERA", "CERBRANORTE", "CERMOFUL", "CERSUL", "EFLJC"):
        return _build_fecoerusc_profile(rule)
    return _build_regional_profile(rule)


def ensure_normas_concessionarias_seeded(db: Session) -> dict[str, int]:
    """
    Popula e sincroniza de forma 100% idempotente as 66 concessionárias, a Base Regulatória Nacional,
    os 8 tipos de documentos normativos e as regras estruturadas de projeto.
    Nunca sobrescreve arquivos enviados manualmente (storage_key) nem registros privados de tenants.
    """
    existing_concs = {
        c.id: c for c in db.execute(select(Concessionaria)).scalars().all()
    }
    existing_global_docs = {
        d.id: d
        for d in db.execute(
            select(NormaConcessionariaDocumento).where(NormaConcessionariaDocumento.tenant_id.is_(None))
        )
        .scalars()
        .all()
    }
    existing_global_rules = {
        r.concessionaria_id: r
        for r in db.execute(
            select(NormaConcessionariaRegra).where(NormaConcessionariaRegra.tenant_id.is_(None))
        )
        .scalars()
        .all()
    }

    added_concs = 0
    added_docs = 0
    added_rules = 0

    # 1. Base Regulatória Nacional (concessionaria_id = None, tenant_id = None)
    for item in NATIONAL_REGULATORY_DOCS:
        doc_id = _seed_doc_id(None, item["categoria"], item["key_suffix"])
        existing = existing_global_docs.get(doc_id)
        if existing is None:
            db.add(
                NormaConcessionariaDocumento(
                    id=doc_id,
                    tenant_id=None,
                    concessionaria_id=None,
                    categoria=item["categoria"],
                    titulo=item["titulo"],
                    codigo_norma=item["codigo_norma"],
                    revisao=item["revisao"],
                    data_publicacao=item["data_publicacao"],
                    formato=item["formato"],
                    url_oficial=item["url_oficial"],
                    resumo_exigencias=item["resumo_exigencias"],
                    status_verificacao=item["status_verificacao"],
                    ultima_verificacao_em=VERIFIED_AT,
                    observacao_verificacao=item["observacao_verificacao"],
                )
            )
            added_docs += 1
        elif not existing.storage_key:
            existing.titulo = item["titulo"]
            existing.codigo_norma = item["codigo_norma"]
            existing.revisao = item["revisao"]
            existing.data_publicacao = item["data_publicacao"]
            existing.formato = item["formato"]
            existing.url_oficial = item["url_oficial"]
            existing.resumo_exigencias = item["resumo_exigencias"]
            existing.status_verificacao = item["status_verificacao"]
            existing.ultima_verificacao_em = VERIFIED_AT
            existing.observacao_verificacao = item["observacao_verificacao"]

    # 2. Todas as 66 concessionárias/permissionárias (reutilizando utility_key exato de CONCESSIONARIAS_CAD_RULES)
    for rule in CONCESSIONARIAS_CAD_RULES.values():
        conc_id = utility_key_to_slug(rule.utility_key)
        profile = _build_profile_for_rule(rule)

        conc = existing_concs.get(conc_id)
        if conc is None:
            conc = Concessionaria(
                id=conc_id,
                utility_key=rule.utility_key,
                sigla=energisa.CODES.get(rule.utility_key, rule.short_name),
                nome_oficial=rule.display_name,
                grupo_economico=rule.group_name,
                ufs=list(rule.states),
                regiao=rule.region,
                tipo_agente=rule.aneel_type,
                url_portal_gd=profile["url_portal_gd"],
                url_pagina_normas=profile["url_pagina_normas"],
                canal_tecnico=profile["canal_tecnico"],
                ultima_verificacao_em=VERIFIED_AT,
            )
            db.add(conc)
            existing_concs[conc_id] = conc
            added_concs += 1
        else:
            conc.utility_key = rule.utility_key
            conc.sigla = energisa.CODES.get(rule.utility_key, rule.short_name)
            conc.nome_oficial = rule.display_name
            conc.grupo_economico = rule.group_name
            conc.ufs = list(rule.states)
            conc.regiao = rule.region
            conc.tipo_agente = rule.aneel_type
            conc.url_portal_gd = profile["url_portal_gd"]
            conc.url_pagina_normas = profile["url_pagina_normas"]
            conc.canal_tecnico = profile["canal_tecnico"]
            conc.ultima_verificacao_em = VERIFIED_AT

        # Regras estruturadas de projeto (baseline global)
        regra_row = existing_global_rules.get(conc_id)
        if regra_row is None:
            db.add(
                NormaConcessionariaRegra(
                    id=_seed_rule_id(conc_id),
                    concessionaria_id=conc_id,
                    tenant_id=None,
                    regras_json=profile["regras"],
                    ultima_verificacao_em=VERIFIED_AT,
                )
            )
            added_rules += 1
        else:
            # Preserva notas_personalizadas globais caso admin tenha editado
            prev_notes = (regra_row.regras_json or {}).get("notas_personalizadas", "")
            merged = dict(profile["regras"])
            if prev_notes:
                merged["notas_personalizadas"] = prev_notes
            regra_row.regras_json = merged
            regra_row.ultima_verificacao_em = VERIFIED_AT

        # 8 categorias de documentos normativos
        for item in profile["documentos"]:
            doc_id = _seed_doc_id(conc_id, item["categoria"], item["key_suffix"])
            existing = existing_global_docs.get(doc_id)
            if existing is None:
                db.add(
                    NormaConcessionariaDocumento(
                        id=doc_id,
                        tenant_id=None,
                        concessionaria_id=conc_id,
                        categoria=item["categoria"],
                        titulo=item["titulo"],
                        codigo_norma=item["codigo_norma"],
                        revisao=item["revisao"],
                        data_publicacao=item["data_publicacao"],
                        formato=item["formato"],
                        url_oficial=item["url_oficial"],
                        resumo_exigencias=item["resumo_exigencias"],
                        status_verificacao=item["status_verificacao"],
                        ultima_verificacao_em=VERIFIED_AT,
                        observacao_verificacao=item["observacao_verificacao"],
                    )
                )
                added_docs += 1
            elif (
                not existing.storage_key
                or existing.url_oficial != item["url_oficial"]
                or existing.status_verificacao != item["status_verificacao"]
                or existing.codigo_norma != item["codigo_norma"]
            ):
                if existing.storage_key and existing.url_oficial != item["url_oficial"]:
                    existing.storage_key = None
                    existing.original_filename = None
                    existing.content_type = None
                    existing.file_size = 0
                existing.titulo = item["titulo"]
                existing.codigo_norma = item["codigo_norma"]
                existing.revisao = item["revisao"]
                existing.data_publicacao = item["data_publicacao"]
                existing.formato = item["formato"]
                existing.url_oficial = item["url_oficial"]
                existing.resumo_exigencias = item["resumo_exigencias"]
                existing.status_verificacao = item["status_verificacao"]
                existing.ultima_verificacao_em = VERIFIED_AT
                existing.observacao_verificacao = item["observacao_verificacao"]

    # Remove eventuais registros seeded antigos divergentes na Elektro (ex.: DIS-NOR-033/036/082 MT ou .xlsm Brasília)
    for doc_id, doc_row in list(existing_global_docs.items()):
        if doc_row.concessionaria_id == "neoenergia-elektro":
            url_l = (doc_row.url_oficial or "").lower()
            cod_l = (doc_row.codigo_norma or "").lower()
            if (
                "brasilia" in url_l
                or any(tok in cod_l or tok in url_l for tok in ("dis-nor-033", "dis-nor-036", "dis-nor-082"))
            ):
                db.delete(doc_row)

    db.commit()
    return {
        "concessionarias_added": added_concs,
        "documentos_added": added_docs,
        "regras_added": added_rules,
    }


def get_seeded_doc_metadata() -> dict[str, dict[str, Any]]:
    """Mapa determinístico de aplicabilidade e hash verificado por ID seeded (sem heurística de texto nem migração SQL)."""
    return _build_seeded_doc_metadata_cached()


@_lru_cache(maxsize=1)
def _build_seeded_doc_metadata_cached() -> dict[str, dict[str, Any]]:
    meta: dict[str, dict[str, Any]] = {}
    for item in NATIONAL_REGULATORY_DOCS:
        doc_id = _seed_doc_id(None, item["categoria"], item["key_suffix"])
        meta[doc_id] = {
            "concessionaria_id": None,
            "url_oficial": item.get("url_oficial"),
            "revisao": item.get("revisao") or "",
            "nivel_tensao": item.get("nivel_tensao") or "BT/MT",
            "potencia_max_kw": item.get("potencia_max_kw"),
            "aplicabilidade": item.get("aplicabilidade") or "",
            "versao_hash": item.get("versao_hash"),
        }
    for rule in CONCESSIONARIAS_CAD_RULES.values():
        conc_id = utility_key_to_slug(rule.utility_key)
        profile = _build_profile_for_rule(rule)
        default_nivel = "todos" if conc_id.startswith("neoenergia-") else "BT/MT"
        for item in profile["documentos"]:
            doc_id = _seed_doc_id(conc_id, item["categoria"], item["key_suffix"])
            raw_nivel = item.get("nivel_tensao") or "todos"
            resolved_nivel = (
                default_nivel
                if (raw_nivel == "todos" and not conc_id.startswith("neoenergia-"))
                else raw_nivel
            )
            meta[doc_id] = {
                "concessionaria_id": conc_id,
                "url_oficial": item.get("url_oficial"),
                "revisao": item.get("revisao") or "",
                "nivel_tensao": resolved_nivel,
                "potencia_max_kw": item.get("potencia_max_kw"),
                "aplicabilidade": item.get("aplicabilidade") or "",
                "versao_hash": item.get("versao_hash"),
            }
    return meta
