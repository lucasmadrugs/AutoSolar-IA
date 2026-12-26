import { test } from "node:test";
import assert from "node:assert/strict";
import { neoReviewReason } from "../src/lib/neoReview.ts";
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
