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

const mockApiSource = `
  export async function getDiagramEditor() {
    window.__DIAGRAM_CALLS__ = window.__DIAGRAM_CALLS__ || [];
    window.__DIAGRAM_CALLS__.push({ type: "getDiagramEditor" });
    return structuredClone(window.__MOCK_MANIFEST__);
  }
  export async function getDiagramRevision(_manifest, revision) {
    window.__DIAGRAM_CALLS__.push({ type: "getDiagramRevision", revision });
    return {};
  }
  export async function renderDiagramEdit(manifest, _options, edits, save) {
    window.__DIAGRAM_CALLS__.push({ type: "renderDiagramEdit", edits: structuredClone(edits), save });
    const next = structuredClone(manifest);
    next.overrides_ativos = structuredClone(edits);
    if (save) next.revisao = (manifest.revisao || 1) + 1;
    for (const [zoneId, edit] of Object.entries(edits || {})) {
      if (edit && edit.ativo === true && !next.zones.some((z) => z.zone_id === zoneId)) {
        const slot = next.insert_slots.find((s) => s.zone_type === zoneId);
        next.zones.push({
          zone_id: zoneId,
          zone_type: zoneId,
          label: (slot ? slot.label.replace(/^\\+\\s*/, "") : zoneId),
          group: "complementos",
          bbox: { x: 0.35, y: 0.35, w: 0.14, h: 0.14 },
          z_index: 5,
          state: "ativo",
          removable: true,
          locked_by_norm: false,
          required_fields: [],
          values: { descricao: "Especificação técnica de teste" },
          fields_schema: [
            { key: "descricao", label: "Descrição", type: "text", options: [], max_length: 80 },
          ],
        });
        next.insert_slots = next.insert_slots.filter((s) => s.zone_type !== zoneId);
      }
    }
    return next;
  }
`;

