import { adminRequest, buildSearchHeaders } from "./admin-api";

export type CnpjStatus = "verified" | "missing" | "divergent" | "invalid";
export type SuspensionScope = "login" | "extraction";
export type GrantEventType = "grant_extra_free_project" | "grant_access_window" | "grant_dxf_access";
export type GrantStatus = "active" | "consumed" | "expired" | "revoked";

export const GRANT_LABELS: Record<GrantEventType, string> = {
  grant_extra_free_project: "Projeto grátis extra",
  grant_access_window: "Período de uso liberado",
  grant_dxf_access: "Acesso a editáveis (DXF/Excel/Word)",
};

export const GRANT_STATUS_LABELS: Record<GrantStatus, string> = {
  active: "Ativa",
  consumed: "Consumida",
  expired: "Vencida",
  revoked: "Revogada",
};

export const SUSPENSION_LABELS: Record<SuspensionScope, string> = {
  extraction: "Bloquear extrações (rascunhos livres)",
  login: "Bloquear login e sessões",
};

export const CNPJ_STATUS_LABELS: Record<CnpjStatus, string> = {
  verified: "Verificado",
  missing: "Ausente",
  divergent: "Divergente (empresa × perfil)",
  invalid: "Inválido",
};

export interface EntitlementFraudAlertCompanyRef {
  company_id: string | null;
  company_name: string;
  cnpj_masked: string | null;
  cnpj_hash_short: string;
  deleted: boolean;
}

export interface EntitlementFraudAlert {
  signal_type: "rt_registration" | "responsible_phone" | "responsible_email";
  signal_label: string;
  distinct_cnpjs_count: number;
  other_company_ids: string[];
  other_companies?: EntitlementFraudAlertCompanyRef[];
  last_seen_at: string | null;
}

export interface EntitlementCompanyItem {
  company_id: string;
  company_name: string;
  cnpj_masked: string | null;
  cnpj_hash?: string | null;
  cnpj_status: CnpjStatus;
  cnpj_verified: boolean;
  cnpj_locked?: boolean;
  free_slots_total: number;
  free_slots_used: number;
  free_slots_remaining: number;
  has_active_access_window: boolean;
  active_access_window_expires_at: string | null;
  has_active_dxf_grant?: boolean;
  active_dxf_grant_expires_at?: string | null;
  suspension_scope: SuspensionScope | null;
  fraud_alerts_count: number;
  extractions_count: number;
  projects_count: number;
}

export interface EntitlementCompanyListResponse {
  items: EntitlementCompanyItem[];
  total: number;
  page: number;
  page_size: number;
  search_truncated: boolean;
}

export interface EntitlementUserItem {
  id: string;
  nome: string;
  email: string;
  role: string;
  platform_role: string | null;
  ativo: boolean;
  suspension_scope: SuspensionScope | null;
  suspended_at: string | null;
  suspension_reason_public: string | null;
}

export interface EntitlementGrantItem {
  id: string;
  event_type: GrantEventType;
  status: GrantStatus;
  expires_at: string | null;
  reason: string;
  actor_usuario_id: string | null;
  actor_nome: string | null;
  created_at: string;
  revoked: boolean;
  revoked_at: string | null;
  revoked_by_nome: string | null;
  consumed_project_id: string | null;
}

export interface EntitlementTimelineItem {
  id: string;
  kind: "ledger" | "extraction" | "fraud_alert";
  event_type: string;
  label: string;
  occurred_at: string;
  actor_nome: string | null;
  project_id: string | null;
  usuario_id: string | null;
  reference_event_id: string | null;
  scope: SuspensionScope | null;
  expires_at: string | null;
  reason: string | null;
  public_reason?: string | null;
  extraction_type: string | null;
  artifact_key: string | null;
  entitlement_source: string | null;
  file_sha256_short: string | null;
  file_size_bytes: number | null;
  drift_fields: string[];
  signal_type: string | null;
  distinct_cnpjs_count: number | null;
}

export interface EntitlementCompanyDetail {
  company_id: string | null;
  company_name: string;
  cnpj_masked: string | null;
  cnpj_hash?: string | null;
  cnpj_status: CnpjStatus;
  cnpj_verified: boolean;
  cnpj_locked?: boolean;
  company_deleted?: boolean;
  suspension_scope: SuspensionScope | null;
  suspended_at: string | null;
  suspension_reason_public: string | null;
  base_free_total: number;
  extra_free_granted: number;
  free_slots_total: number;
  free_slots_used: number;
  free_slots_remaining: number;
  consumed_project_ids: string[];
  designated_project_id: string | null;
  has_active_access_window: boolean;
  active_access_window_expires_at: string | null;
  has_active_dxf_grant?: boolean;
  active_dxf_grant_expires_at?: string | null;
  projects_count: number;
  users: EntitlementUserItem[];
  grants: EntitlementGrantItem[];
  extractions_summary: {
    total: number;
    by_type: Record<string, number>;
  };
  fraud_alerts: EntitlementFraudAlert[];
  timeline: EntitlementTimelineItem[];
}

