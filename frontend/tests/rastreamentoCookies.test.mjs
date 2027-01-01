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
        : e.isFile() && !/\.(?:png|jpe?g|gif|webp|ico|woff2?|ttf|mp4|webm|pdf)$/i.test(e.name)
          ? [`${dir}${e.name}`]
          : [],
    );
}

// A biblioteca usa "segment" como propriedade de fornecedor. Procurar a
// dependência, os endpoints ou a API do SDK evita bloquear esse campo.
const RASTREADORES = new RegExp([
  /gtag|googletagmanager|google-analytics|plausible|posthog|mixpanel|hotjar|clarity\.ms/,
  /connect\.facebook|fbevents|umami|matomo|@sentry|sentry-sdk/,
  /@vercel\/analytics|speed-insights|\/_vercel\/insights/,
  /@segment\/|\bsegment\.(?:com|io|load|track|identify|page)\b|\bsegment[-_]analytics|["']segment["']|^\s*segment\b(?!\s*:)/,
].map((padrao) => padrao.source).join("|"), "im");

test("sem rastreadores nas dependências, no código ou nos arquivos públicos", () => {
  const arquivos = [
    "../package.json", "../../backend/requirements.txt",
    ...fontes("../src/"), ...fontes("../public/"),
  ];
  const encontrados = arquivos.filter((arquivo) => RASTREADORES.test(read(arquivo)));
  assert.deepEqual(encontrados, []);
});

test("detecta scripts e SDKs de medição sem confundir o campo segment da biblioteca", () => {
  for (const exemplo of [
    "https://cdn.segment.com/analytics.js", "https://api.segment.io/v1/track",
    "@segment/analytics-next", "segment-analytics-python==2", "segment>=1",
    "fbevents.js", "umami.track()", "matomo.js", "/_vercel/insights/script.js",
  ]) {
    assert.match(exemplo, RASTREADORES);
  }
  assert.doesNotMatch("segment: string; segment: sup.segment", RASTREADORES);
});

test("documento de rastreamento e cookies existe e nomeia os cookies de sessão", () => {
  const doc = read("../../docs/privacidade/rastreamento-e-cookies.md");
  assert.match(doc, /autosolar_access_token/);
  assert.match(doc, /autosolar_refresh_token/);
  assert.match(doc, /Não criar banner de cookies agora/);
});

test("campo e botões de quantidade de módulos têm nome acessível", () => {
  const pagina = read("../src/app/projetos/novo/page.tsx");
  assert.match(pagina, /<Label htmlFor="wizard-module-count">Quantidade de Módulos<\/Label>/);
  assert.match(pagina, /<Input\s+id="wizard-module-count"\s+type="number"/);
  assert.match(pagina, /aria-label="Diminuir quantidade de módulos"/);
  assert.match(pagina, /aria-label="Aumentar quantidade de módulos"/);
});
