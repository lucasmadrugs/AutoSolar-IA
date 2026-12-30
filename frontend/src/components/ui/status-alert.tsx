import * as React from "react";
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from "lucide-react";

import { cn } from "@/lib/utils";

export type AlertSeverity = "blocking" | "warning" | "info" | "success";

export interface StatusAlertProps extends Omit<React.HTMLAttributes<HTMLDivElement>, "title"> {
  severity: AlertSeverity;
  title: string;
  description?: React.ReactNode;
  /** Referência normativa ou regra técnica (exibida em mono). */
  normRef?: string;
  /** Sobrescreve o selo curto de severidade. */
  severityLabel?: string;
  action?: React.ReactNode;
}

const ALERT_CONFIG: Record<
  AlertSeverity,
  {
    role: "alert" | "status";
    label: string;
    containerClass: string;
    badgeClass: string;
    iconClass: string;
    Icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  }
> = {
  blocking: {
    role: "alert",
    label: "Bloqueante",
    containerClass: "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
    badgeClass: "border-[var(--danger-border)] border-dashed bg-[var(--surface)] text-[var(--danger-text)]",
    iconClass: "text-[var(--danger-icon)]",
    Icon: ShieldAlert,
  },
  warning: {
    role: "status",
    label: "Aviso",
    containerClass: "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
    badgeClass: "border-[var(--warning-border)] bg-[var(--surface)] text-[var(--warning-text)]",
    iconClass: "text-[var(--warning-icon)]",
    Icon: AlertTriangle,
  },
  info: {
    role: "status",
    label: "Nota técnica",
    containerClass: "border-[var(--line)] bg-[var(--surface-subtle)] text-[var(--ink)]",
    badgeClass: "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-muted)]",
    iconClass: "text-[var(--link)]",
    Icon: Info,
  },
  success: {
    role: "status",
    label: "Conferido",
    containerClass: "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]",
    badgeClass: "border-[var(--success-border)] bg-[var(--surface)] text-[var(--success-text)]",
    iconClass: "text-[var(--success-icon)]",
    Icon: CheckCircle2,
  },
};

/**
 * Alerta técnico com borda completa, ícone e rótulo explícito.
 * Distingue erro bloqueante (borda tracejada + ShieldAlert + role="alert") de aviso sem depender só de cor.
 */
export function StatusAlert({
  severity,
  title,
  description,
  normRef,
  severityLabel,
  action,
  className,
  ...props
}: StatusAlertProps) {
  const { role, label, containerClass, badgeClass, iconClass, Icon } = ALERT_CONFIG[severity];

  return (
    <div
      role={role}
      className={cn(
        "flex flex-col gap-3 rounded-[var(--radius-sheet)] border p-4 sm:flex-row sm:items-start sm:justify-between",
        containerClass,
        className,
      )}
      {...props}
    >
      <div className="flex min-w-0 items-start gap-3">
        <Icon className={cn("mt-0.5 h-5 w-5 shrink-0", iconClass)} aria-hidden={true} />
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={cn(
                "inline-flex items-center rounded-[var(--radius-stamp)] border px-2 py-0.5 text-[11px] font-semibold leading-none",
                badgeClass,
              )}
            >
              {severityLabel ?? label}
            </span>
            <p className="text-sm font-semibold leading-snug text-[var(--ink)]">{title}</p>
          </div>
          {description && (
            <div className="text-xs leading-relaxed text-[var(--ink)]/85">{description}</div>
          )}
          {normRef && (
            <p className="font-mono text-[11.5px] font-medium text-[var(--ink-muted)]">
              Ref.: {normRef}
            </p>
          )}
        </div>
      </div>
      {action && <div className="shrink-0 sm:self-center">{action}</div>}
    </div>
  );
}
