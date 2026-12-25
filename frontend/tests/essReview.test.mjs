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
function render(confirmed) {
  const { EssReview } = load("../src/components/guided-flow/EssReview.tsx");
  const report = {
    notices: ["Nome original"],
    revision_changed: !confirmed,
    sources: { norm: "NDU 013 v9.0" },
    items: [
      {
        id: "assinatura",
        title: "Assinatura",
        text: "Confira o PDF",
        level: "Conferência humana",
        confirmed,
        stale: !confirmed,
        choices: { icp_brasil: "Conferi ICP-Brasil", gov_br_aceite: "Aceite expresso gov.br" },
        choice: confirmed ? "gov_br_aceite" : null,
        at: confirmed ? "2026-12-25T00:00:00Z" : null,
      },
    ],
  };
  return renderToStaticMarkup(createElement(EssReview, { report, deadlines: ["5 dias úteis"] }));
}
test("Mudança de versão pede nova revisão e gov.br fica desabilitado sem referência", () => {
  const html = render(false);
  assert.match(html, /norma ou modelo mudou/i);
  assert.match(html, /Refazer conferência/);
  assert.match(html, /5 dias úteis/);
  assert.match(html, /disabled=""[^>]*>Aceite expresso gov.br/);
  assert.doesNotMatch(html, /disabled=""[^>]*>Conferi ICP/);
});
test("Exceção gov.br registrada é distinguível da assinatura ICP", () => {
  const html = render(true);
  assert.match(html, /Aceite expresso gov.br/);
  assert.doesNotMatch(html, /Conferi ICP/);
});
