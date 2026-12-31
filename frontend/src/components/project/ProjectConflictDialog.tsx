"use client";

import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, Copy, RefreshCw, Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ConflictResolutionHandlers } from "@/hooks/useProjectAutosave";
import {
  fieldLabelPtBr,
  formatConflictValue,
  formatSavedTimeSP,
  getNestedFieldValue,
  resolveConflictValues,
} from "@/lib/projectAutosave";

interface ProjectConflictDialogProps {
  handler: ConflictResolutionHandlers | null;
  onDuplicateProject: () => Promise<void>;
}

export function ProjectConflictDialog({
  handler,
  onDuplicateProject,
}: ProjectConflictDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const triggerRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const el = dialogRef.current;
    if (!el) return;
    if (handler) {
      if (!el.open) {
        triggerRef.current =
          document.activeElement instanceof HTMLElement ? document.activeElement : null;
        el.showModal();
      }
    } else if (el.open) {
      el.close();
      const trigger = triggerRef.current;
      triggerRef.current = null;
      if (trigger && trigger.isConnected) {
        trigger.focus();
      }
    }
  }, [handler]);

  if (!handler) {
    return <dialog ref={dialogRef} className="hidden" aria-hidden="true" />;
  }

  const contentKey = `${handler.sectionId}:${handler.conflict.versao_base}:${handler.conflict.versao_atual}`;

  return (
    <dialog
      ref={dialogRef}
      id="project-conflict-dialog"
      aria-labelledby="project-conflict-title"
      aria-describedby="project-conflict-desc"
      onCancel={(e) => e.preventDefault()}
      style={{ overscrollBehavior: "contain" }}
      className="m-auto max-h-[92dvh] w-[min(672px,94vw)] overflow-y-auto rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-0 text-[var(--ink)] shadow-2xl backdrop:bg-black/60 backdrop:overscroll-contain"
    >
      <ProjectConflictDialogContent
        key={contentKey}
        handler={handler}
        onDuplicateProject={onDuplicateProject}
      />
    </dialog>
  );
}

