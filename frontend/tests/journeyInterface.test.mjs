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

const {
  TOP_ALWAYS_VISIBLE_PX,
  HIDE_DELTA_PX,
  SHOW_DELTA_PX,
  createInitialStickyHeaderState,
  computeStickyHeaderVisibility,
} = load("../src/lib/stickyHeaderVisibility.ts");
const { GuidedFlowStepper } = load("../src/components/guided-flow/GuidedFlowStepper.tsx");

function makeFlow() {
  const ids = [
    "cliente_uc",
    "equipamentos",
    "rt_art",
    "documentos_concessionaria",
    "diagramas",
    "revisao_final",
    "dossie",
  ];
  return {
    etapas: [
      ...ids.map((id, i) => ({
        id,
        titulo: id,
        numero: i + 1,
        desbloqueada: true,
        visitada: true,
        estado: "em_andamento",
        concluida: false,
        motivos: [],
      })),
      { id: "visao_geral", numero: null, desbloqueada: true },
      { id: "proposta", numero: null, desbloqueada: true },
    ],
    manifesto: {
      identidade: { grupo: "CPFL", normas: [{ codigo: "GED 15303", revisao: "v13.0" }] },
    },
    maior_etapa_desbloqueada: 7,
    proxima_acao: null,
    pendencias_por_etapa: {},
    applicant_is_holder: true,
  };
}

test("cabeçalho recolhe ao descer além do limiar, ignora micro-jitter e reaparece ao subir", () => {
  let state = createInitialStickyHeaderState(0);
  assert.equal(state.hidden, false);

  // No topo sempre visível, inclusive com scroll negativo (bounce iOS).
  state = computeStickyHeaderVisibility(state, { scrollY: -20, hasFocusInside: false, enabled: true });
  assert.equal(state.hidden, false);

  state = computeStickyHeaderVisibility(state, {
    scrollY: TOP_ALWAYS_VISIBLE_PX,
    hasFocusInside: false,
    enabled: true,
  });
  assert.equal(state.hidden, false);

  // Micro-jitter abaixo de HIDE_DELTA_PX não esconde.
  state = computeStickyHeaderVisibility(state, {
    scrollY: TOP_ALWAYS_VISIBLE_PX + HIDE_DELTA_PX - 1,
    hasFocusInside: false,
    enabled: true,
  });
  assert.equal(state.hidden, false);

  // Passou do limiar para baixo -> esconde.
  state = computeStickyHeaderVisibility(state, {
    scrollY: TOP_ALWAYS_VISIBLE_PX + HIDE_DELTA_PX + 20,
    hasFocusInside: false,
    enabled: true,
  });
  assert.equal(state.hidden, true);

  // Micro-subida abaixo de SHOW_DELTA_PX continua escondido.
  state = computeStickyHeaderVisibility(state, {
    scrollY: TOP_ALWAYS_VISIBLE_PX + HIDE_DELTA_PX + 20 - (SHOW_DELTA_PX - 1),
    hasFocusInside: false,
    enabled: true,
  });
  assert.equal(state.hidden, true);

  // Subiu além de SHOW_DELTA_PX -> reaparece.
  state = computeStickyHeaderVisibility(state, {
    scrollY: TOP_ALWAYS_VISIBLE_PX + HIDE_DELTA_PX + 20 - SHOW_DELTA_PX - 2,
    hasFocusInside: false,
    enabled: true,
  });
  assert.equal(state.hidden, false);

  // Mudança de direção para baixo reinicia a âncora antes de esconder de novo.
  state = computeStickyHeaderVisibility(state, {
    scrollY: 180,
    hasFocusInside: false,
    enabled: true,
  });
  assert.equal(state.hidden, true);
  state = computeStickyHeaderVisibility(state, {
    scrollY: 0,
    hasFocusInside: false,
    enabled: true,
  });
  assert.equal(state.hidden, false);
});

test("cabeçalho nunca esconde com foco interno ou quando desabilitado (visão geral)", () => {
  const start = createInitialStickyHeaderState(200);
  const focused = computeStickyHeaderVisibility(
    { ...start, hidden: true },
    { scrollY: 420, hasFocusInside: true, enabled: true },
  );
  assert.equal(focused.hidden, false);

  const disabled = computeStickyHeaderVisibility(
    { ...start, hidden: true },
    { scrollY: 500, hasFocusInside: false, enabled: false },
  );
  assert.equal(disabled.hidden, false);
});

