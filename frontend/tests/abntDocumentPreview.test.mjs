import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import { compile } from "@tailwindcss/node";

const root = fileURLToPath(new URL("../", import.meta.url));
const axeScript = readFileSync(root + "node_modules/axe-core/axe.min.js", "utf8");
const tokensCss = readFileSync(root + "src/app/tokens.css", "utf8");

const mockApiSource = `
  export async function getProjectHomologation() { return window.__MOCK_DOSSIER__; }
  export async function updateProject(_id, data) {
    const base = window.__MOCK_PROJECT__ || {};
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
    if (window.__MOCK_DOSSIER__) {
      window.__MOCK_DOSSIER__ = {
        ...window.__MOCK_DOSSIER__,
        uc_number: next.uc_number ?? window.__MOCK_DOSSIER__.uc_number,
        consumer_class: next.consumer_class ?? window.__MOCK_DOSSIER__.consumer_class,
        subgroup: next.subgroup ?? window.__MOCK_DOSSIER__.subgroup,
      };
    }
    return next;
  }
  export async function downloadHomologationDocument() { return { filename: "02_Memorial_Descritivo_AS-2026-0099.pdf", size: 4096 }; }
  export async function downloadHomologationUnifiedPdf() { return { filename: "Dossie_Unificado.pdf", size: 8192 }; }
  export async function downloadHomologationZip() { return { filename: "Dossie.zip", size: 16384 }; }
`;

const mockHarness = `
  import React from "react";
  import { createRoot } from "react-dom/client";
  import { DossierExportStep } from "./src/components/guided-flow/DossierExportStep";

  const params = new URLSearchParams(location.search);
  const applicantIsHolder = params.get("holder") !== "false";
  const watermarked = params.get("watermark") === "true";
  const hasOfficial = params.get("official") === "true";
  const hasOfficialForms = params.get("official_forms") === "true";

  const project = {
    id: "p1",
    code: "AS-2026-0099",
    client_name: "Cliente Residencial Sintético",
    client_document: "000.000.000-00",
    installation_address: "Rua Modelo, 250 — São Paulo/SP",
    utility_company: "Enel SP",
    connection_type: "Bifásico",
    system_power_kwp: 5.5,
    inverter_power_kw: 5.0,
    module_count: 10,
    module_power_wp: 550,
    inverter_model: "Growatt MIN 5000TL-X",
    attachments: [],
    consumption_history: [],
    sizing_details: {},
    versao: 2,
  };
  window.__MOCK_PROJECT__ = project;

  const flow = {
    project_id: "p1",
    project_code: "AS-2026-0099",
    utility_company: "Enel SP",
    etapa_atual: "dossie",
    subetapa_atual: null,
    applicant_is_holder: applicantIsHolder,
    credit_change_requested: false,
    revisao_distribuidora_pendente: false,
    maior_etapa_desbloqueada: 7,
    honest_status: { codigo: "estudo_exportavel", rotulo: "Estudo exportável — não pronto para protocolo", tom: "warning" },
    manifesto: {
      identidade: {
        id: "enel_sp",
        grupo: "Enel",
        status_modulo: "estudo",
        normas: [{ codigo: "GRI-EDBR-CNC-GRI-0005", revisao: "Rev. 05" }],
        promessa_honesta: "Conferência técnica para estudo.",
      },
      escopo: { ligacoes_suportadas: ["Bifásico", "Trifásico"], potencia_max_kw: 75 },
      protocolo: {
        canal_portal: "Portal GD Enel",
        portal_url: "https://example.invalid/portal",
        ordem_upload: ["Formulário", "Memorial", "Unifilar"],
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
      total_erros_graves: 0,
      total_pendencias: 1,
      revisao_concluida: true,
      apto_para_protocolo: false,
      bloqueado_exportacao_estudo: false,
      bloqueado_exportacao_pronto: true,
      artefatos_desatualizados: [],
      pendencias: [],
    },
    invalidation: { base_fingerprint: "fp-abnt", stale_artifacts: [] },
  };

  window.__MOCK_DOSSIER__ = {
    project_id: "p1",
    project_code: "AS-2026-0099",
    utility_company: "Enel SP",
    utility_display_name: "Enel Distribuição São Paulo",
    norm_code: "GRI-EDBR-CNC-GRI-0005",
    uc_number: "987654321",
    consumer_class: "Residencial",
    subgroup: "B1",
    latitude: "-23.550520",
    longitude: "-46.633308",
    remote_self_consumption: false,
    preview_watermark_applied: watermarked,
    official_forms: hasOfficialForms ? { modality: "local" } : null,
    apto_para_protocolo: false,
    checklist_passed: 7,
    checklist_total: 9,
    package_files: watermarked
      ? []
      : [
          { filename: "01_Formulario_Solicitacao_Acesso.pdf", title: "Formulário de Solicitação de Acesso", note: "PDF ABNT", file_type: "PDF", status: "ready" },
          { filename: "02_Memorial_Descritivo_Tecnico.pdf", title: "Memorial Descritivo Técnico", note: "PDF ABNT 4 págs", file_type: "PDF", status: "ready" },
        ],
    applicable_norms: watermarked ? [] : ["ABNT NBR 16690:2019", "ABNT NBR 5410:2004"],
    calculations: {
      voltage_label: "220/127 V",
      entrance_breaker_a: 63,
      available_power_kw: 13.86,
      inverter_power_kw: 5.0,
      power_within_limit: true,
      dc_formula_text: watermarked ? "PRÉVIA — memória detalhada liberada após vincular o direito do projeto." : "ΔV_CC = 0,84% (≤ 3%)",
      ac_formula_text: watermarked ? "PRÉVIA — memória detalhada liberada após vincular o direito do projeto." : "ΔV_CA = 1,12% (≤ 2%)",
      ac_breaker_specification: watermarked ? "PRÉVIA" : "Disjuntor bipolar 32 A curva C",
      dps_specification: watermarked ? "PRÉVIA" : "DPS Classe II 275 V / 45 kA",
      grounding_specification: watermarked ? "PRÉVIA" : "BEP existente — condutor PE 6 mm²",
    },
  };

  createRoot(document.getElementById("root")).render(
    <main className="min-h-screen bg-[var(--canvas)] p-4 text-[var(--ink)]">
      <h1 className="sr-only">Dossiê</h1>
      <DossierExportStep
        project={project}
        flow={flow}
        onNavigateEtapa={() => {}}
        onExportCompleted={async () => {}}
      />
    </main>,
  );
`;

