import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const logo = read("../src/components/brand/AutoSolarLogo.tsx");
const header = read("../src/components/landing/LandingHeader.tsx");
const institutional = read("../src/components/landing/Institutional.tsx");
const page = read("../src/app/page.tsx");
const layout = read("../src/app/layout.tsx");
const config = read("../next.config.ts");
const diagram = read("../src/components/landing/Diagram.tsx");

test("logo reserva espaço (sem CLS) e decodifica async", () => {
  assert.match(logo, /width=\{840\}/);
  assert.match(logo, /height=\{135\}/);
  assert.match(logo, /decoding="async"/);
  assert.match(logo, /loading=\{loading\}/);
});

test("cabeçalho tem uma instância de logo com prioridade alta", () => {
  assert.equal(header.match(/<AutoSolarLogo/g).length, 1);
  assert.match(header, /fetchPriority="high"/);
});

test("logo do rodapé é lazy e busca/FAQ saem do JS inicial", () => {
  assert.match(institutional, /loading="lazy"/);
  assert.match(institutional, /dynamic\(\(\) =>\s*import\("\.\/UtilitySearch"\)/);
  assert.match(page, /dynamic\(\(\) =>\s*import\("@\/components\/landing\/Faq"\)/);
});

test("JetBrains não pré-carrega e marca pública tem cache", () => {
  assert.match(layout, /--font-jetbrains"[\s\S]*?preload: false/);
  assert.match(config, /\/brand\/:path\*/);
  assert.match(config, /stale-while-revalidate=604800/);
});

test("Genie Scroll e prancha SVG intactos", () => {
  assert.match(header, /genieIn/);
  assert.match(header, /prefers-reduced-motion/);
  assert.match(diagram, /<svg/);
  assert.doesNotMatch(diagram, /<img/);
});
