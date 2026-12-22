import type { ComponentType } from "react";
import {
  BadgeCheck,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  CreditCard,
  FileSignature,
  PhoneCall,
  Wrench,
} from "lucide-react";

import { Badge, type BadgeProps } from "@/components/ui/badge";
import type { CrmStage } from "@/lib/types";

const STAGE_META: Record<
  CrmStage,
  {
    variant: NonNullable<BadgeProps["variant"]>;
    Icon: ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  }
> = {
  Dimensionado: { variant: "outline", Icon: ClipboardList },
  Contato: { variant: "default", Icon: PhoneCall },
  Aceite: { variant: "amber", Icon: BadgeCheck },
  Contrato: { variant: "amber", Icon: FileSignature },
  Pagamento: { variant: "emerald", Icon: CreditCard },
  "Instalação Agendada": { variant: "amber", Icon: CalendarClock },
  Instalado: { variant: "emerald", Icon: Wrench },
  Concluído: { variant: "navy", Icon: CheckCircle2 },
};

export function CrmBadge({ stage = "Dimensionado" }: { stage: CrmStage }) {
  const { variant, Icon } = STAGE_META[stage] ?? STAGE_META.Dimensionado;
  return (
    <Badge
      variant={variant}
      title="Etapa atual do acompanhamento"
      className="whitespace-nowrap"
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden={true} />
      <span>{stage}</span>
    </Badge>
  );
}
