"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Circle,
  ClipboardCheck,
  Clock,
  ExternalLink,
  Loader2,
  PanelRightClose,
  PanelRightOpen,
  RefreshCw,
  Save,
  ShieldAlert,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { getProjectDeliveryChecklist, updateProjectDeliveryChecklist } from "@/lib/api";
import type {
  DeliveryActionTab,
  ProjectDeliveryChecklist,
  ProjectDeliveryChecklistItem,
} from "@/lib/types";
import { cn } from "@/lib/utils";

export interface ChecklistSummaryMeta {
  progressPercent: number;
  mandatoryCompleted: number;
  mandatoryTotal: number;
  pendingCount: number;
}

interface UtilityDeliveryChecklistSidebarProps {
  projectId: string;
  utilityCompany: string;
  /** Chave incremental para forçar reload quando o projeto ou aba homologação/perfil atualizar */
  refreshSignal?: number;
  versaoBase?: number;
  onVersionUpdated?: (versao?: number | null) => void;
  isOpen: boolean;
  onToggleOpen: () => void;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
  onNavigateTab: (tab: Exclude<DeliveryActionTab, "perfil"> | "cliente") => void;
  onSummaryChange?: (summary: ChecklistSummaryMeta) => void;
}

const ACTION_TAB_LABELS: Record<DeliveryActionTab, string> = {
  tecnico: "Ver Resumo",
  proposta: "Proposta",
  art: "Conferir ART/TRT",
  cad: "Abrir Diagramas",
  homologacao: "Abrir Dossiê",
  perfil: "Perfil Técnico",
};

const LEVEL_BADGE: Record<
  ProjectDeliveryChecklistItem["requirement_level"],
  { label: string; className: string }
> = {
  obrigatorio: {
    label: "Obrigatório",
    className: "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]",
  },
  condicional: {
    label: "Condicional",
    className: "border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]",
  },
  recomendado: {
    label: "Recomendado",
    className: "border-[#CBD5E1] bg-[#F8FAFC] text-[#475569]",
  },
};

