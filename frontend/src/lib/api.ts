import type {
  ArtConfigInput,
  ArtDraft,
  AssetUploadResponse,
  DashboardSummary,
  EquipmentCategory,
  EquipmentDocument,
  HomologationConfigInput,
  HomologationDocumentKey,
  HomologationDossier,
  InvoiceExtractionResponse,
  Project,
  ProjectCreateInput,
  ProposalAnalysis,
  ProposalConfigInput,
  QuickSizingRequest,
  QuickSizingResponse,
  TechnicalProfile,
  TechnicalProfileInput,
  UnifilarPreview,
  UnifilarRequest,
  UploadedFileRef,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Erro HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        detail = data.detail[0].msg;
      }
    } catch {
      // ignora erro ao ler JSON
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export function resolveAssetUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${API_BASE}${path}`;
}

export async function getTechnicalProfile(): Promise<TechnicalProfile> {
  const res = await fetch(`${API_BASE}/api/v1/profile`, { cache: "no-store" });
  return handleResponse<TechnicalProfile>(res);
}

export async function saveTechnicalProfile(payload: TechnicalProfileInput): Promise<TechnicalProfile> {
  const res = await fetch(`${API_BASE}/api/v1/profile`, {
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
  const res = await fetch(`${API_BASE}/api/v1/profile/upload/${assetType}`, {
    method: "POST",
    body: form,
  });
  return handleResponse<AssetUploadResponse>(res);
}

export async function extractInvoice(
  file: File,
  modulePowerWp = 555,
): Promise<InvoiceExtractionResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("module_power_wp", String(modulePowerWp));
  const res = await fetch(`${API_BASE}/api/v1/extraction/invoice`, {
    method: "POST",
    body: form,
  });
  return handleResponse<InvoiceExtractionResponse>(res);
}

export async function uploadComplementaryAttachment(file: File): Promise<UploadedFileRef> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/v1/extraction/attachment`, {
    method: "POST",
    body: form,
  });
  return handleResponse<UploadedFileRef>(res);
}

export async function fetchSampleInvoiceFile(
  profile: "cpfl_residencial" | "cemig_comercial",
): Promise<File> {
  const res = await fetch(`${API_BASE}/api/v1/extraction/sample-invoice?profile=${profile}`);
  if (!res.ok) {
    throw new Error("Não foi possível gerar a fatura PDF de exemplo.");
  }
  const blob = await res.blob();
  const filename =
    profile === "cemig_comercial"
      ? "fatura_cemig_comercial_exemplo.pdf"
      : "fatura_cpfl_exemplo.pdf";
  return new File([blob], filename, { type: "application/pdf" });
}

export async function calculateQuickSizing(
  payload: QuickSizingRequest,
): Promise<QuickSizingResponse> {
  const res = await fetch(`${API_BASE}/api/v1/sizing/quick`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<QuickSizingResponse>(res);
}

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const res = await fetch(`${API_BASE}/api/v1/projects/dashboard/summary`, { cache: "no-store" });
  return handleResponse<DashboardSummary>(res);
}

export async function listProjects(params?: {
  search?: string;
  utility?: string;
}): Promise<Project[]> {
  const query = new URLSearchParams();
  if (params?.search) query.set("search", params.search);
  if (params?.utility && params.utility !== "ALL") query.set("utility", params.utility);
  const qs = query.toString();
  const res = await fetch(`${API_BASE}/api/v1/projects${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  return handleResponse<Project[]>(res);
}

export async function getProject(projectId: string): Promise<Project> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}`, { cache: "no-store" });
  return handleResponse<Project>(res);
}

export async function createProject(payload: ProjectCreateInput): Promise<Project> {
  const res = await fetch(`${API_BASE}/api/v1/projects`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<Project>(res);
}

export async function deleteProject(projectId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}`, {
    method: "DELETE",
  });
  return handleResponse<void>(res);
}

export async function getProjectProposal(projectId: string): Promise<ProposalAnalysis> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/proposal`, {
    cache: "no-store",
  });
  return handleResponse<ProposalAnalysis>(res);
}

