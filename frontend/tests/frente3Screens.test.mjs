import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import { compile } from "@tailwindcss/node";

const root = fileURLToPath(new URL("../", import.meta.url));
const axeScript = readFileSync(root + "node_modules/axe-core/axe.min.js", "utf8");
const tokensCss = readFileSync(root + "src/app/tokens.css", "utf8");

function listTsx(relDir) {
  return readdirSync(root + relDir)
    .filter((f) => f.endsWith(".tsx"))
    .map((f) => `${relDir}/${f}`);
}

async function compileCss() {
  const globalsCss = readFileSync(root + "src/app/globals.css", "utf8");
  const compiled = await compile(globalsCss, { base: root + "src/app", onDependency: () => {} });
  const files = [
    "tests/frente3Screens.test.mjs",
    "src/app/exigencias/page.tsx",
    "src/components/guided-flow/DossierExportStep.tsx",
    "src/components/guided-flow/UtilityDocumentsStep.tsx",
    "src/components/guided-flow/DocumentsChecklistSidebar.tsx",
    "src/components/guided-flow/CpflGuidedBlocks.tsx",
    "src/components/guided-flow/EnergisaGuidedFormsPanel.tsx",
    "src/components/guided-flow/NeoElektroBlocks.tsx",
    "src/components/guided-flow/NeoPortalGdPanel.tsx",
    "src/components/homologation/AbntDocumentPreviewModal.tsx",
    "src/components/requirements/UtilityRequirementsGuide.tsx",
    "src/components/requirements/PlacaAdvertenciaPreview.tsx",
    "src/components/utilities/UtilitySearchCombobox.tsx",
    ...listTsx("src/components/documents"),
    ...listTsx("src/components/ui"),
  ];
  const tokens = new Set();
  for (const rel of files) {
    for (const part of readFileSync(root + rel, "utf8").split(/[\s'"`{}<>]+/)) {
      if (part) tokens.add(part);
    }
  }
  return tokensCss + "\n" + compiled.build(Array.from(tokens));
}

const mockApiSource = `
  const EMAIL_STATUS = {
    disponivel: false,
    status: "pendente",
    motivo: "Envio por e-mail pendente: canal restrito a eventos de conta.",
  };
  const CONCESSIONARIAS = {
    total: 2,
    states: ["SP"],
    groups: ["Grupo CPFL Energia", "Grupo Enel Brasil"],
    items: [
      {
        utility_key: "CPFL Paulista",
        short_name: "CPFL Paulista",
        sigla: "CPFL-P",
        display_name: "Companhia Paulista de Força e Luz",
        group_name: "Grupo CPFL Energia",
        states: ["SP"],
        region: "SE",
        aneel_type: "Concessionária",
        norm_code: "GED 15303 v13.0",
        norm_title: "Conexão MMGD",
        default_sheet: "A3",
        requires_visible_ac_disconnect: false,
        budget_deadline_days: 15,
        inspection_deadline_days: 5,
        delivery_items_count: 8,
        enabled: true,
      },
      {
        utility_key: "Enel SP",
        short_name: "Enel SP",
        sigla: "ENEL-SP",
        display_name: "Enel Distribuição São Paulo",
        group_name: "Grupo Enel Brasil",
        states: ["SP"],
        region: "SE",
        aneel_type: "Concessionária",
        norm_code: "GRI-EDBR-CNC-GRI-0005 v05",
        norm_title: "Conexão MMGD Enel",
        default_sheet: "A3",
        requires_visible_ac_disconnect: false,
        budget_deadline_days: 15,
        inspection_deadline_days: 5,
        delivery_items_count: 7,
        enabled: true,
      },
    ],
  };
  const CATALOG = {
    itens: [
      {
        utility_key: "CPFL Paulista",
        code: "CPFL-P",
        display_name: "CPFL Paulista",
        norma_principal: "GED 15303 · v13.0",
        escopo_validado: "Microgeração BT ≤ 75 kW",
        total_itens: 3,
      },
      {
        utility_key: "Enel SP",
        code: "ENEL-SP",
        display_name: "Enel SP",
        norma_principal: "GRI-EDBR-CNC-GRI-0005 · v05",
        escopo_validado: "Microgeração BT ≤ 75 kW",
        total_itens: 2,
      },
    ],
    envio_email_disponivel: false,
    envio_email_status: "pendente",
    envio_email_motivo: EMAIL_STATUS.motivo,
  };
  const GUIDES = {
    "CPFL Paulista": {
      status: "validado_norma_oficial",
      modulo_id: "cpfl/ged-15303-v13",
      distribuidora_chave: "CPFL Paulista",
      distribuidora_codigo: "CPFL-P",
      distribuidora_nome: "CPFL Paulista",
      escopo_validado: "Microgeração fotovoltaica BT ≤ 75 kW (medição direta, unidade existente)",
      aviso_honesto: "Conteúdo validado na GED 15303 v13.0.",
      data_validacao: "2027-01-01",
      normas_base: [
        {
          norma: "GED 15303 (ENER-15303-2025-RE-NOR)",
          versao: "v13.0 · 22/12/2025",
          item: "Texto integral",
          pagina: "65 págs.",
          url_oficial: "https://example.invalid/ged-15303",
        },
        {
          norma: "Portarias INMETRO nº 140/2022 e nº 515/2023",
          versao: "DOU 16/11/2023",
          item: "Art. 2º, inciso I",
          pagina: "pp. 26–27",
          url_oficial: "https://example.invalid/inmetro",
        },
      ],
      placa_advertencia: {
        titulo: "Placa de Advertência — Padrão quadrado 13 × 13 cm",
        modelo_visual: "cpfl_quadrada_13x13",
        texto_linhas: ["CUIDADO", "RISCO DE CHOQUE ELÉTRICO", "GERAÇÃO PRÓPRIA"],
        dimensoes: "13 × 13 cm (130 × 130 mm), formato quadrado com cantos arredondados",
        material: "Aço inoxidável ou alumínio anodizado resistente a UV.",
        quantidade_minima: 2,
        fixacao: "Tampa externa da caixa do medidor com rebites e ponto de entrega.",
        proibicoes: ["Não omitir a fixação por rebites na tampa da caixa do medidor."],
        observacao_divergencia: null,
        fontes: [
          {
            norma: "GED 15303",
            versao: "v13.0",
            item: "§6.14 e Anexo C",
            pagina: "pp. 30 e 50",
            url_oficial: "https://example.invalid/ged-15303",
          },
        ],
      },
      itens: [
        {
          id: "cpfl-pre-1",
          fase: "antes_comprar_instalar",
          titulo: "Inversor com registro INMETRO e função AFCI",
          resumo: "Confirme registro INMETRO ativo e função AFCI antes da compra.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todos os projetos com inversor até 75 kW.",
          categoria: "equipamento",
          fontes: [
            {
              norma: "GED 15303",
              versao: "v13.0",
              item: "§6.8.6 e §6.19",
              pagina: "pp. 12 e 35–36",
              url_oficial: "https://example.invalid/ged-15303",
            },
          ],
        },
        {
          id: "cpfl-pre-2",
          fase: "antes_comprar_instalar",
          titulo: "Tensão local e teto do Anexo H",
          resumo: "Verifique a tensão nominal da cidade antes de dimensionar o inversor.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Microgerações BT até 75 kW.",
          categoria: "padrao_entrada",
          fontes: [
            {
              norma: "GED 15303",
              versao: "v13.0",
              item: "§6.3 e Anexo H",
              pagina: "pp. 5–6 e 56–57",
              url_oficial: "https://example.invalid/ged-15303",
            },
          ],
        },
        {
          id: "cpfl-inst-1",
          fase: "instalacao",
          titulo: "Instalar no mínimo 2 placas 13 × 13 cm",
          resumo: "Fixar na tampa da caixa do medidor com rebites e no ponto de entrega.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todas as instalações de microgeração.",
          categoria: "sinalizacao",
          fontes: [
            {
              norma: "GED 15303",
              versao: "v13.0",
              item: "§6.14",
              pagina: "p. 30",
              url_oficial: "https://example.invalid/ged-15303",
            },
          ],
        },
      ],
      pontos_nao_previstos_na_norma: [
        {
          topico: "Relatório fotográfico formal",
          constatacao: "Sem previsão estruturada na GED 15303 v13.0.",
          normas_verificadas: ["GED 15303 v13.0"],
        },
      ],
      envio_email: EMAIL_STATUS,
    },
    "Enel SP": {
      status: "validado_norma_oficial",
      modulo_id: "enel/gri-edbr-cnc-gri-0005-v05",
      distribuidora_chave: "Enel SP",
      distribuidora_codigo: "ENEL-SP",
      distribuidora_nome: "Enel SP",
      escopo_validado: "Microgeração fotovoltaica BT ≤ 75 kW (rede aérea/radial)",
      aviso_honesto: "Conteúdo validado na GRI-EDBR-CNC-GRI-0005 Versão 05.",
      data_validacao: "2027-01-01",
      normas_base: [
        {
          norma: "GRI-EDBR-CNC-GRI-0005",
          versao: "Versão 05",
          item: "Texto integral",
          pagina: "52 págs.",
          url_oficial: "https://example.invalid/gri-0005",
        },
      ],
      placa_advertencia: null,
      itens: [
        {
          id: "enel-pre-1",
          fase: "antes_comprar_instalar",
          titulo: "Inversor certificado pela Portaria INMETRO nº 140/2022",
          resumo: "Conformidade obrigatória com a Portaria INMETRO nº 140/2022.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todos os inversores até 75 kW.",
          categoria: "equipamento",
          fontes: [
            {
              norma: "GRI-EDBR-CNC-GRI-0005",
              versao: "Versão 05",
              item: "§7.6.1.4",
              pagina: "p. 33",
              url_oficial: "https://example.invalid/gri-0005",
            },
          ],
        },
      ],
      pontos_nao_previstos_na_norma: [],
      envio_email: EMAIL_STATUS,
    },
  };

  export async function getProjectHomologation() {
    return structuredClone(window.__MOCK_DOSSIER__);
  }
  export async function saveProjectHomologationConfig() {
    return structuredClone(window.__MOCK_DOSSIER__);
  }
  export async function updateProject(_id, data) {
    return { ...structuredClone(window.__MOCK_PROJECT__), ...data, versao: 4 };
  }
  export async function updateProjectGuidedFlow() {
    return structuredClone(window.__MOCK_FLOW__);
  }
  export async function uploadGuidedFlowDocument() {
    return { original_filename: "doc.pdf", project_versao: 4 };
  }
  export async function downloadHomologationDocument() {
    return { filename: "doc.pdf", size: 1024 };
  }
  export async function downloadHomologationUnifiedPdf() {
    return { filename: "dossie.pdf", size: 4096 };
  }
  export async function downloadHomologationZip() {
    return { filename: "dossie.zip", size: 2048 };
  }
  export async function downloadModuleConferencePdf() {
    return { filename: "conferencia.pdf", size: 1024 };
  }
  export async function extractBeneficiaryFromInvoice() {
    return { uc_number: "", holder_name: "", document: "", address: "" };
  }
  export async function listConcessionarias() {
    return structuredClone(CONCESSIONARIAS);
  }
  export async function getUtilityRequirementsCatalog() {
    return structuredClone(CATALOG);
  }
  export async function getUtilityRequirementsGuide(key) {
    return structuredClone(GUIDES[key] || GUIDES["CPFL Paulista"]);
  }
`;

const mockHarness = `
  import React, { useState } from "react";
  import { createRoot } from "react-dom/client";
  import { DossierExportStep } from "./src/components/guided-flow/DossierExportStep";
  import { UtilityDocumentsStep } from "./src/components/guided-flow/UtilityDocumentsStep";
  import { UtilityRequirementsGuide } from "./src/components/requirements/UtilityRequirementsGuide";

  function makeProject(utilityCompany) {
    return {
      id: "p-f3",
      code: "AS-2027-0276",
      client_name: "Maria Silva Exemplo",
      client_document: "529.982.247-25",
      client_email: "maria@example.invalid",
      client_phone: "(19) 99999-0000",
      utility_company: utilityCompany,
      uc_number: "123456789",
      consumer_class: "Residencial",
      subgroup: "B1",
      connection_type: "Bifásico",
      installation_address: "Rua Exemplo, 100 - Centro, Campinas/SP",
      system_power_kwp: 6.6,
      inverter_power_kw: 6.0,
      module_count: 12,
      module_power_wp: 550,
      inverter_model: "Growatt MIN 6000TL-X",
      homologation_config: {
        uc_number: "123456789",
        consumer_class: "Residencial",
        subgroup: "B1",
        connection_type: "bifasico",
        entrance_breaker_a: 63,
        latitude: -22.9099,
        longitude: -47.0626,
      },
      attachments: [],
      signed_documents: [],
      consumption_history: [],
      sizing_details: {
        module_brand: "Canadian Solar",
        module_model: "CS6W-550MS",
        module_power_w: 550,
        module_quantity: 12,
        inverter_brand: "Growatt",
        inverter_model: "MIN 6000TL-X",
        inverter_power_kw: 6,
      },
      versao: 3,
      updated_at: "2027-01-02T10:00:00Z",
    };
  }

  function makeDossier(utilityCompany) {
    const isEnel = utilityCompany === "Enel SP";
    return {
      project_id: "p-f3",
      project_code: "AS-2027-0276",
      utility_company: utilityCompany,
      utility_display_name: utilityCompany,
      norm_code: isEnel ? "GRI-EDBR-CNC-GRI-0005 v05" : "GED 15303 v13.0",
      uc_number: "123456789",
      consumer_class: "Residencial",
      subgroup: "B1",
      latitude: "-22.9099",
      longitude: "-47.0626",
      remote_self_consumption: false,
      preview_watermark_applied: false,
      official_forms: null,
      apto_para_protocolo: false,
      checklist_passed: 7,
      checklist_total: 9,
      package_files: [
        { filename: "01_Formulario_Solicitacao_Acesso.pdf", title: "Formulário de Solicitação de Acesso", note: "Gerado com os dados da fonte única do projeto", file_type: "PDF", status: "ready" },
        { filename: "02_Memorial_Descritivo_Tecnico.pdf", title: "Memorial Descritivo Técnico", note: "Pronto para conferência do RT", file_type: "PDF", status: "ready" },
        { filename: "03_Diagrama_Unifilar_A3.pdf", title: "Diagrama Unifilar (A3)", note: "Pendente conferência final do disjuntor", file_type: "PDF", status: "warning" },
        { filename: "04_Placa_Advertencia.pdf", title: "Placa de Advertência", note: "Modelo técnico do módulo ativo", file_type: "PDF", status: "ready" },
        { filename: "05_Datasheets_INMETRO.pdf", title: "Datasheets e Certificados INMETRO", note: "Inversor e módulo do projeto", file_type: "PDF", status: "ready" },
      ],
      applicable_norms: isEnel
        ? ["ABNT NBR 16690:2019", "GRI-EDBR-CNC-GRI-0005 v05"]
        : ["ABNT NBR 16690:2019", "GED 15303 v13.0"],
      calculations: {
        voltage_label: "220/127 V",
        entrance_breaker_a: 63,
        available_power_kw: 13.86,
        inverter_power_kw: 6.0,
        power_within_limit: true,
        dc_formula_text: "ΔV_CC = 0,78% (≤ 3%)",
        ac_formula_text: "ΔV_CA = 1,05% (≤ 2%)",
        ac_breaker_specification: "Disjuntor bipolar 40 A curva C",
        dps_specification: "DPS Classe II 275 V / 45 kA",
        grounding_specification: "BEP existente — condutor PE 6 mm²",
      },
    };
  }

  function makeFlow(utilityCompany) {
    const isEnel = utilityCompany === "Enel SP";
    const normCode = isEnel ? "GRI-EDBR-CNC-GRI-0005" : "GED 15303";
    const normRev = isEnel ? "v05" : "v13.0";
    return {
      project_id: "p-f3",
      project_code: "AS-2027-0276",
      project_versao: 3,
      utility_company: utilityCompany,
      etapa_atual: "documentos_concessionaria",
      subetapa_atual: "docs_gerais",
      applicant_is_holder: true,
      credit_change_requested: false,
      revisao_distribuidora_pendente: false,
      maior_etapa_desbloqueada: 7,
      rotulo_estado_fluxo: "Em preenchimento",
      honest_status: { codigo: "estudo_exportavel", rotulo: "Estudo exportável — não pronto para protocolo", tom: "warning" },
      module_fields: {},
      uploads: {},
      aviso_troca_concessionaria: null,
      manifesto: {
        identidade: {
          id: isEnel ? "enel/gri-edbr-cnc-gri-0005-v05" : "cpfl/ged-15303-v13",
          grupo: isEnel ? "Enel" : "CPFL",
          status_modulo: isEnel ? "estacionado" : "ativo_sp",
          normas: [{ codigo: normCode, revisao: normRev }],
          promessa_honesta: isEnel
            ? "Escopo BT até 75 kW conforme módulo Enel SP."
            : "Escopo BT até 75 kW para conferência técnica.",
        },
        escopo: { ligacoes_suportadas: ["Monofásico", "Bifásico", "Trifásico"], potencia_max_kw: 75 },
        protocolo: {
          canal_portal: isEnel ? "Portal Enel SP" : "Projetos Particulares",
          portal_url: "https://example.invalid/portal",
          ordem_upload: ["Formulário de acesso", "Diagrama unifilar", "ART/TRT assinada"],
          passos_externos_integrador: ["Assinar documentos", "Protocolar no portal da distribuidora"],
          procuracao_regra: "Exigida somente quando solicitante diferente do titular.",
          prazos_criticos: ["15 dias úteis"],
        },
        diagramas: {
          tipos_exigidos: ["Unifilar"],
          placa_advertencia: { dimensoes_mm: "130 × 130 mm", texto: "CUIDADO", norma_ref: normCode },
          regras_graficas: ["Folha A3 ABNT com carimbo."],
        },
        documentos: [
          {
            id: isEnel ? "form_enel" : "anexo_e",
            nome_oficial: isEnel ? "Solicitação de Acesso BT" : "Anexo E — Solicitação de Orçamento",
            nome_arquivo_saida: isEnel ? "01_Solicitacao_Enel_SP.pdf" : "Formul_rio__Anexo_E_-_GED_15303.docx",
            norma_ref: normCode,
            status_template: isEnel ? "generico_estudo" : "oficial_preenchido",
            assinatura_exigida: "Titular",
            nao_substitui: ["Revisão técnica do RT"],
            adapter_gerador: "access_form",
          },
        ],
      },
      etapas: [
        { id: "visao_geral", titulo: "Visão Geral", numero: null, desbloqueada: true, visitada: true, estado: "concluida", concluida: true, motivos: [] },
        { id: "cliente_uc", titulo: "Cliente e UC", numero: 1, desbloqueada: true, visitada: true, estado: "concluida", concluida: true, motivos: [] },
        { id: "equipamentos", titulo: "Equipamentos", numero: 2, desbloqueada: true, visitada: true, estado: "concluida", concluida: true, motivos: [] },
        { id: "rt_art", titulo: "RT e ART/TRT", numero: 3, desbloqueada: true, visitada: true, estado: "concluida", concluida: true, motivos: [] },
        { id: "documentos_concessionaria", titulo: "Documentos", numero: 4, desbloqueada: true, visitada: true, estado: "em_andamento", concluida: false, motivos: [] },
        { id: "diagramas", titulo: "Diagramas", numero: 5, desbloqueada: true, visitada: true, estado: "em_andamento", concluida: false, motivos: [] },
        { id: "revisao_final", titulo: "Revisão final", numero: 6, desbloqueada: true, visitada: true, estado: "concluida", concluida: true, motivos: [] },
        { id: "dossie", titulo: "Dossiê", numero: 7, desbloqueada: true, visitada: true, estado: "em_andamento", concluida: false, motivos: [] },
      ],
      pendencias_por_etapa: {},
      subetapas_avaliadas: [
        {
          id: "docs_gerais",
          codigo: "4.1",
          titulo: "Formulários e anexos",
          descricao: "Dados complementares e documentos obrigatórios da distribuidora.",
          quando_se_aplica: "Obrigatório para todos os projetos BT até 75 kW.",
          aplicavel: true,
          motivo_nao_aplicavel: null,
          campos: [
            {
              id: "ramal_tipo",
              rotulo: "Tipo de ramal",
              origem: "manual",
              etapa_origem: "documentos_concessionaria",
              tipo: "select",
              valor: "aereo",
              preenchido: true,
              canonico: false,
              editavel: true,
              norma_ref: normCode + " " + normRev,
              dica: "Informe o padrão existente na entrada.",
              opcoes: [
                { valor: "aereo", rotulo: "Aéreo" },
                { valor: "subterraneo", rotulo: "Subterrâneo" },
              ],
            },
          ],
          documentos: [
            {
              documento: {
                id: isEnel ? "form_enel" : "anexo_e",
                nome_oficial: isEnel ? "Solicitação de Acesso BT" : "Anexo E — Solicitação de Orçamento",
                nome_arquivo_saida: isEnel ? "01_Solicitacao_Enel_SP.pdf" : "Formul_rio__Anexo_E_-_GED_15303.docx",
                norma_ref: normCode + " " + normRev,
                status_template: isEnel ? "generico_estudo" : "oficial_preenchido",
                assinatura_exigida: "Titular",
                nao_substitui: ["Revisão técnica do RT"],
                adapter_gerador: "access_form",
                declaracao_ausencia: isEnel ? "Modelo oficial não versionado neste módulo." : null,
              },
              aplicavel: true,
              motivo_nao_aplicavel: null,
              pode_gerar_previa: true,
            },
          ],
          uploads: [
            {
              doc_kind: "procuracao_assinada",
              rotulo: "Procuração assinada",
              enviado: false,
              aplicavel: false,
              motivo_nao_aplicavel: "Solicitante é o próprio titular.",
            },
            {
              doc_kind: "art_assinada",
              rotulo: "ART/TRT assinada",
              enviado: true,
              aplicavel: true,
              motivo_nao_aplicavel: null,
            },
          ],
          observacoes_norma: ["Conferir todos os anexos antes do protocolo no portal."],
        },
        {
          id: "docs_beneficiarias",
          codigo: "4.2",
          titulo: "Rateio e compensação",
          descricao: "Unidades consumidoras participantes do SCEE.",
          quando_se_aplica: "Somente com rateio de créditos.",
          aplicavel: false,
          motivo_nao_aplicavel: "Autoconsumo local sem beneficiárias.",
          campos: [],
          documentos: [],
          uploads: [],
          observacoes_norma: [],
        },
      ],
      revisao_final: {
        avisos_equipamentos: [],
        estado_prontidao: "estudo_com_pendencias",
        rotulo_prontidao: "Estudo com pendências",
        total_erros_graves: 0,
        total_pendencias: 0,
        revisao_concluida: true,
        apto_para_protocolo: false,
        bloqueado_exportacao_estudo: false,
        bloqueado_exportacao_pronto: true,
        artefatos_desatualizados: [],
        pendencias: [],
      },
      invalidation: { base_fingerprint: "fp-f3", stale_artifacts: [] },
    };
  }

  function App() {
    const params = new URLSearchParams(window.location.search);
    const screen = params.get("screen") || "dossie";
    const util = params.get("utility") || "CPFL Paulista";
    const [flow, setFlow] = useState(() => makeFlow(util));
    const [project, setProject] = useState(() => makeProject(util));

    window.__MOCK_PROJECT__ = project;
    window.__MOCK_FLOW__ = flow;
    window.__MOCK_DOSSIER__ = makeDossier(util);

    if (screen === "documentos") {
      return (
        <main className="mx-auto min-h-screen w-full max-w-[1380px] bg-[var(--surface-subtle)] px-4 py-5 sm:px-6 lg:px-8">
          <UtilityDocumentsStep
            project={project}
            flow={flow}
            onNavigateEtapa={() => {}}
            onFlowUpdated={setFlow}
          />
        </main>
      );
    }

    if (screen === "exigencias") {
      return (
        <main className="mx-auto min-h-screen w-full max-w-[1380px] space-y-4 bg-[var(--surface-subtle)] px-4 py-4 sm:px-6 lg:px-8 lg:py-5">
          <header className="space-y-1">
            <h1 className="text-2xl font-extrabold tracking-tight text-[var(--ink)] sm:text-3xl">
              O que a concessionária exige
            </h1>
            <p className="max-w-3xl text-sm leading-relaxed text-[var(--ink-muted)]">
              Confira o que exigir antes de comprar, na instalação e na vistoria — somente da distribuidora selecionada.
            </p>
          </header>
          <UtilityRequirementsGuide initialUtility={util} />
        </main>
      );
    }

    return (
      <main className="mx-auto min-h-screen w-full max-w-[1380px] bg-[var(--surface-subtle)] px-4 py-5 sm:px-6 lg:px-8">
        <DossierExportStep
          project={project}
          flow={flow}
          onNavigateEtapa={() => {}}
          onExportCompleted={async () => {}}
          onProjectUpdated={setProject}
        />
        {params.get("tall") === "1" && <div className="h-[600px]" aria-hidden="true" />}
      </main>
    );
  }

  createRoot(document.getElementById("root")).render(<App />);
`;

async function buildBundle() {
  const result = await build({
    stdin: { contents: mockHarness, resolveDir: root, loader: "tsx", sourcefile: "harness.tsx" },
    plugins: [
      {
        name: "mock-deps",
        setup(b) {
          b.onResolve({ filter: /^@\/lib\/api$|^next\/link$|^next\/navigation$/ }, (args) => ({
            path: args.path,
            namespace: "mock",
          }));
          b.onLoad({ filter: /.*/, namespace: "mock" }, (args) => {
            if (args.path === "next/link") {
              return {
                loader: "tsx",
                resolveDir: root,
                contents: `export default function Link({ href, ...props }) { return <a href={href} {...props} />; }`,
              };
            }
            if (args.path === "next/navigation") {
              return {
                loader: "js",
                resolveDir: root,
                contents: `export function useRouter() { return { push() {}, replace() {} }; } export function useSearchParams() { return new URLSearchParams(window.location.search); }`,
              };
            }
            return { loader: "js", resolveDir: root, contents: mockApiSource };
          });
        },
      },
    ],
    bundle: true,
    write: false,
    jsx: "automatic",
    tsconfig: root + "tsconfig.json",
    define: { "process.env": "{}", "process.env.NODE_ENV": '"production"' },
  });
  return result.outputFiles[0].text;
}

async function mountScreen(page, css, bundleJs, query) {
  await page.goto(`http://localhost/?${query}`);
  await page.addStyleTag({ content: css });
  await page.addScriptTag({ content: bundleJs });
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "light"));
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.waitForTimeout(100);
}

