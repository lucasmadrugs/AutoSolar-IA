import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { createJiti } from "jiti";

const srcRoot = fileURLToPath(new URL("../src", import.meta.url));
const load = createJiti(import.meta.url, {
  alias: { "@": srcRoot },
  jsx: { runtime: "automatic" },
});

const {
  AUTOSAVE_DEBOUNCE_MS,
  BACKOFF_DELAYS_MS,
  TAB_SYNC_STORAGE_KEY,
  computeBackoffMs,
  formatAutosaveStatusLabel,
  formatSavedTimeSP,
  getNestedFieldValue,
  isRetryableNetworkError,
  isVersionConflictError,
  resolveConflictValues,
  sanitizeCrossTabSyncPayload,
} = load("../src/lib/projectAutosave.ts");

function walkFiles(dir) {
  const out = [];
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    const st = statSync(full);
    if (st.isDirectory()) out.push(...walkFiles(full));
    else if (/\.(ts|tsx|js|jsx|mjs)$/.test(entry)) out.push(full);
  }
  return out;
}

test("debounce, backoff exponencial e classificação de erros", () => {
  assert.equal(AUTOSAVE_DEBOUNCE_MS, 1000);
  assert.deepEqual([...BACKOFF_DELAYS_MS], [1000, 2000, 4000, 8000, 15000]);
  assert.equal(computeBackoffMs(-1), 1000);
  assert.equal(computeBackoffMs(0), 1000);
  assert.equal(computeBackoffMs(2), 4000);
  assert.equal(computeBackoffMs(99), 15000);

  assert.equal(isRetryableNetworkError(new TypeError("Failed to fetch")), true);
  assert.equal(isRetryableNetworkError({ status: 0 }), true);
  assert.equal(isRetryableNetworkError({ status: 503 }), true);
  assert.equal(isRetryableNetworkError({ status: 429 }), true);
  assert.equal(isRetryableNetworkError({ status: 409 }), false);
  assert.equal(isRetryableNetworkError({ status: 422 }), false);
  assert.equal(isRetryableNetworkError({ status: 428 }), false);
  assert.equal(isRetryableNetworkError({ status: 401 }), false);
  assert.equal(isRetryableNetworkError({ status: 403 }), false);

  assert.equal(
    isVersionConflictError({
      status: 409,
      conflict: { code: "VERSION_CONFLICT", versao_atual: 2 },
    }),
    true,
  );
  assert.equal(isVersionConflictError({ status: 409, conflict: { code: "OTHER" } }), false);
  assert.equal(isVersionConflictError({ status: 422 }), false);
});

test("rótulos de estado de salvamento e fuso America/Sao_Paulo", () => {
  const iso = "2026-12-28T22:30:00Z";
  assert.equal(formatSavedTimeSP(iso), "19:30");
  assert.equal(formatAutosaveStatusLabel("saving", iso), "Salvando…");
  assert.equal(formatAutosaveStatusLabel("saved", iso), "Salvo às 19:30");
  assert.equal(formatAutosaveStatusLabel("offline_retrying", iso), "Sem conexão — tentando de novo");
  assert.equal(formatAutosaveStatusLabel("conflict", iso), "Conflito de edição");
});

test("resolução de conflito preserva campos disjuntos e resolve chaves pontuadas sem mutação", () => {
  const localSnapshot = {
    client_phone: "11999998888",
    client_name: "Meu Nome",
    location: { mailing: "Meu Endereço 123", uc: "999" },
    module_fields: { foo: "local", keep: "ok" },
  };
  const before = JSON.stringify(localSnapshot);

  // Conflito em campos diferentes: mantém tudo local
  const disjoint = resolveConflictValues(
    localSnapshot,
    {
      code: "VERSION_CONFLICT",
      message: "Conflito",
      versao_base: 1,
      versao_atual: 2,
      updated_by: "u2",
      updated_by_name: "Outro",
      updated_at: "2026-12-28T22:30:00Z",
      secao_alterada: "cliente_uc",
      secao_alterada_label: "Cliente e UC",
      campos_alterados: ["client_email"],
      secao_requisitada: "cliente_uc",
      mesma_secao: true,
      campos_em_conflito: [],
      pode_reaplicar_automaticamente: true,
      valores_atuais_conflitantes: {},
    },
    {},
  );
  assert.deepEqual(disjoint, localSnapshot);

  // Conflito sobreposto em campo raiz e chaves pontuadas (location.mailing, module_fields.foo)
  assert.equal(getNestedFieldValue(localSnapshot, "location.mailing"), "Meu Endereço 123");
  assert.equal(getNestedFieldValue(localSnapshot, "module_fields.foo"), "local");

  const merged = resolveConflictValues(
    localSnapshot,
    {
      code: "VERSION_CONFLICT",
      message: "Conflito",
      versao_base: 1,
      versao_atual: 3,
      updated_by: "u2",
      updated_by_name: "Outro",
      updated_at: "2026-12-28T22:30:00Z",
      secao_alterada: "cliente_uc",
      secao_alterada_label: "Cliente e UC",
      campos_alterados: ["client_name", "location.mailing", "module_fields.foo"],
      secao_requisitada: "cliente_uc",
      mesma_secao: true,
      campos_em_conflito: ["client_name", "location.mailing", "module_fields.foo"],
      pode_reaplicar_automaticamente: false,
      valores_atuais_conflitantes: {
        client_name: "Nome Servidor",
        "location.mailing": "Endereço Servidor",
        "module_fields.foo": "servidor",
      },
    },
    {
      client_name: "mine",
      "location.mailing": "server",
      "module_fields.foo": "server",
    },
  );

  assert.equal(merged.client_name, "Meu Nome");
  assert.equal(merged.client_phone, "11999998888");
  assert.equal(merged.location.mailing, "Endereço Servidor");
  assert.equal(merged.location.uc, "999");
  assert.equal(merged.module_fields.foo, "servidor");
  assert.equal(merged.module_fields.keep, "ok");
  assert.equal(JSON.stringify(localSnapshot), before);
});

