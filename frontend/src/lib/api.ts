import type {
  ArtConfigInput,
  ArtDraft,
  AssetUploadResponse,
  AuditLogEntry,
  AuthSessionResponse,
  BeneficiaryFromInvoiceCandidate,
  ClienteAnonymizeResponse,
  ConcessionariaDetail,
  ConcessionariaNormasSummary,
  ConcessionariasListResponse,
  CoordenadasSirgasPayload,
  ContractKind,
  CrmUpdate,
  DashboardSummary,
  DiagramLibraryResponse,
  DiagramEdits,
  EditorManifest,
  DocumentDownloadUrlResponse,
  EquipmentCategory,
  EquipmentDocument,
  EquipmentLibraryQuery,
  EquipmentSyncResponse,
  ExigenciasCatalogResponse,
  FreeProjectConfirmationDetail,
  GuiaExigenciasConcessionaria,
  GuidedFlowResponse,
  GuidedFlowStateUpdate,
  GuidedUploadKind,
  HomologationConfigInput,
  HomologationDocumentKey,
  HomologationDossier,
  InvoiceExtractionResponse,
  InvoiceMergeApplyRequest,
  InvoiceMergeApplyResponse,
  InvoiceMergePreviewResponse,
  LegalConfirmation,
  LoginInput,
  NormaCategoria,
  NormaDocumento,
  NormaEscopo,
  NormasConcessionariasListResponse,
  NormasDocumentosListResponse,
  NormaStatusVerificacao,
  Project,
  ProjectListItem,
  ProjectReviewTimeline,
  ProjectCreateInput,
  ProjectEntitlementStatus,
  KitSite,
  ProjectCrm,
  ProjectDeliveryChecklist,
  ProjectDeliveryChecklistUpdate,
  ProjectUpdateInput,
  ProposalAnalysis,
  ProposalBrandingConfig,
  ProposalConfigInput,
  QuickSizingRequest,
  QuickSizingResponse,
  RegisterIntegradorInput,
  RegrasProjetoUpdatePayload,
  SheetFormat,
  SupplierInfo,
  TechnicalProfile,
  TechnicalProfileInput,
  UnifilarMode,
  UnifilarPreview,
  UnifilarRequest,
  UploadedFileRef,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

let refreshInFlight: Promise<boolean> | null = null;

async function attemptTokenRefresh(): Promise<boolean> {
  if (!refreshInFlight) {
    refreshInFlight = fetch(`${API_BASE}/api/v1/auth/refresh`, {
      method: "POST",
      credentials: "include",
    })
      .then((r) => r.ok)
      .catch(() => false)
      .finally(() => {
        refreshInFlight = null;
      });
  }
  return refreshInFlight;
}

/**
 * Wrapper seguro que sempre envia cookies HttpOnly (`credentials: "include"`)
 * e tenta renovar automaticamente o JWT em caso de 401 expirado.
 */
async function apiFetch(path: string, init: RequestInit = {}, allowRetry = true): Promise<Response> {
  const url = path.startsWith("http") ? path : `${API_BASE}${path}`;
  const res = await fetch(url, {
    ...init,
    credentials: "include",
  });

  if (
    res.status === 401 &&
    allowRetry &&
    !path.includes("/auth/login") &&
    !path.includes("/auth/register") &&
    !path.includes("/auth/refresh")
  ) {
    const refreshed = await attemptTokenRefresh();
    if (refreshed) {
      return apiFetch(path, init, false);
    }
  }
  return res;
}

export interface ProjectWriteOptions {
  versaoBase?: number;
  mutationId?: string;
  draftMode?: boolean;
  draftEtapa?: import("./types").EtapaFluxoId;
  draftSubetapa?: string | null;
}

export class ApiResponseError extends Error {
  public readonly code?: string;
  public readonly detailObj?: Record<string, unknown>;
  public readonly conflict?: import("./projectAutosave").VersionConflictDetail;

  constructor(
    public readonly status: number,
    message: string,
    detailObj?: Record<string, unknown>,
  ) {
    super(message);
    this.detailObj = detailObj;
    if (detailObj && typeof detailObj.code === "string") {
      this.code = detailObj.code;
    }
    if (status === 409 && detailObj?.code === "VERSION_CONFLICT") {
      this.conflict = detailObj as unknown as import("./projectAutosave").VersionConflictDetail;
    }
  }
}

export const ENTITLEMENT_ERROR_CODES = new Set([
  "FREE_PROJECT_CONFIRMATION_REQUIRED",
  "FREE_PROJECT_CONFIRMATION_CANCELLED",
  "FREE_QUOTA_EXHAUSTED",
  "IDENTITY_DRIFT_BLOCKED",
  "IDENTITY_INCOMPLETE",
  "ACCOUNT_SUSPENDED",
  "CNPJ_REQUIRED",
  "CNPJ_DIVERGENT",
  "CNPJ_INVALID",
  "CNPJ_LOCKED",
  "GRANT_ALREADY_CONSUMED",
  "DXF_REQUIRES_GRANT",
]);

export class ExtractionEntitlementError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly detail?: Record<string, unknown>;

  constructor(
    status: number,
    code: string,
    message: string,
    detail?: Record<string, unknown>,
  ) {
    super(message);
    this.name = "ExtractionEntitlementError";
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

type FreeProjectConfirmer = (detail: FreeProjectConfirmationDetail) => Promise<boolean>;
let freeProjectConfirmer: FreeProjectConfirmer | null = null;

export function registerFreeProjectConfirmer(cb: FreeProjectConfirmer): () => void {
  freeProjectConfirmer = cb;
  return () => {
    if (freeProjectConfirmer === cb) {
      freeProjectConfirmer = null;
    }
  };
}

function notifyEntitlementUpdated(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("autosolar:entitlement-updated"));
  }
}

export async function parseExtractionErrorResponse(
  res: Response,
  fallbackMessage: string,
): Promise<{ message: string; code?: string; detailObj?: Record<string, unknown> }> {
  let message = fallbackMessage;
  let code: string | undefined;
  let detailObj: Record<string, unknown> | undefined;
  try {
    const data = await res.json();
    const detail = data?.detail;
    if (typeof detail === "string") {
      message = detail;
    } else if (Array.isArray(detail)) {
      message = detail
        .map((item) => (typeof item === "string" ? item : JSON.stringify(item)))
        .join(" · ");
    } else if (detail && typeof detail === "object") {
      detailObj = detail as Record<string, unknown>;
      if (typeof detailObj.message === "string") message = detailObj.message;
      if (typeof detailObj.code === "string") code = detailObj.code;
    }
  } catch {
    // mantém mensagem fallback
  }
  return { message, code, detailObj };
}

