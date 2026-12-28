import { test } from "node:test";
import assert from "node:assert/strict";
import { neoReviewReason, validateNeoRateio } from "../src/lib/neoReview.ts";
import { maskCpfOrCnpj, validateCpfCnpjInline } from "../src/lib/formatters.ts";

const row = { uc_number: "100", holder_name: "Teste", address: "Rua A", percentage: 50, document: "39053344705" };
const flow = { applicant_is_holder: true, credit_change_requested: false, module_fields: { x: true, y: "A" } };
const dossier = { remote_self_consumption: true, credit_allocations: [row] };
const current = { flow, dossier, moduleFields: { y: "A", x: true }, applicantIsHolder: true,
  creditChangeRequested: false, remoteSelfConsumption: true, creditAllocations: [{ ...row, document: "390.533.447-05" }] };

test("Elektro compara a versão salva com opções, campos e cada beneficiária", () => {
  assert.equal(neoReviewReason(current), null);
  for (const delta of [
    { moduleFields: { x: true } }, { applicantIsHolder: false }, { creditChangeRequested: true },
    { remoteSelfConsumption: false }, { creditAllocations: [] }, { creditAllocations: [row, row] },
    ...Object.keys(row).map(key => ({ creditAllocations: [{ ...row, [key]: key === "percentage" ? 40 : "99" }] })),
  ]) assert.match(neoReviewReason({ ...current, ...delta }), /Salve/);
});

test("Elektro explica espera, erros e conferência já registrada", () => {
  for (const [delta, message] of [
    [{ dossier: null }, /carregamento/], [{ saving: true }, /salvamento/],
    [{ uploadingKind: "neo_lista" }, /envio/], [{ hasAnyInlineError: true }, /Corrija/],
    [{ flow: { ...flow, neo_review: { record: {} } } }, /já foi conferida/],
  ]) assert.match(neoReviewReason({ ...current, ...delta }), message);
});

test("Elektro mascara e verifica dígitos do CPF e CNPJ da beneficiária", () => {
  for (const masked of ["390.533.447-05", "04.252.011/0001-10"]) {
    assert.equal(maskCpfOrCnpj(masked.replace(/\D/g, "")), masked);
    assert.equal(validateCpfCnpjInline(masked), null);
    assert.ok(validateCpfCnpjInline(masked.slice(0, -1) + "2"));
  }
  assert.ok(validateCpfCnpjInline("11111111111"));
  assert.ok(validateCpfCnpjInline("1234"));
});

test("validateNeoRateio exige 100% nas beneficiárias, mesmo titular e UCs únicas", () => {
  const ok = validateNeoRateio(
    [
      { ...row, uc_number: "101", percentage: 60 },
      { ...row, uc_number: "102", percentage: 40 },
    ],
    "390.533.447-05",
    "999",
  );
  assert.equal(ok.valid, true);
  assert.equal(ok.totalPct, 100);
  assert.deepEqual(ok.errors, []);

  const empty = validateNeoRateio([], "39053344705", "999");
  assert.equal(empty.valid, false);
  assert.match(empty.errors[0], /100%/);

  const shortSum = validateNeoRateio([{ ...row, uc_number: "101", percentage: 70 }], "39053344705", "999");
  assert.equal(shortSum.valid, false);
  assert.match(shortSum.errors.join(" "), /sem resíduo/i);

  const wrongDoc = validateNeoRateio(
    [{ ...row, uc_number: "101", document: "04252011000110", percentage: 100 }],
    "39053344705",
    "999",
  );
  assert.equal(wrongDoc.valid, false);
  assert.match(wrongDoc.errors.join(" "), /CPF\/CNPJ/);

  const genUc = validateNeoRateio([{ ...row, uc_number: "999", percentage: 100 }], "39053344705", "999");
  assert.equal(genUc.valid, false);
  assert.match(genUc.errors.join(" "), /geradora/i);

  const dupUc = validateNeoRateio(
    [
      { ...row, uc_number: "101", percentage: 50 },
      { ...row, uc_number: "101", percentage: 50 },
    ],
    "39053344705",
    "999",
  );
  assert.equal(dupUc.valid, false);
  assert.match(dupUc.errors.join(" "), /duplicada/i);

  const shortHolder = validateNeoRateio(
    [{ ...row, uc_number: "101", holder_name: "A", percentage: 100 }],
    "39053344705",
    "999",
  );
  assert.equal(shortHolder.valid, false);
  assert.match(shortHolder.errors.join(" "), /titular|nome/i);

  const emptyAddress = validateNeoRateio(
    [{ ...row, uc_number: "101", address: "   ", percentage: 100 }],
    "39053344705",
    "999",
  );
  assert.equal(emptyAddress.valid, false);
  assert.match(emptyAddress.errors.join(" "), /endereço/i);
});

test("hasUnsavedDocumentChanges detecta divergência entre rascunho local e snapshot salvo", async () => {
  const { hasUnsavedDocumentChanges } = await import("../src/lib/neoReview.ts");
  assert.equal(hasUnsavedDocumentChanges(current), false);
  assert.equal(hasUnsavedDocumentChanges({ ...current, moduleFields: { x: false, y: "A" } }), true);
  assert.equal(
    hasUnsavedDocumentChanges({
      ...current,
      creditAllocations: [{ ...row, percentage: 100 }],
    }),
    true,
  );
  assert.equal(hasUnsavedDocumentChanges({ ...current, dossier: null }), false);
});
