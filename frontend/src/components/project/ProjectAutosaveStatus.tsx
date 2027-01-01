"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, CloudOff, Loader2, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatAutosaveStatusLabel, type AutosavePhase } from "@/lib/projectAutosave";
import { cn } from "@/lib/utils";

interface ProjectAutosaveStatusProps {
  phase: AutosavePhase;
  lastSavedAt: Date | null;
  errorMessage?: string | null;
  versao: number;
  statusId?: string;
  onRetry?: () => void;
  onOpenConflict?: () => void;
}

export function ProjectAutosaveStatus({
  phase,
  lastSavedAt,
  errorMessage,
  versao,
  statusId = "project-autosave-status",
  onRetry,
  onOpenConflict,
}: ProjectAutosaveStatusProps) {
  const label = formatAutosaveStatusLabel(phase, lastSavedAt);
  const isAlert = phase === "offline_retrying" || phase === "conflict" || phase === "error";

  return (
    <div className="flex flex-wrap items-center gap-2">
      <span
        id={statusId}
        role={isAlert ? "alert" : "status"}
        aria-live={isAlert ? "assertive" : "polite"}
        aria-atomic="true"
        title={errorMessage || `Versão atual do projeto: v${versao}`}
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors",
          phase === "saved" && "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]",
          phase === "idle" && "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
          phase === "dirty" && "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
          phase === "saving" && "border-[var(--info-border)] bg-[var(--info-bg)] text-[var(--info-text)]",
          phase === "offline_retrying" && "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
          (phase === "conflict" || phase === "error") && "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
        )}
      >
        {phase === "saving" && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
        {(phase === "saved" || phase === "idle") && (
          <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success-icon)]" aria-hidden="true" />
        )}
        {phase === "offline_retrying" && <CloudOff className="h-3.5 w-3.5 text-[var(--warning-icon)]" aria-hidden="true" />}
        {(phase === "conflict" || phase === "error") && (
          <AlertTriangle className="h-3.5 w-3.5 text-[var(--danger-icon)]" aria-hidden="true" />
        )}
        <span>{label}</span>
        {errorMessage && <span className="sr-only"> — {errorMessage}</span>}
        <span className="font-mono text-[10px]">v{versao}</span>
      </span>

      {phase === "offline_retrying" && onRetry && (
        <Button type="button" variant="outline" size="sm" className="min-h-11 px-2.5 text-xs sm:min-h-9" onClick={onRetry}>
          <RefreshCw className="h-3 w-3" aria-hidden="true" />
          Tentar agora
        </Button>
      )}
      {phase === "conflict" && onOpenConflict && (
        <Button type="button" variant="outline" size="sm" className="min-h-11 border-[var(--danger-border)] px-2.5 text-xs text-[var(--danger-text)] hover:bg-[var(--danger-bg)] sm:min-h-9" onClick={onOpenConflict}>
          Resolver conflito
        </Button>
      )}
    </div>
  );
}