test("sanitizeCrossTabSyncPayload remove qualquer PII do cliente", () => {
  const clean = sanitizeCrossTabSyncPayload({
    type: "PROJECT_SAVED",
    projectId: "proj-1",
    versao: 4,
    section: "cliente_uc",
    tabId: "tab-abc",
    updatedAt: "2026-12-28T22:30:00Z",
    client_name: "Maria Secreta",
    client_document: "12345678909",
    uc_number: "99887766",
    installation_address: "Rua X, 100",
    consumption_history: [500, 600],
  });
  assert.deepEqual(Object.keys(clean).sort(), [
    "projectId",
    "section",
    "tabId",
    "type",
    "updatedAt",
    "versao",
  ]);
  assert.equal(JSON.stringify(clean).includes("Maria"), false);
  assert.equal(JSON.stringify(clean).includes("12345678909"), false);
  assert.equal(JSON.stringify(clean).includes("99887766"), false);
  assert.equal(sanitizeCrossTabSyncPayload({ type: "OTHER" }), null);
});

test("inspeção estática: sem PII em localStorage/sessionStorage, acessibilidade e chaves estáveis", () => {
  const files = walkFiles(srcRoot);
  const storageHits = [];
  for (const file of files) {
    const content = readFileSync(file, "utf8");
    if (/\b(localStorage|sessionStorage)\b/.test(content)) {
      storageHits.push({ file, content });
    }
  }
  for (const hit of storageHits) {
    if (hit.file.endsWith("useProjectAutosave.ts")) {
      assert.match(hit.content, /localStorage\.setItem\(TAB_SYNC_STORAGE_KEY/);
      assert.match(hit.content, /localStorage\.removeItem\(TAB_SYNC_STORAGE_KEY\)/);
      assert.doesNotMatch(hit.content, /client_name|client_document|installation_address|uc_number/);
    } else if (hit.file.endsWith("api.ts")) {
      assert.match(hit.content, new RegExp(`localStorage\\.removeItem\\("${TAB_SYNC_STORAGE_KEY}"\\)`));
      assert.doesNotMatch(hit.content, /localStorage\.setItem|sessionStorage\.setItem/);
    } else {
      assert.doesNotMatch(
        hit.content,
        /(localStorage|sessionStorage)\.setItem\([^)]*(client_name|client_document|cpf|cnpj|uc_number|installation_address|consumption)/i,
        `PII detectada em storage em ${hit.file}`,
      );
    }
  }

  const conflictDialog = readFileSync(
    new URL("../src/components/project/ProjectConflictDialog.tsx", import.meta.url),
    "utf8",
  );
  assert.match(conflictDialog, /<dialog\b/);
  assert.doesNotMatch(conflictDialog, /role="dialog"|aria-modal/);
  assert.match(conflictDialog, /overscrollBehavior:\s*"contain"/);
  assert.match(conflictDialog, /Recarregar versão nova/);
  assert.match(conflictDialog, /Duplicar projeto com minha versão/);
  assert.match(conflictDialog, /!hasOverlap && !conflict\.pode_reaplicar_automaticamente/);

  const statusBadge = readFileSync(
    new URL("../src/components/project/ProjectAutosaveStatus.tsx", import.meta.url),
    "utf8",
  );
  assert.match(statusBadge, /aria-live=/);
  assert.match(statusBadge, /role=\{isAlert \? "alert" : "status"\}/);

  const hookSrc = readFileSync(
    new URL("../src/hooks/useProjectAutosave.ts", import.meta.url),
    "utf8",
  );
  assert.match(hookSrc, /beforeunload/);
  assert.match(hookSrc, /!hasPendingChanges && phase !== "saving" && phase !== "dirty" && phase !== "offline_retrying"/);

  const pageSrc = readFileSync(
    new URL("../src/app/projetos/[id]/page.tsx", import.meta.url),
    "utf8",
  );
  assert.doesNotMatch(pageSrc, /key=\{[^}]*project\.updated_at/);
  assert.match(pageSrc, /setFocusSubetapa\(flowData\.subetapa_atual \?\? null\)/);
});
