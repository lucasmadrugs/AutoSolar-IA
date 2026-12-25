import { test } from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createJiti } from "jiti";
import * as mirror from "../src/lib/artMirror.ts";

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});
const items = ["document_type", "identifier", "client_name", "engineer_name", "system_power_kwp"];
const review = {
  state: "manual",
  required: true,
  blocked: true,
  can_confirm: true,
  message: "Confira os dados.",
  required_attestations: items,
  attested_items: [],
  sha256: "a".repeat(64),
  fingerprint: "b".repeat(64),
  original_filename: "teste.pdf",
  file_url: "/api/v1/storage/asset?key=teste",
  file_size: 1024,
  uploaded_at: "2026-01-01T10:00:00Z",
  rows: [{ key: "document_type", label: "Documento", project: "ART", document: "", state: "nao_verificado" }],
};
const base = {
  document_type: "ART",
  council_name: "CREA",
  protocol_number: "TESTE",
  validation_code: "",
  responsible: { engineer_name: "RT de teste", registration_number: "TESTE" },
  client_site: {
    client_name: "Titular de teste",
    client_document: "00000000000",
    installation_address: "Obra de teste",
  },
  quantification: { system_power_kwp: 6, module_count: 10 },
  activity_description: null,
  review,
};
const confirmed = {
  ...review,
  state: "conferido",
  can_confirm: false,
  blocked: false,
  attested_items: items,
  reviewed_at: "2026-01-02T10:00:00Z",
  message: "Conferência manual registrada.",
};

function render(initialDraft) {
  const { ArtMirrorForm } = load("../src/components/art/ArtMirrorTab.tsx");
  return renderToStaticMarkup(createElement(ArtMirrorForm, { initialDraft, projectId: "teste" }));
}

test("Espelho tolera objetos ausentes, descrição nula e tipo inesperado", () => {
  for (const draft of [
    null,
    {},
    { ...base, client_site: null },
    { ...base, responsible: [] },
    { ...base, client_site: { client_document: 123 }, contract_value_brl: { toLocaleString: 1 } },
  ]) {
    const block = mirror.copyBlock(mirror.mirrorGroups(draft), mirror.activityText(draft));
    assert.match(block, /Campos omitidos/);
    assert.doesNotMatch(block, /undefined|NaN|\[object Object\]/);
  }
});

for (const [name, draft] of Object.entries({
  "resposta nula": null,
  "sem review": { ...base, review: undefined },
  "sem linhas": { ...base, review: { ...confirmed, rows: null } },
  "atestação ausente": { ...base, review: { ...confirmed, required_attestations: undefined } },
  "atestação incompleta": { ...base, review: { ...review, required_attestations: ["identifier"] } },
  "sem instalação": { ...base, client_site: null, review: confirmed },
  "quantificação parcial": { ...base, quantification: { module_count: 6 }, review: confirmed },
  "identificação inválida": { ...base, protocol_number: {}, validation_code: [], review: confirmed },
  "anexo legado": { ...base, review: { ...confirmed, sha256: null } },
  "metadados incompletos": { ...base, review: { ...confirmed, file_size: null, uploaded_at: "inválido" } },
  "formatos inesperados": {
    ...base,
    activity_description: {},
    art_history: [null],
    review: {
      ...confirmed,
      file_url: {},
      rows: [null, { state: "constructor" }],
      message: {},
      original_filename: [],
    },
  },
})) {
  test("RT mantém pendência visível — " + name, () => {
    const html = render(draft);
    assert.match(html, /Espelho para emissão/);
    assert.match(html, /Pendente para o pacote pronto/);
    assert.doesNotMatch(
      html,
      /Conferência manual registrada|Conferido em|Invalid Date|undefined|NaN|\[object Object\]/,
    );
    const safe = mirror.normalizeArtDraft(draft);
    assert.equal(safe.review.can_confirm, false);
    assert.notEqual(safe.review.state, "conferido");
    assert.ok(mirror.confirmationReason(safe.review, false, items));
    if (name === "anexo legado") assert.match(html, /anexe novamente/i);
  });
}