async function fetchExtractionWithEntitlement(
  path: string,
  init: RequestInit,
  fallbackError: string,
  confirmFreeProject?: boolean,
): Promise<Response> {
  const buildHeaders = (confirmed: boolean): Record<string, string> => {
    const base: Record<string, string> = {};
    if (init.headers) {
      if (init.headers instanceof Headers) {
        init.headers.forEach((value, key) => {
          base[key] = value;
        });
      } else if (Array.isArray(init.headers)) {
        for (const [key, value] of init.headers) {
          base[key] = value;
        }
      } else {
        Object.assign(base, init.headers);
      }
    }
    if (confirmed) {
      base["X-Confirm-Free-Project"] = "1";
    }
    return base;
  };

  let confirmed = Boolean(confirmFreeProject);
  let res = await apiFetch(path, { ...init, headers: buildHeaders(confirmed) });

  if (!res.ok && res.status === 409 && !confirmed) {
    const parsed = await parseExtractionErrorResponse(res, fallbackError);
    if (parsed.code === "FREE_PROJECT_CONFIRMATION_REQUIRED") {
      if (freeProjectConfirmer) {
        const accepted = await freeProjectConfirmer({
          code: "FREE_PROJECT_CONFIRMATION_REQUIRED",
          message: parsed.message,
          project_id:
            typeof parsed.detailObj?.project_id === "string"
              ? parsed.detailObj.project_id
              : undefined,
          designated_project_id:
            typeof parsed.detailObj?.designated_project_id === "string"
              ? parsed.detailObj.designated_project_id
              : null,
          is_extra_free_project: Boolean(parsed.detailObj?.is_extra_free_project),
        });
        if (!accepted) {
          throw new ExtractionEntitlementError(
            409,
            "FREE_PROJECT_CONFIRMATION_CANCELLED",
            "Download cancelado. O direito do projeto grátis não foi consumido.",
          );
        }
        confirmed = true;
        res = await apiFetch(path, { ...init, headers: buildHeaders(true) });
      } else {
        throw new ExtractionEntitlementError(
          409,
          "FREE_PROJECT_CONFIRMATION_REQUIRED",
          parsed.message,
          parsed.detailObj,
        );
      }
    } else if (parsed.code && ENTITLEMENT_ERROR_CODES.has(parsed.code)) {
      throw new ExtractionEntitlementError(res.status, parsed.code, parsed.message, parsed.detailObj);
    } else {
      throw new Error(parsed.message);
    }
  }

  if (!res.ok) {
    const parsed = await parseExtractionErrorResponse(res, fallbackError);
    if (parsed.code && ENTITLEMENT_ERROR_CODES.has(parsed.code)) {
      throw new ExtractionEntitlementError(res.status, parsed.code, parsed.message, parsed.detailObj);
    }
    throw new Error(parsed.message);
  }

  notifyEntitlementUpdated();
  return res;
}

export async function getProjectEntitlement(projectId: string): Promise<ProjectEntitlementStatus> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/entitlement`, {
    cache: "no-store",
  });
  return handleResponse<ProjectEntitlementStatus>(res);
}

export async function designateFreeProject(
  projectId: string,
): Promise<{ status: string; designated_project_id: string; entitlement: ProjectEntitlementStatus }> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/entitlement/designate`, {
    method: "POST",
  });
  const data = await handleResponse<{
    status: string;
    designated_project_id: string;
    entitlement: ProjectEntitlementStatus;
  }>(res);
  notifyEntitlementUpdated();
  return data;
}

function buildProjectWriteHeaders(
  opts?: ProjectWriteOptions,
  extra: Record<string, string> = {},
): Record<string, string> {
  const headers: Record<string, string> = { ...extra };
  if (opts?.versaoBase !== undefined && Number.isInteger(opts.versaoBase) && opts.versaoBase >= 1) {
    headers["X-Project-Version"] = String(opts.versaoBase);
  }
  if (opts?.mutationId) {
    headers["X-Mutation-Id"] = opts.mutationId;
  }
  if (opts?.draftMode) {
    headers["X-Autosave-Draft"] = "1";
  }
  if (opts?.draftEtapa) {
    headers["X-Draft-Etapa"] = opts.draftEtapa;
  }
  if (opts?.draftSubetapa) {
    headers["X-Draft-Subetapa"] = opts.draftSubetapa;
  }
  return headers;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Erro HTTP ${res.status}`;
    let detailObj: Record<string, unknown> | undefined;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (data?.detail && typeof data.detail === "object" && !Array.isArray(data.detail)) {
        detailObj = data.detail as Record<string, unknown>;
        if (typeof detailObj.message === "string") {
          detail = detailObj.message;
        }
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        detail = data.detail[0].msg;
      }
    } catch {
      // ignora erro ao ler JSON
    }
    const error = new ApiResponseError(res.status, detail, detailObj);
    // Causa sanitizada do anexo ART (ex.: art_pdf_pages) — só o código
    // allowlistado do backend, nunca detalhe interno.
    const artError = res.headers.get("X-Art-Error");
    if (!error.code && artError && /^art_pdf_[a-z_]+$/.test(artError)) {
      (error as { code?: string }).code = artError;
    }
    throw error;
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

function triggerBrowserDownload(blob: Blob, filename: string): { filename: string; size: number } {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
  return { filename, size: blob.size };
}

export function resolveAssetUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${API_BASE}${path}`;
}

// ==================== AUTENTICAÇÃO MULTI-TENANT ====================

export async function getAuthSession(): Promise<AuthSessionResponse> {
  const res = await apiFetch("/api/v1/auth/me", { cache: "no-store" });
  return handleResponse<AuthSessionResponse>(res);
}

function declaration(confirmed: boolean, version: string) {
  if (!confirmed) throw new Error("Confirme a declaração para continuar.");
  return { "X-Declaracao": version };
}

export async function marketingPreference(enabled?: boolean): Promise<boolean> {
  const res = await apiFetch("/api/v1/auth/marketing", enabled === undefined
    ? { cache: "no-store" }
    : {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ marketing_email: enabled }),
      });
  return (await handleResponse<{ marketing_email: boolean }>(res)).marketing_email;
}

export async function confirmLegalDocuments(usuario_id: string, acceptances: LegalConfirmation[]) {
  const res = await apiFetch("/api/v1/auth/legal-acceptances", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Declaracao": "documentos-versionados" },
    body: JSON.stringify({ usuario_id, acceptances }),
  });
  return handleResponse<{ accepted: boolean }>(res);
}

export async function registerIntegrador(
  payload: RegisterIntegradorInput,
): Promise<AuthSessionResponse> {
  const res = await apiFetch(
    "/api/v1/auth/register",
    {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Declaracao": "documentos-versionados" },
      body: JSON.stringify(payload),
    },
    false,
  );
  return handleResponse<AuthSessionResponse>(res);
}

export async function loginIntegrador(payload: LoginInput): Promise<AuthSessionResponse> {
  const res = await apiFetch(
    "/api/v1/auth/login",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    false,
  );
  return handleResponse<AuthSessionResponse>(res);
}

export async function logoutIntegrador(): Promise<void> {
  if (typeof window !== "undefined") {
    try {
      window.localStorage.removeItem("autosolar:tab-sync");
    } catch {
      // ignora restrições de armazenamento
    }
  }
  await apiFetch("/api/v1/auth/logout", { method: "POST" }, false);
}

// ==================== DOCUMENTOS ASSINADOS & CONFORMIDADE LGPD ====================

export async function getDocumentSignedDownloadUrl(
  documentId: string,
): Promise<DocumentDownloadUrlResponse> {
  const res = await apiFetch(`/api/documentos/${documentId}/download-url`, {
    cache: "no-store",
  });
  return handleResponse<DocumentDownloadUrlResponse>(res);
}

export async function anonymizeClienteLgpd(clienteId: string): Promise<ClienteAnonymizeResponse> {
  const res = await apiFetch(`/api/clientes/${clienteId}/anonimizar`, {
    method: "POST",
  });
  return handleResponse<ClienteAnonymizeResponse>(res);
}

export async function listAuditLogs(params?: {
  entidadeId?: string;
  limit?: number;
}): Promise<AuditLogEntry[]> {
  const query = new URLSearchParams();
  if (params?.entidadeId) query.set("entidade_id", params.entidadeId);
  if (params?.limit) query.set("limit", String(params.limit));
  const qs = query.toString();
  const res = await apiFetch(`/api/audit-logs${qs ? `?${qs}` : ""}`, { cache: "no-store" });
  return handleResponse<AuditLogEntry[]>(res);
}