test("GuidedFlowStepper mantém fundo opaco, transição motion-safe e sem aria-hidden no nav", () => {
  const html = renderToStaticMarkup(
    createElement(GuidedFlowStepper, {
      flow: makeFlow(),
      active: "documentos_concessionaria",
      navigate: () => {},
      disabled: false,
    }),
  );
  assert.match(html, /bg-\[var\(--surface\)\]/);
  assert.match(html, /data-header-hidden="false"/);
  assert.match(html, /motion-safe:transition-\[transform,opacity\]/);
  assert.match(html, /motion-reduce:transition-none/);
  assert.doesNotMatch(html, /<nav[^>]*aria-hidden="true"/);
});

test("Item 237: prévia do diagrama aparece antes dos cards de norma, mantendo o conteúdo intacto", () => {
  const { DiagramStepLayout, DiagramNormCards } = load(
    "../src/components/guided-flow/DiagramStepLayout.tsx",
  );
  const manifesto = {
    identidade: { grupo: "Grupo CPFL Energia" },
    diagramas: {
      tipos_exigidos: ["Unifilar BT", "Multifilar"],
      placa_advertencia: {
        dimensoes_mm: "130 x 130 mm",
        texto: "CUIDADO — RISCO DE CHOQUE ELÉTRICO",
        norma_ref: "GED 15303 Anexo C",
      },
      regras_graficas: ["Escala vetorial ABNT."],
    },
  };
  const html = renderToStaticMarkup(
    createElement(DiagramStepLayout, {
      previewSlot: createElement("div", { "data-testid": "diagram-preview-marker" }, "Prévia CAD"),
      normCardSlot: createElement(DiagramNormCards, { manifesto }),
      footerSlot: createElement("div", { "data-testid": "diagram-footer-marker" }, "Rodapé"),
    }),
  );
  const previewIdx = html.indexOf("diagram-preview-marker");
  const normIdx = html.indexOf("diagram-norm-cards");
  const footerIdx = html.indexOf("diagram-footer-marker");
  assert.ok(previewIdx >= 0, "preview slot missing");
  assert.ok(normIdx > previewIdx, "cards de norma devem aparecer DEPOIS da prévia");
  assert.ok(footerIdx > normIdx, "rodapé deve aparecer DEPOIS dos cards de norma");
  assert.match(html, /Diagramas exigidos \(Grupo CPFL Energia\)/);
  assert.match(html, /Unifilar BT · Multifilar/);
  assert.match(html, /130 x 130 mm/);
  assert.match(html, /GED 15303 Anexo C/);
  assert.match(html, /Escala vetorial ABNT\./);
});

