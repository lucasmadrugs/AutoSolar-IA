"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, ListChecks, X } from "lucide-react";

import type {
  ChecklistItemStatus,
  DocumentChecklistEntry,
  DocumentsChecklistSummary,
} from "@/lib/documentsChecklist";
import { cn } from "@/lib/utils";

interface DocumentsChecklistSidebarProps {
  summary: DocumentsChecklistSummary;
  onSelectItem: (entry: DocumentChecklistEntry) => void;
}

const STATUS_META: Record<ChecklistItemStatus, { dot: string; label: string }> = {
  pronto: { dot: "bg-[var(--success-text)]", label: "Pronto" },
  pendente: { dot: "bg-[var(--amber-500)]", label: "Pendente" },
  nao_aplicavel: { dot: "bg-[var(--ink-subtle)]", label: "Não aplicável" },
};

function ChecklistItems({
  items,
  onSelect,
}: {
  items: DocumentChecklistEntry[];
  onSelect: (item: DocumentChecklistEntry) => void;
}) {
  return (
    <ul className="space-y-1">
      {items.map((item) => {
        const meta = STATUS_META[item.status];
        return (
          <li key={item.id}>
            <button
              type="button"
              onClick={() => onSelect(item)}
              title={`${item.label} — ${meta.label}`}
              className="app-focus flex min-h-11 w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-left text-xs transition-colors hover:bg-[var(--surface-subtle)] lg:min-h-9"
            >
              <span
                aria-hidden="true"
                className={cn("size-2 shrink-0 rounded-full", meta.dot)}
              />
              <span
                className={cn(
                  "min-w-0 flex-1 break-words leading-snug",
                  item.status === "nao_aplicavel"
                    ? "text-[var(--ink-muted)]"
                    : "font-medium text-[var(--ink)]",
                )}
              >
                {item.label}
              </span>
              <span className="sr-only"> — {meta.label}</span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

export function DocumentsChecklistSidebar({
  summary,
  onSelectItem,
}: DocumentsChecklistSidebarProps) {
  const [expanded, setExpanded] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const listId = useId();
  const mobileDialogId = useId();
  const mobileTitleId = useId();
  const mobileDialogRef = useRef<HTMLDivElement>(null);
  const mobileTriggerRef = useRef<HTMLButtonElement>(null);
  const mobileCloseRef = useRef<HTMLButtonElement>(null);
  const collapseBtnRef = useRef<HTMLButtonElement>(null);
  const expandBtnRef = useRef<HTMLButtonElement>(null);
  const toggleFocusPendingRef = useRef(false);
  const wasMobileOpenRef = useRef(false);
  const closedBySelectRef = useRef(false);

  useEffect(() => {
    if (!toggleFocusPendingRef.current) return;
    toggleFocusPendingRef.current = false;
    if (expanded) {
      collapseBtnRef.current?.focus();
    } else {
      expandBtnRef.current?.focus();
    }
  }, [expanded]);

  useEffect(() => {
    if (mobileOpen) {
      wasMobileOpenRef.current = true;
      closedBySelectRef.current = false;
      mobileCloseRef.current?.focus();
      const onKeyDown = (event: KeyboardEvent) => {
        if (event.key === "Escape") {
          event.preventDefault();
          setMobileOpen(false);
          return;
        }
        if (event.key === "Tab" && mobileDialogRef.current) {
          const focusables = Array.from(
            mobileDialogRef.current.querySelectorAll<HTMLElement>(
              'button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex="0"]',
            ),
          ).filter((el) => el.getAttribute("aria-hidden") !== "true");
          if (focusables.length === 0) return;
          const first = focusables[0];
          const last = focusables[focusables.length - 1];
          const active = document.activeElement as HTMLElement | null;
          if (event.shiftKey && (active === first || !mobileDialogRef.current.contains(active))) {
            event.preventDefault();
            last.focus();
          } else if (!event.shiftKey && (active === last || !mobileDialogRef.current.contains(active))) {
            event.preventDefault();
            first.focus();
          }
        }
      };
      document.addEventListener("keydown", onKeyDown);
      return () => document.removeEventListener("keydown", onKeyDown);
    }
    if (wasMobileOpenRef.current) {
      wasMobileOpenRef.current = false;
      if (!closedBySelectRef.current) {
        mobileTriggerRef.current?.focus();
      }
      closedBySelectRef.current = false;
    }
  }, [mobileOpen]);

  if (summary.items.length === 0) return null;

  function handleMobileSelect(item: DocumentChecklistEntry) {
    closedBySelectRef.current = true;
    setMobileOpen(false);
    onSelectItem(item);
  }

  function handleToggleExpanded(next: boolean) {
    toggleFocusPendingRef.current = true;
    setExpanded(next);
  }

  return (
    <>
      {/* Desktop: barra lateral fina e recolhível */}
      <aside
        aria-label="Checklist de documentos da concessionária"
        data-testid="documents-checklist-sidebar"
        className={cn(
          "hidden shrink-0 self-start rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] shadow-xs lg:sticky lg:top-[var(--journey-sticky-offset,6rem)] lg:block motion-safe:transition-[top] motion-safe:duration-200 motion-safe:ease-out motion-reduce:transition-none",
          expanded ? "w-64" : "w-11",
        )}
      >
        {expanded ? (
          <div className="flex max-h-[calc(100dvh-var(--journey-sticky-offset,6rem)-1.5rem)] flex-col">
            <div className="flex items-start justify-between gap-2 border-b border-[var(--border)] px-3 py-2.5">
              <div className="min-w-0">
                <p className="flex items-center gap-1.5 text-xs font-bold text-[var(--ink)]">
                  <ListChecks className="h-3.5 w-3.5 shrink-0 text-[var(--amber-600)]" aria-hidden="true" />
                  Checklist
                </p>
                <p className="mt-0.5 text-[11px] font-medium text-[var(--ink-muted)]" aria-live="polite">
                  {summary.counterLabel}
                </p>
              </div>
              <button
                ref={collapseBtnRef}
                type="button"
                aria-expanded={true}
                aria-controls={listId}
                aria-label="Recolher checklist de documentos"
                onClick={() => handleToggleExpanded(false)}
                className="app-focus inline-flex size-8 shrink-0 cursor-pointer items-center justify-center rounded-md border border-[var(--border)] text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
              >
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
            <div id={listId} className="overflow-y-auto p-2 [scrollbar-width:thin]">
              <ChecklistItems items={summary.items} onSelect={onSelectItem} />
            </div>
          </div>
        ) : (
          <button
            ref={expandBtnRef}
            type="button"
            aria-expanded={false}
            aria-controls={expanded ? listId : undefined}
            aria-label={`Expandir checklist de documentos (${summary.counterLabel})`}
            onClick={() => handleToggleExpanded(true)}
            className="app-focus flex w-full cursor-pointer flex-col items-center gap-1.5 rounded-[var(--radius-sheet)] px-1 py-3 text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
          >
            <ChevronLeft className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
            <ListChecks className="h-4 w-4 text-[var(--amber-600)]" aria-hidden="true" />
            <span className="font-mono text-[10px] font-bold">
              {summary.readyCount}/{summary.applicableCount}
            </span>
          </button>
        )}
      </aside>

      {/* Celular: barra inferior fixa compacta */}
      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 shadow-lg lg:hidden">
        <div className="mx-auto flex max-w-xl items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2 text-xs">
            <ListChecks className="h-4 w-4 shrink-0 text-[var(--amber-600)]" aria-hidden="true" />
            <span className="truncate font-semibold text-[var(--ink)]" aria-live="polite">
              {summary.counterLabel}
            </span>
          </div>
          <button
            ref={mobileTriggerRef}
            type="button"
            aria-expanded={mobileOpen}
            aria-controls={mobileOpen ? mobileDialogId : undefined}
            onClick={() => setMobileOpen(true)}
            className="app-focus inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1.5 rounded-md border border-[var(--active-border)] bg-[var(--active-bg)] px-3 text-xs font-semibold text-[var(--active-fg)] hover:bg-[var(--active-bg-hover)]"
          >
            Ver checklist
          </button>
        </div>
      </div>

      {/* Celular: gaveta/lista sob demanda */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex flex-col justify-end lg:hidden">
          <div
            aria-hidden="true"
            className="fixed inset-0 bg-black/45"
            onClick={() => setMobileOpen(false)}
          />
          <div
            ref={mobileDialogRef}
            id={mobileDialogId}
            role="dialog"
            aria-modal="true"
            aria-labelledby={mobileTitleId}
            className="relative z-10 flex max-h-[75dvh] flex-col rounded-t-2xl border-t border-[var(--border)] bg-[var(--surface)] shadow-xl"
          >
            <div className="flex items-center justify-between gap-2 border-b border-[var(--border)] px-4 py-3">
              <div className="min-w-0">
                <h2 id={mobileTitleId} className="text-sm font-bold text-[var(--ink)]">
                  Checklist de documentos
                </h2>
                <p className="text-xs text-[var(--ink-muted)]" aria-live="polite">{summary.counterLabel}</p>
              </div>
              <button
                ref={mobileCloseRef}
                type="button"
                aria-label="Fechar checklist de documentos"
                onClick={() => setMobileOpen(false)}
                className="app-focus inline-flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-md border border-[var(--border)] text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
            <div className="overflow-y-auto p-3 [scrollbar-width:thin]">
              <ChecklistItems items={summary.items} onSelect={handleMobileSelect} />
            </div>
          </div>
        </div>
      )}
    </>
  );
}
