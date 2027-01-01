import { validateCpfCnpjInline } from "@/lib/formatters";
import type {
  HomologationDossier,
  Project,
  ProjectUpdateInput,
  ProposalAnalysis,
} from "@/lib/types";

export type EditableDocKind = "cover" | "memorial" | "access_form" | "procuracao" | "proposta";

export type MappedSlotId =
  | "client_name"
  | "client_document"
  | "uc_number"
  | "consumer_class"
  | "subgroup"
  | "installation_address";

/**
 * Caixas mapeadas permitidas quando um formulário é modelo oficial de concessionária.
 * Nenhuma edição livre de texto ou layout é permitida fora desta lista.
 */
export const OFFICIAL_MAPPED_SLOTS: readonly MappedSlotId[] = [
  "client_name",
  "client_document",
  "uc_number",
  "consumer_class",
  "subgroup",
  "installation_address",
];

export interface DocumentMissingField {
  id: string;
  label: string;
  inputId: string;
  reason: string;
  severity: "blocking";
}

export interface HomologationEditorDraft {
  client_name: string;
  client_document: string;
  uc_number: string;
  consumer_class: string;
  subgroup: string;
  installation_address: string;
}

export interface ProposalEditorDraft {
  client_name: string;
  installation_address: string;
  proposal_title: string;
  sales_consultant: string;
  included_services: string;
  exclusions: string;
  price_adjustment: string;
  installation_days: number | null;
  workmanship_months: number | null;
  validity_days: number | null;
  commercial_notes: string;
}

export function createHomologationDraft(
  project: Project,
  dossier: HomologationDossier,
): HomologationEditorDraft {
  const hom = (project.homologation_config || {}) as Record<string, unknown>;
  return {
    client_name: project.client_name ?? "",
    client_document: project.client_document ?? "",
    uc_number: dossier.uc_number || String(hom.uc_number ?? ""),
    consumer_class: dossier.consumer_class || String(hom.consumer_class ?? ""),
    subgroup: dossier.subgroup || String(hom.subgroup ?? ""),
    installation_address: project.installation_address ?? "",
  };
}

export function buildProjectSingleSourceDiff(
  draft: Partial<HomologationEditorDraft>,
  baseline: Partial<HomologationEditorDraft>,
): ProjectUpdateInput {
  const diff: ProjectUpdateInput = {};
  const keys: MappedSlotId[] = [
    "client_name",
    "client_document",
    "uc_number",
    "consumer_class",
    "subgroup",
    "installation_address",
  ];
  for (const key of keys) {
    if (draft[key] === undefined) continue;
    const nextVal = String(draft[key] ?? "").trim();
    const prevVal = String(baseline[key] ?? "").trim();
    if (nextVal !== prevVal) {
      diff[key] = nextVal;
    }
  }
  return diff;
}

export function evaluateHomologationMissingFields(
  doc: Exclude<EditableDocKind, "proposta">,
  draft: HomologationEditorDraft,
): DocumentMissingField[] {
  const missing: DocumentMissingField[] = [];

  if (draft.client_name.trim().length < 2) {
    missing.push({
      id: "client_name",
      label: "Titular / Acessante",
      inputId: "doc-field-client_name",
      reason: "Informe o nome completo ou razão social do titular (mínimo 2 caracteres).",
      severity: "blocking",
    });
  }

  const docTrimmed = draft.client_document.trim();
  if (!docTrimmed) {
    missing.push({
      id: "client_document",
      label: "CPF / CNPJ",
      inputId: "doc-field-client_document",
      reason: "Informe o CPF ou CNPJ do titular.",
      severity: "blocking",
    });
  } else {
    const docFormatError = validateCpfCnpjInline(docTrimmed);
    if (docFormatError) {
      missing.push({
        id: "client_document",
        label: "CPF / CNPJ",
        inputId: "doc-field-client_document",
        reason: docFormatError,
        severity: "blocking",
      });
    }
  }

  if (draft.uc_number.trim().length < 2) {
    missing.push({
      id: "uc_number",
      label: "Unidade consumidora (UC)",
      inputId: "doc-field-uc_number",
      reason: "Informe o número da unidade consumidora (UC).",
      severity: "blocking",
    });
  }

  if (draft.installation_address.trim().length < 5) {
    missing.push({
      id: "installation_address",
      label: "Endereço da instalação",
      inputId: "doc-field-installation_address",
      reason: "Informe o endereço completo da instalação (mínimo 5 caracteres).",
      severity: "blocking",
    });
  }

  if ((doc === "memorial" || doc === "access_form") && !draft.consumer_class.trim()) {
    missing.push({
      id: "consumer_class",
      label: "Classe de consumo",
      inputId: "doc-field-consumer_class",
      reason: "Selecione a classe de consumo da unidade.",
      severity: "blocking",
    });
  }

  return missing;
}

