import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

// Checklist item 61: estados vazio/carregamento/erro das telas principais.
// Dashboard e Projetos: carregamento acessível (SkeletonGroup com
// role="status" + aria-busy), vazio com próximo passo (EmptyState com ação)
// e erro em PT sem detalhe interno, com botão "Tentar novamente" que
// recarrega de verdade (reloadKey na dependência do efeito). Erro de carga
// não pode virar KPI zerado nem "nenhum projeto cadastrado".
// Não há tela própria de clientes: cliente vive na lista de projetos.
const read = (rel) => readFileSync(new URL(rel, import.meta.url), "utf8");

const dashboard = read("../src/app/dashboard/page.tsx");
const projetos = read("../src/app/projetos/page.tsx");
const biblioteca = read("../src/app/biblioteca/page.tsx");
const skeleton = read("../src/components/ui/skeleton.tsx");

test("carregamento acessível: SkeletonGroup anuncia status ocupado", () => {
  assert.match(skeleton, /role="status"/);
  assert.match(skeleton, /aria-busy="true"/);
  assert.match(dashboard, /<SkeletonGroup label="Carregando indicadores do dashboard…"/);
  assert.match(projetos, /<SkeletonGroup label="Carregando projetos…"/);
  assert.match(biblioteca, /role="status" aria-busy="true"/);
});

test("vazio com próximo passo no dashboard e em projetos", () => {
  assert.match(dashboard, /title="Nenhum projeto fotovoltaico criado ainda"/);
  assert.match(dashboard, /href="\/projetos\/novo">Iniciar Primeiro Projeto/);
  assert.match(projetos, /"Nenhum projeto cadastrado ainda"/);
  assert.match(projetos, /href="\/projetos\/novo">Criar Novo Projeto/);
  assert.match(projetos, /onClick=\{clearFilters\}/);
});

test("erro em PT sem detalhe interno e com tentar novamente que recarrega", () => {
  for (const [nome, fonte] of [
    ["dashboard", dashboard],
    ["projetos", projetos],
    ["biblioteca", biblioteca],
    ["perfil", read("../src/app/perfil/page.tsx")],
  ]) {
    assert.ok(!fonte.includes("err.message"), `${nome}: mensagem crua do erro na tela`);
    assert.match(fonte, /Verifique sua conexão e tente novamente\./, nome);
    assert.match(fonte, /Tentar novamente/, nome);
    assert.match(fonte, /setReloadKey\(\(k\) => k \+ 1\)/, nome);
  }
  assert.match(dashboard, /\}, \[reloadKey\]\);/);
  assert.match(projetos, /stageFilter, reloadKey\]\);/);
});

test("erro de carga não vira zero nem vazio enganoso", () => {
  assert.match(dashboard, /<\/SkeletonGroup>\s*\) : error \? null : \(/);
  assert.match(projetos, /projects\.length === 0 && error \? null/);
});

test("Biblioteca separa falha de carga, contagens e ações dos vazios", () => {
  assert.match(biblioteca, /function retryLoad\(\) \{\s*setLoading\(true\);\s*setLoadFailed\(false\);/);
  assert.match(biblioteca, /Promise\.all\([\s\S]*?setLoadFailed\(true\)[\s\S]*?\}, \[reloadKey\]\);/);
  assert.match(biblioteca, /loadFailed \? \(\s*<StatusAlert[\s\S]*?onClick=\{retryLoad\}>Tentar novamente/);
  assert.match(biblioteca, /ready = !loading && !loadFailed/);
  assert.match(biblioteca, /ready && tab\.count/);
  assert.doesNotMatch(biblioteca, /concessionarias\.length \|\| 66/);
  for (const reset of ["setDsSearch", "setDiagSearch", "setInmetroSearch"]) {
    assert.ok(biblioteca.includes(reset + '("")'));
  }
  assert.equal((biblioteca.match(/>Limpar filtros</g) ?? []).length, 3);
});
