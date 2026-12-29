import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import { compile } from "@tailwindcss/node";
import { createJiti } from "jiti";

const root = fileURLToPath(new URL("../", import.meta.url));
const load = createJiti(import.meta.url);
const { dueLabel } = load("../src/lib/admin-crm.ts");

test("CRM · data de São Paulo informada pelo servidor, inclusive na virada do ano", () => {
  const today = "2026-12-31";
  assert.match(dueLabel("2026-12-30", today), /Vencida/);
  assert.equal(dueLabel(today, today), "Hoje");
  assert.equal(dueLabel("2027-01-01", today), "Amanhã");
  assert.equal(dueLabel(null, today), "Sem data");
});

test("CRM · ficha em tela estreita, privacidade, vínculo confirmado e aviso antes de exceção", async () => {
  const { outputFiles } = await build({
    stdin: {
      contents: `
    import {createRoot} from "react-dom/client";
    import Page from "./src/app/admin/crm/page";
    createRoot(document.getElementById("root")).render(<Page/>);
  `,
      loader: "tsx",
      resolveDir: root,
    },
    plugins: [
      {
        name: "session",
        setup(b) {
          b.onResolve({ filter: /auth\/AuthProvider$/ }, () => ({ path: "mock", namespace: "session" }));
          b.onLoad({ filter: /.*/, namespace: "session" }, () => ({
            contents: 'export function useAuth(){return {user:{usuario_id:"actor"}}}',
          }));
          b.onResolve({ filter: /^next\/link$/ }, () => ({ path: "link", namespace: "nextlink" }));
          b.onLoad({ filter: /.*/, namespace: "nextlink" }, () => ({
            contents: 'export default function Link({href, children, ...props}){return <a href={href} {...props}>{children}</a>}',
            loader: "jsx",
            resolveDir: root,
          }));
        },
      },
    ],
    define: { "process.env.NEXT_PUBLIC_API_URL": '""', "process.env.NODE_ENV": '"production"' },
    jsx: "automatic",
    bundle: true,
    write: false,
    tsconfig: root + "tsconfig.json",
  });
  const css = await compile(readFileSync(root + "src/app/globals.css", "utf8"), {
    base: root + "src/app",
    onDependency: () => {},
  });
  const tokens = [
    "app/admin/crm/page",
    "components/admin/CrmPanel",
    "components/admin/CrmCompany",
    "components/ui/button",
    "components/ui/input",
  ].flatMap((name) => readFileSync(root + "src/" + name + ".tsx", "utf8").split(/[\s'"`]+/));
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage({ viewport: { width: 360, height: 760 } });
    page.setDefaultTimeout(8000);
    const requests = [],
      writes = [];
    let card;
    let confirm = false;
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("dialog", (d) => (confirm ? d.accept() : d.dismiss()));
    await page.route("**/*", async (route) => {
      const request = route.request();
      if (request.resourceType() === "document")
        return route.fulfill({
          contentType: "text/html",
          body: '<meta name="viewport" content="width=device-width"><div id="root"></div>',
        });
      requests.push({ url: request.url(), search: request.headers()["x-admin-search"] });
      if (request.url().includes("/companies?"))
        return route.fulfill({
          json: { total: 1, items: [{ id: "company", nome_empresa: "Empresa A", cnpj_masked: "***-12" }] },
        });
      if (request.method() === "GET")
        return route.fulfill({
          json: {
            today: "2026-12-31",
            owners: { actor: "Responsável teste" },
            counts: {},
            total: card ? 1 : 0,
            items: card ? [card] : [],
          },
        });
      const body = request.postDataJSON();
      writes.push(body);
      if (request.method() === "POST")
        card = { ...body, id: "fixture", stage: "prospectada", version: 1, history: [] };
      else {
        card.version++;
        if (body.action === "link")
          card.company = {
            id: "company",
            name: "Empresa A",
            cnpj_verified: true,
            same_cnpj_consumed_at: "2026-12-20T14:00:00Z",
          };
        if (body.action === "move") card.stage = body.stage;
        card.history.unshift({ ...body, author: "Autor", at: "2026-12-20T14:00:00Z", version: card.version });
      }
      return route.fulfill({ json: card });
    });
    await page.goto("https://teste.invalid/admin/crm");
    await page.addStyleTag({ content: css.build(tokens) });
    await page.addScriptTag({ content: outputFiles[0].text });
    const button = (name) => page.getByRole("button", { name, exact: true });
    await page.getByLabel("Nome ou cidade").fill("São José");
    await button("Buscar").click();
    await button("Nova integradora").click();
    await page.getByLabel("Integradora", { exact: true }).fill("Empresa A");
    await page.getByLabel("E-mail").fill("contato@example.org");
    await page.getByLabel("Próxima ação", { exact: true }).fill("Ligar");
    await page.getByLabel("Data da ação").fill("2027-01-01");
    await button("Criar ficha").click();
    await page.getByLabel("Etapa do funil").selectOption("perdida");
    await button("Salvar etapa").click();
    assert.equal(writes.length, 1);
    await page.getByLabel("Motivo da perda").selectOption("sem_retorno");
    await button("Salvar etapa").click();
    await page.getByText("Mudança de etapa").waitFor();
    await page.getByLabel("Nova nota").fill("Nota de teste");
    await button("Adicionar nota").click();
    await page.getByText("Nota de teste", { exact: true }).waitFor();
    await button("Empresa").click();
    await page.getByLabel("Nome da empresa cadastrada").fill("Empresa A");
    await button("Buscar empresas").click();
    await button("Vincular").click();
    assert.equal(writes.length, 3);
    confirm = true;
    await button("Vincular").click();
    await page.getByText(/Outra empresa com este CNPJ/).waitFor();
    assert.ok(await page.locator("dialog").evaluate((d) => d.scrollWidth <= d.clientWidth + 1));
    await page.getByLabel("Justificativa da exceção").fill("Teste de exceção");
    await button("Registrar exceção").click();
    await page.getByText("Ficha salva.").waitFor();
    await page.keyboard.press("Escape");
    await button("Próximas ações").click();
    await page.getByText("Amanhã").waitFor();
    assert.equal(writes[0].owner_id, "actor");
    assert.deepEqual(
      writes.slice(1).map((w) => [w.action, w.version]),
      [
        ["move", 1],
        ["note", 2],
        ["link", 3],
        ["grant", 4],
      ],
    );
    assert.equal(writes[3].confirmed, true);
    assert.equal(writes[4].exception, true);
    assert.ok(requests.some((r) => r.search === encodeURIComponent("São José")));
    assert.ok(requests.some((r) => r.search === encodeURIComponent("Empresa A")));
    for (const r of requests)
      assert.doesNotMatch(decodeURIComponent(r.url), /contato|Empresa A|São José|Nota de teste/);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});
