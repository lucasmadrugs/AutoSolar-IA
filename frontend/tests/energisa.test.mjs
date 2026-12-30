import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import ts from "typescript";
import { createJiti } from "jiti";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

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

function createMountedComponent(name, apiMocks) {
  const src = readFileSync(new URL("../src/components/guided-flow/" + name + ".tsx", import.meta.url), "utf8");
  const { outputText } = ts.transpileModule(src, { compilerOptions: {
    jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  } });
  const states = [];
  const effects = [];
  let cleanups = [];
  let stateCursor = 0;
  let effectCursor = 0;

  const refs = [];
  let refCursor = 0;

  const reactMock = {
    useState(initial) {
      const idx = stateCursor++;
      if (!(idx in states)) states[idx] = typeof initial === "function" ? initial() : initial;
      return [states[idx], (next) => {
        states[idx] = typeof next === "function" ? next(states[idx]) : next;
      }];
    },
    useRef(initial) {
      const idx = refCursor++;
      if (!(idx in refs)) refs[idx] = { current: initial };
      return refs[idx];
    },
    useCallback(fn) {
      return fn;
    },
    useMemo(fn) {
      return fn();
    },
    useEffect(cb, deps) {
      const idx = effectCursor++;
      const prev = effects[idx];
      const changed = !prev || !deps || deps.some((val, i) => !Object.is(val, prev.deps?.[i]));
      if (changed) effects[idx] = { cb, deps, pending: true };
    },
  };

  const exports = {};
  const imports = (id) => {
    if (id === "react/jsx-runtime") return require(id);
    if (id === "react") return reactMock;
    if (id === "@/lib/api") return apiMocks;
    if (id === "@/lib/journey") return createJiti(import.meta.url)("../src/lib/journey.ts");
    if (id === "@/lib/documentDisplayNames") {
      return createJiti(import.meta.url)("../src/lib/documentDisplayNames.ts");
    }
    if (id === "@/lib/documentsChecklist") {
      return createJiti(import.meta.url, {
        alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
      })("../src/lib/documentsChecklist.ts");
    }
    if (id === "@/lib/utils") return { cn: (...args) => args.filter(Boolean).join(" ") };
    if (id === "@/hooks/useProjectAutosave") {
      return {
        useSectionAutosave: () => ({
          scheduleSave: () => {},
          flush: async () => true,
          cancelPending: () => {},
        }),
      };
    }
    if (id === "@/lib/projectAutosave") {
      return { isVersionConflictError: () => false };
    }
    return new Proxy({}, { get: (_, key) => key });
  };
  new Function("require", "exports", outputText)(imports, exports);

  function collect(tree, out = []) {
    if (Array.isArray(tree)) tree.forEach((n) => collect(n, out));
    else if (tree && typeof tree === "object" && tree.props) {
      out.push(tree);
      collect(tree.props.children, out);
    }
    return out;
  }

  return {
    render(props) {
      stateCursor = 0;
      effectCursor = 0;
      refCursor = 0;
      const tree = exports[name](props);
      for (const eff of effects) {
        if (eff?.pending) {
          eff.pending = false;
          if (typeof eff.cleanup === "function") eff.cleanup();
          eff.cleanup = eff.cb();
          cleanups.push(eff.cleanup);
        }
      }
      return collect(tree);
    },
    unmount() {
      for (const fn of cleanups) {
        if (typeof fn === "function") fn();
      }
      cleanups = [];
    },
  };
}

