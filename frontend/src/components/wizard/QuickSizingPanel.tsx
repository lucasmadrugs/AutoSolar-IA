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
import { StatusAlert } from "@/components/ui/status-alert";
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
      <Card
        id="card-system-summary"
        className="scroll-mt-20 overflow-hidden [overflow-wrap:anywhere]"
      >
        {/* Cabeçalho enxuto */}
        <CardHeader className="border-b border-[var(--amber-500)] bg-[var(--navy-950)] px-5 py-4 text-[var(--surface)]">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-[var(--radius-stamp)] bg-[var(--amber-500)] text-[var(--navy-950)]">
                <Zap className="h-4 w-4 stroke-[2.5]" aria-hidden="true" />
              </div>
              <div>
                <CardTitle className="font-sans text-sm font-bold text-[var(--surface)]">
                  Resumo do Sistema
                </CardTitle>
                <p className="text-[11px] text-[var(--surface)]/70">Atualizado em tempo real</p>
              </div>
            </div>
            {loading && (
              <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-500)]" aria-hidden="true" />
            )}
          </div>
        </CardHeader>

        <CardContent className="space-y-4 p-5">
          {!sizing ? (
            <div className="space-y-3 text-xs text-[var(--ink-muted)]" role="status">
              {kitMode && reference && !loading && !sizingError && (
                <div className="space-y-2 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/65 p-3">
                  <p className="font-semibold text-[var(--ink)]">Referência para comparar os kits</p>
                  <p className="flex flex-wrap justify-between gap-1">
                    Consumo médio{" "}
                    <strong className="font-mono text-[var(--ink)]">
                      {formatNumberBR(reference.average_consumption_kwh, 0)} kWh/mês
                    </strong>
                  </p>
                  <p className="flex flex-wrap justify-between gap-1">
                    Potência estimada{" "}
                    <strong className="font-mono text-[var(--ink)]">
                      {formatKwpBR(reference.system_power_kwp)} kWp
                    </strong>
                  </p>
                  <p className="flex flex-wrap justify-between gap-1">
                    Ligação{" "}
                    <strong className="text-[var(--ink)]">
                      {reference.connection_type} · {reference.utility_company}
                    </strong>
                  </p>
                </div>
              )}
              <p className="leading-relaxed">
                {loading
                  ? "Calculando dimensionamento…"
                  : sizingError ||
                    (kitMode
                      ? "Selecione um kit para ver a geração, os preços e os alertas. Confira a tensão disponível no local."
                      : "Confira os dados de consumo para calcular o sistema.")}
              </p>
            </div>
          ) : (
            <>
              {/* 2 KPIs principais */}
              <div className="grid grid-cols-2 divide-x divide-[var(--border)] overflow-hidden rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/55">
                <div className="p-3">
                  <p className="text-[11px] font-semibold text-[var(--ink-muted)]">Potência</p>
                  <p
                    id="sizing-system-kwp"
                    className="mt-1 font-mono text-2xl font-bold tabular-nums text-[var(--ink)]"
                  >
                    {formatKwpBR(sizing.system_power_kwp)}{" "}
                    <span className="text-xs font-medium text-[var(--ink-muted)]">kWp</span>
                  </p>
                  <p id="sizing-module-count" className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                    {sizing.module_count} mód. × <span className="font-mono">{sizing.module_power_wp} Wp</span>
                  </p>
                </div>

                <div className="p-3">
                  <p className="text-[11px] font-semibold text-[var(--ink-muted)]">Geração</p>
                  <p className="mt-1 font-mono text-2xl font-bold tabular-nums text-[var(--ink)]">
                    {formatNumberBR(sizing.estimated_monthly_generation_kwh, 0)}{" "}
                    <span className="text-xs font-medium text-[var(--ink-muted)]">kWh</span>
                  </p>
                  <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                    por mês · ~<span className="font-mono">{formatNumberBR(sizing.estimated_roof_area_m2, 0)} m²</span>
                  </p>
                </div>
              </div>

              {/* Economia destacada (R$ em Inter tabular-nums) */}
              <div className="rounded-[var(--radius-control)] border border-[var(--success-border)] bg-[var(--success-bg)] px-4 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 text-xs font-semibold text-[var(--success-text)]">
                    <TrendingUp className="h-3.5 w-3.5 text-[var(--success)]" aria-hidden="true" />
                    Economia estimada
                  </span>
                  {!bom?.totals.unpriced &&
                    sizing.estimated_payback_years != null &&
                    sizing.estimated_payback_years > 0 && (
                      <Badge variant="emerald" className="text-[10.5px] tabular-nums">
                        Retorno ~{formatNumberBR(sizing.estimated_payback_years, 1)} anos
                      </Badge>
                    )}
                </div>
                <p
                  id="sizing-monthly-savings"
                  className="mt-1.5 font-sans text-2xl font-bold tabular-nums text-[var(--success-text)]"
                >
                  {formatCurrencyBRL(sizing.estimated_monthly_savings_brl)}
                  <span className="text-xs font-medium text-[var(--success-text)]">/mês</span>
                </p>
                <p className="mt-0.5 font-sans text-[11.5px] tabular-nums text-[var(--success-text)]">
                  {formatCurrencyBRL(sizing.estimated_annual_savings_brl)}/ano
                </p>
              </div>

              {bom && (
                <div className="space-y-2 text-xs">
                  <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface)] p-3">
                    <p className="flex flex-wrap items-center justify-between gap-1 text-[var(--ink-muted)]">
                      <span>{bom.totals.unpriced ? "Valor parcial" : "Valor final"}</span>
                      <strong className="font-sans text-sm font-bold tabular-nums text-[var(--ink)]">
                        {bom.totals.unpriced === bom.items.length
                          ? "Não precificado"
                          : formatCurrencyBRL(bom.totals.final)}
                      </strong>
                    </p>
                    {bom.totals.unpriced > 0 && (
                      <p className="mt-1 text-[var(--warning-text)]">
                        {bom.totals.unpriced} de {bom.items.length} itens sem preço. Complete os
                        valores antes da proposta.
                      </p>
                    )}
                  </div>
                  {critical.map((a) => (
                    <StatusAlert
                      key={a.code}
                      severity="blocking"
                      severityLabel="Bloqueante"
                      title={a.message}
                    />
                  ))}
                  {warnings.length > 0 && (
                    <details className="rounded-[var(--radius-control)] border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3 py-2.5 text-[var(--warning-text)]">
                      <summary className="app-focus cursor-pointer rounded-[var(--radius-stamp)] font-semibold">
                        {warnings.length} avisos técnicos para revisar
                      </summary>
                      <ul className="mt-2 list-disc space-y-1.5 pl-4 leading-relaxed">
                        {warnings.map((a) => (
                          <li key={a.code}>{a.message}</li>
                        ))}
                      </ul>
                    </details>
                  )}
                </div>
              )}

              {/* Equipamentos (compacto) */}
              <div className="space-y-2">
                <span className="block text-xs font-semibold text-[var(--ink-muted)]">
                  Equipamentos selecionados
                </span>

                <div className="divide-y divide-[var(--border)] overflow-hidden rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface)]">
                  {/* Módulo */}
                  <div className="flex items-center justify-between gap-2 px-3 py-2.5">
                    <div className="flex min-w-0 items-center gap-2">
                      <Grid2x2
                        className="h-4 w-4 shrink-0 text-[var(--ink-muted)]"
                        aria-hidden="true"
                      />
                      <div className="min-w-0">
                        <p className="text-[10.5px] font-medium text-[var(--ink-muted)]">Módulo</p>
                        <p
                          className="text-xs font-semibold text-[var(--ink)]"
                          title={sizing.module_model}
                        >
                          {sizing.module_model}
                        </p>
                      </div>
                    </div>
                    {sizing.module_datasheet_url && (
                      <button
                        type="button"
                        onClick={() => openPreview("module")}
                        className="app-focus inline-flex min-h-9 shrink-0 cursor-pointer items-center gap-1 rounded-[var(--radius-stamp)] border border-[var(--line)] bg-[var(--surface-subtle)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink)] hover:border-[var(--ink-muted)]"
                      >
                        <Eye className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                        PDF
                      </button>
                    )}
                  </div>

                  {/* Inversor */}
                  <div className="flex items-center justify-between gap-2 px-3 py-2.5">
                    <div className="flex min-w-0 items-center gap-2">
                      <Cpu
                        className="h-4 w-4 shrink-0 text-[var(--ink-muted)]"
                        aria-hidden="true"
                      />
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="text-[10.5px] font-medium text-[var(--ink-muted)]">
                            Inversor
                          </span>
                          <span className="font-mono text-[10.5px] font-semibold text-[var(--ink-muted)]">
                            · FDI {formatNumberBR(sizing.fdi_percent, 0)}%
                          </span>
                        </div>
                        <p
                          id="sizing-inverter-model"
                          className="text-xs font-semibold text-[var(--ink)]"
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
                        className="app-focus inline-flex min-h-9 shrink-0 cursor-pointer items-center gap-1 rounded-[var(--radius-stamp)] border border-[var(--line)] bg-[var(--surface-subtle)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink)] hover:border-[var(--ink-muted)]"
                      >
                        <Eye className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                        PDF
                      </button>
                    )}
                  </div>
                </div>
              </div>

              {/* Detalhes elétricos recolhíveis */}
              <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/65">
                <button
                  id="btn-toggle-electrical-details"
                  type="button"
                  onClick={() => setShowElectrical((v) => !v)}
                  className="app-focus flex min-h-11 w-full cursor-pointer items-center justify-between rounded-[var(--radius-control)] px-3 py-2 text-xs font-semibold text-[var(--ink-muted)] hover:text-[var(--ink)]"
                >
                  <span>Proteção elétrica e cabos</span>
                  {showElectrical ? (
                    <ChevronUp className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <ChevronDown className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
                {showElectrical && (
                  <div className="space-y-1.5 border-t border-[var(--border)] px-3 py-2.5 text-xs text-[var(--ink-muted)]">
                    <div className="flex justify-between gap-2">
                      <span>Disjuntor CA:</span>
                      <strong
                        id="sizing-breaker"
                        className="text-right font-mono text-[var(--ink)]"
                      >
                        {sizing.breaker_rating_a}A ({sizing.breaker_poles})
                      </strong>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span>Cabos CA / CC:</span>
                      <strong id="sizing-ac-cable" className="font-mono text-[var(--ink)]">
                        {sizing.ac_cable_section_mm2} mm² / {sizing.dc_cable_section_mm2} mm²
                      </strong>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span>Queda de tensão CA:</span>
                      <strong className="font-mono text-[var(--success-text)]">
                        {formatNumberBR(sizing.voltage_drop_percent, 2)}%
                      </strong>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span>Arranjo:</span>
                      <strong className="text-right text-[var(--ink)]">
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
                loading={saving}
                disabled={!canSave || loading || critical.length > 0 || (kitMode && !bom)}
                onClick={onSaveProject}
              >
                {!saving && <Save className="h-4 w-4" aria-hidden="true" />}
                {saving
                  ? "Salvando projeto…"
                  : kitMode
                    ? "Criar projeto com kit"
                    : "Salvar Projeto Fotovoltaico"}
              </Button>

              {!canSave && (
                <p className="text-center text-xs text-[var(--warning-text)]">
                  Preencha o <strong>Nome do Cliente</strong> e o <strong>Endereço</strong> na{" "}
                  <button
                    type="button"
                    onClick={onGoToClientStep}
                    className="app-focus cursor-pointer rounded-[var(--radius-stamp)] font-bold underline underline-offset-4"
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