export function UtilityDeliveryChecklistSidebar({
  projectId,
  utilityCompany,
  refreshSignal = 0,
  versaoBase,
  onVersionUpdated,
  isOpen,
  onToggleOpen,
  mobileOpen = false,
  onCloseMobile,
  onNavigateTab,
  onSummaryChange,
}: UtilityDeliveryChecklistSidebarProps) {
  const [checklist, setChecklist] = useState<ProjectDeliveryChecklist | null>(null);
  const [loading, setLoading] = useState(true);
  const [togglingCode, setTogglingCode] = useState<string | null>(null);
  const [filterMode, setFilterMode] = useState<"all" | "pending" | "mandatory">("all");
  const [protocolInput, setProtocolInput] = useState("");
  const [savingProtocol, setSavingProtocol] = useState(false);
  const [protocolSavedMsg, setProtocolSavedMsg] = useState(false);

  const emitSummary = useCallback(
    (data: ProjectDeliveryChecklist) => {
      onSummaryChange?.({
        progressPercent: data.progress_percent,
        mandatoryCompleted: data.mandatory_completed,
        mandatoryTotal: data.mandatory_total,
        pendingCount: Math.max(0, data.total_items - data.total_completed),
      });
    },
    [onSummaryChange],
  );

  const handleRefresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getProjectDeliveryChecklist(projectId);
      setChecklist(data);
      setProtocolInput(data.protocol_number || "");
      emitSummary(data);
    } catch {
      // mantém estado atual em erro transitório
    } finally {
      setLoading(false);
    }
  }, [projectId, emitSummary]);

  useEffect(() => {
    let active = true;
    getProjectDeliveryChecklist(projectId)
      .then((data) => {
        if (!active) return;
        setChecklist(data);
        setProtocolInput(data.protocol_number || "");
        emitSummary(data);
      })
      .catch(() => {
        // mantém estado atual em erro transitório
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [projectId, utilityCompany, refreshSignal, emitSummary]);

  async function handleToggleItem(item: ProjectDeliveryChecklistItem) {
    setTogglingCode(item.code);
    try {
      const nextChecked = !item.manual_checked;
      const updated = await updateProjectDeliveryChecklist(
        projectId,
        {
          toggle_code: item.code,
          checked: nextChecked,
        },
        { versaoBase },
      );
      setChecklist(updated);
      onVersionUpdated?.((updated as { project_versao?: number }).project_versao);
      emitSummary(updated);
    } finally {
      setTogglingCode(null);
    }
  }

  async function handleSaveProtocol(e: React.FormEvent) {
    e.preventDefault();
    setSavingProtocol(true);
    setProtocolSavedMsg(false);
    try {
      const updated = await updateProjectDeliveryChecklist(
        projectId,
        {
          protocol_number: protocolInput,
          toggle_code: protocolInput.trim() ? "protocolo_portal" : undefined,
          checked: protocolInput.trim() ? true : undefined,
        },
        { versaoBase },
      );
      setChecklist(updated);
      onVersionUpdated?.((updated as { project_versao?: number }).project_versao);
      emitSummary(updated);
      setProtocolSavedMsg(true);
      setTimeout(() => setProtocolSavedMsg(false), 2600);
    } finally {
      setSavingProtocol(false);
    }
  }

  const pendingCount = Math.max(0, (checklist?.total_items ?? 0) - (checklist?.total_completed ?? 0));
  const progressPercent = checklist?.progress_percent ?? 0;

  const visibleItems = (checklist?.items || []).filter((item) => {
    if (filterMode === "pending") return !item.completed;
    if (filterMode === "mandatory") return item.requirement_level === "obrigatorio";
    return true;
  });

  const renderPanelBody = (isMobileDrawer: boolean) => (
    <div className="flex h-full flex-col bg-white">
      {/* Cabeçalho Navy Fixo no Topo */}
      <div className="shrink-0 bg-[#11182B] px-4 py-4 text-white border-b-2 border-[#F5A114]">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-[#F5A114]">
              <ClipboardCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              Checklist de Entregas
            </div>
            <h2 className="mt-1 font-display text-base font-extrabold leading-snug text-white truncate">
              {checklist?.utility_key || utilityCompany}
            </h2>
            {checklist && (
              <p className="mt-0.5 text-[11px] text-slate-300 leading-snug">
                {checklist.norm_code} · {checklist.states.join("/")}
              </p>
            )}
          </div>

          <div className="flex items-center gap-1 shrink-0">
            <button
              type="button"
              onClick={handleRefresh}
              disabled={loading}
              title="Revalidar checklist de entregas"
              aria-label="Revalidar checklist de entregas"
              className="rounded-lg bg-white/10 p-1.5 text-slate-200 hover:bg-white/20 transition-colors cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} aria-hidden="true" />
            </button>
            {isMobileDrawer ? (
              <button
                id="btn-close-checklist-drawer"
                type="button"
                onClick={onCloseMobile ?? onToggleOpen}
                title="Fechar checklist"
                aria-label="Fechar checklist"
                className="rounded-lg bg-white/10 p-1.5 text-slate-200 hover:bg-[#F5A114] hover:text-[#11182B] transition-colors cursor-pointer"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            ) : (
              <button
                id="btn-collapse-checklist-column"
                type="button"
                onClick={onToggleOpen}
                title="Recolher coluna do checklist"
                aria-label="Recolher coluna do checklist"
                className="rounded-lg bg-white/10 p-1.5 text-slate-200 hover:bg-[#F5A114] hover:text-[#11182B] transition-colors cursor-pointer"
              >
                <PanelRightClose className="h-4 w-4" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>

        {/* Progresso das entregas obrigatórias */}
        {checklist && (
          <div className="mt-3 space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="text-slate-300 font-medium">
                Obrigatórios:{" "}
                <strong className="text-white">
                  {checklist.mandatory_completed}/{checklist.mandatory_total}
                </strong>
              </span>
              <span
                id="delivery-checklist-progress"
                className="font-mono font-extrabold text-[#F5A114]"
              >
                {checklist.progress_percent}%
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-white/15">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[#F5A114] to-[#10B981] transition-all duration-300"
                style={{ width: `${checklist.progress_percent}%` }}
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-1 pt-1 text-[11px] text-slate-300">
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3 w-3 text-[#F5A114]" aria-hidden="true" />
                Orç. {checklist.budget_deadline_days}d · Vistoria{" "}
                {checklist.inspection_deadline_days}d úteis
              </span>
              {checklist.portal_url && (
                <a
                  href={checklist.portal_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-0.5 font-semibold text-[#F5A114] hover:underline"
                >
                  Portal GD
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Filtros Fixos */}
      <div className="shrink-0 border-b border-[#E2E8F0] bg-[#F8FAFC] px-4 py-2.5 space-y-2.5">
        {checklist?.requires_visible_ac_disconnect && (
          <div className="flex items-start gap-2 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-2.5 text-[11px] text-[#92400E]">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#D97706]" aria-hidden="true" />
            <span>
              <strong>Exigência {checklist.utility_key}:</strong> prever Seccionadora Visível CA
              (DSV) com bloqueio LOTO no diagrama.
            </span>
          </div>
        )}

        <div className="grid grid-cols-3 gap-1 rounded-lg bg-[#E2E8F0]/70 p-1">
          {(
            [
              { id: "all", label: `Todos (${checklist?.total_items ?? 0})` },
              { id: "pending", label: `Pendentes (${pendingCount})` },
              { id: "mandatory", label: `Obrig. (${checklist?.mandatory_total ?? 0})` },
            ] as const
          ).map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setFilterMode(f.id)}
              className={cn(
                "rounded-md px-1.5 py-1.5 text-[11px] font-bold transition-colors cursor-pointer",
                filterMode === f.id
                  ? "bg-white text-[#11182B] shadow-xs"
                  : "text-[#64748B] hover:text-[#11182B]",
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {/* Lista Rolável em Altura Total (fácil de ler e marcar) */}
      <div className="flex-1 overflow-y-auto px-4 py-3 space-y-2.5">
        {loading && !checklist ? (
          <div className="flex items-center justify-center gap-2 py-12 text-xs text-[#64748B]">
            <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" aria-hidden="true" />
            Carregando exigências da concessionária...
          </div>
        ) : visibleItems.length === 0 ? (
          <div className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] p-4 text-center text-xs font-semibold text-[#047857]">
            Todos os itens deste filtro estão concluídos!
          </div>
        ) : (
          visibleItems.map((item) => {
            const lvl = LEVEL_BADGE[item.requirement_level];
            const isBusy = togglingCode === item.code;
            const isArt = item.code === "art_trt";
            const isMap=item.auto_check_source === "coords_ready";
            return (
              <div
                key={item.code}
                id={`delivery-item-${item.code}`}
                className={cn(
                  "rounded-xl border p-3 transition-all",
                  item.completed
                    ? "border-[#A7F3D0] bg-[#ECFDF5]/45"
                    : item.auto_status === "warning"
                      ? "border-[#FDE68A] bg-[#FFFBEB]/60"
                      : "border-[#E2E8F0] bg-white hover:border-[#CBD5E1]",
                )}
              >
                <div className="flex items-start gap-2.5">
                  <button
                    id={`btn-toggle-delivery-${item.code}`}
                    type="button"
                    disabled={isBusy}
                    onClick={() => isArt ? onNavigateTab("art") : isMap ? onNavigateTab("cliente") : handleToggleItem(item)}
                    title={
                      isArt ? "Conferir ART/TRT" : isMap ? "Abrir localização" : item.manual_checked
                        ? "Desmarcar confirmação manual"
                        : "Marcar item como entregue / conferido"
                    }
                    aria-label={
                      isArt ? "Conferir ART/TRT" : isMap ? "Abrir localização" : item.manual_checked
                        ? "Desmarcar confirmação manual"
                        : "Marcar item como entregue / conferido"
                    }
                    className="mt-0.5 shrink-0 cursor-pointer disabled:opacity-50"
                  >
                    {isBusy ? (
                      <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" aria-hidden="true" />
                    ) : item.completed ? (
                      <CheckCircle2 className="h-4 w-4 text-[#10B981]" aria-hidden="true" />
                    ) : item.auto_status === "warning" ? (
                      <AlertTriangle className="h-4 w-4 text-[#D97706]" aria-hidden="true" />
                    ) : (
                      <Circle className="h-4 w-4 text-[#94A3B8] hover:text-[#11182B]" aria-hidden="true" />
                    )}
                  </button>

                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={cn(
                          "rounded border px-1.5 py-0.5 text-[9.5px] font-bold uppercase",
                          lvl.className,
                        )}
                      >
                        {lvl.label}
                      </span>
                      <span className="truncate font-mono text-[10px] text-[#64748B]">
                        {item.norm_ref.split("·")[0].trim()}
                      </span>
                    </div>

                    <p
                      className={cn(
                        "text-xs font-bold leading-snug",
                        item.completed ? "text-[#065F46]" : "text-[#11182B]",
                      )}
                    >
                      {item.title}
                    </p>

                    <p className="text-[11px] leading-relaxed text-[#475569]">{item.auto_detail}</p>

                    <div className="flex items-center justify-between gap-2 pt-1">
                      <span className="text-[10px] text-[#64748B]">
                        {isArt ? (item.completed ? "Conferência manual registrada" : "Conferir o PDF") : item.is_auto_verified
                          ? "Auto-validado"
                          : isMap ? "Confirmar no mapa" : item.manual_checked
                            ? "Conferido manualmente"
                            : "Clique no círculo p/ confirmar"}
                      </span>

                      {item.action_tab &&
                        (item.action_tab === "perfil" ? (
                          <Link
                            href="/perfil"
                            className="inline-flex items-center gap-0.5 text-[11px] font-bold text-[#11182B] hover:text-[#D98B08]"
                          >
                            {ACTION_TAB_LABELS[item.action_tab]}
                            <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                          </Link>
                        ) : (
                          <button
                            type="button"
                            onClick={() =>
                              onNavigateTab(
                                isMap ? "cliente" : item.action_tab as Exclude<DeliveryActionTab, "perfil">,
                              )
                            }
                            className="inline-flex items-center gap-0.5 text-[11px] font-bold text-[#11182B] hover:text-[#D98B08] cursor-pointer"
                          >
                            {isMap ? "Cliente e UC" : ACTION_TAB_LABELS[item.action_tab]}
                            <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                          </button>
                        ))}
                    </div>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Rodapé Fixo: Nº do Protocolo */}
      {checklist && (
        <form
          onSubmit={handleSaveProtocol}
          className="shrink-0 border-t border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3 space-y-2"
        >
          <div className="flex items-center justify-between gap-1">
            <label
              htmlFor={isMobileDrawer ? "mobile-delivery-protocol-input" : "delivery-protocol-input"}
              className="text-[10px] font-extrabold uppercase tracking-wider text-[#475569]"
            >
              Nº Protocolo — {checklist.portal_name.split(" ")[0]}
            </label>
            {protocolSavedMsg && (
              <Badge variant="emerald" className="text-[9px] px-1.5 py-0">
                Salvo
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-1.5">
            <Input
              id={isMobileDrawer ? "mobile-delivery-protocol-input" : "delivery-protocol-input"}
              value={protocolInput}
              onChange={(e) => setProtocolInput(e.target.value)}
              placeholder="Ex: GD-2026-004829"
              className="h-8 bg-white font-mono text-xs"
            />
            <Button
              id={isMobileDrawer ? "mobile-btn-save-delivery-protocol" : "btn-save-delivery-protocol"}
              type="submit"
              size="sm"
              variant="navy"
              className="h-8 shrink-0 px-2.5"
              disabled={savingProtocol}
              aria-label="Salvar número do protocolo"
            >
              {savingProtocol ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Save className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </Button>
          </div>
        </form>
      )}
    </div>
  );

  return (
    <>
      {/* DESKTOP (xl+): Coluna Recolhível Fixa à Direita */}
      <aside
        id="utility-delivery-checklist-sidebar"
        aria-label="Coluna de Checklist de Entregas"
        className={cn(
          "hidden xl:flex fixed inset-y-0 right-0 z-30 flex-col border-l border-[#CBD5E1] bg-white shadow-lg transition-[width] duration-300 ease-in-out",
          isOpen ? "w-[340px] 2xl:w-[380px]" : "w-12",
        )}
      >
        {/* Alça lateral recolhível na borda esquerda da coluna */}
        <button
          id="btn-edge-toggle-checklist"
          type="button"
          onClick={onToggleOpen}
          title={isOpen ? "Recolher Checklist" : "Abrir Checklist de Entregas"}
          aria-label={isOpen ? "Recolher Checklist" : "Abrir Checklist de Entregas"}
          className="absolute -left-3.5 top-1/2 z-40 flex h-9 w-7 -translate-y-1/2 items-center justify-center rounded-full border border-[#CBD5E1] bg-white text-[#11182B] shadow-md hover:border-[#F5A114] hover:bg-[#FFFBEB] transition-colors cursor-pointer"
        >
          {isOpen ? (
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          ) : (
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          )}
        </button>

        {isOpen ? (
          renderPanelBody(false)
        ) : (
          /* Faixa Recolhida (Rail) — sempre acessível em 1 clique */
          <button
            id="checklist-collapsed-rail"
            type="button"
            onClick={onToggleOpen}
            title="Expandir Checklist de Entregas da Concessionária"
            className="flex h-full w-full flex-col items-center justify-between py-4 px-1 text-[#11182B] hover:bg-[#F8FAFC] transition-colors cursor-pointer"
          >
            <div className="flex flex-col items-center gap-3">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#11182B] text-[#F5A114] shadow-xs">
                <PanelRightOpen className="h-4 w-4" aria-hidden="true" />
              </span>

              <div className="flex flex-col items-center gap-1">
                <ClipboardCheck className="h-4 w-4 text-[#11182B]" aria-hidden="true" />
                <span className="font-mono text-[10px] font-extrabold text-[#047857]">
                  {progressPercent}%
                </span>
              </div>
            </div>

            <span className="select-none text-[10px] font-extrabold uppercase tracking-[0.2em] text-[#475569] [writing-mode:vertical-rl] rotate-180">
              Checklist de Entregas
            </span>

            <div className="flex flex-col items-center gap-2">
              {pendingCount > 0 && (
                <span
                  title={`${pendingCount} item(ns) pendente(s)`}
                  className="flex h-5 min-w-5 items-center justify-center rounded-full bg-[#FEF3C7] border border-[#FDE68A] px-1 font-mono text-[10px] font-bold text-[#92400E]"
                >
                  {pendingCount}
                </span>
              )}
              <div className="h-16 w-1.5 overflow-hidden rounded-full bg-[#E2E8F0] flex flex-col justify-end">
                <div
                  className="w-full rounded-full bg-gradient-to-t from-[#F5A114] to-[#10B981] transition-all duration-300"
                  style={{ height: `${progressPercent}%` }}
                />
              </div>
            </div>
          </button>
        )}
      </aside>

      {/* MOBILE / TABLET (< xl): Gaveta Deslizante Lateral à Direita */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex justify-end xl:hidden">
          <div
            className="fixed inset-0 bg-[#11182B]/55 backdrop-blur-xs"
            onClick={onCloseMobile ?? onToggleOpen}
          />
          <aside
            id="utility-delivery-checklist-mobile-drawer"
            aria-label="Gaveta de Checklist de Entregas"
            className="relative z-10 h-full w-full max-w-[380px] border-l border-[#CBD5E1] bg-white shadow-2xl"
          >
            {renderPanelBody(true)}
          </aside>
        </div>
      )}
    </>
  );
}
