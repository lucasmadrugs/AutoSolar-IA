import type { GuidedFlowResponse, Project } from "@/lib/types";

export function steps(project: Project | null, flow: GuidedFlowResponse | null) {
  if (!project) return [false, false, false, false];
  if (!flow || project.id !== flow.project_id) return null;

  const status = flow.manifesto.identidade.status_modulo;
  const selected = Boolean(flow.utility_company.trim()) &&
    !flow.revisao_distribuidora_pendente && (status === "referencia" || status === "ativo_sp");
  const complete = (id: string) => flow.etapas.some(step => step.id === id && step.concluida === true);
  return [true, selected, complete("cliente_uc") && complete("equipamentos"), complete("dossie")];
}
