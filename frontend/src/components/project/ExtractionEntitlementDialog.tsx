"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ShieldCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { registerFreeProjectConfirmer } from "@/lib/api";
import type { FreeProjectConfirmationDetail } from "@/lib/types";

export function ExtractionEntitlementDialog({ projectCode }: { projectCode: string }) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const triggerRef = useRef<HTMLElement | null>(null);
  const resolverRef = useRef<((confirmed: boolean) => void) | null>(null);
  const [promptDetail, setPromptDetail] = useState<FreeProjectConfirmationDetail | null>(null);

  const settle = useCallback((confirmed: boolean) => {
    const resolve = resolverRef.current;
    resolverRef.current = null;
    dialogRef.current?.close();
    const trigger = triggerRef.current;
    triggerRef.current = null;
    setPromptDetail(null);
    resolve?.(confirmed);
    if (trigger && trigger.isConnected) {
      trigger.focus();
    }
  }, []);

  useEffect(() => {
    const unregister = registerFreeProjectConfirmer(
      (detail) =>
        new Promise<boolean>((resolve) => {
          if (resolverRef.current) {
            resolverRef.current(false);
          }
          resolverRef.current = resolve;
          triggerRef.current =
            document.activeElement instanceof HTMLElement ? document.activeElement : null;
          setPromptDetail(detail);
        }),
    );
    return () => {
      unregister();
      if (resolverRef.current) {
        resolverRef.current(false);
        resolverRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (promptDetail && !dialog.open) {
      if (!triggerRef.current && document.activeElement instanceof HTMLElement) {
        triggerRef.current = document.activeElement;
      }
      dialog.showModal();
    } else if (!promptDetail && dialog.open) {
      dialog.close();
      const trigger = triggerRef.current;
      triggerRef.current = null;
      if (trigger && trigger.isConnected) {
        trigger.focus();
      }
    }
  }, [promptDetail]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="free-project-dialog-title"
      aria-describedby="free-project-dialog-desc"
      onCancel={(event) => {
        event.preventDefault();
        settle(false);
      }}
      className="surface-glass-dialog m-auto max-h-[92dvh] w-[min(92vw,32rem)] overflow-y-auto rounded-[var(--radius-chrome-md)] p-0 text-[var(--ink)]"
    >
      {promptDetail && (
        <div className="space-y-4 p-6">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-[var(--amber-500)]/30 bg-[var(--amber-bg)] text-[var(--amber-700)]">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <h2 id="free-project-dialog-title" className="text-base font-bold leading-snug">
                {promptDetail.is_extra_free_project
                  ? "Usar projeto grátis extra neste projeto?"
                  : "Usar seu primeiro projeto grátis aqui?"}
              </h2>
              <p className="font-mono text-xs text-[var(--ink-muted)]">Projeto {projectCode}</p>
            </div>
          </div>

          <p id="free-project-dialog-desc" className="text-sm leading-relaxed text-[var(--ink-muted)]">
            {promptDetail.message}
          </p>

          <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3 text-xs leading-relaxed text-[var(--ink-muted)]">
            No projeto grátis, diagramas e documentos saem somente em PDF; DXF, Excel do memorial e
            modelos editáveis (.xlsx/.xlsm/.docx) ficam disponíveis nos projetos pagos ou mediante
            concessão do suporte. Depois do primeiro arquivo baixado, este projeto fica vinculado ao
            direito do seu CNPJ: corrigir e baixar novamente em PDF neste mesmo projeto continua
            livre. Outros projetos permanecem disponíveis como rascunho e prévia com marca
            d&apos;água.
          </div>

          <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
            <Button type="button" variant="outline" autoFocus onClick={() => settle(false)}>
              Agora não
            </Button>
            <Button type="button" variant="navy" onClick={() => settle(true)}>
              Confirmar e baixar
            </Button>
          </div>
        </div>
      )}
    </dialog>
  );
}
