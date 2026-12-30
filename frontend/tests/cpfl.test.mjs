import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const componentPath = path.resolve(import.meta.dirname, "../src/components/guided-flow/CpflGuidedBlocks.tsx");
const typesPath = path.resolve(import.meta.dirname, "../src/lib/types.ts");
const apiPath = path.resolve(import.meta.dirname, "../src/lib/api.ts");

test("CpflGuidedBlocks implements accessible copy buttons, keyboard-scrollable tables and honest external pendencies", () => {
  const src = fs.readFileSync(componentPath, "utf8");
  assert.match(src, /type="button"/);
  assert.match(src, /role="status"/);
  assert.match(src, /aria-label=\{`Copiar \$\{label\}`\}/);
  assert.match(src, /tabIndex=\{0\}/);
  assert.match(src, /role="region"/);
  assert.match(src, /pendencias_externas_servico60/);
  assert.doesNotMatch(src, /<iframe/i);
  assert.doesNotMatch(src, /NDU 013|DIS-NOR-031/);
});

test("CPFL document keys and upload kinds are registered in types.ts and api.ts", () => {
  const types = fs.readFileSync(typesPath, "utf8");
  const api = fs.readFileSync(apiPath, "utf8");
  for (const key of ["cpfl_anexo_e", "cpfl_anexo_f", "cpfl_anexo_g1", "cpfl_anexo_g2", "cpfl_portal_mirror"]) {
    assert.ok(types.includes(`"${key}"`), `Missing doc key ${key}`);
  }
  for (const kind of ["cpfl_certidao_rt", "cpfl_certificado_inversor", "cpfl_contrato_social_pj"]) {
    assert.ok(types.includes(`"${kind}"`), `Missing upload kind ${kind}`);
  }
  assert.match(api, /cpfl_anexo_e.*docx/s);
  assert.match(api, /cpfl_anexo_f.*xlsx/s);
});

test("as caixas CPFL respeitam a precisão do G aplicável e aguardam o salvamento antes de baixar", () => {
  const step = fs.readFileSync(path.resolve(import.meta.dirname, "../src/components/guided-flow/UtilityDocumentsStep.tsx"), "utf8");
  const blocks = fs.readFileSync(componentPath, "utf8");
  assert.match(blocks, /portal\.is_alteration \? 4 : 2/);
  assert.match(step, /flow\.cpfl_portal\s*\?\s*\(creditChangeRequested \? 0\.0001 : 0\.01\)/);
  const download = step.slice(step.indexOf("<CpflGuidedBlocks"), step.indexOf("DEMAIS CONCESSIONÁRIAS"));
  assert.match(download, /await docAutosave\.flush\(\)[\s\S]*buildDocDiffs\(\)[\s\S]*return;[\s\S]*downloadHomologationDocument/);
});
