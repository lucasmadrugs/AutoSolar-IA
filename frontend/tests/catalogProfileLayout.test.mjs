import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { compile } from "@tailwindcss/node";
import { build } from "esbuild";
import { chromium } from "playwright-core";

const root = fileURLToPath(new URL("../", import.meta.url));
const read = path => readFileSync(root + path, "utf8");
const mocks = {
  "next/navigation": "export const useRouter = () => ({});",
  "@/components/auth/AuthProvider": `export const useAuth = () => ({user:{usuario_id:"demo",profile_complete:true}});`,
  "@/lib/account-security": "export const factorStatus = async () => ({enabled:false}); export const confirmFactor = null, startFactor = null;",
  "@/lib/api": `
    export * from "./src/lib/api";
    export const getTechnicalProfile = async () => ({
      is_complete:true, company_name:"Solar Demonstração", engineer_name:"Ana Exemplo",
      professional_title:"Engenheira Eletricista", address:"Rua Exemplo, 100", phone:"(00) 00000-0000"
    });
    export const marketingPreference = async () => ({marketing_email:false});
    export const getBackupInventory = async () => ({completo:true});
    export const getRightsScope = async () => "company";
    export const listMajorSuppliers = async () => [{name:"Aldo Solar",segment:"Equipamentos fotovoltaicos"}];
    export const listEquipmentLibrary = async () => [540,550,560,570,580,590,600].map((power,i) => ({
      id:String(i), category:i===6?"inverter":"module", model_name:"Solar Demo " + power,
      brand:"Exemplo", power_label:power+" W", suppliers_json:["Aldo Solar"], is_popular:true,
      specs_json:{technology:"Monocristalino",voc_v:49,efficiency_pct:21}, datasheet_url:"/demo.pdf"
    }));
    export const listConcessionarias = async () => ({items:[],states:[],groups:[]});
    export const getDiagramModelsLibrary = async () => ({models:[]});
    export const listNormasConcessionarias = async () => ({kpis:{},items:[]});
  `,
};

test("Aldo conserva busca e filtros, perfil usa toda a largura nas sete abas", async () => {
  const bundle = await build({
    stdin: {
      contents: `
        import {createRoot} from "react-dom/client";
        import Profile from "./src/app/perfil/page";
        import Library from "./src/app/biblioteca/page";
        createRoot(document.querySelector("main")).render(location.pathname === "/perfil" ? <Profile/> : <Library/>);
      `,
      resolveDir: root, loader: "tsx",
    },
    define: { "process.env": "{}", "process.env.NODE_ENV": '"production"' },
    jsx: "automatic", bundle: true, write: false, metafile: true, absWorkingDir: root,
    plugins: [{ name: "fixtures", setup(builder) {
      builder.onResolve({ filter: /.*/ }, ({path}) => Object.hasOwn(mocks, path) ? {path, namespace:"mock"} : undefined);
      builder.onLoad({ filter: /.*/, namespace:"mock" }, ({path}) => ({contents:mocks[path],resolveDir:root}));
    }}],
  });
  const css = await compile(read("src/app/globals.css"), {base:root+"src/app", onDependency() {}});
  const styles = css.build(Object.keys(bundle.metafile.inputs).filter(p => /^src\/.*\.tsx$/.test(p))
    .flatMap(p => read(p).split(/[\s'"`]+/)));
  const fonts = [["inter","inter-latin-wght-normal"],["jakarta","plus-jakarta-sans-latin-700-normal"],["jetbrains","jetbrains-mono-latin-500-normal"]]
    .map(([name,file]) => {
      const data = readFileSync(root+"src/app/fonts/"+file+".woff2").toString("base64");
      return `@font-face{font-family:${name};src:url(data:font/woff2;base64,${data})} :root{--font-${name}:${name}}`;
    }).join("");
  const browser = await chromium.launch({executablePath:["/usr/bin/google-chrome","/usr/bin/chromium"].find(existsSync)});
  try {
    const page = await browser.newPage({viewport:{width:1200,height:900},reducedMotion:"reduce"});
    page.setDefaultTimeout(6000);
    page.on("pageerror", e => console.error(e.message));
    await page.route("**/*", route => route.fulfill({contentType:"text/html",body:'<html lang="pt-BR"><main style="padding:12px"></main></html>'}));
    async function mount(path) {
      await page.goto("http://localhost/" + path);
      await page.addStyleTag({content:styles+fonts});
      await page.addScriptTag({content:bundle.outputFiles[0].text});
    }
    async function capture(name) {
      if (!process.env.CAPTURE_LAYOUT) return;
      for (const theme of ["light","dark"]) {
        await page.evaluate(t => {document.documentElement.dataset.theme=t;},theme);
        await page.waitForTimeout(300);
        await page.screenshot({fullPage:true,path:root+"../docs/evidencias/catalogo-perfil/"+name+"-"+theme+".png"});
      }
    }
    await mount("biblioteca");
    const button = name => page.getByRole("button",{name,exact:true});
    const search = page.locator("#input-lib-ds-search");
    await button("Lista").waitFor();
    assert.equal(await button("Lista").getAttribute("aria-pressed"),"true");
    await search.fill("Solar Demo");
    await button("Módulos FV").click();
    await page.getByRole("button",{name:/Aldo Solar/}).first().click();
    const models = page.getByRole("heading",{name:/Solar Demo/});
    assert.equal(await models.count(),6);
    const top = i => models.nth(i).evaluate(el => el.getBoundingClientRect().top);
    assert.ok(await top(1) > await top(0));
    await capture("lista");
    await button("Grade").click();
    assert.equal(await search.inputValue(),"Solar Demo");
    assert.equal(await models.count(),6);
    assert.equal(await top(1),await top(0));
    assert.equal(await page.getByRole("button",{name:/Aldo Solar/, pressed:true}).count(),1);
    await capture("grade");
    await mount("biblioteca");
    await page.locator('button[aria-pressed=true]',{hasText:"Grade"}).waitFor();
    await mount("perfil");
    const tabs = page.getByRole("tab");
    await tabs.first().waitFor();
    assert.equal(await tabs.count(),7);
    for (const width of [1200,760,360,320]) {
      await page.setViewportSize({width,height:900});
      for (let i=0;i<7;i++) {
        await tabs.nth(i).click();
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const bounds = await page.evaluate(() => {
          const nav = document.querySelector('[role="tablist"]');
          return [document.documentElement.scrollWidth, nav.offsetWidth, nav.nextElementSibling.offsetWidth];
        });
        assert.deepEqual(bounds, [width, width-24, width-24], width+" aba "+i);
        if (i===0 && (width===1200 || width===360)) {
          const save = await page.locator("#btn-save-profile").boundingBox();
          const preview = await page.getByText("Pré-visualização do Carimbo Técnico").boundingBox();
          assert.ok(preview.y > save.y + save.height);
          await capture("perfil-"+width);
        }
      }
    }
  } finally {
    await browser.close();
  }
});
