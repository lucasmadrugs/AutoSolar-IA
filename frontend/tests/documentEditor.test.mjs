import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { createJiti } from "jiti";
import { chromium } from "playwright-core";
import { compile } from "@tailwindcss/node";

const root = fileURLToPath(new URL("../", import.meta.url));
const axeScript = readFileSync(root + "node_modules/axe-core/axe.min.js", "utf8");
const tokensCss = readFileSync(root + "src/app/tokens.css", "utf8");

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});

const {
  OFFICIAL_MAPPED_SLOTS,
  buildProjectSingleSourceDiff,
  evaluateHomologationMissingFields,
  evaluateProposalMissingFields,
  formatExportBlockMessage,
} = load("../src/lib/documentEditorRules.ts");

test("documentEditorRules · campos obrigatórios, CPF/CNPJ inválido, diff mínimo e allowlist oficial", () => {
  const emptyDraft = {
    client_name: "",
    client_document: "",
    uc_number: "",
    consumer_class: "",
    subgroup: "",
    installation_address: "",
  };
  const missingMem = evaluateHomologationMissingFields("memorial", emptyDraft);
  assert.deepEqual(
    missingMem.map((m) => m.id),
    ["client_name", "client_document", "uc_number", "installation_address", "consumer_class"],
  );
  const blockMsg = formatExportBlockMessage(missingMem);
  assert.match(blockMsg, /Titular \/ Acessante/);
  assert.match(blockMsg, /CPF \/ CNPJ/);
  assert.match(blockMsg, /Unidade consumidora \(UC\)/);
  assert.match(blockMsg, /Endereço da instalação/);
  assert.match(blockMsg, /Classe de consumo/);

  const missingProc = evaluateHomologationMissingFields("procuracao", {
    ...emptyDraft,
    client_name: "Maria da Silva",
    client_document: "111.111.111-11",
    uc_number: "987654",
    installation_address: "Rua das Flores, 100 - SP",
  });
  assert.equal(missingProc.length, 1);
  assert.equal(missingProc[0].label, "CPF / CNPJ");

  const validDraft = {
    client_name: "Maria da Silva",
    client_document: "529.982.247-25",
    uc_number: "987654",
    consumer_class: "Residencial",
    subgroup: "B1",
    installation_address: "Rua das Flores, 100 - São Paulo/SP",
  };
  assert.deepEqual(evaluateHomologationMissingFields("memorial", validDraft), []);
  assert.deepEqual(evaluateHomologationMissingFields("access_form", validDraft), []);
  assert.deepEqual(evaluateHomologationMissingFields("procuracao", validDraft), []);

  const diff = buildProjectSingleSourceDiff(
    { ...validDraft, client_name: "Maria Souza", uc_number: "11223344" },
    validDraft,
  );
  assert.deepEqual(diff, { client_name: "Maria Souza", uc_number: "11223344" });

  // Allowlist oficial proíbe campos livres de proposta/contrato
  assert.ok(!OFFICIAL_MAPPED_SLOTS.includes("proposal_title"));
  assert.ok(!OFFICIAL_MAPPED_SLOTS.includes("commercial_notes"));
  assert.ok(!OFFICIAL_MAPPED_SLOTS.includes("included_services"));
  assert.ok(OFFICIAL_MAPPED_SLOTS.includes("uc_number"));
  assert.ok(OFFICIAL_MAPPED_SLOTS.includes("client_name"));

  const propMissing = evaluateProposalMissingFields(
    {
      client_name: "Maria Souza",
      installation_address: "Rua A, 10 - SP",
      proposal_title: "Sistema Solar",
      sales_consultant: "",
      included_services: "Instalação",
      exclusions: "Obra civil",
      price_adjustment: "Válido por 15 dias",
      installation_days: 30,
      workmanship_months: 12,
      validity_days: 15,
      commercial_notes: "a".repeat(245),
    },
    { export_issues: ["Informe o consultor responsável pela proposta."], final_price_brl: 25000 },
  );
  assert.deepEqual(
    propMissing.map((m) => m.id),
    ["sales_consultant", "commercial_notes"],
  );
  assert.match(formatExportBlockMessage(propMissing), /Consultor responsável/);
  assert.match(formatExportBlockMessage(propMissing), /Observações comerciais/);
});

