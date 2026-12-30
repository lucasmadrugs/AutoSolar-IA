/**
 * Núcleo puro (sem React) para autosave, retry com backoff exponencial,
 * detecção de conflitos otimistas e sincronização segura entre abas (sem PII).
 */

export const AUTOSAVE_DEBOUNCE_MS = 1000;
export const BACKOFF_DELAYS_MS = [1000, 2000, 4000, 8000, 15000] as const;
export const TAB_SYNC_CHANNEL = "autosolar-project-sync";
export const TAB_SYNC_STORAGE_KEY = "autosolar:tab-sync";

export type AutosavePhase =
  | "idle"
  | "dirty"
  | "saving"
  | "saved"
  | "offline_retrying"
  | "conflict"
  | "error";

export interface VersionConflictDetail {
  code: "VERSION_CONFLICT";
  message: string;
  versao_base: number;
  versao_atual: number;
  updated_by: string | null;
  updated_by_name: string;
  updated_at: string;
  secao_alterada: string;
  secao_alterada_label: string;
  campos_alterados: string[];
  secao_requisitada: string;
  mesma_secao: boolean;
  campos_em_conflito: string[];
  pode_reaplicar_automaticamente: boolean;
  valores_atuais_conflitantes: Record<string, unknown>;
}

export interface CrossTabSyncMessage {
  type: "PROJECT_SAVED";
  projectId: string;
  versao: number;
  section: string;
  tabId: string;
  updatedAt: string;
}

export const FIELD_LABELS_PT_BR: Record<string, string> = {
  client_name: "Nome do titular",
  client_document: "CPF / CNPJ",
  client_phone: "Telefone",
  client_email: "E-mail",
  installation_address: "Endereço da instalação",
  utility_company: "Concessionária",
  connection_type: "Tipo de ligação",
  tariff_brl_kwh: "Tarifa (R$/kWh)",
  uc_number: "Número da UC",
  consumer_class: "Classe de consumo",
  subgroup: "Subgrupo",
  grid_voltage: "Tensão da rede",
  inverter_phases: "Fases do inversor",
  entrance_breaker_a: "Disjuntor geral (A)",
  entrance_environment: "Ambiente do padrão",
  generation_installed: "Geração já instalada",
  remote_self_consumption: "Autoconsumo remoto",
  credit_allocations: "Beneficiárias / rateio",
  dc_cable_distance_m: "Distância cabo CC (m)",
  ac_cable_distance_m: "Distância cabo CA (m)",
  min_ambient_temp_c: "Temperatura mínima (°C)",
  entrance_photo_url: "Foto do padrão de entrada",
  breaker_photo_url: "Foto do disjuntor geral",
  "location.mailing": "Endereço de correspondência",
  "location.uc": "UC da localização",
  "location.points": "Coordenadas no mapa",
  latitude: "Latitude",
  longitude: "Longitude",
  coordenada_confirmada: "Confirmação da coordenada",
  applicant_is_holder: "Solicitante é o titular",
  credit_change_requested: "Alteração de beneficiárias",
  notes: "Observações",
  status: "Status do projeto",
  bom: "Equipamentos / BOM",
  module_doc_id: "Módulo FV",
  inverter_doc_id: "Inversor FV",
  module_power_wp: "Potência do módulo (Wp)",
  module_count_override: "Quantidade de módulos",
  protocol_number: "Número ART/TRT",
  validation_code: "Código de validação ART/TRT",
  activity_description: "Descrição da atividade ART/TRT",
  base_cost_brl: "Custo base (R$)",
  margin_percent: "Margem (%)",
  final_price_brl: "Preço final (R$)",
  cash_discount_percent: "Desconto à vista (%)",
  validity_days: "Validade (dias)",
  cip_monthly_brl: "CIP/COSIP mensal (R$)",
  energy_inflation_annual_pct: "Inflação energética anual (%)",
  discount_rate_annual_pct: "Taxa de desconto TMA (%)",
  simultaneity_pct: "Simultaneidade (%)",
  system_losses_pct: "Perdas do sistema (%)",
  financing_monthly_rate_pct: "Taxa de financiamento (% a.m.)",
  proposal_title: "Título da proposta",
  commercial_notes: "Notas comerciais",
};

export function fieldLabelPtBr(fieldKey: string): string {
  if (FIELD_LABELS_PT_BR[fieldKey]) return FIELD_LABELS_PT_BR[fieldKey];
  if (fieldKey.startsWith("module_fields.")) {
    return fieldKey.replace("module_fields.", "Campo do módulo: ");
  }
  if (fieldKey.startsWith("diagrama.")) {
    return fieldKey.replace("diagrama.", "Zona do diagrama: ");
  }
  if (fieldKey.startsWith("crm.")) {
    return fieldKey.replace("crm.", "Acompanhamento: ");
  }
  if (fieldKey.startsWith("uploads.")) {
    return fieldKey.replace("uploads.", "Anexo: ");
  }
  return fieldKey;
}