test("salvar rascunho em Estudo, desmontar e remontar etapa sem reload preserva cargas, declarações, contatos e assinatura", async () => {
  const server = {
    dossier: {
      project_id: "proj-1",
      uc_number: "102938475",
      consumer_class: "B1 — Residencial",
      subgroup: "B1",
      declared_entrance_breaker_a: 50,
      grid_voltage: "127/220",
      inverter_phases: "L1-L2",
      zero_grid: false,
      bess: false,
      power_reduction: false,
      emuc: false,
      mono_fv_single_pole: false,
      entrance_environment: "urbano_sem_pda",
      generation_installed: false,
      remote_self_consumption: false,
      credit_allocations: [],
      entrance_photo_url: null,
      breaker_photo_url: null,
      linked_module_doc: null,
      linked_inverter_doc: null,
      official_forms: null,
      official_forms_draft: null,
      form_options: { declarations: { 6: "Decl. 6", 8: "Decl. 8" } },
      site_survey: null,
      ac_spd_side: null,
      include_trifilar: false,
      calculations: { dc_cable_distance_m: 12, ac_cable_distance_m: 15, min_ambient_temp_c: 5 },
    },
  };
  const savedPayloads = [];
  const apiMocks = {
    getProjectHomologation: async () => structuredClone(server.dossier),
    saveProjectHomologationConfig: async (_id, body) => {
      savedPayloads.push(structuredClone(body));
      server.dossier = {
        ...server.dossier,
        official_forms: body.official_forms ?? null,
        official_forms_draft: body.official_forms ? null : (body.official_forms_draft ?? null),
      };
      return structuredClone(server.dossier);
    },
    updateProjectGuidedFlow: async () => baseFlow,
  };
  const staleProject = {
    id: "proj-1",
    utility_company: "Energisa Sul-Sudeste",
    client_phone: "",
    homologation_config: {},
  };
  const baseFlow = {
    subetapas_avaliadas: [],
    subetapa_atual: "",
    module_fields: {},
    applicant_is_holder: true,
    credit_change_requested: false,
    manifesto: {
      identidade: { grupo: "Energisa", normas: [], status_modulo: "referencia", promessa_honesta: "" },
      escopo: { ligacoes_suportadas: ["Bifásico"], potencia_max_kw: 75 },
      protocolo: { canal_portal: "Portal Energisa" },
    },
  };
  const draft = {
    loads: [{ name: "Bomba Poço", quantity: 2, watts: 750, factor: 0.9 }],
    declarations: [6, 8],
    mobile: "18991234567",
    phone: "1832221111",
    email: "titular@example.org",
    business_phone: "1832229999",
    signing_city: "Assis",
    signing_date: "2026-05-08",
  };
  const baseProps = {
    project: staleProject,
    flow: baseFlow,
    onNavigateEtapa: () => {},
    onFlowUpdated: () => {},
  };

  // 1) Monta, edita em modo Estudo e salva
  const firstMount = createMountedComponent("UtilityDocumentsStep", apiMocks);
  firstMount.render(baseProps);
  await new Promise((r) => setTimeout(r, 0));
  let nodes = firstMount.render(baseProps);
  let panel = nodes.find((n) => n.type === "EnergisaGuidedFormsPanel");
  assert.ok(panel);
  panel.props.onModeChange(false);
  panel.props.onOfficialFormsChange(draft);
  nodes = firstMount.render(baseProps);
  await nodes.find((n) => n.props.id === "btn-step4-save-draft").props.onClick();
  assert.deepEqual(savedPayloads[0].official_forms, null);
  assert.deepEqual(savedPayloads[0].official_forms_draft, draft);

  // 2) Desmonta e remonta SEM reload (mesmo staleProject sem official_forms_draft)
  firstMount.unmount();
  const secondMount = createMountedComponent("UtilityDocumentsStep", apiMocks);
  secondMount.render(baseProps);
  await new Promise((r) => setTimeout(r, 0));
  nodes = secondMount.render(baseProps);
  panel = nodes.find((n) => n.type === "EnergisaGuidedFormsPanel");
  assert.ok(panel);
  assert.equal(panel.props.official, false);
  assert.deepEqual(panel.props.officialForms, draft);

  // 3) Salvar novamente não pode sobrescrever o rascunho bom com vazio
  await nodes.find((n) => n.props.id === "btn-step4-save-draft").props.onClick();
  assert.deepEqual(savedPayloads[1].official_forms_draft, draft);
  assert.deepEqual(server.dossier.official_forms_draft, draft);
  secondMount.unmount();
});

