import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { groupAuditChecklist } from "../src/lib/auditBuckets.ts";

const frontendRoot = path.resolve(import.meta.dirname, "..");

test("groupAuditChecklist separa os 4 buckets corretamente", () => {
  const groups = groupAuditChecklist([
    { code: "A", title: "Erro export", status: "error", detail: "", recommendation: null, bucket: "bloqueia_exportacao" },
    { code: "B", title: "Erro proto", status: "error", detail: "", recommendation: null },
    { code: "C", title: "Confirma RT", status: "warning", detail: "", recommendation: null },
    { code: "D", title: "RT completo", status: "ok", detail: "", recommendation: null, bucket: "informacao" },
  ]);
  assert.deepEqual(
    groups.map((g) => [g.bucket, g.items.map((i) => i.code)]),
    [
      ["bloqueia_exportacao", ["A"]],
      ["bloqueia_protocolo", ["B"]],
      ["confirmacao_rt", ["C"]],
      ["informacao", ["D"]],
    ],
  );
});

test("HomologationDossierTab é somente leitura e sem vazamento Energisa/Neo", () => {
  const src = fs.readFileSync(
    path.join(frontendRoot, "src/components/homologation/HomologationDossierTab.tsx"),
    "utf8",
  );
  for (const forbidden of [
    "EnergisaSurvey",
    "EnergisaForms",
    "Anexos da Energisa",
    "NDU-001",
    "NDU 013.04",
    "Anexo III",
    "SUBGROUP_OPTIONS",
    "handleSaveConfig",
    "saveProjectHomologationConfig",
    "previewProjectHomologation",
    "uploadHomologationPhoto",
    "createEquipmentDocument",
    "neo_oficiais",
    "Ordem medidor",
    "<input type=\"text\"",
    "<Select",
  ]) {
    assert.equal(src.includes(forbidden), false, `Encontrado termo proibido em Avançado: ${forbidden}`);
  }
  assert.match(src, /honest_status\?\.rotulo/);
  assert.match(src, /mod\.rotulo/);
});

test("NeoPortalGdPanel não usa iframe nem captura senha/login", () => {
  const src = fs.readFileSync(
    path.join(frontendRoot, "src/components/guided-flow/NeoPortalGdPanel.tsx"),
    "utf8",
  );
  assert.equal(src.toLowerCase().includes("<iframe"), false);
  assert.equal(src.toLowerCase().includes("type=\"password\""), false);
  assert.match(src, /target="_blank"/);
  assert.match(src, /rel="noopener noreferrer"/);
});
