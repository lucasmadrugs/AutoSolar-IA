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
  onRetry?: () => void;
  onOpenConflict?: () => void;
}

export function ProjectAutosaveStatus({
  phase,
  lastSavedAt,
  errorMessage,
  versao,
  onRetry,
  onOpenConflict,
}: ProjectAutosaveStatusProps) {
  const label = formatAutosaveStatusLabel(phase, lastSavedAt);
  const isAlert = phase === "offline_retrying" || phase === "conflict" || phase === "error";

  return (
    <div className="flex flex-wrap items-center gap-2">
      <span
        id="project-autosave-status"
        role={isAlert ? "alert" : "status"}
        aria-live={isAlert ? "assertive" : "polite"}
        aria-atomic="true"
        title={errorMessage || `Versão atual do projeto: v${versao}`}
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors",
          phase === "saved" && "border-emerald-200 bg-emerald-50 text-emerald-800",
          phase === "idle" && "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
          phase === "dirty" && "border-amber-200 bg-amber-50 text-amber-900",
          phase === "saving" && "border-sky-200 bg-sky-50 text-sky-900",
          phase === "offline_retrying" && "border-amber-300 bg-amber-50 text-amber-950",
          (phase === "conflict" || phase === "error") && "border-red-300 bg-red-50 text-red-900",
        )}
      >
        {phase === "saving" && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
        {(phase === "saved" || phase === "idle") && (
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
        )}
        {phase === "offline_retrying" && <CloudOff className="h-3.5 w-3.5 text-amber-700" aria-hidden="true" />}
        {(phase === "conflict" || phase === "error") && (
          <AlertTriangle className="h-3.5 w-3.5 text-red-700" aria-hidden="true" />
        )}
        <span>{label}</span>
        <span className="font-mono text-[10px] opacity-75">v{versao}</span>
      </span>

      {phase === "offline_retrying" && onRetry && (
        <Button type="button" variant="outline" size="sm" className="h-7 px-2 text-xs" onClick={onRetry}>
          <RefreshCw className="h-3 w-3" aria-hidden="true" />
          Tentar agora
        </Button>
      )}
      {phase === "conflict" && onOpenConflict && (
        <Button type="button" variant="outline" size="sm" className="h-7 border-red-300 px-2 text-xs text-red-800 hover:bg-red-50" onClick={onOpenConflict}>
          Resolver conflito
        </Button>
      )}
    </div>
  );
}
