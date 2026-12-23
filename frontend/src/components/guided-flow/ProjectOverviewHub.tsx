"use client";

import React from "react";
import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Cable,
  CheckCircle2,
  Circle,
  Clock,
  Cpu,
  ExternalLink,
  Eye,
  FileText,
  Grid2x2,
  Leaf,
  Loader2,
  Lock,
  Mail,
  Paperclip,
  Phone,
  PlayCircle,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Trash2,
  TrendingUp,
  Zap,
} from "lucide-react";

import type { DatasheetPreviewTarget } from "@/components/sizing/DatasheetPreviewModal";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  formatCurrencyBRL,
  formatFileSize,
  formatNumberBR,
} from "@/lib/formatters";
import type { EstadoEtapa, EtapaFluxoId, GuidedFlowResponse, Project } from "@/lib/types";
import { cn } from "@/lib/utils";

interface ProjectOverviewHubProps {
  project: Project;
  flow: GuidedFlowResponse;
  openingDocId: string | null;
  confirmAnonymize: boolean;
  anonymizing: boolean;
  onContinueWhereLeftOff: () => void;
  onSelectEtapa: (etapa: EtapaFluxoId) => void;
  onOpenSignedDocument: (docId: string) => void;
  onSetConfirmAnonymize: (val: boolean) => void;
  onAnonymizeClient: () => void;
  onPreviewDatasheet: (target: DatasheetPreviewTarget) => void;
}

const NEUTRAL_STEP_LABELS: Record<EstadoEtapa, string> = {
  concluida: "Concluída",
  em_andamento: "Em andamento",
  incompleta: "Incompleta",
  desatualizada: "Desatualizada",
  disponivel: "Disponível",
  bloqueada: "Bloqueada",
};