export async function previewProjectProposal(
  projectId: string,
  payload: ProposalConfigInput,
): Promise<ProposalAnalysis> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/proposal/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<ProposalAnalysis>(res);
}

export async function saveProjectProposalConfig(
  projectId: string,
  payload: ProposalConfigInput,
): Promise<ProposalAnalysis> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/proposal/config`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<ProposalAnalysis>(res);
}

export async function downloadProjectProposalPdf(
  projectId: string,
  projectCode: string,
  payload?: ProposalConfigInput,
): Promise<{ filename: string; size: number }> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/proposal/pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: payload ? JSON.stringify(payload) : "{}",
  });
  if (!res.ok) {
    let detail = `Erro ao gerar PDF (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      // ignora
    }
    throw new Error(detail);
  }

  const blob = await res.blob();
  const filename =
    res.headers.get("X-Proposal-Filename") || `Proposta_Comercial_${projectCode}.pdf`;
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

export async function getProjectArtDraft(projectId: string): Promise<ArtDraft> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/art`, {
    cache: "no-store",
  });
  return handleResponse<ArtDraft>(res);
}

export async function previewProjectArtDraft(
  projectId: string,
  payload: ArtConfigInput,
): Promise<ArtDraft> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/art/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<ArtDraft>(res);
}

export async function saveProjectArtConfig(
  projectId: string,
  payload: ArtConfigInput,
): Promise<ArtDraft> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/art/config`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<ArtDraft>(res);
}

export async function downloadProjectArtPdf(
  projectId: string,
  projectCode: string,
  payload?: ArtConfigInput,
): Promise<{ filename: string; size: number }> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/art/pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: payload ? JSON.stringify(payload) : "{}",
  });
  if (!res.ok) {
    let detail = `Erro ao gerar Espelho ART PDF (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      // ignora
    }
    throw new Error(detail);
  }

  const blob = await res.blob();
  const filename = res.headers.get("X-Art-Filename") || `Espelho_ART_${projectCode}.pdf`;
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

export async function previewUnifilarCad(
  projectId: string,
  payload: UnifilarRequest,
): Promise<UnifilarPreview> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/cad/unifilar/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<UnifilarPreview>(res);
}

export async function downloadUnifilarDxf(
  projectId: string,
  projectCode: string,
  payload: UnifilarRequest,
): Promise<{ filename: string; size: number }> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/cad/unifilar/dxf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    let detail = `Erro ao gerar arquivo .DXF (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      // ignora
    }
    throw new Error(detail);
  }
  const blob = await res.blob();
  const filename = res.headers.get("X-Cad-Filename") || `Unifilar_${projectCode}.dxf`;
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

export async function downloadUnifilarSvg(
  projectId: string,
  projectCode: string,
  payload: UnifilarRequest,
): Promise<{ filename: string; size: number }> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/cad/unifilar/svg`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Erro ao gerar prévia SVG (HTTP ${res.status})`);
  }
  const blob = await res.blob();
  const filename = res.headers.get("X-Cad-Filename") || `Unifilar_${projectCode}.svg`;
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

export async function listEquipmentLibrary(
  category?: EquipmentCategory,
): Promise<EquipmentDocument[]> {
  const qs = category ? `?category=${category}` : "";
  const res = await fetch(`${API_BASE}/api/v1/equipment-library${qs}`, { cache: "no-store" });
  return handleResponse<EquipmentDocument[]>(res);
}