const PROPOSAL_ISSUE_PATTERNS: Array<{ match: RegExp; id: string }> = [
  { match: /nome do cliente/i, id: "client_name" },
  { match: /endere[çc]o|cidade e UF/i, id: "installation_address" },
  { match: /consultor respons[áa]vel/i, id: "sales_consultant" },
  { match: /servi[çc]os inclusos/i, id: "included_services" },
  { match: /exclus[õo]es/i, id: "exclusions" },
  { match: /condi[çc][ãa]o de reajuste/i, id: "price_adjustment" },
  { match: /prazo estimado de instala[çc][ãa]o/i, id: "installation_days" },
  { match: /garantia da instala[çc][ãa]o/i, id: "workmanship_months" },
  { match: /observa[çc][õo]es comerciais.*240/i, id: "commercial_notes" },
];

export function evaluateProposalMissingFields(
  draft: ProposalEditorDraft,
  analysis?: Pick<ProposalAnalysis, "export_issues" | "final_price_brl"> | null,
): DocumentMissingField[] {
  const missing: DocumentMissingField[] = [];
  const coveredIds = new Set<string>();

  const pushMissing = (id: string, label: string, reason: string) => {
    coveredIds.add(id);
    missing.push({
      id,
      label,
      inputId: `proposal-doc-field-${id}`,
      reason,
      severity: "blocking",
    });
  };

  if (draft.client_name.trim().length < 2) {
    pushMissing("client_name", "Nome do cliente", "Informe o nome do cliente.");
  }
  if (draft.installation_address.trim().length < 5) {
    pushMissing(
      "installation_address",
      "Endereço da instalação",
      "Informe o endereço completo da instalação (mínimo 5 caracteres).",
    );
  }
  if (!draft.sales_consultant.trim()) {
    pushMissing(
      "sales_consultant",
      "Consultor responsável",
      "Informe o consultor responsável pela proposta.",
    );
  }
  if (!draft.included_services.trim()) {
    pushMissing(
      "included_services",
      "Serviços e materiais inclusos",
      "Descreva os serviços e materiais incluídos além do kit.",
    );
  }
  if (!draft.exclusions.trim()) {
    pushMissing(
      "exclusions",
      "O que não está incluso",
      "Informe explicitamente os itens excluídos do escopo.",
    );
  }
  if (!draft.price_adjustment.trim()) {
    pushMissing(
      "price_adjustment",
      "Condição de reajuste",
      "Informe a condição de reajuste ou validade do preço.",
    );
  }
  if (!draft.installation_days || draft.installation_days < 1) {
    pushMissing(
      "installation_days",
      "Prazo estimado de instalação (dias)",
      "Informe um prazo positivo de instalação em dias.",
    );
  }
  if (!draft.workmanship_months || draft.workmanship_months < 1) {
    pushMissing(
      "workmanship_months",
      "Garantia da instalação (meses)",
      "Informe a garantia da instalação em meses.",
    );
  }
  if (draft.commercial_notes.length > 240) {
    pushMissing(
      "commercial_notes",
      "Observações comerciais (máx. 240 caracteres)",
      "Reduza as observações comerciais para até 240 caracteres para caber no PDF.",
    );
  }

  for (const issue of analysis?.export_issues ?? []) {
    const matched = PROPOSAL_ISSUE_PATTERNS.find((entry) => entry.match.test(issue));
    if (matched && coveredIds.has(matched.id)) {
      continue;
    }
    const cleanLabel = issue.replace(/\.$/, "");
    missing.push({
      id: `backend-${missing.length}`,
      label: cleanLabel,
      inputId: "",
      reason: issue,
      severity: "blocking",
    });
  }

  return missing;
}

export function formatExportBlockMessage(missing: DocumentMissingField[]): string {
  if (missing.length === 0) return "";
  return `Exportação bloqueada — preencha os campos obrigatórios: ${missing.map((m) => m.label).join(", ")}.`;
}
