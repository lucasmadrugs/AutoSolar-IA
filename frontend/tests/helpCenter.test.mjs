import { existsSync } from "node:fs";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});
const { HelpCenter } = load("../src/components/HelpCenter.tsx");

test("Ajuda abre um diálogo nomeado com índice de perguntas nativas", () => {
  const html = renderToStaticMarkup(createElement(HelpCenter, { screen: "Dashboard" }));
  assert.match(html, /<button[^>]*aria-haspopup="dialog"[^>]*>.*Ajuda<\/button>/);
  const id = html.match(/<dialog aria-labelledby="([^"]+)"/)?.[1];
  assert.ok(id && html.includes(`<h2 id="${id}"`));
  assert.match(html, /Central de ajuda<\/h2>/);
  assert.equal(html.match(/<summary /g)?.length, 7);
});

test("Ajuda delimita exportação, responsabilidade e suporte sem oferecer contato", () => {
  const html = renderToStaticMarkup(createElement(HelpCenter, { screen: "Dashboard" }));
  assert.match(html, /somente em PDF/);
  assert.match(html, /projeto pago ou uma concessão/);
  assert.match(html, /módulo em estudo/);
  assert.match(html, /Corrigir/);
  assert.match(html, /responsável técnico da integradora emite e assina/);
  assert.match(html, /integrador confere .* e protocola/);
  assert.match(html, /não garante aprovação/);
  assert.match(html, /Canal de suporte pendente/);
  assert.doesNotMatch(html, /href=|R\$|@/);
});

test("Guia e relato local não coletam dados da URL, da sessão ou do projeto", async () => {
  const root = fileURLToPath(new URL("../", import.meta.url));
  const { outputFiles } = await build({
    stdin: {
      loader: "tsx",
      resolveDir: root,
      contents: `
        import { createRoot } from "react-dom/client";
        import { HelpCenter } from "./src/components/HelpCenter";
        createRoot(document.getElementById("root")).render(
          <HelpCenter screen="Jornada do projeto" step={3} />
        );
      `,
    },
    bundle: true, write: false, jsx: "automatic", tsconfig: root + "tsconfig.json",
    define: { "process.env.NODE_ENV": '"production"' },
  });
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage({ reducedMotion: "reduce", viewport: { width: 360, height: 720 } });
    page.setDefaultTimeout(10000);
    const requests = [];
    await page.route("**/*", route => {
      if (route.request().isNavigationRequest()) {
        return route.fulfill({ contentType: "text/html", body: '<div id="root"></div>Cliente fictício' });
      }
      requests.push(route.request().method());
      return route.abort();
    });
    await page.goto("https://ajuda.invalid/projetos/id-privado?email=teste@example.org#segredo");
    await page.evaluate(() => {
      localStorage.setItem("user", "pessoa fictícia");
      Object.defineProperty(navigator, "clipboard", { value: {
        writeText: async text => { window.copied = text; },
      } });
    });
    await page.addScriptTag({ content: outputFiles[0].text });
    const button = name => page.getByRole("button", { name, exact: true });
    await button("Ajuda").click();
    await page.getByText("Guia rápido do primeiro projeto").waitFor();
    assert.equal(await page.getByRole("listitem").count(), 5);
    await button("Reportar problema").press("Enter");
    const input = page.getByLabel("O que aconteceu?");
    const copy = button("Copiar relato");
    await input.fill("   ");
    assert.ok(await copy.isDisabled());
    await input.fill("A prancha não abriu.");
    const preview = await page.getByLabel("Prévia do relato").inputValue();
    assert.match(preview, /^Tela: Jornada do projeto\nEtapa: 3\nPreparado em: [0-9T:.Z-]+\n\nA prancha não abriu\.$/);
    await copy.click();
    await page.getByText(/Relato copiado/).waitFor();
    assert.equal(await page.evaluate(() => window.copied), preview);
    await page.evaluate(() => { navigator.clipboard.writeText = async () => { throw Error("interno"); }; });
    await copy.click();
    await page.getByText(/copie manualmente/).waitFor();
    await page.keyboard.press("Escape");
    await page.getByRole("dialog").waitFor({ state: "hidden" });
    await button("Ajuda").click();
    await button("Reportar problema").click();
    assert.equal(await input.inputValue(), "");
    assert.deepEqual(requests, []);
    assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length), 1);
  } finally {
    await browser.close();
  }
});