test("Item 252: deriveDocumentsChecklist usa a mesma fonte do flow e exclui não aplicáveis do contador", () => {
  const { deriveDocumentsChecklist } = load("../src/lib/documentsChecklist.ts");

  const cpflFlow = {
    ...makeFlow(),
    cpfl_portal: {
      checklist_anexos: [
        { doc_kind: "cpfl_anexo_e", rotulo: "Anexo E oficial (Formul_rio__Anexo_E_-_GED_15303.docx)", aplicavel: true, status: "pronto", nota: "" },
        { doc_kind: "cpfl_anexo_f", rotulo: "Anexo F oficial (Formul_rio_Anexo_F_-_GED_15303.xlsx)", aplicavel: true, status: "pronto", nota: "" },
        { doc_kind: "cpfl_anexo_g1", rotulo: "Anexo G.1 oficial (Anexo_G.1_-_Formulário_de_Cadastro_de_Beneficiárias_participantes_do_SCEE.xlsx)", aplicavel: false, status: "nao_aplicavel", nota: "" },
        { doc_kind: "art_assinada", rotulo: "ART/TRT assinada e quitada", aplicavel: true, status: "pendente", nota: "" },
        { doc_kind: "procuracao_assinada", rotulo: "Procuração Pública ou Particular", aplicavel: false, status: "nao_aplicavel", nota: "" },
      ],
    },
  };

  const summary = deriveDocumentsChecklist(cpflFlow);
  assert.equal(summary.items.length, 5);
  assert.equal(summary.readyCount, 2);
  assert.equal(summary.applicableCount, 3);
  assert.equal(summary.counterLabel, "2 de 3 prontos");
  assert.equal(summary.items[0].label, "Anexo E oficial (GED 15303)");
  assert.equal(summary.items[0].targetId, "doc-checklist-cpfl-cpfl_anexo_e");
  assert.equal(summary.items[4].status, "nao_aplicavel");

  // Reatividade à mesma fonte: ao mudar ART para "pronto", o contador atualiza sem estado paralelo.
  const updatedCpflFlow = {
    ...cpflFlow,
    cpfl_portal: {
      checklist_anexos: cpflFlow.cpfl_portal.checklist_anexos.map((item) =>
        item.doc_kind === "art_assinada" ? { ...item, status: "pronto" } : item,
      ),
    },
  };
  const updated = deriveDocumentsChecklist(updatedCpflFlow);
  assert.equal(updated.readyCount, 3);
  assert.equal(updated.counterLabel, "3 de 3 prontos");

  // Neoenergia Elektro: mesma fonte neo_portal.checklist_anexos.
  const neoFlow = {
    ...makeFlow(),
    neo_portal: {
      checklist_anexos: [
        { doc_kind: "identificacao_titular", rotulo: "Identificação do titular", aplicavel: true, status: "pronto", safe_filename: "Anexos/identificacao_titular/abc.pdf" },
        { doc_kind: "procuracao_assinada", rotulo: "Procuração assinada pelo titular", aplicavel: false, status: "nao_aplicavel", safe_filename: null },
        { doc_kind: "art_assinada", rotulo: "ART/TRT emitida no conselho", aplicavel: true, status: "pendente", safe_filename: null },
      ],
    },
  };
  const neoSummary = deriveDocumentsChecklist(neoFlow);
  assert.equal(neoSummary.counterLabel, "1 de 2 prontos");
  assert.equal(neoSummary.items[0].targetId, "doc-checklist-neo-identificacao_titular");

  // Concessionária genérica / Energisa: deriva de subetapas_avaliadas e respeita applicant_is_holder.
  const genericFlow = {
    ...makeFlow(),
    applicant_is_holder: true,
    subetapas_avaliadas: [
      {
        id: "sub_doc",
        aplicavel: true,
        documentos: [
          {
            documento: { id: "d1", nome_oficial: "Memorial", nome_arquivo_saida: "02_Memorial_Descritivo_Tecnico.pdf" },
            aplicavel: true,
            desatualizado: false,
            pode_gerar_previa: true,
          },
          {
            documento: { id: "d_proc", nome_oficial: "Procuração", nome_arquivo_saida: "06_Procuracao_Cliente.pdf" },
            aplicavel: false,
            desatualizado: false,
            pode_gerar_previa: false,
          },
        ],
        uploads: [
          { doc_kind: "art_assinada", rotulo: "ART/TRT", enviado: false, aplicavel: true },
          { doc_kind: "procuracao_assinada", rotulo: "Procuração assinada", enviado: false },
        ],
      },
    ],
  };
  const genSummary = deriveDocumentsChecklist(genericFlow);
  assert.equal(genSummary.readyCount, 1);
  assert.equal(genSummary.applicableCount, 2);
  assert.equal(genSummary.counterLabel, "1 de 2 prontos");
  assert.equal(genSummary.items.find((i) => i.id === "up:procuracao_assinada")?.status, "nao_aplicavel");
});

test("Item 252: DocumentsChecklistSidebar exibe contador, status acessível e botão aria-expanded", () => {
  const { DocumentsChecklistSidebar } = load(
    "../src/components/guided-flow/DocumentsChecklistSidebar.tsx",
  );
  const summary = {
    items: [
      { id: "a", label: "Anexo E oficial (GED 15303)", status: "pronto", targetId: "doc-a", subetapaId: null },
      { id: "b", label: "ART/TRT assinada", status: "pendente", targetId: "doc-b", subetapaId: null },
      { id: "c", label: "Procuração", status: "nao_aplicavel", targetId: "doc-c", subetapaId: null },
    ],
    readyCount: 1,
    applicableCount: 2,
    counterLabel: "1 de 2 prontos",
  };
  const html = renderToStaticMarkup(
    createElement(DocumentsChecklistSidebar, { summary, onSelectItem: () => {} }),
  );
  assert.match(html, /<aside[^>]*aria-label="Checklist de documentos da concessionária"/);
  assert.match(html, /1 de 2 prontos/);
  assert.match(html, /aria-expanded="true"/);
  assert.match(html, /aria-expanded="false"/);
  assert.match(html, /sr-only[^>]*>[^<]*Pronto/);
  assert.match(html, /sr-only[^>]*>[^<]*Pendente/);
  assert.match(html, /sr-only[^>]*>[^<]*Não aplicável/);
  assert.match(html, /fixed inset-x-0 bottom-0/);
});

