import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FilePenLine,
  Send,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-[var(--radius-stamp)] border px-2.5 py-0.5 text-xs font-semibold leading-snug transition-colors",
  {
    variants: {
      variant: {
        default: "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)]",
        navy: "border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]",
        amber: "border-[var(--amber-border)] bg-[var(--amber-bg)] text-[var(--amber-700)]",
        emerald: "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]",
        outline: "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-muted)]",
        destructive: "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export type StampStatus =
  | "rascunho"
  | "em_revisao"
  | "pronto"
  | "protocolado"
  | "pendencia"
  | "bloqueado"
  | "oficial";

const STAMP_CONFIG: Record<
  StampStatus,
  {
    label: string;
    variant: NonNullable<BadgeProps["variant"]>;
    Icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  }
> = {
  rascunho: { label: "Rascunho", variant: "outline", Icon: FilePenLine },
  em_revisao: { label: "Em revisão", variant: "amber", Icon: Clock },
  pronto: { label: "Pronto para protocolo", variant: "emerald", Icon: CheckCircle2 },
  protocolado: { label: "Protocolado", variant: "navy", Icon: Send },
  pendencia: { label: "Pendência", variant: "amber", Icon: AlertTriangle },
  bloqueado: { label: "Bloqueado", variant: "destructive", Icon: ShieldAlert },
  oficial: { label: "Oficial", variant: "emerald", Icon: ShieldCheck },
};

export interface StampProps extends React.HTMLAttributes<HTMLSpanElement> {
  status: StampStatus;
  label?: string;
  mono?: boolean;
}

/** Carimbo técnico de estado: sempre combina ícone, borda cheia e texto (nunca só cor). */
function Stamp({ status, label, mono = false, className, ...props }: StampProps) {
  const { label: defaultLabel, variant, Icon } = STAMP_CONFIG[status];
  return (
    <span
      className={cn(
        badgeVariants({ variant }),
        "whitespace-nowrap border font-semibold tracking-[0.01em]",
        status === "bloqueado" && "border-[var(--danger)] border-dashed",
        mono && "font-mono text-[11.5px]",
        className,
      )}
      {...props}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden={true} />
      <span>{label ?? defaultLabel}</span>
    </span>
  );
}

export { Badge, badgeVariants, Stamp };
