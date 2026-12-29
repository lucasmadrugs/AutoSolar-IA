import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { createJiti } from "jiti";

const root = fileURLToPath(new URL("../", import.meta.url));
const load = createJiti(import.meta.url);
const api = load("../src/lib/api.ts");
const ent = load("../src/lib/admin-entitlements.ts");

test("Concessões · rótulos em português e sem termos de cobrança", () => {
  assert.equal(ent.GRANT_LABELS.grant_beta_invite, "Convite beta");
  assert.equal(ent.GRANT_LABELS.grant_extra_free_project, "Projeto grátis extra");
  assert.equal(ent.GRANT_LABELS.grant_access_window, "Período de uso liberado");
  assert.match(ent.SUSPENSION_LABELS.extraction, /rascunhos livres/i);
  assert.match(ent.SUSPENSION_LABELS.login, /login/i);
  assert.equal(ent.CNPJ_STATUS_LABELS.divergent, "Divergente (empresa × perfil)");

  const panelSource = readFileSync(root + "src/components/admin/EntitlementsPanel.tsx", "utf8");
  assert.ok(panelSource.includes("<dialog"));
  assert.ok(!panelSource.includes('role="dialog"'));
  assert.ok(!panelSource.includes("aria-modal"));
  assert.ok(panelSource.includes("autoFocus"));
  assert.ok(!/pre[cç]o|mensalidade|boleto|cart[aã]o de cr[eé]dito/i.test(panelSource));
});

test("AdminShell inclui atalho para /admin/concessoes", () => {
  const shell = readFileSync(root + "src/components/admin/AdminShell.tsx", "utf8");
  assert.ok(shell.includes('href: "/admin/concessoes"'));
  assert.ok(shell.includes('label: "Concessões"'));
  assert.ok(shell.includes('sectionLabel === "Concessões"'));
});

test("ExtractionEntitlementError e parser tratam código estruturado e cancelamento", async () => {
  const err = new api.ExtractionEntitlementError(
    403,
    "IDENTITY_DRIFT_BLOCKED",
    "Outro cliente",
    { drift_fields: ["uc", "holder_doc"] },
  );
  assert.equal(err.name, "ExtractionEntitlementError");
  assert.equal(err.status, 403);
  assert.equal(err.code, "IDENTITY_DRIFT_BLOCKED");
  assert.ok(api.ENTITLEMENT_ERROR_CODES.has("FREE_PROJECT_CONFIRMATION_REQUIRED"));
  assert.ok(api.ENTITLEMENT_ERROR_CODES.has("FREE_QUOTA_EXHAUSTED"));
  assert.ok(api.ENTITLEMENT_ERROR_CODES.has("ACCOUNT_SUSPENDED"));

  const fakeRes = new Response(
    JSON.stringify({ detail: { code: "FREE_PROJECT_CONFIRMATION_REQUIRED", message: "Confirmar?" } }),
    { status: 409, headers: { "Content-Type": "application/json" } },
  );
  const parsed = await api.parseExtractionErrorResponse(fakeRes, "fallback");
  assert.equal(parsed.code, "FREE_PROJECT_CONFIRMATION_REQUIRED");
  assert.equal(parsed.message, "Confirmar?");

  const dialogSrc = readFileSync(root + "src/components/project/ExtractionEntitlementDialog.tsx", "utf8");
  assert.ok(dialogSrc.includes("<dialog"));
  assert.ok(!dialogSrc.includes('role="dialog"'));
  assert.ok(!dialogSrc.includes("aria-modal"));
  assert.ok(dialogSrc.includes("showModal()"));
  assert.ok(dialogSrc.includes("autoFocus"));

  const adminApiSrc = readFileSync(root + "src/lib/admin-api.ts", "utf8");
  assert.ok(adminApiSrc.includes('"X-Requested-With": "XMLHttpRequest"'));
});

test("CRM exibe badge e seção de sinais antifraude com link para Concessões", () => {
  const crmPage = readFileSync(root + "src/app/admin/crm/page.tsx", "utf8");
  const crmCompany = readFileSync(root + "src/components/admin/CrmCompany.tsx", "utf8");
  assert.ok(crmPage.includes("alerta(s) antifraude"));
  assert.ok(crmCompany.includes("Sinais antifraude (revisão humana)"));
  assert.ok(crmCompany.includes("/admin/concessoes?company="));
  assert.ok(crmCompany.includes("não bloqueiam automaticamente"));
});
