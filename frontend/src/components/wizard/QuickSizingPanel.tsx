"use client";

import React, { useState } from "react";
import {
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Cpu,
  Eye,
  Grid2x2,
  Loader2,
  Save,
  Sliders,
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
import { formatCurrencyBRL, formatNumberBR } from "@/lib/formatters";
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
  currentStep: 1 | 2 | 3;
  onGoToStep: (step: 1 | 2 | 3) => void;
  onSaveProject: () => void;
  canSave: boolean;
}

export function QuickSizingPanel({
  sizing,
  loading,
  saving,
  currentStep,
  onGoToStep,
  onSaveProject,
  canSave,
}: QuickSizingPanelProps) {
  const [showElectrical, setShowElectrical] = useState(false);
  const [previewTarget, setPreviewTarget] = useState<DatasheetPreviewTarget | null>(null);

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
      <Card className="sticky top-6 overflow-hidden border-[#CBD5E1] shadow-sm">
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
            <div className="py-8 text-center text-xs text-[#64748B]">
              Calculando dimensionamento...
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
                    {formatNumberBR(sizing.system_power_kwp, 2)}{" "}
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
                  <Badge variant="emerald" className="text-[10px]">
                    Payback ~{formatNumberBR(sizing.estimated_payback_years, 1)} anos
                  </Badge>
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

              {/* Equipamentos (compacto) */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                    Equipamentos
                  </span>
                  {currentStep !== 3 && (
                    <button
                      type="button"
                      onClick={() => onGoToStep(3)}
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#0F172A] hover:text-[#D97706] cursor-pointer"
                    >
                      <Sliders className="h-3 w-3 text-[#F59E0B]" />
                      Personalizar
                    </button>
                  )}
                </div>

                <div className="rounded-xl border border-[#E2E8F0] bg-white divide-y divide-[#F1F5F9]">
                  {/* Módulo */}
                  <div className="flex items-center justify-between gap-2 px-3 py-2.5">
                    <div className="flex items-center gap-2 min-w-0">
                      <Grid2x2 className="h-4 w-4 shrink-0 text-[#64748B]" />
                      <div className="min-w-0">
                        <p className="text-[10px] font-semibold text-[#64748B]">Módulo</p>
                        <p className="truncate text-xs font-bold text-[#0F172A]" title={sizing.module_model}>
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
                          className="truncate text-xs font-bold text-[#0F172A]"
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

              {/* Detalhes elétricos recolhíveis (limpo por padrão) */}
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

              {/* CTA contextual ao passo atual */}
              {currentStep < 3 ? (
                <div className="space-y-2">
                  <Button
                    id="btn-sidebar-next-step"
                    type="button"
                    size="lg"
                    className="w-full"
                    onClick={() => onGoToStep((currentStep + 1) as 2 | 3)}
                  >
                    {currentStep === 1 ? "Continuar: Dados do Cliente" : "Continuar: Equipamentos"}
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                  {canSave && (
                    <Button
                      id="btn-save-project"
                      type="button"
                      variant="outline"
                      size="sm"
                      className="w-full"
                      disabled={saving}
                      onClick={onSaveProject}
                    >
                      {saving ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Save className="h-3.5 w-3.5" />
                      )}
                      Salvar Projeto Agora
                    </Button>
                  )}
                </div>
              ) : (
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
              )}

              {currentStep === 3 && !canSave && (
                <p className="text-center text-[11px] text-amber-700">
                  Preencha o <strong>Nome do Cliente</strong> e o <strong>Endereço</strong> na{" "}
                  <button
                    type="button"
                    onClick={() => onGoToStep(2)}
                    className="underline font-bold cursor-pointer"
                  >
                    Etapa 2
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
