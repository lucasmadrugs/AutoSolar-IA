import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});
const { GuidedFlowStepper } = load("../src/components/guided-flow/GuidedFlowStepper.tsx");
const read = (p) => readFileSync(new URL("../" + p, import.meta.url), "utf8");

const ids = ["cliente_uc","equipamentos","rt_art","documentos_concessionaria","diagramas","revisao_final","dossie"];
function flow() {
  return {
    etapas: [
      ...ids.map((id, i) => ({
        id, titulo: id, numero: i + 1, desbloqueada: true, visitada: true,
        estado: id === "cliente_uc" ? "incompleta" : id === "dossie" ? "incompleta" : "concluida",
        concluida: !["cliente_uc", "dossie"].includes(id),
        motivos: id === "dossie" ? ["Dossiê ainda não gerado. Gere o pacote na etapa Dossiê."] : [],
      })),
      { id: "visao_geral", numero: null, desbloqueada: true },
      { id: "proposta", numero: null, desbloqueada: true },
    ],
    manifesto: { identidade: { grupo: "Energisa", normas: [] } },
    maior_etapa_desbloqueada: 7,
    proxima_acao: null,
    pendencias_por_etapa: {
      cliente_uc: [{
        codigo: "UC_AUSENTE", titulo: "Número da UC não informado",
        o_que_falta: "Informe o número da UC conforme a fatura.",
        etapa_destino: "cliente_uc", subetapa_destino: null, campo_destino: "uc_number",
        severidade: "pendencia",
      }],
    },
  };
}

test("Bug7 stepper mostra contagem e pendências nomeadas da etapa ativa/incompleta", () => {
  const html = renderToStaticMarkup(createElement(GuidedFlowStepper, {
    flow: flow(), active: "cliente_uc", navigate: () => {}, disabled: false,
  }));
  assert.match(html, /Número da UC não informado/);
  assert.match(html, /Informe o número da UC/);
  assert.match(html, /1 pendência/);
});

test("Bug7 stepper mostra motivo quando incompleta sem pendência correspondente", () => {
  const html = renderToStaticMarkup(createElement(GuidedFlowStepper, {
    flow: flow(), active: "dossie", navigate: () => {}, disabled: false,
  }));
  assert.match(html, /Dossiê ainda não gerado/);
});

test("Bug4 handleSelectEtapa envia versão, sincroniza, reverte e mostra causa real", () => {
  const page = read("src/app/projetos/[id]/page.tsx");
  const start = page.indexOf("async function handleSelectEtapa");
  const body = page.slice(start, page.indexOf("async function handleContinueFromStep", start));
  assert.match(body, /versaoBase: coordinator\.getVersao\(\)/);
  assert.match(body, /syncServerVersion\(updated\.project_versao\)/);
  assert.match(body, /subetapa_atual: target\.sub\b/);
  assert.doesNotMatch(body, /subetapa_atual: target\.sub \?\? undefined/);
  assert.match(body, /setActiveEtapa\(previousEtapa\)/);
  assert.match(body, /err instanceof Error \? err\.message/);
});

test("Bug6 ART mostra causa real, lê X-Art-Error e drena autosave antes do upload", () => {
  const tab = read("src/components/art/ArtMirrorTab.tsx");
  assert.match(tab, /err instanceof Error/);
  assert.match(tab, /realErrorMessage\(\s*err,/);
  assert.match(tab, /flushAll\(\)|autosave\.flush\(\)/);
  assert.match(tab, /cancelPending\(\)/);
  const api = read("src/lib/api.ts");
  assert.match(api, /X-Art-Error/);
});

test("Bug9 cabeçalho Dossiê/stepper sem sobreposição: selo quebra, detalhe com teto e rolagem", () => {
  const dossier = read("src/components/guided-flow/DossierExportStep.tsx");
  assert.match(dossier, /min-w-0 flex-1/);
  assert.match(dossier, /whitespace-normal[^"]*max-w-full|className="[^"]*whitespace-normal/);
  const stepper = read("src/components/guided-flow/GuidedFlowStepper.tsx");
  assert.match(stepper, /max-h-32 overflow-y-auto/);
  assert.doesNotMatch(stepper, /"surface-sheet overflow-hidden/);
});
