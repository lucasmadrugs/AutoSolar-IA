import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync as read } from "node:fs";
const readFileSync = (path) => read(new URL("../" + path, import.meta.url), "utf8");
import { mirrorGroups, copyBlock, copyValue } from "../src/lib/artMirror.ts";

test("Espelho usa a fonte atual e copia em bloco sem CPF completo, chave ou log", async () => {
  const draft = {
    client_site: { client_name: "Pessoa de teste", client_document: "00000000000" },
    responsible: {},
    quantification: { system_power_kwp: 6 },
    validation_code: "CODIGO_PRIVADO",
  };
  const groups = mirrorGroups(draft);
  const block = copyBlock(groups, "Texto livre");
  assert.match(block, /Pessoa de teste/);
  assert.match(block, /6 kWp/);
  assert.match(block, /Texto livre/);
  assert.doesNotMatch(block, /00000000000|CODIGO_PRIVADO|undefined|NaN|R\$/);
  const doc = groups.flatMap((g) => g.fields).find((f) => f.key === "client_document");
  assert.doesNotMatch(doc.value, /00000000000/);
  const writes = [];
  await copyValue(doc.value, { writeText: async (t) => writes.push(t) });
  await copyValue(block, { writeText: async (t) => writes.push(t) });
  assert.deepEqual(writes, [doc.value, block]);
  draft.client_site.client_name = "Nome atualizado";
  assert.match(copyBlock(mirrorGroups(draft), ""), /Nome atualizado/);
});

test("Fluxo orienta emissão externa, sem gerador ou logs de cópia", () => {
  const tab = readFileSync("src/components/art/ArtMirrorTab.tsx", "utf8");
  assert.match(tab, /Emita no CREA\/CFT/);
  assert.match(tab, /não emite ART\/TRT/);
  for (const path of [
    "lib/artMirror.ts",
    "components/art/ArtMirrorTab.tsx",
    "components/landing/Faq.tsx",
    "components/landing/ProjectDemo.tsx",
    "app/cadastro/page.tsx",
  ]) {
    assert.doesNotMatch(
      readFileSync("src/" + path, "utf8"),
      /console\.|downloadProjectArtPdf|gerar propostas, ART|gerar (a )?ART\b/i,
    );
  }
});
