import { test } from "node:test";
import assert from "node:assert/strict";
import { consumerClasses, documentFieldText, tariffGroups, withSavedValue } from "../src/lib/utilityFields.ts";

test("Cliente/UC preserva rótulos e códigos legados sem duplicar opções nem inferir subgrupo", () => {
  for (const [options, value] of [[tariffGroups, "B1"], [consumerClasses, "Comercial"], [consumerClasses, "B1"]]) {
    const result = withSavedValue(options, value);
    assert.equal(result[0], value);
    assert.deepEqual(withSavedValue(result, value), result);
    assert.deepEqual(withSavedValue(options, ""), options);
  }
});

test("Documentos exibe valor canônico ou pendência na origem, inclusive quando o subgrupo falta", () => {
  const field = { etapa_origem: "cliente_uc", opcoes: [], preenchido: true };
  for (const valor of ["B1", "Comercial", "B2 — Rural"]) {
    assert.equal(documentFieldText({ ...field, valor }), valor);
  }
  for (const valor of [null, ""]) {
    assert.equal(documentFieldText({ ...field, valor, preenchido: false }), "Preencher em Cliente/UC");
  }
  assert.equal(documentFieldText({ ...field, valor: false }), "Não");
  assert.equal(documentFieldText({ ...field, valor: "rural", opcoes: [{ valor: "rural", rotulo: "Rural" }] }), "Rural");
});
