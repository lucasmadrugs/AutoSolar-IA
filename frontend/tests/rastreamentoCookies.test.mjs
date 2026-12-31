import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

// Checklist itens 8/11/17: sem analytics nem cookie não essencial, não há
// banner de consentimento. Este teste trava a regressão silenciosa: se um
// script de medição entrar, ele quebra e obriga a decisão + consentimento
// descritos em docs/privacidade/rastreamento-e-cookies.md.

const read = (rel) => readFileSync(new URL(rel, import.meta.url), "utf8");

function fontes(dir) {
  return readdirSync(new URL(dir, import.meta.url), { withFileTypes: true })
    .flatMap((e) =>
      e.isDirectory()
        ? fontes(`${dir}${e.name}/`)
        : /\.(ts|tsx)$/.test(e.name)
          ? [`${dir}${e.name}`]
          : [],
    );
}

const RASTREADORES =
  /gtag|googletagmanager|google-analytics|plausible|posthog|mixpanel|hotjar|clarity\.ms|connect\.facebook|@vercel\/analytics|speed-insights|@sentry/i;

test("nenhum script ou dependência de analytics/rastreamento no frontend", () => {
  assert.doesNotMatch(read("../package.json"), RASTREADORES);
  for (const arquivo of fontes("../src/")) {
    assert.doesNotMatch(read(arquivo), RASTREADORES, arquivo);
  }
});

test("documento de rastreamento e cookies existe e nomeia os cookies de sessão", () => {
  const doc = read("../../docs/privacidade/rastreamento-e-cookies.md");
  assert.match(doc, /autosolar_access_token/);
  assert.match(doc, /autosolar_refresh_token/);
  assert.match(doc, /Não criar banner de cookies agora/);
});

test("botões de quantidade de módulos têm nome acessível", () => {
  const pagina = read("../src/app/projetos/novo/page.tsx");
  assert.match(pagina, /aria-label="Diminuir quantidade de módulos"/);
  assert.match(pagina, /aria-label="Aumentar quantidade de módulos"/);
});