export async function createEquipmentDocument(params: {
  category: EquipmentCategory;
  brand: string;
  model_name: string;
  power_label: string;
  inmetro_registry: string;
  datasheet_file?: File | null;
  inmetro_file?: File | null;
}): Promise<EquipmentDocument> {
  const form = new FormData();
  form.append("category", params.category);
  form.append("brand", params.brand);
  form.append("model_name", params.model_name);
  form.append("power_label", params.power_label);
  form.append("inmetro_registry", params.inmetro_registry);
  if (params.datasheet_file) form.append("datasheet_file", params.datasheet_file);
  if (params.inmetro_file) form.append("inmetro_file", params.inmetro_file);

  const res = await fetch(`${API_BASE}/api/v1/equipment-library`, {
    method: "POST",
    body: form,
  });
  return handleResponse<EquipmentDocument>(res);
}

export async function deleteEquipmentDocument(docId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/v1/equipment-library/${docId}`, {
    method: "DELETE",
  });
  return handleResponse<void>(res);
}

export async function getProjectHomologation(projectId: string): Promise<HomologationDossier> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/homologation`, {
    cache: "no-store",
  });
  return handleResponse<HomologationDossier>(res);
}

export async function previewProjectHomologation(
  projectId: string,
  payload: HomologationConfigInput,
): Promise<HomologationDossier> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/homologation/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<HomologationDossier>(res);
}

export async function saveProjectHomologationConfig(
  projectId: string,
  payload: HomologationConfigInput,
): Promise<HomologationDossier> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/homologation/config`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<HomologationDossier>(res);
}

export async function uploadHomologationPhoto(
  projectId: string,
  photoType: "entrance_photo" | "breaker_photo",
  file: File,
): Promise<{ photo_type: string; file_url: string; original_filename: string }> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(
    `${API_BASE}/api/v1/projects/${projectId}/homologation/photo/${photoType}`,
    {
      method: "POST",
      body: form,
    },
  );
  return handleResponse<{ photo_type: string; file_url: string; original_filename: string }>(res);
}

export async function downloadHomologationDocument(
  projectId: string,
  projectCode: string,
  docKey: HomologationDocumentKey,
  payload?: HomologationConfigInput,
): Promise<{ filename: string; size: number }> {
  const res = await fetch(
    `${API_BASE}/api/v1/projects/${projectId}/homologation/document/${docKey}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: payload ? JSON.stringify(payload) : "{}",
    },
  );
  if (!res.ok) {
    let detail = `Erro ao gerar documento (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      // ignora
    }
    throw new Error(detail);
  }
  const blob = await res.blob();
  const fallback = `${docKey}_${projectCode}.pdf`;
  const filename = res.headers.get("X-Homologation-Filename") || fallback;
  return triggerBrowserDownload(blob, filename);
}

export async function downloadHomologationZip(
  projectId: string,
  projectCode: string,
  payload?: HomologationConfigInput,
): Promise<{ filename: string; size: number }> {
  const res = await fetch(`${API_BASE}/api/v1/projects/${projectId}/homologation/dossier/zip`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: payload ? JSON.stringify(payload) : "{}",
  });
  if (!res.ok) {
    let detail = `Erro ao empacotar Dossiê .ZIP (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      // ignora
    }
    throw new Error(detail);
  }
  const blob = await res.blob();
  const filename =
    res.headers.get("X-Homologation-Filename") || `Dossie_Homologacao_${projectCode}.zip`;
  return triggerBrowserDownload(blob, filename);
}

export async function downloadHomologationUnifiedPdf(
  projectId: string,
  projectCode: string,
  payload?: HomologationConfigInput,
): Promise<{ filename: string; size: number }> {
  const res = await fetch(
    `${API_BASE}/api/v1/projects/${projectId}/homologation/dossier/unified-pdf`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: payload ? JSON.stringify(payload) : "{}",
    },
  );
  if (!res.ok) {
    let detail = `Erro ao gerar Dossiê Unificado PDF (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      // ignora
    }
    throw new Error(detail);
  }
  const blob = await res.blob();
  const filename =
    res.headers.get("X-Homologation-Filename") || `Dossie_Unificado_${projectCode}.pdf`;
  return triggerBrowserDownload(blob, filename);
}