// ==================== PERFIL TÉCNICO ====================

export async function getTechnicalProfile(): Promise<TechnicalProfile> {
  const res = await apiFetch("/api/v1/profile", { cache: "no-store" });
  return handleResponse<TechnicalProfile>(res);
}

export async function saveTechnicalProfile(
  payload: TechnicalProfileInput,
): Promise<TechnicalProfile> {
  const res = await apiFetch("/api/v1/profile", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<TechnicalProfile>(res);
}

export async function saveProposalBrandingDefault(
  payload: ProposalBrandingConfig,
): Promise<TechnicalProfile> {
  const res = await apiFetch("/api/v1/profile/proposal-branding", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<TechnicalProfile>(res);
}

export async function uploadProfileAsset(
  assetType: "logo" | "signature",
  file: File,
): Promise<AssetUploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch(`/api/v1/profile/upload/${assetType}`, {
    method: "POST",
    body: form,
  });
  return handleResponse<AssetUploadResponse>(res);
}

// ==================== EXTRAÇÃO & DIMENSIONAMENTO ====================

export async function extractInvoice(
  confirmed: boolean,
  file: File,
  modulePowerWp = 555,
): Promise<InvoiceExtractionResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("module_power_wp", String(modulePowerWp));
  const res = await apiFetch("/api/v1/extraction/invoice", {
    method: "POST",
    headers: declaration(confirmed, "dados-cliente-v1+leitura-automatica-v1"),
    body: form,
  });
  return handleResponse<InvoiceExtractionResponse>(res);
}

export async function uploadComplementaryAttachment(confirmed: boolean, file: File): Promise<UploadedFileRef> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch("/api/v1/extraction/attachment", {
    method: "POST",
    headers: declaration(confirmed, "dados-cliente-v1"),
    body: form,
  });
  return handleResponse<UploadedFileRef>(res);
}

export async function fetchSampleInvoiceFile(
  profile: "cpfl_residencial" | "cemig_comercial" | "energisa_ess_bifasico",
): Promise<File> {
  const res = await apiFetch(`/api/v1/extraction/sample-invoice?profile=${profile}`);
  if (!res.ok) {
    throw new Error("Não foi possível gerar a fatura PDF de exemplo.");
  }
  const blob = await res.blob();
  const filename =
    profile === "cemig_comercial"
      ? "fatura_cemig_comercial_exemplo.pdf"
      : profile === "energisa_ess_bifasico"
        ? "fatura_energisa_ess_exemplo.pdf"
        : "fatura_cpfl_exemplo.pdf";
  return new File([blob], filename, { type: "application/pdf" });
}

export async function previewInvoiceMerge(
  projectId: string,
  confirmed: boolean,
  file: File,
): Promise<InvoiceMergePreviewResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch(`/api/v1/projects/${projectId}/invoice/preview-merge`, {
    method: "POST",
    headers: declaration(confirmed, "dados-cliente-v1+leitura-automatica-v1"),
    body: form,
  });
  return handleResponse<InvoiceMergePreviewResponse>(res);
}

export async function applyInvoiceMerge(
  projectId: string,
  payload: InvoiceMergeApplyRequest,
  opts?: ProjectWriteOptions,
): Promise<InvoiceMergeApplyResponse> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/invoice/apply-merge`, {
    method: "POST",
    headers: buildProjectWriteHeaders(opts, { "Content-Type": "application/json" }),
    body: JSON.stringify(
      opts?.versaoBase !== undefined ? { ...payload, versao_base: opts.versaoBase } : payload,
    ),
  });
  return handleResponse<InvoiceMergeApplyResponse>(res);
}

export async function extractBeneficiaryFromInvoice(
  projectId: string,
  confirmed: boolean,
  file: File,
): Promise<BeneficiaryFromInvoiceCandidate> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch(`/api/v1/projects/${projectId}/beneficiaries/from-invoice`, {
    method: "POST",
    headers: declaration(confirmed, "dados-cliente-v1+leitura-automatica-v1"),
    body: form,
  });
  return handleResponse<BeneficiaryFromInvoiceCandidate>(res);
}

export async function getSolarHistory(projectId: string) {
  const res = await apiFetch("/api/v1/sizing/irradiation", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ project_id: projectId }),
  });
  return handleResponse<import("./types").SolarHistoryData>(res);
}

export async function calculateQuickSizing(
  payload: QuickSizingRequest,
): Promise<QuickSizingResponse> {
  const res = await apiFetch("/api/v1/sizing/quick", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<QuickSizingResponse>(res);
}

// ==================== PROJETOS & DASHBOARD ====================

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const res = await apiFetch("/api/v1/projects/dashboard/summary", { cache: "no-store" });
  return handleResponse<DashboardSummary>(res);
}

export async function listProjects(params?: {
  search?: string;
  utility?: string;
  etapa?: string;
}): Promise<ProjectListItem[]> {
  const query = new URLSearchParams();
  if (params?.search) query.set("search", params.search);
  if (params?.utility && params.utility !== "ALL") query.set("utility", params.utility);
  if (params?.etapa) query.set("etapa", params.etapa);
  const qs = query.toString();
  const res = await apiFetch(`/api/v1/projects${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  return handleResponse<ProjectListItem[]>(res);
}

export async function getProjectCrm(projectId: string): Promise<ProjectCrm> {
  const res = await apiFetch(`/api/projetos/${projectId}/crm`, { cache: "no-store" });
  return handleResponse<ProjectCrm>(res);
}