const mockApiSource = `
  function pushCall(type, payload) {
    window.__API_CALLS__ = window.__API_CALLS__ || [];
    window.__API_CALLS__.push({ type, payload });
  }
  export async function getProjectHomologation() {
    return structuredClone(window.__MOCK_DOSSIER__);
  }
  export async function updateProject(_id, data, opts) {
    pushCall("updateProject", { data, opts });
    if (window.__FAIL_CLIENT_SAVE__) throw new Error("Falha simulada ao salvar o cliente.");
    const base = window.__MOCK_PROJECT__;
    const hom = { ...(base.homologation_config || {}) };
    if (data.uc_number !== undefined) hom.uc_number = data.uc_number;
    if (data.consumer_class !== undefined) hom.consumer_class = data.consumer_class;
    if (data.subgroup !== undefined) hom.subgroup = data.subgroup;
    const next = {
      ...base,
      ...data,
      homologation_config: hom,
      versao: (base.versao || 1) + 1,
      updated_at: new Date().toISOString(),
    };
    window.__MOCK_PROJECT__ = next;
    window.__MOCK_DOSSIER__ = {
      ...window.__MOCK_DOSSIER__,
      uc_number: next.uc_number ?? window.__MOCK_DOSSIER__.uc_number,
      consumer_class: next.consumer_class ?? window.__MOCK_DOSSIER__.consumer_class,
      subgroup: next.subgroup ?? window.__MOCK_DOSSIER__.subgroup,
    };
    return structuredClone(next);
  }
  export async function downloadHomologationDocument(_id, _code, docKey) {
    pushCall("downloadHomologationDocument", { docKey });
    return { filename: "02_Memorial_Descritivo_AS-2026-0258.pdf", size: 4096 };
  }
  export async function downloadHomologationUnifiedPdf() {
    pushCall("downloadHomologationUnifiedPdf", {});
    return { filename: "Dossie_Unificado.pdf", size: 8192 };
  }
  export async function downloadHomologationZip() {
    pushCall("downloadHomologationZip", {});
    return { filename: "Dossie.zip", size: 16384 };
  }
  export async function getProjectProposal() {
    return structuredClone(window.__MOCK_PROPOSAL__);
  }
  export async function getTechnicalProfile() {
    return null;
  }
  export async function previewProjectProposal(_id, payload) {
    pushCall("previewProjectProposal", { payload });
    const next = { ...window.__MOCK_PROPOSAL__, ...payload };
    window.__MOCK_PROPOSAL__ = next;
    return structuredClone(next);
  }
  export async function saveProjectProposalConfig(_id, payload, opts) {
    pushCall("saveProjectProposalConfig", { payload, opts });
    const next = {
      ...window.__MOCK_PROPOSAL__,
      ...payload,
      project_versao: (window.__MOCK_PROJECT__.versao || 1) + 1,
      export_issues:
        (payload.sales_consultant ?? window.__MOCK_PROPOSAL__.sales_consultant)?.trim()
          ? []
          : ["Informe o consultor responsável pela proposta."],
    };
    window.__MOCK_PROPOSAL__ = next;
    window.__MOCK_PROJECT__.versao = next.project_versao;
    return structuredClone(next);
  }
  export async function generateContractPdf(id, kind, version, removeWarning) {
    pushCall("generateContractPdf", { id, kind, version, removeWarning });
    throw new Error("Informe CNPJ válido da integradora no perfil.");
  }
  export async function downloadProjectProposalPdf(_id, code) {
    pushCall("downloadProjectProposalPdf", { code });
    return { filename: "Proposta_" + code + ".pdf", size: 5120 };
  }
  export async function updateProjectGuidedFlow() {
    return structuredClone(window.__MOCK_FLOW__);
  }
  export class ApiResponseError extends Error {
    constructor(msg, status = 400, detail = null) {
      super(msg);
      this.status = status;
      this.detail = detail;
    }
  }
  export async function confirmEssItem() {
    return structuredClone(window.__MOCK_FLOW__);
  }
  export async function getProjectGuidedFlow() {
    return structuredClone(window.__MOCK_FLOW__);
  }
  export async function uploadGuidedFlowDocument() {
    return structuredClone(window.__MOCK_FLOW__);
  }
  export function resolveAssetUrl(path) {
    return path || "";
  }
`;

