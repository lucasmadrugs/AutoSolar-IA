import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import { compile } from "@tailwindcss/node";
import { Scanner } from "@tailwindcss/oxide";

const root = fileURLToPath(new URL("../", import.meta.url));

async function mount(page) {
  const css = await compile(readFileSync(root + "src/app/globals.css", "utf8"), {
    base: root + "src/app", onDependency() {},
  });
  const scanner = new Scanner({ sources: [{ base: root + "src", pattern: "**/*.tsx", negated: false }] });
  const { outputFiles } = await build({
    stdin: {
      loader: "tsx", resolveDir: root,
      contents: `
        import { useEffect } from "react";
        import { createRoot } from "react-dom/client";
        import { usePathname } from "next/navigation";
        import { AuthProvider } from "./src/components/auth/AuthProvider";
        import { usePlatformContext } from "./src/components/layout/PlatformContext";
        import { GuidedFlowStepper } from "./src/components/guided-flow/GuidedFlowStepper";
        import { ProjectAutosaveStatus } from "./src/components/project/ProjectAutosaveStatus";
        import Dashboard from "./src/app/dashboard/page";

        const titles = ["Cliente e UC", "Equipamentos", "RT e ART/TRT", "Documentos da concessionária", "Diagramas", "Revisão final", "Dossiê"];
        const etapas = ["cliente_uc","equipamentos","rt_art","documentos_concessionaria","diagramas","revisao_final","dossie"]
          .map((id,i) => ({ id, numero:i+1, titulo:titles[i], desbloqueada:true, concluida:i<3 }));
        const flow = { etapas, maior_etapa_desbloqueada:7, rotulo_estado_fluxo:"Em estudo",
          manifesto:{ identidade:{grupo:"Energisa",normas:[{codigo:"NDU 013", revisao:"9.0"}]} } };
        const project = { code:"AS-2027-000123", clientName:"Cooperativa Solar Horizonte • Teste",
          utilityCompany:"Energisa Sul-Sudeste", currentStepLabel:titles[3], stepNumber:4, totalSteps:7 };
        function Screen() {
          const path = usePathname();
          const {setProjectContext} = usePlatformContext();
          const detail = path === "/projetos/demo";
          useEffect(() => { setProjectContext(detail ? project : null); }, [detail, setProjectContext]);
          if (path === "/dashboard") return <Dashboard />;
          if (!detail) return null;
          return <div className="space-y-5">
            <section className="surface-sheet p-5">
              <p className="text-xs font-mono">{project.code}</p>
              <h1 className="font-bold text-xl">{project.clientName}</h1>
              <p>{project.utilityCompany}</p>
            </section>
            <GuidedFlowStepper active="documentos_concessionaria" flow={flow}
              navigate={id => window.destination = id}
              saveStatus={<ProjectAutosaveStatus phase="saved" versao={12} lastSavedAt={null} />} />
            <div style={{height:2400}} />
          </div>;
        }
        createRoot(document.getElementById("root")).render(<AuthProvider hasCookie><Screen /></AuthProvider>);
      `,
    },
    plugins: [{
      name: "routes",
      setup(builder) {
        builder.onResolve({filter:/^next\/(navigation|link)$/}, () => ({ path:"navigation",namespace:"mock" }));
        builder.onLoad({filter:/.*/, namespace:"mock"}, () => ({
          loader:"tsx", resolveDir:root,
          contents: `
            import { useSyncExternalStore } from "react";
            const subscribe = f => { addEventListener("popstate",f); return () => removeEventListener("popstate",f); };
            export const usePathname = () => useSyncExternalStore(subscribe, () => location.pathname);
            const go = href => { history.pushState({}, "", href); dispatchEvent(new Event("popstate")); };
            export const useRouter = () => ({replace:go, push:go});
            export default function Link(props) {
              return <a {...props} onClick={e=>{ e.preventDefault(); props.onClick?.(e); go(props.href); }}/>;
            }
          `,
        }));
      },
    }],
    bundle:true, write:false, jsx:"automatic", tsconfig:root+"tsconfig.json",
    define: { "process.env":"{}", "process.env.NODE_ENV":'"production"', "process.env.NEXT_PUBLIC_API_URL":'""' },
  });
  await page.route("**/*", route => {
    const path = new URL(route.request().url()).pathname;
    if (route.request().isNavigationRequest()) return route.fulfill({ contentType:"text/html", body:'<!doctype html><html lang="pt-BR" data-theme="light"><body><div id="root"></div></body></html>' });
    if (path === "/api/v1/auth/me") return route.fulfill({json:{user:{
      nome_empresa:"Horizonte Soluções em Energia Fotovoltaica", usuario_id:"teste", profile_complete:true,
      pending_legal:[], email:"teste@example.org", platform_role:"platform_admin",
    }}});
    if (/^\/brand\/autosolar-[a-z-]+\.png$/.test(path)) return route.fulfill({path:root+"public"+path});
    return route.fulfill({status:503, json:{}});
  });
  await page.goto("https://shell.invalid/projetos/demo");
  const styles = css.build(scanner.scan());
  const render = async () => {
    await page.addStyleTag({content:styles});
    await page.addScriptTag({content:outputFiles[0].text});
  };
  await render();
  await page.locator("#project-journey").waitFor();
  return render;
}

