"use client";

import React from "react";
import { AlertCircle, CheckCircle2, Lock, ArrowDownRight } from "lucide-react";

import { ProjectAutosaveStatus } from "@/components/project/ProjectAutosaveStatus";
import { Button } from "@/components/ui/button";
import type { DocumentMissingField } from "@/lib/documentEditorRules";
import type { AutosavePhase } from "@/lib/projectAutosave";

export interface DocumentAutosaveSnapshot {
  phase: AutosavePhase;
  lastSavedAt: Date | null;
  errorMessage?: string | null;
  versao: number;
  onRetry?: () => void;
}

interface DocumentMissingFieldsBarProps {
  missing: DocumentMissingField[];
  exportBlockError: string | null;
  autosave: DocumentAutosaveSnapshot;
  autosaveStatusId?: string;
  onFocusField: (inputId: string) => void;
  liveAnnouncement: string;
  officialLocked?: boolean;
  officialNotice?: string;
}

export function DocumentMissingFieldsBar({
  missing,
  exportBlockError,
  autosave,
  autosaveStatusId = "document-editor-autosave-status",
  onFocusField,
  liveAnnouncement,
  officialLocked = false,
  officialNotice,
}: DocumentMissingFieldsBarProps) {
  const navigableMissing = missing.filter((item) => Boolean(item.inputId));

  return (
    <div className="space-y-2.5 border-b border-[var(--border)] bg-[var(--surface)] px-4 py-3 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {missing.length > 0 ? (
            <span className="inline-flex items-center gap-1.5 rounded border border-[var(--warning-border)] bg-[var(--warning-bg)] px-2.5 py-1 text-xs font-semibold text-[var(--warning-text)]">
              <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              {missing.length} {missing.length === 1 ? "campo pendente" : "campos pendentes"}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded border border-[var(--success-border)] bg-[var(--success-bg)] px-2.5 py-1 text-xs font-semibold text-[var(--success-text)]">
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              Campos obrigatórios preenchidos
            </span>
          )}

          {officialLocked && (
            <span className="inline-flex items-center gap-1.5 rounded border border-[var(--border)] bg-[var(--surface-subtle)] px-2.5 py-1 text-xs font-semibold text-[var(--ink)]">
              <Lock className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" aria-hidden="true" />
              Modelo oficial · somente caixas mapeadas
            </span>
          )}

          {navigableMissing.length > 0 && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => onFocusField(navigableMissing[0].inputId)}
              className="min-h-11 text-xs sm:min-h-8"
            >
              Próximo campo faltante
              <ArrowDownRight className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            </Button>
          )}
        </div>

        <ProjectAutosaveStatus
          statusId={autosaveStatusId}
          phase={autosave.phase}
          lastSavedAt={autosave.lastSavedAt}
          errorMessage={autosave.errorMessage}
          versao={autosave.versao}
          onRetry={autosave.onRetry}
        />
      </div>

      {officialNotice && (
        <p className="m-0 rounded border border-[var(--border)] bg-[var(--surface-subtle)] px-3 py-2 text-[11.5px] leading-snug text-[var(--ink-muted)]">
          <strong className="text-[var(--ink)]">Modelos oficiais intocáveis:</strong>{" "}
          {officialNotice}
        </p>
      )}

      {missing.length > 0 && (
        <div
          aria-label="Atalhos para campos pendentes"
          className="flex flex-wrap gap-1.5"
        >
          {missing.map((item) =>
            item.inputId ? (
              <button
                key={item.id}
                type="button"
                aria-label={`Ir para campo faltante: ${item.label}`}
                onClick={() => onFocusField(item.inputId)}
                className="app-focus inline-flex min-h-11 cursor-pointer items-center gap-1 rounded border border-[var(--warning-border)] bg-[var(--warning-bg)] px-2.5 py-1 text-left text-xs font-semibold text-[var(--warning-text)] hover:underline sm:min-h-8"
              >
                {item.label}
              </button>
            ) : (
              <span
                key={item.id}
                className="inline-flex min-h-8 items-center rounded border border-[var(--danger-border)] bg-[var(--danger-bg)] px-2.5 py-1 text-xs font-semibold text-[var(--danger-text)]"
              >
                {item.label}
              </span>
            ),
          )}
        </div>
      )}

      {exportBlockError && (
        <div
          role="alert"
          className="rounded border border-[var(--danger-border)] bg-[var(--danger-bg)] px-3 py-2 text-xs font-semibold text-[var(--danger-text)]"
        >
          {exportBlockError}
        </div>
      )}

      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {liveAnnouncement}
      </div>
    </div>
  );
}
