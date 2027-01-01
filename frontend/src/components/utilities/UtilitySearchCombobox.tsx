"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Building2,
  Check,
  ChevronDown,
  FileCheck2,
  Loader2,
  MapPin,
  Search,
  ShieldAlert,
  X,
} from "lucide-react";

import { listConcessionarias } from "@/lib/api";
import type { ConcessionariaSummary } from "@/lib/types";
import { cn } from "@/lib/utils";

interface UtilitySearchComboboxProps {
  id?: string;
  value: string;
  onChange: (utilityKey: string, detail?: ConcessionariaSummary) => void;
  /** Permite exibir opção "Todas as Concessionárias" (útil para filtros em listagens) */
  allowAllOption?: boolean;
  allOptionLabel?: string;
  /** Destaca a concessionária principal do projeto (ex: dentro da aba CAD) */
  highlightUtilityKey?: string;
  placeholder?: string;
  compact?: boolean;
  disabled?: boolean;
  className?: string;
}

function normalizeText(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

export function UtilitySearchCombobox({
  id = "utility-search-combobox",
  value,
  onChange,
  allowAllOption = false,
  allOptionLabel = "Todas as concessionárias",
  highlightUtilityKey,
  placeholder = "Pesquisar concessionária...",
  compact = false,
  disabled = false,
  className,
}: UtilitySearchComboboxProps) {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState<ConcessionariaSummary[]>([]);
  const [states, setStates] = useState<string[]>([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedUf, setSelectedUf] = useState<string>("ALL");
  const [restoreFocusTick, setRestoreFocusTick] = useState(0);

  const containerRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (restoreFocusTick > 0) {
      triggerRef.current?.focus();
    }
  }, [restoreFocusTick]);

  useEffect(() => {
    let mounted = true;
    listConcessionarias()
      .then((res) => {
        if (!mounted) return;
        setItems(res.items);
        setStates(res.states);
      })
      .catch(() => {
        // mantém fallback silencioso
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    }
    if (open) {
      document.addEventListener("mousedown", handleOutsideClick);
      document.addEventListener("keydown", handleEscape);
      const t = setTimeout(() => inputRef.current?.focus(), 20);
      return () => {
        clearTimeout(t);
        document.removeEventListener("mousedown", handleOutsideClick);
        document.removeEventListener("keydown", handleEscape);
      };
    }
  }, [open]);

  const selectedItem = useMemo(() => {
    if (!value || value === "ALL") return null;
    const normVal = normalizeText(value);
    return (
      items.find((i) => i.utility_key === value || i.sigla === value) ||
      items.find((i) => normalizeText(i.utility_key) === normVal) ||
      items.find((i) => normalizeText(i.short_name) === normVal) ||
      null
    );
  }, [items, value]);

  const filteredItems = useMemo(() => {
    let list = items;
    if (selectedUf !== "ALL") {
      list = list.filter((i) => i.states.includes(selectedUf));
    }
    if (searchTerm.trim()) {
      const tokens = normalizeText(searchTerm)
        .split(/\s+/)
        .filter(Boolean);
      list = list.filter((i) => {
        const hay = normalizeText(
          `${i.utility_key} ${i.sigla ?? ""} ${i.short_name} ${i.display_name} ${i.group_name} ${i.norm_code} ${i.states.join(" ")}`,
        );
        return tokens.every((tok) => hay.includes(tok));
      });
    }
    return list;
  }, [items, searchTerm, selectedUf]);

  const groupedItems = useMemo(() => {
    const groups = new Map<string, ConcessionariaSummary[]>();
    for (const item of filteredItems) {
      const existing = groups.get(item.group_name) || [];
      existing.push(item);
      groups.set(item.group_name, existing);
    }
    return Array.from(groups.entries());
  }, [filteredItems]);

  function handleSelect(utilityKey: string, detail?: ConcessionariaSummary) {
    onChange(utilityKey, detail);
    setOpen(false);
    setSearchTerm("");
    setRestoreFocusTick((n) => n + 1);
  }

  return (
    <div ref={containerRef} className={cn("relative w-full", className)}>
      {/* Botão Gatilho de Pesquisa de Concessionária */}
      <button
        ref={triggerRef}
        id={id}
        type="button"
        disabled={disabled}
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-controls={open ? `${id}-listbox` : undefined}
        onClick={() => setOpen((prev) => !prev)}
        className={cn(
          "app-focus flex w-full cursor-pointer items-center justify-between gap-2 rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] text-left transition-[border-color,background-color] duration-[var(--duration-quick)]",
          "hover:border-[var(--ink-muted)]",
          "disabled:cursor-not-allowed disabled:bg-[var(--surface-subtle)] disabled:opacity-65",
          compact ? "min-h-10 px-2.5 text-xs" : "min-h-11 px-3.5 py-2 text-sm",
          open && "border-[var(--ink)]",
        )}
      >
        <div className="flex min-w-0 flex-1 items-center gap-2">
          <Search className="h-4 w-4 shrink-0 text-[var(--amber-700)]" aria-hidden="true" />
          {value === "ALL" && allowAllOption ? (
            <span className="truncate font-medium text-[var(--ink)]">{allOptionLabel}</span>
          ) : selectedItem ? (
            <div className="flex min-w-0 flex-1 items-center gap-1.5">
              <span className="truncate font-semibold text-[var(--ink)]">
                {selectedItem.short_name}
              </span>
              <span className="hidden shrink-0 rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface-subtle)] px-1.5 py-0.5 font-mono text-[11px] font-medium text-[var(--ink-muted)] sm:inline-flex">
                {selectedItem.states.slice(0, 2).join("/")}
                {selectedItem.states.length > 2 ? "+" : ""}
              </span>
              {!compact && (
                <span className="hidden max-w-[110px] truncate rounded-[var(--radius-stamp)] border border-[var(--amber-border)] bg-[var(--amber-bg)] px-1.5 py-0.5 font-mono text-[11px] font-medium text-[var(--amber-700)] 2xl:inline-flex">
                  {selectedItem.norm_code.split("/")[0].trim()}
                </span>
              )}
            </div>
          ) : value ? (
            <span className="truncate font-semibold text-[var(--ink)]">{value}</span>
          ) : (
            <span className="truncate text-[var(--ink-subtle)]">{placeholder}</span>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          {loading && (
            <Loader2
              className="h-3.5 w-3.5 animate-spin text-[var(--ink-subtle)] motion-reduce:animate-none"
              aria-hidden="true"
            />
          )}
          <ChevronDown
            aria-hidden="true"
            className={cn(
              "h-4 w-4 text-[var(--ink-muted)] transition-transform duration-[var(--duration-quick)]",
              open && "rotate-180 text-[var(--ink)]",
            )}
          />
        </div>
      </button>

      {selectedItem?.enabled === false && (
        <p role="status" className="mt-2 text-sm">{selectedItem.utility_key} está temporariamente indisponível. Tente novamente mais tarde.</p>
      )}
      {/* Popover de Pesquisa com Todas as Concessionárias do Brasil (27 UFs) */}
      {open && (
        <div
          id={`${id}-popover`}
          className="surface-glass-dialog absolute left-0 right-0 z-50 mt-1.5 min-w-[min(300px,calc(100vw-2rem))] overflow-hidden rounded-[var(--radius-sheet)] sm:min-w-[380px]"
        >
          {/* Barra de pesquisa + filtro por UF */}
          <div className="space-y-2 border-b border-[var(--border)] bg-[var(--surface-subtle)] p-2.5">
            <div className="flex items-center gap-2">
              <div className="relative flex-1">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-muted)]"
                  aria-hidden="true"
                />
                <input
                  ref={inputRef}
                  id={`${id}-search-input`}
                  type="text"
                  aria-label="Buscar concessionária por sigla, UF ou norma"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Buscar sigla, UF ou norma (ex: Light, MG, ND 5.30)…"
                  className="app-focus min-h-10 w-full rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] pl-9 pr-9 text-xs text-[var(--ink)] placeholder:text-[var(--ink-subtle)] focus:border-[var(--ink)]"
                />
                {searchTerm && (
                  <button
                    type="button"
                    aria-label="Limpar busca"
                    onClick={() => setSearchTerm("")}
                    className="app-focus absolute right-1 top-1/2 grid h-8 w-8 -translate-y-1/2 cursor-pointer place-items-center rounded-[var(--radius-stamp)] text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
                  >
                    <X className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                )}
              </div>

              <select
                id={`${id}-uf-filter`}
                aria-label="Filtrar por estado (UF)"
                value={selectedUf}
                onChange={(e) => setSelectedUf(e.target.value)}
                className="app-focus min-h-10 cursor-pointer rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] px-2.5 font-mono text-xs font-semibold text-[var(--ink)] focus:border-[var(--ink)]"
              >
                <option value="ALL">UF: Todas</option>
                {states.map((uf) => (
                  <option key={uf} value={uf}>
                    {uf}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center justify-between px-0.5 text-[11px] font-medium text-[var(--ink-muted)]">
              <span className="inline-flex items-center gap-1" role="status" aria-live="polite">
                <Building2 className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                {filteredItems.length} de {items.length} distribuidoras ANEEL ({states.length} UFs)
              </span>
              {selectedUf !== "ALL" && (
                <button
                  type="button"
                  onClick={() => setSelectedUf("ALL")}
                  className="app-focus cursor-pointer rounded-[var(--radius-stamp)] px-1 font-semibold text-[var(--ink)] underline underline-offset-2 hover:text-[var(--amber-700)]"
                >
                  Limpar UF ({selectedUf})
                </button>
              )}
            </div>
          </div>

          {/* Lista agrupada */}
          <div
            id={`${id}-listbox`}
            role="listbox"
            aria-label="Lista de concessionárias"
            className="max-h-72 overflow-y-auto bg-[var(--surface)] p-1.5"
          >
            {allowAllOption && (
              <button
                type="button"
                onClick={() => handleSelect("ALL")}
                className={cn(
                  "app-focus mb-1 flex min-h-10 w-full cursor-pointer items-center justify-between rounded-[var(--radius-stamp)] px-2.5 py-2 text-left text-xs font-semibold transition-colors",
                  value === "ALL"
                    ? "bg-[var(--navy-950)] text-[var(--surface)]"
                    : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]",
                )}
              >
                <span>{allOptionLabel}</span>
                {value === "ALL" && (
                  <Check className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
                )}
              </button>
            )}

            {loading && items.length === 0 ? (
              <div className="flex items-center justify-center gap-2 py-8 text-xs text-[var(--ink-muted)]">
                <Loader2
                  className="h-4 w-4 animate-spin text-[var(--amber-600)] motion-reduce:animate-none"
                  aria-hidden="true"
                />
                Sincronizando concessionárias do Brasil…
              </div>
            ) : groupedItems.length === 0 ? (
              <div className="py-8 text-center text-xs text-[var(--ink-muted)]">
                Nenhuma concessionária encontrada para &ldquo;{searchTerm}&rdquo;.
              </div>
            ) : (
              groupedItems.map(([groupName, groupList]) => (
                <div key={groupName} className="mb-2 last:mb-0">
                  <div className="sticky top-0 z-10 border-b border-[var(--border)] bg-[var(--surface-subtle)] px-2 py-1 text-[11px] font-semibold text-[var(--ink-muted)]">
                    {groupName} ({groupList.length})
                  </div>
                  <div className="space-y-0.5 pt-0.5">
                    {groupList.map((item) => {
                      const isSelected = selectedItem?.utility_key === item.utility_key;
                      const isProjectMain =
                        Boolean(highlightUtilityKey) &&
                        (highlightUtilityKey === item.utility_key ||
                          normalizeText(highlightUtilityKey || "") ===
                            normalizeText(item.utility_key));
                      return (
                        <button
                          key={item.utility_key}
                          type="button"
                          role="option"
                          aria-selected={isSelected}
                          disabled={item.enabled === false}
                          onClick={() => handleSelect(item.utility_key, item)}
                          className={cn(
                            "app-focus flex w-full cursor-pointer items-start justify-between gap-2 rounded-[var(--radius-stamp)] px-2.5 py-2 text-left transition-colors",
                            isSelected
                              ? "bg-[var(--navy-950)] text-[var(--surface)]"
                              : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]",
                          )}
                        >
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="text-xs font-semibold">
                                {item.short_name}
                                {item.sigla && " · " + item.sigla}
                                {item.enabled === false && " · Temporariamente indisponível"}
                              </span>
                              {isProjectMain && (
                                <span
                                  className={cn(
                                    "rounded-[var(--radius-stamp)] px-1.5 py-0.5 text-[10px] font-semibold",
                                    isSelected
                                      ? "bg-[var(--amber-500)] text-[var(--ink)]"
                                      : "border border-[var(--amber-border)] bg-[var(--amber-bg)] text-[var(--amber-700)]",
                                  )}
                                >
                                  Do projeto
                                </span>
                              )}
                              {item.aneel_type === "Permissionária" && (
                                <span
                                  className={cn(
                                    "rounded-[var(--radius-stamp)] px-1.5 py-0.5 text-[10px] font-medium",
                                    isSelected
                                      ? "bg-[var(--surface)]/15 text-[var(--surface)]/85"
                                      : "bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
                                  )}
                                >
                                  Coop.
                                </span>
                              )}
                            </div>
                            <p
                              className={cn(
                                "mt-0.5 truncate text-[11px]",
                                isSelected ? "text-[var(--surface)]/75" : "text-[var(--ink-muted)]",
                              )}
                            >
                              {item.display_name}
                            </p>
                            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px]">
                              <span
                                className={cn(
                                  "inline-flex items-center gap-0.5 font-mono font-medium",
                                  isSelected ? "text-[var(--amber-400)]" : "text-[var(--ink-muted)]",
                                )}
                              >
                                <MapPin className="h-3 w-3" aria-hidden="true" />
                                {item.states.join(", ")}
                              </span>
                              <span
                                className={cn(
                                  "font-mono",
                                  isSelected ? "text-[var(--surface)]/75" : "text-[var(--ink-muted)]",
                                )}
                              >
                                · {item.norm_code.split("/")[0].trim()}
                              </span>
                              <span
                                className={cn(
                                  "inline-flex items-center gap-0.5",
                                  isSelected ? "text-[var(--success-border)]" : "text-[var(--success-text)]",
                                )}
                              >
                                · <FileCheck2 className="h-3 w-3" aria-hidden="true" />
                                {item.mandatory_deliverables_count} obrig.
                              </span>
                              {item.requires_visible_ac_disconnect && (
                                <span
                                  className={cn(
                                    "inline-flex items-center gap-0.5 font-semibold",
                                    isSelected ? "text-[var(--amber-border)]" : "text-[var(--amber-700)]",
                                  )}
                                >
                                  · <ShieldAlert className="h-3 w-3" aria-hidden="true" /> DSV
                                </span>
                              )}
                            </div>
                          </div>

                          {isSelected && (
                            <Check
                              className="mt-1 h-4 w-4 shrink-0 text-[var(--amber-500)]"
                              aria-hidden="true"
                            />
                          )}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