test("RT mantém dados úteis, cópia mascarada, identificação e atestação item a item", () => {
  const html = render(base);
  assert.match(html, /Titular de teste/);
  assert.match(html, /6 kWp/);
  assert.match(html, /Descrição da atividade/);
  assert.match(html, /Abrir teste.pdf/);
  assert.doesNotMatch(html, /00000000000/);
  assert.equal(html.match(/type="checkbox"/g)?.length, 5);
  const safe = mirror.normalizeArtDraft(base);
  assert.equal(safe.activity_description, "");
  assert.ok(mirror.confirmationReason(safe.review, false, items.slice(1)));
  assert.equal(mirror.confirmationReason(safe.review, false, items), "");
  assert.match(render({ ...base, review: confirmed }), /Conferência manual registrada/);
});

test("Uma divergência prevalece mesmo com metadados de conferência conflitantes", () => {
  const draft = {
    ...base,
    review: {
      ...confirmed,
      rows: [{ key: "client_name", label: "Titular", state: "divergente", project: "A", document: "B" }],
    },
  };
  const html = render(draft);
  assert.match(html, /Bloqueia o pacote pronto/);
  assert.doesNotMatch(html, /Conferência manual registrada/);
  assert.equal(mirror.normalizeArtDraft(draft).review.can_confirm, false);
});

test("Recuperação de RT não expõe exceção, endereço interno ou código arbitrário", () => {
  const { ProjectRecovery } = load("../src/components/project/ProjectRecovery.tsx");
  for (const [error, chunk] of [
    [Object.assign(new Error("privado"), { name: "ChunkLoadError" }), true],
    [new Error("Failed to fetch dynamically imported module: https://privado"), true],
    [new Error("Failed to load chunk /privado"), true],
    [Object.assign(new TypeError("privado"), { code: "privado" }), false],
    [null, false],
  ]) {
    const html = renderToStaticMarkup(createElement(ProjectRecovery, { error, retry() {}, onBack() {} }));
    assert.match(html, /Tentar novamente/);
    assert.match(html, /Voltar para Equipamentos/);
    assert.match(html, /dados.*não foram apagados/i);
    assert.doesNotMatch(html, /privado|TypeError|ChunkLoadError/);
    assert.equal(html.includes("uma vez"), chunk);
  }
});

test("Rota do projeto tem recuperação própria e saída para a visão geral", () => {
  const PageError = load("../src/app/projetos/[id]/error.tsx").default;
  const html = renderToStaticMarkup(createElement(PageError, { error: new Error("privado"), retry() {} }));
  assert.match(html, /Tentar novamente/);
  assert.match(html, /\?tab=visao_geral/);
  assert.doesNotMatch(html, /privado/);
});

test("Linhas legadas de CPF e código continuam mascaradas e o histórico privado fica fora da tela", () => {
  const draft = {
    ...base,
    art_history: [{ original_filename: "historico-privado.pdf" }],
    review: {
      ...review,
      rows: [
        ...review.rows,
        {
          key: "client_document",
          label: "CPF/CNPJ",
          project: "00000000000",
          document: "00000000000",
          state: "confere",
        },
        {
          key: "validation_code",
          label: "Código",
          project: "CODIGO_TESTE",
          document: "CODIGO_TESTE",
          state: "confere",
        },
      ],
    },
  };
  assert.doesNotMatch(render(draft), /00000000000|CODIGO_TESTE|historico-privado/);
  assert.equal("art_history" in mirror.normalizeArtDraft(draft), false);
});

test("PDF identificado sem itens manuais pode ser conferido e a sugestão não se torna descrição salva", () => {
  const draft = {
    ...base,
    technical_observations: "Texto sugerido",
    review: {
      ...review,
      required_attestations: [],
      rows: [{ key: "document_type", label: "Documento", project: "ART", document: "ART", state: "confere" }],
    },
  };
  const html = render(draft);
  assert.match(html, /Conferi o PDF com o projeto/);
  assert.doesNotMatch(html, /type="checkbox"|Texto sugerido/);
  assert.equal(mirror.normalizeArtDraft(draft).review.can_confirm, true);
});