export async function saveProjectCrm(
  projectId: string,
  payload: CrmUpdate,
  opts?: ProjectWriteOptions,
): Promise<ProjectCrm> {
  const res = await apiFetch(`/api/projetos/${projectId}/crm`, {
    method: "PUT",
    headers: buildProjectWriteHeaders(opts, { "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleResponse<ProjectCrm>(res);
}

export async function getProject(projectId: string): Promise<Project> {
  const res = await apiFetch(`/api/v1/projects/${projectId}`, { cache: "no-store" });
  return handleResponse<Project>(res);
}

export async function createProject(confirmed: boolean, payload: ProjectCreateInput): Promise<Project> {
  const res = await apiFetch("/api/v1/projects", {
    method: "POST",
    headers: { ...declaration(confirmed, "dados-cliente-v1"), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<Project>(res);
}

export async function duplicateProject(
  projectId: string,
  options?: { mode: "project" | "client"; client_name: string; average_consumption_kwh?: number; confirmed: boolean },
): Promise<Project> {
  const { confirmed, ...payload } = options ?? {};
  const res = await apiFetch(`/api/v1/projects/${projectId}/duplicate`, {
    method: "POST",
    headers: options ? { ...declaration(Boolean(confirmed), "dados-cliente-v1"), "Content-Type": "application/json" } : undefined,
    body: options ? JSON.stringify(payload) : undefined,
  });
  return handleResponse<Project>(res);
}

export async function deleteProject(projectId: string): Promise<void> {
  const res = await apiFetch(`/api/v1/projects/${projectId}`, {
    method: "DELETE",
  });
  return handleResponse<void>(res);
}

// ==================== PROPOSTA COMERCIAL ====================

export async function getProjectProposal(projectId: string): Promise<ProposalAnalysis> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/proposal`, {
    cache: "no-store",
  });
  return handleResponse<ProposalAnalysis>(res);
}

export async function previewProjectProposal(
  projectId: string,
  payload: ProposalConfigInput,
): Promise<ProposalAnalysis> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/proposal/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<ProposalAnalysis>(res);
}

export async function saveProjectProposalConfig(
  projectId: string,
  payload: ProposalConfigInput,
  opts?: ProjectWriteOptions,
): Promise<ProposalAnalysis> {
  const body = opts?.draftMode ? { ...payload, draft_mode: true } : payload;
  const res = await apiFetch(`/api/v1/projects/${projectId}/proposal/config`, {
    method: "PUT",
    headers: buildProjectWriteHeaders(opts, { "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  return handleResponse<ProposalAnalysis>(res);
}

export async function generateContractPdf(
  projectId: string, kind: ContractKind, projectVersion: number, removeWarning: boolean,
): Promise<Blob> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/proposal/${kind}/pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ project_versao: projectVersion, remove_warning: removeWarning }),
  });
  if (!res.ok) {
    const parsed = await parseExtractionErrorResponse(res, "Erro ao gerar a minuta");
    throw new ApiResponseError(res.status, parsed.message, parsed.detailObj);
  }
  if (res.headers.get("content-type")?.split(";")[0] !== "application/pdf") {
    throw new Error("Resposta de PDF inválida.");
  }
  return res.blob();
}

export async function downloadProjectProposalPdf(
  projectId: string,
  projectCode: string,
  payload?: ProposalConfigInput,
): Promise<{ filename: string; size: number }> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/proposal/pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: payload ? JSON.stringify(payload) : "{}",
  });
  if (!res.ok) {
    const parsed = await parseExtractionErrorResponse(res, "Erro ao gerar PDF");
    throw new ApiResponseError(res.status, parsed.message, parsed.detailObj);
  }
  const blob = await res.blob();
  const filename =
    res.headers.get("X-Proposal-Filename") || `Proposta_Comercial_${projectCode}.pdf`;
  return triggerBrowserDownload(blob, filename);
}

// ==================== ART / TRT ====================

export async function getProjectArtDraft(projectId: string): Promise<ArtDraft> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/art`, {
    cache: "no-store",
  });
  return handleResponse<ArtDraft>(res);
}

export async function previewProjectArtDraft(
  projectId: string,
  payload: ArtConfigInput,
): Promise<ArtDraft> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/art/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<ArtDraft>(res);
}

export async function saveProjectArtConfig(
  projectId: string,
  payload: ArtConfigInput,
  opts?: ProjectWriteOptions,
): Promise<ArtDraft> {
  const body = opts?.draftMode ? { ...payload, draft_mode: true } : payload;
  const res = await apiFetch(`/api/v1/projects/${projectId}/art/config`, {
    method: "PUT",
    headers: buildProjectWriteHeaders(opts, { "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  return handleResponse<ArtDraft>(res);
}

// ==================== DIAGRAMA UNIFILAR CAD ====================

export async function getDiagramEditor(projectId: string, options: UnifilarRequest, signal: AbortSignal) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(options)) {
    if (value != null) query.set(key, String(value));
  }
  const res = await apiFetch(`/api/projetos/${projectId}/diagrama/editor?${query}`, { signal, cache: "no-store" });
  return handleResponse<EditorManifest>(res);
}

export async function getDiagramRevision(model: EditorManifest, revision: number) {
  const query = new URLSearchParams({ variante: model.variante });
  const res = await apiFetch(`/api/projetos/${model.projeto_id}/diagrama/editor/revisoes/${revision}?${query}`, {
    cache: "no-store",
  });
  return handleResponse<DiagramEdits>(res);
}

export async function renderDiagramEdit(
  model: EditorManifest,
  options: UnifilarRequest,
  edits: DiagramEdits,
  save: boolean,
  signal?: AbortSignal,
  opts?: ProjectWriteOptions,
) {
  const path = `/api/projetos/${model.projeto_id}/diagrama/editor`;
  const effectiveOpts = save ? { ...opts, versaoBase: opts?.versaoBase ?? model.project_versao } : undefined;
  const res = await apiFetch(save ? path : path + "/preview", {
    method: save ? "PUT" : "POST",
    headers: save
      ? buildProjectWriteHeaders(effectiveOpts, { "Content-Type": "application/json" })
      : { "Content-Type": "application/json" },
    body: JSON.stringify({
      ...options, schema_version: model.schema_version, revisao: model.revisao,
      variante: model.variante, overrides_ativos: edits,
    }),
    signal,
  });
  return handleResponse<EditorManifest>(res);
}

export async function previewUnifilarCad(
  projectId: string,
  payload: UnifilarRequest,
): Promise<UnifilarPreview> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/cad/unifilar/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<UnifilarPreview>(res);
}

export async function downloadUnifilarPdf(
  projectId: string,
  projectCode: string,
  payload: UnifilarRequest,
  confirmFreeProject?: boolean,
): Promise<{ filename: string; size: number }> {
  const res = await fetchExtractionWithEntitlement(
    `/api/v1/projects/${projectId}/cad/unifilar/pdf`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    "Erro ao gerar diagrama em PDF",
    confirmFreeProject,
  );
  const blob = await res.blob();
  const filename = res.headers.get("X-Cad-Filename") || `Unifilar_${projectCode}.pdf`;
  return triggerBrowserDownload(blob, filename);
}

export async function downloadUnifilarDxf(
  projectId: string,
  projectCode: string,
  payload: UnifilarRequest,
  confirmFreeProject?: boolean,
): Promise<{ filename: string; size: number }> {
  const res = await fetchExtractionWithEntitlement(
    `/api/v1/projects/${projectId}/cad/unifilar/dxf`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    "Erro ao gerar arquivo .DXF",
    confirmFreeProject,
  );
  const blob = await res.blob();
  const filename = res.headers.get("X-Cad-Filename") || `Unifilar_${projectCode}.dxf`;
  return triggerBrowserDownload(blob, filename);
}

export async function downloadUnifilarSvg(
  projectId: string,
  projectCode: string,
  payload: UnifilarRequest,
  confirmFreeProject?: boolean,
): Promise<{ filename: string; size: number }> {
  const res = await fetchExtractionWithEntitlement(
    `/api/v1/projects/${projectId}/cad/unifilar/svg`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    "Erro ao gerar arquivo SVG",
    confirmFreeProject,
  );
  const blob = await res.blob();
  const filename = res.headers.get("X-Cad-Filename") || `Unifilar_${projectCode}.svg`;
  return triggerBrowserDownload(blob, filename);
}

// ==================== BIBLIOTECA INMETRO & HOMOLOGAÇÃO ====================

export async function listEquipmentLibrary(
  categoryOrParams?: EquipmentCategory | EquipmentLibraryQuery,
): Promise<EquipmentDocument[]> {
  const query = new URLSearchParams();
  if (typeof categoryOrParams === "string") {
    query.set("category", categoryOrParams);
  } else if (categoryOrParams) {
    if (categoryOrParams.category) query.set("category", categoryOrParams.category);
    if (categoryOrParams.search?.trim()) query.set("search", categoryOrParams.search.trim());
    if (categoryOrParams.brand && categoryOrParams.brand !== "ALL")
      query.set("brand", categoryOrParams.brand);
    if (categoryOrParams.supplier && categoryOrParams.supplier !== "ALL")
      query.set("supplier", categoryOrParams.supplier);
    if (categoryOrParams.inverter_type && categoryOrParams.inverter_type !== "ALL")
      query.set("inverter_type", categoryOrParams.inverter_type);
    if (categoryOrParams.popular_only) query.set("popular_only", "true");
  }
  const qs = query.toString();
  const res = await apiFetch(`/api/v1/equipment-library${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  return handleResponse<EquipmentDocument[]>(res);
}

export async function listMajorSuppliers(): Promise<SupplierInfo[]> {
  const res = await apiFetch("/api/v1/equipment-library/suppliers", { cache: "no-store" });
  return handleResponse<SupplierInfo[]>(res);
}

export async function syncEquipmentSuppliers(): Promise<EquipmentSyncResponse> {
  const res = await apiFetch("/api/v1/equipment-library/sync-suppliers", {
    method: "POST",
  });
  return handleResponse<EquipmentSyncResponse>(res);
}

export async function createEquipmentDocument(params: {
  category: EquipmentCategory;
  brand: string;
  model_name: string;
  power_label: string;
  inmetro_registry: string;
  datasheet_file?: File | null;
  inmetro_file?: File | null;
  specs_json?: Record<string, unknown> | null;
  suppliers?: string[] | null;
}): Promise<EquipmentDocument> {
  const form = new FormData();
  form.append("category", params.category);
  form.append("brand", params.brand);
  form.append("model_name", params.model_name);
  form.append("power_label", params.power_label);
  form.append("inmetro_registry", params.inmetro_registry);
  if (params.specs_json) {
    form.append("specs_json", JSON.stringify(params.specs_json));
  }
  if (params.suppliers && params.suppliers.length > 0) {
    form.append("suppliers_json", JSON.stringify(params.suppliers));
  }
  if (params.datasheet_file) form.append("datasheet_file", params.datasheet_file);
  if (params.inmetro_file) form.append("inmetro_file", params.inmetro_file);

  const res = await apiFetch("/api/v1/equipment-library", {
    method: "POST",
    body: form,
  });
  return handleResponse<EquipmentDocument>(res);
}

export async function deleteEquipmentDocument(docId: string): Promise<void> {
  const res = await apiFetch(`/api/v1/equipment-library/${docId}`, {
    method: "DELETE",
  });
  return handleResponse<void>(res);
}

export async function getProjectHomologation(projectId: string): Promise<HomologationDossier> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/homologation`, {
    cache: "no-store",
  });
  return handleResponse<HomologationDossier>(res);
}

export async function previewProjectHomologation(
  projectId: string,
  payload: HomologationConfigInput,
): Promise<HomologationDossier> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/homologation/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<HomologationDossier>(res);
}

export async function saveProjectHomologationConfig(
  projectId: string,
  payload: Partial<HomologationConfigInput>,
  opts?: ProjectWriteOptions,
): Promise<HomologationDossier> {
  const body = opts?.draftMode ? { ...payload, draft_mode: true } : payload;
  const res = await apiFetch(`/api/v1/projects/${projectId}/homologation/config`, {
    method: "PUT",
    headers: buildProjectWriteHeaders(opts, { "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  return handleResponse<HomologationDossier>(res);
}

export async function uploadHomologationPhoto(
  projectId: string,
  photoType: "entrance_photo" | "breaker_photo",
  file: File,
  opts?: ProjectWriteOptions,
): Promise<{ photo_type: string; file_url: string; original_filename: string; project_versao?: string }> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch(`/api/v1/projects/${projectId}/homologation/photo/${photoType}`, {
    method: "POST",
    headers: buildProjectWriteHeaders(opts),
    body: form,
  });
  return handleResponse<{ photo_type: string; file_url: string; original_filename: string; project_versao?: string }>(res);
}

export async function downloadHomologationDocument(
  projectId: string,
  projectCode: string,
  docKey: HomologationDocumentKey,
  payload?: HomologationConfigInput,
  confirmFreeProject?: boolean,
): Promise<{ filename: string; size: number }> {
  const res = await fetchExtractionWithEntitlement(
    `/api/v1/projects/${projectId}/homologation/document/${docKey}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: payload ? JSON.stringify(payload) : "{}",
    },
    "Erro ao gerar documento",
    confirmFreeProject,
  );
  const blob = await res.blob();
  const extension =
    docKey === "official_sheet"
      ? "xlsm"
      : docKey === "cpfl_anexo_e" || docKey === "cpfl_anexo_g2"
        ? "docx"
        : docKey === "cpfl_anexo_f" || docKey === "cpfl_anexo_g1"
          ? "xlsx"
          : docKey.endsWith("_dxf")
            ? "dxf"
            : "pdf";
  const fallback = `${docKey}_${projectCode}.${extension}`;
  const filename = decodeURIComponent(res.headers.get("X-Homologation-Filename") || fallback);
  return triggerBrowserDownload(blob, filename);
}

export async function downloadHomologationZip(
  confirmed: boolean,
  projectId: string,
  projectCode: string,
  payload?: HomologationConfigInput,
  exportMode: "estudo" | "pronto" = "estudo",
  confirmFreeProject?: boolean,
): Promise<{ filename: string; size: number }> {
  const res = await fetchExtractionWithEntitlement(
    `/api/v1/projects/${projectId}/homologation/dossier/zip?export_mode=${exportMode}`,
    {
      method: "POST",
      headers: { ...declaration(confirmed, "revisao-tecnica-v1"), "Content-Type": "application/json" },
      body: payload ? JSON.stringify(payload) : "{}",
    },
    "Erro ao empacotar Dossiê .ZIP",
    confirmFreeProject,
  );
  const blob = await res.blob();
  const filename =
    res.headers.get("X-Homologation-Filename") || `Dossie_Homologacao_${projectCode}.zip`;
  return triggerBrowserDownload(blob, filename);
}

export async function downloadHomologationUnifiedPdf(
  confirmed: boolean,
  projectId: string,
  projectCode: string,
  payload?: HomologationConfigInput,
  exportMode: "estudo" | "pronto" = "estudo",
  confirmFreeProject?: boolean,
): Promise<{ filename: string; size: number }> {
  const res = await fetchExtractionWithEntitlement(
    `/api/v1/projects/${projectId}/homologation/dossier/unified-pdf?export_mode=${exportMode}`,
    {
      method: "POST",
      headers: { ...declaration(confirmed, "revisao-tecnica-v1"), "Content-Type": "application/json" },
      body: payload ? JSON.stringify(payload) : "{}",
    },
    "Erro ao gerar Dossiê Unificado PDF",
    confirmFreeProject,
  );
  const blob = await res.blob();
  const filename =
    res.headers.get("X-Homologation-Filename") || `Dossie_Unificado_${projectCode}.pdf`;
  return triggerBrowserDownload(blob, filename);
}

// ==================== CONCESSIONÁRIAS BRASIL, BIBLIOTECA DE DIAGRAMAS & CHECKLIST LATERAL ====================

export async function listConcessionarias(params?: {
  q?: string;
  uf?: string;
  group?: string;
}): Promise<ConcessionariasListResponse> {
  const query = new URLSearchParams();
  if (params?.q?.trim()) query.set("q", params.q.trim());
  if (params?.uf && params.uf !== "ALL") query.set("uf", params.uf);
  if (params?.group && params.group !== "ALL") query.set("group", params.group);

  const res = await apiFetch(`/api/v1/concessionarias${query.size ? `?${query}` : ""}`, {
    cache: "no-store",
  });
  return handleResponse<ConcessionariasListResponse>(res);
}

export async function getConcessionariaDetail(utilityKey: string): Promise<ConcessionariaDetail> {
  const res = await apiFetch(`/api/v1/concessionarias/${encodeURIComponent(utilityKey)}`, {
    cache: "no-store",
  });
  return handleResponse<ConcessionariaDetail>(res);
}

export async function getUtilityRequirementsCatalog(): Promise<ExigenciasCatalogResponse> {
  const res = await apiFetch("/api/v1/concessionarias/exigencias/catalog", {
    cache: "no-store",
  });
  return handleResponse<ExigenciasCatalogResponse>(res);
}

export async function getUtilityRequirementsGuide(
  utilityKey: string,
): Promise<GuiaExigenciasConcessionaria> {
  const query = new URLSearchParams({ utility: utilityKey });
  const res = await apiFetch(`/api/v1/concessionarias/exigencias?${query.toString()}`, {
    cache: "no-store",
  });
  return handleResponse<GuiaExigenciasConcessionaria>(res);
}

export async function getDiagramModelsLibrary(params?: {
  utility?: string;
  diagramType?: UnifilarMode | "ALL";
  q?: string;
}): Promise<DiagramLibraryResponse> {
  const query = new URLSearchParams();
  if (params?.utility && params.utility !== "ALL") query.set("utility", params.utility);
  if (params?.diagramType && params.diagramType !== "ALL") query.set("diagram_type", params.diagramType);
  if (params?.q?.trim()) query.set("q", params.q.trim());
  const qs = query.toString();
  const res = await apiFetch(`/api/v1/concessionarias/diagram-library/all${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  return handleResponse<DiagramLibraryResponse>(res);
}

export async function previewLibraryDiagramTemplate(params: {
  utility: string;
  mode: UnifilarMode;
  sheetFormat?: SheetFormat;
  includeStringBox?: boolean;
}): Promise<UnifilarPreview> {
  const query = new URLSearchParams();
  query.set("utility", params.utility);
  query.set("mode", params.mode);
  if (params.sheetFormat) query.set("sheet_format", params.sheetFormat);
  if (params.includeStringBox !== undefined) {
    query.set("include_string_box", String(params.includeStringBox));
  }
  const res = await apiFetch(`/api/v1/concessionarias/diagram-library/preview?${query.toString()}`, {
    cache: "no-store",
  });
  return handleResponse<UnifilarPreview>(res);
}

export async function downloadLibraryDiagramTemplateDxf(params: {
  utility: string;
  mode: UnifilarMode;
  sheetFormat?: SheetFormat;
  includeStringBox?: boolean;
}): Promise<{ filename: string; size: number }> {
  const query = new URLSearchParams();
  query.set("utility", params.utility);
  query.set("mode", params.mode);
  if (params.sheetFormat) query.set("sheet_format", params.sheetFormat);
  if (params.includeStringBox !== undefined) {
    query.set("include_string_box", String(params.includeStringBox));
  }
  const res = await apiFetch(`/api/v1/concessionarias/diagram-library/dxf?${query.toString()}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const parsed = await parseExtractionErrorResponse(
      res,
      `Erro ao baixar modelo .DXF (HTTP ${res.status})`,
    );
    if (parsed.code && ENTITLEMENT_ERROR_CODES.has(parsed.code)) {
      throw new ExtractionEntitlementError(res.status, parsed.code, parsed.message, parsed.detailObj);
    }
    throw new Error(parsed.message);
  }
  const blob = await res.blob();
  const filename =
    res.headers.get("X-Cad-Filename") || `Modelo_${params.utility}_${params.mode}.dxf`;
  return triggerBrowserDownload(blob, filename);
}

export async function updateProject(
  projectId: string,
  payload: ProjectUpdateInput,
  opts?: ProjectWriteOptions,
): Promise<Project> {
  const body = opts?.draftMode ? { ...payload, draft_mode: true } : payload;
  const res = await apiFetch(`/api/v1/projects/${projectId}`, {
    method: "PATCH",
    headers: buildProjectWriteHeaders(opts, { "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  return handleResponse<Project>(res);
}

export async function getProjectDeliveryChecklist(
  projectId: string,
): Promise<ProjectDeliveryChecklist> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/delivery-checklist`, {
    cache: "no-store",
  });
  return handleResponse<ProjectDeliveryChecklist>(res);
}

export async function updateProjectDeliveryChecklist(
  projectId: string,
  payload: ProjectDeliveryChecklistUpdate,
  opts?: ProjectWriteOptions,
): Promise<ProjectDeliveryChecklist> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/delivery-checklist`, {
    method: "PUT",
    headers: buildProjectWriteHeaders(opts, { "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleResponse<ProjectDeliveryChecklist>(res);
}

// ==================== NORMAS & CONCESSIONÁRIAS (BIBLIOTECA TÉCNICA) ====================

export async function listNormasConcessionarias(params?: {
  concessionaria_id?: string;
  grupo?: string;
  uf?: string;
  categoria?: string;
  status?: string;
  busca?: string;
  apenas_pendencias?: boolean;
  apenas_no_cofre?: boolean;
  nivel_tensao?: string;
  potencia_kw?: number;
  aplicabilidade?: string;
}): Promise<NormasConcessionariasListResponse> {
  const query = new URLSearchParams();
  if (params?.concessionaria_id) query.set("concessionaria_id", params.concessionaria_id);
  if (params?.grupo && params.grupo !== "ALL") query.set("grupo", params.grupo);
  if (params?.uf && params.uf !== "ALL") query.set("uf", params.uf);
  if (params?.categoria && params.categoria !== "ALL") query.set("categoria", params.categoria);
  if (params?.status && params.status !== "ALL") query.set("status", params.status);
  if (params?.busca?.trim()) query.set("busca", params.busca.trim());
  if (params?.apenas_pendencias) query.set("apenas_pendencias", "true");
  if (params?.apenas_no_cofre) query.set("apenas_no_cofre", "true");
  if (params?.nivel_tensao) query.set("nivel_tensao", params.nivel_tensao);
  if (params?.potencia_kw !== undefined) query.set("potencia_kw", String(params.potencia_kw));
  if (params?.aplicabilidade?.trim()) query.set("aplicabilidade", params.aplicabilidade.trim());
  const qs = query.toString();
  const res = await apiFetch(`/api/biblioteca/normas/concessionarias${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  return handleResponse<NormasConcessionariasListResponse>(res);
}

export async function listNormasDocumentos(params?: {
  concessionaria_id?: string;
  grupo?: string;
  uf?: string;
  categoria?: string;
  status?: string;
  busca?: string;
  incluir_nacionais?: boolean;
  nivel_tensao?: string;
  potencia_kw?: number;
  aplicabilidade?: string;
}): Promise<NormasDocumentosListResponse> {
  const query = new URLSearchParams();
  if (params?.concessionaria_id) query.set("concessionaria_id", params.concessionaria_id);
  if (params?.grupo && params.grupo !== "ALL") query.set("grupo", params.grupo);
  if (params?.uf && params.uf !== "ALL") query.set("uf", params.uf);
  if (params?.categoria && params.categoria !== "ALL") query.set("categoria", params.categoria);
  if (params?.status && params.status !== "ALL") query.set("status", params.status);
  if (params?.busca?.trim()) query.set("busca", params.busca.trim());
  if (params?.incluir_nacionais !== undefined) {
    query.set("incluir_nacionais", String(params.incluir_nacionais));
  }
  if (params?.nivel_tensao) query.set("nivel_tensao", params.nivel_tensao);
  if (params?.potencia_kw !== undefined) query.set("potencia_kw", String(params.potencia_kw));
  if (params?.aplicabilidade?.trim()) query.set("aplicabilidade", params.aplicabilidade.trim());
  const qs = query.toString();
  const res = await apiFetch(`/api/biblioteca/normas${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  return handleResponse<NormasDocumentosListResponse>(res);
}

export async function createNormaDocumento(params: {
  concessionaria_id?: string | null;
  categoria: NormaCategoria;
  titulo: string;
  codigo_norma?: string;
  revisao?: string;
  data_publicacao?: string;
  formato?: string;
  url_oficial?: string;
  resumo_exigencias?: string;
  notas_praticas?: string;
  status_verificacao?: NormaStatusVerificacao;
  observacao_verificacao?: string;
  escopo: NormaEscopo;
  arquivo?: File | null;
}): Promise<NormaDocumento> {
  const form = new FormData();
  if (params.concessionaria_id) form.append("concessionaria_id", params.concessionaria_id);
  form.append("categoria", params.categoria);
  form.append("titulo", params.titulo);
  if (params.codigo_norma !== undefined) form.append("codigo_norma", params.codigo_norma);
  if (params.revisao !== undefined) form.append("revisao", params.revisao);
  if (params.data_publicacao !== undefined) form.append("data_publicacao", params.data_publicacao);
  if (params.formato) form.append("formato", params.formato);
  if (params.url_oficial?.trim()) form.append("url_oficial", params.url_oficial.trim());
  if (params.resumo_exigencias !== undefined) {
    form.append("resumo_exigencias", params.resumo_exigencias);
  }
  if (params.notas_praticas !== undefined) form.append("notas_praticas", params.notas_praticas);
  if (params.status_verificacao) form.append("status_verificacao", params.status_verificacao);
  if (params.observacao_verificacao !== undefined) {
    form.append("observacao_verificacao", params.observacao_verificacao);
  }
  form.append("escopo", params.escopo);
  if (params.arquivo) form.append("arquivo", params.arquivo);

  const res = await apiFetch("/api/biblioteca/normas", {
    method: "POST",
    body: form,
  });
  return handleResponse<NormaDocumento>(res);
}

export async function updateNormaDocumento(
  docId: string,
  params: {
    categoria?: NormaCategoria;
    titulo?: string;
    codigo_norma?: string;
    revisao?: string;
    data_publicacao?: string;
    formato?: string;
    url_oficial?: string;
    resumo_exigencias?: string;
    notas_praticas?: string;
    status_verificacao?: NormaStatusVerificacao;
    observacao_verificacao?: string;
    remover_arquivo?: boolean;
    arquivo?: File | null;
  },
): Promise<NormaDocumento> {
  const form = new FormData();
  if (params.categoria !== undefined) form.append("categoria", params.categoria);
  if (params.titulo !== undefined) form.append("titulo", params.titulo);
  if (params.codigo_norma !== undefined) form.append("codigo_norma", params.codigo_norma);
  if (params.revisao !== undefined) form.append("revisao", params.revisao);
  if (params.data_publicacao !== undefined) form.append("data_publicacao", params.data_publicacao);
  if (params.formato !== undefined) form.append("formato", params.formato);
  if (params.url_oficial !== undefined) form.append("url_oficial", params.url_oficial);
  if (params.resumo_exigencias !== undefined) {
    form.append("resumo_exigencias", params.resumo_exigencias);
  }
  if (params.notas_praticas !== undefined) form.append("notas_praticas", params.notas_praticas);
  if (params.status_verificacao !== undefined) {
    form.append("status_verificacao", params.status_verificacao);
  }
  if (params.observacao_verificacao !== undefined) {
    form.append("observacao_verificacao", params.observacao_verificacao);
  }
  if (params.remover_arquivo) form.append("remover_arquivo", "true");
  if (params.arquivo) form.append("arquivo", params.arquivo);

  const res = await apiFetch(`/api/biblioteca/normas/${encodeURIComponent(docId)}`, {
    method: "PUT",
    body: form,
  });
  return handleResponse<NormaDocumento>(res);
}

export async function deleteNormaDocumento(docId: string): Promise<{ deleted: boolean; id: string }> {
  const res = await apiFetch(`/api/biblioteca/normas/${encodeURIComponent(docId)}`, {
    method: "DELETE",
  });
  return handleResponse<{ deleted: boolean; id: string }>(res);
}

export async function updateConcessionariaRegras(
  concessionariaId: string,
  payload: RegrasProjetoUpdatePayload,
): Promise<ConcessionariaNormasSummary> {
  const res = await apiFetch(
    `/api/biblioteca/normas/concessionarias/${encodeURIComponent(concessionariaId)}/regras`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  return handleResponse<ConcessionariaNormasSummary>(res);
}

function normaArquivoPath(docId: string, download: boolean) {
  return `/api/biblioteca/normas/arquivos/${encodeURIComponent(docId)}${download ? "?download=true" : ""}`;
}

export function getNormaArquivoUrl(docId: string, download = false): string {
  return API_BASE + normaArquivoPath(docId, download);
}

export async function fetchNormaArquivo(docId: string, download = false, signal?: AbortSignal): Promise<Blob> {
  const res = await apiFetch(normaArquivoPath(docId, download), { signal, cache: "no-store" });
  if (res.status === 401) throw new Error("Sua sessão expirou. Entre novamente para consultar o arquivo.");
  if (res.status === 403) throw new Error("Você não tem acesso a este arquivo.");
  if (res.status === 404) throw new Error("O anexo não foi localizado. Confira a fonte oficial ou avise o administrador.");
  if (!res.ok) return handleResponse<never>(res);
  const blob = await res.blob();
  if (!blob.size || /^(text\/html|application\/(?:problem\+)?json)/i.test(blob.type)) {
    throw new Error("O servidor não retornou um arquivo válido.");
  }
  return blob;
}

export async function downloadNormaArquivo(doc: NormaDocumento) {
  const blob = await fetchNormaArquivo(doc.id, true);
  return triggerBrowserDownload(blob, doc.original_filename || `${doc.id}.${doc.formato.toLowerCase()}`);
}


export async function recoverPassword(data: { email: string } | { token: string; password: string }) {
  const action = "email" in data ? "forgot-password" : "reset-password";
  const res = await apiFetch(`/api/v1/auth/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  }, false);
  if (res.status === 422) throw new Error("Confira os dados informados.");
  if (res.status >= 500) throw new Error("Recuperação indisponível no momento. Tente novamente mais tarde.");
  return handleResponse<{ message: string }>(res);
}

import type { Library, Configuration, Material } from "./bom";

export async function bomLibrary() {
  return handleResponse<Library>(await apiFetch("/api/v1/bom", {cache:"no-store"}));
}

export async function previewBom(id:string, config?: Configuration, signal?:AbortSignal) {
  return handleResponse<QuickSizingResponse>(await apiFetch(`/api/v1/bom/${id}/preview`, {
    method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(config), signal
  }))
}

export async function saveBomPreset(nome:string,config:Configuration) {
  return handleResponse(await apiFetch("/api/v1/bom/presets",{ method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({nome,config}) }))
}

export async function saveMaterials(items:Material[],pdf?:File) {
  await handleResponse(await apiFetch("/api/v1/bom/catalogo",{
    method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(items)
  }))
  if(pdf) {
    const body = new FormData()
    body.set("file",pdf)
    await handleResponse(await apiFetch(`/api/v1/bom/catalogo/${items[0].chave}/pdf`,{method:"POST",body}))
  }
}

import type { KitSelection, SolarKit } from "./bom";

type KitSource = { project_id: string; config?: Configuration };
type KitName = Pick<SolarKit, "nome" | "descricao" | "favorito">;
const kitsPath = "/api/v1/bom/kits";

async function kitRequest<T>(path: string, method: string, data?: unknown) {
  const response = await apiFetch(kitsPath + path, {
    method,
    cache: "no-store",
    ...(data ? { headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) } : {}),
  });
  return handleResponse<T>(response);
}

export const kitApi = {
  list: (target?: number, connection?: string) => {
    const query = new URLSearchParams();
    if (target) query.set("alvo_kwp", String(target));
    if (connection) query.set("ligacao", connection);
    return kitRequest<SolarKit[]>(query.size ? `?${query}` : "", "GET");
  },
  preview: (site: KitSite, kit: KitSelection) =>
    kitRequest<QuickSizingResponse & { revisao: string }>("/prever", "POST", { ...site, kit }),
  projects: () => kitRequest<Pick<Project, "id" | "code" | "client_name">[]>("/projetos", "GET"),
  create: (data: KitName & KitSource) => kitRequest<SolarKit>("", "POST", data),
  edit: (kit: SolarKit, data: Partial<KitName> & { origem?: KitSource }) =>
    kitRequest<SolarKit>(`/${kit.id}`, "PATCH", { ...data, versao: kit.versao }),
  remove: (kit: SolarKit) => kitRequest<void>(`/${kit.id}?versao=${kit.versao}`, "DELETE"),
  simulate: (kit: SolarKit, project_id: string, precos: "kit" | "catalogo") =>
    kitRequest<QuickSizingResponse>(`/${kit.id}/simular`, "POST", { project_id, precos, versao: kit.versao }),
};

export async function locationRequest<T>(path: "preview" | "context", data: object, signal: AbortSignal): Promise<T> {
  const res = await apiFetch(`/api/v1/projects/location/${path}`, {
    method: "POST", cache: "no-store", signal,
    headers: {"Content-Type":"application/json"}, body: JSON.stringify(data),
  });
  return handleResponse<T>(res);
}
// ==================== FLUXO GUIADO UNIVERSAL & MANIFESTOS ====================

export async function getProjectGuidedFlow(projectId: string): Promise<GuidedFlowResponse> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/guided-flow`, {
    cache: "no-store",
  });
  return handleResponse<GuidedFlowResponse>(res);
}

export async function confirmEssItem(
  projectId: string,
  payload: { fingerprint: string; item: string; choice: string; reference?: string },
  opts?: ProjectWriteOptions,
): Promise<GuidedFlowResponse> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/guided-flow/ess-confirmations`, {
    method: "POST",
    headers: buildProjectWriteHeaders(opts, { "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleResponse<GuidedFlowResponse>(res);
}

export async function updateProjectGuidedFlow(
  projectId: string,
  // subetapa_atual: null explícito limpa a subetapa salva; omitir preserva.
  payload: Omit<GuidedFlowStateUpdate, "subetapa_atual"> & { subetapa_atual?: string | null },
  opts?: ProjectWriteOptions,
): Promise<GuidedFlowResponse> {
  const body = opts?.draftMode ? { ...payload, draft_mode: true } : payload;
  const res = await apiFetch(`/api/v1/projects/${projectId}/guided-flow/state`, {
    method: "PUT",
    headers: buildProjectWriteHeaders(opts, { "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  return handleResponse<GuidedFlowResponse>(res);
}

export async function convertProjectCoordinates(
  projectId: string,
  payload: { latitude: string; longitude: string; confirmada?: boolean },
): Promise<CoordenadasSirgasPayload> {
  const res = await apiFetch(`/api/v1/projects/${projectId}/guided-flow/coordinates/convert`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<CoordenadasSirgasPayload>(res);
}

export async function uploadGuidedFlowDocument(
  projectId: string,
  docKind: GuidedUploadKind,
  file: File,
  replaceSha256?: string | null,
  opts?: ProjectWriteOptions,
): Promise<{ doc_kind: string; file_url: string; original_filename: string; uploaded_at: string; project_versao?: string }> {
  const form = new FormData();
  form.append("file", file);
  if (replaceSha256) form.append("replace_sha256", replaceSha256);
  const res = await apiFetch(`/api/v1/projects/${projectId}/guided-flow/upload/${docKind}`, {
    method: "POST",
    headers: buildProjectWriteHeaders(opts),
    body: form,
  });
  return handleResponse<{ doc_kind: string; file_url: string; original_filename: string; uploaded_at: string; project_versao?: string }>(res);
}

export async function downloadModuleConferencePdf(
  projectId: string,
  projectCode: string,
  docId: string,
  confirmFreeProject?: boolean,
): Promise<{ filename: string; size: number }> {
  const res = await fetchExtractionWithEntitlement(
    `/api/v1/projects/${projectId}/guided-flow/module-summary/${encodeURIComponent(docId)}`,
    { method: "POST" },
    "Erro ao gerar folha de conferência",
    confirmFreeProject,
  );
  const blob = await res.blob();
  const filename =
    res.headers.get("X-Homologation-Filename") || `Conferencia_${docId}_${projectCode}.pdf`;
  return triggerBrowserDownload(blob, filename);
}


export type RightsScope = "personal" | "company" | "review";

export async function getRightsScope(userId: string) {
  const response = await apiFetch("/api/v1/auth/rights", { cache: "no-store" });
  const result = await handleResponse<{ usuario_id: string; scope: RightsScope }>(response);
  if (result.usuario_id !== userId) throw new Error("A conta mudou.");
  return result.scope;
}

export async function exerciseRight(usuario_id: string, current_password: string, confirmation?: string) {
  const action = confirmation === undefined ? "export" : "delete";
  // Nunca repetir uma senha ou exclusão automaticamente após troca de sessão.
  const response = await apiFetch(`/api/v1/auth/rights/${action}`, {
    method: "POST",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ usuario_id, current_password, confirmation }),
  }, false);
  if (!response.ok) return handleResponse<void>(response);
  if (action === "export" && response.headers.get("Content-Type") === "application/zip") {
    triggerBrowserDownload(await response.blob(), "meus-dados.zip");
  } else if (action !== "delete" || response.status !== 204) {
    throw new Error("Não foi possível confirmar a operação.");
  }
}

const backupPath = "/api/v1/profile/backup";
export type BackupInventory = { usuario_id: string } & (
  | { completo: false }
  | { completo: true; projetos: number; clientes: number; ucs: number; equipamentos: number }
);

export async function getBackupInventory(userId: string) {
  const response = await apiFetch(backupPath, { cache: "no-store" });
  const data = await handleResponse<BackupInventory>(response);
  if (data.usuario_id !== userId) throw new Error("A conta mudou. Atualize a página.");
  return data;
}

export async function downloadBackup(usuario_id: string, current_password: string, format: "json" | "csv") {
  const response = await apiFetch(backupPath + "/export/" + format, {
    method: "POST", cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ usuario_id, current_password }),
  }, false);
  if (!response.ok) return handleResponse<void>(response);
  const expected = format === "json" ? "application/json" : "text/csv";
  if (response.headers.get("Content-Type")?.split(";")[0] !== expected) {
    throw new Error("Não foi possível confirmar o formato do arquivo.");
  }
  triggerBrowserDownload(await response.blob(), "autosolar-dados." + format);
}

export async function restoreBackup(userId: string, form: FormData) {
  form.set("usuario_id", userId);
  const response = await apiFetch(backupPath + "/restore", {
    method: "POST", cache: "no-store",
    headers: { "X-Declaracao": "dados-cliente-v1" },
    body: form,
  }, false);
  return handleResponse<{ campos: number; projetos: number; itens: number; ignorados: number }>(response);
}

export async function getProjectReview(projectId: string, before?: string) {
  const query = before ? `?before=${encodeURIComponent(before)}` : "";
  const res = await apiFetch(`/api/v1/projects/${projectId}/review${query}`, { cache: "no-store" });
  return handleResponse<ProjectReviewTimeline>(res);
}

export async function recordProjectReview(
  projectId: string,
  entry: { kind: "comment"; version: number; body: string } | { kind: "approval"; version: number },
) {
  const { kind, ...payload } = entry;
  const action = kind === "approval" ? "approval" : "comments";
  const res = await apiFetch(`/api/v1/projects/${projectId}/review/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Requested-With": "XMLHttpRequest" },
    body: JSON.stringify(payload),
  });
  return handleResponse<void>(res);
}
