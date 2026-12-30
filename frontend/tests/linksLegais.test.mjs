import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url);

// URLs legadas/adivinhadas que retornavam 404 em produção (2026-12-30):
// quem digita ou tem bookmark antigo precisa cair na página real.
const REDIRECTS_LEGADOS = [
  { source: "/politica-de-privacidade", destination: "/politica-de-dados" },
  { source: "/termos", destination: "/termos-de-uso" },
];

function rotaExiste(href) {
  const caminho = href.replace(/^\//, "");
  if (!caminho) return existsSync(new URL("../src/app/page.tsx", import.meta.url));
  return (
    existsSync(new URL(`../src/app/${caminho}/page.tsx`, import.meta.url)) ||
    existsSync(new URL(`../src/app/${caminho}/route.ts`, import.meta.url))
  );
}

test("todo link interno da landing aponta para rota real", () => {
  const { acesso, landingConfig } = load("../src/components/landing/landingConfig.ts");
  const links = [
    acesso.href,
    landingConfig.login,
    landingConfig.dashboard,
    landingConfig.cadastro,
    landingConfig.termos,
    landingConfig.privacidade,
    ...landingConfig.planos.map((plano) => plano.href),
  ].filter((href) => href && href.startsWith("/"));
  for (const href of links) {
    assert.ok(rotaExiste(href), `link interno sem rota correspondente: ${href}`);
  }
});

test("URLs legadas de privacidade e termos redirecionam para as páginas reais", async () => {
  const config = load("../next.config.ts").default;
  assert.equal(typeof config.redirects, "function", "next.config.ts precisa declarar redirects()");
  const redirects = await config.redirects();
  for (const esperado of REDIRECTS_LEGADOS) {
    const encontrado = redirects.find((r) => r.source === esperado.source);
    assert.ok(encontrado, `redirect ausente: ${esperado.source}`);
    assert.equal(encontrado.destination, esperado.destination);
    assert.equal(encontrado.permanent, true, `redirect deve ser permanente: ${esperado.source}`);
    assert.ok(rotaExiste(esperado.destination), `destino sem rota real: ${esperado.destination}`);
  }
});
