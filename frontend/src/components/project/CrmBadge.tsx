import { Badge } from "@/components/ui/badge";
import type { CrmStage } from "@/lib/types";

export function CrmBadge({ stage = "Dimensionado" }: { stage: CrmStage }) {
  const variant = stage === "Instalação Agendada"
    ? "amber"
    : ["Dimensionado", "Instalado", "Concluído"].includes(stage)
      ? "emerald"
      : "default";
  return <Badge variant={variant}>{stage}</Badge>;
}
