import type { EtapaFluxoId, EtapaResumo, GuidedFlowResponse, NormaCitada } from "./types";

export function normLabel({ codigo, revisao }: Pick<NormaCitada, "codigo" | "revisao">) {
  const code = codigo.trim(),
    revision = revisao.trim();
  const normalize = (s: string) =>
    s
      .toLowerCase()
      .replace(/[()]/g, "")
      .replace(/^(rev\.?|v)\s*(?=\d)/, "");
  const end = code.split(/\s+/).at(-1) ?? "";
  if (!revision || normalize(end) === normalize(revision)) return code;
  return `${code} ${/^\d/.test(revision) ? "v" : ""}${revision}`;
}

export function canVisit(flow: GuidedFlowResponse, id: EtapaFluxoId) {
  const step = flow.etapas.find((s) => s.id === id);
  return !!step?.desbloqueada && (step.numero === null || step.numero <= flow.maior_etapa_desbloqueada);
}

export const completed = (step: EtapaResumo) => step.concluida ?? step.estado === "concluida";

export function journey(flow: GuidedFlowResponse) {
  const steps = flow.etapas.filter((s) => s.numero !== null).sort((a, b) => a.numero! - b.numero!);
  const unlocked = steps.filter((s) => canVisit(flow, s.id));
  const next = unlocked.find((s) => !completed(s)) ?? unlocked.at(-1);
  const action = flow.proxima_acao;
  const jump = action && canVisit(flow, action.etapa_destino) ? action : null;
  const done = steps.filter(completed).length;
  return { steps, next, jump, done };
}

export function destination(
  flow: GuidedFlowResponse,
  id: EtapaFluxoId,
  sub?: string | null,
  field?: string | null,
) {
  if (canVisit(flow, id)) return { id, sub: sub ?? null, field: field ?? null };
  const step = journey(flow).next;
  return step ? { id: step.id, sub: null, field: null } : null;
}
