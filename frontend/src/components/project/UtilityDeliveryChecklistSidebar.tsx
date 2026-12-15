"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Circle,
  ClipboardCheck,
  Clock,
  ExternalLink,
  Loader2,
  RefreshCw,
  Save,
  ShieldAlert,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { getProjectDeliveryChecklist, updateProjectDeliveryChecklist } from "@/lib/api";
import type {
  DeliveryActionTab,
  ProjectDeliveryChecklist,
  ProjectDeliveryChecklistItem,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface UtilityDeliveryChecklistSidebarProps {
  projectId: string;
  utilityCompany: string;
  /** Chave incremental para forçar reload quando o projeto ou aba homologação/perfil atualizar */
  refreshSignal?: number;
  onNavigateTab: (tab: Exclude<DeliveryActionTab, "perfil">) => void;
}

const ACTION_TAB_LABELS: Record<DeliveryActionTab, string> = {
  tecnico: "Ver Anexos",
  proposta: "Proposta",
  art: "Abrir ART",
  cad: "Abrir CAD",
  homologacao: "Homologação",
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
  onNavigateTab,
}: UtilityDeliveryChecklistSidebarProps) {
  const [checklist, setChecklist] = useState<ProjectDeliveryChecklist | null>(null);
  const [loading, setLoading] = useState(true);
  const [togglingCode, setTogglingCode] = useState<string | null>(null);
  const [filterMode, setFilterMode] = useState<"all" | "pending" | "mandatory">("all");
  const [protocolInput, setProtocolInput] = useState("");
  const [savingProtocol, setSavingProtocol] = useState(false);
  const [protocolSavedMsg, setProtocolSavedMsg] = useState(false);

  const handleRefresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getProjectDeliveryChecklist(projectId);
      setChecklist(data);
      setProtocolInput(data.protocol_number || "");
    } catch {
      // mantém estado atual em erro transitório
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    let active = true;
    getProjectDeliveryChecklist(projectId)
      .then((data) => {
        if (!active) return;
        setChecklist(data);
        setProtocolInput(data.protocol_number || "");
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
  }, [projectId, utilityCompany, refreshSignal]);

  async function handleToggleItem(item: ProjectDeliveryChecklistItem) {
    setTogglingCode(item.code);
    try {
      const nextChecked = !item.manual_checked;
      const updated = await updateProjectDeliveryChecklist(projectId, {
        toggle_code: item.code,
        checked: nextChecked,
      });
      setChecklist(updated);
    } finally {
      setTogglingCode(null);
    }
  }

  async function handleSaveProtocol(e: React.FormEvent) {
    e.preventDefault();
    setSavingProtocol(true);
    setProtocolSavedMsg(false);
    try {
      const updated = await updateProjectDeliveryChecklist(projectId, {
        protocol_number: protocolInput,
        toggle_code: protocolInput.trim() ? "protocolo_portal" : undefined,
        checked: protocolInput.trim() ? true : undefined,
      });
      setChecklist(updated);
      setProtocolSavedMsg(true);
      setTimeout(() => setProtocolSavedMsg(false), 2600);
    } finally {
      setSavingProtocol(false);
    }
  }

  const visibleItems = (checklist?.items || []).filter((item) => {
    if (filterMode === "pending") return !item.completed;
    if (filterMode === "mandatory") return item.requirement_level === "obrigatorio";
    return true;
  });

  return (
    <Card
      id="utility-delivery-checklist-sidebar"
      className="overflow-hidden border-[#CBD5E1] xl:sticky xl:top-6"
    >
      {/* Cabeçalho Navy Oficial com Identificação da Concessionária */}
      <div className="bg-[#11182B] px-4 py-4 text-white border-b-2 border-[#F5A114]">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-[#F5A114]">
              <ClipboardCheck className="h-3.5 w-3.5 shrink-0" />
              Checklist de Entregas
            </div>
            <h2 className="mt-1 font-display text-sm font-extrabold leading-snug text-white truncate">
              {checklist?.utility_key || utilityCompany}
            </h2>
            {checklist && (
              <p className="mt-0.5 text-[11px] text-slate-300 leading-snug">
                {checklist.norm_code} · {checklist.states.join("/")}
              </p>
            )}
          </div>

          <button
            type="button"
            onClick={handleRefresh}
            disabled={loading}
            title="Revalidar checklist de entregas"
            className="rounded-lg bg-white/10 p-1.5 text-slate-200 hover:bg-white/20 transition-colors cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} />
          </button>
        </div>

        {/* Progresso das entregas obrigatórias */}
        {checklist && (
          <div className="mt-3 space-y-1.5">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-slate-300 font-medium">
                Obrigatórios: <strong className="text-white">{checklist.mandatory_completed}/{checklist.mandatory_total}</strong>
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

            <div className="flex flex-wrap items-center justify-between gap-1 pt-1 text-[10px] text-slate-300">
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3 w-3 text-[#F5A114]" />
                Orç. {checklist.budget_deadline_days}d · Vistoria {checklist.inspection_deadline_days}d úteis
              </span>
              {checklist.portal_url && (
                <a
                  href={checklist.portal_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-0.5 font-semibold text-[#F5A114] hover:underline"
                >
                  Portal GD
                  <ExternalLink className="h-2.5 w-2.5" />
                </a>
              )}
            </div>
          </div>
        )}
      </div>

      <CardContent className="p-3.5 space-y-3">
        {checklist?.requires_visible_ac_disconnect && (
          <div className="flex items-start gap-2 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-2.5 text-[11px] text-[#92400E]">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#D97706]" />
            <span>
              <strong>Exigência {checklist.utility_key}:</strong> prever Seccionadora Visível CA (DSV) com bloqueio LOTO no diagrama.
            </span>
          </div>
        )}

        {/* Filtros rápidos */}
        <div className="grid grid-cols-3 gap-1 rounded-lg bg-[#F1F5F9] p-1">
          {(
            [
              { id: "all", label: `Todos (${checklist?.total_items ?? 0})` },
              {
                id: "pending",
                label: `Pendentes (${(checklist?.total_items ?? 0) - (checklist?.total_completed ?? 0)})`,
              },
              { id: "mandatory", label: `Obrig. (${checklist?.mandatory_total ?? 0})` },
            ] as const
          ).map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setFilterMode(f.id)}
              className={cn(
                "rounded-md px-1.5 py-1 text-[10px] font-bold transition-colors cursor-pointer",
                filterMode === f.id
                  ? "bg-white text-[#11182B] shadow-xs"
                  : "text-[#64748B] hover:text-[#11182B]",
              )}
            >
              {f.label}
            </button>
          ))}
        </div>

        {/* Lista de Entregas Exigidas pela Concessionária */}
        {loading && !checklist ? (
          <div className="flex items-center justify-center gap-2 py-10 text-xs text-[#64748B]">
            <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" />
            Carregando exigências da concessionária...
          </div>
        ) : visibleItems.length === 0 ? (
          <div className="rounded-lg border border-[#A7F3D0] bg-[#ECFDF5] p-3 text-center text-xs font-semibold text-[#047857]">
            Todos os itens deste filtro estão concluídos!
          </div>
        ) : (
          <div className="space-y-2 max-h-[540px] overflow-y-auto pr-0.5">
            {visibleItems.map((item) => {
              const lvl = LEVEL_BADGE[item.requirement_level];
              const isBusy = togglingCode === item.code;
              return (
                <div
                  key={item.code}
                  id={`delivery-item-${item.code}`}
                  className={cn(
                    "rounded-xl border p-2.5 transition-all",
                    item.completed
                      ? "border-[#A7F3D0] bg-[#ECFDF5]/45"
                      : item.auto_status === "warning"
                        ? "border-[#FDE68A] bg-[#FFFBEB]/60"
                        : "border-[#E2E8F0] bg-white hover:border-[#CBD5E1]",
                  )}
                >
                  <div className="flex items-start gap-2">
                    <button
                      id={`btn-toggle-delivery-${item.code}`}
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleToggleItem(item)}
                      title={
                        item.manual_checked
                          ? "Desmarcar confirmação manual"
                          : "Marcar item como entregue / conferido"
                      }
                      className="mt-0.5 shrink-0 cursor-pointer disabled:opacity-50"
                    >
                      {isBusy ? (
                        <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" />
                      ) : item.completed ? (
                        <CheckCircle2 className="h-4 w-4 text-[#10B981]" />
                      ) : item.auto_status === "warning" ? (
                        <AlertTriangle className="h-4 w-4 text-[#D97706]" />
                      ) : (
                        <Circle className="h-4 w-4 text-[#94A3B8] hover:text-[#11182B]" />
                      )}
                    </button>

                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex flex-wrap items-center gap-1">
                        <span
                          className={cn(
                            "rounded border px-1.5 py-0.5 text-[9px] font-bold uppercase",
                            lvl.className,
                          )}
                        >
                          {lvl.label}
                        </span>
                        <span className="truncate font-mono text-[9px] text-[#64748B]">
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

                      <p className="text-[11px] leading-snug text-[#475569]">
                        {item.auto_detail}
                      </p>

                      <div className="flex items-center justify-between gap-2 pt-0.5">
                        <span className="text-[10px] text-[#64748B]">
                          {item.is_auto_verified
                            ? "Auto-validado"
                            : item.manual_checked
                              ? "Conferido manualmente"
                              : "Clique no círculo p/ confirmar"}
                        </span>

                        {item.action_tab &&
                          (item.action_tab === "perfil" ? (
                            <Link
                              href="/perfil"
                              className="inline-flex items-center gap-0.5 text-[10px] font-bold text-[#11182B] hover:text-[#D98B08]"
                            >
                              {ACTION_TAB_LABELS[item.action_tab]}
                              <ArrowUpRight className="h-3 w-3" />
                            </Link>
                          ) : (
                            <button
                              type="button"
                              onClick={() => onNavigateTab(item.action_tab as Exclude<DeliveryActionTab, "perfil">)}
                              className="inline-flex items-center gap-0.5 text-[10px] font-bold text-[#11182B] hover:text-[#D98B08] cursor-pointer"
                            >
                              {ACTION_TAB_LABELS[item.action_tab]}
                              <ArrowUpRight className="h-3 w-3" />
                            </button>
                          ))}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Registro de Protocolo na Concessionária */}
        {checklist && (
          <form
            onSubmit={handleSaveProtocol}
            className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 space-y-2"
          >
            <div className="flex items-center justify-between gap-1">
              <label
                htmlFor="delivery-protocol-input"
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
                id="delivery-protocol-input"
                value={protocolInput}
                onChange={(e) => setProtocolInput(e.target.value)}
                placeholder="Ex: GD-2026-004829"
                className="h-8 bg-white font-mono text-xs"
              />
              <Button
                id="btn-save-delivery-protocol"
                type="submit"
                size="sm"
                variant="navy"
                className="h-8 shrink-0 px-2.5"
                disabled={savingProtocol}
              >
                {savingProtocol ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Save className="h-3.5 w-3.5" />
                )}
              </Button>
            </div>
          </form>
        )}
      </CardContent>
    </Card>
  );
}