/**
 * Fila serial de escritas da MESMA aba. Dois formulários da mesma etapa têm
 * debounce/inFlight próprios; sem serialização os dois leem a mesma versaoBase
 * (ex.: v5), o primeiro grava v6 e o segundo bate 409 contra si mesmo.
 * Quem enfileira deve ler a versão conhecida DENTRO da tarefa, nunca antes.
 * Conflito real (outra aba/usuário) continua propagando o 409 da tarefa.
 */
export interface SerialWriteQueue {
  enqueue: <T>(task: () => Promise<T>) => Promise<T>;
}

export function createSerialWriteQueue(): SerialWriteQueue {
  let tail: Promise<unknown> = Promise.resolve();
  return {
    enqueue<T>(task: () => Promise<T>): Promise<T> {
      const run = tail.then(task, task);
      // Erro de uma escrita não pode travar as próximas da fila.
      tail = run.then(
        () => undefined,
        () => undefined,
      );
      return run;
    },
  };
}

export interface StepFormatError {
  fieldId: string;
  label: string;
  message: string;
}

/**
 * Primeiro erro de formato da etapa Cliente e UC, nomeando o campo e o id do
 * input visível para rolar/focar. Sem isso o aviso era genérico ("formato
 * inválido destacado") e o destaque podia estar num campo oculto de outro
 * formulário — o usuário não achava o que corrigir.
 */
export function firstStepFormatError(errors: {
  documentError: string | null;
  breakerError: string | null;
}): StepFormatError | null {
  if (errors.documentError) {
    return {
      fieldId: "field-client_document",
      label: "CPF / CNPJ",
      message: `Corrija o campo CPF / CNPJ antes de continuar: ${errors.documentError}`,
    };
  }
  if (errors.breakerError) {
    return {
      fieldId: "field-entrance_breaker_a",
      label: "Corrente do disjuntor geral (A)",
      message: `Corrija o campo Corrente do disjuntor geral (A) antes de continuar: ${errors.breakerError}`,
    };
  }
  return null;
}

export function computeBackoffMs(attempt: number): number {
  const idx = Math.max(0, Math.min(BACKOFF_DELAYS_MS.length - 1, attempt));
  return BACKOFF_DELAYS_MS[idx];
}

export function isVersionConflictError(err: unknown): err is { status: number; conflict: VersionConflictDetail; message: string } {
  if (!err || typeof err !== "object") return false;
  const candidate = err as { status?: number; conflict?: VersionConflictDetail };
  return candidate.status === 409 && candidate.conflict?.code === "VERSION_CONFLICT";
}

export function isRetryableNetworkError(err: unknown): boolean {
  if (!err) return false;
  if (typeof err === "object" && "status" in err && typeof (err as { status?: unknown }).status === "number") {
    const st = (err as { status: number }).status;
    // Erros determinísticos nunca devem entrar em loop de retry
    if (st === 400 || st === 401 || st === 403 || st === 404 || st === 409 || st === 422 || st === 428) {
      return false;
    }
    return st === 0 || st === 408 || st === 429 || st === 502 || st === 503 || st === 504;
  }
  if (err instanceof TypeError) return true;
  if (err instanceof Error && /network|fetch|offline|timeout|failed to fetch|load failed/i.test(err.message)) {
    return true;
  }
  return false;
}

