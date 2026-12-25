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

test("Copiar tudo relaciona as pendências e preserva a descrição salva", async () => {
  const { activityText } = await import("../src/lib/artMirror.ts");
  const draft = {
    technical_observations: "Sugestão",
    activity_description: "Texto salvo",
    responsible: {},
    client_site: {},
    quantification: {},
  };
  const block = copyBlock(mirrorGroups(draft), activityText(draft));
  assert.match(block, /Campos omitidos.*Titular.*CEP/s);
  assert.match(block, /Texto salvo/);
  assert.equal(activityText({ ...draft, activity_description: "" }), "");
  assert.equal(activityText({ ...draft, activity_description: null }), "Sugestão");
});

test("Substituição pode ser cancelada e atestação incompleta tem orientação", async () => {
  const { allowReplacement, confirmationReason } = await import("../src/lib/artMirror.ts");
  const review = {
    sha256: "test",
    state: "conferido",
    required_attestations: ["identifier", "engineer_name"],
    can_confirm: true,
  };
  let message = "";
  assert.equal(
    allowReplacement(review, (m) => {
      message = m;
      return false;
    }),
    false,
  );
  assert.match(message, /identificação.*conferência.*pronto/i);
  assert.equal(
    allowReplacement(review, () => true),
    true,
  );
  assert.equal(
    allowReplacement({ sha256: null }, () => false),
    true,
  );
  assert.match(confirmationReason(review, true, []), /Salve.*número/i);
  assert.match(confirmationReason(review, false, ["identifier"]), /marque/i);
  assert.equal(confirmationReason(review, false, review.required_attestations), "");
});