export function ProjectOverviewHub({
  project,
  flow,
  openingDocId,
  confirmAnonymize,
  anonymizing,
  onContinueWhereLeftOff,
  onSelectEtapa,
  onOpenSignedDocument,
  onSetConfirmAnonymize,
  onAnonymizeClient,
  onPreviewDatasheet,
}: ProjectOverviewHubProps) {
  const numberedSteps = flow.etapas.filter((e) => e.numero !== null);
  const completedCount = numberedSteps.filter((e) => e.estado === "concluida").length;
  const progressPct = Math.round((completedCount / Math.max(numberedSteps.length, 1)) * 100);
  const resumeTarget = numberedSteps.find((e) => e.numero === flow.maior_etapa_desbloqueada);

  const sizing = project.sizing_details;
  const maxMonthKwh = Math.max(...project.consumption_history.map((m) => m.kwh), 100);
  const annualConsumptionKwh = project.consumption_history.reduce((acc, m) => acc + m.kwh, 0);
  const generationCoveragePct =
    project.average_consumption_kwh > 0
      ? Math.round((project.estimated_monthly_generation_kwh / project.average_consumption_kwh) * 100)
      : 100;
  const avgLinePct = Math.min(
    94,
    Math.max(10, (project.average_consumption_kwh / maxMonthKwh) * 100),
  );

  return (
    <div className="space-y-5">
      {/* Hub de Progresso do Fluxo Guiado (ZERO lista de pendências aqui) */}
      <Card className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[var(--amber-500)] bg-[var(--navy-950)] px-5 py-4 text-[var(--surface)]">
          <div className="min-w-0">
            <p className="text-xs font-medium text-[var(--amber-border)]">
              Visão geral do projeto · {flow.manifesto.identidade.grupo}
            </p>
            <h2 className="mt-0.5 font-sans text-lg font-bold tracking-[-0.02em]">
              Jornada de Homologação ({completedCount} de {numberedSteps.length} etapas concluídas)
            </h2>
            <p className="mt-0.5 font-mono text-xs text-[var(--surface)]/75">
              {flow.manifesto.identidade.normas
                .slice(0, 2)
                .map((n) => `${n.codigo} (${n.revisao})`)
                .join(" · ")}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              id="btn-hub-continue-flow"
              type="button"
              onClick={onContinueWhereLeftOff}
              className="app-focus-dark"
            >
              <PlayCircle className="h-4 w-4" aria-hidden="true" />
              Continuar de onde parei{resumeTarget ? ` (${resumeTarget.titulo})` : ""}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>

            <Button
              id="btn-hub-open-proposal"
              type="button"
              variant="outline"
              onClick={() => onSelectEtapa("proposta")}
              className="app-focus-dark border-[var(--surface)]/25 bg-transparent text-[var(--surface)] hover:bg-[var(--navy-800)] hover:text-[var(--surface)]"
            >
              <FileText className="h-4 w-4 text-[var(--amber-border)]" aria-hidden="true" />
              Proposta Comercial (opcional)
            </Button>
          </div>
        </div>

        <CardContent className="space-y-4 p-5">
          {/* Barra de progresso fina sem gradiente */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-[var(--ink-muted)]">Progresso no fluxo guiado</span>
              <span className="font-mono font-bold tabular-nums text-[var(--ink)]">
                {progressPct}%
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-[var(--radius-pill)] bg-[var(--surface-subtle)] border border-[var(--border)]">
              <div
                className="h-full bg-[var(--navy-950)] transition-[width] duration-[var(--duration-fast)] ease-[var(--ease-smooth-out)]"
                style={{ width: `${progressPct}%` }}
              />
            </div>
          </div>

          {/* Cards neutros das 7 etapas (sem enumerar pendências/faltas) */}
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
            {numberedSteps.map((etapa) => {
              const isLocked = !etapa.desbloqueada;
              return (
                <button
                  key={etapa.id}
                  type="button"
                  disabled={isLocked}
                  onClick={() => {
                    if (!isLocked) onSelectEtapa(etapa.id);
                  }}
                  className={cn(
                    "app-focus flex min-h-[86px] flex-col justify-between rounded-[var(--radius-control)] border p-3 text-left transition-colors duration-[var(--duration-quick)]",
                    isLocked
                      ? "cursor-not-allowed border-[var(--border)] bg-[var(--surface-subtle)] opacity-70"
                      : etapa.estado === "concluida"
                        ? "cursor-pointer border-[var(--success-border)] bg-[var(--success-bg)]/45 hover:border-[var(--success)]"
                        : etapa.estado === "desatualizada"
                          ? "cursor-pointer border-[var(--warning-border)] bg-[var(--warning-bg)]/55 hover:border-[var(--warning)]"
                          : "cursor-pointer border-[var(--border)] bg-[var(--surface)] hover:border-[var(--line)] hover:bg-[var(--surface-subtle)]",
                  )}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="font-mono text-[11px] font-bold tabular-nums text-[var(--ink-muted)]">
                      {etapa.numero}
                    </span>
                    {etapa.estado === "concluida" ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success)]" aria-hidden="true" />
                    ) : etapa.estado === "desatualizada" ? (
                      <RefreshCw className="h-3.5 w-3.5 text-[var(--warning)]" aria-hidden="true" />
                    ) : etapa.estado === "em_andamento" ? (
                      <Clock className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                    ) : isLocked ? (
                      <Lock className="h-3.5 w-3.5 text-[var(--ink-subtle)]" aria-hidden="true" />
                    ) : (
                      <Circle className="h-3.5 w-3.5 text-[var(--line)]" aria-hidden="true" />
                    )}
                  </div>
                  <div className="mt-2">
                    <p className="text-xs font-semibold leading-tight text-[var(--ink)]">
                      {etapa.titulo}
                    </p>
                    <p className="mt-0.5 text-[10.5px] font-medium text-[var(--ink-muted)]">
                      {NEUTRAL_STEP_LABELS[etapa.estado]}
                    </p>
                  </div>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* 1. Faixa Executiva de KPIs em régua */}
      <section
        aria-label="Indicadores técnicos e econômicos do projeto"
        className="surface-sheet grid grid-cols-1 divide-y divide-[var(--border)] overflow-hidden sm:grid-cols-2 sm:divide-y-0 2xl:grid-cols-4 2xl:divide-x"
      >
        <div className="p-4 sm:border-b sm:border-r sm:border-[var(--border)] 2xl:border-b-0 2xl:border-r-0">
          <p className="text-xs font-semibold text-[var(--ink-muted)]">Potência do sistema</p>
          <p className="mt-1.5 font-mono text-2xl font-bold tracking-[-0.025em] tabular-nums text-[var(--ink)]">
            {formatNumberBR(project.system_power_kwp, 2)}{" "}
            <span className="text-sm font-medium text-[var(--ink-muted)]">kWp</span>
          </p>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            {project.module_count} módulos ×{" "}
            <span className="font-mono">{project.module_power_wp} Wp</span>
          </p>
        </div>

        <div className="p-4 sm:border-b sm:border-[var(--border)] 2xl:border-b-0">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-semibold text-[var(--ink-muted)]">Geração estimada</p>
            <Badge variant="amber" className="font-mono text-[10.5px] tabular-nums">
              {generationCoveragePct}%
            </Badge>
          </div>
          <p className="mt-1.5 font-mono text-2xl font-bold tracking-[-0.025em] tabular-nums text-[var(--ink)]">
            {formatNumberBR(project.estimated_monthly_generation_kwh, 0)}{" "}
            <span className="text-sm font-medium text-[var(--ink-muted)]">kWh/mês</span>
          </p>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            Consumo médio:{" "}
            <span className="font-mono">{formatNumberBR(project.average_consumption_kwh, 0)} kWh/mês</span>
          </p>
        </div>

        <div className="bg-[var(--success-bg)]/45 p-4 sm:border-r sm:border-[var(--border)] 2xl:border-r-0">
          <p className="text-xs font-semibold text-[var(--success-text)]">Economia mensal</p>
          <p className="mt-1.5 font-sans text-2xl font-bold tracking-[-0.025em] tabular-nums text-[var(--success-text)]">
            {formatCurrencyBRL(project.estimated_monthly_savings_brl)}
          </p>
          <p className="mt-1 text-xs text-[var(--success-text)]">
            Tarifa {formatCurrencyBRL(project.tariff_brl_kwh)}/
            <span className="font-mono">kWh</span>
          </p>
        </div>

        <div className="bg-[var(--success-bg)]/45 p-4">
          <p className="text-xs font-semibold text-[var(--success-text)]">
            Economia anual / Retorno
          </p>
          <p className="mt-1.5 font-sans text-2xl font-bold tracking-[-0.025em] tabular-nums text-[var(--success-text)]">
            {formatCurrencyBRL(project.estimated_annual_savings_brl)}
          </p>
          <p className="mt-1 text-xs text-[var(--success-text)]">
            {sizing?.bom?.totals.unpriced
              ? "Retorno pendente de preços"
              : `Retorno estimado ~${formatNumberBR(sizing?.estimated_payback_years ?? 0, 1)} anos`}
          </p>
        </div>
      </section>

      {/* 2. Especificação Técnica do Sistema */}
      <Card>
        <CardHeader className="border-b border-[var(--border)] pb-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2 font-sans text-base">
                <Zap className="h-4 w-4 text-[var(--amber-600)]" aria-hidden="true" />
                Especificação de Engenharia
              </CardTitle>
              <CardDescription className="mt-0.5 text-xs">
                Dimensionamento ativo conforme ABNT NBR 5410 e NBR 16690.
              </CardDescription>
            </div>
            {flow.maior_etapa_desbloqueada >= 2 && (
              <Button
                id="btn-goto-complete-sizing"
                type="button"
                variant="outline"
                size="sm"
                onClick={() => onSelectEtapa("equipamentos")}
                className="min-h-11 text-xs"
              >
                <Sliders className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                Alterar Equipamentos
              </Button>
            )}
          </div>
        </CardHeader>

        <CardContent className="p-0">
          <div className="divide-y divide-[var(--border)]">
            <div className="flex flex-col gap-2.5 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex min-w-0 items-start gap-3">
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)]">
                  <Grid2x2 className="h-4 w-4" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-[var(--ink-muted)]">Arranjo de módulos</p>
                  <p className="text-sm font-semibold leading-snug text-[var(--ink)]">
                    {project.module_count} ×{" "}
                    {sizing?.module_model || `Módulo ${project.module_power_wp} Wp`}
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
                    Área útil:{" "}
                    <strong className="font-mono text-[var(--ink)]">
                      {formatNumberBR(sizing?.estimated_roof_area_m2 ?? 0, 1)} m²
                    </strong>
                    {sizing?.string_configuration ? ` · ${sizing.string_configuration}` : ""}
                  </p>
                </div>
              </div>
              {sizing?.module_datasheet_url && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="min-h-11 shrink-0 self-start text-xs sm:self-center"
                  onClick={() =>
                    onPreviewDatasheet({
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
                    })
                  }
                >
                  <Eye className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                  Datasheet
                </Button>
              )}
            </div>

            <div className="flex flex-col gap-2.5 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex min-w-0 items-start gap-3">
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)]">
                  <Cpu className="h-4 w-4" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-[var(--ink-muted)]">
                    Inversor fotovoltaico
                  </p>
                  <p className="text-sm font-semibold leading-snug text-[var(--ink)]">
                    {project.inverter_model}
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
                    {sizing?.inverter_phase} · FDI/Oversizing:{" "}
                    <strong className="font-mono text-[var(--ink)]">
                      {formatNumberBR(sizing?.fdi_percent ?? 0, 1)}%
                    </strong>{" "}
                    · HSP:{" "}
                    <strong className="font-mono text-[var(--ink)]">
                      {formatNumberBR(sizing?.hsp_kwh_m2_day ?? 0, 2)} kWh/m²·dia
                    </strong>
                  </p>
                </div>
              </div>
              {sizing?.inverter_datasheet_url && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="min-h-11 shrink-0 self-start text-xs sm:self-center"
                  onClick={() =>
                    onPreviewDatasheet({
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
                    })
                  }
                >
                  <Eye className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                  Datasheet
                </Button>
              )}
            </div>

            <div className="flex items-start gap-3 px-5 py-3.5">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)]">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="text-xs font-semibold text-[var(--ink-muted)]">
                  Disjuntor e proteção DPS
                </p>
                <p className="text-sm font-semibold leading-snug text-[var(--ink)]">
                  {sizing?.breaker_specification || `Disjuntor ${project.breaker_rating_a}A`}
                </p>
                <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
                  Corrente nominal:{" "}
                  <strong className="font-mono text-[var(--ink)]">
                    {formatNumberBR(sizing?.nominal_ac_current_a ?? 0, 1)} A
                  </strong>{" "}
                  · {sizing?.dps_specification}
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3 px-5 py-3.5">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)]">
                <Cable className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="text-xs font-semibold text-[var(--ink-muted)]">Cabeamento CA e CC</p>
                <p className="text-sm font-semibold leading-snug text-[var(--ink)]">
                  {sizing?.ac_cable_specification}
                </p>
                <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
                  {sizing?.dc_cable_specification} · Queda de tensão CA:{" "}
                  <strong className="font-mono text-[var(--ink)]">
                    {formatNumberBR(sizing?.voltage_drop_percent ?? 0, 2)}%
                  </strong>
                </p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 3. Financeiro + Fatura / LGPD */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <Card className="flex flex-col justify-between overflow-hidden">
          <div>
            <CardHeader className="border-b border-[var(--border)] pb-3">
              <CardTitle className="flex items-center gap-2 font-sans text-base">
                <TrendingUp className="h-4 w-4 text-[var(--success)]" aria-hidden="true" />
                Viabilidade e Trilha Comercial
              </CardTitle>
              <CardDescription className="text-xs">
                A Proposta Comercial é paralela e opcional — nunca bloqueia a homologação.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              <div className="divide-y divide-[var(--border)] px-5 text-sm">
                <div className="flex items-center justify-between gap-2 py-3">
                  <span className="text-xs text-[var(--ink-muted)]">
                    Investimento estimado (ref.)
                  </span>
                  <span className="whitespace-nowrap font-sans font-bold tabular-nums text-[var(--ink)]">
                    {sizing?.bom?.totals.unpriced ? "Parcial · " : ""}
                    {formatCurrencyBRL(sizing?.estimated_capex_brl ?? 0)}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-2 py-3">
                  <span className="text-xs text-[var(--ink-muted)]">
                    Economia acumulada (25 anos)
                  </span>
                  <span className="whitespace-nowrap font-sans font-bold tabular-nums text-[var(--success-text)]">
                    {formatCurrencyBRL(sizing?.estimated_25y_savings_brl ?? 0)}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-2 py-3">
                  <span className="inline-flex items-center gap-1.5 text-xs text-[var(--ink-muted)]">
                    <Leaf className="h-3.5 w-3.5 text-[var(--success)]" aria-hidden="true" />
                    CO₂ evitado por ano
                  </span>
                  <span className="whitespace-nowrap font-mono font-semibold tabular-nums text-[var(--success-text)]">
                    {formatNumberBR(sizing?.co2_avoided_kg_year ?? 0, 0)} kg/ano
                  </span>
                </div>
              </div>
            </CardContent>
          </div>
          <div className="border-t border-[var(--border)] bg-[var(--surface-subtle)]/55 p-4">
            <Button
              type="button"
              className="w-full"
              onClick={() => onSelectEtapa("proposta")}
            >
              <FileText className="h-4 w-4" aria-hidden="true" />
              Abrir Gerador de Proposta PDF (Opcional)
              <ArrowRight className="ml-auto h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </Card>

        <Card id="card-lgpd-privacy" className="flex flex-col justify-between overflow-hidden">
          <div>
            <CardHeader className="border-b border-[var(--border)] pb-3">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2 font-sans text-base">
                    <Paperclip className="h-4 w-4 text-[var(--amber-600)]" aria-hidden="true" />
                    Fatura, Anexos e Contato
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Documentos vinculados e privacidade LGPD.
                  </CardDescription>
                </div>
                {project.anonimizado_lgpd && (
                  <Badge variant="amber">Anonimizado</Badge>
                )}
              </div>
            </CardHeader>

            <CardContent className="space-y-3.5 p-4">
              <div className="space-y-2">
                {project.attachments.length === 0 ? (
                  <p className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/60 px-3 py-2.5 text-xs text-[var(--ink-muted)]">
                    {project.anonimizado_lgpd
                      ? "Documentos pessoais removidos conforme solicitação de anonimização."
                      : "Nenhum anexo vinculado a este projeto."}
                  </p>
                ) : (
                  project.attachments.map((att) => (
                    <button
                      key={att.id}
                      id={`btn-signed-doc-${att.id}`}
                      type="button"
                      disabled={openingDocId === att.id}
                      onClick={() => onOpenSignedDocument(att.id)}
                      className="app-focus flex min-h-11 w-full cursor-pointer items-center justify-between gap-3 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/55 px-3 py-2 text-left transition-colors duration-[var(--duration-quick)] hover:border-[var(--line)] hover:bg-[var(--surface)]"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <Badge
                            variant={att.category === "invoice" ? "amber" : "outline"}
                            className="text-[10.5px]"
                          >
                            {att.category === "invoice" ? "Fatura" : "Documento"}
                          </Badge>
                          <span className="font-mono text-[11px] text-[var(--ink-muted)]">
                            {formatFileSize(att.file_size)}
                          </span>
                        </div>
                        <p className="mt-1 truncate text-xs font-semibold text-[var(--ink)]">
                          {att.original_filename}
                        </p>
                      </div>
                      {openingDocId === att.id ? (
                        <Loader2
                          className="h-4 w-4 shrink-0 animate-spin text-[var(--amber-600)]"
                          aria-hidden="true"
                        />
                      ) : (
                        <ExternalLink
                          className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]"
                          aria-hidden="true"
                        />
                      )}
                    </button>
                  ))
                )}
              </div>

              {(project.client_phone || project.client_email) && (
                <div className="space-y-1.5 border-t border-[var(--border)] pt-2.5 text-xs text-[var(--ink-muted)]">
                  {project.client_phone && (
                    <p className="flex items-center gap-2">
                      <Phone className="h-3.5 w-3.5 shrink-0 text-[var(--ink-subtle)]" aria-hidden="true" />
                      <span className="font-mono">{project.client_phone}</span>
                    </p>
                  )}
                  {project.client_email && (
                    <p className="flex items-center gap-2 truncate">
                      <Mail className="h-3.5 w-3.5 shrink-0 text-[var(--ink-subtle)]" aria-hidden="true" />
                      <span className="truncate">{project.client_email}</span>
                    </p>
                  )}
                </div>
              )}
            </CardContent>
          </div>

          <div className="space-y-2.5 border-t border-[var(--border)] bg-[var(--surface-subtle)]/55 px-4 py-3">
            {project.cliente_id && !project.anonimizado_lgpd && confirmAnonymize ? (
              <div
                id="lgpd-confirm-box"
                className="space-y-2.5 rounded-[var(--radius-control)] border border-[var(--danger)] border-dashed bg-[var(--danger-bg)] p-3"
              >
                <div className="flex items-start gap-2 text-xs text-[var(--danger-text)]">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--danger)]" aria-hidden="true" />
                  <span>
                    <strong>Ação irreversível.</strong> Substitui dados de identificação do cliente e
                    solicita exclusão dos anexos privados.
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    id="btn-cancel-anonymize-lgpd"
                    type="button"
                    variant="outline"
                    size="sm"
                    className="min-h-11 flex-1 text-xs"
                    onClick={() => onSetConfirmAnonymize(false)}
                    disabled={anonymizing}
                  >
                    Cancelar
                  </Button>
                  <Button
                    id="btn-confirm-anonymize-lgpd"
                    type="button"
                    variant="destructive"
                    size="sm"
                    className="min-h-11 flex-1 text-xs"
                    loading={anonymizing}
                    onClick={onAnonymizeClient}
                  >
                    {!anonymizing && <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
                    Confirmar
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <Link
                  href="/politica-de-dados"
                  className="app-focus rounded-[var(--radius-stamp)] font-semibold text-[var(--ink-muted)] underline underline-offset-4 hover:text-[var(--ink)]"
                >
                  Política de Dados
                </Link>
                {project.cliente_id && !project.anonimizado_lgpd && (
                  <button
                    id="btn-anonymize-lgpd"
                    type="button"
                    onClick={() => onSetConfirmAnonymize(true)}
                    className="app-focus inline-flex min-h-9 cursor-pointer items-center gap-1 rounded-[var(--radius-stamp)] px-1 font-semibold text-[var(--danger-text)] hover:underline"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Anonimizar dados do cliente
                  </button>
                )}
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* 4. Histórico de Consumo 12 Meses */}
      <Card>
        <CardHeader className="border-b border-[var(--border)] pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 font-sans text-base">
                <BarChart3 className="h-4 w-4 text-[var(--amber-600)]" aria-hidden="true" />
                Histórico de Consumo (12 Meses)
              </CardTitle>
              <CardDescription className="text-xs">
                Média mensal de{" "}
                <strong className="font-mono text-[var(--ink)]">
                  {formatNumberBR(project.average_consumption_kwh, 1)} kWh/mês
                </strong>
              </CardDescription>
            </div>
            <Badge variant="outline" className="font-mono text-xs tabular-nums">
              Total anual: {formatNumberBR(annualConsumptionKwh, 0)} kWh
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4 p-5">
          <div className="relative h-36 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/65 px-4 pb-3 pt-6">
            <div
              className="pointer-events-none absolute inset-x-4 z-10 flex justify-end border-t border-dashed border-[var(--amber-600)]"
              style={{ bottom: `calc(${avgLinePct}% * 0.78 + 12px)` }}
            >
              <span className="-mt-4 rounded-[var(--radius-stamp)] border border-[var(--amber-border)] bg-[var(--amber-bg)] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[var(--amber-700)]">
                Média {formatNumberBR(project.average_consumption_kwh, 0)} kWh
              </span>
            </div>
            <div className="relative z-0 flex h-full items-end gap-2">
              {project.consumption_history.map((item, idx) => {
                const pct = Math.max((item.kwh / maxMonthKwh) * 100, 6);
                const isPeak = item.kwh >= maxMonthKwh;
                return (
                  <div
                    key={`${item.month}-${idx}`}
                    className="group flex h-full flex-1 flex-col items-center justify-end"
                  >
                    <div
                      title={`${item.month}: ${item.kwh} kWh`}
                      className={cn(
                        "w-full max-w-[30px] rounded-t-[var(--radius-stamp)] transition-colors duration-[var(--duration-quick)]",
                        isPeak
                          ? "bg-[var(--amber-500)]"
                          : "bg-[var(--navy-950)] group-hover:bg-[var(--navy-700)]",
                      )}
                      style={{ height: `${pct}%` }}
                    />
                  </div>
                );
              })}
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
            {project.consumption_history.map((item, idx) => (
              <div
                key={`cell-${item.month}-${idx}`}
                className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface-subtle)]/55 px-2 py-1.5 text-center"
              >
                <p className="text-[10.5px] font-semibold uppercase text-[var(--ink-muted)]">
                  {item.month}
                </p>
                <p className="font-mono text-xs font-semibold tabular-nums text-[var(--ink)]">
                  {item.kwh} kWh
                </p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