const mockHarness = `
  import React, { useState } from "react";
  import { createRoot } from "react-dom/client";
  import { DossierExportStep } from "./src/components/guided-flow/DossierExportStep";
  import { CommercialProposalTab } from "./src/components/proposal/CommercialProposalTab";
  import { FinalReviewStep } from "./src/components/guided-flow/FinalReviewStep";

  const params = new URLSearchParams(location.search);
  const mode = params.get("mode") || "full";
  const missingStart = params.get("missing") === "true";
  const hasOfficial = params.get("official") === "true";
  const hasOfficialForms = params.get("official_forms") === "true";

  const initialProject = {
    id: "p258",
    code: "AS-2026-0258",
    client_name: missingStart ? "" : "Ana Beatriz Oliveira",
    client_document: missingStart ? "" : "529.982.247-25",
    installation_address: "Av. Paulista, 1000 — São Paulo/SP",
    utility_company: "CPFL Paulista",
    connection_type: "Bifásico",
    system_power_kwp: 6.6,
    inverter_power_kw: 6.0,
    module_count: 12,
    module_power_wp: 550,
    inverter_model: "Growatt MIN 6000TL-X",
    uc_number: missingStart ? "" : "123456789",
    consumer_class: "Residencial",
    subgroup: "B1",
    homologation_config: {
      uc_number: missingStart ? "" : "123456789",
      consumer_class: "Residencial",
      subgroup: "B1",
    },
    attachments: [],
    consumption_history: [],
    sizing_details: {},
    versao: 3,
    updated_at: "2027-01-01T03:30:00Z",
  };

  const initialFlow = {
    project_id: "p258",
    project_code: "AS-2026-0258",
    utility_company: "CPFL Paulista",
    etapa_atual: "dossie",
    subetapa_atual: null,
    applicant_is_holder: false,
    credit_change_requested: false,
    revisao_distribuidora_pendente: false,
    maior_etapa_desbloqueada: 7,
    honest_status: { codigo: "estudo_exportavel", rotulo: "Estudo exportável — revisar antes do protocolo", tom: "warning" },
    manifesto: {
      identidade: {
        id: "cpfl_paulista",
        grupo: "CPFL",
        status_modulo: "estudo",
        normas: [{ codigo: "GED 15303", revisao: "v13.0" }],
        promessa_honesta: "Conferência técnica para estudo.",
      },
      escopo: { ligacoes_suportadas: ["Monofásico", "Bifásico", "Trifásico"], potencia_max_kw: 75 },
      protocolo: {
        canal_portal: "Projetos Particulares CPFL",
        portal_url: "https://example.invalid/cpfl",
        ordem_upload: ["Anexo E", "Memorial", "Unifilar"],
        passos_externos_integrador: ["Assinar e protocolar no portal."],
        procuracao_regra: "Exigida quando solicitante diferente do titular.",
        prazos_criticos: ["15 dias úteis"],
      },
      documentos: hasOfficial
        ? [
            {
              id: "anexo_e",
              nome_oficial: "Anexo E — Formulário Oficial",
              nome_arquivo_saida: "Anexo_E.docx",
              norma_ref: "GED 15303",
              status_template: "oficial_preenchido",
              assinatura_exigida: "Titular",
              nao_substitui: [],
              adapter_gerador: "access_form",
            },
          ]
        : [
            {
              id: "memorial",
              nome_oficial: "Memorial Descritivo Técnico",
              nome_arquivo_saida: "02_Memorial_Descritivo_Tecnico.pdf",
              norma_ref: "NBR 16690",
              status_template: "generico_estudo",
              assinatura_exigida: "RT",
              nao_substitui: [],
              adapter_gerador: "memorial",
            },
          ],
    },
    subetapas_avaliadas: [
      { id: "rateio", titulo: "Rateio", aplicavel: false, motivo_nao_aplicavel: "Autoconsumo local" },
    ],
    revisao_final: {
      estado_prontidao: "estudo_com_pendencias",
      rotulo_prontidao: "Estudo com pendências",
      total_erros_graves: 1,
      total_pendencias: 2,
      revisao_concluida: mode !== "review",
      apto_para_protocolo: false,
      bloqueado_exportacao_estudo: mode === "review",
      bloqueado_exportacao_pronto: true,
      artefatos_desatualizados: [],
      avisos_equipamentos: ["INMETRO do módulo não conferido automaticamente — aviso sem bloqueio de exportação."],
      pendencias: [
        {
          codigo: "ERR_UC_MISSING",
          severidade: "erro_grave",
          grupo_etapa: "Cliente / UC",
          titulo: "UC ausente",
          o_que_falta: "Informe a unidade consumidora antes de exportar.",
          por_que_exigido: "Identificação obrigatória na distribuidora.",
          norma_ref: "GED 15303",
          etapa_destino: "cliente_uc",
          subetapa_destino: null,
          campo_destino: "uc_number",
        },
        {
          codigo: "WARN_PHOTO",
          severidade: "aviso",
          grupo_etapa: "Documentos",
          titulo: "Foto complementar recomendada",
          o_que_falta: "Conferir se a foto do padrão está legível.",
          por_que_exigido: "Agiliza a vistoria.",
          norma_ref: "GED 15303",
          etapa_destino: "documentos_concessionaria",
          subetapa_destino: null,
          campo_destino: null,
        },
      ],
    },
    invalidation: { base_fingerprint: "fp-258", stale_artifacts: [] },
  };

  window.__MOCK_PROJECT__ = initialProject;
  window.__MOCK_FLOW__ = initialFlow;
  window.__API_CALLS__ = [];
  window.__MOCK_DOSSIER__ = {
    project_id: "p258",
    project_code: "AS-2026-0258",
    utility_company: "CPFL Paulista",
    utility_display_name: "CPFL Paulista",
    norm_code: "GED 15303 v13.0",
    uc_number: initialProject.uc_number,
    consumer_class: "Residencial",
    subgroup: "B1",
    latitude: "-23.561414",
    longitude: "-46.655881",
    remote_self_consumption: false,
    preview_watermark_applied: false,
    official_forms: hasOfficialForms ? { modality: "local" } : null,
    apto_para_protocolo: false,
    checklist_passed: 7,
    checklist_total: 9,
    package_files: [
      { filename: "01_Formulario_Solicitacao_Acesso.pdf", title: "Formulário de Solicitação de Acesso", note: "PDF", file_type: "PDF", status: "ready" },
      { filename: "02_Memorial_Descritivo_Tecnico.pdf", title: "Memorial Descritivo Técnico", note: "PDF", file_type: "PDF", status: "ready" },
    ],
    applicable_norms: ["ABNT NBR 16690:2019", "GED 15303 v13.0"],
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

  window.__MOCK_PROPOSAL__ = {
    project_id: "p258",
    project_versao: 3,
    proposal_title: "Sistema Solar Fotovoltaico 6,6 kWp",
    sales_consultant: missingStart ? "" : "Carlos Mendes",
    included_services: "Instalação completa, homologação e comissionamento.",
    exclusions: "Adequações civis e reforço estrutural.",
    price_adjustment: "Preço válido durante a validade da proposta.",
    installation_days: 30,
    workmanship_months: 12,
    validity_days: 15,
    commercial_notes: "Proposta sintética para teste automatizado.",
    base_cost_brl: 18000,
    margin_percent: 28,
    final_price_brl: 23040,
    price_entered: true,
    cash_discount_percent: 5,
    cash_price_brl: 21888,
    offer_cash: true,
    finance_months: 60,
    card_terms: "12x com juros da operadora",
    annual_generation_year1_kwh: 9240,
    simple_payback_label: "3,4 anos",
    cip_monthly_brl: 28.5,
    energy_inflation_annual_pct: 8,
    discount_rate_annual_pct: 10,
    simultaneity_pct: 30,
    system_losses_pct: 19,
    financing_options: [{ label: "60x", months: 60, monthly_rate_pct: 1.49, installment_brl: 583.4 }],
    cash_flow_25y: [],
    monthly_comparison: [],
    equipment_scope: [{ category: "Módulo", brand: "Canadian", model: "550 W", quantity: 12, warranty: "12 anos" }],
    export_warnings: ["INMETRO do módulo não conferido automaticamente — aviso sem bloqueio de exportação."],
    export_issues: missingStart ? ["Informe o consultor responsável pela proposta."] : [],
    branding: {
      company_display_name: "Solari Engenharia",
      primary_hex: "#0f172a",
      accent_hex: "#d97706",
      proposal_type: "detailed",
    },
  };

  function App() {
    const [project, setProject] = useState(initialProject);
    const [flow, setFlow] = useState(initialFlow);
    return (
      <main className="min-h-screen space-y-8 bg-[var(--canvas)] p-4 text-[var(--ink)]">
        <h1 className="text-lg font-bold">Editor de Documentos — Item 258</h1>
        {(mode === "full" || mode === "dossier") && (
          <DossierExportStep
            project={project}
            flow={flow}
            onNavigateEtapa={() => {}}
            onExportCompleted={async () => {}}
            onProjectUpdated={(updated) => setProject(updated)}
          />
        )}
        {(mode === "full" || mode === "proposal") && (
          <CommercialProposalTab
            project={project}
            onProjectUpdated={(updated) => setProject(updated)}
          />
        )}
        {(mode === "full" || mode === "review") && (
          <FinalReviewStep
            projectId={project.id}
            flow={flow}
            onFlowUpdated={(next) => setFlow(next)}
            onJumpToIssue={() => {}}
          />
        )}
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
        name: "document-editor-mocks",
        setup(b) {
          b.onResolve({ filter: /^(next\/link|next\/image|@\/lib\/api)$/ }, (args) => ({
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
            if (args.path === "next/image") {
              return {
                loader: "tsx",
                resolveDir: root,
                contents: `export default function Image({ fill, unoptimized, ...props }) { return <img {...props} style={fill ? { width: "100%", height: "100%", position: "absolute", inset: 0, ...props.style } : props.style} />; }`,
              };
            }
            return {
              loader: "ts",
              resolveDir: root,
              contents: mockApiSource,
            };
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
  const globalsCss = readFileSync(root + "src/app/globals.css", "utf8");
  const compiled = await compile(globalsCss, { base: root + "src/app", onDependency: () => {} });
  const uiFiles = readdirSync(root + "src/components/ui")
    .filter((f) => f.endsWith(".tsx"))
    .map((f) => `src/components/ui/${f}`);
  const files = [
    "tests/documentEditor.test.mjs",
    "src/components/guided-flow/DossierExportStep.tsx",
    "src/components/guided-flow/FinalReviewStep.tsx",
    "src/components/homologation/AbntDocumentPreviewModal.tsx",
    "src/components/homologation/abntDocumentPaperStyles.ts",
    "src/components/documents/InlineDocumentField.tsx",
    "src/components/documents/DocumentMissingFieldsBar.tsx",
    "src/components/project/ProjectAutosaveStatus.tsx",
    "src/components/proposal/ProposalDocumentEditor.tsx",
    "src/components/proposal/CommercialProposalTab.tsx",
    "src/components/proposal/ProposalTermsFields.tsx",
    "src/components/proposal/ContractPanel.tsx",
    "src/lib/documentEditorRules.ts",
    ...uiFiles,
  ];
  const tokens = new Set();
  for (const rel of files) {
    for (const part of readFileSync(root + rel, "utf8").split(/[\s'"`{}<>]+/)) {
      if (part) tokens.add(part);
    }
  }
  return tokensCss + "\n" + compiled.build(Array.from(tokens));
}

