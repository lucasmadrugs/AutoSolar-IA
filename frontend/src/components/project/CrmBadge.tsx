import { Badge } from "@/components/ui/badge";
import type { CrmStage } from "@/lib/types";

export function CrmBadge({ stage = "Dimensionado" }: { stage: CrmStage }) {
  const variant = ["Dimensionado", "Instalado", "Concluído"].includes(stage) ? "emerald" : "amber";
  return (
    <Badge variant={variant} title="Etapa atual do acompanhamento">
      {stage}
    </Badge>
  );
}