async function assertFits(page) {
  const problems = await page.evaluate(() => {
    const failures = [];
    for (const section of document.querySelectorAll("header, #project-journey")) {
      if (!section.offsetWidth) continue;
      const children = [...section.querySelectorAll("span, a, button, nav, div")]
        .filter(el => el.offsetWidth && !el.classList.contains("sr-only"));
      for (const el of [section, ...children]) {
        if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth) failures.push(el.textContent);
      }
      const controls = children.filter(el => el.matches("a, button, [role=status], [aria-current=page]"));
      for (const el of controls) {
        const a = el.getBoundingClientRect();
        for (const other of controls) {
          if (other === el || el.contains(other) || other.contains(el)) continue;
          const b = other.getBoundingClientRect();
          if (a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top) {
            failures.push(el.textContent + " × " + other.textContent);
          }
        }
      }
    }
    if (document.documentElement.scrollWidth > innerWidth) failures.push("rolagem horizontal");
    return failures;
  });
  assert.deepEqual(problems, []);
}

test("Casca com sessão sintética", async t => {
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1060, height: 800 }, reducedMotion: "reduce" });
    page.setDefaultTimeout(10000);
    const render = await mount(page);
    const button = name => page.getByRole("button", { name, exact: true });
    const journey = page.locator("#project-journey");
    const details = page.locator("#journey-details");

    await t.test("Etapa, projeto, salvamento e ação cabem sem sobreposição", async () => {
      await page.getByText("AS-2027-000123", { exact: true }).last().waitFor();
      for (const width of [1280, 1060, 1024, 768, 360, 320]) {
        await page.setViewportSize({ width, height: 780 });
        for (const theme of ["light", "dark"]) {
          await page.evaluate(mode => { document.documentElement.dataset.theme = mode; }, theme);
          await assertFits(page);
        }
        const toggle = page.locator('[aria-controls="journey-details"]');
        await toggle.press("Enter");
        await details.waitFor();
        await assertFits(page);
        await toggle.press("Enter");
        await details.waitFor({ state: "hidden" });
      }
    });

    await t.test("A jornada reaparece compacta e Continuar usa o destino do fluxo", async () => {
      await page.locator('[aria-controls="journey-details"]').click();
      await details.waitFor();
      await page.evaluate(() => { document.activeElement.blur(); window.scrollTo(0, 860); });
      await page.locator('#project-journey[data-header-hidden="true"]').waitFor({state:"attached"});
      await page.evaluate(() => window.scrollBy(0, -100));
      await page.locator('#project-journey[data-header-hidden="false"][data-compact="true"]').waitFor();
      assert.equal((await journey.boundingBox()).y, 0);
      assert.equal(await details.isVisible(), false);
      assert.match(await journey.innerText(), /Etapa 4\/7/);
      assert.match(await journey.innerText(), /AS-2027-000123/);
      assert.match(await journey.innerText(), /Salvo/);
      await page.locator("#btn-hub-continue-flow").click();
      assert.equal(await page.evaluate(() => window.destination), "documentos_concessionaria");
    });

    await t.test("Novo Projeto e histórico usam uma única seleção, sem barra global fixa", async () => {
      await page.setViewportSize({ width: 1060, height: 800 });
      const active = async id => {
        await page.locator(`#nav-${id}[aria-current="page"]`).waitFor();
        assert.deepEqual(await page.locator('aside [data-active="true"]').evaluateAll(els => els.map(el => el.id)), ["nav-" + id]);
      };
      await active("meus-projetos");
      await page.locator("#nav-dashboard").click();
      await active("dashboard");
      assert.equal(await page.locator("header:visible").evaluate(el => getComputedStyle(el.parentElement).position), "static");
      await page.locator("#cta-dashboard-novo-projeto").click();
      await active("novo-projeto");
      await page.goBack();
      await active("dashboard");
      await page.locator("#nav-novo-projeto").click();
      await active("novo-projeto");
      await page.goBack();
      await active("dashboard");
      await page.goForward();
      await active("novo-projeto");
    });

    await t.test("Preferência por usuário, tooltip de teclado e conta no desktop e no celular", async () => {
      await button("Recolher menu lateral").click();
      await button("Expandir menu lateral").waitFor();
      await page.reload();
      await render();
      await button("Expandir menu lateral").waitFor();
      await page.locator("#nav-dashboard").press("Tab");
      await page.locator("#nav-novo-projeto [role=tooltip]").waitFor();
      await button("Conta conectada").click();
      for (const id of ["nav-perfil-tecnico", "nav-politica-dados", "btn-logout"]) {
        assert.ok(await page.locator("#" + id).isVisible());
      }
      await page.locator("#nav-perfil-tecnico").click();
      await page.locator('#nav-perfil-tecnico[aria-current="page"]').waitFor();
      await button("Conta conectada").click();
      assert.ok(await page.locator("#btn-logout").isHidden());
      await page.setViewportSize({ width: 360, height: 740 });
      await button("Abrir menu").click();
      await page.locator("#nav-perfil-tecnico-mobile").waitFor();
      assert.ok(await page.locator("#nav-novo-projeto-mobile").isVisible());
      assert.ok(await page.locator("#nav-politica-dados-mobile").isVisible());
      assert.ok(await page.locator("#btn-logout-mobile").isVisible());
      await page.keyboard.press("Escape");
      await page.locator("#mobile-platform-nav").waitFor({state:"hidden"});
      await page.setViewportSize({ width: 1060, height: 800 });
      await page.route("**/api/v1/auth/me", route => route.fulfill({json: {user: {
        usuario_id: "outra-conta", profile_complete: true, pending_legal: [],
      }}}), { times: 1 });
      await page.reload();
      await render();
      await button("Recolher menu lateral").waitFor();
      assert.equal(await page.locator("#nav-painel-admin").count(), 0);
      await page.reload();
      await render();
      await button("Expandir menu lateral").click();
      await button("Recolher menu lateral").waitFor();
    });
  } finally {
    await browser.close();
  }
});