function relativeLuminance(rgb) {
  const [r, g, b] = rgb.match(/\d+/g).slice(0, 3).map((v) => {
    const c = Number(v) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(fg, bg) {
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

test("editor de documento A4 · fonte única, bloqueio nomeado, oficial travado, revisão separada, axe claro/escuro e mobile 320px", async () => {
  const evidenceDir = process.env.DOC_EDITOR_EVIDENCE_DIR || "";
  if (evidenceDir) mkdirSync(evidenceDir, { recursive: true });

  const [bundleJs, css] = await Promise.all([buildBundle(), compileCss()]);
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  const pageErrors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    page.setDefaultTimeout(10000);
    page.on("pageerror", (err) => pageErrors.push(err.message));
    await page.route("**/*", (route) =>
      route.fulfill({
        contentType: "text/html",
        body: '<!doctype html><html lang="pt-BR" data-theme="light"><head><meta charset="utf-8"><title>Document Editor Test</title></head><body><div id="root"></div></body></html>',
      }),
    );

    const mount = async (query, theme = "light", viewport = { width: 1280, height: 900 }) => {
      await page.setViewportSize(viewport);
      await page.goto(`http://localhost/?${query}`);
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await page.addStyleTag({ content: css });
      await page.addScriptTag({ content: bundleJs });
      await page.waitForFunction(() => Boolean(document.querySelector("h1")));
      await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      await page.waitForTimeout(100);
    };

    const runAxe = async (selector) => {
      await page.addScriptTag({ content: axeScript });
      return page.evaluate(async (sel) => {
        const target = document.querySelector(sel) || document.body;
        const res = await window.axe.run(target, {
          runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
        });
        return res.violations
          .filter((v) => v.impact === "critical" || v.impact === "serious")
          .map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map((n) => n.target.join(" ")) }));
      }, selector);
    };

    // 1. Edição no Memorial propaga para fonte única, Capa, Formulário, Procuração e Proposta A4
    await mount("mode=full", "light");
    await page.locator("#btn-open-abnt-preview").click();
    await page.locator("dialog[open]").waitFor();
    await page.locator("#abnt-tab-memorial").click();
    await page.locator("#doc-field-client_name").fill("Beatriz Ferreira Costa");
    await page.locator("#doc-field-uc_number").fill("9988776655");
    await page.locator("#doc-field-uc_number").blur();
    await page.waitForFunction(() =>
      (window.__API_CALLS__ || []).some((c) => c.type === "updateProject" && c.payload?.data?.uc_number === "9988776655"),
    );
    const updateCalls = await page.evaluate(() =>
      window.__API_CALLS__.filter((c) => c.type === "updateProject"),
    );
    assert.ok(updateCalls.length >= 1);
    assert.equal(updateCalls[0].payload.opts.draftMode, true);
    assert.equal(updateCalls[0].payload.opts.versaoBase, 3);
    const ucPatch = updateCalls.find((c) => c.payload?.data?.uc_number === "9988776655");
    assert.ok(ucPatch, "Patch de UC não foi enviado");
    assert.equal(ucPatch.payload.opts.draftMode, true);
    assert.equal(
      ucPatch.payload.opts.versaoBase,
      3 + updateCalls.indexOf(ucPatch),
    );
    await page.locator("#doc-modal-autosave-status").waitFor();
    assert.match((await page.locator("#doc-modal-autosave-status").textContent()) || "", /Salvo/i);

    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/editor_light_memorial.png`, fullPage: false });
    }

    // Propaga na Capa, Formulário de acesso e Procuração
    await page.locator("#abnt-tab-cover").click();
    const coverText = (await page.locator('[data-abnt-doc="cover"]').textContent()) || "";
    assert.match(coverText, /Beatriz Ferreira Costa/);
    assert.match(coverText, /9988776655/);

    await page.locator("#abnt-tab-access_form").click();
    assert.equal(await page.locator("#doc-field-client_name").inputValue(), "Beatriz Ferreira Costa");
    assert.equal(await page.locator("#doc-field-uc_number").inputValue(), "9988776655");

    await page.locator("#abnt-tab-procuracao").click();
    assert.equal(await page.locator("#doc-field-client_name").inputValue(), "Beatriz Ferreira Costa");
    assert.match((await page.locator('[data-abnt-doc="procuracao"]').textContent()) || "", /Beatriz Ferreira Costa/);

    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("dialog[open]"));

    // Propaga para o Editor A4 da Proposta Comercial
    await page.locator("#btn-open-proposal-editor").waitFor();
    await page.locator("#btn-open-proposal-editor").click();
    await page.locator("#proposal-doc-field-client_name").waitFor();
    assert.equal(await page.locator("#proposal-doc-field-client_name").inputValue(), "Beatriz Ferreira Costa");

    if (evidenceDir) {
      await page.locator('[data-abnt-doc="proposta"]').scrollIntoViewIfNeeded();
      await page.screenshot({ path: `${evidenceDir}/editor_light_proposal.png`, fullPage: false });
    }

    // Editar cliente + consultor na Proposta A4 propaga de volta para o Memorial
    await page.locator("#proposal-doc-field-client_name").fill("João Pedro Martins");
    await page.locator("#proposal-doc-field-sales_consultant").fill("Helena Rocha");
    await page.locator("#proposal-doc-field-sales_consultant").blur();
    await page.waitForFunction(() =>
      (window.__API_CALLS__ || []).some((c) => c.type === "updateProject" && c.payload?.data?.client_name === "João Pedro Martins"),
    );
    await page.waitForFunction(() =>
      (window.__API_CALLS__ || []).some((c) => c.type === "saveProjectProposalConfig" && c.payload?.payload?.sales_consultant === "Helena Rocha"),
    );
    await page.locator("#btn-open-abnt-preview").click();
    await page.locator("dialog[open]").waitFor();
    await page.locator("#abnt-tab-memorial").click();
    assert.equal(await page.locator("#doc-field-client_name").inputValue(), "João Pedro Martins");
    await page.keyboard.press("Escape");

    await page.waitForFunction(() => !document.querySelector("dialog[open]"));

    // O contrato consome a mesma revisão do editor, inclusive antes de vencer o debounce.
    await page.locator("#proposal-doc-field-included_services").fill("Montagem e vistoria em campo");
    assert.equal(await page.locator("#proposal-doc-field-included_services").inputValue(), "Montagem e vistoria em campo");
    await page.locator("#subtab-proposal-config").click();
    await page.locator("#contract-panel > summary").click();
    assert.match(await page.locator("#contract-panel").innerText(), /João Pedro Martins/);
    await page.locator("#contract-mode").selectOption("direct");
    await page.locator("#contract-installments").fill("6");
    await page.locator("#generate-contract").click();
    await page.getByText("Informe CNPJ válido da integradora no perfil.").waitFor();
    const [save, request] = await page.evaluate(() => window.__API_CALLS__
      .filter(c => ["saveProjectProposalConfig", "generateContractPdf"].includes(c.type)).slice(-2));
    assert.equal(save.type, "saveProjectProposalConfig");
    assert.equal(save.payload.payload.included_services, "Montagem e vistoria em campo");
    assert.equal(save.payload.payload.sales_consultant, "Helena Rocha");
    assert.equal(save.payload.payload.contract.installments, 6);
    assert.equal(request.type, "generateContractPdf");
    assert.equal(request.payload.version, save.payload.opts.versaoBase + 1);
    assert.equal(request.payload.kind, "contract");

    // Uma falha ao persistir o cadastro impede a emissão com os dados anteriores.
    await page.locator("#btn-open-proposal-editor").click();
    await page.evaluate(() => { window.__FAIL_CLIENT_SAVE__ = true; });
    await page.locator("#proposal-doc-field-client_name").fill("Alteração não salva");
    await page.locator("#subtab-proposal-config").click();
    await page.locator("#contract-panel > summary").click();
    assert.match(await page.locator("#contract-panel").innerText(), /Alteração não salva/);
    assert.equal(await page.locator("#contract-installments").inputValue(), "6");
    await page.locator("#generate-contract").click();
    await page.getByText(/Não foi possível salvar a alteração do editor/).waitFor();
    assert.equal(await page.evaluate(() => window.__API_CALLS__.filter(c => c.type === "generateContractPdf").length), 1);

    // 2. Tema escuro: papel sempre claro (>= 15:1) + axe zero critical/serious (Memorial e Proposta)
    await mount("mode=full", "dark");
    await page.locator("#btn-open-abnt-preview").click();
    await page.locator("dialog[open]").waitFor();
    await page.locator("#abnt-tab-memorial").click();
    const darkPaperColors = await page.evaluate(() => {
      const el = document.querySelector('[data-abnt-doc="memorial"]');
      const cs = getComputedStyle(el);
      return { bg: cs.backgroundColor, color: cs.color };
    });
    assert.equal(darkPaperColors.bg, "rgb(255, 255, 255)");
    assert.equal(darkPaperColors.color, "rgb(17, 17, 17)");
    assert.ok(contrastRatio(darkPaperColors.color, darkPaperColors.bg) >= 15);
    assert.deepEqual(await runAxe("dialog[open]"), [], "Violações axe no Memorial (dark)");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/editor_dark_memorial.png`, fullPage: false });
    }
    await page.keyboard.press("Escape");

    await page.locator("#btn-open-proposal-editor").waitFor();
    await page.locator("#btn-open-proposal-editor").click();
    await page.locator('[data-abnt-doc="proposta"]').waitFor();
    await page.locator('[data-abnt-doc="proposta"]').scrollIntoViewIfNeeded();
    assert.deepEqual(await runAxe("#tabpanel-proposal-editor"), [], "Violações axe na Proposta A4 (dark)");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/editor_dark_proposal.png`, fullPage: false });
    }

    // 3. Campos faltantes: atalho de navegação, bloqueio nomeando campo e erro acessível
    await mount("mode=full&missing=true", "light");
    await page.locator("#btn-open-abnt-preview").click();
    await page.locator("dialog[open]").waitFor();
    await page.locator("#abnt-tab-memorial").click();
    await page.locator('button[aria-label="Ir para campo faltante: Unidade consumidora (UC)"]').click();
    assert.equal(await page.evaluate(() => document.activeElement?.id), "doc-field-uc_number");

    await page.locator("#btn-abnt-preview-download").click();
    const alertText = (await page.locator('dialog[open] [role="alert"]').textContent()) || "";
    assert.match(alertText, /Unidade consumidora \(UC\)/);
    assert.match(alertText, /CPF \/ CNPJ/);
    assert.match(alertText, /Titular \/ Acessante/);
    assert.equal(await page.locator("#doc-field-client_name").getAttribute("aria-invalid"), "true");
    const describedBy = await page.locator("#doc-field-client_name").getAttribute("aria-describedby");
    assert.ok(describedBy && (await page.locator(`#${describedBy.split(" ")[0]}`).textContent())?.includes("Erro:"));
    assert.equal(await page.evaluate(() => document.activeElement?.id), "doc-field-client_name");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/editor_light_missing_fields.png`, fullPage: false });
    }
    assert.equal(
      await page.evaluate(() => window.__API_CALLS__.filter((c) => c.type === "downloadHomologationDocument").length),
      0,
    );

    // Preencher campos obrigatórios libera o download
    await page.locator("#doc-field-client_name").fill("Carlos Eduardo Lima");
    await page.locator("#doc-field-client_document").fill("529.982.247-25");
    await page.locator("#doc-field-uc_number").fill("44556677");
    await page.locator("#btn-abnt-preview-download").click();
    await page.waitForFunction(() =>
      (window.__API_CALLS__ || []).some((c) => c.type === "downloadHomologationDocument" && c.payload?.docKey === "memorial"),
    );
    await page.keyboard.press("Escape");

    // Bloqueio nomeado também na Proposta A4
    await page.locator("#btn-open-proposal-editor").waitFor();
    await page.locator("#btn-open-proposal-editor").click();
    await page.locator("#btn-proposal-editor-download").waitFor();
    await page.locator("#btn-proposal-editor-download").click();
    const propAlert = (await page.locator('#tabpanel-proposal-editor [role="alert"]').textContent()) || "";
    assert.match(propAlert, /Consultor responsável/);
    assert.equal(
      await page.evaluate(() => window.__API_CALLS__.filter((c) => c.type === "downloadProjectProposalPdf").length),
      0,
    );

    // 4. Modelo oficial travado: zero edição livre, apenas slots mapeados
    await mount("mode=dossier&official=true&official_forms=true", "dark");
    await page.locator("#btn-open-abnt-preview").click();
    await page.locator("dialog[open]").waitFor();
    await page.locator("#abnt-tab-access_form").click();
    const officialAudit = await page.evaluate(() => {
      const paper = document.querySelector('[data-abnt-doc="access_form"]');
      const inputs = Array.from(paper.querySelectorAll("input, select, textarea"));
      return {
        locked: paper.getAttribute("data-official-locked"),
        freeEdit: paper.getAttribute("data-free-edit"),
        editableNodes: paper.querySelectorAll("[contenteditable='true']").length,
        textareas: paper.querySelectorAll("textarea").length,
        allMapped: inputs.every((el) => Boolean(el.getAttribute("data-mapped-slot"))),
        mappedSlots: inputs.map((el) => el.getAttribute("data-mapped-slot")),
        btnLabel: document.querySelector("#btn-abnt-preview-download")?.textContent?.trim(),
      };
    });
    assert.equal(officialAudit.locked, "true");
    assert.equal(officialAudit.freeEdit, "false");
    assert.equal(officialAudit.editableNodes, 0);
    assert.equal(officialAudit.textareas, 0);
    assert.equal(officialAudit.allMapped, true);
    assert.deepEqual(
      officialAudit.mappedSlots,
      ["client_name", "client_document", "uc_number", "consumer_class", "subgroup", "installation_address"],
    );
    assert.equal(officialAudit.btnLabel, "Baixar formulário oficial");
    assert.deepEqual(await runAxe("dialog[open]"), [], "Violações axe no modelo oficial (dark)");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/editor_dark_official_locked.png`, fullPage: false });
    }
    await page.keyboard.press("Escape");

    // 5. FinalReviewStep separa bloqueios de avisos (INMETRO módulo)
    await mount("mode=review", "light");
    const blockersText = (await page.locator("#final-review-blockers").textContent()) || "";
    const warningsText = (await page.locator("#final-review-warnings").textContent()) || "";
    const equipmentWarnText = (await page.locator("#equipment-warnings").textContent()) || "";
    assert.match(blockersText, /UC ausente/);
    assert.doesNotMatch(blockersText, /INMETRO do módulo/);
    assert.match(warningsText, /Foto complementar recomendada/);
    assert.match(equipmentWarnText, /INMETRO do módulo/);
    assert.deepEqual(await runAxe("main"), [], "Violações axe na Revisão final (light)");

    // 6. Axe light no Memorial + Mobile 320px sem overflow horizontal
    await mount("mode=full", "light", { width: 320, height: 640 });
    await page.locator("#btn-open-abnt-preview").click();
    await page.locator("dialog[open]").waitFor();
    await page.locator("#abnt-tab-memorial").click();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 2, `Overflow horizontal em 320px no editor: +${overflow}px`);
    assert.deepEqual(await runAxe("dialog[open]"), [], "Violações axe no Memorial (light 320px)");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/editor_mobile_320.png`, fullPage: false });
    }

    assert.deepEqual(pageErrors, [], `Erros de runtime: ${JSON.stringify(pageErrors)}`);
  } finally {
    await browser.close();
  }
});
