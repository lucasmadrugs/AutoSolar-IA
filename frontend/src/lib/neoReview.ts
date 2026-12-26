import type { CreditAllocationItem, GuidedFlowResponse, HomologationDossier } from "./types";

interface ReviewDraft {
  flow: GuidedFlowResponse;
  dossier: HomologationDossier | null;
  moduleFields: Record<string, unknown>;
  applicantIsHolder: boolean;
  creditChangeRequested: boolean;
  remoteSelfConsumption: boolean;
  creditAllocations: CreditAllocationItem[];
  saving: boolean;
  uploadingKind: string | null;
  hasAnyInlineError: boolean;
}

function sameAllocation(row: CreditAllocationItem, saved: CreditAllocationItem) {
  return row.uc_number === saved.uc_number && row.holder_name === saved.holder_name
    && row.percentage === saved.percentage && row.address === saved.address
    && (row.document ?? "").replace(/\D/g, "") === (saved.document ?? "").replace(/\D/g, "");
}

export function neoReviewReason(draft: ReviewDraft): string | null {
  const { flow, dossier, moduleFields, creditAllocations } = draft;
  if (!dossier) return "Aguarde o carregamento dos dados do projeto.";
  if (draft.uploadingKind) return "Aguarde o envio do anexo.";
  if (draft.saving) return "Aguarde o salvamento.";
  if (draft.hasAnyInlineError) return "Corrija os campos destacados antes de conferir.";
  const saved = dossier.credit_allocations;
  const keys = new Set([...Object.keys(moduleFields), ...Object.keys(flow.module_fields)]);
  if (draft.applicantIsHolder !== flow.applicant_is_holder ||
      draft.creditChangeRequested !== flow.credit_change_requested ||
      draft.remoteSelfConsumption !== dossier.remote_self_consumption ||
      [...keys].some(key => moduleFields[key] !== flow.module_fields[key]) ||
      (draft.remoteSelfConsumption && (creditAllocations.length !== saved.length ||
        creditAllocations.some((row, i) => !sameAllocation(row, saved[i]))))) {
    return "Salve as alterações dos campos e das beneficiárias antes de conferir.";
  }
  return flow.neo_review?.record ? "Esta versão já foi conferida." : null;
}