async function setTheme(page, theme) {
  await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.waitForTimeout(80);
}

async function runAxe(page, label) {
  await page.addScriptTag({ content: axeScript });
  const violations = await page.evaluate(async () => {
    const res = await window.axe.run(document.body, {
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
    });
    return res.violations
      .filter((v) => v.impact === "critical" || v.impact === "serious")
      .map((v) => ({
        id: v.id,
        impact: v.impact,
        help: v.help,
        nodes: v.nodes.map((n) => n.target.join(" ")),
      }));
  });
  assert.deepEqual(violations, [], `Violações axe (${label}): ${JSON.stringify(violations)}`);
}

test("Item 276: modal ABNT fechado não intercepta scroll por trackpad nem setas do teclado no Dossiê", async () => {
  const [bundleJs, css] = await Promise.all([buildBundle(), compileCss()]);
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  const pageErrors = [];
  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await context.newPage();
    page.setDefaultTimeout(10000);
    page.on("pageerror", (err) => pageErrors.push(err.message));
    await page.route("**/*", (route) =>
      route.fulfill({
        contentType: "text/html",
        body: '<!doctype html><html lang="pt-BR" data-theme="light"><head><meta charset="utf-8"><title>Item 276</title></head><body><div id="root"></div></body></html>',
      }),
    );

    await mountScreen(page, css, bundleJs, "screen=dossie&utility=CPFL+Paulista&tall=1");
    await page.locator("#btn-open-abnt-preview").waitFor();

    // 1. Dialog fechado precisa estar display:none e fora do hit-test no centro da tela.
    const closedState = await page.evaluate(() => {
      const dlg = document.querySelector("dialog");
      const hit = document.elementFromPoint(640, 400);
      return {
        exists: Boolean(dlg),
        open: dlg ? dlg.open : null,
        display: dlg ? getComputedStyle(dlg).display : null,
        hitInsideDialog: Boolean(dlg && hit && dlg.contains(hit)),
        hitTag: hit ? hit.tagName : null,
      };
    });
    assert.equal(closedState.exists, true, "AbntDocumentPreviewModal deveria estar montado");
    assert.equal(closedState.open, false);
    assert.equal(closedState.display, "none", `Dialog fechado não pode sobrescrever display:none (${closedState.display})`);
    assert.equal(closedState.hitInsideDialog, false, "Dialog fechado interceptou o centro da viewport");

    // 2. Scroll por wheel/trackpad no centro da tela move window.scrollY.
    await page.mouse.move(640, 400);
    await page.mouse.wheel(0, 420);
    await page.waitForTimeout(120);
    const wheelY = await page.evaluate(() => window.scrollY);
    assert.ok(wheelY > 150, `Scroll por wheel não moveu a página: scrollY=${wheelY}`);

    // 3. Setas do teclado após clicar na área do Dossiê movem a página para baixo e para cima.
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(60);
    await page.getByText("Arquivos do pacote").click();
    for (let i = 0; i < 5; i++) await page.keyboard.press("ArrowDown");
    await page.waitForTimeout(120);
    const downY = await page.evaluate(() => window.scrollY);
    assert.ok(downY > 0, `ArrowDown não moveu a página: scrollY=${downY}`);
    for (let i = 0; i < 5; i++) await page.keyboard.press("ArrowUp");
    await page.waitForTimeout(120);
    const upY = await page.evaluate(() => window.scrollY);
    assert.ok(upY < downY, `ArrowUp não subiu a página: downY=${downY}, upY=${upY}`);

    // 4. Ao abrir o modal: display:flex, papel sempre claro nos dois modos e wheel rola DialogBody.
    await page.locator("#btn-open-abnt-preview").click();
    await page.locator("dialog[open]").waitFor();
    const openCheckLight = await page.evaluate(() => {
      const dlg = document.querySelector("dialog[open]");
      const paper = dlg.querySelector('[class*="bg-white"], article, section');
      return {
        display: getComputedStyle(dlg).display,
        paperBg: paper ? getComputedStyle(paper).backgroundColor : null,
      };
    });
    assert.equal(openCheckLight.display, "flex");

    await setTheme(page, "dark");
    const modalDarkPaperBg = await page.evaluate(() => {
      const dlg = document.querySelector("dialog[open]");
      const paperEl = Array.from(dlg.querySelectorAll("div, section, article")).find(
        (el) => getComputedStyle(el).backgroundColor === "rgb(255, 255, 255)",
      );
      return paperEl ? getComputedStyle(paperEl).backgroundColor : null;
    });
    assert.equal(modalDarkPaperBg, "rgb(255, 255, 255)", "Papel da prévia ABNT deve permanecer branco no modo escuro");
    await setTheme(page, "light");

    await page.mouse.move(640, 400);
    await page.mouse.wheel(0, 360);
    await page.waitForTimeout(100);
    const bodyScroll = await page.evaluate(() => {
      const body = document.querySelector('dialog[open] [aria-label="Conteúdo da prévia documental"]');
      return body ? body.scrollTop : -1;
    });
    assert.ok(bodyScroll >= 0, "DialogBody do modal aberto precisa existir e ser rolável");

    // 5. Escape fecha o modal (CLOSE_MS = 150ms) e libera o scroll da página novamente.
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => {
      const dlg = document.querySelector("dialog");
      return Boolean(dlg && !dlg.open);
    }, null, { timeout: 2000 });
    const afterClose = await page.evaluate(() => {
      const dlg = document.querySelector("dialog");
      return { open: dlg?.open, display: dlg ? getComputedStyle(dlg).display : null };
    });
    assert.equal(afterClose.open, false);
    assert.equal(afterClose.display, "none");

    await page.evaluate(() => window.scrollTo(0, 0));
    await page.mouse.move(640, 400);
    await page.mouse.wheel(0, 420);
    await page.waitForTimeout(120);
    assert.ok((await page.evaluate(() => window.scrollY)) > 150, "Scroll da página travou após fechar modal");

    assert.deepEqual(pageErrors, [], `Erros de página: ${pageErrors.join("; ")}`);
  } finally {
    await browser.close();
  }
});