const mockHarness = `
  import React, { useState } from "react";
  import { createRoot } from "react-dom/client";
  import { DiagramBoard } from "./src/components/cad/DiagramBoard";

  const svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 594">',
    '<rect width="840" height="594" fill="#ffffff" stroke="#11182b" stroke-width="3"/>',
    '<rect x="24" y="24" width="792" height="546" fill="none" stroke="#11182b" stroke-width="1.5"/>',
    '<line x1="120" y1="290" x2="720" y2="290" stroke="#11182b" stroke-width="3"/>',
    '<rect x="140" y="230" width="120" height="120" fill="#f8fafc" stroke="#11182b" stroke-width="2"/>',
    '<text x="200" y="295" text-anchor="middle" font-family="sans-serif" font-size="18" fill="#11182b">MODULOS</text>',
    '<rect x="380" y="230" width="110" height="120" fill="#f8fafc" stroke="#11182b" stroke-width="2"/>',
    '<text x="435" y="295" text-anchor="middle" font-family="sans-serif" font-size="18" fill="#11182b">INVERSOR</text>',
    '<rect x="610" y="230" width="110" height="120" fill="#f8fafc" stroke="#11182b" stroke-width="2"/>',
    '<text x="665" y="295" text-anchor="middle" font-family="sans-serif" font-size="18" fill="#11182b">REDE</text>',
    '<rect x="520" y="470" width="296" height="100" fill="#ffffff" stroke="#11182b" stroke-width="1.5"/>',
    '<text x="536" y="502" font-family="sans-serif" font-size="14" font-weight="bold" fill="#11182b">CARIMBO AS-2026-0300 · A3</text>',
    '<text x="536" y="528" font-family="sans-serif" font-size="12" fill="#4b5568">Microgeracao Solar Fotovoltaica 6,6 kWp</text>',
    '</svg>',
  ].join("");

  window.__DIAGRAM_CALLS__ = [];
  window.__MOCK_MANIFEST__ = {
    schema_version: 1,
    revisao: 2,
    variante: "energisa_mono",
    projeto_id: "p300",
    project_versao: 4,
    concessionaria_slug: "energisa_ms",
    modelo_id: "unifilar_a3",
    origem_layout: "conforme_texto_norma",
    personalizado: false,
    preview_watermark_applied: false,
    canvas: {
      formato: "A3",
      orientacao: "paisagem",
      width_mm: 420,
      height_mm: 297,
      aspect_ratio: 1.414,
      dxf_version: "R2010",
      entity_count: 142,
    },
    capabilities: { permite_string_box_cc: true, permite_dr: true, permite_blocos_livres: true },
    zones: [
      {
        zone_id: "inversor",
        zone_type: "inversor",
        label: "Inversor solar",
        group: "equipamentos",
        bbox: { x: 0.45, y: 0.38, w: 0.14, h: 0.21 },
        z_index: 1,
        state: "ativo",
        removable: false,
        locked_by_norm: false,
        required_fields: ["modelo"],
        values: { modelo: "Growatt MIN 6000TL-X" },
        fields_schema: [
          { key: "modelo", label: "Modelo do inversor", type: "text", options: [], max_length: 60 },
        ],
      },
      {
        zone_id: "nota_norma",
        zone_type: "nota_norma",
        label: "Nota normativa obrigatória",
        group: "documentacao",
        bbox: { x: 0.04, y: 0.78, w: 0.35, h: 0.14 },
        z_index: 2,
        state: "ativo",
        removable: false,
        locked_by_norm: true,
        required_fields: ["texto"],
        values: { texto: "Sistema conectado conforme ABNT NBR 16690." },
        fields_schema: [
          { key: "texto", label: "Texto normativo", type: "text", options: [], max_length: 120 },
        ],
      },
    ],
    insert_slots: [
      {
        slot_id: "slot_string_box_cc",
        zone_type: "string_box_cc",
        label: "+ String Box CC",
        anchor: { x: 0.38, y: 0.49 },
        default_position_option: "lado_cc",
        allowed_positions: ["lado_cc"],
      },
      {
        slot_id: "slot_chave_topo",
        zone_type: "chave_seccionadora_ca",
        label: "+ Chave seccionadora CA",
        anchor: { x: 0.63, y: 0.1 },
        default_position_option: "lado_ca",
        allowed_positions: ["lado_ca"],
      },
      {
        slot_id: "slot_nota_extra",
        zone_type: "bloco_nota_extra",
        label: "+ Nota extra",
        anchor: { x: 0.51, y: 0.92 },
        default_position_option: "rodape",
        allowed_positions: ["rodape"],
      },
    ],
    preview: { format: "svg", data: svg },
    alertas_normativos: ["Confira a seção mínima dos condutores antes do protocolo."],
    overrides_ativos: {},
  };

  function App() {
    const [open, setOpen] = useState(true);
    return (
      <main className="min-h-screen bg-[var(--surface-subtle)] p-4 text-[var(--ink)]">
        <button id="reopen-board" type="button" onClick={() => setOpen(true)}>Reabrir</button>
        {open && (
          <DiagramBoard
            projectId="p300"
            filename="Unifilar_AS-2026-0300.dxf"
            options={{}}
            onClose={() => setOpen(false)}
            onSaved={() => {}}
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
        name: "diagram-board-mocks",
        setup(b) {
          b.onResolve({ filter: /^(next\/image|next\/link|@\/lib\/api)$/ }, (args) => ({
            path: args.path,
            namespace: "mock",
          }));
          b.onLoad({ filter: /.*/, namespace: "mock" }, (args) => {
            if (args.path === "next/image") {
              return {
                loader: "tsx",
                resolveDir: root,
                contents: `export default function Image({ fill, unoptimized, ...props }) { return <img {...props} style={fill ? { width: "100%", height: "100%", position: "absolute", inset: 0, ...props.style } : props.style} />; }`,
              };
            }
            if (args.path === "next/link") {
              return {
                loader: "tsx",
                resolveDir: root,
                contents: `export default function Link({ href, ...props }) { return <a href={href} {...props} />; }`,
              };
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
  const globalsCss = readFileSync(root + "src/app/globals.css", "utf8");
  const compiled = await compile(globalsCss, { base: root + "src/app", onDependency: () => {} });
  const uiFiles = readdirSync(root + "src/components/ui")
    .filter((f) => f.endsWith(".tsx"))
    .map((f) => `src/components/ui/${f}`);
  const files = [
    "tests/diagramBoard.test.mjs",
    "src/components/cad/DiagramBoard.tsx",
    "src/components/cad/DiagramViewport.tsx",
    "src/components/project/PreviewWatermarkOverlay.tsx",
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

test("DiagramBoard · alvos de toque >= 44px, papel sempre claro, teclado/foco, axe claro/escuro e mobile 320px", async () => {
  const evidenceDir = process.env.DIAGRAM_BOARD_EVIDENCE_DIR || "";
  if (evidenceDir) mkdirSync(evidenceDir, { recursive: true });

  const [bundleJs, css] = await Promise.all([buildBundle(), compileCss()]);
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  const pageErrors = [];
  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, hasTouch: true });
    const page = await context.newPage();
    page.setDefaultTimeout(10000);
    page.on("pageerror", (err) => pageErrors.push(err.message));
    await page.route("**/*", (route) =>
      route.fulfill({
        contentType: "text/html",
        body: '<!doctype html><html lang="pt-BR" data-theme="light"><head><meta charset="utf-8"><title>DiagramBoard Test</title></head><body><div id="root"></div></body></html>',
      }),
    );

    const mount = async (theme = "light", viewport = { width: 1280, height: 900 }) => {
      await page.setViewportSize(viewport);
      await page.goto("http://localhost/");
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await page.addStyleTag({ content: css });
      await page.addScriptTag({ content: bundleJs });
      await page.locator('[data-insert-slot="slot_string_box_cc"]').waitFor();
      await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      await page.waitForTimeout(80);
    };

    const runAxe = async () => {
      await page.addScriptTag({ content: axeScript });
      return page.evaluate(async () => {
        const res = await window.axe.run(document.querySelector("dialog[open]"), {
          runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
        });
        return res.violations
          .filter((v) => v.impact === "critical" || v.impact === "serious")
          .map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map((n) => n.target.join(" ")) }));
      });
    };

    const verifyTargetsAndPaper = async (themeLabel) => {
      const report = await page.evaluate(() => {
        const paper = document.querySelector('[data-document-paper="true"]');
        const paperRect = paper.getBoundingClientRect();
        const paperCs = getComputedStyle(paper);

        const canvasSlots = Array.from(document.querySelectorAll("[data-insert-slot]")).map((btn) => {
          const b = btn.getBoundingClientRect();
          const dot = btn.querySelector("[data-slot-dot]");
          const d = dot.getBoundingClientRect();
          const dCs = getComputedStyle(dot);
          return {
            id: btn.getAttribute("data-insert-slot"),
            w: b.width,
            h: b.height,
            dotW: d.width,
            dotH: d.height,
            dx: Math.abs(d.left + d.width / 2 - (b.left + b.width / 2)),
            dy: Math.abs(d.top + d.height / 2 - (b.top + b.height / 2)),
            dotBg: dCs.backgroundColor,
            dotColor: dCs.color,
          };
        });

        const regionSlots = Array.from(document.querySelectorAll("[data-region-slot]")).map((btn) => {
          const b = btn.getBoundingClientRect();
          return { id: btn.getAttribute("data-region-slot"), w: b.width, h: b.height };
        });

        return {
          paperBg: paperCs.backgroundColor,
          paperColor: paperCs.color,
          paperScheme: paperCs.colorScheme,
          paperRatio: paperRect.width / paperRect.height,
          canvasSlots,
          regionSlots,
        };
      });

      assert.equal(report.paperBg, "rgb(255, 255, 255)", `Papel não está branco em ${themeLabel}`);
      assert.equal(report.paperColor, "rgb(17, 24, 43)", `Tinta do papel incorreta em ${themeLabel}`);
      assert.match(report.paperScheme, /^(light only|only light)$/, `color-scheme incorreto no papel em ${themeLabel}: ${report.paperScheme}`);
      assert.ok(Math.abs(report.paperRatio - 1.414) < 0.05, `Proporção da prancha alterada em ${themeLabel}: ${report.paperRatio}`);

      assert.equal(report.canvasSlots.length, 3);
      for (const slot of report.canvasSlots) {
        assert.ok(slot.w >= 44 && slot.h >= 44, `Slot canvas ${slot.id} menor que 44px em ${themeLabel}: ${slot.w}x${slot.h}`);
        assert.ok(slot.dotW <= 30 && slot.dotH <= 30, `Marcador visual ${slot.id} grande demais: ${slot.dotW}x${slot.dotH}`);
        assert.ok(slot.dx <= 1 && slot.dy <= 1, `Marcador visual ${slot.id} desalinhado do centro: dx=${slot.dx}, dy=${slot.dy}`);
        assert.equal(slot.dotBg, "rgb(231, 244, 238)", `Cor de fundo do marcador mudou em ${themeLabel}`);
        assert.equal(slot.dotColor, "rgb(7, 99, 74)", `Cor do ícone do marcador mudou em ${themeLabel}`);
        assert.ok(contrastRatio(slot.dotColor, slot.dotBg) >= 4.5, `Contraste < 4.5:1 no marcador ${slot.id}`);
      }

      assert.equal(report.regionSlots.length, 3);
      for (const slot of report.regionSlots) {
        assert.ok(slot.w >= 44 && slot.h >= 44, `Slot lateral ${slot.id} menor que 44px em ${themeLabel}: ${slot.w}x${slot.h}`);
      }
    };

    // 1. Desktop claro: alvos >= 44px, papel sempre claro, axe limpo
    await mount("light", { width: 1280, height: 900 });
    await verifyTargetsAndPaper("light desktop");
    assert.deepEqual(await runAxe(), [], "Violações axe no DiagramBoard (light desktop)");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/board_light_desktop.png`, fullPage: false });
    }

    // 2. Desktop escuro: papel sempre claro, cores do slot idênticas, foco visível + tooltip + axe limpo
    await mount("dark", { width: 1280, height: 900 });
    await verifyTargetsAndPaper("dark desktop");
    assert.deepEqual(await runAxe(), [], "Violações axe no DiagramBoard (dark desktop)");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/board_dark_desktop.png`, fullPage: false });
    }

    // Foco por teclado no slot do topo (tooltip abre para baixo sem cortar)
    const topSlot = page.locator('[data-insert-slot="slot_chave_topo"]');
    await topSlot.focus();
    // Aciona :focus-visible via navegação real de teclado
    await page.keyboard.press("Tab");
    await page.keyboard.press("Shift+Tab");
    const focusInfo = await page.evaluate(() => {
      const btn = document.activeElement;
      const cs = getComputedStyle(btn);
      const tip = btn.querySelector("span:not([data-slot-dot])");
      const tipCs = tip ? getComputedStyle(tip) : null;
      return {
        id: btn.getAttribute("data-insert-slot"),
        outlineWidth: cs.outlineWidth,
        outlineStyle: cs.outlineStyle,
        outlineColor: cs.outlineColor,
        tipDisplay: tipCs?.display,
        tipClass: tip?.className || "",
      };
    });
    assert.equal(focusInfo.id, "slot_chave_topo");
    assert.notEqual(focusInfo.outlineWidth, "0px");
    assert.notEqual(focusInfo.outlineStyle, "none");
    assert.equal(focusInfo.outlineColor, "rgb(17, 24, 43)");
    assert.ok(contrastRatio(focusInfo.outlineColor, "rgb(255, 255, 255)") >= 15);
    assert.equal(focusInfo.tipDisplay, "block");
    assert.match(focusInfo.tipClass, /top-full/);
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/board_dark_slot_focus.png`, fullPage: false });
    }

    // Toggle "Pontos de inserção" esconde e reexibe os slots
    const toggleBtn = page.getByRole("button", { name: "Pontos de inserção" });
    await toggleBtn.click();
    assert.equal(await toggleBtn.getAttribute("aria-pressed"), "false");
    assert.equal(await page.locator("[data-insert-slot]").count(), 0);
    await toggleBtn.click();
    assert.equal(await toggleBtn.getAttribute("aria-pressed"), "true");
    assert.equal(await page.locator("[data-insert-slot]").count(), 3);

    // Pressionar Enter num slot abre o Inspector, aciona renderDiagramEdit e move o foco
    const centerSlot = page.locator('[data-insert-slot="slot_string_box_cc"]');
    await centerSlot.focus();
    await page.keyboard.press("Enter");
    await page.getByRole("heading", { name: "String Box CC" }).waitFor();
    await page.waitForFunction(() => (window.__DIAGRAM_CALLS__ || []).some((c) => c.type === "renderDiagramEdit"));
    await page.waitForTimeout(80);
    const activeInInspector = await page.evaluate(() => Boolean(document.activeElement?.closest("aside")));
    assert.equal(activeInInspector, true, "Foco não moveu para o painel Inspector após inserir slot");
    assert.deepEqual(await runAxe(), [], "Violações axe no Inspector (dark desktop)");

    // Escape com alterações não salvas abre ConfirmDialog de descarte
    await page.keyboard.press("Escape");
    await page.getByText("Descartar alterações não salvas?").waitFor();
    await page.getByRole("button", { name: "Continuar editando" }).click();
    await page.waitForFunction(() => document.querySelectorAll("dialog[open]").length === 1);

    // 3. Mobile 320x640 (touch): alvos >= 44px, zero overflow horizontal e axe limpo
    await mount("light", { width: 320, height: 640 });
    await verifyTargetsAndPaper("light mobile 320px");
    const overflow = await page.evaluate(() => {
      const dialog = document.querySelector("dialog[open]");
      return {
        doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        dialog: dialog.scrollWidth - dialog.clientWidth,
      };
    });
    assert.ok(overflow.doc <= 2, `Overflow horizontal no documento em 320px: +${overflow.doc}px`);
    assert.ok(overflow.dialog <= 2, `Overflow horizontal no dialog em 320px: +${overflow.dialog}px`);
    assert.deepEqual(await runAxe(), [], "Violações axe no DiagramBoard (light mobile 320px)");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/board_mobile_320.png`, fullPage: false });
    }

    assert.deepEqual(pageErrors, [], `Erros de runtime: ${JSON.stringify(pageErrors)}`);
    await context.close();
  } finally {
    await browser.close();
  }
});
