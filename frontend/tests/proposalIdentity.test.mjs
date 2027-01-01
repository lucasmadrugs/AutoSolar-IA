import { test } from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});
const { ProposalLiveCoverPreview, ProposalBrandingPanel, DEFAULT_PROPOSAL_BRANDING } =
  load("../src/components/proposal/ProposalBrandingPanel.tsx");
const { companyTerms, readTerms, ProposalTermsFields } =
  load("../src/components/proposal/ProposalTermsFields.tsx");
const render = (component, props) => renderToStaticMarkup(createElement(component, props));

test("capa clara usa as três cores, contato e logo da empresa, sem marca da plataforma", () => {
  const branding = { ...DEFAULT_PROPOSAL_BRANDING, primary_color: "#301060", accent_color: "#FAC310", highlight_color: "#124734" };
  const logoUrl = "/logo-sintetico.png";
  const previewSummary = { companyName: "Sol & Luz", phone: "(00) 00000-0000" };
  const html = render(ProposalLiveCoverPreview, { branding, logoUrl, previewSummary });
  assert.match(html, /data-document-paper="true"/);
  for (const text of ["Sol &amp; Luz", previewSummary.phone, logoUrl, "rgb(48, 16, 96)", "#FAC310", "rgb(18, 71, 52)"]) {
    assert.ok(html.includes(text), text);
  }
  assert.doesNotMatch(html, /autosolar/i);
  const missing = render(ProposalLiveCoverPreview, { branding: { ...branding, show_company_logo: false }, logoUrl });
  assert.doesNotMatch(missing, /logo-sintetico/);
  assert.match(missing, /Informe a razão social/);
  assert.match(missing, /Informe o telefone/);
  const panel = render(ProposalBrandingPanel, { branding, logoUrl: null, onChange() {} });
  assert.match(panel, /Logotipo ausente/);
  assert.equal((panel.match(/type="color"/g) ?? []).length, 3);
});

test("padrões da empresa preservam condições sem copiar contrato, cenário ou preço do projeto", () => {
  const defaults = companyTerms({ sales_consultant: "Marina", card_terms: "Duas parcelas",
    contract: { client: "Origem" }, downside_pct: 12, final_price_brl: 100 });
  assert.equal(defaults.offer_cash, false);
  assert.equal(defaults.finance_months, null);
  assert.equal(defaults.card_terms, "Duas parcelas");
  for (const key of ["contract", "downside_pct", "final_price_brl"]) assert.ok(!(key in defaults));
  const html = render(ProposalTermsFields, { terms: readTerms(defaults), profile: null, defaults: true, change() {} });
  assert.match(html, /Duas parcelas/);
  assert.match(html, /Marina/);
  assert.doesNotMatch(html, /proposal-downside_pct|Origem/);
});