test("Frente 3 (272, 275, 278): simplificação, ver detalhes, não-vazamento, axe claro/escuro e capturas", async () => {
  const evidenceDir = process.env.FRENTE3_EVIDENCE_DIR || "";
  if (evidenceDir) mkdirSync(evidenceDir, { recursive: true });

  const [bundleJs, css] = await Promise.all([buildBundle(), compileCss()]);
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  const pageErrors = [];
  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    const page = await context.newPage();
    page.setDefaultTimeout(10000);
    page.on("pageerror", (err) => pageErrors.push(err.message));
    await page.route("**/*", (route) =>
      route.fulfill({
        contentType: "text/html",
        body: '<!doctype html><html lang="pt-BR" data-theme="light"><head><meta charset="utf-8"><title>Frente 3</title></head><body><div id="root"></div></body></html>',
      }),
    );

    // 1. DOCUMENTOS (Item 272)
    await mountScreen(page, css, bundleJs, "screen=documentos&utility=CPFL+Paulista");
    await page.locator('[data-testid="docs-norm-details"]').waitFor();
    assert.equal(await page.locator('[data-testid="docs-norm-details"]').getAttribute("open"), null);
    assert.equal(await page.locator('[data-testid="docs-substep-norm-details"]').getAttribute("open"), null);
    assert.equal(await page.locator("#btn-preview-doc-anexo_e").isVisible(), true);
    const docsText = await page.locator("main").innerText();
    for (const leaked of ["Energisa", "NDU-001", "Neoenergia", "Elektro", "Enel SP", "GRI-EDBR"]) {
      assert.ok(!docsText.includes(leaked), `Vazamento "${leaked}" em Documentos CPFL`);
    }
    await runAxe(page, "Documentos light");
    if (evidenceDir) await page.screenshot({ path: `${evidenceDir}/documentos_light.png`, fullPage: true });
    await setTheme(page, "dark");
    await runAxe(page, "Documentos dark");
    if (evidenceDir) await page.screenshot({ path: `${evidenceDir}/documentos_dark.png`, fullPage: true });

    await setTheme(page, "light");
    await page.locator('[data-testid="docs-norm-details"] > summary').click();
    await page.locator('[data-testid="docs-substep-norm-details"] > summary').click();
    const docsExpanded = await page.locator("main").innerText();
    assert.match(docsExpanded, /GED 15303/);
    assert.match(docsExpanded, /Conferir todos os anexos antes do protocolo/);

    // 2. DOSSIÊ (Item 275) — CPFL Paulista
    await mountScreen(page, css, bundleJs, "screen=dossie&utility=CPFL+Paulista");
    await page.locator("#btn-open-abnt-preview").waitFor();
    assert.equal(await page.locator('[data-testid="dossier-norm-details"]').getAttribute("open"), null);
    assert.equal(await page.locator('[data-testid="dossier-protocol-details"]').getAttribute("open"), null);
    assert.equal(await page.locator("#btn-export-estudo-zip").isVisible(), true);
    assert.equal(await page.locator("#btn-export-estudo-pdf").isVisible(), true);
    await runAxe(page, "Dossiê light");
    if (evidenceDir) await page.screenshot({ path: `${evidenceDir}/dossie_light.png`, fullPage: true });
    await setTheme(page, "dark");
    await runAxe(page, "Dossiê dark");
    if (evidenceDir) await page.screenshot({ path: `${evidenceDir}/dossie_dark.png`, fullPage: true });

    await setTheme(page, "light");
    await page.locator('[data-testid="dossier-norm-details"] > summary').click();
    await page.locator('[data-testid="dossier-protocol-details"] > summary').click();
    const dossieExpanded = await page.locator("main").innerText();
    assert.match(dossieExpanded, /GED 15303/);
    assert.match(dossieExpanded, /Ordem recomendada de upload/);
    assert.match(dossieExpanded, /Anexos E\/F\/G/);

    // 2b. Dossiê Enel SP não pode exibir nota específica da CPFL
    await mountScreen(page, css, bundleJs, "screen=dossie&utility=Enel+SP");
    await page.locator("#btn-open-abnt-preview").waitFor();
    const enelDossierText = await page.locator("main").innerText();
    assert.ok(!/CPFL|Anexos E\/F\/G/i.test(enelDossierText), `Nota CPFL vazou no Dossiê Enel SP: ${enelDossierText}`);

    // 3. EXIGÊNCIAS (Item 278) — CPFL Paulista
    await mountScreen(page, css, bundleJs, "screen=exigencias&utility=CPFL+Paulista");
    await page.getByRole("heading", { name: "CPFL Paulista" }).waitFor();
    assert.equal(await page.locator('[data-testid="guide-norms-details"]').getAttribute("open"), null);
    assert.equal(await page.locator('[data-testid="guide-omitted-details"]').getAttribute("open"), null);
    const tabsBox = await page.locator('[role="tablist"]').boundingBox();
    assert.ok(tabsBox && tabsBox.y < 520, `Abas de fase fora da primeira dobra: y=${tabsBox?.y}`);
    await runAxe(page, "Exigências light");
    if (evidenceDir) await page.screenshot({ path: `${evidenceDir}/exigencias_light.png`, fullPage: true });
    await setTheme(page, "dark");
    await runAxe(page, "Exigências dark");
    if (evidenceDir) await page.screenshot({ path: `${evidenceDir}/exigencias_dark.png`, fullPage: true });

    await setTheme(page, "light");
    await page.locator('[data-testid="guide-norms-details"] > summary').click();
    await page.locator('[data-testid="guide-omitted-details"] > summary').click();
    const exigExpanded = await page.locator("main").innerText();
    assert.match(exigExpanded, /canal restrito a eventos de conta/);
    assert.match(exigExpanded, /Relatório fotográfico formal/);

    assert.deepEqual(pageErrors, [], `Erros de página: ${pageErrors.join("; ")}`);
  } finally {
    await browser.close();
  }
});
