"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Cable,
  Cpu,
  Eye,
  FileCheck2,
  Grid2x2,
  Info,
  Loader2,
  Minus,
  Plus,
  RefreshCw,
  Save,
  ShieldCheck,
  Sliders,
  Star,
  TrendingUp,
  Zap,
} from "lucide-react";

import {
  DatasheetPreviewModal,
  equipmentDocToPreviewTarget,
  type DatasheetPreviewTarget,
} from "@/components/sizing/DatasheetPreviewModal";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { listEquipmentLibrary, syncEquipmentSuppliers } from "@/lib/api";
import { formatCurrencyBRL, formatNumberBR } from "@/lib/formatters";
import {
  MODULE_POWER_OPTIONS,
  ROOF_STRUCTURE_TYPES,
  type EquipmentDocument,
  type InverterTopologyType,
  type QuickSizingResponse,
} from "@/lib/types";
import { cn } from "@/lib/utils";

export interface CompleteSizingOverrides {
  moduleDocId: string | null;
  inverterDocId: string | null;
  moduleCountOverride: number | null;
  inverterQuantity: number | null;
  structureType: string;
}

interface QuickSizingPanelProps {
  sizing: QuickSizingResponse | null;
  loading: boolean;
  saving: boolean;
  modulePowerWp: number;
  onModulePowerChange: (wp: number) => void;
  completeOverrides: CompleteSizingOverrides;
  onCompleteOverridesChange: (next: CompleteSizingOverrides) => void;
  onSaveProject: () => void;
  canSave: boolean;
}

