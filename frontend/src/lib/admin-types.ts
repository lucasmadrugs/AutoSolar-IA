/** Tipos TypeScript espelhando estritamente os schemas read-only de /api/admin/*. */

export type AdminSortDir = "asc" | "desc";

export interface AdminBreakdownItem {
  label: string;
  count: number;
}

export interface AdminOverviewTotals {
  companies: number;
  active_companies: number;
  users: number;
  active_users: number;
  projects: number;
  companies_without_projects: number;
  stale_projects_7d: number;
  dossier_exports_total: number;
  projects_with_dossier_export: number;
}

export interface AdminOverviewSignups {
  companies_7d: number;
  companies_30d: number;
  users_7d: number;
  users_30d: number;
  projects_7d: number;
  projects_30d: number;
}

export interface AdminOverviewResponse {
  generated_at: string;
  totals: AdminOverviewTotals;
  signups: AdminOverviewSignups;
  projects_by_utility: AdminBreakdownItem[];
  projects_by_status: AdminBreakdownItem[];
  projects_by_stage: AdminBreakdownItem[];
}

export interface AdminCompanyItem {
  id: string;
  nome_empresa: string;
  cnpj_masked: string | null;
  plano: string;
  ativo: boolean;
  created_at: string;
  members_count: number;
  projects_count: number;
  last_activity_at: string | null;
}

export interface AdminCompanyListResponse {
  items: AdminCompanyItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  search_truncated: boolean;
  search_scan_limit: number | null;
}

export interface AdminUserItem {
  id: string;
  nome: string;
  email: string;
  integrador_id: string;
  company_name: string;
  role: string;
  platform_role: string | null;
  ativo: boolean;
  created_at: string;
  last_session_at: string | null;
}

export interface AdminUserListResponse {
  items: AdminUserItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  search_truncated: boolean;
  search_scan_limit: number | null;
}

export interface AdminProjectFilterOptions {
  utilities: string[];
  statuses: string[];
  stages: string[];
}

export interface AdminProjectItem {
  id: string;
  code: string;
  integrador_id: string;
  company_name: string;
  utility_company: string;
  status: string;
  stage: string;
  is_stale_7d: boolean;
  created_at: string;
  updated_at: string;
  dossier_exports_count: number;
  dossier_exported_at: string | null;
}

export interface AdminProjectListResponse {
  items: AdminProjectItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  filters: AdminProjectFilterOptions;
  search_truncated: boolean;
  search_scan_limit: number | null;
}

export type AdminMetadataValue = string | number | boolean | null;

export interface AdminAuditItem {
  id: string;
  timestamp: string;
  actor_user_id: string | null;
  actor_name: string | null;
  acao: string;
  entidade: string;
  entidade_id: string | null;
  resultado: "registrado";
  metadata: Record<string, AdminMetadataValue>;
}

export interface AdminAuditListResponse {
  items: AdminAuditItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  available_actions: string[];
}

export type AdminCompanySortBy =
  | "created_at"
  | "plano"
  | "ativo"
  | "members_count"
  | "projects_count"
  | "last_activity_at";

export type AdminUserSortBy =
  | "created_at"
  | "role"
  | "platform_role"
  | "ativo"
  | "last_session_at";

export type AdminProjectSortBy =
  | "created_at"
  | "updated_at"
  | "code"
  | "utility_company"
  | "status"
  | "stage"
  | "dossier_exported_at";

export type AdminAuditSortBy = "timestamp" | "acao" | "entidade";
