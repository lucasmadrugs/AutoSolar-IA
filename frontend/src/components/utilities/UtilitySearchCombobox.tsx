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

  const containerRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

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
      if (event.key === "Escape") setOpen(false);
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
      items.find((i) => i.utility_key === value) ||
      items.find((i) => normalizeText(i.utility_key) === normVal) ||
      items.find((i) => normalizeText(i.short_name) === normVal) ||
      items.find((i) => normalizeText(i.utility_key).startsWith(normVal)) ||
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
          `${i.utility_key} ${i.short_name} ${i.display_name} ${i.group_name} ${i.norm_code} ${i.states.join(" ")}`,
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
  }

  return (
    <div ref={containerRef} className={cn("relative w-full", className)}>
      {/* Botão Gatilho de Pesquisa de Concessionária */}
      <button
        id={id}
        type="button"
        disabled={disabled}
        aria-expanded={open}
        aria-haspopup="listbox"
        onClick={() => setOpen((prev) => !prev)}
        className={cn(
          "flex w-full items-center justify-between gap-2 rounded-lg border border-[#CBD5E1] bg-white text-left transition-all cursor-pointer",
          "hover:border-[#94A3B8] focus-visible:outline-none focus-visible:border-[#F5A114] focus-visible:ring-2 focus-visible:ring-[#F5A114]/25",
          "disabled:cursor-not-allowed disabled:bg-[#F8FAFC] disabled:opacity-60",
          compact ? "h-9 px-2.5 text-xs" : "min-h-10 px-3 py-1.5 text-sm",
          open && "border-[#F5A114] ring-2 ring-[#F5A114]/25",
        )}
      >
        <div className="flex min-w-0 flex-1 items-center gap-2">
          <Search className="h-4 w-4 shrink-0 text-[#F5A114]" />
          {value === "ALL" && allowAllOption ? (
            <span className="truncate font-semibold text-[#11182B]">{allOptionLabel}</span>
          ) : selectedItem ? (
            <div className="flex min-w-0 flex-1 items-center gap-1.5">
              <span className="truncate font-semibold text-[#11182B]">
                {selectedItem.short_name}
              </span>
              <span className="hidden sm:inline-flex shrink-0 rounded bg-[#F1F5F9] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[#475569]">
                {selectedItem.states.slice(0, 2).join("/")}
                {selectedItem.states.length > 2 ? "+" : ""}
              </span>
              {!compact && (
                <span className="hidden 2xl:inline-flex max-w-[110px] truncate rounded bg-[#FEF3C7] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#92400E]">
                  {selectedItem.norm_code.split("/")[0].trim()}
                </span>
              )}
            </div>
          ) : value ? (
            <span className="truncate font-semibold text-[#11182B]">{value}</span>
          ) : (
            <span className="truncate text-[#94A3B8]">{placeholder}</span>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-[#94A3B8]" />}
          <ChevronDown
            className={cn(
              "h-4 w-4 text-[#64748B] transition-transform duration-150",
              open && "rotate-180 text-[#11182B]",
            )}
          />
        </div>
      </button>

      {/* Popover de Pesquisa com Todas as Concessionárias do Brasil (27 UFs) */}
      {open && (
        <div
          id={`${id}-popover`}
          role="listbox"
          className="absolute left-0 right-0 z-50 mt-1.5 min-w-[300px] sm:min-w-[380px] overflow-hidden rounded-xl border border-[#CBD5E1] bg-white shadow-[0_14px_38px_rgba(17,24,43,0.16)]"
        >
          {/* Barra de pesquisa + filtro por UF */}
          <div className="border-b border-[#E2E8F0] bg-[#F8FAFC] p-2.5 space-y-2">
            <div className="flex items-center gap-1.5">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#64748B]" />
                <input
                  ref={inputRef}
                  id={`${id}-search-input`}
                  type="text"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Buscar concessionária, sigla, UF ou norma (ex: Light, MG, ND 5.30)..."
                  className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white pl-8 pr-7 text-xs text-[#11182B] placeholder:text-[#94A3B8] focus:border-[#F5A114] focus:outline-none focus:ring-2 focus:ring-[#F5A114]/25"
                />
                {searchTerm && (
                  <button
                    type="button"
                    aria-label="Limpar busca"
                    onClick={() => setSearchTerm("")}
                    className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#94A3B8] hover:text-[#11182B] cursor-pointer"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>

              <select
                id={`${id}-uf-filter`}
                aria-label="Filtrar por estado (UF)"
                value={selectedUf}
                onChange={(e) => setSelectedUf(e.target.value)}
                className="h-9 rounded-lg border border-[#CBD5E1] bg-white px-2 font-mono text-xs font-bold text-[#11182B] focus:border-[#F5A114] focus:outline-none cursor-pointer"
              >
                <option value="ALL">UF: Todas</option>
                {states.map((uf) => (
                  <option key={uf} value={uf}>
                    {uf}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center justify-between text-[10px] font-medium text-[#64748B] px-0.5">
              <span className="inline-flex items-center gap-1">
                <Building2 className="h-3 w-3 text-[#F5A114]" />
                {filteredItems.length} de {items.length} distribuidoras ANEEL ({states.length} UFs)
              </span>
              {selectedUf !== "ALL" && (
                <button
                  type="button"
                  onClick={() => setSelectedUf("ALL")}
                  className="font-bold text-[#11182B] hover:text-[#D98B08] cursor-pointer"
                >
                  Limpar UF ({selectedUf})
                </button>
              )}
            </div>
          </div>

          {/* Lista agrupada */}
          <div className="max-h-72 overflow-y-auto p-1.5">
            {allowAllOption && (
              <button
                type="button"
                onClick={() => handleSelect("ALL")}
                className={cn(
                  "mb-1 flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs font-semibold transition-colors cursor-pointer",
                  value === "ALL"
                    ? "bg-[#11182B] text-white"
                    : "text-[#11182B] hover:bg-[#F1F5F9]",
                )}
              >
                <span>{allOptionLabel}</span>
                {value === "ALL" && <Check className="h-3.5 w-3.5 text-[#F5A114]" />}
              </button>
            )}

            {loading && items.length === 0 ? (
              <div className="flex items-center justify-center gap-2 py-8 text-xs text-[#64748B]">
                <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" />
                Sincronizando concessionárias do Brasil...
              </div>
            ) : groupedItems.length === 0 ? (
              <div className="py-8 text-center text-xs text-[#64748B]">
                Nenhuma concessionária encontrada para &ldquo;{searchTerm}&rdquo;.
              </div>
            ) : (
              groupedItems.map(([groupName, groupList]) => (
                <div key={groupName} className="mb-2 last:mb-0">
                  <div className="sticky top-0 z-10 bg-white/95 px-2 py-1 text-[10px] font-extrabold uppercase tracking-wider text-[#64748B] backdrop-blur-xs">
                    {groupName} ({groupList.length})
                  </div>
                  <div className="space-y-0.5">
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
                          onClick={() => handleSelect(item.utility_key, item)}
                          className={cn(
                            "flex w-full items-start justify-between gap-2 rounded-lg px-2.5 py-2 text-left transition-colors cursor-pointer",
                            isSelected
                              ? "bg-[#11182B] text-white"
                              : "text-[#11182B] hover:bg-[#F8FAFC]",
                          )}
                        >
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="text-xs font-bold">{item.short_name}</span>
                              {isProjectMain && (
                                <span
                                  className={cn(
                                    "rounded px-1.5 py-0.5 text-[9px] font-extrabold uppercase",
                                    isSelected
                                      ? "bg-[#F5A114] text-[#11182B]"
                                      : "bg-[#FEF3C7] text-[#92400E]",
                                  )}
                                >
                                  Do Projeto
                                </span>
                              )}
                              {item.aneel_type === "Permissionária" && (
                                <span
                                  className={cn(
                                    "rounded px-1 py-0.5 text-[9px] font-semibold",
                                    isSelected
                                      ? "bg-white/15 text-slate-200"
                                      : "bg-[#F1F5F9] text-[#64748B]",
                                  )}
                                >
                                  Coop.
                                </span>
                              )}
                            </div>
                            <p
                              className={cn(
                                "mt-0.5 truncate text-[11px]",
                                isSelected ? "text-slate-300" : "text-[#64748B]",
                              )}
                            >
                              {item.display_name}
                            </p>
                            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[10px]">
                              <span
                                className={cn(
                                  "inline-flex items-center gap-0.5 font-mono font-semibold",
                                  isSelected ? "text-[#F5A114]" : "text-[#475569]",
                                )}
                              >
                                <MapPin className="h-2.5 w-2.5" />
                                {item.states.join(", ")}
                              </span>
                              <span
                                className={cn(
                                  "font-mono",
                                  isSelected ? "text-slate-300" : "text-[#64748B]",
                                )}
                              >
                                · {item.norm_code.split("/")[0].trim()}
                              </span>
                              <span
                                className={cn(
                                  "inline-flex items-center gap-0.5",
                                  isSelected ? "text-emerald-300" : "text-[#047857]",
                                )}
                              >
                                · <FileCheck2 className="h-2.5 w-2.5" />
                                {item.mandatory_deliverables_count} obrig.
                              </span>
                              {item.requires_visible_ac_disconnect && (
                                <span
                                  className={cn(
                                    "inline-flex items-center gap-0.5 font-semibold",
                                    isSelected ? "text-amber-300" : "text-[#B45309]",
                                  )}
                                >
                                  · <ShieldAlert className="h-2.5 w-2.5" /> DSV
                                </span>
                              )}
                            </div>
                          </div>

                          {isSelected && (
                            <Check className="mt-1 h-4 w-4 shrink-0 text-[#F5A114]" />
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
