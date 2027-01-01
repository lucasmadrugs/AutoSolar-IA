import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";

const root = fileURLToPath(new URL("../", import.meta.url));

test("quadro preserva filtros e duplicação envia somente os dados novos", async () => {
  const mocks = {
    "next/navigation": "export const useRouter = () => ({push: url => window.destination = url});",
    "next/link": 'export default "a";',
    "@/components/ui/toast": "export const useToast = () => ({toast: () => {}});",
    "@/components/utilities/UtilitySearchCombobox": `
      export const UtilitySearchCombobox = ({id, onChange}) =>
        <button id={id} onClick={() => onChange("CPFL Paulista")}>Selecionar CPFL</button>;
    `,
  };
  const { outputFiles } = await build({
    stdin: {
      loader: "tsx", resolveDir: root,
      contents: `
        import {createRoot} from "react-dom/client";
        import Projects from "./src/app/projetos/page";
        createRoot(document.getElementById("root")).render(<Projects />);
      `,
    },
    plugins: [{
      name: "projetos",
      setup(builder) {
        builder.onResolve({ filter: /^(next\/|@\/components\/)/ }, ({path}) =>
          Object.hasOwn(mocks, path) ? { path, namespace: "mock" } : undefined);
        builder.onLoad({ filter: /.*/, namespace: "mock" }, ({path}) => ({ contents: mocks[path], loader: "tsx", resolveDir: root }));
      },
    }],
    bundle: true, write: false, jsx: "automatic", tsconfig: root + "tsconfig.json",
    define: { "process.env": "{}", "process.env.NODE_ENV": '"production"', "process.env.NEXT_PUBLIC_API_URL": '""' },
  });
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(10000);
    const project = {
      id: "origem", code: "P01", client_name: "Cliente anterior", client_document: "DOCUMENTO",
      utility_company: "CPFL Paulista", crm_etapa: "Contato", created_at: "2026-12-01",
      project_price_brl: 0, estimated_monthly_savings_brl: 0, system_power_kwp: 3, inverter_power_kw: 3,
    };
    await page.route("**/*", (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/") return route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' });
      if (path === "/api/v1/projects") return route.fulfill({ json: [project] });
      if (path === "/api/v1/projects/origem/duplicate") return route.fulfill({ status: 201, json: {id: "copia"} });
      return route.abort();
    });
    await page.goto("https://projetos.invalid/");
    await page.addScriptTag({ content: outputFiles[0].text });
    await page.getByText("Cliente anterior").waitFor();
    const filtered = page.waitForResponse(response => {
      const q = new URL(response.url()).searchParams;
      return q.get("utility") === "CPFL Paulista" && q.get("etapa") === "Contato" && q.get("search") === "P01";
    });
    await page.locator("#projects-search-input").fill("P01");
    await page.getByText("Selecionar CPFL").click();
    await page.locator("#projects-stage-filter").selectOption("Contato");
    await filtered;
    await page.getByText("Quadro por etapa").click();
    await page.getByText("Contato (1)").waitFor();
    assert.equal(await page.locator("article").count(), 1);
    assert.equal(await page.locator("#projects-search-input").inputValue(), "P01");
    await page.getByRole("button", {name: /Duplicar projeto ou cliente/}).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByRole("combobox").selectOption("client");
    assert.equal(await dialog.getByRole("textbox").inputValue(), "");
    await dialog.getByRole("textbox").fill("Cliente novo");
    await dialog.getByRole("spinbutton").fill("444");
    const submit = dialog.getByText("Criar rascunho");
    assert.equal(await submit.isDisabled(), true);
    await dialog.getByText(/Declaro que tenho base legal/).click();
    const request = page.waitForRequest("**/origem/duplicate");
    await submit.click();
    const sent = await request;
    assert.deepEqual(sent.postDataJSON(), {mode: "client", client_name: "Cliente novo", average_consumption_kwh: 444});
    assert.equal(sent.headers()["x-declaracao"], "dados-cliente-v1");
    await page.waitForFunction(() => window.destination === "/projetos/copia");
  } finally {
    await browser.close();
  }
});