async function buildBundle() {
  const result = await build({
    stdin: { contents: mockHarness, loader: "tsx", resolveDir: root },
    plugins: [
      {
        name: "abnt-preview-mocks",
        setup(b) {
          b.onResolve({ filter: /^@\/lib\/api$/ }, (args) => ({
            path: args.path,
            namespace: "mock",
          }));
          b.onLoad({ filter: /.*/, namespace: "mock" }, () => ({
            loader: "ts",
            resolveDir: root,
            contents: mockApiSource,
          }));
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
  const files = [
    "tests/abntDocumentPreview.test.mjs",
    "src/components/guided-flow/DossierExportStep.tsx",
    "src/components/homologation/AbntDocumentPreviewModal.tsx",
    "src/components/homologation/abntDocumentPaperStyles.ts",
    "src/components/documents/InlineDocumentField.tsx",
    "src/components/documents/DocumentMissingFieldsBar.tsx",
    "src/components/project/ProjectAutosaveStatus.tsx",
    "src/lib/documentEditorRules.ts",
    "src/components/ui/dialog.tsx",
    "src/components/ui/button.tsx",
    "src/components/ui/badge.tsx",
    "src/components/ui/card.tsx",
    "src/components/ui/checkbox.tsx",
    "src/components/ui/status-alert.tsx",
    "src/components/ui/table.tsx",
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

test("prévia documental ABNT · papel sempre claro em claro/escuro, teclado, marca d'água, oficial intocável, axe e reflow", async () => {
  const evidenceDir = process.env.ABNT_EVIDENCE_DIR || "";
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
        body: '<!doctype html><html lang="pt-BR" data-theme="light"><head><meta charset="utf-8"><title>ABNT Preview Test</title></head><body><div id="root"></div></body></html>',
      }),
    );

    const openPreview = async (query, theme = "light", viewport = { width: 1280, height: 900 }) => {
      await page.setViewportSize(viewport);
      await page.goto(`http://localhost/?${query}`);
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await page.addStyleTag({ content: css });
      await page.addScriptTag({ content: bundleJs });
      const trigger = page.locator("#btn-open-abnt-preview");
      await trigger.waitFor();
      await trigger.click();
      await page.locator("dialog[open]").waitFor();
      await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      await page.waitForTimeout(80);
    };

    // 1. Light & dark modes: always-white paper, crisp ink, AAA contrast, axe-core 0 critical/serious
    for (const theme of ["light", "dark"]) {
      await openPreview("holder=false", theme);
      const paperColors = await page.evaluate(() => {
        const paper = document.querySelector("[data-abnt-doc]");
        const cs = getComputedStyle(paper);
        return { bg: cs.backgroundColor, color: cs.color, colorScheme: cs.colorScheme };
      });
      assert.equal(paperColors.bg, "rgb(255, 255, 255)", `Papel não está branco no tema ${theme}`);
      assert.equal(paperColors.color, "rgb(17, 17, 17)", `Texto do papel não está grafite/preto no tema ${theme}`);
      assert.ok(contrastRatio(paperColors.color, paperColors.bg) >= 15, "Contraste do papel ABNT < 15:1");

      if (evidenceDir) {
        await page.screenshot({ path: `${evidenceDir}/preview_${theme}_cover.png`, fullPage: false });
      }
      const coverDialogText = (await page.locator("dialog[open]").textContent()) || "";
      assert.match(coverDialogText, /Prévia resumida/);
      assert.match(coverDialogText, /inspirado na ABNT/);
      assert.doesNotMatch(coverDialogText, /NBR 14724/);
      assert.doesNotMatch(coverDialogText, /Baixar PDF ABNT/);
      assert.equal(await page.locator("#btn-abnt-preview-download").count(), 0);

      // Keyboard navigation across tabs (ArrowRight -> memorial, End -> procuracao)
      const tabCover = page.locator("#abnt-tab-cover");
      await tabCover.focus();
      await page.keyboard.press("ArrowRight");
      assert.equal(await page.evaluate(() => document.activeElement?.id), "abnt-tab-memorial");
      assert.equal(await page.locator('[data-abnt-doc="memorial"]').count(), 1);
      const memTabText = (await page.locator('[data-abnt-doc="memorial"]').textContent()) || "";
      assert.match(memTabText, /seções 1–4/);
      assert.match(memTabText, /11 seções/);
      assert.equal(
        ((await page.locator("#btn-abnt-preview-download").textContent()) || "").trim(),
        "Baixar PDF",
      );
      if (evidenceDir) {
        await page.screenshot({ path: `${evidenceDir}/preview_${theme}_memorial.png`, fullPage: false });
      }

      await page.keyboard.press("End");
      assert.equal(await page.evaluate(() => document.activeElement?.id), "abnt-tab-procuracao");
      assert.equal(await page.locator('[data-abnt-doc="procuracao"]').count(), 1);
      if (evidenceDir && theme === "dark") {
        await page.screenshot({ path: `${evidenceDir}/preview_${theme}_procuracao.png`, fullPage: false });
      }

      await page.keyboard.press("Home");
      assert.equal(await page.evaluate(() => document.activeElement?.id), "abnt-tab-cover");

      // axe-core WCAG 2.2 AA
      await page.addScriptTag({ content: axeScript });
      const severe = await page.evaluate(async () => {
        const res = await window.axe.run(document.querySelector("dialog[open]"), {
          runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
        });
        return res.violations
          .filter((v) => v.impact === "critical" || v.impact === "serious")
          .map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map((n) => n.target.join(" ")) }));
      });
      assert.deepEqual(severe, [], `Violações axe no modal ABNT (${theme}): ${JSON.stringify(severe)}`);

      // Escape closes modal and restores focus to trigger
      await page.keyboard.press("Escape");
      await page.waitForFunction(() => !document.querySelector("dialog[open]"));
      assert.equal(await page.evaluate(() => document.activeElement?.id), "btn-open-abnt-preview");
    }

    // 2. applicant_is_holder = true hides Procuração tab; non-official access_form says "Baixar PDF"
    await openPreview("holder=true", "light");
    assert.equal(await page.locator("#abnt-tab-procuracao").count(), 0);
    await page.locator("#abnt-tab-access_form").click();
    assert.equal(
      ((await page.locator("#btn-abnt-preview-download").textContent()) || "").trim(),
      "Baixar PDF",
    );
    await page.keyboard.press("Escape");

    // 3. watermarked preview displays degradation notice without inventing stripped formulas
    await openPreview("holder=true&watermark=true", "dark");
    await page.locator("#abnt-tab-memorial").click();
    const memorialText = await page.locator('[data-abnt-doc="memorial"]').textContent();
    assert.match(memorialText || "", /marca d'água/i);
    assert.match(memorialText || "", /PRÉVIA/i);
    assert.doesNotMatch(memorialText || "", /ΔV_CC/);
    await page.keyboard.press("Escape");

    // 4a. Official access_form template only (memorial stays AutoSolar PDF)
    await openPreview("holder=true&official=true", "light");
    const dialogText = await page.locator("dialog[open]").textContent();
    assert.match(dialogText || "", /Modelos oficiais intocáveis/i);
    await page.locator("#abnt-tab-access_form").click();
    assert.match((await page.locator('[data-abnt-doc="access_form"]').textContent()) || "", /não reformata/i);
    const officialAccessBtn = ((await page.locator("#btn-abnt-preview-download").textContent()) || "").trim();
    assert.equal(officialAccessBtn, "Baixar formulário oficial");
    assert.doesNotMatch(officialAccessBtn, /ABNT/i);
    await page.locator("#abnt-tab-memorial").click();
    assert.equal(
      ((await page.locator("#btn-abnt-preview-download").textContent()) || "").trim(),
      "Baixar PDF",
    );
    await page.keyboard.press("Escape");

    // 4b. Full official_forms dossier labels both access_form and memorial as official
    await openPreview("holder=true&official=true&official_forms=true", "light");
    await page.locator("#abnt-tab-access_form").click();
    const btnAccessOfficial = ((await page.locator("#btn-abnt-preview-download").textContent()) || "").trim();
    assert.equal(btnAccessOfficial, "Baixar formulário oficial");
    assert.doesNotMatch(btnAccessOfficial, /ABNT/i);
    await page.locator("#abnt-tab-memorial").click();
    const btnMemorialOfficial = ((await page.locator("#btn-abnt-preview-download").textContent()) || "").trim();
    assert.equal(btnMemorialOfficial, "Baixar documento oficial");
    assert.doesNotMatch(btnMemorialOfficial, /ABNT/i);
    assert.match(
      (await page.locator('[data-abnt-doc="memorial"]').textContent()) || "",
      /não reformata/i,
    );
    await page.keyboard.press("Escape");

    // 5. 320px reflow check
    await openPreview("holder=false", "light", { width: 320, height: 640 });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 2, `Overflow horizontal em 320px: +${overflow}px`);

    assert.deepEqual(pageErrors, [], `Erros de runtime: ${JSON.stringify(pageErrors)}`);
    // Verifica isolamento always-light no mapa Tailwind do papel
    const paperStylesSrc = readFileSync(
      root + "src/components/homologation/abntDocumentPaperStyles.ts",
      "utf8",
    );
    assert.match(paperStylesSrc, /\[color-scheme:only_light\]/);
  } finally {
    await browser.close();
  }
});
