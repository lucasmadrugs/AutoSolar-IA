import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import ts from "typescript";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);

// Exercita os handlers JSX sem rede, browser ou dependências adicionais.
function render(name, props) {
  const src = readFileSync(new URL("../src/components/guided-flow/" + name + ".tsx", import.meta.url), "utf8");
  const { outputText } = ts.transpileModule(src, { compilerOptions: {
    jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  } });
  const exports = {};
  const imports = (id) => {
    if (id === "react/jsx-runtime") return require(id);
    if (id === "react") return { useState: value => [value, () => {}] };
    return new Proxy({}, {get: (_, key) => key});
  };
  new Function("require", "exports", outputText)(imports, exports);
  const nodes = [];
  function visit(node) {
    if (Array.isArray(node)) return node.forEach(visit);
    if (!node?.props) return;
    nodes.push(node);
    visit(node.props.children);
  }
  visit(exports[name](props));
  return nodes;
}

test("alternar modo preserva levantamento, contatos e assinatura", () => {
  const data = {loads:[{name:"Bomba", watts:200}], declarations:[12], mobile:"18999999999", signing_city:"Assis"};
  let forms = data;
  let official = true;
  for (const value of ["estudo", "oficial"]) {
    const nodes = render("EnergisaGuidedFormsPanel", {
      officialForms:forms, official, onModeChange:next => { official=next; },
      onOfficialFormsChange:next => { forms=next; }, dossier:{form_options:{declarations:{}}},
    });
    nodes.find(n => n.props["aria-label"]?.startsWith("Modo de preenchimento")).props.onChange({target:{value}});
    assert.equal(official, value==="oficial");
    assert.deepEqual(forms, data);
    assert.ok(nodes.some(n => n.props.type === "file"));
  }
});

test("única ação de inclusão cria uma linha vazia", () => {
  let rows;
  const nodes = render("EnergisaLoadListEditor", {loads:[], onChange:next => { rows=next; }});
  const buttons = nodes.filter(n => n.type === "Button");
  assert.equal(buttons.length, 1);
  buttons[0].props.onClick();
  assert.deepEqual(rows, [{}]);
});
