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
const api = load("../src/lib/api.ts");
const ent = load("../src/lib/admin-entitlements.ts");

const CHROME_PATH = ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync);

const nextMocksPlugin = {
  name: "next-mocks",
  setup(b) {
    b.onResolve({ filter: /^next\/link$/ }, () => ({ path: "link", namespace: "nextlink" }));
    b.onLoad({ filter: /.*/, namespace: "nextlink" }, () => ({
      contents:
        'export default function Link({href, children, ...props}){return <a href={href} {...props}>{children}</a>}',
      loader: "jsx",
      resolveDir: root,
    }));

    b.onResolve({ filter: /^next\/image$/ }, () => ({ path: "image", namespace: "nextimage" }));
    b.onLoad({ filter: /.*/, namespace: "nextimage" }, () => ({
      contents:
        'export default function Image({src, alt, fill, unoptimized, loading, priority, ...props}){void fill; void unoptimized; void loading; void priority; return <img src={src} alt={alt} {...props} />}',
      loader: "jsx",
      resolveDir: root,
    }));

    b.onResolve({ filter: /^next\/navigation$/ }, () => ({ path: "nav", namespace: "nextnav" }));
    b.onLoad({ filter: /.*/, namespace: "nextnav" }, () => ({
      contents: `
        import { useEffect, useState } from "react";
        const listeners = new Set();
        function notify() { for (const fn of listeners) fn(window.location.search); }
        export function useRouter() {
          return {
            push(url) { window.history.pushState({}, "", url); notify(); },
            replace(url) { window.history.replaceState({}, "", url); notify(); },
          };
        }
        export function useSearchParams() {
          const [search, setSearch] = useState(() => window.location.search);
          useEffect(() => {
            listeners.add(setSearch);
            const onPop = () => setSearch(window.location.search);
            window.addEventListener("popstate", onPop);
            return () => { listeners.delete(setSearch); window.removeEventListener("popstate", onPop); };
          }, []);
          return new URLSearchParams(search);
        }
      `,
      loader: "jsx",
      resolveDir: root,
    }));

    b.onResolve({ filter: /auth\/AuthProvider$/ }, () => ({ path: "session", namespace: "session" }));
    b.onLoad({ filter: /.*/, namespace: "session" }, () => ({
      contents: 'export function useAuth(){return {user:{usuario_id:"actor", platform_role:"platform_admin"}}}',
      loader: "jsx",
      resolveDir: root,
    }));
  },
};

async function bundleEntry(code) {
  const { outputFiles } = await build({
    stdin: { contents: code, loader: "tsx", resolveDir: root },
    plugins: [nextMocksPlugin],
    define: { "process.env.NEXT_PUBLIC_API_URL": '""', "process.env.NODE_ENV": '"production"' },
    jsx: "automatic",
    bundle: true,
    write: false,
    tsconfig: root + "tsconfig.json",
  });
  return outputFiles[0].text;
}

