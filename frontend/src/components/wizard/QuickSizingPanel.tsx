"use client";

import React from "react";
import {
  Cable,
  Cpu,
  Grid2x2,
  Info,
  Loader2,
  Save,
  ShieldCheck,
  TrendingUp,
  Zap,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { formatCurrencyBRL, formatNumberBR } from "@/lib/formatters";
import { MODULE_POWER_OPTIONS, type QuickSizingResponse } from "@/lib/types";
import { cn } from "@/lib/utils";

interface QuickSizingPanelProps {
  sizing: QuickSizingResponse | null;
  loading: boolean;
  saving: boolean;
  modulePowerWp: number;
  onModulePowerChange: (wp: number) => void;
  onSaveProject: () => void;
  canSave: boolean;
}

export function QuickSizingPanel({
  sizing,
  loading,
  saving,
  modulePowerWp,
  onModulePowerChange,
  onSaveProject,
  canSave,
}: QuickSizingPanelProps) {
  return (
    <Card className="sticky top-6 overflow-hidden border-[#CBD5E1]">
      {/* Cabeçalho Deep Navy */}
      <CardHeader className="bg-[#0F172A] text-white pb-5">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F59E0B] text-[#0F172A]">
              <Zap className="h-4 w-4 stroke-[2.5]" />
            </div>
            <div>
              <CardTitle className="text-white text-base">Dimensionamento Rápido</CardTitle>
              <p className="text-xs text-slate-400">Engine determinística em tempo real</p>
            </div>
          </div>
          {loading && <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />}
        </div>

        {/* Seletor de potência do módulo */}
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
                <Badge variant="emerald">Payback ~{formatNumberBR(sizing.estimated_payback_years, 1)} anos</Badge>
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
                Especificação Elétrica & Proteção
              </h4>

              {/* Inversor */}
              <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] bg-white p-3">
                <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F1F5F9] text-[#0F172A]">
                  <Cpu className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[#64748B]">Inversor Indicado</span>
                    <Badge variant="outline" className="font-mono text-[11px]">
                      FDI {formatNumberBR(sizing.fdi_percent, 0)}%
                    </Badge>
                  </div>
                  <p id="sizing-inverter-model" className="mt-0.5 text-sm font-bold text-[#0F172A]">
                    {sizing.inverter_model}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">
                    {sizing.inverter_phase} · {sizing.string_configuration}
                  </p>
                </div>
              </div>

              {/* Disjuntor */}
              <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] bg-white p-3">
                <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F1F5F9] text-[#0F172A]">
                  <ShieldCheck className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[#64748B]">Disjuntor de Proteção CA</span>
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
                    <span className="text-xs font-semibold text-[#64748B]">Seção dos Cabos (CA / CC)</span>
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

              {/* Módulo sugerido */}
              <div className="flex items-center gap-2 rounded-lg bg-[#F8FAFC] px-3 py-2 text-xs text-[#475569]">
                <Grid2x2 className="h-3.5 w-3.5 shrink-0 text-[#64748B]" />
                <span className="truncate">
                  Ref. Módulo: <strong className="text-[#0F172A]">{sizing.module_model}</strong>
                </span>
              </div>
            </div>

            {/* Notas normativas */}
            {sizing.engineering_notes.length > 0 && (
              <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 space-y-1.5">
                {sizing.engineering_notes.map((note, idx) => (
                  <div key={idx} className="flex items-start gap-2 text-[11px] leading-relaxed text-[#475569]">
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
  );
}
