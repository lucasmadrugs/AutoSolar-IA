import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { createJiti } from "jiti";

const srcRoot = fileURLToPath(new URL("../src", import.meta.url));
const load = createJiti(import.meta.url, {
  alias: { "@": srcRoot },
  jsx: { runtime: "automatic" },
});

const { createSerialWriteQueue, firstStepFormatError } = load(
  "../src/lib/projectAutosave.ts",
);

const readSrc = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), "utf8");

// --- Bug 5: conflito contra si mesmo (v5/v6 numa aba só) ---

test("bug5: escritas da mesma aba são seriais e a segunda lê a versão já atualizada", async () => {
  const queue = createSerialWriteQueue();
  let versaoServidor = 5;
  let versaoConhecida = 5;
  const basesUsadas = [];
  let liberarPrimeira;
  const primeiraSegurada = new Promise((resolve) => {
    liberarPrimeira = resolve;
  });

  // Dois formulários da mesma etapa disparam "ao mesmo tempo" (debounces próprios).
  const saveA = queue.enqueue(async () => {
    basesUsadas.push(versaoConhecida);
    await primeiraSegurada;
    versaoServidor = 6;
    versaoConhecida = 6;
    return 6;
  });
  const saveB = queue.enqueue(async () => {
    // versaoBase só pode ser lida quando a escrita anterior terminou.
    basesUsadas.push(versaoConhecida);
    if (versaoConhecida !== versaoServidor) {
      const err = new Error("conflito");
      err.status = 409;
      throw err;
    }
    versaoServidor = 7;
    versaoConhecida = 7;
    return 7;
  });

  liberarPrimeira();
  assert.equal(await saveA, 6);
  assert.equal(await saveB, 7);
  assert.deepEqual(basesUsadas, [5, 6]);
});

test("bug5: conflito real (outra aba/usuário) continua propagando 409 e não trava a fila", async () => {
  const queue = createSerialWriteQueue();
  const conflito = Object.assign(new Error("VERSION_CONFLICT"), { status: 409 });
  await assert.rejects(
    queue.enqueue(async () => {
      throw conflito;
    }),
    (err) => err.status === 409,
  );
  // A fila sobrevive ao erro: a próxima escrita própria roda normalmente.
  assert.equal(await queue.enqueue(async () => "ok"), "ok");
});

test("bug5: coordinator serializa seções e nunca rebaixa a versão conhecida", () => {
  const hook = readSrc("hooks/useProjectAutosave.ts");
  assert.match(hook, /createSerialWriteQueue/);
  assert.match(hook, /enqueueWrite/);
  // versaoBase lida dentro da tarefa enfileirada (runSave), não antes dela
  const executeSave = hook.slice(hook.indexOf("const executeSave"));
  const runSave = executeSave.slice(
    executeSave.indexOf("const runSave"),
    executeSave.indexOf("coordinator.enqueueWrite(runSave)"),
  );
  assert.match(runSave, /coordinator\.getVersao\(\)/);
  assert.match(executeSave, /coordinator\.enqueueWrite\(runSave\)/);
  // prop inicial velha (project desatualizado) não rebaixa versaoRef
  assert.doesNotMatch(hook, /initialVersion !== versaoRef\.current/);
  assert.match(hook, /initialVersion > versaoRef\.current/);
});

// --- Bug 3: aviso de formato fantasma ---

test("bug3: erro de formato nomeia o campo e aponta o id para rolar/focar", () => {
  const doc = firstStepFormatError({
    documentError: "Dígito verificador de CPF inválido.",
    breakerError: null,
  });
  assert.equal(doc.fieldId, "field-client_document");
  assert.match(doc.label, /CPF \/ CNPJ/);
  assert.match(doc.message, /CPF \/ CNPJ/);
  assert.match(doc.message, /Dígito verificador/);

  const breaker = firstStepFormatError({
    documentError: null,
    breakerError: "Informe uma corrente nominal válida entre 1 A e 1000 A.",
  });
  assert.equal(breaker.fieldId, "field-entrance_breaker_a");
  assert.match(breaker.label, /disjuntor/i);
  assert.match(breaker.message, /disjuntor/i);

  // Documento vem primeiro; sem erro, sem aviso.
  assert.equal(
    firstStepFormatError({ documentError: "x", breakerError: "y" }).fieldId,
    "field-client_document",
  );
  assert.equal(firstStepFormatError({ documentError: null, breakerError: null }), null);
});

test("bug3: documento tem estado/validação únicos e o avanço foca o campo nomeado", () => {
  const siteTab = readSrc("components/location/ClientSiteTab.tsx");
  // O campo visível do documento (ClientSiteTab) valida e destaca inline.
  assert.match(siteTab, /validateCpfCnpjInline/);
  assert.match(siteTab, /id="field-client_document"/);
  assert.match(siteTab, /aria-invalid=\{Boolean\(documentError\)\}/);

  const step = readSrc("components/guided-flow/ClientUcStep.tsx");
  // Em modo compacto o documento mora no ClientSiteTab: nada de validar cópia oculta/velha.
  assert.match(step, /compactEntryOnly \? project\.client_document/);
  // Aviso nomeia o campo e rola/foca até ele.
  assert.match(step, /firstStepFormatError/);
  assert.match(step, /scrollIntoView/);
  assert.match(step, /\.focus\(\)/);
  assert.doesNotMatch(step, /Corrija o formato inválido destacado/);
});
