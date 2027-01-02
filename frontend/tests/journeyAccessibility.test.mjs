import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import { compile } from "@tailwindcss/node";

const root = fileURLToPath(new URL("../", import.meta.url));
const axeScript = readFileSync(root + "node_modules/axe-core/axe.min.js", "utf8");
const tokensCss = readFileSync(root + "src/app/tokens.css", "utf8");

function collectClassCandidates(paths) {
  const tokens = new Set();
  for (const rel of paths) {
    const content = readFileSync(root + rel, "utf8");
    for (const part of content.split(/[\s'"`{}()<>]+/)) {
      if (part) tokens.add(part);
    }
  }
  return Array.from(tokens);
}

const cssSourceFiles = [
  "tests/journeyAccessibility.test.mjs",
  "src/components/guided-flow/GuidedFlowStepper.tsx",
  "src/components/guided-flow/DocumentsChecklistSidebar.tsx",
  "src/components/guided-flow/ProjectOverviewHub.tsx",
  "src/components/guided-flow/ClientUcStep.tsx",
  "src/components/guided-flow/SirgasCoordinatePicker.tsx",
  "src/components/guided-flow/UtilityDocumentsStep.tsx",
  "src/components/guided-flow/NeoElektroBlocks.tsx",
  "src/components/guided-flow/EnergisaGuidedFormsPanel.tsx",
  "src/components/guided-flow/EnergisaLoadListEditor.tsx",
  "src/components/guided-flow/DiagramStepLayout.tsx",
  "src/components/guided-flow/NeoPortalGdPanel.tsx",
  "src/components/guided-flow/FinalReviewStep.tsx",
  "src/components/guided-flow/DossierExportStep.tsx",
  "src/components/art/ArtMirrorTab.tsx",
  "src/components/proposal/CommercialProposalTab.tsx",
  "src/components/proposal/ProposalTermsFields.tsx",
  "src/components/proposal/ContractPanel.tsx",
  "src/components/project/ProjectAutosaveStatus.tsx",
  "src/components/project/ProjectConflictDialog.tsx",
  "src/components/project/ExtractionEntitlementDialog.tsx",
  "src/components/project/ProjectEntitlementBanner.tsx",
  "src/components/project/ProjectOtherTabBanner.tsx",
  "src/components/utilities/UtilitySearchCombobox.tsx",
  "src/components/sizing/DatasheetPreviewModal.tsx",
  "src/components/sizing/CompleteSizingTab.tsx",
  "src/components/cad/DiagramViewport.tsx",
  "src/components/ui/button.tsx",
  "src/components/ui/badge.tsx",
  "src/components/ui/card.tsx",
  "src/components/ui/checkbox.tsx",
  "src/components/ui/dialog.tsx",
  "src/components/ui/input.tsx",
  "src/components/ui/label.tsx",
  "src/components/ui/select.tsx",
  "src/components/ui/status-alert.tsx",
  "src/components/ui/table.tsx",
  "src/components/ui/textarea.tsx",
];

const mockApiSource = `
  let freeConfirmer = null;
  export function registerFreeProjectConfirmer(fn) {
    freeConfirmer = fn;
    return () => { if (freeConfirmer === fn) freeConfirmer = null; };
  }
  export function __triggerFreeProjectConfirm(detail) {
    return freeConfirmer ? freeConfirmer(detail) : Promise.resolve(false);
  }
  export function resolveAssetUrl(url) { return url || ""; }
  export async function listConcessionarias() {
    return {
      total: 2,
      states: ["SP", "MS"],
      items: [
        {
          utility_key: "ENERGISA_MS",
          short_name: "Energisa MS",
          sigla: "EMS",
          display_name: "Energisa Mato Grosso do Sul",
          group_name: "Energisa",
          states: ["MS"],
          region: "Centro-Oeste",
          aneel_type: "Concessionária",
          norm_code: "NDU-013",
          norm_title: "Critérios para Acesso de Microgeração",
          stamp_layout: "energisa",
          default_sheet: "A3",
          hsp: 5.2,
          v_mono: 127,
          v_tri: 220,
          default_tariff_brl_kwh: 0.92,
          fio_b_share: 0.28,
          requires_visible_ac_disconnect: false,
        },
        {
          utility_key: "CPFL_PAULISTA",
          short_name: "CPFL Paulista",
          sigla: "CPFL-P",
          display_name: "Companhia Paulista de Força e Luz",
          group_name: "CPFL",
          states: ["SP"],
          region: "Sudeste",
          aneel_type: "Concessionária",
          norm_code: "GED 15303",
          norm_title: "Conexão de Microgeração",
          stamp_layout: "cpfl",
          default_sheet: "A3",
          hsp: 4.9,
          v_mono: 127,
          v_tri: 220,
          default_tariff_brl_kwh: 0.85,
          fio_b_share: 0.30,
          requires_visible_ac_disconnect: false,
        },
      ],
    };
  }
  export async function getProject() { return window.__MOCK_PROJECT__; }
  export async function getDocumentSignedDownloadUrl() { return { url: "https://example.com/doc.pdf" }; }
  export async function getProjectHomologation() {
    return {
      project_id: "p1",
      utility_company: "CPFL Paulista",
      uc_number: "12345678",
      remote_self_consumption: false,
      credit_allocations: [],
      package_files: [
        { filename: "memorial_descritivo.pdf", title: "Memorial Descritivo", note: "PDF técnico", file_type: "PDF", status: "ready" },
      ],
      honest_status: { codigo: "estudo_exportavel", rotulo: "Estudo exportável — não pronto para protocolo" },
    };
  }
  export async function saveProjectHomologationConfig() { return getProjectHomologation(); }
  export async function uploadHomologationPhoto() { return { url: "https://example.com/foto.jpg" }; }
  export async function downloadHomologationZip() { return { filename: "dossie.zip", size: 2048 }; }
  export async function downloadHomologationUnifiedPdf() { return { filename: "dossie.pdf", size: 4096 }; }
  export async function downloadHomologationDocument() { return { filename: "doc.pdf", size: 1024 }; }
  export async function downloadModuleConferencePdf() { return { filename: "conferencia.pdf", size: 1024 }; }
  export async function extractBeneficiaryFromInvoice() { return { uc_number: "", holder_name: "", document: "", address: "" }; }
  export async function updateProjectGuidedFlow() { return window.__MOCK_FLOW__; }
  export async function listEquipmentLibrary() {
    return [
      {
        id: "mod-1",
        category: "module",
        brand: "Canadian Solar",
        model_name: "CS6W-550MS",
        power_label: "550 Wp",
        power_w: 550,
        inmetro_registry: "001234/2025",
        datasheet_url: "https://example.com/mod.pdf",
        inmetro_url: "https://example.com/mod-inmetro.pdf",
        suppliers_json: ["Distribuidor A"],
        specs_json: { efficiency_pct: 21.3 },
        is_popular: true,
      },
      {
        id: "inv-1",
        category: "inverter",
        brand: "Growatt",
        model_name: "MIN 5000TL-X",
        power_label: "5 kW",
        power_kw: 5,
        topology: "string",
        inmetro_registry: "005678/2025",
        datasheet_url: "https://example.com/inv.pdf",
        inmetro_url: "https://example.com/inv-inmetro.pdf",
        suppliers_json: ["Distribuidor A"],
        specs_json: { mppt_count: 2 },
        is_popular: true,
      },
    ];
  }
  export async function listMajorSuppliers() { return []; }
  export async function syncEquipmentSuppliers() { return { items: [] }; }
  export async function createEquipmentDocument() { return { id: "doc-new" }; }
  export async function bomLibrary() { return []; }
  export async function previewBom() { return window.__MOCK_PROJECT__.sizing_details; }
  export async function updateProject() { return window.__MOCK_PROJECT__; }
  export class ApiResponseError extends Error { constructor(status, message) { super(message); this.status = status; } }
  export async function confirmEssItem() { return window.__MOCK_FLOW__; }
  export async function getProjectGuidedFlow() { return window.__MOCK_FLOW__; }
  export async function uploadGuidedFlowDocument() { return { original_filename: "doc.pdf", project_versao: 2 }; }
  export const kitApi = { list: async () => [] };
  export async function saveBomPreset() { return null; }
  export async function saveMaterials() { return null; }
  export async function getProjectArtDraft() { return window.__MOCK_ART_DRAFT__; }
  export async function saveProjectArtConfig() { return window.__MOCK_ART_DRAFT__; }
  export async function getProjectProposal() { return window.__MOCK_PROPOSAL__; }
  export async function getTechnicalProfile() { return { logo_url: null }; }
  export async function previewProjectProposal() { return window.__MOCK_PROPOSAL__; }
  export async function saveProjectProposalConfig(id, body) {
    window.__SAVED_PROPOSAL__ = body;
    return { ...window.__MOCK_PROPOSAL__, ...body };
  }
  export async function generateContractPdf(id, kind, version, removeWarning) {
    window.__CONTRACT_REQUEST__ = { id, kind, version, removeWarning };
    throw new Error("Informe CNPJ válido da integradora no perfil.");
  }
  export async function downloadProjectProposalPdf() { return { filename: "proposta.pdf", size: 2048 }; }
  export async function convertProjectCoordinates() { return { decimal_lat: -22.9099, decimal_lng: -47.0626, dms_lat: "22°54'35.6''S", dms_lng: "47°03'45.4''W", utm_zone: "23K", utm_easting: 288500, utm_northing: 7464500 }; }
`;

const mockHarness = `
  import React, { useState } from "react";
  import { createRoot } from "react-dom/client";
  import { GuidedFlowStepper } from "./src/components/guided-flow/GuidedFlowStepper";
  import { DocumentsChecklistSidebar } from "./src/components/guided-flow/DocumentsChecklistSidebar";
  import { ProjectOverviewHub } from "./src/components/guided-flow/ProjectOverviewHub";
  import { ClientUcStep } from "./src/components/guided-flow/ClientUcStep";
  import { UtilityDocumentsStep } from "./src/components/guided-flow/UtilityDocumentsStep";
  import { DiagramStepLayout, DiagramNormCards } from "./src/components/guided-flow/DiagramStepLayout";
  import { NeoPortalGdPanel } from "./src/components/guided-flow/NeoPortalGdPanel";
  import { FinalReviewStep } from "./src/components/guided-flow/FinalReviewStep";
  import { DossierExportStep } from "./src/components/guided-flow/DossierExportStep";
  import { ArtMirrorTab } from "./src/components/art/ArtMirrorTab";
  import { CommercialProposalTab } from "./src/components/proposal/CommercialProposalTab";
  import { ProjectAutosaveStatus } from "./src/components/project/ProjectAutosaveStatus";
  import { ProjectConflictDialog } from "./src/components/project/ProjectConflictDialog";
  import { ExtractionEntitlementDialog } from "./src/components/project/ExtractionEntitlementDialog";
  import { UtilitySearchCombobox } from "./src/components/utilities/UtilitySearchCombobox";
  import { DatasheetPreviewModal } from "./src/components/sizing/DatasheetPreviewModal";
  import { CompleteSizingTab } from "./src/components/sizing/CompleteSizingTab";
  import { DiagramViewport } from "./src/components/cad/DiagramViewport";
  import { __triggerFreeProjectConfirm } from "@/lib/api";

  const makeFlow = () => ({
    project_id: "p1",
    project_code: "PRJ-001",
    project_versao: 2,
    utility_company: "CPFL Paulista",
    etapa_atual: "documentos_concessionaria",
    subetapa_atual: "docs_gerais",
    applicant_is_holder: true,
    credit_change_requested: false,
    revisao_distribuidora_pendente: false,
    maior_etapa_desbloqueada: 7,
    rotulo_estado_fluxo: "Em preenchimento",
    honest_status: { codigo: "estudo_exportavel", rotulo: "Estudo exportável — não pronto para protocolo", tom: "warning" },
    coordenadas_sirgas: {
      datum: "SIRGAS 2000",
      confirmada: true,
      source: "manual",
      latitude_str: "-22.9099",
      longitude_str: "-47.0626",
      decimal: { latitude: -22.9099, longitude: -47.0626 },
      gms: { latitude: "22°54'35.6''S", longitude: "47°03'45.4''W" },
      utm: { datum: "SIRGAS 2000", fuso: 23, hemisferio: "S", easting: 288500, northing: 7464500 },
      erro: null,
    },
    module_fields: {},
    uploads: {},
    aviso_troca_concessionaria: null,
    manifesto: {
      identidade: {
        id: "cpfl_paulista",
        grupo: "CPFL",
        status_modulo: "ativo_sp",
        normas: [{ codigo: "GED 15303", revisao: "v13.0" }],
        promessa_honesta: "Escopo BT até 75 kW para conferência técnica.",
      },
      escopo: { ligacoes_suportadas: ["Monofásico", "Bifásico", "Trifásico"], potencia_max_kw: 75 },
      protocolo: {
        canal_portal: "Projetos Particulares",
        portal_url: "https://www.cpfl.com.br/",
        ordem_upload: ["Formulário", "Diagrama unifilar"],
        passos_externos_integrador: ["Assinar documentos", "Protocolar no portal"],
        procuracao_regra: "Exigida quando solicitante diferente do titular.",
        prazos_criticos: ["15 dias úteis"],
      },
      diagramas: {
        tipos_exigidos: ["Unifilar"],
        placa_advertencia: { dimensoes_mm: "250x180 mm", texto: "CUIDADO — RISCO DE CHOQUE", norma_ref: "GED 15303" },
        regras_graficas: ["Folha A3 ABNT com carimbo."],
      },
      documentos: [],
    },
    etapas: [
      { id: "visao_geral", titulo: "Visão Geral", numero: null, desbloqueada: true, visitada: true, estado: "concluida", concluida: true, motivos: [] },
      { id: "cliente_uc", titulo: "Cliente e UC", numero: 1, desbloqueada: true, visitada: true, estado: "concluida", concluida: true, motivos: [] },
      { id: "equipamentos", titulo: "Equipamentos", numero: 2, desbloqueada: true, visitada: true, estado: "concluida", concluida: true, motivos: [] },
      { id: "rt_art", titulo: "RT e ART/TRT", numero: 3, desbloqueada: true, visitada: true, estado: "em_andamento", concluida: false, motivos: [] },
      { id: "documentos_concessionaria", titulo: "Documentos", numero: 4, desbloqueada: true, visitada: true, estado: "em_andamento", concluida: false, motivos: [] },
      { id: "diagramas", titulo: "Diagramas", numero: 5, desbloqueada: true, visitada: true, estado: "pendente", concluida: false, motivos: [] },
      { id: "revisao_final", titulo: "Revisão final", numero: 6, desbloqueada: true, visitada: true, estado: "pendente", concluida: false, motivos: [] },
      { id: "dossie", titulo: "Dossiê", numero: 7, desbloqueada: false, visitada: false, estado: "bloqueada", concluida: false, motivos: [] },
    ],
    pendencias_por_etapa: {
      rt_art: [
        {
          codigo: "ART_AUSENTE",
          titulo: "Anexar ART/TRT",
          o_que_falta: "Envie o PDF emitido pelo conselho.",
          por_que_exigido: "Obrigatório para protocolo.",
          norma_ref: "GED 15303",
          severidade: "aviso",
          grupo_etapa: "RT e ART/TRT",
          etapa_destino: "rt_art",
          subetapa_destino: null,
          campo_destino: "art_assinada",
        },
      ],
    },
    subetapas_avaliadas: [
      {
        id: "docs_gerais",
        codigo: "4.1",
        titulo: "Formulários e anexos",
        descricao: "Dados complementares e documentos obrigatórios da concessionária.",
        quando_se_aplica: "Sempre",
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
            norma_ref: "GED 15303",
            dica: "Informe o padrão existente.",
            opcoes: [
              { valor: "aereo", rotulo: "Aéreo" },
              { valor: "subterraneo", rotulo: "Subterrâneo" },
            ],
          },
        ],
        documentos: [
          {
            documento: {
              id: "anexo_e",
              nome_oficial: "Anexo E — Solicitação",
              nome_arquivo_saida: "Formul_rio__Anexo_E_-_GED_15303.docx",
              norma_ref: "GED 15303",
              status_template: "oficial_preenchido",
              assinatura_exigida: "Titular",
              nao_substitui: [],
              adapter_gerador: "access_form",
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
        ],
        observacoes_norma: ["Conferir dados antes do protocolo."],
      },
      {
        id: "docs_beneficiarias",
        codigo: "4.2",
        titulo: "Rateio e compensação",
        descricao: "Unidades consumidoras participantes do SCEE.",
        quando_se_aplica: "Com rateio",
        aplicavel: true,
        motivo_nao_aplicavel: null,
        campos: [],
        documentos: [],
        uploads: [],
        observacoes_norma: [],
      },
    ],
    revisao_final: {
      avisos_equipamentos: ["INMETRO do módulo não comprovado."],
      estado_prontidao: "estudo_com_pendencias",
      rotulo_prontidao: "Estudo com pendências",
      total_erros_graves: 0,
      total_pendencias: 1,
      revisao_concluida: true,
      apto_para_protocolo: false,
      bloqueado_exportacao_estudo: false,
      bloqueado_exportacao_pronto: true,
      artefatos_desatualizados: [],
      pendencias: [
        {
          codigo: "ART_AUSENTE",
          titulo: "Anexar ART/TRT",
          o_que_falta: "Envie o PDF emitido pelo conselho.",
          por_que_exigido: "Obrigatório para protocolo.",
          norma_ref: "GED 15303",
          severidade: "aviso",
          grupo_etapa: "RT e ART/TRT",
          etapa_destino: "rt_art",
          subetapa_destino: null,
          campo_destino: "art_assinada",
        },
      ],
    },
    invalidation: { base_fingerprint: "fp-1", stale_artifacts: [] },
  });

  const makeProject = () => ({
    id: "p1",
    code: "PRJ-001",
    cliente_id: "cli-1",
    client_name: "Cliente Exemplo",
    client_document: "000.000.000-00",
    client_email: "cliente@example.invalid",
    client_phone: "(11) 90000-0000",
    utility_company: "CPFL Paulista",
    uc_number: "12345678",
    connection_type: "Bifásico",
    tariff_brl_kwh: 0.85,
    module_power_wp: 550,
    module_count: 10,
    inverter_model: "Growatt MIN 5000TL-X",
    inverter_power_kw: 5,
    breaker_rating_a: 32,
    ac_cable_section_mm2: 6,
    dc_cable_section_mm2: 4,
    system_power_kwp: 5.5,
    average_consumption_kwh: 600,
    estimated_monthly_generation_kwh: 620,
    estimated_monthly_savings_brl: 480,
    estimated_annual_savings_brl: 5760,
    project_price_brl: 22000,
    project_price_is_estimate: true,
    technical_profile_id: null,
    installation_address: "Rua Teste, 100 - Centro, Campinas/SP",
    installed_address: "Rua Teste, 100 - Centro, Campinas/SP",
    consumption_history: Array.from({ length: 12 }, (_, i) => ({ month: \`M\${i + 1}\`, kwh: 550 + i * 10 })),
    sizing_details: {
      selected_module_doc_id: "mod-1",
      selected_inverter_doc_id: "inv-1",
      module_brand: "Canadian Solar",
      module_model: "CS6W-550MS",
      module_power_w: 550,
      module_power_wp: 550,
      module_quantity: 10,
      inverter_brand: "Growatt",
      inverter_model: "MIN 5000TL-X",
      inverter_power_kw: 5,
      inverter_unit_power_kw: 5,
      inverter_quantity: 1,
      inverter_topology: "string",
      inverter_phase: "Bifásico",
      fdi_percent: 110,
      hsp_kwh_m2_day: 4.9,
      nominal_ac_current_a: 22.7,
      breaker_specification: "Disjuntor 32A curva C",
      dps_specification: "DPS Classe II 275V",
      ac_cable_specification: "Cabo 6mm²",
      dc_cable_specification: "Cabo solar 4mm²",
      voltage_drop_percent: 1.2,
      recommended_area_m2: 26,
      estimated_roof_area_m2: 26,
      estimated_investment_brl: 22000,
      estimated_capex_brl: 22000,
      estimated_monthly_savings_brl: 480,
      estimated_25y_savings_brl: 180000,
      estimated_payback_years: 3.8,
      payback_years: 3.8,
      annual_co2_avoided_tons: 0.6,
      co2_avoided_kg_year: 600,
    },
    attachments: [],
    signed_documents: [],
    notes: null,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-30T10:00:00Z",
    versao: 2,
    anonimizado_lgpd: false,
    homologation_config: {
      consumer_class: "residencial",
      subgroup: "B1",
      connection_type: "bifasico",
      entrance_breaker_a: 63,
      latitude: -22.9099,
      longitude: -47.0626,
    },
  });

  const makeArtDraft = () => ({
    project_id: "p1",
    project_versao: 2,
    document_type: "ART",
    council_name: "CREA",
    protocol_number: "TESTE-123",
    validation_code: "VAL-123",
    contract_value_brl: 22000,
    scheduled_installation: "",
    start_date: "",
    expected_end_date: "",
    technical_observations: "Instalação de microgeração solar fotovoltaica.",
    responsible: {
      engineer_name: "RT de teste",
      professional_title: "Engenheiro Eletricista",
      registration_number: "CREA-SP 12345",
      state: "SP",
      rnp: "1234567890",
    },
    client_site: {
      client_name: "Titular de teste",
      client_document: "00000000000",
      uc_number: "12345678",
      installation_address: "Obra de teste, Campinas/SP",
      city: "Campinas",
      detected_state: "SP",
      postal_code: "13010-000",
      utility_company: "CPFL Paulista",
    },
    quantification: {
      system_power_kwp: 5.5,
      inverter_power_kw: 5,
      module_count: 10,
      module_power_wp: 550,
      module_model: "CS6W-550MS",
      inverter_model: "MIN 5000TL-X",
      inverter_quantity: 1,
      voltage_level: "220/127 V",
      connection_type: "Bifásico",
      breaker_rating_a: 32,
      strings: 2,
    },
    activity_description: null,
    review: {
      state: "manual",
      required: true,
      blocked: true,
      can_confirm: true,
      message: "Confira os dados.",
      required_attestations: ["document_type", "identifier", "client_name", "engineer_name", "system_power_kwp"],
      attested_items: [],
      sha256: "a".repeat(64),
      fingerprint: "b".repeat(64),
      original_filename: "art-teste.pdf",
      file_url: "https://example.com/art.pdf",
      file_size: 1024,
      uploaded_at: "2026-01-01T10:00:00Z",
      reviewed_at: null,
      rows: [{ key: "document_type", label: "Documento", project: "ART", document: "", state: "nao_verificado" }],
    },
  });

  const makeProposal = () => ({
    project_id: "p1",
    project_versao: 2,
    project_code: "PRJ-001",
    proposal_title: "Proposta Solar PRJ-001",
    export_issues: ["Confira fabricante e modelo do módulo."],
    export_warnings: ["INMETRO do módulo não comprovado."],
    price_entered: false,
    offer_cash: false,
    generated_at_br: "31/12/2026",
    valid_until_br: "15/01/2027",
    detected_location: "Campinas/SP",
    detected_state: "SP",
    irradiation_source: "CRESESB",
    zero_export: false,
    partial_budget: false,
    hsp_annual_avg: 4.9,
    system_losses_pct: 19,
    performance_ratio: 0.81,
    base_cost_brl: 17000,
    margin_percent: 28,
    final_price_brl: 21760,
    price_per_wp_brl: 3.96,
    cash_discount_percent: 5,
    cash_price_brl: 20672,
    validity_days: 15,
    base_year: 2026,
    fio_b_share_pct: 30,
    fio_b_year1_transition_pct: 60,
    simultaneity_pct: 30,
    availability_cost_kwh: 50,
    cip_monthly_brl: 28.5,
    energy_inflation_annual_pct: 8,
    discount_rate_annual_pct: 10,
    avg_monthly_consumption_kwh: 600,
    avg_monthly_generation_kwh: 620,
    annual_generation_year1_kwh: 7440,
    avg_bill_without_solar_brl: 560,
    avg_bill_with_solar_brl: 80,
    bill_reduction_pct: 85.7,
    avg_monthly_savings_brl: 480,
    annual_savings_year1_brl: 5760,
    total_25y_savings_brl: 180000,
    net_profit_25y_brl: 158240,
    simple_payback_years: 3.8,
    simple_payback_label: "3 anos e 10 meses",
    discounted_payback_years: 4.6,
    discounted_payback_label: "4 anos e 7 meses",
    irr_annual_pct: 28.4,
    npv_brl: 42000,
    co2_avoided_25y_tons: 15.2,
    trees_equivalent_25y: 108,
    monthly_comparison: Array.from({ length: 12 }, (_, i) => ({
      month: \`M\${i + 1}/26\`,
      consumption_kwh: 600,
      generation_kwh: 620,
    })),
    cash_flow_25y: [1, 2, 3, 4, 5, 10, 15, 20, 25].map((y) => ({
      year_index: y,
      calendar_year: 2025 + y,
      fio_b_transition_pct: y >= 4 ? 100 : 60,
      generation_kwh: 7400 - y * 20,
      tariff_brl_kwh: 0.85,
      annual_savings_brl: 5760,
      cumulative_simple_brl: y * 5760 - 21760,
      cumulative_discounted_brl: y * 4800 - 21760,
    })),
    equipment_scope: [
      { category: "Módulo", brand: "Canadian Solar", model: "CS6W-550MS", quantity: "10 un.", warranty: "25 anos" },
      { category: "Inversor", brand: "Growatt", model: "MIN 5000TL-X", quantity: "1 un.", warranty: "10 anos" },
    ],
    financing_options: [
      { months: 36, monthly_rate_pct: 1.49, installment_brl: 780, monthly_net_delta_brl: -300 },
      { months: 60, monthly_rate_pct: 1.49, installment_brl: 550, monthly_net_delta_brl: -70 },
    ],
    commercial_notes: "Condições válidas para vistoria padrão.",
    branding: {
      design_template: "executive",
      proposal_type: "detailed",
      primary_color: "#0f172a",
      accent_color: "#f59e0b",
      highlight_color: "#10b981",
      show_company_logo: false,
    },
    legal_references: ["Lei 14.300/2022"],
  });

  const checklistSummary = {
    readyCount: 1,
    applicableCount: 2,
    counterLabel: "1 de 2 prontos",
    items: [
      { id: "doc-1", label: "Formulário de solicitação", status: "pronto", targetId: "target-doc-1" },
      { id: "doc-2", label: "ART/TRT assinada", status: "pendente", targetId: "target-doc-2" },
    ],
  };

  const neoSheet = {
    distribuidora: "Elektro",
    portal_url: "https://example.com/portal",
    aviso: "Copie os campos já salvos na fonte única.",
    sections: [
      {
        id: "titular",
        titulo: "Dados da UC",
        campos: [{ id: "uc", rotulo: "Número da UC", valor: "12345678" }],
      },
    ],
    lembretes_portal: [{ id: "l1", titulo: "Foto do medidor", detalhe: "Enviar direto no portal." }],
    checklist_anexos: [{ doc_kind: "art_assinada", rotulo: "ART/TRT assinada", aplicavel: true, status: "pendente" }],
    acompanhamento: { etapa: "Em preenchimento", protocolo: "", devolutiva: "", correcao: "", eventos: [] },
  };

  window.__MOCK_FLOW__ = makeFlow();
  window.__MOCK_PROJECT__ = makeProject();
  window.__MOCK_ART_DRAFT__ = makeArtDraft();
  window.__MOCK_PROPOSAL__ = makeProposal();

  function App() {
    const view = new URLSearchParams(location.search).get("view") || "stepper";
    const [active, setActive] = useState("documentos_concessionaria");
    const [utility, setUtility] = useState("CPFL_PAULISTA");
    const [dsTarget, setDsTarget] = useState(null);
    const [conflict, setConflict] = useState(null);
    const [selectedDoc, setSelectedDoc] = useState("");
    const [proj, setProj] = useState(() => makeProject());
    const [flow, setFlow] = useState(() => makeFlow());

    if (view === "stepper") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">Projeto PRJ-001</h1>
          <GuidedFlowStepper
            flow={flow}
            active={active}
            navigate={(id) => setActive(id)}
            disabled={false}
            saveStatus={<ProjectAutosaveStatus phase="error" lastSavedAt={null} versao={2} errorMessage="Falha de rede" onRetry={() => {}} />}
          />
          <div className="max-w-sm">
            <label htmlFor="u-combo" className="block text-xs font-bold mb-1">Concessionária</label>
            <UtilitySearchCombobox id="u-combo" value={utility} onChange={setUtility} />
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              id="open-entitlement"
              type="button"
              className="app-focus min-h-11 rounded border border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold"
              onClick={() => void __triggerFreeProjectConfirm({ projectCode: "PRJ-001", reason: "first_free" })}
            >
              Abrir confirmação grátis
            </button>
            <button
              id="open-datasheet"
              type="button"
              className="app-focus min-h-11 rounded border border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold"
              onClick={() =>
                setDsTarget({
                  title: "CS6W-550MS",
                  brand: "Canadian Solar",
                  category: "module",
                  inmetroRegistry: "001234/2025",
                  datasheetUrl: "https://example.com/mod.pdf",
                  inmetroUrl: "https://example.com/inmetro.pdf",
                })
              }
            >
              Abrir datasheet
            </button>
            <button
              id="open-conflict"
              type="button"
              className="app-focus min-h-11 rounded border border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold"
              onClick={() =>
                setConflict({
                  sectionId: "cliente_uc",
                  conflict: {
                    versao_base: 1,
                    versao_atual: 2,
                    updated_at: "2026-12-30T15:00:00Z",
                    updated_by_name: "Outro Usuário",
                    server_snapshot: { client_name: "Servidor" },
                  },
                  localSnapshot: { client_name: "Local" },
                  onApplyResolved: async () => setConflict(null),
                  onReloadSection: async () => setConflict(null),
                  onApplyToDuplicate: async () => setConflict(null),
                })
              }
            >
              Abrir conflito
            </button>
          </div>
          <ExtractionEntitlementDialog projectCode="PRJ-001" />
          <ProjectConflictDialog handler={conflict} onDuplicateProject={async () => {}} />
          <DatasheetPreviewModal target={dsTarget} onClose={() => setDsTarget(null)} />
        </main>
      );
    }

    if (view === "overview") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">Visão Geral</h1>
          <ProjectOverviewHub
            project={proj}
            flow={flow}
            openingDocId={null}
            confirmAnonymize={false}
            anonymizing={false}
            onSelectEtapa={() => {}}
            onOpenSignedDocument={() => {}}
            onSetConfirmAnonymize={() => {}}
            onAnonymizeClient={() => {}}
            onPreviewDatasheet={() => {}}
          />
        </main>
      );
    }

    if (view === "client") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">Cliente e UC</h1>
          <ClientUcStep
            project={proj}
            flow={flow}
            onUtilityChanged={async () => {}}
            onSaved={(p, f) => { setProj(p); setFlow(f); }}
          />
        </main>
      );
    }

    if (view === "sizing") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">Equipamentos</h1>
          <CompleteSizingTab project={proj} onProjectUpdated={(next) => setProj(next)} />
        </main>
      );
    }

    if (view === "art") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">RT e ART/TRT</h1>
          <ArtMirrorTab
            projectId="p1"
            onDataChanged={() => {}}
            onJump={() => {}}
            onProposal={() => {}}
          />
        </main>
      );
    }

    if (view === "docs") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 pb-24 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">Documentos da Concessionária</h1>
          <UtilityDocumentsStep
            project={proj}
            flow={flow}
            onNavigateEtapa={() => {}}
            onFlowUpdated={setFlow}
          />
        </main>
      );
    }

    if (view === "checklist") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 pb-24 text-[var(--ink)] flex flex-col gap-4 lg:flex-row">
          <div className="min-w-0 flex-1 space-y-6">
            <h1 className="text-xl font-bold">Documentos</h1>
            <h2 id="target-doc-1" tabIndex={-1} className="text-base font-bold">Formulário de solicitação</h2>
            <p>Conteúdo 1</p>
            <h2 id="target-doc-2" tabIndex={-1} className="text-base font-bold">ART/TRT assinada</h2>
            <p>Selecionado: {selectedDoc}</p>
          </div>
          <DocumentsChecklistSidebar
            summary={checklistSummary}
            onSelectItem={(item) => {
              setSelectedDoc(item.id);
              const el = document.getElementById(item.targetId);
              el?.focus();
            }}
          />
        </main>
      );
    }

    if (view === "diagram") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">Diagramas</h1>
          <h2 className="sr-only">Prévia e normas do diagrama</h2>
          <DiagramStepLayout
            previewSlot={
              <div className="h-[360px]">
                <DiagramViewport
                  svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"/>'
                  alt="Prévia do diagrama unifilar"
                  ratio={1.4}
                  zones={[{ zone_id: "gerador", label: "Gerador", state: "ativo", z_index: 1, bbox: { x: 0.3, y: 0.3, w: 0.3, h: 0.3 } }]}
                />
              </div>
            }
            normCardSlot={<DiagramNormCards manifesto={flow.manifesto} />}
            footerSlot={<div className="text-xs text-[var(--ink-muted)]">Rodapé da etapa</div>}
          />
        </main>
      );
    }

    if (view === "neoportal") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">Documentos Elektro</h1>
          <NeoPortalGdPanel sheet={neoSheet} />
        </main>
      );
    }

    if (view === "review") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">Revisão Final</h1>
          <FinalReviewStep
            projectId="p1"
            flow={flow}
            onJumpToIssue={() => {}}
            onNavigateEtapa={() => {}}
            onFlowUpdated={() => {}}
          />
        </main>
      );
    }

    if (view === "proposal") {
      return (
        <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
          <h1 className="text-xl font-bold">Proposta Comercial</h1>
          <CommercialProposalTab project={proj} />
        </main>
      );
    }

    return (
      <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)] space-y-4">
        <h1 className="text-xl font-bold">Dossiê</h1>
        <DossierExportStep
          project={proj}
          flow={flow}
          onNavigateEtapa={() => {}}
          onExportCompleted={async () => {}}
        />
      </main>
    );
  }

  createRoot(document.getElementById("root")).render(<App />);
`;

async function buildBundle() {
  const result = await build({
    stdin: { contents: mockHarness, loader: "tsx", resolveDir: root },
    plugins: [
      {
        name: "a11y-mocks",
        setup(b) {
          b.onResolve({ filter: /^(next\/link|next\/image|next\/navigation|@\/lib\/api|@\/components\/auth\/AuthProvider)$/ }, (args) => ({
            path: args.path,
            namespace: "mock",
          }));
          b.onLoad({ filter: /.*/, namespace: "mock" }, (args) => {
            if (args.path === "next/link") {
              return { loader: "tsx", resolveDir: root, contents: `export default function Link({ href, ...props }) { return <a href={href} {...props} />; }` };
            }
            if (args.path === "next/image") {
              return { loader: "tsx", resolveDir: root, contents: `export default function Image({ fill, unoptimized, ...props }) { return <img {...props} style={fill ? { width: "100%", height: "100%", position: "absolute", inset: 0, ...props.style } : props.style} />; }` };
            }
            if (args.path === "next/navigation") {
              return { loader: "ts", resolveDir: root, contents: `export function useRouter() { return { push() {}, replace() {}, back() {} }; } export function usePathname() { return "/projetos/p1"; }` };
            }
            if (args.path === "@/components/auth/AuthProvider") {
              return { loader: "tsx", resolveDir: root, contents: `export function useAuth() { return { user: { usuario_id: "u1", role: "admin" } }; }` };
            }
            return { loader: "ts", resolveDir: root, contents: mockApiSource };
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

async function compileCss() {
  const compiled = await compile(readFileSync(root + "src/app/globals.css", "utf8"), {
    base: root + "src/app",
    onDependency: () => {},
  });
  return tokensCss + "\n" + compiled.build(collectClassCandidates(cssSourceFiles));
}

async function runAxe(page) {
  await page.addScriptTag({ content: axeScript });
  return page.evaluate(async () => {
    const res = await window.axe.run(document, {
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
    });
    return res.violations.map((v) => ({
      id: v.id,
      impact: v.impact,
      help: v.help,
      nodes: v.nodes.map((n) => n.target.join(" ")).slice(0, 5),
    }));
  });
}

test("acessibilidade da jornada · teclado, armadilha/retorno de foco, axe claro/escuro, reflow e toque", async () => {
  const [bundleJs, css] = await Promise.all([buildBundle(), compileCss()]);
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  const pageErrors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    page.setDefaultTimeout(10000);
    page.on("pageerror", (err) => pageErrors.push(`${page.url()}: ${err.stack || err.message}`));
    await page.route("**/*", (route) =>
      route.fulfill({
        contentType: "text/html",
        body: '<!doctype html><html lang="pt-BR" data-theme="light"><head><meta charset="utf-8"><title>A11y Test</title></head><body><div id="root"></div></body></html>',
      }),
    );

    const openView = async (view, theme = "light", viewport = { width: 1280, height: 800 }) => {
      await page.setViewportSize(viewport);
      await page.goto(`http://localhost/?view=${view === "stepper-expanded" ? "stepper" : view}`);
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await page.addStyleTag({ content: css });
      await page.addScriptTag({ content: bundleJs });
      await page.locator("main h1").waitFor();
      await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      await page.waitForTimeout(80);
      if (view === "stepper-expanded") {
        const toggle = page.locator('[aria-controls="journey-details"]');
        await toggle.press("Enter");
        await page.locator("#journey-details").waitFor();
      }
    };

    // 1. Stepper keyboard navigation, autosave alert, combobox, dialogs
    await openView("stepper-expanded", "light");
    const step4 = page.getByRole("button", { name: /4\. Documentos/i });
    await step4.focus();
    await page.keyboard.press("ArrowRight");
    assert.match(await page.evaluate(() => document.activeElement?.textContent || ""), /Diagramas/i);
    await page.keyboard.press("Home");
    assert.match(await page.evaluate(() => document.activeElement?.textContent || ""), /Cliente e UC/i);
    assert.ok(await page.locator('[role="alert"]').first().isVisible());

    // Combobox Escape restores focus
    const comboTrigger = page.locator("#u-combo");
    await comboTrigger.click();
    await page.locator("#u-combo-search-input").waitFor();
    await page.keyboard.press("Escape");
    assert.equal(await page.evaluate(() => document.activeElement?.id), "u-combo");

    // ExtractionEntitlementDialog Escape restores focus
    const entBtn = page.locator("#open-entitlement");
    await entBtn.focus();
    await entBtn.click();
    await page.locator("dialog[open]").waitFor();
    await page.keyboard.press("Escape");
    assert.equal(await page.evaluate(() => document.activeElement?.id), "open-entitlement");

    // DatasheetPreviewModal Escape restores focus (checked BEFORE conflict dialog which intentionally blocks Escape)
    const dsBtn = page.locator("#open-datasheet");
    await dsBtn.focus();
    await dsBtn.click();
    await page.locator("dialog[open]").waitFor();
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("dialog[open]"));
    assert.equal(await page.evaluate(() => document.activeElement?.id), "open-datasheet");

    // ProjectConflictDialog reload confirm alert + focus return
    const confBtn = page.locator("#open-conflict");
    await confBtn.focus();
    await confBtn.click();
    await page.locator("#project-conflict-dialog[open]").waitFor();
    await page.locator("#btn-conflict-reload").click();
    await page.getByRole("button", { name: "Cancelar" }).waitFor();
    assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), "Cancelar");
    await page.getByRole("button", { name: "Cancelar" }).click();
    assert.equal(await page.evaluate(() => document.activeElement?.id), "btn-conflict-reload");

    // 2. UtilityDocumentsStep tablist ArrowRight/Home/End keyboard navigation
    await openView("docs", "light", { width: 1280, height: 800 });
    const tab1 = page.locator("#substep-tab-docs_gerais");
    await tab1.waitFor();
    await tab1.focus();
    await page.keyboard.press("ArrowRight");
    assert.equal(await page.evaluate(() => document.activeElement?.id), "substep-tab-docs_beneficiarias");
    await page.keyboard.press("Home");
    assert.equal(await page.evaluate(() => document.activeElement?.id), "substep-tab-docs_gerais");
    await page.keyboard.press("End");
    assert.equal(await page.evaluate(() => document.activeElement?.id), "substep-tab-docs_beneficiarias");

    // 3. DocumentsChecklistSidebar desktop toggle + mobile trap/Escape/select
    await openView("checklist", "light", { width: 1280, height: 800 });
    await page.getByRole("button", { name: "Recolher checklist de documentos" }).click();
    assert.match(await page.evaluate(() => document.activeElement?.getAttribute("aria-label") || ""), /Expandir checklist/i);
    await page.getByRole("button", { name: /Expandir checklist/i }).click();
    assert.match(await page.evaluate(() => document.activeElement?.getAttribute("aria-label") || ""), /Recolher checklist/i);

    await openView("checklist", "light", { width: 390, height: 800 });
    const mobileTrigger = page.getByRole("button", { name: "Ver checklist" });
    await mobileTrigger.click();
    const closeBtn = page.getByRole("button", { name: "Fechar checklist de documentos" });
    await closeBtn.waitFor();
    assert.equal(await page.evaluate(() => document.activeElement?.getAttribute("aria-label")), "Fechar checklist de documentos");
    const closeBox = await closeBtn.boundingBox();
    assert.ok(closeBox && closeBox.width >= 24 && closeBox.height >= 24, `Alvo fechar checklist < 24px: ${JSON.stringify(closeBox)}`);
    await page.keyboard.press("Shift+Tab");
    assert.ok(await page.evaluate(() => Boolean(document.activeElement?.closest('[role="dialog"]'))));
    await page.keyboard.press("Escape");
    assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), "Ver checklist");
    const triggerBox = await mobileTrigger.boundingBox();
    assert.ok(triggerBox && triggerBox.width >= 24 && triggerBox.height >= 24, `Alvo Ver checklist < 24px: ${JSON.stringify(triggerBox)}`);
    // Selecting an item must NOT yank focus back to mobileTrigger
    await mobileTrigger.click();
    await page.getByRole("dialog").getByRole("button", { name: /ART\/TRT assinada/i }).click();
    assert.equal(await page.evaluate(() => document.activeElement?.id), "target-doc-2");

    // 4. Mobile touch target check (390x800) on stepper buttons and autosave retry
    await openView("stepper-expanded", "light", { width: 390, height: 800 });
    const smallTargets = await page.evaluate(() => {
      const nodes = Array.from(document.querySelectorAll('#project-journey button:enabled'));
      return nodes
        .map((el) => {
          const r = el.getBoundingClientRect();
          return { text: (el.textContent || el.getAttribute("aria-label") || "").trim(), w: r.width, h: r.height };
        })
        .filter((t) => t.w > 0 && t.h > 0 && (t.w < 24 || t.h < 24));
    });
    assert.deepEqual(smallTargets, [], `Alvos < 24px no stepper mobile: ${JSON.stringify(smallTargets)}`);

    // 5. CompleteSizingTab non-nested cards
    await openView("sizing", "light", { width: 1280, height: 800 });
    const moduleSearch = page.locator("#search-module-input");
    const brand = page.locator("#filter-module-brand");
    await moduleSearch.fill("CS6W");
    await brand.selectOption("Canadian Solar");
    const selectedModule = page.locator("#module-card-mod-1 button[aria-pressed=true]");
    await selectedModule.waitFor();
    await page.getByRole("button", { name: "Grade", exact: true }).click();
    assert.equal(await moduleSearch.inputValue(), "CS6W");
    assert.equal(await brand.inputValue(), "Canadian Solar");
    assert.equal(await selectedModule.count(), 1);
    await page.getByRole("button", { name: "2. Inversores" }).click();
    await page.getByRole("button", { name: "Grade", pressed: true }).waitFor();
    await page.getByRole("button", { name: "Lista", exact: true }).click();
    assert.equal(await page.locator("#inverter-card-inv-1 button[aria-pressed=true]").count(), 1);
    const nestedButtons = await page.evaluate(() =>
      document.querySelectorAll('[role="button"] button, button button').length,
    );
    assert.equal(nestedButtons, 0, "Não deve haver botão aninhado dentro de outro botão/role=button");

    // 6. DossierExportStep validation links error & focuses checkbox
    await openView("dossier", "light", { width: 1280, height: 800 });
    await page.locator("#btn-export-estudo-zip").click();
    assert.equal(await page.evaluate(() => document.activeElement?.id), "chk-dossier-tech-review");
    assert.equal(await page.locator("#chk-dossier-tech-review").getAttribute("aria-invalid"), "true");
    assert.equal(await page.locator("#chk-dossier-tech-review").getAttribute("aria-describedby"), "dossier-tech-review-error");

    // 7. DiagramViewport expanded mode dialog semantics + Tab wrap
    await openView("diagram", "light", { width: 640, height: 480 });
    await page.evaluate(() => { Element.prototype.requestFullscreen = undefined; });
    await page.getByRole("button", { name: "Tela cheia", exact: true }).click();
    const expanded = page.getByRole("dialog", { name: "Prancha do diagrama em tela expandida" });
    await expanded.waitFor();
    await page.keyboard.press("Tab");
    assert.ok(await page.evaluate(() => Boolean(document.activeElement?.closest('[role="dialog"]'))));
    await page.keyboard.press("Escape");
    assert.equal(await expanded.count(), 0);

    await openView("proposal", "dark");
    assert.match(await page.locator("#proposal-warnings").innerText(), /INMETRO do módulo/);
    assert.equal(await page.locator("#proposal-pending").count(), 1);
    assert.match(await page.locator("#proposal-pending").innerText(), /modelo do módulo/);
    assert.equal(await page.locator("#btn-download-proposal-pdf").isDisabled(), true);
    await page.evaluate(() => {
      window.__MOCK_PROPOSAL__ = { ...window.__MOCK_PROPOSAL__, export_issues: [] };
    });
    await page.locator("#proposal-sales_consultant").fill("Consultora Exemplo");
    await page.locator("#proposal-offer-cash").check();
    await page.locator("#btn-save-proposal-config").click();
    await page.waitForFunction(() => window.__SAVED_PROPOSAL__?.sales_consultant === "Consultora Exemplo");
    const terms = await page.evaluate(() => window.__SAVED_PROPOSAL__);
    assert.equal(terms.offer_cash, true);
    assert.equal(terms.finance_months, null);
    assert.equal(terms.final_price_brl, undefined, "Salvar a simulação não confirma o preço");
    assert.equal(terms.margin_percent, undefined);
    await page.locator("#btn-download-proposal-pdf:enabled").waitFor();
    assert.equal(await page.locator("#proposal-pending").count(), 0);
    assert.match(await page.locator("#proposal-warnings").innerText(), /INMETRO do módulo/);
    const summary = page.locator("#contract-panel > summary");
    await summary.focus();
    await page.keyboard.press("Enter");
    await page.locator("#contract-mode").selectOption("direct");
    await page.locator("#contract-installments").fill("7");
    await page.locator("#contract-kind").selectOption("mandate");
    await page.locator("#contract-mandate_days").fill("45");
    const remove = page.getByRole("checkbox", { name: /Solicito retirar o aviso/ });
    assert.equal(await remove.isChecked(), false);
    await remove.check();
    await page.locator("#generate-contract").click();
    await page.locator('#contract-panel [role="alert"]').waitFor();
    assert.deepEqual(await page.evaluate(() => window.__CONTRACT_REQUEST__),
      { id: "p1", kind: "mandate", version: 2, removeWarning: true });
    assert.deepEqual(await page.evaluate(() => window.__SAVED_PROPOSAL__.contract),
      { mode: "direct", installments: 7, mandate_days: 45 });
    assert.equal(await remove.isChecked(), false);
    await page.locator("#contract-mode").selectOption("bank");
    assert.equal(await page.locator("#contract-installments").count(), 0);
    assert.equal(await page.locator("#contract-bank").count(), 1);
    await openView("review", "light");
    assert.match(await page.locator("#equipment-warnings").innerText(), /INMETRO do módulo/);

    // 8. axe-core light & dark across all journey screens (Etapas 0-7 + proposta + stepper/checklist/elektro)
    const views = [
      "stepper",
      "stepper-expanded",
      "overview",
      "client",
      "sizing",
      "art",
      "docs",
      "checklist",
      "diagram",
      "neoportal",
      "review",
      "dossier",
      "proposal",
    ];
    const failures = [];
    for (const theme of ["light", "dark"]) {
      for (const view of views) {
        await openView(view, theme, { width: 1280, height: 800 });
        if (view === "proposal") await page.locator("#contract-panel > summary").click();
        const violations = await runAxe(page);
        const severe = violations.filter((v) => v.impact === "critical" || v.impact === "serious");
        if (severe.length > 0) {
          failures.push({ theme, view, severe });
        }
      }
    }
    assert.equal(
      failures.length,
      0,
      `Violações axe critical/serious encontradas:\n${JSON.stringify(failures, null, 2)}`,
    );

    // 9. 320px reflow check (zoom 200% equivalent on 640px)
    for (const view of views) {
      await openView(view, "light", { width: 320, height: 568 });
      if (view === "proposal") await page.locator("#contract-panel > summary").click();
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      assert.ok(overflow <= 2, `Overflow horizontal em 320px na view "${view}": +${overflow}px`);
    }

    assert.deepEqual(pageErrors, [], `Erros de runtime na página: ${JSON.stringify(pageErrors)}`);
  } finally {
    if (pageErrors.length > 0) {
      console.error("[CAPTURED PAGEERRORS]", pageErrors);
    }
    await browser.close();
  }
});
