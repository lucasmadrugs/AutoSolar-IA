import type {
  AdminAuditListResponse,
  AdminAuditSortBy,
  AdminCompanyListResponse,
  AdminCompanySortBy,
  AdminOverviewResponse,
  AdminProjectListResponse,
  AdminProjectSortBy,
  AdminSortDir,
  AdminUserListResponse,
  AdminUserSortBy,
} from "./admin-types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

let adminRefreshInFlight: Promise<boolean> | null = null;

export class AdminApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "AdminApiError";
    this.status = status;
  }
}

async function attemptRefresh(): Promise<boolean> {
  if (!adminRefreshInFlight) {
    adminRefreshInFlight = fetch(`${API_BASE}/api/v1/auth/refresh`, {
      method: "POST",
      credentials: "include",
    })
      .then((res) => res.ok)
      .catch(() => false)
      .finally(() => {
        adminRefreshInFlight = null;
      });
  }
  return adminRefreshInFlight;
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    sp.set(key, String(value));
  }
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

function safeErrorMessage(status: number): string {
  if (status === 401) return "Sua sessão expirou. Faça login novamente.";
  if (status === 403) return "Acesso restrito a administradores da plataforma.";
  if (status === 422) return "Os filtros ou a ordenação informados são inválidos.";
  if (status === 429) return "Muitas consultas em sequência. Aguarde alguns segundos e tente novamente.";
  if (status >= 500) return "Erro interno ao consultar o painel administrativo. Tente novamente.";
  return "Não foi possível carregar os dados administrativos.";
}

export function buildSearchHeaders(search?: string): Record<string, string> | undefined {
  const trimmed = search?.trim();
  if (!trimmed) return undefined;
  return { "X-Admin-Search": encodeURIComponent(trimmed) };
}

export async function adminRequest<T>(
  path: string,
  extraHeaders?: Record<string, string>,
  write?: { method: "POST" | "PATCH"; body: unknown },
  allowRetry = true,
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method: write?.method ?? "GET",
      body: write ? JSON.stringify(write.body) : undefined,
      credentials: "include",
      cache: "no-store",
      headers: write
        ? { "Content-Type": "application/json", "X-Requested-With": "XMLHttpRequest", ...extraHeaders }
        : extraHeaders,
    });
  } catch {
    throw new AdminApiError(0, "Falha de comunicação com o servidor. Tente novamente.");
  }

  if (res.status === 401 && allowRetry) {
    const refreshed = await attemptRefresh();
    if (refreshed) return adminRequest<T>(path, extraHeaders, write, false);
  }

  if (!res.ok) {
    let message = safeErrorMessage(res.status);
    try {
      const body = await res.json();
      if (typeof body?.detail === "string" && res.status !== 500 && body.detail.length <= 180) {
        message = body.detail;
      }
    } catch {
      // mantém mensagem sanitizada por status
    }
    throw new AdminApiError(res.status, message);
  }

  return (await res.json()) as T;
}

export function getAdminOverview(): Promise<AdminOverviewResponse> {
  return adminRequest<AdminOverviewResponse>("/api/admin/overview");
}

export interface ListCompaniesParams {
  search?: string;
  page?: number;
  pageSize?: number;
  sortBy?: AdminCompanySortBy;
  sortDir?: AdminSortDir;
}

export function listAdminCompanies(
  params: ListCompaniesParams = {},
): Promise<AdminCompanyListResponse> {
  return adminRequest<AdminCompanyListResponse>(
    `/api/admin/companies${buildQuery({
      page: params.page ?? 1,
      page_size: params.pageSize ?? 20,
      sort_by: params.sortBy ?? "created_at",
      sort_dir: params.sortDir ?? "desc",
    })}`,
    buildSearchHeaders(params.search),
  );
}

export interface ListUsersParams {
  search?: string;
  platformRole?: string;
  page?: number;
  pageSize?: number;
  sortBy?: AdminUserSortBy;
  sortDir?: AdminSortDir;
}

export function listAdminUsers(params: ListUsersParams = {}): Promise<AdminUserListResponse> {
  return adminRequest<AdminUserListResponse>(
    `/api/admin/users${buildQuery({
      platform_role: params.platformRole && params.platformRole !== "all" ? params.platformRole : undefined,
      page: params.page ?? 1,
      page_size: params.pageSize ?? 20,
      sort_by: params.sortBy ?? "created_at",
      sort_dir: params.sortDir ?? "desc",
    })}`,
    buildSearchHeaders(params.search),
  );
}

export interface ListProjectsParams {
  search?: string;
  utility?: string;
  status?: string;
  stage?: string;
  staleOnly?: boolean;
  page?: number;
  pageSize?: number;
  sortBy?: AdminProjectSortBy;
  sortDir?: AdminSortDir;
}

export function listAdminProjects(
  params: ListProjectsParams = {},
): Promise<AdminProjectListResponse> {
  return adminRequest<AdminProjectListResponse>(
    `/api/admin/projects${buildQuery({
      utility: params.utility && params.utility !== "ALL" ? params.utility : undefined,
      status: params.status && params.status !== "ALL" ? params.status : undefined,
      stage: params.stage && params.stage !== "ALL" ? params.stage : undefined,
      stale_only: params.staleOnly ? "true" : undefined,
      page: params.page ?? 1,
      page_size: params.pageSize ?? 20,
      sort_by: params.sortBy ?? "updated_at",
      sort_dir: params.sortDir ?? "desc",
    })}`,
    buildSearchHeaders(params.search),
  );
}

export interface ListAuditParams {
  search?: string;
  action?: string;
  page?: number;
  pageSize?: number;
  sortBy?: AdminAuditSortBy;
  sortDir?: AdminSortDir;
}

export function listAdminAudit(params: ListAuditParams = {}): Promise<AdminAuditListResponse> {
  return adminRequest<AdminAuditListResponse>(
    `/api/admin/audit${buildQuery({
      action: params.action && params.action !== "ALL" ? params.action : undefined,
      page: params.page ?? 1,
      page_size: params.pageSize ?? 20,
      sort_by: params.sortBy ?? "timestamp",
      sort_dir: params.sortDir ?? "desc",
    })}`,
    buildSearchHeaders(params.search),
  );
}
