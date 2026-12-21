"use client";

import React, { useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  Cpu,
  Eye,
  Grid2x2,
  Loader2,
  Save,
  TrendingUp,
  Zap,
} from "lucide-react";

import {
  DatasheetPreviewModal,
  type DatasheetPreviewTarget,
} from "@/components/sizing/DatasheetPreviewModal";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { formatCurrencyBRL, formatKwpBR, formatNumberBR } from "@/lib/formatters";
import type { QuickSizingResponse } from "@/lib/types";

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
  onGoToClientStep: () => void;
  onSaveProject: () => void;
  canSave: boolean;
  kitMode?: boolean;
  sizingError?: string;
  reference?: QuickSizingResponse | null;
}

export function QuickSizingPanel({
  sizing,
  loading,
  saving,
  onGoToClientStep,
  onSaveProject,
  canSave,
  kitMode,
  sizingError,
  reference,
}: QuickSizingPanelProps) {
  const [showElectrical, setShowElectrical] = useState(false);
  const [previewTarget, setPreviewTarget] = useState<DatasheetPreviewTarget | null>(null);

  const bom = sizing?.bom;
  const critical = bom?.alerts.filter((item) => item.level === "error") ?? [];
  const warnings = bom?.alerts.filter((item) => item.level === "warning") ?? [];

  function openPreview(kind: "module" | "inverter") {
    if (!sizing) return;
    if (kind === "module" && sizing.module_datasheet_url) {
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
    } else if (kind === "inverter" && sizing.inverter_datasheet_url) {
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

  return (
    <>
      <Card id="card-system-summary" className="scroll-mt-20 overflow-hidden border-[#CBD5E1] shadow-sm [overflow-wrap:anywhere]">
        {/* Cabeçalho enxuto */}
        <CardHeader className="bg-[#0F172A] text-white py-4 px-5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F59E0B] text-[#0F172A]">
                <Zap className="h-4 w-4 stroke-[2.5]" />
              </div>
              <div>
                <CardTitle className="text-white text-sm font-bold">Resumo do Sistema</CardTitle>
                <p className="text-[11px] text-slate-400">Atualizado em tempo real</p>
              </div>
            </div>
            {loading && <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />}
          </div>
        </CardHeader>

        <CardContent className="p-5 space-y-4">
          {!sizing ? (
            <div className="space-y-3 text-xs text-slate-600" role="status">
              {kitMode && reference && !loading && !sizingError && (
                <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <p className="font-semibold text-slate-900">Referência para comparar os kits</p>
                  <p className="flex flex-wrap justify-between gap-1">
                    Consumo médio <strong>{formatNumberBR(reference.average_consumption_kwh, 0)} kWh/mês</strong>
                  </p>
                  <p className="flex flex-wrap justify-between gap-1">
                    Potência estimada <strong>{formatKwpBR(reference.system_power_kwp)} kWp</strong>
                  </p>
                  <p className="flex flex-wrap justify-between gap-1">
                    Ligação <strong>{reference.connection_type} · {reference.utility_company}</strong>
                  </p>
                </div>
              )}
              <p className="leading-relaxed">
                {loading ? "Calculando dimensionamento…" : sizingError || (kitMode
                  ? "Selecione um kit para ver a geração, os preços e os alertas. Confira a tensão disponível no local."
                  : "Confira os dados de consumo para calcular o sistema.")}
              </p>
            </div>
          ) : (
            <>
              {/* 2 KPIs principais */}
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                    Potência
                  </p>
                  <p
                    id="sizing-system-kwp"
                    className="mt-1 font-mono text-2xl font-extrabold text-[#0F172A] tabular-nums"
                  >
                    {formatKwpBR(sizing.system_power_kwp)}{" "}
                    <span className="text-xs font-bold text-[#64748B]">kWp</span>
                  </p>
                  <p id="sizing-module-count" className="mt-0.5 text-[11px] text-[#64748B]">
                    {sizing.module_count} módulos × {sizing.module_power_wp} Wp
                  </p>
                </div>

                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                    Geração
                  </p>
                  <p className="mt-1 font-mono text-2xl font-extrabold text-[#0F172A] tabular-nums">
                    {formatNumberBR(sizing.estimated_monthly_generation_kwh, 0)}{" "}
                    <span className="text-xs font-bold text-[#64748B]">kWh</span>
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#64748B]">
                    por mês · área ~{formatNumberBR(sizing.estimated_roof_area_m2, 0)} m²
                  </p>
                </div>
              </div>

              {/* Economia destacada */}
              <div className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wide text-[#047857]">
                    <TrendingUp className="h-3.5 w-3.5 text-[#10B981]" />
                    Economia Estimada
                  </span>
                  {!bom?.totals.unpriced && sizing.estimated_payback_years != null && sizing.estimated_payback_years > 0 && (
                    <Badge variant="emerald" className="text-[10px]">
                      Payback ~{formatNumberBR(sizing.estimated_payback_years, 1)} anos
                    </Badge>
                  )}
                </div>
                <p
                  id="sizing-monthly-savings"
                  className="mt-1.5 font-mono text-2xl font-extrabold text-[#047857] tabular-nums"
                >
                  {formatCurrencyBRL(sizing.estimated_monthly_savings_brl)}
                  <span className="text-xs font-semibold text-[#059669]">/mês</span>
                </p>
                <p className="mt-0.5 text-[11px] text-[#065F46] font-mono">
                  {formatCurrencyBRL(sizing.estimated_annual_savings_brl)}/ano
                </p>
              </div>

              {bom && (
                <div className="space-y-2 text-xs">
                  <div className="rounded-xl border border-slate-200 p-3">
                    <p className="flex flex-wrap items-center justify-between gap-1">
                      <span>{bom.totals.unpriced ? "Valor parcial" : "Valor final"}</span>
                      <strong className="font-mono text-sm">
                        {bom.totals.unpriced === bom.items.length ? "Não precificado" : formatCurrencyBRL(bom.totals.final)}
                      </strong>
                    </p>
                    {bom.totals.unpriced > 0 && (
                      <p className="mt-1 text-amber-800">{bom.totals.unpriced} de {bom.items.length} itens sem preço. Complete os valores antes da proposta.</p>
                    )}
                  </div>
                  {critical.map(a => <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800" key={a.code}>{a.message}</p>)}
                  {warnings.length > 0 && (
                    <details className="rounded-lg bg-amber-50 px-3 py-2.5 text-amber-900">
                      <summary className="cursor-pointer font-semibold">{warnings.length} avisos técnicos para revisar</summary>
                      <ul className="mt-2 list-disc space-y-1.5 pl-4 leading-relaxed">
                        {warnings.map(a => <li key={a.code}>{a.message}</li>)}
                      </ul>
                    </details>
                  )}
                </div>
              )}

              {/* Equipamentos (compacto) */}
              <div className="space-y-2">
                <span className="block text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                  Equipamentos Selecionados
                </span>

                <div className="rounded-xl border border-[#E2E8F0] bg-white divide-y divide-[#F1F5F9]">
                  {/* Módulo */}
                  <div className="flex items-center justify-between gap-2 px-3 py-2.5">
                    <div className="flex items-center gap-2 min-w-0">
                      <Grid2x2 className="h-4 w-4 shrink-0 text-[#64748B]" />
                      <div className="min-w-0">
                        <p className="text-[10px] font-semibold text-[#64748B]">Módulo</p>
                        <p className="text-xs font-bold text-[#0F172A]" title={sizing.module_model}>
                          {sizing.module_model}
                        </p>
                      </div>
                    </div>
                    {sizing.module_datasheet_url && (
                      <button
                        type="button"
                        onClick={() => openPreview("module")}
                        className="shrink-0 inline-flex items-center gap-1 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-1 text-[10px] font-bold text-[#0F172A] hover:border-[#F59E0B] cursor-pointer"
                      >
                        <Eye className="h-3 w-3 text-[#F59E0B]" />
                        PDF
                      </button>
                    )}
                  </div>

                  {/* Inversor */}
                  <div className="flex items-center justify-between gap-2 px-3 py-2.5">
                    <div className="flex items-center gap-2 min-w-0">
                      <Cpu className="h-4 w-4 shrink-0 text-[#64748B]" />
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="text-[10px] font-semibold text-[#64748B]">Inversor</span>
                          <span className="font-mono text-[10px] font-semibold text-[#475569]">
                            · FDI {formatNumberBR(sizing.fdi_percent, 0)}%
                          </span>
                        </div>
                        <p
                          id="sizing-inverter-model"
                          className="text-xs font-bold text-[#0F172A]"
                          title={sizing.inverter_model}
                        >
                          {sizing.inverter_model}
                        </p>
                      </div>
                    </div>
                    {sizing.inverter_datasheet_url && (
                      <button
                        type="button"
                        onClick={() => openPreview("inverter")}
                        className="shrink-0 inline-flex items-center gap-1 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-1 text-[10px] font-bold text-[#0F172A] hover:border-[#F59E0B] cursor-pointer"
                      >
                        <Eye className="h-3 w-3 text-[#F59E0B]" />
                        PDF
                      </button>
                    )}
                  </div>
                </div>
              </div>

              {/* Detalhes elétricos recolhíveis */}
              <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC]">
                <button
                  id="btn-toggle-electrical-details"
                  type="button"
                  onClick={() => setShowElectrical((v) => !v)}
                  className="flex w-full items-center justify-between px-3 py-2 text-xs font-semibold text-[#475569] hover:text-[#0F172A] cursor-pointer"
                >
                  <span>Proteção elétrica e cabos</span>
                  {showElectrical ? (
                    <ChevronUp className="h-3.5 w-3.5" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5" />
                  )}
                </button>
                {showElectrical && (
                  <div className="border-t border-[#E2E8F0] px-3 py-2.5 space-y-1.5 text-[11px] text-[#475569]">
                    <div className="flex justify-between gap-2">
                      <span>Disjuntor CA:</span>
                      <strong id="sizing-breaker" className="text-[#0F172A] text-right">
                        {sizing.breaker_rating_a}A ({sizing.breaker_poles})
                      </strong>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span>Cabos CA / CC:</span>
                      <strong id="sizing-ac-cable" className="font-mono text-[#0F172A]">
                        {sizing.ac_cable_section_mm2} mm² / {sizing.dc_cable_section_mm2} mm²
                      </strong>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span>Queda de tensão CA:</span>
                      <strong className="font-mono text-[#047857]">
                        {formatNumberBR(sizing.voltage_drop_percent, 2)}%
                      </strong>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span>Arranjo:</span>
                      <strong className="text-[#0F172A] text-right">
                        {sizing.string_configuration}
                      </strong>
                    </div>
                  </div>
                )}
              </div>

              <Separator />

              {/* CTA final */}
              <Button
                id="btn-save-project"
                type="button"
                size="lg"
                className="w-full"
                disabled={!canSave || saving || loading || critical.length > 0 || (kitMode && !bom)}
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
                    {kitMode ? "Criar projeto com kit" : "Salvar Projeto Fotovoltaico"}
                  </>
                )}
              </Button>

              {!canSave && (
                <p className="text-center text-[11px] text-amber-700">
                  Preencha o <strong>Nome do Cliente</strong> e o <strong>Endereço</strong> na{" "}
                  <button
                    type="button"
                    onClick={onGoToClientStep}
                    className="underline font-bold cursor-pointer"
                  >
                    Etapa 1
                  </button>{" "}
                  para salvar.
                </p>
              )}
            </>
          )}
        </CardContent>
      </Card>

      <DatasheetPreviewModal target={previewTarget} onClose={() => setPreviewTarget(null)} />
    </>
  );
}