test("Item 252 + Nomes limpos: CpflGuidedBlocks tem âncoras focáveis para todo item e não expõe nome técnico quebrado", () => {
  const { CpflGuidedBlocks } = load("../src/components/guided-flow/CpflGuidedBlocks.tsx");
  const { deriveDocumentsChecklist } = load("../src/lib/documentsChecklist.ts");
  const portal = {
    distribuidora: "CPFL-P",
    distribuidora_nome: "CPFL Paulista",
    portal_url: "https://example.test/portal",
    g2_email: "gd@example.test",
    aviso: "Aviso",
    g2_vigencia_alerta: null,
    sections: [],
    beneficiarias: [],
    anexo_h: null,
    is_alteration: false,
    pendencias_externas_servico60: ["Pendência externa"],
    checklist_anexos: [
      { doc_kind: "cpfl_anexo_e", rotulo: "Anexo E oficial (Formul_rio__Anexo_E_-_GED_15303.docx)", aplicavel: true, status: "pronto", nota: "Nota E" },
      { doc_kind: "cpfl_anexo_f", rotulo: "Anexo F oficial (Formul_rio_Anexo_F_-_GED_15303.xlsx)", aplicavel: true, status: "pronto", nota: "Nota F" },
      { doc_kind: "cpfl_anexo_g1", rotulo: "Anexo G.1", aplicavel: true, status: "pendente", nota: "Pendências · UC beneficiária" },
      { doc_kind: "cpfl_certificado_inversor", rotulo: "Certificado do fabricante do inversor", aplicavel: true, status: "pendente", nota: "GED 15303 §6.8.6" },
      { doc_kind: "cpfl_contrato_social_pj", rotulo: "Contrato social", aplicavel: false, status: "nao_aplicavel", nota: "Apenas PJ" },
      { doc_kind: "procuracao_assinada", rotulo: "Procuração Pública ou Particular", aplicavel: false, status: "nao_aplicavel", nota: "Somente quando solicitante ≠ titular." },
    ],
  };
  const html = renderToStaticMarkup(
    createElement(CpflGuidedBlocks, { portal, downloadingDoc: null, onDownload: () => {} }),
  );
  const summary = deriveDocumentsChecklist({ ...makeFlow(), cpfl_portal: portal });
  assert.equal(summary.applicableCount, 4);
  assert.equal(summary.readyCount, 2);
  assert.match(html, /Para revisão/);
  assert.match(html, /Pendências · UC beneficiária/);
  assert.match(html, /Certificado do fabricante do inversor/);
  for (const item of summary.items) {
    assert.match(html, new RegExp(`id="${item.targetId}"[^>]*tabindex="-1"`));
  }
  assert.doesNotMatch(html, /Formul_rio__/);
  assert.match(html, /Anexo E oficial \(GED 15303\)/);
  assert.match(html, /Anexo F oficial \(GED 15303\)/);
  assert.match(html, /Não aplicável/);
});

test("Nomes limpos na tela: formatDocumentDisplayName e cleanChecklistLabel traduzem nomes técnicos", () => {
  const { formatDocumentDisplayName, cleanChecklistLabel } = load(
    "../src/lib/documentDisplayNames.ts",
  );
  assert.equal(
    formatDocumentDisplayName("Formul_rio__Anexo_E_-_GED_15303.docx"),
    "Anexo E oficial (GED 15303)",
  );
  assert.equal(
    formatDocumentDisplayName("Formul_rio_Anexo_F_-_GED_15303.xlsx"),
    "Anexo F oficial (GED 15303)",
  );
  assert.equal(
    formatDocumentDisplayName("Anexo_G.1_-_Formulário_de_Cadastro_de_Beneficiárias_participantes_do_SCEE.xlsx"),
    "Anexo G.1 oficial — Beneficiárias SCEE (GED 15303)",
  );
  assert.equal(
    formatDocumentDisplayName("GED15303_Anexo_G.2.docx"),
    "Anexo G.2 oficial — Alteração de beneficiárias (GED 15303)",
  );
  assert.equal(
    formatDocumentDisplayName("06_Procuracao_Cliente.pdf"),
    "Procuração do Titular",
  );
  assert.equal(
    formatDocumentDisplayName("03_Diagrama_Unifilar.pdf"),
    "Diagrama Unifilar (PDF)",
  );
  assert.equal(
    cleanChecklistLabel("Anexo E oficial (Formul_rio__Anexo_E_-_GED_15303.docx)", "cpfl_anexo_e"),
    "Anexo E oficial (GED 15303)",
  );
  assert.equal(
    formatDocumentDisplayName("Anexos/neo_formulario/arquivo.pdf"),
    "Formulário Neoenergia (anexado)",
  );
  assert.equal(
    formatDocumentDisplayName("99_Folha_Personalizada_RT.pdf"),
    "Folha Personalizada RT",
  );
});

