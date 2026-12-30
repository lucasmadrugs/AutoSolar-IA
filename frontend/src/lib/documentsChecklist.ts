import { cleanChecklistLabel, formatDocumentDisplayName } from "@/lib/documentDisplayNames";
import type { GuidedFlowResponse } from "@/lib/types";

export type ChecklistItemStatus = "pronto" | "pendente" | "nao_aplicavel";

export interface DocumentChecklistEntry {
  id: string;
  label: string;
  status: ChecklistItemStatus;
  targetId: string;
  subetapaId: string | null;
  note?: string;
}

export interface DocumentsChecklistSummary {
  items: DocumentChecklistEntry[];
  readyCount: number;
  applicableCount: number;
  counterLabel: string;
}

function buildSummary(items: DocumentChecklistEntry[]): DocumentsChecklistSummary {
  const readyCount = items.filter((item) => item.status === "pronto").length;
  const applicableCount = items.filter((item) => item.status !== "nao_aplicavel").length;
  const noun = applicableCount === 1 ? "pronto" : "prontos";
  return {
    items,
    readyCount,
    applicableCount,
    counterLabel: `${readyCount} de ${applicableCount} ${noun}`,
  };
}

export function deriveDocumentsChecklist(flow: GuidedFlowResponse): DocumentsChecklistSummary {
  if (flow.cpfl_portal?.checklist_anexos?.length) {
    const items: DocumentChecklistEntry[] = flow.cpfl_portal.checklist_anexos.map((item) => ({
      id: item.doc_kind,
      label: cleanChecklistLabel(item.rotulo, item.doc_kind),
      status: item.status,
      targetId: `doc-checklist-cpfl-${item.doc_kind}`,
      subetapaId: null,
      note: item.nota,
    }));
    return buildSummary(items);
  }

  if (flow.neo_portal?.checklist_anexos?.length) {
    const items: DocumentChecklistEntry[] = flow.neo_portal.checklist_anexos.map((item) => ({
      id: item.doc_kind,
      label: cleanChecklistLabel(item.rotulo, item.doc_kind),
      status: item.status,
      targetId: `doc-checklist-neo-${item.doc_kind}`,
      subetapaId: null,
    }));
    return buildSummary(items);
  }

  const seen = new Set<string>();
  const items: DocumentChecklistEntry[] = [];
  for (const sub of flow.subetapas_avaliadas ?? []) {
    for (const doc of sub.documentos ?? []) {
      const id = `doc:${doc.documento.id}`;
      if (seen.has(id)) continue;
      seen.add(id);
      const status: ChecklistItemStatus =
        !sub.aplicavel || !doc.aplicavel
          ? "nao_aplicavel"
          : doc.desatualizado || !doc.pode_gerar_previa
            ? "pendente"
            : "pronto";
      items.push({
        id,
        label: formatDocumentDisplayName(doc.documento.nome_arquivo_saida, doc.documento.nome_oficial),
        status,
        targetId: `doc-checklist-item-${doc.documento.id}`,
        subetapaId: sub.aplicavel ? sub.id : null,
      });
    }
    for (const up of sub.uploads ?? []) {
      const id = `up:${up.doc_kind}`;
      if (seen.has(id)) continue;
      seen.add(id);
      const upApplicable =
        sub.aplicavel &&
        (up.aplicavel ?? (up.doc_kind === "procuracao_assinada" ? !flow.applicant_is_holder : true));
      const status: ChecklistItemStatus = !upApplicable
        ? "nao_aplicavel"
        : up.enviado
          ? "pronto"
          : "pendente";
      items.push({
        id,
        label: cleanChecklistLabel(up.rotulo, up.doc_kind),
        status,
        targetId: `doc-checklist-upload-${up.doc_kind}`,
        subetapaId: sub.aplicavel ? sub.id : null,
      });
    }
  }
  return buildSummary(items);
}
