import { test } from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});
const { canVisit, journey, destination, normLabel } = load("../src/lib/journey.ts");
const { GuidedFlowStepper } = load("../src/components/guided-flow/GuidedFlowStepper.tsx");

const ids = [
  "cliente_uc",
  "equipamentos",
  "rt_art",
  "documentos_concessionaria",
  "diagramas",
  "revisao_final",
  "dossie",
];
function flow(max, pending) {
  const etapas = ids.map((id, i) => ({
    id,
    titulo: id === "rt_art" ? "RT e ART/TRT" : id,
    numero: i + 1,
    desbloqueada: i < max,
    estado: i >= max ? "bloqueada" : pending.includes(id) ? "incompleta" : "concluida",
  }));
  return {
    etapas: [
      ...etapas,
      ...["visao_geral", "proposta"].map((id) => ({ id, numero: null, desbloqueada: true })),
    ],
    manifesto: { identidade: { grupo: "Energisa", normas: [{ codigo: "NDU 013 v9.0", revisao: "v9.0" }] } },
    maior_etapa_desbloqueada: max,
    proxima_acao: { titulo: "Responsável técnico", etapa_destino: "rt_art", campo_destino: "art" },
  };
}
const render = (flow, active = "visao_geral") =>
  renderToStaticMarkup(createElement(GuidedFlowStepper, { flow, active }));

test("jornada única, sete etapas, início e proposta livres, sem duplicar a versão", () => {
  const data = flow(1, ids);
  const html = render(data);
  assert.equal(html.match(/<nav /g).length, 1);
  assert.match(html, /aria-valuemax="7"/);
  assert.equal(html.replace(/<[^>]*>/g, "").match(/v9\.0/g).length, 1);
  assert.equal(normLabel({ codigo: "NDU 001", revisao: "7.0" }), "NDU 001 v7.0");
  for (const id of ["visao_geral", "proposta", "cliente_uc"]) assert.equal(canVisit(data, id), true);
  assert.equal(html.match(/disabled=""/g).length, 6);
});

test("Continuar prioriza pendência anterior à revisão e preserva progresso ao reabrir", () => {
  const data = flow(7, ["rt_art", "revisao_final"]);
  Object.assign(data.etapas[1], { estado: "em_andamento", concluida: true });
  assert.equal(journey(data).next.id, "rt_art");
  assert.equal(journey(data).done, 5);
  assert.match(render(data, "equipamentos"), /Continuar: RT e ART\/TRT/);
  assert.equal(canVisit(data, "diagramas"), true);
  data.etapas[0].estado = "desatualizada";
  assert.equal(journey(data).next.id, "cliente_uc");
});

test("destino bloqueado não oferece botão morto nem leva o campo para outra etapa", () => {
  for (let n = 1; n <= 2; n++) {
    const data = flow(n, [ids[n - 1]]);
    assert.equal(journey(data).jump, null);
    assert.doesNotMatch(render(data), /Ir para: RT e ART\/TRT/);
    assert.deepEqual(destination(data, "rt_art", "registro", "art"), {
      id: ids[n - 1],
      sub: null,
      field: null,
    });
  }
});

test("alvo disponível mantém subetapa e campo, inclusive de uma etapa já visitada", () => {
  const data = flow(5, ["equipamentos", "rt_art"]);
  assert.match(render(data), /Ir para: RT e ART\/TRT/);
  const id = "documentos_concessionaria",
    sub = "anexo",
    field = "uc";
  assert.deepEqual(destination(data, id, sub, field), { id, sub, field });
});

test("cabeçalho da jornada mantém um único indicador de versão e a ação de nova tentativa", () => {
  const { ProjectAutosaveStatus } = load("../src/components/project/ProjectAutosaveStatus.tsx");
  for (const active of ["visao_geral", "documentos_concessionaria", "diagramas"]) {
    for (const phase of ["saving", "offline_retrying", "conflict"]) {
      const saveStatus = createElement(ProjectAutosaveStatus, {
        phase, versao: 12, lastSavedAt: null, onRetry: () => {},
      });
      const html = renderToStaticMarkup(createElement(GuidedFlowStepper, {
        flow: flow(7, ["rt_art"]), active, saveStatus,
      }));
      assert.equal(html.match(/id="project-autosave-status"/g)?.length, 1);
      assert.match(html, /<nav [^>]+id="project-journey"[\s\S]*id="project-autosave-status"[\s\S]*v12[\s\S]*<\/nav>/);
      assert.equal(html.includes("Tentar agora"), phase === "offline_retrying");
      assert.match(html, phase === "saving" ? /Salvando/ : /role="alert"/);
    }
  }
});
