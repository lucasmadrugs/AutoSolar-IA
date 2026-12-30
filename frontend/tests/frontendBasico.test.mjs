import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const layout = read("../src/app/layout.tsx");
const manifest = read("../src/app/manifest.ts");
const catalogo = read("../src/app/catalogo/page.tsx");
const biblioteca = read("../src/app/biblioteca/page.tsx");

test("theme-color acompanha claro e escuro e manifest usa a identidade", () => {
  assert.match(layout, /prefers-color-scheme: light.*#f6f2e9/s);
  assert.match(layout, /prefers-color-scheme: dark.*#11182b/s);
  assert.match(manifest, /theme_color: "#11182b"/);
  assert.match(manifest, /background_color: "#f6f2e9"/);
  assert.match(manifest, /\/icon\.png/);
  assert.doesNotMatch(manifest, /aprova|homologa/i);
});

test("catálogo e biblioteca anunciam carregamento de forma acessível", () => {
  assert.match(catalogo, /<SkeletonGroup label="Carregando catálogo…"/);
  assert.match(biblioteca, /role="status" aria-busy="true"/);
});

test("buscas da biblioteca têm label e teclado de busca", () => {
  for (const label of [
    "Buscar datasheet por fabricante",
    "Pesquisar concessionária, UF, norma ou modelo",
    "Pesquisar registro INMETRO, fabricante ou modelo",
  ]) {
    assert.match(biblioteca, new RegExp(`aria-label="${label}`));
  }
  assert.equal((biblioteca.match(/type="search"/g) || []).length, 3);
  assert.equal((biblioteca.match(/autoComplete="off"/g) || []).length, 3);
});
