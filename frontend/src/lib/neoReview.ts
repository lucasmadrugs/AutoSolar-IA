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

export function hasUnsavedDocumentChanges(draft: Pick<
  ReviewDraft,
  "flow" | "dossier" | "moduleFields" | "applicantIsHolder" | "creditChangeRequested" | "remoteSelfConsumption" | "creditAllocations"
>): boolean {
  const { flow, dossier, moduleFields, creditAllocations } = draft;
  if (!dossier) return false;
  const saved = dossier.credit_allocations;
  const keys = new Set([...Object.keys(moduleFields), ...Object.keys(flow.module_fields)]);
  return (
    draft.applicantIsHolder !== flow.applicant_is_holder ||
    draft.creditChangeRequested !== flow.credit_change_requested ||
    draft.remoteSelfConsumption !== dossier.remote_self_consumption ||
    [...keys].some((key) => moduleFields[key] !== flow.module_fields[key]) ||
    (draft.remoteSelfConsumption &&
      (creditAllocations.length !== saved.length ||
        creditAllocations.some((row, i) => !sameAllocation(row, saved[i]))))
  );
}

export function neoReviewReason(draft: ReviewDraft): string | null {
  if (!draft.dossier) return "Aguarde o carregamento dos dados do projeto.";
  if (draft.uploadingKind) return "Aguarde o envio do anexo.";
  if (draft.saving) return "Aguarde o salvamento.";
  if (draft.hasAnyInlineError) return "Corrija os campos destacados antes de conferir.";
  if (hasUnsavedDocumentChanges(draft)) {
    return "Salve as alterações dos campos e das beneficiárias antes de conferir.";
  }
  return draft.flow.neo_review?.record ? "Esta versão já foi conferida." : null;
}

export interface NeoRateioValidationResult {
  valid: boolean;
  totalPct: number;
  errors: string[];
}

function onlyDigits(value: string | null | undefined): string {
  return (value ?? "").replace(/\D/g, "");
}

export function validateNeoRateio(
  rows: CreditAllocationItem[],
  generatorDocument: string | null | undefined,
  generatorUc: string | null | undefined,
): NeoRateioValidationResult {
  const errors: string[] = [];
  if (!rows.length) {
    return {
      valid: false,
      totalPct: 0,
      errors: ["No Grupo Neoenergia, adicione ao menos uma UC beneficiária e some exatamente 100% (não há resíduo na geradora)."],
    };
  }
  const genDoc = onlyDigits(generatorDocument);
  const genUc = onlyDigits(generatorUc);
  const seenUcs = new Set<string>();
  let totalPct = 0;

  rows.forEach((row, index) => {
    const label = `Beneficiária #${index + 1}`;
    const pct = Number(row.percentage);
    if (!Number.isFinite(pct) || pct <= 0 || pct > 100) {
      errors.push(`${label}: percentual deve ser maior que 0% e no máximo 100%.`);
    } else {
      totalPct += pct;
    }
    const ucDigits = onlyDigits(row.uc_number);
    if (!ucDigits) {
      errors.push(`${label}: informe o número da UC beneficiária.`);
    } else {
      if (genUc && ucDigits === genUc) {
        errors.push(`${label}: a UC beneficiária não pode ser a mesma UC geradora.`);
      }
      if (seenUcs.has(ucDigits)) {
        errors.push(`${label}: UC beneficiária duplicada.`);
      }
      seenUcs.add(ucDigits);
    }
    if ((row.holder_name ?? "").trim().length < 2) {
      errors.push(`${label}: informe o nome do titular da beneficiária.`);
    }
    if (!(row.address ?? "").trim()) {
      errors.push(`${label}: informe o endereço da UC beneficiária.`);
    }
    const rowDoc = onlyDigits(row.document);
    if (!genDoc || (rowDoc.length !== 11 && rowDoc.length !== 14) || rowDoc !== genDoc) {
      errors.push(`${label}: CPF/CNPJ deve ser idêntico ao da titular da UC geradora.`);
    }
  });

  const roundedTotal = Math.round(totalPct * 100) / 100;
  if (Math.abs(roundedTotal - 100) > 0.01) {
    errors.push(
      `Soma atual: ${roundedTotal.toLocaleString("pt-BR", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}%. No Grupo Neoenergia a soma das beneficiárias deve fechar exatamente 100% (sem resíduo na geradora).`,
    );
  }
  return {
    valid: errors.length === 0,
    totalPct: roundedTotal,
    errors,
  };
}
