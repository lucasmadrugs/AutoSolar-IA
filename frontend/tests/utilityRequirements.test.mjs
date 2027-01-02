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

test("componentes compartilhados de exigências não fixam regras de concessionária nem simulam envio de e-mail", () => {
  const files = [
    "src/components/requirements/UtilityRequirementsGuide.tsx",
    "src/components/requirements/PlacaAdvertenciaPreview.tsx",
    "src/app/exigencias/page.tsx",
  ];
  const forbidden = [
    "GED 15303",
    "GED 13",
    "GRI-EDBR",
    "GRI-0005",
    "GRI-0017",
    "NDU-001",
    "DIS-NOR",
    "13 × 13",
    "25 × 18",
    "140 × 270",
    "Lins",
    "Piratininga",
    "dangerouslySetInnerHTML",
    "Enviar por e-mail",
    "Enviar e-mail",
  ];
  for (const rel of files) {
    const content = readFileSync(root + rel, "utf8");
    for (const term of forbidden) {
      assert.ok(
        !content.includes(term),
        `Termo fixo indevido "${term}" encontrado em ${rel}`,
      );
    }
  }
});

const mockApiSource = `
  const EMAIL_STATUS = {
    disponivel: false,
    status: "pendente",
    motivo: "Envio por e-mail pendente: o canal transacional da plataforma segue restrito a eventos de conta (recuperação de senha) e aguarda definição de remetente/domínio para envio de guias de exigências.",
  };

  const CONCESSIONARIAS = {
    total: 3,
    states: ["RS", "SP"],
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
        norm_title: "Conexão de Micro e Minigeração Distribuída",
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
        norm_title: "Conexão MMGD Enel Grids Brasil",
        default_sheet: "A3",
        requires_visible_ac_disconnect: false,
        budget_deadline_days: 15,
        inspection_deadline_days: 5,
        delivery_items_count: 7,
        enabled: true,
      },
      {
        utility_key: "RGE Sul",
        short_name: "RGE Sul",
        sigla: "RGE",
        display_name: "Rio Grande Energia",
        group_name: "Grupo CPFL Energia",
        states: ["RS"],
        region: "S",
        aneel_type: "Concessionária",
        norm_code: "GED 15303 v13.0",
        norm_title: "Perfil de estudo separado",
        default_sheet: "A3",
        requires_visible_ac_disconnect: false,
        budget_deadline_days: 15,
        inspection_deadline_days: 5,
        delivery_items_count: 6,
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
        norma_principal: "GED 15303 (ENER-15303-2025-RE-NOR) · v13.0 · 22/12/2025",
        escopo_validado: "Microgeração fotovoltaica BT ≤ 75 kW",
        total_itens: 4,
      },
      {
        utility_key: "Enel SP",
        code: "ENEL-SP",
        display_name: "Enel SP",
        norma_principal: "GRI-EDBR-CNC-GRI-0005 · Versão 05 · 30/07/2024",
        escopo_validado: "Microgeração fotovoltaica BT ≤ 75 kW",
        total_itens: 4,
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
      aviso_honesto: "Conteúdo extraído da GED 15303 v13.0 (22/12/2025, 65 págs.) e GED 13 v44.0 (04/08/2025, 93 págs.).",
      data_validacao: "2027-01-01",
      normas_base: [
        {
          norma: "GED 15303 (ENER-15303-2025-RE-NOR)",
          versao: "v13.0 · 22/12/2025",
          item: "Texto integral",
          pagina: "65 págs.",
          url_oficial: "https://www.cpfl.com.br/mini-e-microgeracao",
        },
        {
          norma: "Portarias INMETRO nº 140/2022 e nº 515/2023",
          versao: "DOU 16/11/2023 · Seção 1",
          item: "Art. 2º, inciso I (AFCI / IEC 63027)",
          pagina: "pp. 26–27",
          url_oficial: "https://www.gov.br/inmetro",
        },
      ],
      placa_advertencia: {
        titulo: "Placa de Advertência — Padrão quadrado 13 × 13 cm",
        modelo_visual: "cpfl_quadrada_13x13",
        texto_linhas: ["CUIDADO", "RISCO DE CHOQUE ELÉTRICO", "GERAÇÃO PRÓPRIA"],
        dimensoes: "13 × 13 cm (130 × 130 mm), formato quadrado com cantos arredondados",
        material: "Aço inoxidável, alumínio anodizado ou material não metálico resistente aos raios UV, gravação indelével.",
        quantidade_minima: 2,
        fixacao: "Mínimo 2 placas permanentes: tampa externa da caixa do medidor com REBITES e ponto de entrega.",
        proibicoes: ["Não omitir a fixação por rebites na tampa da caixa do medidor."],
        observacao_divergencia: null,
        fontes: [
          {
            norma: "GED 15303 (ENER-15303-2025-RE-NOR)",
            versao: "v13.0 · 22/12/2025",
            item: "§6.14 e Anexo C",
            pagina: "pp. 30 e 50",
            url_oficial: "https://www.cpfl.com.br/mini-e-microgeracao",
          },
        ],
      },
      itens: [
        {
          id: "cpfl-pre-potencia-anexo-h",
          fase: "antes_comprar_instalar",
          titulo: "Tensão local e teto do Anexo H",
          resumo: "Na área de concessão CPFL Paulista, 220/380 V aplica-se exclusivamente aos municípios de Lins e Piratininga.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todas as microgerações BT até 75 kW.",
          categoria: "padrao_entrada",
          fontes: [
            {
              norma: "GED 15303 (ENER-15303-2025-RE-NOR)",
              versao: "v13.0 · 22/12/2025",
              item: "§6.3 Tabela 1 e Anexo H",
              pagina: "pp. 5–6 e 56–57",
              url_oficial: "https://www.cpfl.com.br/mini-e-microgeracao",
            },
          ],
        },
        {
          id: "cpfl-pre-inversor-inmetro-afci",
          fase: "antes_comprar_instalar",
          titulo: "Inversor com registro INMETRO e função AFCI",
          resumo: "Até 75 kW, exige registro válido no INMETRO e função AFCI.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todos os projetos com inversor até 75 kW.",
          categoria: "equipamento",
          fontes: [
            {
              norma: "GED 15303 (ENER-15303-2025-RE-NOR)",
              versao: "v13.0 · 22/12/2025",
              item: "§6.8.6, §6.19 e §9.2",
              pagina: "pp. 12, 35–36 e 65",
              url_oficial: "https://www.cpfl.com.br/mini-e-microgeracao",
            },
          ],
        },
        {
          id: "cpfl-inst-placas-13x13",
          fase: "instalacao",
          titulo: "Instalar no mínimo 2 placas 13 × 13 cm",
          resumo: "Fixar com rebites na tampa da caixa do medidor e no ponto de entrega.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todas as instalações de microgeração.",
          categoria: "sinalizacao",
          fontes: [
            {
              norma: "GED 15303 (ENER-15303-2025-RE-NOR)",
              versao: "v13.0 · 22/12/2025",
              item: "§6.14 e Anexo C",
              pagina: "pp. 30 e 50",
              url_oficial: "https://www.cpfl.com.br/mini-e-microgeracao",
            },
          ],
        },
        {
          id: "cpfl-vist-anti-ilhamento",
          fase: "vistoria",
          titulo: "Desconexão anti-ilhamento (≤ 2 s)",
          resumo: "Desconectar automaticamente em até 2 segundos em falta de rede.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todas as unidades conectadas em paralelo.",
          categoria: "protecao",
          fontes: [
            {
              norma: "GED 15303 (ENER-15303-2025-RE-NOR)",
              versao: "v13.0 · 22/12/2025",
              item: "§6.22 e §6.23",
              pagina: "pp. 41–42",
              url_oficial: "https://www.cpfl.com.br/mini-e-microgeracao",
            },
          ],
        },
      ],
      pontos_nao_previstos_na_norma: [
        {
          topico: "Relatório fotográfico formal",
          constatacao: "Não há previsão de relatório fotográfico estruturado na GED 15303 v13.0.",
          normas_verificadas: ["GED 15303 v13.0"],
        },
        {
          topico: "Vídeo de ensaio anti-ilhamento",
          constatacao: "Não há ocorrência de exigência de vídeo de anti-ilhamento na GED 15303 v13.0.",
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
      aviso_honesto: "Conteúdo extraído da GRI-EDBR-CNC-GRI-0005 Versão 05 (30/07/2024, 52 págs.).",
      data_validacao: "2027-01-01",
      normas_base: [
        {
          norma: "GRI-EDBR-CNC-GRI-0005 (CNC-NDBR-DBR-18-0122-EDBR)",
          versao: "Versão 05 · 30/07/2024",
          item: "Texto integral",
          pagina: "52 págs.",
          url_oficial: "https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html",
        },
      ],
      placa_advertencia: {
        titulo: "Adesivo Interno (Preferencial) ou Placa de Sinalização Externa",
        modelo_visual: "enel_adesivo_ou_retangular",
        texto_linhas: ["CUIDADO", "RISCO DE CHOQUE ELÉTRICO", "GERAÇÃO PRÓPRIA"],
        dimensoes: "Adesivo interno preferencial; alternativa Figura 3: 25 × 18 cm (p. 39) vs 140 × 270 mm (p. 40).",
        material: "Adesivo na parte interna da caixa de medição (preferencial).",
        quantidade_minima: 1,
        fixacao: "Aplicar adesivo na parte interna da caixa de medição sem prejudicar leitura.",
        proibicoes: ["É expressamente PROIBIDA a perfuração da caixa de medição (§7.7.1, p. 39)."],
        observacao_divergencia: "Divergência interna registrada na GRI-EDBR-CNC-GRI-0005 Versão 05: Figura 3 (p. 39) indica 25 × 18 cm enquanto a p. 40 cita 140 × 270 mm.",
        fontes: [
          {
            norma: "GRI-EDBR-CNC-GRI-0005",
            versao: "Versão 05 · 30/07/2024",
            item: "§7.7.1 Figura 3 e Anexo F Desenho 03",
            pagina: "pp. 39–40 e 48–49",
            url_oficial: "https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html",
          },
        ],
      },
      itens: [
        {
          id: "enelsp-pre-inversor-inmetro",
          fase: "antes_comprar_instalar",
          titulo: "Inversor certificado pela Portaria INMETRO nº 140/2022",
          resumo: "Conformidade obrigatória com a Portaria INMETRO nº 140/2022.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todos os inversores até 75 kW.",
          categoria: "equipamento",
          fontes: [
            {
              norma: "GRI-EDBR-CNC-GRI-0005",
              versao: "Versão 05 · 30/07/2024",
              item: "Tabela 10 Nota 4 e §7.6.1.4",
              pagina: "pp. 26 e 33",
              url_oficial: "https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html",
            },
          ],
        },
        {
          id: "enelsp-pre-afci-recomendado",
          fase: "antes_comprar_instalar",
          titulo: "Proteção contra arco elétrico (AFCI) no circuito CC",
          resumo: "Recomendada pela GRI-0005 v05; conferir Portaria 515/2023.",
          obrigatoriedade: "recomendado",
          quando_aplica: "Recomendado na GRI-0005 v05.",
          categoria: "equipamento",
          fontes: [
            {
              norma: "GRI-EDBR-CNC-GRI-0005",
              versao: "Versão 05 · 30/07/2024",
              item: "§7.6.1.6 Nota 2",
              pagina: "p. 33",
              url_oficial: "https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html",
            },
          ],
        },
        {
          id: "enelsp-inst-sinalizacao-sem-perfurar",
          fase: "instalacao",
          titulo: "Aplicar adesivo interno sem perfurar a caixa de medição",
          resumo: "Priorize adesivo interno; proibida a perfuração.",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todas as unidades BT.",
          categoria: "sinalizacao",
          fontes: [
            {
              norma: "GRI-EDBR-CNC-GRI-0005",
              versao: "Versão 05 · 30/07/2024",
              item: "§7.7.1",
              pagina: "pp. 39–40",
              url_oficial: "https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html",
            },
          ],
        },
        {
          id: "enelsp-vist-presencial-ou-virtual",
          fase: "vistoria",
          titulo: "Vistoria presencial ou Visita Virtual (prazo BT: 5 dias úteis)",
          resumo: "Pode ocorrer presencialmente ou via chamada de vídeo (SMS).",
          obrigatoriedade: "obrigatorio",
          quando_aplica: "Todas as solicitações de vistoria BT.",
          categoria: "vistoria",
          fontes: [
            {
              norma: "GRI-EDBR-CNC-GRI-0005",
              versao: "Versão 05 · 30/07/2024",
              item: "§7.3.10.1",
              pagina: "p. 25",
              url_oficial: "https://www.enel.com.br/pt-saopaulo/Para_Voce/vistoria-virtual.html",
            },
          ],
        },
      ],
      pontos_nao_previstos_na_norma: [
        {
          topico: "Foto prévia do disjuntor",
          constatacao: "Não consta como anexo prévio obrigatório na Tabela 10 nem no Anexo A.",
          normas_verificadas: ["GRI-EDBR-CNC-GRI-0005 Versão 05"],
        },
        {
          topico: "Relatório fotográfico formal",
          constatacao: "Não há previsão de relatório fotográfico formal.",
          normas_verificadas: ["GRI-EDBR-CNC-GRI-0005 Versão 05"],
        },
        {
          topico: "Vídeo de ensaio anti-ilhamento",
          constatacao: "Não há exigência de envio de vídeo de ensaio anti-ilhamento.",
          normas_verificadas: ["GRI-EDBR-CNC-GRI-0005 Versão 05"],
        },
      ],
      envio_email: EMAIL_STATUS,
    },
    "RGE Sul": {
      status: "pendente_levantamento",
      modulo_id: "cpfl/ged-15303-v13/rge",
      distribuidora_chave: "RGE Sul",
      distribuidora_codigo: "RGE",
      distribuidora_nome: "RGE Sul",
      escopo_validado: "Levantamento normativo pendente",
      aviso_honesto: "Perfil de estudo separado. Nenhuma regra de outra distribuidora foi importada.",
      data_validacao: null,
      normas_base: [],
      placa_advertencia: null,
      itens: [],
      pontos_nao_previstos_na_norma: [],
      envio_email: EMAIL_STATUS,
    },
  };

  export async function listConcessionarias() {
    return structuredClone(CONCESSIONARIAS);
  }
  export async function getUtilityRequirementsCatalog() {
    return structuredClone(CATALOG);
  }
  export async function getUtilityRequirementsGuide(utilityKey) {
    return structuredClone(GUIDES[utilityKey] || GUIDES["RGE Sul"]);
  }
`;

