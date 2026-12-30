import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url);
const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const robots = read("../src/app/robots.ts");
const sitemap = read("../src/app/sitemap.ts");
const landing = read("../src/app/page.tsx");
const waitlistLayout = read("../src/app/lista-de-espera/layout.tsx");
const landingConfig = read("../src/components/landing/landingConfig.ts");

test("siteUrl usa a configuração existente sem inventar domínio", () => {
  const { siteUrl } = load("../src/lib/siteUrl.ts");
  const previous = process.env.NEXT_PUBLIC_SITE_URL;
  try {
    delete process.env.NEXT_PUBLIC_SITE_URL;
    assert.equal(siteUrl(), "https://autosolar-ia.onrender.com");
    process.env.NEXT_PUBLIC_SITE_URL = "https://exemplo.test/";
    assert.equal(siteUrl(), "https://exemplo.test");
  } finally {
    if (previous === undefined) delete process.env.NEXT_PUBLIC_SITE_URL;
    else process.env.NEXT_PUBLIC_SITE_URL = previous;
  }
});

test("robots libera o público e fecha sistema, admin e autenticação", () => {
  assert.match(robots, /allow: "\/"/);
  for (const route of ["/admin", "/dashboard", "/projetos", "/perfil", "/login", "/cadastro"]) {
    assert.ok(robots.includes(`"${route}"`), `robots sem disallow: ${route}`);
  }
  for (const route of ["/politica-de-dados", "/termos-de-uso", "/lista-de-espera"]) {
    assert.ok(!robots.includes(`"${route}"`), `robots não deve bloquear: ${route}`);
  }
  assert.match(robots, /sitemap: `\$\{siteUrl\(\)\}\/sitemap\.xml`/);
});

test("sitemap só lista URLs públicas reais", () => {
  assert.match(sitemap, /url: `\$\{base\}\/`/);
  assert.match(sitemap, /url: `\$\{base\}\/lista-de-espera`/);
  for (const route of ["/admin", "/dashboard", "/login", "/termos-de-uso", "/politica-de-dados"]) {
    assert.ok(!sitemap.includes(`{base}${route}`), `sitemap não deve listar: ${route}`);
  }
});

test("metadados públicos honestos, sem promessa de aprovação", () => {
  for (const source of [landing, waitlistLayout]) {
    assert.match(source, /O protocolo é feito pelo integrador/);
    assert.doesNotMatch(source, /aprovação garantida|homologação garantida/i);
    assert.match(source, /canonical:/);
    assert.match(source, /openGraph:/);
    assert.match(source, /twitter:/);
  }
});

test("rodapé aponta para as páginas legais reais, não para os redirects", () => {
  assert.match(landingConfig, /termos: "\/termos-de-uso"/);
  assert.match(landingConfig, /privacidade: "\/politica-de-dados"/);
  assert.doesNotMatch(landingConfig, /politica-de-privacidade|termos: "\/termos"/);
});
