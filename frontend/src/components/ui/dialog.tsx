"use client";

import * as React from "react";
import { X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const CLOSE_MS = 150;

export interface DialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  children: React.ReactNode;
  /** Classe de largura e altura do painel (ex.: max-w-lg). */
  className?: string;
  /** ID do elemento de título para aria-labelledby. */
  labelledBy?: string;
  /** Rótulo fallback caso não haja DialogTitle vinculado. */
  ariaLabel?: string;
}

export function Dialog({
  open,
  onOpenChange,
  children,
  className,
  labelledBy,
  ariaLabel,
}: DialogProps) {
  const ref = React.useRef<HTMLDialogElement>(null);
  const triggerRef = React.useRef<HTMLElement | null>(null);
  const closeTimerRef = React.useRef<number | null>(null);

  const runAnimatedClose = React.useCallback(
    (notify: boolean) => {
      const el = ref.current;
      if (!el || !el.open) {
        if (notify) onOpenChange(false);
        return;
      }

      const prefersReduced =
        typeof window !== "undefined" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;

      if (prefersReduced) {
        el.classList.remove("is-closing");
        el.close();
        triggerRef.current?.focus();
        if (notify) onOpenChange(false);
        return;
      }

      if (el.classList.contains("is-closing")) return;
      el.classList.add("is-closing");
      if (closeTimerRef.current) window.clearTimeout(closeTimerRef.current);
      closeTimerRef.current = window.setTimeout(() => {
        el.classList.remove("is-closing");
        if (el.open) el.close();
        triggerRef.current?.focus();
        if (notify) onOpenChange(false);
      }, CLOSE_MS);
    },
    [onOpenChange],
  );

  React.useEffect(() => {
    const el = ref.current;
    if (!el) return;

    if (open) {
      if (closeTimerRef.current) {
        window.clearTimeout(closeTimerRef.current);
        closeTimerRef.current = null;
      }
      el.classList.remove("is-closing");
      if (!el.open) {
        triggerRef.current =
          document.activeElement instanceof HTMLElement ? document.activeElement : null;
        el.showModal();
      }
    } else if (el.open) {
      runAnimatedClose(false);
    }
  }, [open, runAnimatedClose]);

  React.useEffect(() => {
    return () => {
      if (closeTimerRef.current) window.clearTimeout(closeTimerRef.current);
    };
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby={labelledBy}
      aria-label={!labelledBy ? ariaLabel : undefined}
      className={cn(
        "t-dialog surface-glass-dialog w-[min(560px,94vw)] max-h-[92dvh] max-w-none",
        className,
        "[&:not([open])]:hidden [&:not([open])]:pointer-events-none",
      )}
      onCancel={(e) => {
        e.preventDefault();
        runAnimatedClose(true);
      }}
      onClick={(e) => {
        if (e.target === ref.current) {
          runAnimatedClose(true);
        }
      }}
    >
      {children}
    </dialog>
  );
}

export function DialogHeader({
  className,
  onClose,
  children,
}: {
  className?: string;
  onClose?: () => void;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "flex shrink-0 items-start justify-between gap-4 border-b border-[var(--border)] px-6 py-4",
        className,
      )}
    >
      <div className="min-w-0 space-y-1">{children}</div>
      {onClose && (
        <button
          type="button"
          onClick={onClose}
          aria-label="Fechar"
          className="app-focus -mr-2 -mt-1 grid h-11 w-11 shrink-0 cursor-pointer place-items-center rounded-[var(--radius-pill)] text-[var(--ink-muted)] transition-colors duration-[var(--duration-quick)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

export function DialogTitle({
  id,
  className,
  children,
}: {
  id?: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <h2
      id={id}
      className={cn(
        "font-sans text-lg font-bold leading-snug tracking-[-0.02em] text-[var(--ink)]",
        className,
      )}
    >
      {children}
    </h2>
  );
}

export function DialogDescription({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return <p className={cn("text-sm leading-relaxed text-[var(--ink-muted)]", className)}>{children}</p>;
}

export function DialogBody({
  className,
  tabIndex,
  ariaLabel,
  children,
}: {
  className?: string;
  tabIndex?: number;
  ariaLabel?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      tabIndex={tabIndex}
      role={ariaLabel ? "region" : undefined}
      aria-label={ariaLabel}
      className={cn(
        "min-h-0 flex-1 overflow-y-auto px-6 py-5",
        tabIndex !== undefined && "app-focus",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function DialogFooter({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "flex shrink-0 flex-wrap items-center justify-end gap-2.5 border-t border-[var(--border)] bg-[var(--surface-subtle)]/65 px-6 py-4",
        className,
      )}
    >
      {children}
    </div>
  );
}

/** Enter confirma só ação segura: nunca destrutiva, carregando ou sobre controle que já trata a tecla. */
export function shouldConfirmOnEnter(event: {
  key: string;
  destructive?: boolean;
  loading?: boolean;
  targetTagName?: string;
}): boolean {
  if (event.key !== "Enter" || event.destructive || event.loading) return false;
  return !["BUTTON", "INPUT", "TEXTAREA", "SELECT", "A"].includes(
    (event.targetTagName ?? "").toUpperCase(),
  );
}

export interface ConfirmDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: React.ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  loading?: boolean;
  onConfirm: () => void;
}

export function ConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel = "Confirmar",
  cancelLabel = "Cancelar",
  destructive = false,
  loading = false,
  onConfirm,
}: ConfirmDialogProps) {
  const titleId = React.useId();

  return (
    <Dialog open={open} onOpenChange={onOpenChange} labelledBy={titleId} className="w-[min(460px,94vw)]">
      <div
        onKeyDown={(event) => {
          if (
            shouldConfirmOnEnter({
              key: event.key,
              destructive,
              loading,
              targetTagName: (event.target as HTMLElement).tagName,
            })
          ) {
            event.preventDefault();
            onConfirm();
          }
        }}
      >
      <DialogHeader onClose={() => onOpenChange(false)}>
        <DialogTitle id={titleId}>{title}</DialogTitle>
        <DialogDescription>{description}</DialogDescription>
      </DialogHeader>
      <DialogFooter>
        <Button type="button" variant="outline" autoFocus={destructive} onClick={() => onOpenChange(false)} disabled={loading}>
          {cancelLabel}
        </Button>
        <Button
          type="button"
          variant={destructive ? "destructive" : "navy"}
          loading={loading}
          autoFocus={!destructive}
          onClick={onConfirm}
        >
          {confirmLabel}
        </Button>
      </DialogFooter>
      </div>
    </Dialog>
  );
}