async function compileCss(files) {
  const css = await compile(readFileSync(root + "src/app/globals.css", "utf8"), {
    base: root + "src/app",
    onDependency: () => {},
  });
  const tokens = files.flatMap((name) =>
    readFileSync(root + "src/" + name + ".tsx", "utf8").split(/[\s'"`]+/),
  );
  return css.build(tokens);
}

test("Concessões · contratos de rótulos e erros sem convite beta nem cobrança", () => {
  assert.equal("grant_beta_invite" in ent.GRANT_LABELS, false);
  assert.equal(ent.GRANT_LABELS.grant_extra_free_project, "Projeto grátis extra");
  assert.equal(ent.GRANT_LABELS.grant_access_window, "Período de uso liberado");
  assert.equal(ent.GRANT_LABELS.grant_dxf_access, "Acesso a editáveis (DXF/Excel/Word)");
  assert.equal(ent.GRANT_STATUS_LABELS.active, "Ativa");
  assert.equal(ent.GRANT_STATUS_LABELS.consumed, "Consumida");
  assert.equal(ent.GRANT_STATUS_LABELS.expired, "Vencida");
  assert.equal(ent.GRANT_STATUS_LABELS.revoked, "Revogada");
  assert.equal(ent.CNPJ_STATUS_LABELS.invalid, "Inválido");
  assert.equal(ent.CNPJ_STATUS_LABELS.divergent, "Divergente (empresa × perfil)");

  for (const label of Object.values(ent.GRANT_LABELS)) {
    assert.doesNotMatch(label, /pre[cç]o|mensalidade|boleto|cart[aã]o de cr[eé]dito/i);
  }

  for (const code of [
    "FREE_PROJECT_CONFIRMATION_REQUIRED",
    "FREE_QUOTA_EXHAUSTED",
    "IDENTITY_DRIFT_BLOCKED",
    "IDENTITY_INCOMPLETE",
    "CNPJ_LOCKED",
    "CNPJ_INVALID",
    "GRANT_ALREADY_CONSUMED",
    "ACCOUNT_SUSPENDED",
    "DXF_REQUIRES_GRANT",
  ]) {
    assert.ok(api.ENTITLEMENT_ERROR_CODES.has(code), `Falta código ${code}`);
  }
});

test("Banner, indicação pré-extração e diálogo 409 de designação no navegador", async () => {
  const bundle = await bundleEntry(`
    import { useState } from "react";
    import { createRoot } from "react-dom/client";
    import { ProjectEntitlementBanner } from "./src/components/project/ProjectEntitlementBanner";
    import { ExtractionEntitlementDialog } from "./src/components/project/ExtractionEntitlementDialog";
    import { downloadUnifilarDxf, downloadUnifilarPdf } from "./src/lib/api";

    const initial = {
      cnpj_status: "verified",
      cnpj_verified: true,
      cnpj_locked: false,
      missing_identity_fields: [],
      free_slots_total: 1,
      free_slots_used: 0,
      free_slots_remaining: 1,
      designated_project_id: null,
      is_designated_project: false,
      has_active_access_window: false,
      has_active_dxf_grant: false,
      can_extract_dxf: false,
      can_designate_here: true,
      blocked_code: null,
      blocked_message: null,
    };

    function Harness() {
      const [ent, setEnt] = useState(initial);
      const [clientClicks, setClientClicks] = useState(0);
      const [outcome, setOutcome] = useState("idle");
      return (
        <div>
          <button type="button" onClick={() => setEnt({ ...initial, cnpj_status: "divergent", cnpj_verified: false, can_designate_here: false, blocked_code: "CNPJ_DIVERGENT", blocked_message: "CNPJ diverge entre empresa e perfil." })}>
            Simular CNPJ divergente
          </button>
          <button type="button" onClick={() => setEnt({ ...initial, can_designate_here: false, missing_identity_fields: ["uc", "holder"], blocked_code: "IDENTITY_INCOMPLETE", blocked_message: "Preencha UC e titular." })}>
            Simular identidade incompleta
          </button>
          <button type="button" onClick={() => setEnt(initial)}>
            Simular livre
          </button>
          <button
            type="button"
            onClick={async () => {
              try {
                await downloadUnifilarPdf("proj-1", "AS-001", {});
                setOutcome("downloaded-pdf");
              } catch (err) {
                setOutcome(err && err.code ? err.code : String(err));
              }
            }}
          >
            Baixar PDF
          </button>
          <button
            type="button"
            onClick={async () => {
              try {
                await downloadUnifilarDxf("proj-1", "AS-001", {});
                setOutcome("downloaded-dxf");
              } catch (err) {
                setOutcome(err && err.code ? err.code : String(err));
              }
            }}
          >
            Baixar DXF
          </button>
          <p data-testid="outcome">{outcome}</p>
          <p data-testid="client-clicks">{clientClicks}</p>
          <ProjectEntitlementBanner
            projectId="proj-1"
            activeEtapa="diagramas"
            entitlement={ent}
            onEntitlementUpdated={setEnt}
            onGoToClientStep={() => setClientClicks((c) => c + 1)}
          />
          <ExtractionEntitlementDialog projectCode="AS-001" />
        </div>
      );
    }
    createRoot(document.getElementById("root")).render(<Harness />);
  `);
  const css = await compileCss([
    "components/project/ProjectEntitlementBanner",
    "components/project/ExtractionEntitlementDialog",
    "components/ui/button",
    "components/ui/status-alert",
  ]);
  const browser = await chromium.launch({ executablePath: CHROME_PATH });
  try {
    const page = await browser.newPage({ viewport: { width: 1024, height: 760 } });
    page.setDefaultTimeout(8000);
    const calls = [];
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("**/*", async (route) => {
      const req = route.request();
      if (req.resourceType() === "document") {
        return route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' });
      }
      calls.push({
        method: req.method(),
        url: req.url(),
        confirm: req.headers()["x-confirm-free-project"] || null,
      });
      if (req.url().endsWith("/entitlement/designate")) {
        return route.fulfill({
          json: {
            designated_project_id: "proj-1",
            entitlement: {
              cnpj_status: "verified",
              cnpj_verified: true,
              cnpj_locked: false,
              missing_identity_fields: [],
              free_slots_total: 1,
              free_slots_used: 0,
              free_slots_remaining: 1,
              designated_project_id: "proj-1",
              is_designated_project: true,
              has_active_access_window: false,
              can_designate_here: true,
              blocked_code: null,
              blocked_message: null,
            },
          },
        });
      }
      if (req.url().endsWith("/cad/unifilar/pdf")) {
        if (req.headers()["x-confirm-free-project"] === "1") {
          return route.fulfill({
            status: 200,
            headers: { "Content-Type": "application/pdf" },
            body: "%PDF-1.4\n%%EOF\n",
          });
        }
        return route.fulfill({
          status: 409,
          json: {
            detail: {
              code: "FREE_PROJECT_CONFIRMATION_REQUIRED",
              message: "Deseja usar o primeiro projeto grátis neste projeto em PDF?",
            },
          },
        });
      }
      if (req.url().endsWith("/cad/unifilar/dxf")) {
        return route.fulfill({
          status: 403,
          json: {
            detail: {
              code: "DXF_REQUIRES_GRANT",
              message: "No projeto grátis os diagramas saem em PDF; DXF editável exige projeto pago ou concessão.",
            },
          },
        });
      }
      return route.fulfill({ status: 404, body: "not found" });
    });

    await page.goto("https://teste.invalid/projetos/proj-1");
    await page.addStyleTag({ content: css });
    await page.addScriptTag({ content: bundle });

    // 1. Indicação pré-extração descobrível e funcional com texto honesto PDF × DXF.
    await page.getByRole("button", { name: "Indicar este projeto como o grátis" }).click();
    await page.getByText(/Este projeto está indicado como seu projeto grátis/).waitFor();
    assert.ok(calls.some((c) => c.method === "POST" && c.url.endsWith("/entitlement/designate")));

    // 2. CNPJ divergente exibe link para /perfil.
    await page.getByRole("button", { name: "Simular CNPJ divergente" }).click();
    const profileLink = page.getByRole("link", { name: "Abrir perfil da empresa" });
    assert.equal(await profileLink.getAttribute("href"), "/perfil");

    // 3. Identidade incompleta leva à etapa Cliente e UC.
    await page.getByRole("button", { name: "Simular identidade incompleta" }).click();
    await page.getByRole("button", { name: "Ir para Cliente e UC" }).click();
    assert.equal(await page.getByTestId("client-clicks").textContent(), "1");

    // 4. Fluxo 409 PDF: cancelar rejeita sem retry; confirmar reenvia com X-Confirm-Free-Project: 1.
    await page.getByRole("button", { name: "Simular livre" }).click();
    await page.getByRole("button", { name: "Baixar PDF" }).click();
    await page.locator("dialog[open]").waitFor();
    await page.getByText(/diagramas e documentos saem somente em PDF; DXF, Excel do memorial e modelos editáveis/i).waitFor();
    await page.getByRole("button", { name: "Agora não" }).click();
    await page.waitForFunction(
      () => document.querySelector('[data-testid="outcome"]')?.textContent === "FREE_PROJECT_CONFIRMATION_CANCELLED",
    );
    assert.equal(calls.filter((c) => c.confirm === "1").length, 0);

    await page.getByRole("button", { name: "Baixar PDF" }).click();
    await page.locator("dialog[open]").waitFor();
    await page.getByRole("button", { name: "Confirmar e baixar" }).click();
    await page.waitForFunction(
      () => document.querySelector('[data-testid="outcome"]')?.textContent === "downloaded-pdf",
    );
    assert.equal(calls.filter((c) => c.confirm === "1").length, 1);

    // 5. DXF sem direito devolve DXF_REQUIRES_GRANT sem abrir diálogo do projeto grátis.
    await page.getByRole("button", { name: "Baixar DXF" }).click();
    await page.waitForFunction(
      () => document.querySelector('[data-testid="outcome"]')?.textContent === "DXF_REQUIRES_GRANT",
    );
    assert.equal(await page.locator("dialog[open]").count(), 0);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});

test("DiagramViewport renderiza PNG rasterizado queimado diretamente sem envolver em SVG", async () => {
  const tinyPngDataUri =
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=";
  const bundle = await bundleEntry(`
    import { createRoot } from "react-dom/client";
    import { DiagramViewport } from "./src/components/cad/DiagramViewport";
    createRoot(document.getElementById("root")).render(
      <div style={{ width: 600, height: 400 }}>
        <div style={{ height: 400 }}>
          <DiagramViewport svg="${tinyPngDataUri}" alt="Prancha prévia queimada" ratio={1.5} zones={[]} />
        </div>
        <div style={{ height: 400 }}>
          <DiagramViewport svg={'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"></svg>'} alt="Prancha liberada SVG" ratio={1.5} zones={[]} />
        </div>
      </div>
    );
  `);
  const browser = await chromium.launch({ executablePath: CHROME_PATH });
  try {
    const page = await browser.newPage({ viewport: { width: 800, height: 900 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("**/*", (route) =>
      route.request().resourceType() === "document"
        ? route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' })
        : route.abort(),
    );
    await page.goto("https://teste.invalid/diagramas");
    await page.addScriptTag({ content: bundle });
    const burnedImg = page.getByAltText("Prancha prévia queimada");
    const svgImg = page.getByAltText("Prancha liberada SVG");
    await burnedImg.waitFor();
    await svgImg.waitFor();
    assert.equal(await burnedImg.getAttribute("src"), tinyPngDataUri);
    assert.ok((await svgImg.getAttribute("src")).startsWith("data:image/svg+xml;charset=utf-8,"));
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});

test("EntitlementsPanel · busca sem PII na URL, status das concessões, motivo público separado e correções", async () => {
  const bundle = await bundleEntry(`
    import { createRoot } from "react-dom/client";
    import { EntitlementsPanel } from "./src/components/admin/EntitlementsPanel";
    createRoot(document.getElementById("root")).render(<EntitlementsPanel />);
  `);
  const css = await compileCss([
    "components/admin/EntitlementsPanel",
    "components/ui/button",
    "components/ui/badge",
    "components/ui/card",
    "components/ui/input",
    "components/ui/status-alert",
  ]);
  const baseDetail = {
    company_id: "co-1",
    company_name: "Solar Alfa",
    cnpj_masked: "12.***.***/****-95",
    cnpj_hash: "v1:" + "a".repeat(64),
    cnpj_status: "verified",
    cnpj_verified: true,
    cnpj_locked: true,
    company_deleted: false,
    suspension_scope: null,
    suspended_at: null,
    suspension_reason_public: null,
    base_free_total: 1,
    extra_free_granted: 1,
    free_slots_total: 2,
    free_slots_used: 1,
    free_slots_remaining: 1,
    consumed_project_ids: ["proj-used-1"],
    designated_project_id: "proj-used-1",
    has_active_access_window: false,
    active_access_window_expires_at: null,
    has_active_dxf_grant: true,
    active_dxf_grant_expires_at: null,
    projects_count: 1,
    users: [],
    grants: [
      { id: "g-active", event_type: "grant_extra_free_project", status: "active", expires_at: null, reason: "Extra livre", actor_usuario_id: "adm", actor_nome: "Admin", created_at: "2026-12-20T12:00:00Z", revoked: false, revoked_at: null, revoked_by_nome: null, consumed_project_id: null },
      { id: "g-used", event_type: "grant_extra_free_project", status: "consumed", expires_at: null, reason: "Extra usado", actor_usuario_id: "adm", actor_nome: "Admin", created_at: "2026-12-19T12:00:00Z", revoked: false, revoked_at: null, revoked_by_nome: null, consumed_project_id: "proj-used-1" },
      { id: "g-exp", event_type: "grant_extra_free_project", status: "expired", expires_at: "2026-12-01T12:00:00Z", reason: "Extra vencido", actor_usuario_id: "adm", actor_nome: "Admin", created_at: "2026-11-01T12:00:00Z", revoked: false, revoked_at: null, revoked_by_nome: null, consumed_project_id: null },
      { id: "g-rev", event_type: "grant_access_window", status: "revoked", expires_at: "2026-12-30T12:00:00Z", reason: "Janela antiga", actor_usuario_id: "adm", actor_nome: "Admin", created_at: "2026-12-10T12:00:00Z", revoked: true, revoked_at: "2026-12-11T12:00:00Z", revoked_by_nome: "Admin", consumed_project_id: null },
    ],
    extractions_summary: { total: 2, by_type: { cad_dxf: 2 } },
    fraud_alerts: [
      {
        signal_type: "rt_registration",
        signal_label: "RT repetido",
        distinct_cnpjs_count: 2,
        other_company_ids: ["co-other"],
        other_companies: [
          { company_id: "co-other", company_name: "Beta Solar", cnpj_masked: "41.***.***/****-09", cnpj_hash_short: "bbbbbbbb", deleted: false },
        ],
        last_seen_at: "2026-12-20T12:00:00Z",
      },
    ],
    timeline: [],
  };

  const browser = await chromium.launch({ executablePath: CHROME_PATH });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    page.setDefaultTimeout(8000);
    const reqs = [];
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("**/*", async (route) => {
      const req = route.request();
      if (req.resourceType() === "document") {
        return route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' });
      }
      const url = req.url();
      const hdrs = req.headers();
      const body = req.method() === "POST" ? req.postDataJSON() : null;
      reqs.push({ method: req.method(), url, hdrs, body });

      if (url.includes("/api/admin/entitlements/companies?")) {
        return route.fulfill({
          json: {
            total: 1,
            page: 1,
            page_size: 20,
            search_truncated: false,
            items: [{
              company_id: "co-1",
              company_name: "Solar Alfa",
              cnpj_masked: "12.***.***/****-95",
              cnpj_status: "verified",
              cnpj_verified: true,
              cnpj_locked: true,
              free_slots_total: 2,
              free_slots_used: 1,
              free_slots_remaining: 1,
              has_active_access_window: false,
              active_access_window_expires_at: null,
              suspension_scope: null,
              fraud_alerts_count: 1,
              extractions_count: 2,
              projects_count: 1,
            }],
          },
        });
      }
      if (url.endsWith("/api/admin/entitlements/by-cnpj") || url.endsWith("/api/admin/entitlements/companies/co-1")) {
        return route.fulfill({ json: baseDetail });
      }
      if (url.endsWith("/suspend")) {
        return route.fulfill({
          json: {
            event_id: "ev-susp",
            event_type: "suspend_company",
            detail: { ...baseDetail, suspension_scope: body.scope, suspension_reason_public: body.public_reason },
          },
        });
      }
      if (url.endsWith("/correct-cnpj")) {
        return route.fulfill({
          json: { event_id: "ev-cnpj", event_type: "correct_company_cnpj", detail: baseDetail },
        });
      }
      return route.fulfill({ status: 404, body: "not found" });
    });

    await page.goto("https://teste.invalid/admin/concessoes");
    await page.addStyleTag({ content: css });
    await page.addScriptTag({ content: bundle });

    // Consulta por CNPJ via header X-Admin-Cnpj, nunca na URL.
    await page.getByLabel("Consultar histórico por CNPJ").fill("12.345.678/0001-95");
    await page.getByRole("button", { name: "Abrir CNPJ" }).click();
    await page.getByText("Resumo do direito por CNPJ").waitFor();
    const byCnpjReq = reqs.find((r) => r.url.endsWith("/by-cnpj"));
    assert.ok(byCnpjReq);
    assert.equal(byCnpjReq.hdrs["x-admin-cnpj"], "12.345.678/0001-95");
    assert.doesNotMatch(decodeURIComponent(byCnpjReq.url), /12345678|12\.345/);

    // Opção beta invite não existe no select; grant_dxf_access existe; status das concessões aparecem e só ativa exibe Revogar.
    const grantOpts = await page.getByLabel("Tipo de concessão").locator("option").allTextContents();
    assert.ok(!grantOpts.some((t) => /convite beta/i.test(t)));
    assert.ok(grantOpts.some((t) => /Acesso a editáveis \(DXF\/Excel\/Word/i.test(t)));
    assert.equal(
      await page.getByLabel("Tipo de concessão").locator('option[value="grant_dxf_access"]').count(),
      1,
    );
    await page.getByText(/Editáveis liberados/).waitFor();
    for (const statusLabel of ["Ativa", "Consumida", "Vencida", "Revogada"]) {
      await page.getByText(statusLabel, { exact: true }).waitFor();
    }
    assert.equal(await page.getByRole("button", { name: "Revogar", exact: true }).count(), 1);

    // Link da outra empresa no alerta antifraude.
    const otherLink = page.getByRole("link", { name: /Beta Solar/ });
    assert.equal(await otherLink.getAttribute("href"), "/admin/concessoes?company=co-other");

    // Suspender empresa com motivo interno e mensagem pública separados.
    await page.getByLabel("Motivo interno (restrito ao Admin)").fill("Análise interna reserva");
    await page.getByLabel("Mensagem pública ao usuário (opcional)").fill("Entre em contato com o suporte.");
    await page.getByRole("button", { name: "Suspender empresa" }).click();
    await page.locator("dialog[open]").waitFor();
    await page.getByRole("button", { name: "Confirmar ação" }).click();
    await page.getByText(/Empresa suspensa com motivo interno separado/).waitFor();
    const suspReq = reqs.find((r) => r.url.endsWith("/suspend"));
    assert.equal(suspReq.hdrs["x-requested-with"], "XMLHttpRequest");
    assert.equal(suspReq.body.reason, "Análise interna reserva");
    assert.equal(suspReq.body.public_reason, "Entre em contato com o suporte.");

    // Corrigir CNPJ congelado via dialog.
    await page.getByLabel("Novo CNPJ válido").fill("41.829.310/0001-09");
    await page.getByLabel("Motivo da correção do CNPJ").fill("Erro de digitação comprovado");
    await page.getByRole("button", { name: "Corrigir CNPJ" }).click();
    await page.locator("dialog[open]").waitFor();
    await page.getByRole("button", { name: "Confirmar ação" }).click();
    await page.getByText(/CNPJ corrigido com evento no livro imutável/).waitFor();
    const fixReq = reqs.find((r) => r.url.endsWith("/correct-cnpj"));
    assert.equal(fixReq.hdrs["x-requested-with"], "XMLHttpRequest");
    assert.equal(fixReq.body.new_cnpj, "41.829.310/0001-09");
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});

test("CrmCompany exibe identificação da outra empresa nos sinais antifraude", async () => {
  const bundle = await bundleEntry(`
    import { createRoot } from "react-dom/client";
    import { CrmCompany } from "./src/components/admin/CrmCompany";
    const card = {
      id: "card-1",
      name: "Empresa Alfa",
      archived: false,
      company: {
        id: "co-1",
        name: "Empresa Alfa",
        cnpj_masked: "12.***.***/****-95",
        cnpj_verified: true,
        created_at: "2026-12-01T12:00:00Z",
        last_activity_at: null,
        profile_complete: true,
        projects: 1,
        exports: 1,
        consumed_at: null,
        same_cnpj_consumed_at: null,
        granted_at: null,
        entitlement: {
          free_slots_used: 1,
          free_slots_total: 1,
          free_slots_remaining: 0,
          has_active_access_window: false,
          suspension_scope: null,
        },
        fraud_alerts: [{
          signal_type: "rt_registration",
          signal_label: "RT repetido",
          distinct_cnpjs_count: 2,
          other_company_ids: ["co-2"],
          other_companies: [{
            company_id: "co-2",
            company_name: "Empresa Irmã",
            cnpj_masked: "41.***.***/****-09",
            cnpj_hash_short: "abcdef12",
            deleted: false,
          }],
        }],
      },
    };
    createRoot(document.getElementById("root")).render(<CrmCompany card={card} save={() => {}} />);
  `);
  const browser = await chromium.launch({ executablePath: CHROME_PATH });
  try {
    const page = await browser.newPage({ viewport: { width: 640, height: 640 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("**/*", (route) =>
      route.request().resourceType() === "document"
        ? route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' })
        : route.abort(),
    );
    await page.goto("https://teste.invalid/admin/crm");
    await page.addScriptTag({ content: bundle });
    await page.getByText(/Sinais antifraude \(revisão humana\)/).waitFor();
    assert.equal(
      await page.getByRole("link", { name: "Gerenciar em Concessões" }).getAttribute("href"),
      "/admin/concessoes?company=co-1",
    );
    assert.equal(
      await page.getByRole("link", { name: /Empresa Irmã/ }).getAttribute("href"),
      "/admin/concessoes?company=co-2",
    );
    assert.equal(await page.getByText(/convite beta/i).count(), 0);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});

test("DiagramTemplatePreviewModal renderiza PNG queimado diretamente e exibe erro DXF_REQUIRES_GRANT em alert", async () => {
  const tinyPngDataUri =
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=";
  const bundle = await bundleEntry(`
    import { createRoot } from "react-dom/client";
    import { DiagramTemplatePreviewModal } from "./src/components/library/DiagramTemplatePreviewModal";
    createRoot(document.getElementById("root")).render(
      <DiagramTemplatePreviewModal
        target={{
          utilityKey: "UNIVERSAL_ABNT",
          utilityName: "Universal ABNT",
          initialMode: "complete",
          initialSheet: "A3",
          isUniversal: true,
        }}
        onClose={() => {}}
      />
    );
  `);
  const css = await compileCss([
    "components/library/DiagramTemplatePreviewModal",
    "components/ui/button",
    "components/ui/badge",
    "components/ui/dialog",
  ]);
  const browser = await chromium.launch({ executablePath: CHROME_PATH });
  try {
    const page = await browser.newPage({ viewport: { width: 1200, height: 860 } });
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("**/*", async (route) => {
      const req = route.request();
      if (req.resourceType() === "document") {
        return route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' });
      }
      if (req.url().includes("/concessionarias/diagram-library/preview")) {
        return route.fulfill({
          json: {
            diagram_model_title: "Universal ABNT — Unifilar Completo",
            norm_code: "ABNT NBR 16690",
            requires_visible_ac_disconnect: false,
            svg_preview: tinyPngDataUri,
            preview_watermark_applied: true,
            dxf_entity_count: 120,
            layers: [{ name: "UNIFILAR", color_hex: "#0f172a", description: "Camada principal" }],
            title_block: { stamp_layout: "ABNT" },
            mandatory_notes: ["Nota técnica de referência"],
          },
        });
      }
      if (req.url().includes("/concessionarias/diagram-library/dxf")) {
        return route.fulfill({
          status: 403,
          json: {
            detail: {
              code: "DXF_REQUIRES_GRANT",
              message: "Arquivo .DXF editável exige projeto pago ou concessão de acesso DXF.",
            },
          },
        });
      }
      return route.fulfill({ status: 404, body: "not found" });
    });

    await page.goto("https://teste.invalid/biblioteca");
    await page.addStyleTag({ content: css });
    await page.addScriptTag({ content: bundle });

    const img = page.getByAltText("Prévia do modelo Universal ABNT — Unifilar Completo");
    await img.waitFor();
    const src = await img.getAttribute("src");
    assert.equal(src, tinyPngDataUri);
    assert.ok(!src.startsWith("data:image/svg+xml"));

    await page.getByText(/Prévia rasterizada com marca d'água/).waitFor();
    await page.getByRole("button", { name: "Baixar .DXF (A3)" }).click();
    const alert = page.getByRole("alert");
    await alert.waitFor();
    assert.match(await alert.textContent(), /DXF|concessão/i);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});
