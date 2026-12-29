import { adminRequest, buildSearchHeaders } from "./admin-api";

export const stages = {
  prospectada: "Prospectada",
  reuniao_agendada: "Reunião agendada",
  apresentacao_feita: "Apresentação feita",
  beta_convidado: "Convite para o beta",
  ativou: "Ativou",
  primeiro_projeto_gratis: "Primeiro projeto grátis",
  pagante: "Pagante",
  perdida: "Perdida",
} as const;
export type Stage = keyof typeof stages;
export const sources = {
  cold_call: "Ligação ativa",
  indicacao: "Indicação",
  landing: "Página do site",
  outro: "Outra",
};
export const losses = {
  sem_interesse: "Sem interesse",
  preco: "Preço",
  concorrente: "Já usa concorrente",
  sem_retorno: "Sem retorno",
  fora_escopo: "Concessionária fora do escopo",
  outro: "Outro motivo",
};
export type Fields = {
  name: string;
  contact: string;
  email: string;
  phone: string;
  city: string;
  uf: string;
  utilities: string[];
  source: keyof typeof sources;
  owner_id: string;
  due_on: string | null;
  next_action: string;
};
export type Summary = Pick<Fields, "name" | "city" | "uf" | "owner_id" | "due_on" | "next_action"> & {
  id: string;
  version: number;
  stage: Stage;
  reason: keyof typeof losses | null;
  archived: boolean;
  linked: boolean;
  fraud_alerts_count?: number;
};
export type Listing = {
  items: Summary[];
  total: number;
  counts: Partial<Record<Stage, number>>;
  owners: Record<string, string>;
  today: string;
  search_truncated: boolean;
};
export type HistoryItem = {
  action: "create" | "note" | "move" | "edit" | "archive" | "link" | "grant" | "exception";
  at: string;
  author: string;
  version: number;
  previous?: Stage;
  stage?: Stage;
  reason?: keyof typeof losses;
  company_name?: string;
  note?: string;
  next_action?: string;
  due_on?: string;
  fields?: string[];
};
export type CrmFraudAlertCompanyRef = {
  company_id: string | null;
  company_name: string;
  cnpj_masked: string | null;
  cnpj_hash_short: string;
  deleted: boolean;
};
export type CrmFraudAlert = {
  signal_type: "rt_registration" | "responsible_phone" | "responsible_email";
  signal_label: string;
  distinct_cnpjs_count: number;
  other_company_ids: string[];
  other_companies?: CrmFraudAlertCompanyRef[];
  last_seen_at: string | null;
};
export type CrmEntitlementSummary = {
  free_slots_total: number;
  free_slots_used: number;
  free_slots_remaining: number;
  has_active_access_window: boolean;
  active_access_window_expires_at: string | null;
  suspension_scope: "login" | "extraction" | null;
};
export type Usage = {
  id: string;
  name: string;
  cnpj_masked: string | null;
  created_at: string;
  profile_complete: boolean;
  projects: number;
  exports: number;
  last_activity_at: string | null;
  consumed_at: string | null;
  same_cnpj_consumed_at: string | null;
  granted_at: string | null;
  cnpj_verified: boolean;
  fraud_alerts?: CrmFraudAlert[];
  fraud_alerts_count?: number;
  entitlement?: CrmEntitlementSummary;
};
export type Card = Summary & Fields & { history: HistoryItem[]; company: Usage | null };
export type Change =
  | { action: "edit"; fields: Fields }
  | { action: "note"; note: string }
  | { action: "move"; stage: Stage; reason?: string; note?: string }
  | { action: "link"; company_id: string; confirmed: true }
  | { action: "grant"; exception: boolean; note: string }
  | { action: "archive" };

const root = "/api/admin/crm";
export function loadCards(
  search: string,
  stage: Stage | "",
  archived: boolean,
  direction: "asc" | "desc",
  page: number,
) {
  const query = new URLSearchParams({
    archived: String(archived),
    direction,
    page: String(page),
    page_size: "50",
  });
  if (stage) query.set("stage", stage);
  return adminRequest<Listing>(root + "?" + query, buildSearchHeaders(search));
}
export const loadCard = (id: string) => adminRequest<Card>(root + "/" + id);
export const createCard = (fields: Fields) =>
  adminRequest<Card>(root, undefined, { method: "POST", body: fields });
export const changeCard = (card: Summary, change: Change) =>
  adminRequest<Card>(root + "/" + card.id, undefined, {
    method: "PATCH",
    body: { version: card.version, ...change },
  });

export function dueLabel(due: string | null, today: string) {
  if (!due) return "Sem data";
  const delta = (Date.parse(due) - Date.parse(today)) / 86400000;
  if (delta === 0) return "Hoje";
  if (delta === 1) return "Amanhã";
  const date = due.split("-").reverse().join("/");
  return delta < 0 ? "Vencida · " + date : date;
}
