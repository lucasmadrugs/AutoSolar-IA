import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { groupAuditChecklist } from "../src/lib/auditBuckets.ts";

const frontendRoot = path.resolve(import.meta.dirname, "..");

test("groupAuditChecklist separa os 4 buckets corretamente e falha sem bucket válido", () => {
  const groups = groupAuditChecklist([
    { code: "A", title: "Erro export", status: "error", detail: "", recommendation: null, bucket: "bloqueia_exportacao" },
    { code: "B", title: "Erro proto", status: "error", detail: "", recommendation: null, bucket: "bloqueia_protocolo" },
    { code: "C", title: "Confirma RT", status: "warning", detail: "", recommendation: null, bucket: "confirmacao_rt" },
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
  assert.throws(
    () => groupAuditChecklist([{ code: "X", title: "Sem bucket", status: "error", detail: "", recommendation: null }]),
    /bucket/i,
  );
  assert.throws(
    () => groupAuditChecklist([{ code: "Y", title: "Inválido", status: "ok", detail: "", recommendation: null, bucket: "invalido" }]),
    /bucket/i,
  );
});

test("HomologationDossierTab é somente leitura, sem exportação e sem vazamento Energisa/Neo", () => {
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
    "downloadHomologationZip",
    "downloadHomologationUnifiedPdf",
    "downloadHomologationDocument",
    "btn-download-dossier-zip",
    "btn-download-dossier-unified-pdf",
    "neo_oficiais",
    "Ordem medidor",
    "<input type=\"text\"",
    "<Select",
  ]) {
    assert.equal(src.includes(forbidden), false, `Encontrado termo proibido em Avançado: ${forbidden}`);
  }
  assert.match(src, /honest_status\?\.rotulo/);
  assert.match(src, /mod\.rotulo/);
  assert.match(src, /revisao_final/);
});

test("NeoPortalGdPanel não usa iframe/senha, avisa snapshot não salvo e copia beneficiárias", () => {
  const src = fs.readFileSync(
    path.join(frontendRoot, "src/components/guided-flow/NeoPortalGdPanel.tsx"),
    "utf8",
  );
  assert.equal(src.toLowerCase().includes("<iframe"), false);
  assert.equal(src.toLowerCase().includes("type=\"password\""), false);
  assert.match(src, /target="_blank"/);
  assert.match(src, /rel="noopener noreferrer"/);
  assert.match(src, /Salve antes de copiar/);
  assert.match(src, /neo-portal-beneficiaries/);
  assert.match(src, /Copiar \$\{item\.label\} da beneficiária/);
});

test("NeoElektroBlocks exibe 3 blocos únicos e UtilityDocumentsStep aplica rateio a todo Grupo Neoenergia", () => {
  const blocks = fs.readFileSync(
    path.join(frontendRoot, "src/components/guided-flow/NeoElektroBlocks.tsx"),
    "utf8",
  );
  assert.match(blocks, /1\. Copiar pro Portal GD|bloco-1-portal-gd/);
  assert.match(blocks, /2\. Conferir documentos/);
  assert.match(blocks, /3\. Pendências da concessionária/);
  const step = fs.readFileSync(
    path.join(frontendRoot, "src/components/guided-flow/UtilityDocumentsStep.tsx"),
    "utf8",
  );
  assert.match(step, /const isNeoUtility = \(flow\.manifesto\?\.identidade\?\.id \?\? ""\)\.startsWith\("neoenergia"\)/);
  assert.match(step, /isNeoUtility && remoteSelfConsumption/);
  assert.match(step, /!isNeoUtility && \(/);
});
