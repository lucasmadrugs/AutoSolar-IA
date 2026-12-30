import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";

const notFoundUrl = new URL("../src/app/not-found.tsx", import.meta.url);

test("página 404 amigável existe em português com volta para home e login", () => {
  assert.ok(existsSync(notFoundUrl), "src/app/not-found.tsx precisa existir");
  const fonte = readFileSync(notFoundUrl, "utf8");
  assert.match(fonte, /Página não encontrada/);
  assert.match(fonte, /href="\/"/, "404 precisa de caminho para a página inicial");
  assert.match(fonte, /href="\/login"/, "404 precisa de caminho para o login");
  assert.match(fonte, /<h1/, "404 precisa de um título principal");
  assert.doesNotMatch(
    fonte,
    /aprova[çc][ãa]o garantida|homologa[çc][ãa]o garantida/i,
    "404 não pode prometer aprovação ou homologação",
  );
});

test("alvo do skip link da landing é focável por teclado", () => {
  const pagina = readFileSync(new URL("../src/app/page.tsx", import.meta.url), "utf8");
  assert.match(pagina, /href="#conteudo"/, "skip link da landing precisa existir");
  assert.match(
    pagina,
    /<main id="conteudo" tabIndex=\{-1\}>/,
    "main#conteudo precisa de tabIndex={-1} para receber o foco do skip link",
  );
});
