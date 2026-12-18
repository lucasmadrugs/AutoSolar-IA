#!/usr/bin/env python3
"""
Importação curada, validação binária e organização na Biblioteca Técnica do AutoSolar IA
a partir dos arquivos da pasta Google Drive `AutoSolar IA (1)` (ID: 1EQtNWVvpR1FP1lOZmHTJrX_oYjbYHeXY).

Fluxo:
1. Lê todos os arquivos presentes em `--inbox` (ou baixados da pasta Drive), deduplica por SHA-256
   e valida magic bytes / PyMuPDF / ZIP / OLE2 / DWG.
2. Classifica 100% dos arquivos verificados por concessionária/grupo econômico ou Base Regulatória Nacional,
   separando em `storage/normas_brutas/{slug}/` (fora do Git) sem duplicar arquivos com o mesmo SHA-256 na mesma pasta.
3. Gera `docs/auditoria_unifilar/curadoria_arquivos_meta.json` (metadados curados para o publisher) e
   `docs/auditoria_unifilar/02_inventario_importacao_gdrive.md` (relatório auditável arquivo por arquivo).
4. Executa `baixar_normas_publicas.run(apenas_escanear=True, publicar_biblioteca=True)` para atualizar
   `download_manifest.json`, `fila_download_manual.md`, o cofre privado (`global/normas/...`) e o banco.
5. Regenera `docs/auditoria_normas_concessionarias.md` a partir do banco atualizado.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import baixar_normas_publicas as bnp
from app.core.database import SessionLocal, init_db
from app.services.normas_seed import ensure_normas_concessionarias_seeded
from app.services.normas_service import generate_auditoria_markdown

STORAGE_ROOT = REPO_ROOT / "storage" / "normas_brutas"
AUDIT_DIR = REPO_ROOT / "docs" / "auditoria_unifilar"
CURATED_META_PATH = AUDIT_DIR / "curadoria_arquivos_meta.json"
INVENTORY_MD_PATH = AUDIT_DIR / "02_inventario_importacao_gdrive.md"
AUDITORIA_NORMAS_MD_PATH = REPO_ROOT / "docs" / "auditoria_normas_concessionarias.md"

# Grupos econômicos (slugs exatos da tabela `concessionarias`)
CPFL_SLUGS = ["cpfl-paulista", "cpfl-piratininga", "cpfl-santa-cruz", "rge-sul"]
ENERGISA_SLUGS = [
    "energisa-ac",
    "energisa-borborema",
    "energisa-minas-rio",
    "energisa-ms",
    "energisa-mt",
    "energisa-pb",
    "energisa-ro",
    "energisa-se",
    "energisa-sul-sudeste",
    "energisa-to",
]
NEOENERGIA_SLUGS = [
    "neoenergia-coelba",
    "neoenergia-celpe",
    "neoenergia-cosern",
    "neoenergia-elektro",
    "neoenergia-brasilia",
]
ENEL_SLUGS = ["enel-sp", "enel-rj", "enel-ce"]
EQUATORIAL_SLUGS = [
    "equatorial-pa",
    "equatorial-ma",
    "equatorial-pi",
    "equatorial-al",
    "equatorial-go",
    "equatorial-ap",
    "ceee-equatorial",
]
EDP_SLUGS = ["edp-sp", "edp-es"]

# IDs determinísticos dos cards globais da Base Regulatória Nacional (normas_seed.py)
NAT_ID_LEI_14300 = "acc83973-8882-5ac5-b178-ba53444e56d3"
NAT_ID_REN_1000 = "21bf72b2-0792-529f-bb02-f3c3d8da806e"
NAT_ID_PRODIST_M3 = "0297f02d-fa12-5aa5-8e3f-028227176c4c"
NAT_ID_NBR_5410 = "c5b50c15-ab45-50ec-bbf8-cd6125bd6331"

# Mapeamento 100% verificado por inspeção real de conteúdo de todos os 88 arquivos únicos (SHA-256)
# Chave: prefixo de 10 chars do SHA-256 (único e imune a variações de nome no Drive)
CURATED_CATALOG_BY_SHA10: dict[str, dict[str, Any]] = {
    # =========================================================================
    # 1. BASE REGULATÓRIA NACIONAL (FEDERAL / ANEEL / ABNT / UNIVERSAL) — 7 arquivos
    # =========================================================================
    "1020810ab3": {
        "slugs": ["nacional"],
        "dest_filename": "norma_mmgd__Lei_14300_2022_Marco_Legal_MMGD.pdf",
        "categorias": ["norma_mmgd"],
        "target_doc_ids": [NAT_ID_LEI_14300],
        "titulo": "Lei Federal nº 14.300/2022 — Marco Legal da Micro e Minigeração Distribuída (SCEE)",
        "codigo_norma": "Lei nº 14.300/2022",
        "revisao": "Texto Oficial MME/Planalto",
        "data_publicacao": "2022-01-06",
        "resumo_exigencias": "Institui o Marco Legal da MMGD, transição do Fio B (GD I/GD II), limites de micro (≤ 75 kW) e minigeração e regras do SCEE.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Base Regulatória Nacional",
    },
    "06bdd69be4": {
        "slugs": ["nacional"],
        "dest_filename": "norma_mmgd__REN_ANEEL_1000_2021_Consolidada.pdf",
        "categorias": ["norma_mmgd"],
        "target_doc_ids": [NAT_ID_REN_1000],
        "titulo": "Resolução Normativa ANEEL nº 1.000/2021 (Consolidada c/ REN 1.059/2023)",
        "codigo_norma": "REN ANEEL 1.000/2021",
        "revisao": "Consolidada (2026)",
        "data_publicacao": "2026-12-08",
        "resumo_exigencias": "Regras consolidadas de prestação do serviço público de distribuição, prazos de Orçamento de Conexão, vistoria, Art. 73-A (inversão de fluxo) e SCEE.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Base Regulatória Nacional",
    },
    "139abeb8cc": {
        "slugs": ["nacional"],
        "dest_filename": "norma_mmgd__REN_ANEEL_1059_2023_Aprimoramento_MMGD.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "Resolução Normativa ANEEL nº 1.059/2023 — Regulamentação da Lei 14.300 na REN 1.000",
        "codigo_norma": "REN ANEEL 1.059/2023",
        "revisao": "Publicação Original DOU",
        "data_publicacao": "2023-02-07",
        "url_oficial": "https://www2.aneel.gov.br/cedoc/ren20231059.html",
        "resumo_exigencias": "Aprimora as regras de conexão e faturamento de centrais de micro e minigeração distribuída e regulamenta a Lei nº 14.300/2022.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Base Regulatória Nacional",
    },
    "25b1413280": {
        "slugs": ["nacional"],
        "dest_filename": "norma_mmgd__PRODIST_Modulo_3_v9_REN_956_2021.pdf",
        "categorias": ["norma_mmgd"],
        "target_doc_ids": [NAT_ID_PRODIST_M3],
        "titulo": "PRODIST Módulo 3 (v9) — Conexão ao Sistema de Distribuição de Energia Elétrica",
        "codigo_norma": "ANEEL PRODIST Módulo 3",
        "revisao": "Versão 9 (REN 956/2021)",
        "data_publicacao": "2021-12-07",
        "resumo_exigencias": "Requisitos técnicos mínimos nacionais de acesso, proteção de interface, qualidade de energia, medição bidirecional e documentação de conexão.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Base Regulatória Nacional",
    },
    "b3dc538362": {
        "slugs": ["nacional"],
        "dest_filename": "padrao_entrada__ABNT_NBR_5410_2004.pdf",
        "categorias": ["padrao_entrada"],
        "target_doc_ids": [NAT_ID_NBR_5410],
        "titulo": "ABNT NBR 5410:2004 — Instalações Elétricas de Baixa Tensão",
        "codigo_norma": "ABNT NBR 5410:2004",
        "revisao": "Versão Corrigida 2008",
        "data_publicacao": "2004-09-30",
        "resumo_exigencias": "Norma técnica base para dimensionamento de condutores CA, capacidade de condução, queda de tensão, disjuntores, DPS CA, aterramento e proteção.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Base Regulatória Nacional",
    },
    "508c245585": {
        "slugs": ["nacional"],
        "dest_filename": "formularios__ANEEL_SCG_Dados_Registro_Central_Geradora_UFV.docx",
        "categorias": ["formularios"],
        "titulo": "Formulário Padrão ANEEL (SCG) — Dados para Registro de Central Geradora Solar UFV",
        "codigo_norma": "ANEEL SCG · Dados GD UFV",
        "revisao": "Modelo Editável (2022)",
        "data_publicacao": "2022-01-31",
        "resumo_exigencias": "Formulário Word editável oficial da SCG/ANEEL para coleta dos dados cadastrais e técnicos de centrais geradoras fotovoltaicas no SCEE.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Base Regulatória Nacional",
    },
    "2548188654": {
        "slugs": ["nacional"],
        "dest_filename": "cad_unifilar__Diagrama_Unifilar_Chave_Mestre.dwg",
        "categorias": ["cad_unifilar"],
        "titulo": "Modelo Universal CAD — Diagrama Unifilar Chave-Mestre (.DWG AutoCAD)",
        "codigo_norma": "Modelo CAD Universal (DWG AC1032)",
        "revisao": "Base Editável AutoCAD",
        "data_publicacao": "2026-12-17",
        "resumo_exigencias": "Prancha modelo editável em AutoCAD (.dwg) com diagrama unifilar fotovoltaico completo (módulos, inversor, proteções CC/CA, QGBT, medidor e carimbo) adaptável para todas as distribuidoras.",
        "status_verificacao": "arquivo_proprio",
        "grupo_label": "Base Regulatória Nacional (Modelo CAD Universal)",
    },

    # =========================================================================
    # 2. GRUPO CPFL ENERGIA (Paulista, Piratininga, Santa Cruz, RGE Sul) — 15 arquivos
    # =========================================================================
    "f73816e28d": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "norma_mmgd__GED-15303_v13_2025.pdf",
        "categorias": ["norma_mmgd"],
        "target_seed_categories": ["norma_mmgd"],
        "titulo": "Norma Oficial GED-15303 — Conexão de Micro e Minigeração Distribuída (SCEE)",
        "codigo_norma": "GED-15303 (ENER-15303-2025-RE-NOR)",
        "revisao": "Versão 13.0 (2025)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Norma principal de MMGD do Grupo CPFL/RGE: limites de potência, inversão de fluxo (Fast Track/LPI/Zero Grid), proteções, medição e anexos.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "f3f9516efa": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "padrao_entrada__GED-13_v44_2025.pdf",
        "categorias": ["padrao_entrada"],
        "target_seed_categories": ["padrao_entrada"],
        "titulo": "Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT)",
        "codigo_norma": "GED-13 (DIST-13-2025-RE-NOR)",
        "revisao": "Versão 44.0 (04/08/2025)",
        "data_publicacao": "2025-08-04",
        "resumo_exigencias": "Especifica categorias de entrada BT, ramais, caixas de medição, disjuntor geral, DPS obrigatório no padrão e aterramento do Grupo CPFL.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "d0522881bd": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "norma_mmgd__GED-19397_v3_Armazenamento_BESS_2026.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "Norma GED-19397 — Critérios de Acesso com Sistemas de Armazenamento de Energia (BESS)",
        "codigo_norma": "GED-19397 (DIST-19397-2026-RE-NOR)",
        "revisao": "Versão 3.0 (08/09/2026)",
        "data_publicacao": "2026-09-08",
        "resumo_exigencias": "Critérios técnicos de conexão e operação de sistemas híbridos e de armazenamento de energia (baterias/BESS) no sistema elétrico da CPFL/RGE.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "f38e45e029": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "memorial__GED-150217_v2_Manual_Analise_Orcamento_MMGD.pdf",
        "categorias": ["memorial"],
        "titulo": "Orientação Técnica GED-150217 — Manual de Instruções para Análise dos Orçamentos Estimado e de Conexão MMGD",
        "codigo_norma": "GED-150217",
        "revisao": "Versão 2.0",
        "data_publicacao": "2025",
        "resumo_exigencias": "Manual operacional oficial CPFL detalhando critérios de análise técnica dos Orçamentos Estimado e de Conexão de micro e minigeração.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "1fe084e49f": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "memorial__Cartilha_Guia_Acesso_GD_Grupo_CPFL.pdf",
        "categorias": ["memorial", "cad_unifilar"],
        "target_seed_categories": ["memorial", "cad_unifilar"],
        "titulo": "Guia de Acesso ao Sistema de Micro e Minigeração — Cartilha GD Grupo CPFL",
        "codigo_norma": "GED-15303 · Cartilha GD",
        "revisao": "Oficial CPFL",
        "data_publicacao": "2024",
        "resumo_exigencias": "Apresenta de forma prática as regras, documentos obrigatórios, memorial, diagramas e fluxo de solicitação de acesso MMGD no Grupo CPFL/RGE.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "6902a28628": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "cad_unifilar__Guia_Ligacao_Nova_Grupo_A_Projeto_Protecao_CPFL.pdf",
        "categorias": ["cad_unifilar"],
        "titulo": "Guia CPFL — Ligação Nova Grupo A e Projeto de Proteção (Estudos & Exemplos)",
        "codigo_norma": "Guia Grupo A · Proteção CPFL",
        "revisao": "Rev. 4",
        "data_publicacao": "2025",
        "resumo_exigencias": "Recomendações técnicas, documentação obrigatória, fluxos no site Projetos Particulares e exemplos completos de estudos de proteção em Média Tensão.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "0d1f814c18": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "formularios__Anexo_E_GED15303_Solicitacao_Orcamento_Conexao.docx",
        "categorias": ["formularios"],
        "target_seed_categories": ["formularios"],
        "titulo": "Formulário Anexo E (GED-15303) — Solicitação de Orçamento de Conexão MMGD",
        "codigo_norma": "GED-15303 · Anexo E",
        "revisao": "Oficial Editável (.docx)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Modelo Word oficial da CPFL/RGE para protocolo da Solicitação de Orçamento de Conexão de micro e minigeração distribuída.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "87a64e7fd3": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "formularios__Anexo_F_GED15303_Dados_Registro_ANEEL.xlsx",
        "categorias": ["formularios"],
        "titulo": "Formulário Anexo F (GED-15303) — Dados da UC e Registro ANEEL (.xlsx)",
        "codigo_norma": "GED-15303 · Anexo F",
        "revisao": "Oficial Editável (.xlsx)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Planilha Excel oficial do GED-15303 com coordenadas SIRGAS 2000, dados de módulos/inversores e registro da unidade geradora na ANEEL.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "4e32a575a5": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "formularios__Anexo_G1_Cadastro_Beneficiarias_SCEE_CPFL.xlsx",
        "categorias": ["formularios"],
        "titulo": "Anexo G.1 (GED-15303) — Formulário de Cadastro de Beneficiárias SCEE (.xlsx)",
        "codigo_norma": "GED-15303 · Anexo G.1",
        "revisao": "Oficial Editável (.xlsx)",
        "data_publicacao": "2023-03",
        "resumo_exigencias": "Planilha oficial CPFL para cadastro inicial de unidades consumidoras beneficiárias e percentuais de rateio de créditos no SCEE.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "81f1e612b9": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "termos_vistoria__Declaracao_Conformidade_SCRPI_GED15303_ZeroGrid.docx",
        "categorias": ["termos_vistoria"],
        "target_seed_categories": ["termos_vistoria"],
        "titulo": "Declaração de Conformidade SCRPI (GED-15303) — Zero Grid (.docx)",
        "codigo_norma": "GED-15303 · SCRPI Zero Grid",
        "revisao": "Oficial Editável (.docx)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Termo de Responsabilidade Técnica oficial editável para sistemas com controle de bloqueio de injeção na rede (Zero Grid / SCRPI).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "dd4814b036": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "termos_vistoria__Declaracao_Conformidade_SCRPI_GED15303_LPI.docx",
        "categorias": ["termos_vistoria"],
        "titulo": "Declaração de Conformidade SCRPI (GED-15303) — Limitação de Potência Injetável (LPI)",
        "codigo_norma": "GED-15303 · SCRPI LPI",
        "revisao": "Oficial Editável (.docx)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Termo de Responsabilidade Técnica oficial editável para sistemas com limitação controlada de potência injetável (LPI) conforme Art. 73-A.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "6256d6fb46": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "termos_vistoria__Anexo_X_Termo_Opcao_Tarifaria_TUSD_G_Minigeracao.docx",
        "categorias": ["termos_vistoria"],
        "titulo": "Anexo X (CPFL) — Termo de Opção Tarifária TUSD G para Minigeração (.docx)",
        "codigo_norma": "CPFL · Anexo X TUSD G",
        "revisao": "Oficial Editável (.docx)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Termo editável de opção tarifária e enquadramento TUSD G exigido em conexões de minigeração distribuída no Grupo CPFL/RGE.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "dfb17312e0": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "termos_vistoria__Termo_Opcao_Tarifaria_Grupo_A_CPFL_RGE.pdf",
        "categorias": ["termos_vistoria"],
        "titulo": "Termo de Opção Tarifária — Grupo A / Optante B (CPFL Paulista, Piratininga, Santa Cruz e RGE)",
        "codigo_norma": "CPFL/RGE · Opção Tarifária",
        "revisao": "Oficial",
        "data_publicacao": "2019",
        "resumo_exigencias": "Formulário de manifestação de opção tarifária (Optante B, Tarifa Verde/Azul e cronograma de demanda contratada) para clientes Grupo A.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "94098d0db1": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "termos_vistoria__Pedido_Cessao_Troca_Titularidade_CUSD_CCER_CPFL.pdf",
        "categorias": ["termos_vistoria"],
        "titulo": "Solicitação de Cessão de Contratos CUSD/CCER — Troca de Titularidade (CPFL)",
        "codigo_norma": "CPFL · Cessão CUSD/CCER",
        "revisao": "Oficial",
        "data_publicacao": "2025",
        "resumo_exigencias": "Minuta oficial da CPFL para pedido de cessão de contratos CUSD e CCER em processos de troca de titularidade de unidade com geração.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },
    "e87ef81ab6": {
        "slugs": CPFL_SLUGS,
        "dest_filename": "formularios__Documentacao_Comercial_Site_Projetos_Particulares_CPFL.doc",
        "categorias": ["formularios"],
        "titulo": "Formulário de Documentação Comercial — Via Site Projetos Particulares (CPFL)",
        "codigo_norma": "CPFL · DCVP/ECVC/DCAS",
        "revisao": "Oficial (.doc)",
        "data_publicacao": "2024",
        "resumo_exigencias": "Formulário comercial validado pelas áreas DCVP/ECVC/DCAS da CPFL para envio junto a projetos particulares com transformadores e demanda.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo CPFL Energia",
    },

    # =========================================================================
    # 3. CEMIG DISTRIBUIÇÃO (MG) — 7 arquivos (3 já existentes no disco + 4 novos)
    # =========================================================================
    "54189e5eb7": {
        "slugs": ["cemig-d"],
        "dest_filename": "norma_mmgd__ND_5.30_Conexao-em-BT.pdf",
        "categorias": ["norma_mmgd"],
        "target_seed_categories": ["norma_mmgd"],
        "titulo": "ND-5.30 — Requisitos para Conexão de Geração Distribuída em Baixa Tensão (Cemig D)",
        "codigo_norma": "ND-5.30",
        "revisao": "Junho/2025",
        "data_publicacao": "2025-06",
        "resumo_exigencias": "Norma oficial Cemig D para MMGD BT: limites de potência, proteções, desenhos oficiais de diagrama unifilar/selos e regras de vistoria.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Cemig",
    },
    "ab8174144b": {
        "slugs": ["cemig-d"],
        "dest_filename": "norma_mmgd__ND_5.31_Conexao-em-MT.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "ND-5.31 — Requisitos para Conexão de Acessantes Produtores em Média Tensão (Cemig D)",
        "codigo_norma": "ND-5.31",
        "revisao": "Vigente",
        "data_publicacao": "2025",
        "resumo_exigencias": "Requisitos completos de conexão, proteção de interface, telemedição e comissionamento para minigeração e produtores em Média Tensão.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Cemig",
    },
    "ffdbd926d0": {
        "slugs": ["cemig-d"],
        "dest_filename": "padrao_entrada__nd5_1_000001p.pdf",
        "categorias": ["padrao_entrada"],
        "target_seed_categories": ["padrao_entrada"],
        "titulo": "ND-5.1 — Fornecimento de Energia Elétrica em Tensão Secundária — Edificações Individuais (Cemig)",
        "codigo_norma": "ND-5.1",
        "revisao": "Vigente",
        "data_publicacao": "2025",
        "resumo_exigencias": "Padrão de entrada BT individual Cemig: caixas CM-1/CM-2/CM-3, cabos, disjuntores, postes, ramais e malha de aterramento.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Cemig",
    },
    "72b3345fd3": {
        "slugs": ["cemig-d"],
        "dest_filename": "padrao_entrada__ND_5.2_Edificacoes_Coletivas_BT_Cemig.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "ND-5.2 — Fornecimento de Energia Elétrica em Tensão Secundária — Edificações Coletivas (Cemig)",
        "codigo_norma": "ND-5.2",
        "revisao": "Vigente (248 págs.)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Padrão de entrada BT para edificações de uso coletivo, condomínios e centros de medição agrupados na área de concessão da Cemig D.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Cemig",
    },
    "a1cdc19116": {
        "slugs": ["cemig-d"],
        "dest_filename": "padrao_entrada__ND_5.3_Fornecimento_Media_Tensao_Cemig.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "ND-5.3 — Fornecimento de Energia Elétrica em Média Tensão (Rede Aérea ou Subterrânea — Cemig)",
        "codigo_norma": "ND-5.3",
        "revisao": "Vigente (228 págs.)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Critérios de subestações particulares, cabines de medição/transformação e padrões de entrada em Média Tensão (13,8 kV / 23,1 kV / 34,5 kV).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Cemig",
    },
    "534aa41691": {
        "slugs": ["cemig-d"],
        "dest_filename": "cad_unifilar__Cartilha_Modelo_Basico_Projeto_GD_MT_Cemig_2024.pdf",
        "categorias": ["cad_unifilar"],
        "titulo": "Cartilha Técnica Cemig — Modelo Básico de Projeto de Geração Distribuída em Média Tensão",
        "codigo_norma": "Cemig · Cartilha Modelo Projeto GD MT",
        "revisao": "Maio/2024 (15 págs.)",
        "data_publicacao": "2024-05",
        "resumo_exigencias": "Cartilha oficial do Núcleo Técnico Cemig apresentando pranchas e modelo básico de apresentação de projetos GD em Média Tensão.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Cemig",
    },
    "a9b755e4fd": {
        "slugs": ["cemig-d"],
        "dest_filename": "memorial__Cartilha_Modelo_Estudo_Coordenograma_MT_Cemig_2026.pdf",
        "categorias": ["memorial"],
        "titulo": "Cartilha Técnica Cemig — Modelo de Estudo de Proteção e Coordenograma MT (Geração Distribuída)",
        "codigo_norma": "Cemig · Cartilha Coordenograma MT",
        "revisao": "Rev. 2.1 (Janeiro/2026)",
        "data_publicacao": "2026-01",
        "resumo_exigencias": "Modelo completo de memorial de estudo de proteção, ajuste de relés e coordenograma exigido pela Cemig D para injeção de potência em Média Tensão.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Cemig",
    },

    # =========================================================================
    # 4. COPEL DISTRIBUIÇÃO (PR) — 4 arquivos novos
    # =========================================================================
    "ad4cd6e077": {
        "slugs": ["copel-dis"],
        "dest_filename": "norma_mmgd__NTC_905200_Acesso_MMGD_Copel_2024.pdf",
        "categorias": ["norma_mmgd"],
        "target_seed_categories": ["norma_mmgd"],
        "titulo": "NTC 905200 — Acesso de Micro e Minigeração Distribuída ao Sistema da Copel",
        "codigo_norma": "NTC 905200",
        "revisao": "Fevereiro/2024 (144 págs.)",
        "data_publicacao": "2024-02",
        "resumo_exigencias": "Norma completa Copel para MMGD com compensação de energia: requisitos de proteção, unifilares, medição, vistoria e formulários.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Copel",
    },
    "3515e01639": {
        "slugs": ["copel-dis"],
        "dest_filename": "memorial__Modelo_Memorial_Projeto_Protecao_UFV_Copel.pdf",
        "categorias": ["memorial"],
        "target_seed_categories": ["memorial"],
        "titulo": "Modelo Oficial de Memorial — Projeto do Sistema de Proteção UFV (Copel)",
        "codigo_norma": "Copel · Memorial Modelo UFV",
        "revisao": "Modelo V.01 (28 págs.)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Estrutura modelo completa de memorial descritivo e projeto do sistema de proteção para usinas fotovoltaicas conforme NTC Copel.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Copel",
    },
    "35a9e2081c": {
        "slugs": ["copel-dis"],
        "dest_filename": "cad_unifilar__Guia_Copel_Apresentacao_Projetos_Protecao_GD_R2.pdf",
        "categorias": ["cad_unifilar"],
        "target_seed_categories": ["cad_unifilar"],
        "titulo": "Manual Copel (SOD/DPLD) — Apresentação de Projetos de Proteção para Geração Distribuída",
        "codigo_norma": "Copel · Manual Proteção GD R2",
        "revisao": "Revisão R2 (110 págs.)",
        "data_publicacao": "2021-02",
        "resumo_exigencias": "Guia detalhado da Copel sobre elaboração de diagramas unifilares/trifilares, ajustes de proteção, TCs/TPs e estudos para conexão GD.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Copel",
    },
    "f4046dc7c5": {
        "slugs": ["copel-dis"],
        "dest_filename": "termos_vistoria__Check_List_Cabine_Transformacao_300kVA_PEW_Copel_2026.pdf",
        "categorias": ["termos_vistoria"],
        "target_seed_categories": ["termos_vistoria"],
        "titulo": "Checklist de Vistoria Copel (PEW) — Cabine de Transformação até 300 kVA",
        "codigo_norma": "Copel PEW · Checklist Cabine 300 kVA",
        "revisao": "Versão 03/07/2026",
        "data_publicacao": "2026-07-03",
        "resumo_exigencias": "Lista de verificação oficial para agendamento de vistoria via PEW (ART/TRT de execução, protocolo de redes e conformidade de cabine MT até 300 kVA).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Copel",
    },

    # =========================================================================
    # 5. CELESC DISTRIBUIÇÃO (SC) — 4 arquivos novos
    # =========================================================================
    "cab17c392b": {
        "slugs": ["celesc-dis"],
        "dest_filename": "norma_mmgd__I-432.0004_Conexao_Micro_Mini_Geradores_Celesc.pdf",
        "categorias": ["norma_mmgd"],
        "target_seed_categories": ["norma_mmgd"],
        "titulo": "Instrução Normativa I-432.0004 — Requisitos para Conexão de Micro ou Minigeradores (Celesc)",
        "codigo_norma": "I-432.0004",
        "revisao": "Res. DDI nº 200/2020 (Out/2020)",
        "data_publicacao": "2020-10-14",
        "resumo_exigencias": "Norma técnica oficial Celesc para acesso de micro e minigeração distribuída, requisitos de proteção, medição e pranchas.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Celesc",
    },
    "ac9aea4d6b": {
        "slugs": ["celesc-dis"],
        "dest_filename": "termos_vistoria__Guia_Procedimento_Zero_Grid_Celesc_2026.pdf",
        "categorias": ["termos_vistoria"],
        "target_seed_categories": ["termos_vistoria"],
        "titulo": "Guia Oficial Celesc — Procedimento para Projeto de Geração Zero Grid (Projetista)",
        "codigo_norma": "Celesc · Guia Zero Grid",
        "revisao": "Agosto/2026 (9 págs.)",
        "data_publicacao": "2026-08",
        "resumo_exigencias": "Orientações oficiais Celesc para submissão via Agência Web e validação de sistemas fotovoltaicos com bloqueio de injeção (Zero Grid).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Celesc",
    },
    "7a2c08b5f9": {
        "slugs": ["celesc-dis"],
        "dest_filename": "cad_unifilar__Guia_Estudo_Anti_Ilhamento_Celesc.pdf",
        "categorias": ["cad_unifilar"],
        "titulo": "Guia Técnico Celesc (DVGT) — Estudo de Estabilidade Transitória para Funções de Anti-Ilhamento",
        "codigo_norma": "Celesc DVGT · Guia Anti-Ilhamento",
        "revisao": "Oficial (10 págs.)",
        "data_publicacao": "2024",
        "resumo_exigencias": "Diretrizes técnicas Celesc para estudo de estabilidade transitória e parametrização das funções de proteção anti-ilhamento em GD.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Celesc",
    },
    "6941eb1b2a": {
        "slugs": ["celesc-dis"],
        "dest_filename": "formularios__Guia_Completo_Envio_Projetos_Agencia_Web_v3.0_Celesc_2025.pdf",
        "categorias": ["formularios", "memorial"],
        "target_seed_categories": ["formularios"],
        "titulo": "Guia Completo Agência Web Projetista v3.0 — Envio de Projetos Elétricos e GD (Celesc Conecte)",
        "codigo_norma": "Celesc Conecte · Guia Agência Web v3.0",
        "revisao": "Versão 3.0 (Março/2025 · 72 págs.)",
        "data_publicacao": "2025-03",
        "resumo_exigencias": "Manual passo a passo oficial da Celesc para protocolo de projetos elétricos e geração distribuída no Portal Técnico Conecte / Agência Web.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Celesc",
    },

    # =========================================================================
    # 6. GRUPO ENERGISA (10 distribuidoras) — 7 arquivos novos
    # =========================================================================
    "ed15ddaa39": {
        "slugs": ENERGISA_SLUGS,
        "dest_filename": "norma_mmgd__NDU_013_v9.0_Abril_2026_Conexao_GD_BT_Energisa.pdf",
        "categorias": ["norma_mmgd", "cad_unifilar"],
        "target_seed_categories": ["norma_mmgd", "cad_unifilar"],
        "titulo": "NDU-013 (v9.0 — Abr/2026) — Critérios para Conexão em Baixa Tensão de Geração Distribuída (Energisa)",
        "codigo_norma": "NDU-013",
        "revisao": "Versão 9.0 (Abril/2026 · 113 págs.)",
        "data_publicacao": "2026-04",
        "resumo_exigencias": "Norma Técnica Unificada Energisa para MMGD BT: limites de potência, inversão de fluxo, proteções, modelos de diagramas unifilares, placa e vistoria.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Energisa",
    },
    "830d53af2e": {
        "slugs": ENERGISA_SLUGS,
        "dest_filename": "norma_mmgd__NDU_015_v8.0_Abril_2026_Conexao_GD_MT_Energisa.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "NDU-015 (v8.0 — Abr/2026) — Critérios para Conexão em Média Tensão de Geração Distribuída (Energisa)",
        "codigo_norma": "NDU-015",
        "revisao": "Versão 8.0 (Abril/2026 · 149 págs.)",
        "data_publicacao": "2026-04",
        "resumo_exigencias": "Norma Técnica Unificada Energisa para conexão de minigeração e acessantes de GD em Média Tensão (proteção, relés, medição e comissionamento).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Energisa",
    },
    "940b4aab66": {
        "slugs": ENERGISA_SLUGS,
        "dest_filename": "padrao_entrada__NDU_001_v7.0_Nov_2024_Fornecimento_BT_Energisa.pdf",
        "categorias": ["padrao_entrada"],
        "target_seed_categories": ["padrao_entrada"],
        "titulo": "NDU-001 (v7.0 — Nov/2024) — Fornecimento de Energia Elétrica em Tensão Secundária (BT — Energisa)",
        "codigo_norma": "NDU-001",
        "revisao": "Versão 7.0 (Novembro/2024 · 162 págs.)",
        "data_publicacao": "2024-11",
        "resumo_exigencias": "Norma de padrão de entrada BT Energisa para edificações individuais ou agrupadas até 3 UCs (cabos, disjuntores, postes, caixas e aterramento).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Energisa",
    },
    "b1f02d16f7": {
        "slugs": ENERGISA_SLUGS,
        "dest_filename": "formularios__Anexo_I_Formulario_Orcamento_Conexao_Central_Geradora_Energisa.xlsx",
        "categorias": ["formularios"],
        "target_seed_categories": ["formularios"],
        "titulo": "Anexo I (Energisa) — Formulário de Solicitação de Orçamento de Conexão para Central Geradora (.xlsx)",
        "codigo_norma": "Energisa · Anexo I Orçamento Conexão",
        "revisao": "Oficial Editável (.xlsx)",
        "data_publicacao": "2023-12",
        "resumo_exigencias": "Planilha Excel oficial do Grupo Energisa para solicitação de Orçamento de Conexão (dados cadastrais, RT, modalidade e dados técnicos da UFV).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Energisa",
    },
    "25ec05eacc": {
        "slugs": ENERGISA_SLUGS,
        "dest_filename": "termos_vistoria__Formulario_Sistema_Compensacao_UCs_Rateio_Energisa.pdf",
        "categorias": ["termos_vistoria"],
        "target_seed_categories": ["termos_vistoria"],
        "titulo": "Formulário Energisa — Alteração e Cadastro de Unidades Consumidoras no Sistema de Compensação (Rateio)",
        "codigo_norma": "Energisa · Rateio SCEE",
        "revisao": "REN 1.059/2023 (4 págs.)",
        "data_publicacao": "2024",
        "resumo_exigencias": "Formulário oficial Energisa para cadastro ou alteração de unidades beneficiárias e percentuais de compensação (máximo 100%, 2 casas decimais).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Energisa",
    },
    "2a5657d03d": {
        "slugs": ENERGISA_SLUGS,
        "dest_filename": "formularios__Formulario_Alteracao_Modalidade_GD_Energisa.pdf",
        "categorias": ["formularios"],
        "titulo": "Formulário Energisa — Alteração de Modalidade de Geração Distribuída",
        "codigo_norma": "Energisa · Alteração Modalidade GD",
        "revisao": "Lei 14.300/2022 (4 págs.)",
        "data_publicacao": "2024",
        "resumo_exigencias": "Formulário oficial Energisa para alteração entre Autoconsumo Local, Autoconsumo Remoto, Geração Compartilhada e EMUC.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Energisa",
    },
    "2ca1930101": {
        "slugs": ENERGISA_SLUGS,
        "dest_filename": "termos_vistoria__Formulario_Troca_Titularidade_UC_Geradora_Energisa.pdf",
        "categorias": ["termos_vistoria"],
        "titulo": "Formulário Energisa — Solicitação de Troca de Titularidade de Unidade Geradora",
        "codigo_norma": "Energisa · Troca Titularidade GD",
        "revisao": "REN 1.059/2023 (1 pág.)",
        "data_publicacao": "2024",
        "resumo_exigencias": "Formulário oficial Energisa com regras de documentação PF/PJ e destinação de créditos remanescentes na troca de titularidade de UC com GD.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Energisa",
    },

    # =========================================================================
    # 7. GRUPO NEOENERGIA (5 distribuidoras + específicos Elektro) — 11 arquivos novos
    # =========================================================================
    "2c6a55ee67": {
        "slugs": NEOENERGIA_SLUGS,
        "dest_filename": "norma_mmgd__DIS-NOR-031_Rev02_Mai2025_Microgeracao_Neoenergia.pdf",
        "categorias": ["norma_mmgd", "cad_unifilar"],
        "target_seed_categories": ["norma_mmgd", "cad_unifilar"],
        "titulo": "DIS-NOR-031 (Rev. 02 — Mai/2025) — Conexão de Microgeradores ao Sistema de Distribuição (Neoenergia)",
        "codigo_norma": "DIS-NOR-031",
        "revisao": "Rev. 02 (16/05/2025 · 41 págs.)",
        "data_publicacao": "2025-05-16",
        "resumo_exigencias": "Norma corporativa unificada Neoenergia (Coelba, Celpe, Cosern, Elektro, Brasília) para microgeração BT, SCRPI, Zero Grid e unifilar.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia",
    },
    "5cd27e4296": {
        "slugs": NEOENERGIA_SLUGS,
        "dest_filename": "norma_mmgd__DIS-NOR-033_Rev02_Minigeracao_MT_Neoenergia.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "DIS-NOR-033 (Rev. 02) — Conexão de Geradores em Paralelo e Minigeração Distribuída em Média Tensão (Neoenergia)",
        "codigo_norma": "DIS-NOR-033",
        "revisao": "Rev. 02 (08/04/2024 · 46 págs.)",
        "data_publicacao": "2024-04-08",
        "resumo_exigencias": "Norma unificada Neoenergia para minigeração distribuída e paralelismo em Média Tensão (proteções, relés, estudos e comissionamento).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia",
    },
    "45eaeea05a": {
        "slugs": NEOENERGIA_SLUGS,
        "dest_filename": "padrao_entrada__DIS-NOR-030_Rev07_Abr2026_Fornecimento_BT_Neoenergia.pdf",
        "categorias": ["padrao_entrada"],
        "target_seed_categories": ["padrao_entrada"],
        "titulo": "DIS-NOR-030 (Rev. 07 — Abr/2026) — Fornecimento em Tensão Secundária a Edificações Individuais (Neoenergia)",
        "codigo_norma": "DIS-NOR-030",
        "revisao": "Rev. 07 (17/04/2026 · 142 págs.)",
        "data_publicacao": "2026-04-17",
        "resumo_exigencias": "Norma unificada de padrão de entrada BT individual do Grupo Neoenergia (caixas de medição, disjuntores, condutores, eletrodutos e aterramento).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia",
    },
    "72770cbea5": {
        "slugs": NEOENERGIA_SLUGS,
        "dest_filename": "padrao_entrada__Manual_Tecnico_Ligacao_Individual_MT_DIS-NOR-036_Neoenergia_2026.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "Manual Técnico Neoenergia — Projetos de Ligação Individual em Média Tensão (Ref. DIS-NOR-036)",
        "codigo_norma": "DIS-NOR-036 · Manual Técnico MT",
        "revisao": "Maio/2026 (28 págs.)",
        "data_publicacao": "2026-05-04",
        "resumo_exigencias": "Guia prático ilustrado do Grupo Neoenergia para elaboração de projetos de padrão de entrada individual em Média Tensão conforme DIS-NOR-036.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia",
    },
    "548aeabe12": {
        "slugs": NEOENERGIA_SLUGS,
        "dest_filename": "termos_vistoria__FRP_Formulario_Rateio_Percentuais_Neoenergia.xls",
        "categorias": ["termos_vistoria"],
        "target_seed_categories": ["termos_vistoria"],
        "titulo": "FRP — Formulário de Rateio por Percentuais de Créditos SCEE (Neoenergia · .xls)",
        "codigo_norma": "Neoenergia · FRP Rateio (Art. 655-H)",
        "revisao": "REN 1.059/2023 (.xls)",
        "data_publicacao": "2024",
        "url_oficial": "https://www.neoenergia.com/documents/d/sp/frp-formulario-de-rateio-por-percentuais?download=true",
        "resumo_exigencias": "Planilha oficial Neoenergia para declaração de rateio percentual (soma obrigatória de 100,00%) das unidades participantes do SCEE.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia",
    },
    "eb9d64500f": {
        "slugs": ["neoenergia-elektro"],
        "dest_filename": "padrao_entrada__FAQ_Fornecimento_Individual_BT_Neoenergia_Elektro.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "Perguntas Frequentes (FAQ) — Fornecimento Individual em Baixa Tensão (Neoenergia Elektro)",
        "codigo_norma": "Neoenergia Elektro · FAQ DIS-NOR-030",
        "revisao": "Oficial (5 págs.)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Informativo técnico de apoio da Neoenergia Elektro resumindo dúvidas frequentes de ligação individual BT e referência à DIS-NOR-030.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia (Elektro)",
    },
    "540cff5214": {
        "slugs": ["neoenergia-elektro"],
        "dest_filename": "formularios__ND.64-F-001_Carta_Apresentacao_Projeto_GD_Elektro.docx",
        "categorias": ["formularios"],
        "target_seed_categories": ["formularios"],
        "titulo": "Formulário ND.64-F-001 — Carta de Apresentação de Projeto de Geração Distribuída (Elektro)",
        "codigo_norma": "ND.64-F-001",
        "revisao": "Editável (.docx)",
        "data_publicacao": "2024",
        "resumo_exigencias": "Modelo editável de carta de encaminhamento de projeto de geração distribuída para análise técnica na Neoenergia Elektro.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia (Elektro)",
    },
    "272ffa013f": {
        "slugs": ["neoenergia-elektro"],
        "dest_filename": "formularios__ND.64-F-002_Consulta_Acesso_MMGD_Elektro.docx",
        "categorias": ["formularios"],
        "titulo": "Formulário ND.64-F-002 — Informações para Consulta de Acesso MMGD (Elektro)",
        "codigo_norma": "ND.64-F-002",
        "revisao": "Editável (.docx)",
        "data_publicacao": "2024",
        "resumo_exigencias": "Formulário Word editável para protocolo de Consulta de Acesso de micro e minigeração distribuída na Neoenergia Elektro.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia (Elektro)",
    },
    "87f945f8a1": {
        "slugs": ["neoenergia-elektro"],
        "dest_filename": "formularios__ND.64-F-005_Solicitacao_Acesso_Minigeracao_Elektro.docx",
        "categorias": ["formularios"],
        "titulo": "Formulário ND.64-F-005 — Solicitação de Acesso para Minigeração Distribuída (Elektro)",
        "codigo_norma": "ND.64-F-005",
        "revisao": "Editável (.docx)",
        "data_publicacao": "2024",
        "resumo_exigencias": "Formulário Word editável oficial para Solicitação de Acesso de centrais de minigeração distribuída na Neoenergia Elektro.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia (Elektro)",
    },
    "67407a1c15": {
        "slugs": ["neoenergia-elektro"],
        "dest_filename": "termos_vistoria__Check_List_Projeto_Particular_ND65_Minigeracao_Elektro.pdf",
        "categorias": ["termos_vistoria"],
        "titulo": "Checklist Projeto Particular ND.65 — Documentação de Minigeração (Elektro)",
        "codigo_norma": "ND.65 · Checklist Minigeração",
        "revisao": "v2020 (1 pág.)",
        "data_publicacao": "2020",
        "resumo_exigencias": "Checklist resumido da documentação comercial e técnica exigida para aprovação de projeto particular de minigeração na Elektro.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia (Elektro)",
    },
    "98cc668383": {
        "slugs": ["neoenergia-elektro"],
        "dest_filename": "formularios__F-PDS-Anexo_2_Informacoes_Solicitacao_Acesso_Elektro.doc",
        "categorias": ["formularios"],
        "titulo": "Formulário F-PDS Anexo 2 — Informações para Solicitação de Acesso de Acessante (Elektro · .doc)",
        "codigo_norma": "F-PDS · Anexo 2",
        "revisao": "Editável (.doc)",
        "data_publicacao": "2024",
        "resumo_exigencias": "Modelo Word para preenchimento de dados técnicos e cadastrais de acessantes (autoprodutor, cogerador, produtor independente) na Elektro.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Neoenergia (Elektro)",
    },

    # =========================================================================
    # 8. GRUPO ENEL BRASIL (SP, RJ, CE + específicos Enel SP) — 8 arquivos (1 existente + 7 novos)
    # =========================================================================
    "aa2bbd9dba": {
        "slugs": ENEL_SLUGS,
        "dest_filename": "norma_mmgd__Conexao_de_Micro_e_Minigeracao_Distribuida_ao_Sistema_Eletrico_da_En.pdf",
        "categorias": ["norma_mmgd"],
        "target_seed_categories": ["norma_mmgd"],
        "titulo": "Especificação Técnica GRI-EDBR-CNC-GRI-0005 (v05) — Conexão de MMGD ao Sistema Elétrico Enel Grids Brasil",
        "codigo_norma": "GRI-EDBR-CNC-GRI-0005",
        "revisao": "Versão 05 (30/07/2024 · 52 págs.)",
        "data_publicacao": "2024-07-30",
        "resumo_exigencias": "Norma vigente unificada da Enel Grids Brasil (SP, RJ, CE) para conexão de micro e minigeração distribuída, proteções e diagramas.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Enel Brasil",
    },
    "6e5fccdcba": {
        "slugs": ENEL_SLUGS,
        "dest_filename": "norma_mmgd__CNC-OMBR-MAT-18-0122-EDBR_v04_Enel_Grids_Brasil.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "Especificação Técnica CNC-OMBR-MAT-18-0122-EDBR (v04) — Conexão de MMGD Enel Grids Brasil",
        "codigo_norma": "CNC-OMBR-MAT-18-0122-EDBR",
        "revisao": "Versão 04 (24/11/2023 · 51 págs.)",
        "data_publicacao": "2023-11-24",
        "resumo_exigencias": "Especificação técnica corporativa anterior da Enel Grids Brasil (referência complementar para projetos em andamento e históricos).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Enel Brasil",
    },
    "e1247f355b": {
        "slugs": ENEL_SLUGS,
        "dest_filename": "formularios__Formulario_Solicitacao_Acesso_Microgeracao_ate_10kW_Enel.pdf",
        "categorias": ["formularios"],
        "target_seed_categories": ["formularios"],
        "titulo": "Formulário Enel — Solicitação de Acesso para Microgeração Distribuída ≤ 10 kW",
        "codigo_norma": "Enel · Form. Microgeração ≤ 10 kW",
        "revisao": "Oficial (1 pág.)",
        "data_publicacao": "2023",
        "resumo_exigencias": "Formulário oficial Enel para solicitação de acesso de microgeração com potência igual ou inferior a 10 kW e checklist de anexos.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Enel Brasil",
    },
    "87869176f0": {
        "slugs": ENEL_SLUGS,
        "dest_filename": "formularios__Formulario_Solicitacao_Acesso_Microgeracao_acima_10kW_Enel.pdf",
        "categorias": ["formularios"],
        "titulo": "Formulário Enel — Solicitação de Acesso para Microgeração Distribuída > 10 kW",
        "codigo_norma": "Enel · Form. Microgeração > 10 kW",
        "revisao": "Oficial (1 pág.)",
        "data_publicacao": "2023",
        "resumo_exigencias": "Formulário oficial Enel para solicitação de acesso de sistemas de microgeração com potência superior a 10 kW até 75 kW.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Enel Brasil",
    },
    "73462a5d4b": {
        "slugs": ENEL_SLUGS,
        "dest_filename": "formularios__Formulario_Solicitacao_Acesso_Minigeracao_Enel.pdf",
        "categorias": ["formularios"],
        "titulo": "Formulário Enel — Solicitação de Acesso para Minigeração Distribuída",
        "codigo_norma": "Enel · Form. Minigeração",
        "revisao": "Oficial (2 págs.)",
        "data_publicacao": "2023",
        "resumo_exigencias": "Formulário oficial Enel para protocolo de solicitação de acesso de usinas de minigeração distribuída (Grupo A/B).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Enel Brasil",
    },
    "161a3420bf": {
        "slugs": ["enel-sp"],
        "dest_filename": "norma_mmgd__NTE-G-022-1_Requisitos_Geracao_Enel_SP.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "Norma Técnica NTE-G-022-1 — Requisitos para Acessantes de Geração (Enel Distribuição SP)",
        "codigo_norma": "NTE-G-022-1",
        "revisao": "Atualizado em 02/01/2019 (16 págs.)",
        "data_publicacao": "2019-01-02",
        "resumo_exigencias": "Requisitos técnicos para acessantes de geração ao sistema de distribuição da Enel SP e habilitação para leilões de energia.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Enel Brasil (SP)",
    },
    "35c6d02f7d": {
        "slugs": ["enel-sp"],
        "dest_filename": "formularios__Anexo_I_Consulta_Solicitacao_Acesso_Enel_SP.pdf",
        "categorias": ["formularios"],
        "titulo": "Anexo I (Enel SP) — Formulário de Consulta ou Solicitação de Acesso de Acessante Gerador",
        "codigo_norma": "Enel SP · Anexo I Acesso Gerador",
        "revisao": "Adequado Dez/2020 (2 págs.)",
        "data_publicacao": "2020-12-30",
        "resumo_exigencias": "Formulário de Consulta ou Solicitação de Acesso específico da Enel Distribuição São Paulo para acessantes geradores.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Enel Brasil (SP)",
    },
    "a287cd9a30": {
        "slugs": ["enel-sp"],
        "dest_filename": "formularios__Anexo_IV_Requerimento_DAL_Enel_SP.pdf",
        "categorias": ["formularios"],
        "titulo": "Anexo IV (Enel SP) — Formulário de Requerimento de DAL (Central Geradora)",
        "codigo_norma": "Enel SP · Anexo IV Requerimento DAL",
        "revisao": "Maio/2021 (2 págs.)",
        "data_publicacao": "2021-05-25",
        "resumo_exigencias": "Formulário oficial Enel Distribuição SP para requerimento de Declaração de Atendimento Legal / Acesso (DAL) com curvas de geração.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Enel Brasil (SP)",
    },

    # =========================================================================
    # 9. LIGHT SESA (RJ) — 18 arquivos (2 existentes + 16 novos)
    # =========================================================================
    "00af6a187e": {
        "slugs": ["light"],
        "dest_filename": "norma_mmgd__NT-GD-BT_2026_Microgeracao_Grid_Zero_Light.pdf",
        "categorias": ["norma_mmgd"],
        "target_seed_categories": ["norma_mmgd"],
        "titulo": "NT-GD-BT (Edição 2026) — Conexão de Microgeração e Grid Zero em Baixa Tensão (Light)",
        "codigo_norma": "NT-GD-BT (2026)",
        "revisao": "Edição 2026 (50 págs.)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Norma técnica vigente da Light para conexão de microgeração distribuída e sistemas Grid Zero em Baixa Tensão sob REN 1.000/2021.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "92e23c0082": {
        "slugs": ["light"],
        "dest_filename": "norma_mmgd__NT-GD-MT_2026_MMGD_Grid_Zero_Media_Tensao_Light.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "NT-GD-MT (Edição 2026) — Conexão de Microgeração, Minigeração e Grid Zero em Média Tensão (Light)",
        "codigo_norma": "NT-GD-MT (2026)",
        "revisao": "Edição 2026 (57 págs.)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Norma técnica vigente da Light para conexão de micro/minigeração e autoprodutores Grid Zero ao sistema de Média Tensão.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "30ce7c1eee": {
        "slugs": ["light"],
        "dest_filename": "norma_mmgd__IT_DTE_DTP_01_2012_Rev_Jul2020_MMGD_Light.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "Informação Técnica DTE/DTP 01/2012 (Rev. Jul/2020) — Procedimentos MMGD até 36,2 kV (Light)",
        "codigo_norma": "IT DTE/DTP 01/2012",
        "revisao": "Rev. Julho/2020 (40 págs.)",
        "data_publicacao": "2020-07",
        "resumo_exigencias": "Versão histórica de referência da Light para procedimentos de conexão de micro e minigeração até classe 36,2 kV (substituída pela NT-GD-BT/MT 2026).",
        "status_verificacao": "revisao_antiga",
        "grupo_label": "Light",
    },
    "2cd9ac9ad3": {
        "slugs": ["light"],
        "dest_filename": "padrao_entrada__RECON-BT_2026.pdf",
        "categorias": ["padrao_entrada"],
        "target_seed_categories": ["padrao_entrada"],
        "titulo": "RECON-BT 2026 — Regulamento de Instalações Consumidoras em Baixa Tensão (Light)",
        "codigo_norma": "RECON-BT 2026",
        "revisao": "Edição 2026 (405 págs.)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Regulamento técnico completo de padrões de entrada BT da Light (caixas, ramais, proteções, dimensionamento e tabelas construtivas).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "d62edc42d6": {
        "slugs": ["light"],
        "dest_filename": "cad_unifilar__MODELO_DE_PROJETO_LIGHT_INDIVIDUAL.pdf",
        "categorias": ["cad_unifilar"],
        "target_seed_categories": ["cad_unifilar"],
        "titulo": "Modelo de Projeto Light — Entrada Individual (Prancha Oficial RECON-BT)",
        "codigo_norma": "Light · Modelo Projeto Individual",
        "revisao": "Oficial (1 prancha)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Prancha técnica oficial da Light com vista frontal, corte, padrão de ligação individual, carimbo e especificações RECON-BT.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "fbe9ee68d4": {
        "slugs": ["light"],
        "dest_filename": "cad_unifilar__MODELO_DE_PROJETO_LIGHT_COLETIVO.pdf",
        "categorias": ["cad_unifilar"],
        "titulo": "Modelo de Projeto Light — Entrada Coletiva (Prancha Oficial com Quadro de Cargas)",
        "codigo_norma": "Light · Modelo Projeto Coletivo",
        "revisao": "Oficial (1 prancha)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Prancha modelo oficial da Light para entradas coletivas com tabela de demandas por unidade, proteções, condutores e diagrama.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "75b7272de4": {
        "slugs": ["light"],
        "dest_filename": "formularios__Kit_Tecnico_PSD-i_Entrada_Individual_Light.xlsm",
        "categorias": ["formularios"],
        "target_seed_categories": ["formularios"],
        "titulo": "Kit Técnico PSD-i (Light) — Pedido de Serviços Diversos Entrada Individual (.xlsm)",
        "codigo_norma": "Light · Kit Técnico PSD-i",
        "revisao": "Oficial Editável (.xlsm)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Planilha macro oficial da Light para protocolo de Pedido de Serviços Diversos e aprovação técnica em entrada individual.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "90226c4ebd": {
        "slugs": ["light"],
        "dest_filename": "formularios__Kit_Tecnico_PSD-c_Entrada_Coletiva_Light.xlsm",
        "categorias": ["formularios"],
        "titulo": "Kit Técnico PSD-c (Light) — Pedido de Serviços Diversos Entrada Coletiva (.xlsm)",
        "codigo_norma": "Light · Kit Técnico PSD-c",
        "revisao": "Oficial Editável (.xlsm)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Planilha macro oficial da Light para protocolo de Pedido de Serviços Diversos em entradas coletivas / múltiplas UCs.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "15e8957568": {
        "slugs": ["light"],
        "dest_filename": "termos_vistoria__Orientacao_Tecnica_Preenchimento_ART_RRT_TRT_Light_2026.pdf",
        "categorias": ["termos_vistoria"],
        "target_seed_categories": ["termos_vistoria"],
        "titulo": "Orientação Técnica Light (2026) — Preenchimento e Apresentação de ART, RRT ou TRT",
        "codigo_norma": "Light · Orientação ART/RRT/TRT 2026",
        "revisao": "Edição 2026 (13 págs.)",
        "data_publicacao": "2026-07-07",
        "resumo_exigencias": "Regras oficiais da Light sobre preenchimento obrigatório de ART, RRT e TRT para evitar reprovações em análises e vistorias.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "0496e77193": {
        "slugs": ["light"],
        "dest_filename": "memorial__Aprovacao_Previa_Projeto_Entrada_Light.pdf",
        "categorias": ["memorial"],
        "target_seed_categories": ["memorial"],
        "titulo": "Informativo Light — Casos de Aprovação Prévia de Projeto de Entrada (analiseproj@light.com.br)",
        "codigo_norma": "Light · Aprovação Prévia Entrada",
        "revisao": "Oficial (1 pág.)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Define os cenários que exigem aprovação prévia de projeto de entrada junto à engenharia da Light antes do fornecimento definitivo.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "db02aae152": {
        "slugs": ["light"],
        "dest_filename": "padrao_entrada__Fabricantes_Validados_RECON-BT_Fev2026_Light.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "Fabricantes Validados RECON-BT (Fevereiro/2026) — Caixas e Painéis Homologados Light",
        "codigo_norma": "RECON-BT · Fabricantes Validados",
        "revisao": "Fevereiro/2026 (28 págs.)",
        "data_publicacao": "2026-02",
        "resumo_exigencias": "Relação oficial atualizada de fabricantes e modelos de caixas, painéis poliméricos e metálicos homologados para padrões RECON-BT Light.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "5136e99531": {
        "slugs": ["light"],
        "dest_filename": "padrao_entrada__Glossario_RECON-BT_2025_Light.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "Glossário Técnico RECON-BT (2025) — Termos e Siglas Oficiais Light",
        "codigo_norma": "RECON-BT · Glossário 2025",
        "revisao": "Edição 2025 (22 págs.)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Definições oficiais de siglas, componentes e termos técnicos empregados no RECON-BT e nas normas técnicas da Light.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "f5a629d886": {
        "slugs": ["light"],
        "dest_filename": "padrao_entrada__Entradas_Coletivas_Existentes_2024_Light.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "Procedimento Light — Adequação de Entradas Coletivas Existentes (2024)",
        "codigo_norma": "RECON-BT · Entradas Coletivas 2024",
        "revisao": "Edição 2024 (25 págs.)",
        "data_publicacao": "2024-04",
        "resumo_exigencias": "Critérios técnicos para adequação, reforma e aumento de carga em entradas coletivas existentes na concessão da Light.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "f5cd44b5fb": {
        "slugs": ["light"],
        "dest_filename": "padrao_entrada__Padrao_Entrada_Telemedicao_Externalizado_Light_2026.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "Padrão de Entrada Light — Sistema de Telemedição Externalizado (2026)",
        "codigo_norma": "RECON-BT · Telemedição Externalizada",
        "revisao": "Julho/2026 (15 págs.)",
        "data_publicacao": "2026-07",
        "resumo_exigencias": "Requisitos construtivos e de instalação do padrão de entrada preparado para sistema de telemedição externalizado da Light.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "37f58b250d": {
        "slugs": ["light"],
        "dest_filename": "padrao_entrada__Padrao_Via_Publica_2024_Light.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "Padrão de Entrada em Via Pública (2024) — Light",
        "codigo_norma": "RECON-BT · Padrão Via Pública 2024",
        "revisao": "Edição 2024 (33 págs.)",
        "data_publicacao": "2024-04",
        "resumo_exigencias": "Especificações de instalações elétricas e ligações em via pública (quiosques, bancas, mobiliário urbano) na área da Light.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "766363d7f9": {
        "slugs": ["light"],
        "dest_filename": "padrao_entrada__Procedimento_Condominios_Multiplas_Edificacoes_2024_Light.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "Procedimento Light — Ligações Novas de Condomínios com Múltiplas Edificações (2024)",
        "codigo_norma": "RECON-BT · Condomínios 2024",
        "revisao": "Edição 2024 (36 págs.)",
        "data_publicacao": "2024-11",
        "resumo_exigencias": "Diretrizes técnicas e fluxo de aprovação para condomínios horizontais e verticais com múltiplas edificações na área da Light.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "f4d9396343": {
        "slugs": ["light"],
        "dest_filename": "padrao_entrada__Procedimento_Validacao_Materiais_Equipamentos_Light.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "Procedimento Light — Validação de Materiais e Equipamentos para Padrões de Entrada BT/MT",
        "codigo_norma": "RECON · Validação Materiais",
        "revisao": "Oficial (17 págs.)",
        "data_publicacao": "2022-10",
        "resumo_exigencias": "Requisitos gerais de ensaios e homologação de materiais/equipamentos utilizados nos padrões de entrada BT e MT da Light.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },
    "296ac7aaeb": {
        "slugs": ["light"],
        "dest_filename": "padrao_entrada__PROCT_2020_Projetos_Construcao_Redes_Light.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "PROCT 2020 — Procedimentos de Engenharia e Expansão da Rede de Distribuição (Light)",
        "codigo_norma": "PROCT 2020",
        "revisao": "Edição 2020/2023 (40 págs.)",
        "data_publicacao": "2023-03",
        "resumo_exigencias": "Procedimentos técnicos da Diretoria de Engenharia da Light para projetos e obras de extensão/adequação de rede por terceiros.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Light",
    },

    # =========================================================================
    # 10. GRUPO EDP BRASIL (SP, ES) — 3 arquivos (2 existentes + 1 novo)
    # =========================================================================
    "9bd378103c": {
        "slugs": EDP_SLUGS,
        "dest_filename": "norma_mmgd__PT.DT.PDN.00059_V8.pdf",
        "categorias": ["norma_mmgd"],
        "target_seed_categories": ["norma_mmgd"],
        "titulo": "PT.DT.PDN.00059 (V08 — Abr/2026) — Conexão de Microgeradores em Baixa Tensão (EDP)",
        "codigo_norma": "PT.DT.PDN.00059",
        "revisao": "Versão 08 (14/04/2026 · 26 págs.)",
        "data_publicacao": "2026-04-14",
        "resumo_exigencias": "Padrão técnico vigente da EDP SP e EDP ES para conexão de microgeração distribuída em Baixa Tensão.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo EDP Brasil",
    },
    "342e1547be": {
        "slugs": EDP_SLUGS,
        "dest_filename": "norma_mmgd__PT.DT.PDN.00058_V8.pdf",
        "categorias": ["norma_mmgd"],
        "titulo": "PT.DT.PDN.00058 (V08) — Conexão de Micro e Minigeradores em Média Tensão (EDP)",
        "codigo_norma": "PT.DT.PDN.00058",
        "revisao": "Versão 08 (16/08/2024 · 30 págs.)",
        "data_publicacao": "2024-08-16",
        "resumo_exigencias": "Padrão técnico vigente da EDP SP e EDP ES para conexão de micro e minigeração distribuída em Média Tensão.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo EDP Brasil",
    },
    "b7d5f285d6": {
        "slugs": EDP_SLUGS,
        "dest_filename": "padrao_entrada__ES.DT.PDN.00248_V3_QDC_EDP.pdf",
        "categorias": ["padrao_entrada"],
        "target_seed_categories": ["padrao_entrada"],
        "titulo": "ES.DT.PDN.00248 / ES.DT.PDN.01.10.002 (V03) — Especificação Técnica Quadro de Distribuição Compacto (QDC — EDP)",
        "codigo_norma": "ES.DT.PDN.00248 (V03)",
        "revisao": "Versão 03 (21 págs.)",
        "data_publicacao": "2021-03-08",
        "resumo_exigencias": "Especificação técnica corporativa EDP para Quadro de Distribuição Compacto (QDC) aplicado em padrões de entrada e agrupamentos.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo EDP Brasil",
    },

    # =========================================================================
    # 11. GRUPO EQUATORIAL ENERGIA (7 distribuidoras) — 4 arquivos (2 existentes + 2 novos)
    # =========================================================================
    "0603693227": {
        "slugs": EQUATORIAL_SLUGS,
        "dest_filename": "norma_mmgd__NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Siste.pdf",
        "categorias": ["norma_mmgd"],
        "target_seed_categories": ["norma_mmgd"],
        "titulo": "NT.00020.EQTL (Rev. 07 — 2026) — Conexão de Micro e Minigeração Distribuída (Grupo Equatorial)",
        "codigo_norma": "NT.00020.EQTL",
        "revisao": "Revisão 07 (2026 · 94 págs.)",
        "data_publicacao": "2026",
        "resumo_exigencias": "Norma unificada de MMGD do Grupo Equatorial (PA, MA, PI, AL, GO, AP, CEEE-RS): proteções, diagramas, inversão de fluxo e vistoria.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Equatorial Energia",
    },
    "8f5ea6a185": {
        "slugs": EQUATORIAL_SLUGS,
        "dest_filename": "termos_vistoria__Nota-Tecnica-001_2025-NT.00020.EQTL-Conexao-de-Micro-e-Minigeracao-D.pdf",
        "categorias": ["termos_vistoria"],
        "titulo": "Nota Técnica 001/2025 — Informações Adicionais à NT.00020.EQTL (Grupo Equatorial)",
        "codigo_norma": "Nota Técnica 001/2025 · NT.00020",
        "revisao": "Rev. 00 (16/01/2025 · 5 págs.)",
        "data_publicacao": "2025-01-16",
        "resumo_exigencias": "Esclarecimentos operacionais e complementares publicados pelo Grupo Equatorial referentes à aplicação da NT.00020.EQTL.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Equatorial Energia",
    },
    "30106bcc10": {
        "slugs": EQUATORIAL_SLUGS,
        "dest_filename": "padrao_entrada__NT.00001.EQTL-09_Fornecimento_BT_2025.pdf",
        "categorias": ["padrao_entrada"],
        "target_seed_categories": ["padrao_entrada"],
        "titulo": "NT.00001.EQTL (Rev. 09 — 2025) — Fornecimento de Energia Elétrica em Baixa Tensão (Grupo Equatorial)",
        "codigo_norma": "NT.00001.EQTL",
        "revisao": "Revisão 09 (2025 · 104 págs.)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Norma unificada de padrão de entrada em Baixa Tensão do Grupo Equatorial (caixas, ramais, proteção geral, DPS e aterramento).",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Equatorial Energia",
    },
    "6b00802f85": {
        "slugs": EQUATORIAL_SLUGS,
        "dest_filename": "padrao_entrada__NT.00002.EQTL-10_Fornecimento_MT_2025.pdf",
        "categorias": ["padrao_entrada"],
        "titulo": "NT.00002.EQTL (Rev. 10 — 2025) — Fornecimento de Energia Elétrica em Média Tensão (13,8 / 23,1 / 34,5 kV — Equatorial)",
        "codigo_norma": "NT.00002.EQTL",
        "revisao": "Revisão 10 (2025 · 234 págs.)",
        "data_publicacao": "2025",
        "resumo_exigencias": "Norma unificada de fornecimento em Média Tensão (subestações particulares, cabines e proteção) para todas as distribuidoras Equatorial.",
        "status_verificacao": "oficial_verificado",
        "grupo_label": "Grupo Equatorial Energia",
    },
}


def _existing_shas_in_dir(directory: Path) -> dict[str, Path]:
    out: dict[str, Path] = {}
    if not directory.is_dir():
        return out
    for p in directory.glob("*"):
        if p.is_file() and not p.name.startswith("."):
            sha = hashlib.sha256(p.read_bytes()).hexdigest()
            out[sha] = p
    return out


def run_import(inbox_dir: Path, *, clean_inbox: bool = False) -> dict[str, Any]:
    if not inbox_dir.is_dir():
        raise FileNotFoundError(f"Pasta inbox não encontrada: {inbox_dir}")

    # Carrega arquivos únicos do inbox por SHA-256
    files_by_sha: dict[str, dict[str, Any]] = {}
    for p in sorted(inbox_dir.glob("*")):
        if not p.is_file() or p.name.startswith("."):
            continue
        raw = p.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        val = bnp.validate_binary_payload(raw, filename_hint=p.name)
        if not val["valid"]:
            raise ValueError(f"Arquivo inválido no inbox: {p.name} -> {val}")
        orig_name = p.name.split("__", 1)[1] if "__" in p.name else p.name
        if sha not in files_by_sha:
            files_by_sha[sha] = {
                "path": p,
                "sha256": sha,
                "sha10": sha[:10],
                "size": len(raw),
                "orig_names": [orig_name],
                "validation": val,
            }
        else:
            files_by_sha[sha]["orig_names"].append(orig_name)

    # Verifica que 100% dos arquivos únicos possuem classificação curada
    unmapped = [
        (info["sha10"], info["orig_names"][0])
        for info in files_by_sha.values()
        if info["sha10"] not in CURATED_CATALOG_BY_SHA10
    ]
    if unmapped:
        raise RuntimeError(f"Arquivos sem mapeamento curado ({len(unmapped)}): {unmapped}")

    # Carrega metadados curados existentes (preservando idempotência)
    curated_meta: dict[str, dict[str, Any]] = {}
    if CURATED_META_PATH.is_file():
        try:
            curated_meta = json.loads(CURATED_META_PATH.read_text(encoding="utf-8"))
        except Exception:
            curated_meta = {}

    copied_new = 0
    reused_existing = 0
    report_rows: list[dict[str, Any]] = []

    for sha, info in sorted(files_by_sha.items(), key=lambda kv: (CURATED_CATALOG_BY_SHA10[kv[1]["sha10"]]["grupo_label"], kv[1]["orig_names"][0].lower())):
        spec = CURATED_CATALOG_BY_SHA10[info["sha10"]]
        dest_paths_for_file: list[str] = []
        status_note = ""

        for slug in spec["slugs"]:
            target_dir = STORAGE_ROOT / slug
            target_dir.mkdir(parents=True, exist_ok=True)
            existing_shas = _existing_shas_in_dir(target_dir)

            if sha in existing_shas:
                final_path = existing_shas[sha]
                reused_existing += 1
                status_note = "Ja existente no cofre (SHA-256 identico)"
            else:
                final_path = target_dir / spec["dest_filename"]
                shutil.copy2(info["path"], final_path)
                copied_new += 1
                status_note = "Novo arquivo armazenado na Biblioteca"

            rel = final_path.relative_to(REPO_ROOT).as_posix()
            dest_paths_for_file.append(rel)

            curated_meta[rel] = {
                "categorias": spec["categorias"],
                "titulo": spec["titulo"],
                "codigo_norma": spec.get("codigo_norma", ""),
                "revisao": spec.get("revisao", ""),
                "data_publicacao": spec.get("data_publicacao", ""),
                "resumo_exigencias": spec.get("resumo_exigencias", ""),
                "url_oficial": spec.get("url_oficial"),
                "status_verificacao": spec.get("status_verificacao", "oficial_verificado"),
                "target_doc_ids": spec.get("target_doc_ids", []),
                "target_seed_categories": spec.get("target_seed_categories", []),
                "origem_label": "Importado do Google Drive (AutoSolar IA) e validado no cofre",
                "arquivo_original_drive": info["orig_names"][0],
                "sha256": sha,
            }

        report_rows.append(
            {
                "orig_names": info["orig_names"],
                "grupo": spec["grupo_label"],
                "slugs": spec["slugs"],
                "categorias": spec["categorias"],
                "titulo": spec["titulo"],
                "codigo_norma": spec.get("codigo_norma", ""),
                "revisao": spec.get("revisao", ""),
                "ext": info["validation"]["ext"],
                "pages": info["validation"]["qtd_paginas"],
                "size_kb": round(info["size"] / 1024, 1),
                "sha10": info["sha10"],
                "status_import": status_note,
                "dest_sample": dest_paths_for_file[0],
                "dest_count": len(dest_paths_for_file),
            }
        )

    CURATED_META_PATH.write_text(
        json.dumps(curated_meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Remove inbox temporário se solicitado (evita lixo dentro de storage/normas_brutas/)
    if clean_inbox and inbox_dir.name == "_gdrive_inbox":
        shutil.rmtree(inbox_dir, ignore_errors=True)

    # Executa reescaneamento + publicação completa no cofre privado e no banco
    resumo_scan = bnp.run(apenas_escanear=True, publicar_biblioteca=True)

    # Regenera docs/auditoria_normas_concessionarias.md com números atualizados
    init_db()
    db = SessionLocal()
    try:
        ensure_normas_concessionarias_seeded(db)
        AUDITORIA_NORMAS_MD_PATH.write_text(generate_auditoria_markdown(db), encoding="utf-8")
    finally:
        db.close()

    # Gera relatório auditável da importação do Drive
    _write_inventory_markdown(report_rows, resumo_scan, copied_new, reused_existing)

    return {
        "arquivos_unicos_drive_processados": len(report_rows),
        "copias_novas_gravadas_por_distribuidora": copied_new,
        "arquivos_reaproveitados_sha256_identico": reused_existing,
        "resumo_manifesto_e_biblioteca": resumo_scan,
    }


def _write_inventory_markdown(
    rows: list[dict[str, Any]],
    resumo_scan: dict[str, Any],
    copied_new: int,
    reused_existing: int,
) -> None:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    by_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_group[r["grupo"]].append(r)

    pub = resumo_scan.get("publicacao_biblioteca", {})
    lines = [
        "# Inventário Completo de Importação — Google Drive `AutoSolar IA (1)` → Biblioteca Técnica",
        "",
        f"**Data da Importação:** `{now_str}`  ",
        "**Pasta de Origem:** Google Drive `AutoSolar IA (1)` (`1EQtNWVvpR1FP1lOZmHTJrX_oYjbYHeXY`)  ",
        "**Integridade:** 100% dos arquivos validados por assinatura binária real (`%PDF-`, ZIP/OOXML, OLE2 `.doc/.xls`, DWG `AC1032`), PyMuPDF e hash `SHA-256`.",
        "",
        "---",
        "",
        "## 1. Resumo Consolidado",
        "",
        "| Métrica | Quantidade |",
        "| --- | ---: |",
        f"| Arquivos únicos validados do Google Drive (SHA-256) | **{len(rows)}** |",
        f"| Novas alocações gravadas em pastas de concessionárias / nacional | **{copied_new}** |",
        f"| Arquivos já presentes no cofre (reaproveitados sem duplicar) | **{reused_existing}** |",
        f"| Concessionárias com pelo menos 1 PDF válido no disco (de 66) | **{resumo_scan.get('concessionarias_com_pelo_menos_1_pdf_valido', 0)}** |",
        f"| Total de arquivos válidos no manifesto das 66 concessionárias | **{resumo_scan.get('total_arquivos_validos_no_disco', 0)}** |",
        f"| Arquivos únicos (SHA-256) nas 66 concessionárias | **{resumo_scan.get('arquivos_unicos_sha256', 0)}** |",
        f"| Arquivos publicados no cofre privado da Biblioteca (incl. Base Nacional) | **{pub.get('arquivos_gravados_no_cofre', 0)}** |",
        f"| Cards na Biblioteca com arquivo local disponível para visualização/download | **{pub.get('total_cards_com_arquivo_local', 0)}** |",
        "",
        "---",
        "",
        "## 2. Classificação Arquivo por Arquivo (88 Arquivos Únicos)",
        "",
    ]

    for grp in sorted(by_group.keys()):
        grows = by_group[grp]
        lines.append(f"### {grp} ({len(grows)} arquivos únicos)")
        lines.append("")
        lines.append("| Arquivo Original (Drive) | Código / Revisão | Categoria | Págs. | Destino na Biblioteca | SHA-256 |")
        lines.append("| --- | --- | --- | ---: | --- | --- |")
        for r in sorted(grows, key=lambda x: x["orig_names"][0].lower()):
            orig = " / ".join(r["orig_names"]).replace("|", "/")
            code_rev = f"`{r['codigo_norma']}`" + (f" ({r['revisao']})" if r["revisao"] else "")
            cats = ", ".join(r["categorias"])
            pg = str(r["pages"]) if r["pages"] else r["ext"].lstrip(".").upper()
            dest = (
                f"Base Nacional (`nacional`)"
                if r["slugs"] == ["nacional"]
                else (
                    f"`{r['slugs'][0]}`"
                    if len(r["slugs"]) == 1
                    else f"{len(r['slugs'])} distribuidoras (`{', '.join(r['slugs'][:3])}...`)"
                )
            )
            lines.append(f"| {orig} | {code_rev} | `{cats}` | {pg} | {dest} | `{r['sha10']}` |")
        lines.append("")

    INVENTORY_MD_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Classifica e importa os arquivos do Google Drive na Biblioteca.")
    parser.add_argument(
        "--inbox",
        type=Path,
        default=STORAGE_ROOT / "_gdrive_inbox",
        help="Diretório com os arquivos baixados do Google Drive.",
    )
    parser.add_argument(
        "--clean-inbox",
        action="store_true",
        help="Remove storage/normas_brutas/_gdrive_inbox após concluir a organização com sucesso.",
    )
    args = parser.parse_args()
    result = run_import(args.inbox, clean_inbox=args.clean_inbox)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