test("Item 251: NeoElektroBlocks mostra Não aplicável para procuração quando solicitante é titular", () => {
  const { NeoElektroBlocks } = load("../src/components/guided-flow/NeoElektroBlocks.tsx");
  const baseProps = {
    moduleFields: {},
    fieldErrors: {},
    hasUnsavedChanges: false,
    saving: false,
    uploadingKind: null,
    reviewReason: null,
    representationAndRateioSlot: null,
    onFieldChange: () => {},
    onSave: () => {},
    onUpload: () => {},
    onConfirmReview: () => {},
    onNavigateEtapa: () => {},
  };
  const makeNeoFlow = (isHolder) => ({
    ...makeFlow(),
    applicant_is_holder: isHolder,
    subetapas_avaliadas: [
      {
        id: "neo_conferencia_docs",
        aplicavel: true,
        campos: [],
        documentos: [],
        uploads: [
          {
            doc_kind: "procuracao_assinada",
            rotulo: "Procuração assinada pelo titular",
            enviado: false,
            aplicavel: !isHolder,
            motivo_nao_aplicavel: isHolder ? "Solicitante é o próprio titular da UC." : null,
            original_filename: null,
            file_url: null,
            uploaded_at: null,
          },
        ],
      },
    ],
    revisao_final: { pendencias: [] },
    neo_review: null,
    neo_portal: null,
  });

  const htmlHolder = renderToStaticMarkup(
    createElement(NeoElektroBlocks, { ...baseProps, flow: makeNeoFlow(true) }),
  );
  assert.match(htmlHolder, /Não aplicável/);
  assert.match(htmlHolder, /Solicitante é o próprio titular/);
  assert.doesNotMatch(htmlHolder, /id="field-procuracao_assinada"/);

  const htmlThird = renderToStaticMarkup(
    createElement(NeoElektroBlocks, { ...baseProps, flow: makeNeoFlow(false) }),
  );
  assert.match(htmlThird, /id="field-procuracao_assinada"/);
  assert.match(htmlThird, /Anexar/);
});

test("Item 251 + Nomes limpos: DossierExportStep omite botão de procuração quando solicitante é titular", () => {
  const { DossierExportStep } = load("../src/components/guided-flow/DossierExportStep.tsx");
  const project = {
    id: "proj-1",
    code: "AS-001",
    utility_company: "CPFL Paulista",
    client_name: "Cliente Teste",
  };
  const makeDossierFlow = (isHolder) => ({
    ...makeFlow(),
    applicant_is_holder: isHolder,
    invalidation: { base_fingerprint: "fp1" },
    subetapas_avaliadas: [],
    manifesto: {
      identidade: { grupo: "CPFL", normas: [] },
      escopo: { ligacoes_suportadas: ["Bifásico"], potencia_max_kw: 75 },
      documentos: [],
      protocolo: {
        canal_portal: "Projetos Particulares",
        portal_url: "https://example.test/portal",
        ordem_upload: [],
        passos_externos_integrador: [],
        procuracao_regra: "Obrigatória somente quando solicitante ≠ titular.",
      },
    },
    revisao_final: {
      apto_para_protocolo: false,
      bloqueado_exportacao_pronto: false,
      bloqueado_exportacao_estudo: false,
      artefatos_desatualizados: [],
      pendencias: [],
      revisao_concluida: true,
    },
  });

  const htmlHolder = renderToStaticMarkup(
    createElement(DossierExportStep, {
      project,
      flow: makeDossierFlow(true),
      onNavigateEtapa: () => {},
      onExportCompleted: async () => {},
    }),
  );
  assert.match(htmlHolder, /Não aplicável neste projeto/);
  assert.doesNotMatch(htmlHolder, /Procuração \(PDF\)/);

  const htmlThird = renderToStaticMarkup(
    createElement(DossierExportStep, {
      project,
      flow: makeDossierFlow(false),
      onNavigateEtapa: () => {},
      onExportCompleted: async () => {},
    }),
  );
  assert.match(htmlThird, /Obrigatória somente quando solicitante ≠ titular\./);
});