export interface EntitlementMutationResponse {
  event_id: string;
  event_type: string;
  detail: EntitlementCompanyDetail;
}

const root = "/api/admin/entitlements";

export function listEntitlementCompanies(params: {
  search?: string;
  page?: number;
  pageSize?: number;
}): Promise<EntitlementCompanyListResponse> {
  const query = new URLSearchParams({
    page: String(params.page ?? 1),
    page_size: String(params.pageSize ?? 25),
  });
  return adminRequest<EntitlementCompanyListResponse>(
    `${root}/companies?${query.toString()}`,
    buildSearchHeaders(params.search),
  );
}

export function getEntitlementCompanyDetail(companyId: string): Promise<EntitlementCompanyDetail> {
  return adminRequest<EntitlementCompanyDetail>(`${root}/companies/${encodeURIComponent(companyId)}`);
}

export function getEntitlementByCnpjHash(cnpjHash: string): Promise<EntitlementCompanyDetail> {
  return adminRequest<EntitlementCompanyDetail>(`${root}/ledger/${encodeURIComponent(cnpjHash)}`);
}

export function getEntitlementByRawCnpj(cnpj: string): Promise<EntitlementCompanyDetail> {
  return adminRequest<EntitlementCompanyDetail>(`${root}/by-cnpj`, { "X-Admin-Cnpj": cnpj.trim() });
}

export function createEntitlementGrant(
  companyId: string,
  body: { event_type: GrantEventType; reason: string; expires_at?: string | null },
): Promise<EntitlementMutationResponse> {
  return adminRequest<EntitlementMutationResponse>(
    `${root}/companies/${encodeURIComponent(companyId)}/grants`,
    undefined,
    { method: "POST", body },
  );
}

export function revokeEntitlementGrant(
  eventId: string,
  reason: string,
): Promise<EntitlementMutationResponse> {
  return adminRequest<EntitlementMutationResponse>(
    `${root}/grants/${encodeURIComponent(eventId)}/revoke`,
    undefined,
    { method: "POST", body: { reason } },
  );
}

export function suspendEntitlementCompany(
  companyId: string,
  body: { scope: SuspensionScope; reason: string; public_reason?: string | null },
): Promise<EntitlementMutationResponse> {
  return adminRequest<EntitlementMutationResponse>(
    `${root}/companies/${encodeURIComponent(companyId)}/suspend`,
    undefined,
    { method: "POST", body },
  );
}

export function reactivateEntitlementCompany(
  companyId: string,
  reason: string,
): Promise<EntitlementMutationResponse> {
  return adminRequest<EntitlementMutationResponse>(
    `${root}/companies/${encodeURIComponent(companyId)}/reactivate`,
    undefined,
    { method: "POST", body: { reason } },
  );
}

export function correctEntitlementCompanyCnpj(
  companyId: string,
  body: { new_cnpj: string; reason: string },
): Promise<EntitlementMutationResponse> {
  return adminRequest<EntitlementMutationResponse>(
    `${root}/companies/${encodeURIComponent(companyId)}/correct-cnpj`,
    undefined,
    { method: "POST", body },
  );
}

export function correctEntitlementProjectSnapshot(
  projectId: string,
  reason: string,
): Promise<EntitlementMutationResponse> {
  return adminRequest<EntitlementMutationResponse>(
    `${root}/projects/${encodeURIComponent(projectId)}/correct-snapshot`,
    undefined,
    { method: "POST", body: { reason } },
  );
}

export function suspendEntitlementUser(
  userId: string,
  body: { scope: SuspensionScope; reason: string; public_reason?: string | null },
): Promise<EntitlementMutationResponse> {
  return adminRequest<EntitlementMutationResponse>(
    `${root}/users/${encodeURIComponent(userId)}/suspend`,
    undefined,
    { method: "POST", body },
  );
}

export function reactivateEntitlementUser(
  userId: string,
  reason: string,
): Promise<EntitlementMutationResponse> {
  return adminRequest<EntitlementMutationResponse>(
    `${root}/users/${encodeURIComponent(userId)}/reactivate`,
    undefined,
    { method: "POST", body: { reason } },
  );
}