function ProjectConflictDialogContent({
  handler,
  onDuplicateProject,
}: {
  handler: ConflictResolutionHandlers;
  onDuplicateProject: () => Promise<void>;
}) {
  const [choices, setChoices] = useState<Record<string, "mine" | "server">>({});
  const [confirmReload, setConfirmReload] = useState(false);
  const [busy, setBusy] = useState<"reapply" | "duplicate" | "reload" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const cancelReloadRef = useRef<HTMLButtonElement | null>(null);
  const reloadBtnRef = useRef<HTMLButtonElement | null>(null);
  const wasConfirmingReloadRef = useRef(false);

  useEffect(() => {
    if (confirmReload) {
      wasConfirmingReloadRef.current = true;
      cancelReloadRef.current?.focus();
    } else if (wasConfirmingReloadRef.current) {
      wasConfirmingReloadRef.current = false;
      reloadBtnRef.current?.focus();
    }
  }, [confirmReload]);

  const { conflict, localSnapshot } = handler;
  const overlapping = conflict.campos_em_conflito || [];
  const hasOverlap = overlapping.length > 0;
  const canReapply = hasOverlap || conflict.pode_reaplicar_automaticamente;
  const savedTime = formatSavedTimeSP(conflict.updated_at);

  async function handleReapply() {
    if (!canReapply) return;
    setBusy("reapply");
    setError(null);
    try {
      const merged = hasOverlap
        ? resolveConflictValues(localSnapshot, conflict, choices)
        : localSnapshot;
      await handler.onApplyResolved(merged, conflict.versao_atual);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível reaplicar sua alteração.");
    } finally {
      setBusy(null);
    }
  }

  async function handleDuplicate() {
    setBusy("duplicate");
    setError(null);
    try {
      await onDuplicateProject();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível duplicar o projeto.");
    } finally {
      setBusy(null);
    }
  }

  async function handleConfirmReload() {
    if (!handler) return;
    setBusy("reload");
    setError(null);
    try {
      await handler.onReloadSection();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível recarregar a versão nova.");
    } finally {
      setBusy(null);
    }
  }

  return (
      <div className="space-y-4 p-6">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--danger-border)]/50 bg-[var(--danger-bg)] text-[var(--danger-icon)]">
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <h2 id="project-conflict-title" className="text-lg font-bold text-[var(--ink)]">
              Conflito de edição detectado
            </h2>
            <p id="project-conflict-desc" className="mt-1 text-sm text-[var(--ink-muted)]">
              <strong>{conflict.updated_by_name}</strong> salvou a versão{" "}
              <span className="font-mono font-semibold">v{conflict.versao_atual}</span>
              {savedTime ? ` às ${savedTime}` : ""} na seção{" "}
              <strong>{conflict.secao_alterada_label}</strong> enquanto você editava a versão{" "}
              <span className="font-mono">v{conflict.versao_base}</span>.
            </p>
            <p className="mt-1 text-xs text-[var(--ink-muted)]">
              Suas alterações locais foram preservadas na tela. Nada foi sobrescrito.
            </p>
          </div>
        </div>

        {!hasOverlap && conflict.pode_reaplicar_automaticamente ? (
          <div className="rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)] p-3.5 text-sm text-[var(--success-text)]">
            As alterações foram feitas em <strong>campos diferentes</strong>. Você pode reaplicar sua
            alteração com segurança sobre a versão atual (v{conflict.versao_atual}).
          </div>
        ) : !hasOverlap && !conflict.pode_reaplicar_automaticamente ? (
          <div className="rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-3.5 text-sm text-[var(--warning-text)]">
            Muitas alterações ocorreram desde a sua versão base (
            <span className="font-mono">v{conflict.versao_base}</span> →{" "}
            <span className="font-mono">v{conflict.versao_atual}</span>), então não é seguro reaplicar
            automaticamente sem risco de sobrescrita. Escolha{" "}
            <strong>Recarregar versão nova</strong> ou{" "}
            <strong>Duplicar projeto com minha versão</strong>.
          </div>
        ) : (
          <div className="space-y-3 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)]/70 p-4">
            <p className="text-sm font-semibold text-[var(--warning-text)]">
              Os mesmos campos foram alterados nas duas sessões. Escolha qual valor manter em cada campo:
            </p>
            <div className="max-h-72 space-y-3 overflow-y-auto pr-1">
              {overlapping.map((fieldKey) => {
                const selected = choices[fieldKey] ?? "server";
                const serverVal = formatConflictValue(conflict.valores_atuais_conflitantes?.[fieldKey]);
                const myVal = formatConflictValue(getNestedFieldValue(localSnapshot, fieldKey));
                return (
                  <fieldset
                    key={fieldKey}
                    className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3"
                  >
                    <legend className="px-1 text-xs font-bold uppercase tracking-wide text-[var(--ink-muted)]">
                      {fieldLabelPtBr(fieldKey)}
                    </legend>
                    <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-[var(--border)] p-2.5 text-xs focus-within:outline-[3px] focus-within:outline-offset-2 focus-within:outline-[var(--focus-ring)] has-[:checked]:border-[var(--active-border)] has-[:checked]:bg-[var(--surface-subtle)]">
                        <input
                          type="radio"
                          name={`conflict-${fieldKey}`}
                          checked={selected === "server"}
                          onChange={() => setChoices((prev) => ({ ...prev, [fieldKey]: "server" }))}
                          className="mt-0.5"
                        />
                        <span className="min-w-0">
                          <span className="block font-semibold text-[var(--ink)]">
                            Manter atual (v{conflict.versao_atual})
                          </span>
                          <span className="mt-0.5 block break-words font-mono text-[11px] text-[var(--ink-muted)]">
                            {serverVal}
                          </span>
                        </span>
                      </label>
                      <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-[var(--border)] p-2.5 text-xs focus-within:outline-[3px] focus-within:outline-offset-2 focus-within:outline-[var(--focus-ring)] has-[:checked]:border-[var(--amber-500)] has-[:checked]:bg-[var(--amber-bg)]">
                        <input
                          type="radio"
                          name={`conflict-${fieldKey}`}
                          checked={selected === "mine"}
                          onChange={() => setChoices((prev) => ({ ...prev, [fieldKey]: "mine" }))}
                          className="mt-0.5"
                        />
                        <span className="min-w-0">
                          <span className="block font-semibold text-[var(--ink)]">
                            Usar minha alteração
                          </span>
                          <span className="mt-0.5 block break-words font-mono text-[11px] text-[var(--ink-muted)]">
                            {myVal}
                          </span>
                        </span>
                      </label>
                    </div>
                  </fieldset>
                );
              })}
            </div>
          </div>
        )}

        {error && (
          <p role="alert" className="rounded-lg border border-[var(--danger-border)] bg-[var(--danger-bg)] px-3 py-2 text-xs font-medium text-[var(--danger-text)]">
            {error}
          </p>
        )}

        {confirmReload && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--danger-border)] bg-[var(--danger-bg)] p-3 text-xs text-[var(--danger-text)]"
          >
            <span>
              Descartar suas alterações locais e carregar a versão <strong>v{conflict.versao_atual}</strong>?
            </span>
            <div className="flex flex-wrap gap-2">
              <Button
                ref={cancelReloadRef}
                type="button"
                variant="outline"
                size="sm"
                className="min-h-11 sm:min-h-9"
                onClick={() => setConfirmReload(false)}
                disabled={busy !== null}
              >
                Cancelar
              </Button>
              <Button
                id="btn-conflict-confirm-reload"
                type="button"
                variant="destructive"
                size="sm"
                className="min-h-11 sm:min-h-9"
                loading={busy === "reload"}
                onClick={handleConfirmReload}
              >
                Confirmar e recarregar
              </Button>
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-4">
          <div className="flex flex-wrap gap-2">
            <Button
              ref={reloadBtnRef}
              id="btn-conflict-reload"
              type="button"
              variant="outline"
              className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
              disabled={busy !== null}
              onClick={() => setConfirmReload(true)}
            >
              <RefreshCw className="h-4 w-4 shrink-0" aria-hidden="true" />
              Recarregar versão nova
            </Button>
            <Button
              id="btn-conflict-duplicate"
              type="button"
              variant="outline"
              className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
              loading={busy === "duplicate"}
              disabled={busy !== null && busy !== "duplicate"}
              onClick={handleDuplicate}
            >
              <Copy className="h-4 w-4 shrink-0" aria-hidden="true" />
              Duplicar projeto com minha versão
            </Button>
          </div>
          {canReapply && (
            <Button
              id="btn-conflict-reapply"
              type="button"
              variant="navy"
              className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
              autoFocus
              loading={busy === "reapply"}
              disabled={busy !== null && busy !== "reapply"}
              onClick={handleReapply}
            >
              <Check className="h-4 w-4 shrink-0 text-[var(--amber-500)]" aria-hidden="true" />
              {hasOverlap
                ? `Aplicar escolhas na v${conflict.versao_atual}`
                : "Reaplicar minha alteração"}
            </Button>
          )}
        </div>
      </div>
  );
}