export function QuickSizingPanel({
  sizing,
  loading,
  saving,
  modulePowerWp,
  onModulePowerChange,
  completeOverrides,
  onCompleteOverridesChange,
  onSaveProject,
  canSave,
}: QuickSizingPanelProps) {
  const [sizingMode, setSizingMode] = useState<"quick" | "complete">("quick");
  const [library, setLibrary] = useState<EquipmentDocument[]>([]);
  const [libLoading, setLibLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);
  const [invTypeFilter, setInvTypeFilter] = useState<"ALL" | InverterTopologyType>("ALL");
  const [popularOnly, setPopularOnly] = useState(false);
  const [previewTarget, setPreviewTarget] = useState<DatasheetPreviewTarget | null>(null);
  const [previewTab, setPreviewTab] = useState<"datasheet" | "inmetro">("datasheet");

  useEffect(() => {
    let mounted = true;
    listEquipmentLibrary()
      .then((docs) => {
        if (mounted) setLibrary(docs);
      })
      .catch(() => {
        // fallback silencioso
      })
      .finally(() => {
        if (mounted) setLibLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const modules = useMemo(
    () =>
      library.filter((d) => d.category === "module" && (!popularOnly || d.is_popular)),
    [library, popularOnly],
  );

  const inverters = useMemo(
    () =>
      library.filter((d) => {
        if (d.category !== "inverter") return false;
        if (popularOnly && !d.is_popular) return false;
        if (invTypeFilter !== "ALL") {
          const t = (d.specs_json?.inverter_type || "string").toString();
          if (t !== invTypeFilter) return false;
        }
        return true;
      }),
    [library, popularOnly, invTypeFilter],
  );

  const selectedModuleDoc = useMemo(() => {
    const id = completeOverrides.moduleDocId || sizing?.selected_module_doc_id;
    return library.find((d) => d.id === id) || null;
  }, [library, completeOverrides.moduleDocId, sizing?.selected_module_doc_id]);

  const selectedInverterDoc = useMemo(() => {
    const id = completeOverrides.inverterDocId || sizing?.selected_inverter_doc_id;
    return library.find((d) => d.id === id) || null;
  }, [library, completeOverrides.inverterDocId, sizing?.selected_inverter_doc_id]);

  async function handleSyncSuppliers() {
    setSyncing(true);
    setSyncMessage(null);
    try {
      const res = await syncEquipmentSuppliers();
      const updatedDocs = await listEquipmentLibrary();
      setLibrary(updatedDocs);
      setSyncMessage(
        `${res.total_synced} equipamentos sincronizados (${res.official_datasheets_count} datasheets oficiais de ${res.suppliers_count} distribuidores BR).`,
      );
    } catch {
      setSyncMessage("Não foi possível atualizar o catálogo agora.");
    } finally {
      setSyncing(false);
    }
  }

  function openPreview(kind: "module" | "inverter", tab: "datasheet" | "inmetro" = "datasheet") {
    setPreviewTab(tab);
    if (kind === "module") {
      if (selectedModuleDoc) {
        setPreviewTarget(equipmentDocToPreviewTarget(selectedModuleDoc));
        return;
      }
      if (sizing?.module_datasheet_url) {
        setPreviewTarget({
          title: sizing.module_model,
          brand: sizing.module_brand,
          powerLabel: `${sizing.module_power_wp} Wp`,
          category: "module",
          inmetroRegistry: sizing.module_inmetro_registry,
          datasheetUrl: sizing.module_datasheet_url,
          inmetroUrl: sizing.module_inmetro_url,
          sourceType: "official_pdf",
          specs: {
            voc_v: sizing.module_voc_v,
            vmpp_v: sizing.module_vmpp_v,
            isc_a: sizing.module_isc_a,
            efficiency_pct: sizing.module_efficiency_pct,
          },
        });
      }
    } else {
      if (selectedInverterDoc) {
        setPreviewTarget(equipmentDocToPreviewTarget(selectedInverterDoc));
        return;
      }
      if (sizing?.inverter_datasheet_url) {
        setPreviewTarget({
          title: sizing.inverter_model,
          brand: sizing.inverter_brand,
          powerLabel: `${formatNumberBR(sizing.inverter_unit_power_kw || sizing.inverter_power_kw, 1)} kW`,
          category: "inverter",
          inmetroRegistry: sizing.inverter_inmetro_registry,
          datasheetUrl: sizing.inverter_datasheet_url,
          inmetroUrl: sizing.inverter_inmetro_url,
          sourceType: "official_pdf",
          specs: {
            power_kw: sizing.inverter_unit_power_kw || sizing.inverter_power_kw,
            phase: sizing.inverter_phase,
            mppt_count: sizing.inverter_mppt_count,
            max_dc_voltage_v: sizing.inverter_max_dc_v,
          },
        });
      }
    }
  }

  function handleSelectMode(mode: "quick" | "complete") {
    setSizingMode(mode);
    if (mode === "quick") {
      onCompleteOverridesChange({
        moduleDocId: null,
        inverterDocId: null,
        moduleCountOverride: null,
        inverterQuantity: null,
        structureType: completeOverrides.structureType,
      });
    }
  }

  return (
    <>
      <Card className="sticky top-6 overflow-hidden border-[#CBD5E1]">
        {/* Cabeçalho Deep Navy */}
        <CardHeader className="bg-[#0F172A] text-white pb-5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F59E0B] text-[#0F172A]">
                {sizingMode === "complete" ? (
                  <Sliders className="h-4 w-4 stroke-[2.5]" />
                ) : (
                  <Zap className="h-4 w-4 stroke-[2.5]" />
                )}
              </div>
              <div>
                <CardTitle className="text-white text-base">
                  {sizingMode === "complete"
                    ? "Dimensionamento Completo"
                    : "Dimensionamento Rápido"}
                </CardTitle>
                <p className="text-xs text-slate-400">
                  {sizingMode === "complete"
                    ? "Escolha os equipamentos + datasheets no dossiê"
                    : "Engine determinística em tempo real"}
                </p>
              </div>
            </div>
            {loading && <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />}
          </div>

          {/* Alternador Rápido vs Dimensionamento Completo */}
          <div className="mt-3 grid grid-cols-2 gap-1.5 rounded-xl bg-white/10 p-1">
            <button
              id="btn-mode-quick-sizing"
              type="button"
              onClick={() => handleSelectMode("quick")}
              className={cn(
                "flex items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs font-bold transition-all cursor-pointer",
                sizingMode === "quick"
                  ? "bg-[#F59E0B] text-[#0F172A] shadow-xs"
                  : "text-slate-300 hover:text-white",
              )}
            >
              <Zap className="h-3.5 w-3.5" />
              Rápido
            </button>
            <button
              id="btn-mode-complete-sizing"
              type="button"
              onClick={() => handleSelectMode("complete")}
              className={cn(
                "flex items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs font-bold transition-all cursor-pointer",
                sizingMode === "complete"
                  ? "bg-[#F59E0B] text-[#0F172A] shadow-xs"
                  : "text-slate-300 hover:text-white",
              )}
            >
              <Sliders className="h-3.5 w-3.5" />
              Escolher Equipamentos
            </button>
          </div>

          {/* Controles do Modo Rápido OU Completo */}
          {sizingMode === "quick" ? (
            <div className="mt-4">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Potência do Módulo Fotovoltaico
              </span>
              <div className="mt-1.5 grid grid-cols-4 gap-1.5">
                {MODULE_POWER_OPTIONS.map((wp) => (
                  <button
                    key={wp}
                    type="button"
                    onClick={() => onModulePowerChange(wp)}
                    className={cn(
                      "rounded-lg py-1.5 text-xs font-mono font-bold transition-all cursor-pointer",
                      modulePowerWp === wp
                        ? "bg-[#F59E0B] text-[#0F172A] shadow-xs"
                        : "bg-white/10 text-slate-300 hover:bg-white/15 hover:text-white",
                    )}
                  >
                    {wp} Wp
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mt-4 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <button
                  id="btn-wizard-popular-only"
                  type="button"
                  onClick={() => setPopularOnly((v) => !v)}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] font-semibold transition-all cursor-pointer",
                    popularOnly
                      ? "border-[#F59E0B] bg-[#F59E0B]/20 text-[#FCD34D]"
                      : "border-white/15 bg-white/5 text-slate-300 hover:text-white",
                  )}
                >
                  <Star className={cn("h-3 w-3", popularOnly && "fill-[#F59E0B] text-[#F59E0B]")} />
                  Mais Usados BR
                </button>
                <button
                  id="btn-wizard-sync-suppliers"
                  type="button"
                  disabled={syncing}
                  onClick={handleSyncSuppliers}
                  className="inline-flex items-center gap-1 rounded-md border border-white/15 bg-white/10 px-2 py-1 text-[11px] font-semibold text-white hover:bg-white/20 transition-colors cursor-pointer"
                >
                  {syncing ? (
                    <Loader2 className="h-3 w-3 animate-spin text-[#F59E0B]" />
                  ) : (
                    <RefreshCw className="h-3 w-3 text-[#F59E0B]" />
                  )}
                  Sincronizar Fornecedores
                </button>
              </div>

              {syncMessage && (
                <p className="rounded-lg bg-emerald-500/15 border border-emerald-400/30 px-2.5 py-1.5 text-[11px] text-emerald-200">
                  {syncMessage}
                </p>
              )}

              {/* Seletor de Módulo da Biblioteca */}
              <div className="space-y-1">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-semibold uppercase tracking-wider text-slate-300">
                    Módulo Fotovoltaico ({modules.length})
                  </span>
                  {selectedModuleDoc?.datasheet_url && (
                    <button
                      id="btn-wizard-preview-module-ds"
                      type="button"
                      onClick={() => openPreview("module", "datasheet")}
                      className="inline-flex items-center gap-1 font-bold text-[#F59E0B] hover:underline cursor-pointer"
                    >
                      <Eye className="h-3 w-3" />
                      Averiguar Datasheet
                    </button>
                  )}
                </div>
                <Select
                  id="wizard-select-module-doc"
                  value={completeOverrides.moduleDocId || ""}
                  disabled={libLoading}
                  onChange={(e) => {
                    const nextId = e.target.value || null;
                    const doc = modules.find((m) => m.id === nextId);
                    const wp = Number(doc?.specs_json?.power_wp);
                    if (Number.isFinite(wp) && wp >= 330 && wp <= 750) {
                      onModulePowerChange(Math.round(wp));
                    }
                    onCompleteOverridesChange({
                      ...completeOverrides,
                      moduleDocId: nextId,
                    });
                  }}
                  className="h-9 bg-white text-[#0F172A] text-xs font-medium"
                >
                  <option value="">Automático ({modulePowerWp} Wp mais usado)</option>
                  {modules.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.is_popular ? "★ " : ""}
                      {m.model_name} ({m.power_label})
                    </option>
                  ))}
                </Select>
              </div>

              {/* Filtro de Tipo + Seletor de Inversor */}
              <div className="space-y-1">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-semibold uppercase tracking-wider text-slate-300">
                    Inversor / Micro ({inverters.length})
                  </span>
                  {selectedInverterDoc?.datasheet_url && (
                    <button
                      id="btn-wizard-preview-inverter-ds"
                      type="button"
                      onClick={() => openPreview("inverter", "datasheet")}
                      className="inline-flex items-center gap-1 font-bold text-[#F59E0B] hover:underline cursor-pointer"
                    >
                      <Eye className="h-3 w-3" />
                      Averiguar Datasheet
                    </button>
                  )}
                </div>
                <div className="grid grid-cols-4 gap-1">
                  {(
                    [
                      { id: "ALL", label: "Todos" },
                      { id: "string", label: "String" },
                      { id: "micro", label: "Micro" },
                      { id: "hybrid", label: "Híbrido" },
                    ] as const
                  ).map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setInvTypeFilter(t.id)}
                      className={cn(
                        "rounded py-1 text-[10px] font-bold transition-colors cursor-pointer",
                        invTypeFilter === t.id
                          ? "bg-[#F59E0B] text-[#0F172A]"
                          : "bg-white/10 text-slate-300 hover:bg-white/15",
                      )}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>
                <Select
                  id="wizard-select-inverter-doc"
                  value={completeOverrides.inverterDocId || ""}
                  disabled={libLoading}
                  onChange={(e) =>
                    onCompleteOverridesChange({
                      ...completeOverrides,
                      inverterDocId: e.target.value || null,
                      inverterQuantity: null,
                    })
                  }
                  className="h-9 bg-white text-[#0F172A] text-xs font-medium"
                >
                  <option value="">Automático (ideal p/ potência e fase)</option>
                  {inverters.map((inv) => (
                    <option key={inv.id} value={inv.id}>
                      {inv.is_popular ? "★ " : ""}
                      {inv.model_name} — {inv.specs_json?.phase || "220V"}
                    </option>
                  ))}
                </Select>
              </div>

              {/* Qtd. Módulos + Estrutura */}
              <div className="grid grid-cols-2 gap-2 pt-0.5">
                <div className="space-y-1">
                  <div className="flex items-center justify-between text-[10px] text-slate-300">
                    <span className="uppercase font-semibold">Qtd. Módulos</span>
                    {completeOverrides.moduleCountOverride !== null && (
                      <button
                        type="button"
                        onClick={() =>
                          onCompleteOverridesChange({
                            ...completeOverrides,
                            moduleCountOverride: null,
                          })
                        }
                        className="text-[#F59E0B] underline cursor-pointer"
                      >
                        Auto
                      </button>
                    )}
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() =>
                        onCompleteOverridesChange({
                          ...completeOverrides,
                          moduleCountOverride: Math.max(
                            1,
                            (completeOverrides.moduleCountOverride ?? sizing?.module_count ?? 8) - 1,
                          ),
                        })
                      }
                      className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-white/15 text-white hover:bg-white/25 cursor-pointer"
                    >
                      <Minus className="h-3 w-3" />
                    </button>
                    <Input
                      type="number"
                      min={1}
                      max={2000}
                      value={completeOverrides.moduleCountOverride ?? sizing?.module_count ?? ""}
                      onChange={(e) => {
                        const n = Number.parseInt(e.target.value, 10);
                        onCompleteOverridesChange({
                          ...completeOverrides,
                          moduleCountOverride: Number.isFinite(n) && n >= 1 ? n : null,
                        });
                      }}
                      className="h-8 bg-white text-center font-mono text-xs font-bold text-[#0F172A]"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        onCompleteOverridesChange({
                          ...completeOverrides,
                          moduleCountOverride:
                            (completeOverrides.moduleCountOverride ?? sizing?.module_count ?? 8) + 1,
                        })
                      }
                      className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-white/15 text-white hover:bg-white/25 cursor-pointer"
                    >
                      <Plus className="h-3 w-3" />
                    </button>
                  </div>
                </div>

                <div className="space-y-1">
                  <span className="block text-[10px] font-semibold uppercase text-slate-300">
                    Estrutura
                  </span>
                  <Select
                    value={completeOverrides.structureType}
                    onChange={(e) =>
                      onCompleteOverridesChange({
                        ...completeOverrides,
                        structureType: e.target.value,
                      })
                    }
                    className="h-8 bg-white text-[#0F172A] text-[11px]"
                  >
                    {ROOF_STRUCTURE_TYPES.map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>
            </div>
          )}
        </CardHeader>

        <CardContent className="p-5 space-y-5">
          {!sizing ? (
            <div className="py-8 text-center text-sm text-[#64748B]">
              Carregando cálculo determinístico...
            </div>
          ) : (
            <>
              {/* Potência do Sistema + Módulos */}
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64748B]">
                    Potência do Sistema
                  </p>
                  <p
                    id="sizing-system-kwp"
                    className="mt-1 font-mono text-2xl font-extrabold text-[#0F172A] tabular-nums"
                  >
                    {formatNumberBR(sizing.system_power_kwp, 2)}{" "}
                    <span className="text-sm font-bold text-[#64748B]">kWp</span>
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#64748B] font-mono">
                    Geração ~{formatNumberBR(sizing.estimated_monthly_generation_kwh, 0)} kWh/mês
                  </p>
                </div>

                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64748B]">
                    Módulos ({sizing.module_power_wp} Wp)
                  </p>
                  <p
                    id="sizing-module-count"
                    className="mt-1 font-mono text-2xl font-extrabold text-[#0F172A] tabular-nums"
                  >
                    {sizing.module_count}{" "}
                    <span className="text-sm font-bold text-[#64748B]">un.</span>
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#64748B] font-mono">
                    Área aprox. {formatNumberBR(sizing.estimated_roof_area_m2, 1)} m²
                  </p>
                </div>
              </div>

              {/* Indicador Financeiro em Verde Esmeralda (#10B981) */}
              <div className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] p-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-[#047857]">
                    <TrendingUp className="h-4 w-4 text-[#10B981]" />
                    Economia Estimada
                  </div>
                  <Badge variant="emerald">
                    Payback ~{formatNumberBR(sizing.estimated_payback_years, 1)} anos
                  </Badge>
                </div>

                <div className="mt-2.5 flex items-baseline justify-between gap-2">
                  <div>
                    <p
                      id="sizing-monthly-savings"
                      className="font-mono text-2xl font-extrabold text-[#047857] tabular-nums"
                    >
                      {formatCurrencyBRL(sizing.estimated_monthly_savings_brl)}
                      <span className="text-xs font-semibold text-[#059669]">/mês</span>
                    </p>
                    <p className="mt-0.5 text-xs text-[#065F46] font-mono tabular-nums">
                      {formatCurrencyBRL(sizing.estimated_annual_savings_brl)}/ano ·{" "}
                      {formatCurrencyBRL(sizing.estimated_25y_savings_brl)} em 25 anos
                    </p>
                  </div>
                </div>
              </div>

              <Separator />

              {/* Especificação Elétrica Detalhada */}
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[#475569]">
                  Especificação Elétrica &amp; Proteção
                </h4>

                {/* Inversor */}
                <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] bg-white p-3">
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F1F5F9] text-[#0F172A]">
                    <Cpu className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#64748B]">Inversor Indicado</span>
                      <Badge
                        variant={
                          sizing.fdi_status === "error"
                            ? "destructive"
                            : sizing.fdi_status === "warning"
                              ? "amber"
                              : "outline"
                        }
                        className="font-mono text-[11px]"
                      >
                        FDI {formatNumberBR(sizing.fdi_percent, 0)}%
                      </Badge>
                    </div>
                    <p id="sizing-inverter-model" className="mt-0.5 text-sm font-bold text-[#0F172A]">
                      {sizing.inverter_model}
                    </p>
                    <p className="mt-0.5 text-xs text-[#64748B]">
                      {sizing.inverter_phase} · {sizing.string_configuration}
                    </p>
                    {sizing.inverter_datasheet_url && (
                      <button
                        type="button"
                        onClick={() => openPreview("inverter", "datasheet")}
                        className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-bold text-[#0F172A] underline decoration-[#F59E0B] underline-offset-2 hover:text-[#D97706] cursor-pointer"
                      >
                        <Eye className="h-3 w-3 text-[#F59E0B]" />
                        Averiguar Datasheet PDF
                      </button>
                    )}
                  </div>
                </div>

                {/* Disjuntor */}
                <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] bg-white p-3">
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F1F5F9] text-[#0F172A]">
                    <ShieldCheck className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#64748B]">
                        Disjuntor de Proteção CA
                      </span>
                      <span className="font-mono text-[11px] font-semibold text-[#475569]">
                        Inom {formatNumberBR(sizing.nominal_ac_current_a, 1)} A
                      </span>
                    </div>
                    <p id="sizing-breaker" className="mt-0.5 text-sm font-bold text-[#0F172A]">
                      {sizing.breaker_specification}
                    </p>
                    <p className="mt-0.5 text-xs text-[#64748B]">{sizing.dps_specification}</p>
                  </div>
                </div>

                {/* Cabos CA / CC */}
                <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] bg-white p-3">
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F1F5F9] text-[#0F172A]">
                    <Cable className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#64748B]">
                        Seção dos Cabos (CA / CC)
                      </span>
                      <span className="font-mono text-[11px] font-semibold text-[#047857]">
                        ΔV {formatNumberBR(sizing.voltage_drop_percent, 2)}%
                      </span>
                    </div>
                    <p id="sizing-ac-cable" className="mt-0.5 text-sm font-bold text-[#0F172A]">
                      CA: {sizing.ac_cable_section_mm2} mm² · CC: {sizing.dc_cable_section_mm2} mm²
                    </p>
                    <p className="mt-0.5 text-xs text-[#64748B]">{sizing.ac_cable_specification}</p>
                  </div>
                </div>

                {/* Módulo selecionado + Datasheet */}
                <div className="flex items-center justify-between gap-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2.5 text-xs text-[#475569]">
                  <div className="flex items-center gap-2 min-w-0">
                    <Grid2x2 className="h-3.5 w-3.5 shrink-0 text-[#64748B]" />
                    <span className="truncate">
                      Módulo: <strong className="text-[#0F172A]">{sizing.module_model}</strong>
                    </span>
                  </div>
                  {sizing.module_datasheet_url && (
                    <button
                      type="button"
                      onClick={() => openPreview("module", "datasheet")}
                      className="shrink-0 inline-flex items-center gap-1 rounded border border-[#CBD5E1] bg-white px-2 py-0.5 text-[11px] font-bold text-[#0F172A] hover:border-[#F59E0B] cursor-pointer"
                    >
                      <Eye className="h-3 w-3 text-[#F59E0B]" />
                      Datasheet
                    </button>
                  )}
                </div>

                {/* Indicação de inclusão no dossiê */}
                {(sizing.module_datasheet_url || sizing.inverter_datasheet_url) && (
                  <div className="flex items-center gap-2 rounded-lg border border-[#A7F3D0] bg-[#ECFDF5]/60 px-3 py-2 text-[11px] font-medium text-[#065F46]">
                    <FileCheck2 className="h-3.5 w-3.5 shrink-0 text-[#10B981]" />
                    <span>
                      Datasheets oficiais e registros INMETRO dos equipamentos selecionados serão
                      incluídos automaticamente no Dossiê.
                    </span>
                  </div>
                )}
              </div>

              {/* Notas normativas */}
              {sizing.engineering_notes.length > 0 && (
                <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 space-y-1.5">
                  {sizing.engineering_notes.map((note, idx) => (
                    <div
                      key={idx}
                      className="flex items-start gap-2 text-[11px] leading-relaxed text-[#475569]"
                    >
                      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#64748B]" />
                      <span>{note}</span>
                    </div>
                  ))}
                </div>
              )}

              {/* Ação principal */}
              <Button
                id="btn-save-project"
                type="button"
                size="lg"
                className="w-full"
                disabled={!canSave || saving}
                onClick={onSaveProject}
              >
                {saving ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Salvando projeto...
                  </>
                ) : (
                  <>
                    <Save className="h-4 w-4" />
                    Salvar Projeto Fotovoltaico
                  </>
                )}
              </Button>
            </>
          )}
        </CardContent>
      </Card>

      <DatasheetPreviewModal
        target={previewTarget}
        initialDoc={previewTab}
        onClose={() => setPreviewTarget(null)}
      />
    </>
  );
}
