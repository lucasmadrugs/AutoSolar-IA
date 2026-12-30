import assert from "node:assert/strict";
import { test } from "node:test";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import { createJiti } from "jiti";

const root = fileURLToPath(new URL("../", import.meta.url));
const load = createJiti(import.meta.url);
const project = { id: "first", utility_company: "test", revisao_distribuidora_pendente: false };
const flow = {
  project_id: project.id, utility_company: "test", revisao_distribuidora_pendente: false,
  manifesto: { identidade: { status_modulo: "ativo_sp" } },
  etapas: ["cliente_uc", "equipamentos", "dossie"].map(id => ({ id, concluida: true })),
};

test("primeiros passos seguem a distribuidora e a conclusão real das etapas do mesmo projeto", () => {
  const { steps } = load("../src/components/dashboard/firstSteps.ts");
  assert.deepEqual(steps(null, null), [false, false, false, false]);
  assert.deepEqual(steps(project, flow), [true, true, true, true]);
  assert.deepEqual(steps(project, { ...flow, etapas: flow.etapas.slice(0, 2) }), [true,true,true,false]);
  assert.deepEqual(steps(project, { ...flow, etapas: flow.etapas.slice(0, 1) }), [true,true,false,false]);
  assert.equal(steps(project, { ...flow, revisao_distribuidora_pendente: true })[1], false);
  assert.equal(steps(project, { ...flow, manifesto:{identidade:{status_modulo:"generico"}} })[1], false);
  assert.equal(steps(project, { ...flow, project_id:"other" }), null);
});

test("módulo em estudo permite concluir o checklist, mas genérico e revisão pendente não", () => {
  const { steps } = load("../src/components/dashboard/firstSteps.ts");
  const study = { ...flow, manifesto: { identidade: { status_modulo: "estacionado" } } };
  assert.deepEqual(steps(project, study), [true, true, true, true]);
  assert.equal(steps(project, { ...study, utility_company: " " })[1], false);
  assert.equal(steps(project, { ...study, revisao_distribuidora_pendente: true })[1], false);
  assert.equal(steps(project, { ...study, revisao_final: { fora_do_escopo: true } })[1], false);
  const generic = { ...flow, manifesto: { identidade: { status_modulo: "generico" } } };
  assert.deepEqual(steps(project, generic), [true, false, true, true]);
});

test("beta guarda só preferências por conta, devolve foco e retira o checklist concluído", async () => {
  const {outputFiles} = await build({
    stdin: { resolveDir: root, loader: "tsx", contents: `
      import {createRoot} from "react-dom/client";
      import {BetaChecklist, BetaWelcome} from "./src/components/dashboard/BetaOnboarding";
      const user = {usuario_id:location.pathname.slice(1)};
      const project = ${JSON.stringify(project)};
      const summary = {total_projects:1, recent_projects:[project]};
      createRoot(document.querySelector("main")).render(<>
        <h1>Dashboard</h1>
        <a id="cta-dashboard-novo-projeto" href="/projetos/novo">Novo projeto</a>
        <BetaWelcome user={user} ready={location.pathname !== "/profile"} />
        <button id="profile-start">Dados da empresa</button>
        <BetaChecklist user={user} summary={summary}/>
      </>);
    ` },
    plugins: [{name:"local", setup(b) {
      b.onResolve({filter:/^(next\/link|@\/lib\/api)$/}, a=>({path:a.path,namespace:"mock"}));
      b.onLoad({filter:/.*/,namespace:"mock"},()=>({
        loader:"tsx",resolveDir:root,contents:`
          export default function Link(props){return <a {...props}/>}
          export async function getProjectGuidedFlow(){
            const data = ${JSON.stringify(flow)};
            if (location.pathname === "/b") data.manifesto.identidade.status_modulo = "estacionado";
            if (location.pathname === "/generic") data.manifesto.identidade.status_modulo = "generico";
            if (location.pathname === "/active") data.honest_status = {codigo:"estudo_exportavel"};
            if (!location.search) data.etapas.pop();
            return data;
          }`
      }));
    }}],
    bundle:true,write:false,jsx:"automatic",tsconfig:root+"tsconfig.json",
    define:{"process.env.NODE_ENV":'"production"'},
  });
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage({viewport:{width:320,height:720}});
    page.setDefaultTimeout(15000);
    await page.route("**/*", route=>route.fulfill({contentType:"text/html",
      body:'<!doctype html><html lang="pt-BR"><title>Teste</title><main></main></html>'}));
    async function open(path) {
      await page.goto("http://localhost/"+path);
      await page.addStyleTag({content: readFileSync(root+"src/app/tokens.css","utf8")});
      await page.addScriptTag({content: outputFiles[0].text});
      await page.waitForSelector("#cta-dashboard-novo-projeto");
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    }
    await open("profile");
    await page.getByRole("button",{name:"Começar pelo Perfil Técnico"}).focus();
    await page.keyboard.press("Space");
    assert.equal(await page.evaluate(()=>document.activeElement.id),"profile-start");
    await open("profile");
    assert.equal(await page.locator("#beta-welcome").count(),0);
    await open("a");
    const welcome = page.locator("#beta-welcome");
    const checklist = page.locator("#beta-steps");
    await welcome.waitFor();
    await checklist.waitFor();
    assert.equal(await page.getByText("Concluído.").count(),3);
    assert.equal(await page.getByRole("link",{name:"Criar primeiro projeto"}).getAttribute("href"),"/projetos/novo");
    assert.equal(await page.getByRole("link",{name:"Continuar primeiro projeto"}).getAttribute("href"),"/projetos/first");
    await page.addScriptTag({path:root+"node_modules/axe-core/axe.min.js"});
    const issues = await page.evaluate(async()=> (await window.axe.run(document.querySelector("main"))).violations.map(v=>v.id));
    assert.deepEqual(issues, []);
    await open("a");
    await checklist.waitFor();
    assert.equal(await welcome.count(),0);
    await page.getByRole("button",{name:"Dispensar checklist"}).focus();
    await page.keyboard.press("Enter");
    await checklist.waitFor({state:"detached"});
    assert.equal(await page.evaluate(()=>document.activeElement.id),"cta-dashboard-novo-projeto");
    await open("a");
    assert.equal(await checklist.count(),0);
    await open("b");
    await welcome.waitFor();
    await checklist.waitFor();
    assert.equal(await page.getByText("Concluído.").count(), 3);
    assert.equal(await page.getByText(/Módulo em estudo/).count(), 1);
    assert.equal(await page.getByText(/Fora do recorte/).count(), 0);
    await page.getByRole("button",{name:"Dispensar boas-vindas"}).click();
    await welcome.waitFor({state:"detached"});
    await open("b?generated");
    assert.equal(await welcome.count(),0);
    assert.equal(await checklist.count(),0);
    await open("generic?generated");
    await checklist.waitFor();
    assert.equal(await page.getByText(/Fora do recorte/).count(), 1);
    assert.equal(await page.getByText(/Módulo em estudo/).count(), 0);
    await open("active");
    await checklist.waitFor();
    assert.equal(await page.getByText(/Projeto em estudo/).count(), 1);
  } finally { await browser.close(); }
});
