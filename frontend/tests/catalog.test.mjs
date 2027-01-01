import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});
const { filterItems, priceValue } = load("../src/lib/companyCatalog.ts");
const { CompanyKits, subtotalCents } = load("../src/app/catalogo/CompanyKits.tsx");
const { CompanyItems } = load("../src/app/catalogo/CompanyItems.tsx");
const { KitPicker, matchesSearch } = load("../src/components/library/KitPicker.tsx");
const render = (component, props = {}) => renderToStaticMarkup(createElement(component, props));
const item = {
  id: "item1",
  chave: "item:1",
  modelo: "Cabo solar",
  categoria: "Cabos & Infra",
  ativo: true,
  proprio: true,
  preco_unitario: null,
};
const data = { items: [], kits: [], categories: ["Geração"], can_edit: true };
const kit = {
  id: "kit",
  nome: "Residencial",
  favorito: true,
  resumo: {
    kwp: 5.55,
    kw: 5,
    modulo: "Módulo de teste",
    modulos: 10,
    inversores: [{ modelo: "Teste", quantidade: 1 }],
    itens: 3,
    sem_preco: 1,
    custo: 1200,
    estrutura: "Definir no projeto",
    tensao: 220,
  },
};

test("rota e menu respeitam o bloqueio de onboarding e estado de carga", () => {
  const page = load("../src/app/catalogo/page.tsx").default;
  assert.match(render(page), /Carregando catálogo/);
  const sidebar = readFileSync(new URL("../src/components/layout/AppSidebar.tsx", import.meta.url), "utf8");
  assert.match(sidebar, /label: "Catálogo da Empresa",\s+href: "\/catalogo"/);
  assert.match(sidebar, /onboardingLocked && !isProfileItem/);
});

test("estado vazio e lista de preços distinguem item próprio e referência sem preço", () => {
  assert.match(render(CompanyKits, { data }), /Comece pelo módulo/);
  assert.match(render(CompanyItems, { data }), /Adicione um modelo/);
  const props = { data: { ...data, items: [item, { ...item, proprio: false, chave: "global", id: null }] } };
  assert.match(render(CompanyItems, props), /Item próprio/);
  assert.match(render(CompanyItems, { ...props, global: true }), /Global sem preço próprio/);
  assert.doesNotMatch(render(CompanyItems, { data: { ...data, can_edit: false } }), /Novo item/);
});

test("busca, categoria, preço ausente, zero e arredondamento comercial", () => {
  const panel = { ...item, modelo: "Módulo 555", categoria: "Geração", preco_unitario: 0 };
  assert.deepEqual(filterItems([item, panel], "modulo", "Geração", "nome"), [panel]);
  assert.deepEqual(filterItems([panel, item], "", "Cabos & Infra", "nome"), [item]);
  assert.deepEqual(filterItems([panel, item], "", "", "faltam"), [item, panel]);
  assert.equal(priceValue(""), null);
  assert.equal(priceValue("0"), "0");
  assert.equal(priceValue("1,005"), "1.005");
  assert.throws(() => priceValue("-1"));
  assert.equal(subtotalCents({ quantidade: 1, preco_unitario: 1.005 }), 101n);
});

test("seletor mostra favorito, potência, pendências e usos, com busca por modelo ou kWp", () => {
  assert.equal(matchesSearch(kit, "modulo de teste"), true);
  assert.equal(matchesSearch(kit, "5,55"), true);
  assert.equal(matchesSearch(kit, "ausente"), false);
  const html = render(KitPicker, { kits: [kit], connection: "Bifásico" });
  for (const term of ["Favorito", "5,55", "1 sem preço", "Custo parcial", "projetos"])
    assert.ok(html.includes(term), term);
  assert.match(
    render(CompanyKits, { data: { ...data, kits: [{ ...kit, precos_divergentes: true }] } }),
    /Preços diferentes/,
  );
});

test("erro HTTP apresenta motivo sem incluir o conteúdo do catálogo", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async () => new Response(JSON.stringify({ detail: "Item indisponível." }), { status: 404 }),
  );
  const { catalogRequest } = load("../src/lib/companyCatalog.ts");
  await assert.rejects(catalogRequest("catalogo"), /Item indisponível/);
});

test("Novo Projeto preserva equipamentos e avisa quando só o BOM falha", async () => {
  const { projectEquipment } = load("../src/lib/companyCatalog.ts");
  const docs = [{ category: "module", id: "a" }, { category: "inverter", id: "b" }];
  const failed = await projectEquipment(Promise.resolve(docs), Promise.reject(new Error("privado")));
  assert.deepEqual(failed.documents, docs);
  assert.match(failed.warning, /arquivados/);
  assert.doesNotMatch(failed.warning, /privado/);
  const ready = await projectEquipment(Promise.resolve(docs), Promise.resolve({ archived: ["module:a"] }));
  assert.deepEqual(ready.documents, [docs[1]]);
  assert.equal(ready.warning, null);
  const offline = await projectEquipment(Promise.reject(new Error()), Promise.resolve({}));
  assert.equal(offline.documents, null);
  assert.match(offline.warning, /biblioteca de equipamentos/);
  const page = readFileSync(new URL("../src/app/projetos/novo/page.tsx", import.meta.url), "utf8");
  assert.match(page, /role="alert"[^>]*>\s*\{libraryWarning\}/);
});

test("cadastro privado pede código, datasheet e dados de placa sem redigitar área", () => {
  const { RegisterEquipmentForm } = load("../src/components/library/RegisterEquipmentForm.tsx");
  const html = render(RegisterEquipmentForm, { suppliers: [], customDocs: [] });
  assert.match(html, /código exato/i);
  assert.match(html, /Datasheet Técnico \(PDF obrigatório\)/);
  assert.match(html, /2%/);
  for (const name of ["length_mm", "width_mm", "thickness_mm", "voc", "isc", "vmpp", "imp",
                        "alpha_isc", "beta_voc", "gamma_pmax", "weight_kg", "warranty_product_years"]) {
    assert.ok(html.split("<input").some(tag => tag.split(">")[0].includes('name="' + name + '"') &&
      tag.split(">")[0].includes("required")), name);
  }
  assert.doesNotMatch(html, /reg-mod-area/);
});