const mockHarness = `
  import React from "react";
  import { createRoot } from "react-dom/client";
  import { UtilityRequirementsGuide } from "./src/components/requirements/UtilityRequirementsGuide";

  function App() {
    return (
      <main id="conteudo-plataforma" className="mx-auto w-full max-w-[1380px] space-y-5 bg-[var(--surface-subtle)] px-4 py-5 sm:px-6 lg:px-8 lg:py-6 min-h-screen">
        <header className="space-y-1.5">
          <h1 className="text-2xl font-extrabold tracking-tight text-[var(--ink)] sm:text-3xl">
            O que a concessionária exige
          </h1>
          <p className="max-w-3xl text-sm leading-relaxed text-[var(--ink-muted)]">
            Lista objetiva do que conferir antes de comprar e instalar, durante a execução e para pedir vistoria.
          </p>
        </header>
        <UtilityRequirementsGuide initialUtility="" />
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
          b.onResolve({ filter: /^@\/lib\/api$|^next\/link$/ }, (args) => ({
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

async function compileCss() {
  const globalsCss = readFileSync(root + "src/app/globals.css", "utf8");
  const compiled = await compile(globalsCss, { base: root + "src/app", onDependency: () => {} });
  const uiFiles = readdirSync(root + "src/components/ui")
    .filter((f) => f.endsWith(".tsx"))
    .map((f) => `src/components/ui/${f}`);
  const files = [
    "tests/utilityRequirements.test.mjs",
    "src/app/exigencias/page.tsx",
    "src/components/requirements/UtilityRequirementsGuide.tsx",
    "src/components/requirements/PlacaAdvertenciaPreview.tsx",
    "src/components/utilities/UtilitySearchCombobox.tsx",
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

test("UtilityRequirementsGuide · troca isolada, teclado, axe claro/escuro e mobile 320px", async () => {
  const evidenceDir = process.env.EXIGENCIAS_EVIDENCE_DIR || "";
  if (evidenceDir) mkdirSync(evidenceDir, { recursive: true });

  const [bundleJs, css] = await Promise.all([buildBundle(), compileCss()]);
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  const pageErrors = [];
  try {
    const context = await browser.newContext({
      viewport: { width: 1280, height: 900 },
      hasTouch: true,
    });
    const page = await context.newPage();
    page.setDefaultTimeout(10000);
    page.on("pageerror", (err) => pageErrors.push(err.message));
    await page.route("**/*", (route) =>
      route.fulfill({
        contentType: "text/html",
        body: '<!doctype html><html lang="pt-BR" data-theme="light"><head><meta charset="utf-8"><title>Exigências Test</title></head><body><div id="root"></div></body></html>',
      }),
    );

    const runAxe = async (label) => {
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
    };

    const setTheme = async (theme) => {
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      await page.waitForTimeout(60);
    };

    // Mount inicial
    await page.goto("http://localhost/");
    await page.addStyleTag({ content: css });
    await page.addScriptTag({ content: bundleJs });
    await page.getByRole("heading", { name: "CPFL Paulista" }).waitFor();

    // 1. Desktop claro — CPFL Paulista
    const cpflText = await page.locator("main").innerText();
    assert.match(cpflText, /Validado em norma oficial/);
    assert.match(cpflText, /E-mail pendente/);
    assert.ok(!/Enviar por e-mail|Enviar e-mail/i.test(cpflText));

    // Detalhes de normas e tópicos omitidos começam recolhidos (foco nas fases e itens)
    const cpflNormDetails = page.locator('[data-testid="guide-norms-details"]');
    const cpflOmittedDetails = page.locator('[data-testid="guide-omitted-details"]');
    assert.equal(await cpflNormDetails.getAttribute("open"), null);
    assert.equal(await cpflOmittedDetails.getAttribute("open"), null);
    const tabsBox = await page.locator('[role="tablist"]').boundingBox();
    assert.ok(tabsBox && tabsBox.y < 520, `Abas de fase muito abaixo da dobra: y=${tabsBox?.y}`);

    await cpflNormDetails.locator("summary").click();
    assert.notEqual(await cpflNormDetails.getAttribute("open"), null);
    await cpflOmittedDetails.locator("summary").click();
    assert.notEqual(await cpflOmittedDetails.getAttribute("open"), null);
    const cpflExpandedText = await page.locator("main").innerText();
    assert.match(cpflExpandedText, /Relatório fotográfico formal/);
    assert.match(cpflExpandedText, /Vídeo de ensaio anti-ilhamento/);
    assert.match(cpflExpandedText, /remetente\/domínio/);

    // Navegação por teclado nas abas
    const tabAntes = page.locator("#tab-antes_comprar_instalar");
    await tabAntes.focus();
    await page.keyboard.press("ArrowRight");
    assert.equal(await page.locator("#tab-instalacao").getAttribute("aria-selected"), "true");
    await page.keyboard.press("ArrowRight");
    assert.equal(await page.locator("#tab-vistoria").getAttribute("aria-selected"), "true");
    await page.keyboard.press("End");
    assert.equal(await page.locator("#tab-todas").getAttribute("aria-selected"), "true");
    await page.keyboard.press("Home");
    assert.equal(await tabAntes.getAttribute("aria-selected"), "true");
    await page.keyboard.press("ArrowRight"); // Na instalação

    const plateSvg = page.locator('svg[role="img"]').first();
    await plateSvg.waitFor();
    assert.match(await plateSvg.locator("title").textContent(), /13 × 13 cm/);
    assert.equal(await plateSvg.locator("rect").first().getAttribute("fill"), "#FACC15");
    await runAxe("CPFL light desktop");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/cpfl_light.png`, fullPage: true });
    }

    // 2. Desktop escuro — CPFL Paulista (placa preserva amarelo físico #FACC15)
    await setTheme("dark");
    assert.equal(await plateSvg.locator("rect").first().getAttribute("fill"), "#FACC15");
    await runAxe("CPFL dark desktop");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/cpfl_dark.png`, fullPage: true });
    }

    // 3. Troca para Enel SP via chip rápido — zero resíduo CPFL (recolhido e expandido)
    await setTheme("light");
    await page.getByRole("button", { name: "Enel SP" }).click();
    await page.getByRole("heading", { name: "Enel SP" }).waitFor();
    const enelBody = await page.locator("main").innerText();
    for (const leaked of ["GED 15303", "13 × 13", "Lins"]) {
      assert.ok(!enelBody.includes(leaked), `Resíduo CPFL "${leaked}" visível em Enel SP`);
    }
    const enelNormDetails = page.locator('[data-testid="guide-norms-details"]');
    if ((await enelNormDetails.getAttribute("open")) === null) {
      await enelNormDetails.locator("summary").click();
    }
    const enelOmittedDetails = page.locator('[data-testid="guide-omitted-details"]');
    if ((await enelOmittedDetails.getAttribute("open")) === null) {
      await enelOmittedDetails.locator("summary").click();
    }
    const enelExpanded = await page.locator("main").innerText();
    for (const leaked of ["GED 15303", "13 × 13", "Lins"]) {
      assert.ok(!enelExpanded.includes(leaked), `Resíduo CPFL "${leaked}" após expandir Enel SP`);
    }
    await page.locator("#tab-instalacao").click();
    const enelInstText = await page.locator("main").innerText();
    assert.match(enelInstText, /PROIBIDA a perfuração/);
    assert.match(enelInstText, /25 × 18 cm/);
    assert.match(enelInstText, /140 × 270 mm/);
    await runAxe("Enel SP light desktop");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/enel_sp_light.png`, fullPage: true });
    }

    await setTheme("dark");
    await runAxe("Enel SP dark desktop");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/enel_sp_dark.png`, fullPage: true });
    }

    await setTheme("light");
    await page.locator("#tab-vistoria").click();
    assert.match(await page.locator("main").innerText(), /Visita Virtual/);

    // 4. Troca para RGE Sul via UtilitySearchCombobox — estado pendente sem vazamento
    await page.locator("#requirements-utility-search").click();
    await page.getByRole("option", { name: /RGE Sul/ }).click();
    await page.getByRole("heading", { name: "RGE Sul" }).waitFor();
    const rgeText = await page.locator("main").innerText();
    assert.match(rgeText, /Levantamento pendente/);
    for (const leaked of ["GED 15303", "GRI-EDBR", "13 × 13", "25 × 18"]) {
      assert.ok(!rgeText.includes(leaked), `Vazamento "${leaked}" visível em RGE Sul`);
    }

    // 5. Mobile 320×640 light — sem overflow horizontal, alvos >= 44px e axe limpo
    await page.setViewportSize({ width: 320, height: 640 });
    await page.getByRole("button", { name: "CPFL Paulista" }).click();
    await page.getByRole("heading", { name: "CPFL Paulista" }).waitFor();
    await page.locator("#tab-instalacao").click();
    await page.waitForTimeout(80);

    const mobileAudit = await page.evaluate(() => {
      const overflow = document.documentElement.scrollWidth > document.documentElement.clientWidth;
      const smallTargets = [];
      const selectors = '[role="tab"], section[aria-label="Selecionar distribuidora"] button[aria-pressed], section[aria-labelledby="guide-utility-heading"] button, details > summary';
      for (const el of document.querySelectorAll(selectors)) {
        const rect = el.getBoundingClientRect();
        if (rect.width === 0 || rect.height === 0) continue;
        if (rect.height < 43.5) {
          smallTargets.push({ text: (el.textContent || "").trim().slice(0, 40), h: rect.height });
        }
      }
      return {
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        overflow,
        smallTargets,
      };
    });
    assert.equal(
      mobileAudit.overflow,
      false,
      `Overflow horizontal em 320px: ${mobileAudit.scrollWidth} > ${mobileAudit.clientWidth}`,
    );
    assert.deepEqual(
      mobileAudit.smallTargets,
      [],
      `Controles abaixo de 44px no mobile: ${JSON.stringify(mobileAudit.smallTargets)}`,
    );
    await runAxe("CPFL mobile 320px light");
    if (evidenceDir) {
      await page.screenshot({ path: `${evidenceDir}/mobile_320.png`, fullPage: true });
    }

    assert.deepEqual(pageErrors, [], `Erros de página: ${pageErrors.join("; ")}`);
  } finally {
    await browser.close();
  }
});
