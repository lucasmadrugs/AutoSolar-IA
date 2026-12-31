import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const theme = read("../src/components/landing/landingTheme.ts");
const toggle = read("../src/components/landing/ThemeToggle.tsx");
const header = read("../src/components/landing/LandingHeader.tsx");
const page = read("../src/app/page.tsx");
const notFound = read("../src/app/not-found.tsx");
const css = read("../src/components/landing/landing.module.css");

test("primeira visita é clara mesmo com dispositivo escuro; escolha salva vence", async () => {
  const { resolveLandingTheme } = await import("../src/components/landing/landingTheme.ts");
  assert.equal(resolveLandingTheme(null, true), "light", "sem escolha salva, claro sempre");
  assert.equal(resolveLandingTheme(null, false), "light");
  assert.equal(resolveLandingTheme("dark", false), "dark", "dark manual persiste");
  assert.equal(resolveLandingTheme("light", true), "light");
  assert.equal(resolveLandingTheme("system", true), "dark", "Sistema explícito acompanha o dispositivo");
  assert.equal(resolveLandingTheme("system", false), "light");
  assert.match(theme, /localStorage\.getItem\("\$\{LANDING_THEME_KEY\}"\)/);
});

test("alternância persiste em localStorage e aplica o atributo de escopo", () => {
  assert.match(toggle, /localStorage\.setItem\(LANDING_THEME_KEY, next\)/);
  assert.match(toggle, /setAttribute\(LANDING_THEME_ATTRIBUTE, next\)/);
  assert.match(toggle, /aria-pressed/);
  assert.match(toggle, /Ativar modo escuro/);
  assert.match(toggle, /Ativar modo claro/);
  assert.match(header, /<ThemeToggle \/>/, "toggle precisa estar visível no cabeçalho");
});

test("script anti-flash roda antes do conteúdo da landing e da 404", () => {
  assert.ok(
    page.indexOf("<LandingThemeScript />") < page.indexOf("<LandingHeader"),
    "script do tema precisa vir antes do cabeçalho/conteúdo",
  );
  assert.match(notFound, /landingThemeScript/);
  assert.match(notFound, /s\.landing/, "404 reutiliza o wrapper isolado da landing");
});

test("escopo isolado: overrides só dentro de .landing, sem token global novo", () => {
  const bloco = css.slice(css.indexOf('html[data-landing-theme="dark"]) .landing {'));
  assert.match(bloco, /--surface: #0c1220;/);
  assert.match(bloco, /color-scheme: dark;/);
  assert.doesNotMatch(css, /:global\(html\[data-landing-theme="dark"\]\)\s*\{[^}]*--surface/);
});

function luminance(hex) {
  const channels = hex
    .replace("#", "")
    .match(/../g)
    .map((value) => parseInt(value, 16) / 255)
    .map((value) => (value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4));
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

function contrast(foreground, background) {
  const [light, dark] = [luminance(foreground), luminance(background)].sort(
    (a, b) => b - a,
  );
  return (light + 0.05) / (dark + 0.05);
}

test("contraste AA (>= 4,5:1) dos pares de texto do modo escuro", () => {
  const pares = [
    ["#f4f1e8", "#0c1220", "texto principal sobre fundo"],
    ["#c3cad9", "#0c1220", "texto secundário sobre fundo"],
    ["#c3cad9", "#121a2e", "texto secundário sobre faixa sutil"],
    ["#aab4c8", "#0c1220", "texto discreto sobre fundo"],
    ["#ffb52e", "#0c1220", "âmbar de destaque sobre fundo"],
    ["#11182b", "#f5a114", "botão primário âmbar"],
    ["#cfc6ae", "#11182b", "seções já escuras (cobertura/rodapé)"],
    ["#7fe3c3", "#0e2e26", "selo de status"],
  ];
  for (const [fg, bg, rotulo] of pares) {
    assert.ok(
      contrast(fg, bg) >= 4.5,
      `${rotulo}: ${contrast(fg, bg).toFixed(2)}:1 abaixo de AA`,
    );
  }
});
