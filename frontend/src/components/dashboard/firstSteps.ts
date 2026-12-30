import type { GuidedFlowResponse, Project } from "@/lib/types";

export function steps(project: Project | null, flow: GuidedFlowResponse | null) {
  if (!project) return [false, false, false, false];
  if (!flow || project.id !== flow.project_id) return null;

  const selected = utilityStep(flow).selected;
  const complete = (id: string) => flow.etapas.some(step => step.id === id && step.concluida === true);
  return [true, selected, complete("cliente_uc") && complete("equipamentos"), complete("dossie")];
}

export function utilityStep(flow: GuidedFlowResponse) {
  const status = flow.manifesto.identidade.status_modulo;
  if (status === "generico" || flow.revisao_final?.fora_do_escopo) {
    return {
      selected: false,
      note: "Confira a distribuidora da fatura. Fora do recorte, o projeto segue como estudo.",
    };
  }
  if (!flow.utility_company.trim() || flow.revisao_distribuidora_pendente) {
    return { selected: false, note: "Confira a distribuidora da fatura e confirme a escolha no projeto." };
  }

  // A escolha da distribuidora independe da prontidão para protocolo.
  if (status === "estacionado") {
    return { selected: true, note: "Módulo em estudo. O dossiê ainda não está pronto para protocolo." };
  }
  const code = flow.honest_status?.codigo;
  const study = code === "estudo_exportavel" || code === "exportacao_bloqueada";
  return {
    selected: status === "referencia" || status === "ativo_sp",
    note: study ? "Projeto em estudo. O dossiê ainda não está pronto para protocolo." : null,
  };
}
