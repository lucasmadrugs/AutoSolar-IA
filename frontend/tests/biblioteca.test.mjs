import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";

const root = fileURLToPath(new URL("../", import.meta.url));

async function checkLoad(screen) {
  const profile = screen === "perfil";
  const { outputFiles } = await build({
    stdin: {
      loader: "tsx",
      resolveDir: root,
      contents: `
        import {createRoot} from "react-dom/client";
        import Screen from "./src/app/${screen}/page";
        createRoot(document.getElementById("root")).render(<Screen />);
      `,
    },
    plugins: [{
      name: "sessao-sintetica",
      setup(builder) {
        builder.onResolve({ filter: /^next\/navigation$/ }, () => ({ path: "router", namespace: "router" }));
        builder.onLoad({ filter: /.*/, namespace: "router" }, () => ({
          contents: "export function useRouter() { return {}; }",
        }));
        builder.onResolve({ filter: /\/auth\/AuthProvider$/ }, () => ({ path: "auth", namespace: "mock" }));
        builder.onLoad({ filter: /.*/, namespace: "mock" }, () => ({
          contents: "export function useAuth() { return { user: {} }; }",
        }));
      },
    }],
    bundle: true,
    write: false,
    jsx: "automatic",
    tsconfig: root + "tsconfig.json",
    define: { "process.env": "{}", "process.env.NODE_ENV": '"production"', "process.env.NEXT_PUBLIC_API_URL": '""' },
  });
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(10000);
    let attempts = 0;
    let release;
    const pending = new Promise(resolve => { release = resolve; });
    await page.route("**/*", async route => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/") return route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' });
      if (path === (profile ? "/api/v1/profile" : "/api/v1/concessionarias")) {
        if (++attempts === 1) {
          await pending;
          return route.fulfill({ status: 500, json: { detail: "detalhe interno sintético" } });
        }
        if (profile) return route.fulfill({ json: { company_name: "Empresa sintética", is_complete: false } });
        return route.fulfill({ json: { items: [], states: [], groups: [] } });
      }
      if (path.includes("/normas/")) return route.fulfill({ json: { kpis: { total_concessionarias: 0 } } });
      if (path.includes("/diagram-library/")) return route.fulfill({ json: { models: [], universal_models: [] } });
      return route.fulfill({ json: [] });
    });
    await page.goto("https://biblioteca.invalid/");
    await page.addScriptTag({ content: outputFiles[0].text });
    await page.locator('[role="status"][aria-busy="true"]').waitFor();
    release();
    const retry = page.getByRole("button", { name: "Tentar novamente" });
    await page.getByRole("alert").waitFor();
    if (profile) {
      assert.equal(await page.locator("#btn-save-profile").count(), 0);
      assert.equal(await page.getByText("Configuração pendente").count(), 0);
    }
    await retry.waitFor();
    assert.doesNotMatch(await page.locator("body").innerText(), /detalhe interno|Nenhum equipamento cadastrado/);
    await retry.click();
    if (profile) {
      await page.locator("#company-name").waitFor();
      assert.equal(await page.locator("#company-name").inputValue(), "Empresa sintética");
    } else {
      await page.getByText("Nenhum equipamento cadastrado.").waitFor();
    }
    assert.equal(attempts, 2);
    assert.equal(await retry.count(), 0);
  } finally {
    await browser.close();
  }
}

test("Biblioteca anuncia carga, protege o erro e repete a leitura até o vazio real", () => checkLoad("biblioteca"));
test("Perfil protege o erro, impede salvar em branco e recupera a empresa", () => checkLoad("perfil"));
