import assert from "node:assert/strict";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});
const { HelpCenter } = load("../src/components/HelpCenter.tsx");

test("Ajuda abre um diálogo nomeado com índice de perguntas nativas", () => {
  const html = renderToStaticMarkup(createElement(HelpCenter));
  assert.match(html, /<button[^>]*aria-haspopup="dialog"[^>]*>.*Ajuda<\/button>/);
  const id = html.match(/<dialog aria-labelledby="([^"]+)"/)?.[1];
  assert.ok(id && html.includes(`<h2 id="${id}"`));
  assert.match(html, /Central de ajuda<\/h2>/);
  assert.equal(html.match(/<summary /g)?.length, 7);
});

test("Ajuda delimita exportação, responsabilidade e suporte sem oferecer contato", () => {
  const html = renderToStaticMarkup(createElement(HelpCenter));
  assert.match(html, /somente em PDF/);
  assert.match(html, /projeto pago ou uma concessão/);
  assert.match(html, /módulo em estudo/);
  assert.match(html, /Corrigir/);
  assert.match(html, /responsável técnico da integradora emite e assina/);
  assert.match(html, /integrador confere .* e protocola/);
  assert.match(html, /não garante aprovação/);
  assert.match(html, /Canal de suporte pendente/);
  assert.doesNotMatch(html, /href=|R\$|@/);
});