export function createMutationId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `mut-${crypto.randomUUID()}`;
  }
  return `mut-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

export function formatSavedTimeSP(input: Date | string | null | undefined): string {
  if (!input) return "";
  const date = typeof input === "string" ? new Date(input) : input;
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("pt-BR", {
    timeZone: "America/Sao_Paulo",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function formatAutosaveStatusLabel(
  phase: AutosavePhase,
  lastSavedAt: Date | string | null | undefined,
): string {
  switch (phase) {
    case "saving":
      return "Salvando…";
    case "saved": {
      const hhmm = formatSavedTimeSP(lastSavedAt);
      return hhmm ? `Salvo às ${hhmm}` : "Salvo";
    }
    case "offline_retrying":
      return "Sem conexão — tentando de novo";
    case "conflict":
      return "Conflito de edição";
    case "dirty":
      return "Alterações pendentes…";
    case "error":
      return "Falha ao salvar";
    default: {
      const hhmm = formatSavedTimeSP(lastSavedAt);
      return hhmm ? `Salvo às ${hhmm}` : "Rascunho salvo";
    }
  }
}

export function formatConflictValue(val: unknown): string {
  if (val === null || val === undefined || val === "") return "(vazio)";
  if (typeof val === "boolean") return val ? "Sim" : "Não";
  if (typeof val === "number" || typeof val === "string") return String(val);
  if (Array.isArray(val)) return `${val.length} item(ns)`;
  try {
    return JSON.stringify(val);
  } catch {
    return String(val);
  }
}

function deepCloneValue<T>(value: T): T {
  if (Array.isArray(value)) {
    return value.map((item) => deepCloneValue(item)) as unknown as T;
  }
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      out[k] = deepCloneValue(v);
    }
    return out as T;
  }
  return value;
}

export function getNestedFieldValue(
  obj: Record<string, unknown> | null | undefined,
  dottedKey: string,
): unknown {
  if (!obj || !dottedKey) return undefined;
  if (Object.prototype.hasOwnProperty.call(obj, dottedKey)) {
    return obj[dottedKey];
  }
  const parts = dottedKey.split(".").filter(Boolean);
  let cursor: unknown = obj;
  for (const part of parts) {
    if (!cursor || typeof cursor !== "object" || Array.isArray(cursor)) {
      return undefined;
    }
    const record = cursor as Record<string, unknown>;
    if (!Object.prototype.hasOwnProperty.call(record, part)) {
      return undefined;
    }
    cursor = record[part];
  }
  return cursor;
}

export function setOrDeleteNestedFieldValue(
  obj: Record<string, unknown>,
  dottedKey: string,
  hasValue: boolean,
  value?: unknown,
): void {
  const parts = dottedKey.split(".").filter(Boolean);
  if (parts.length === 0) return;
  if (parts.length === 1 || Object.prototype.hasOwnProperty.call(obj, dottedKey)) {
    if (hasValue) obj[dottedKey] = deepCloneValue(value);
    else delete obj[dottedKey];
    return;
  }
  let cursor: Record<string, unknown> = obj;
  for (let i = 0; i < parts.length - 1; i += 1) {
    const part = parts[i];
    const next = cursor[part];
    if (!next || typeof next !== "object" || Array.isArray(next)) {
      if (!hasValue) return;
      const created: Record<string, unknown> = {};
      cursor[part] = created;
      cursor = created;
    } else {
      cursor = next as Record<string, unknown>;
    }
  }
  const leaf = parts[parts.length - 1];
  if (hasValue) cursor[leaf] = deepCloneValue(value);
  else delete cursor[leaf];
}

/**
 * Monta o payload final ao resolver conflito:
 * - campos não sobrepostos mantêm o valor local do usuário;
 * - campos conflitantes respeitam a escolha explícita ("mine" | "server") campo a campo.
 */
export function resolveConflictValues(
  localSnapshot: Record<string, unknown>,
  conflict: VersionConflictDetail,
  perFieldChoices: Record<string, "mine" | "server">,
): Record<string, unknown> {
  const merged: Record<string, unknown> = deepCloneValue(localSnapshot);
  const overlapping = new Set(conflict.campos_em_conflito || []);
  const serverVals = conflict.valores_atuais_conflitantes || {};
  for (const field of overlapping) {
    const choice = perFieldChoices[field] ?? "server";
    if (choice === "server") {
      if (Object.prototype.hasOwnProperty.call(serverVals, field)) {
        setOrDeleteNestedFieldValue(merged, field, true, serverVals[field]);
      } else {
        setOrDeleteNestedFieldValue(merged, field, false);
      }
    }
  }
  return merged;
}

/**
 * Permite somente metadados não sensíveis nas mensagens de sincronização entre abas.
 * Garante ZERO PII do cliente (nome, CPF/CNPJ, UC, endereço, consumo) em storage/BroadcastChannel.
 */
export function sanitizeCrossTabSyncPayload(raw: unknown): CrossTabSyncMessage | null {
  if (!raw || typeof raw !== "object") return null;
  const obj = raw as Record<string, unknown>;
  if (obj.type !== "PROJECT_SAVED") return null;
  if (typeof obj.projectId !== "string" || !obj.projectId.trim()) return null;
  if (typeof obj.versao !== "number" || !Number.isInteger(obj.versao) || obj.versao < 1) return null;
  if (typeof obj.section !== "string" || !obj.section.trim()) return null;
  if (typeof obj.tabId !== "string" || !obj.tabId.trim()) return null;
  const updatedAt = typeof obj.updatedAt === "string" ? obj.updatedAt : new Date().toISOString();
  return {
    type: "PROJECT_SAVED",
    projectId: obj.projectId.slice(0, 64),
    versao: obj.versao,
    section: obj.section.slice(0, 64),
    tabId: obj.tabId.slice(0, 64),
    updatedAt: updatedAt.slice(0, 64),
  };
}
