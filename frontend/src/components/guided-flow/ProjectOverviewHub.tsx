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
      {/* Hub de Progresso do Fluxo Guiado (ZERO lista de pendências aqui!) */}
      <Card className="border-[#E2E8F0] shadow-xs overflow-hidden">
        <div className="bg-[#11182B] px-5 py-4 text-white flex flex-wrap items-center justify-between gap-4 border-b-2 border-[#F5A114]">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#FDE68A]">
              Visão geral do projeto · {flow.manifesto.identidade.grupo}
            </p>
            <h2 className="font-display text-lg font-extrabold tracking-tight mt-0.5">
              Jornada de Homologação ({completedCount} de {numberedSteps.length} etapas concluídas)
            </h2>
            <p className="mt-0.5 text-xs text-[#CBD5E1]">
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
              className="min-h-11 bg-[#F5A114] text-[#11182B] font-extrabold hover:bg-[#D97706] hover:text-white"
            >
              <PlayCircle className="h-4 w-4" />
              Continuar de onde parei{resumeTarget ? ` (${resumeTarget.titulo})` : ""}
              <ArrowRight className="h-4 w-4" />
            </Button>

            <Button
              id="btn-hub-open-proposal"
              type="button"
              variant="outline"
              onClick={() => onSelectEtapa("proposta")}
              className="min-h-11 border-white/25 bg-white/10 text-white hover:bg-white/20"
            >
              <FileText className="h-4 w-4 text-[#FDE68A]" />
              Proposta Comercial (opcional)
            </Button>
          </div>
        </div>

        <CardContent className="p-5 space-y-4">
          {/* Barra de progresso neutra */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-[#334155]">Progresso no fluxo guiado</span>
              <span className="font-mono font-bold text-[#11182B] tabular-nums">{progressPct}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-[#F1F5F9]">
              <div
                className="h-full rounded-full bg-[#11182B] transition-all duration-300"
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
                    "flex flex-col justify-between rounded-xl border p-3 text-left transition-all min-h-[86px]",
                    isLocked
                      ? "cursor-not-allowed border-[#E2E8F0] bg-[#F8FAFC] opacity-70"
                      : "cursor-pointer border-[#E2E8F0] bg-white hover:border-[#F5A114] hover:shadow-xs",
                  )}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="font-mono text-[11px] font-extrabold text-[#64748B]">
                      {etapa.numero}
                    </span>
                    {etapa.estado === "concluida" ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-[#10B981]" />
                    ) : etapa.estado === "desatualizada" ? (
                      <RefreshCw className="h-3.5 w-3.5 text-orange-600" />
                    ) : etapa.estado === "em_andamento" ? (
                      <Clock className="h-3.5 w-3.5 text-[#D97706]" />
                    ) : isLocked ? (
                      <Lock className="h-3.5 w-3.5 text-[#94A3B8]" />
                    ) : (
                      <Circle className="h-3.5 w-3.5 text-[#CBD5E1]" />
                    )}
                  </div>
                  <div className="mt-2">
                    <p className="text-xs font-bold text-[#11182B] leading-tight">{etapa.titulo}</p>
                    <p className="mt-0.5 text-[10px] font-semibold text-[#64748B]">
                      {NEUTRAL_STEP_LABELS[etapa.estado]}
                    </p>
                  </div>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* 1. Faixa Executiva de KPIs */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 2xl:grid-cols-4">
        <Card className="border-[#E2E8F0] shadow-xs">
          <CardContent className="p-4">
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
              Potência do Sistema
            </p>
            <p className="mt-1.5 font-mono text-2xl font-extrabold tracking-tight text-[#11182B] tabular-nums">
              {formatNumberBR(project.system_power_kwp, 2)}{" "}
              <span className="text-sm font-bold text-[#64748B]">kWp</span>
            </p>
            <p className="mt-1 text-xs text-[#64748B]">
              {project.module_count} módulos × {project.module_power_wp} Wp
            </p>
          </CardContent>
        </Card>

        <Card className="border-[#E2E8F0] shadow-xs">
          <CardContent className="p-4">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                Geração Estimada
              </p>
              <span className="rounded-full bg-[#FEF3C7] px-2 py-0.5 font-mono text-[10px] font-bold text-[#92400E]">
                {generationCoveragePct}%
              </span>
            </div>
            <p className="mt-1.5 font-mono text-2xl font-extrabold tracking-tight text-[#11182B] tabular-nums">
              {formatNumberBR(project.estimated_monthly_generation_kwh, 0)}{" "}
              <span className="text-sm font-bold text-[#64748B]">kWh/mês</span>
            </p>
            <p className="mt-1 text-xs text-[#64748B]">
              Consumo médio: {formatNumberBR(project.average_consumption_kwh, 0)} kWh/mês
            </p>
          </CardContent>
        </Card>

        <Card className="border-[#A7F3D0] bg-[#ECFDF5]/65 shadow-xs">
          <CardContent className="p-4">
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#047857]">
              Economia Mensal
            </p>
            <p className="mt-1.5 font-mono text-2xl font-extrabold tracking-tight text-[#047857] tabular-nums">
              {formatCurrencyBRL(project.estimated_monthly_savings_brl)}
            </p>
            <p className="mt-1 text-xs font-mono text-[#065F46]">
              Tarifa R$ {formatNumberBR(project.tariff_brl_kwh, 2)}/kWh
            </p>
          </CardContent>
        </Card>

        <Card className="border-[#A7F3D0] bg-[#ECFDF5]/65 shadow-xs">
          <CardContent className="p-4">
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#047857]">
              Economia Anual / Payback
            </p>
            <p className="mt-1.5 font-mono text-2xl font-extrabold tracking-tight text-[#047857] tabular-nums">
              {formatCurrencyBRL(project.estimated_annual_savings_brl)}
            </p>
            <p className="mt-1 text-xs font-mono text-[#065F46]">
              {sizing?.bom?.totals.unpriced
                ? "Retorno pendente de preços"
                : `Retorno estimado ~${formatNumberBR(sizing?.estimated_payback_years ?? 0, 1)} anos`}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* 2. Especificação Técnica do Sistema */}
      <Card className="border-[#E2E8F0] shadow-xs">
        <CardHeader className="pb-3 border-b border-[#F1F5F9]">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Zap className="h-4 w-4 text-[#F5A114]" />
                Especificação de Engenharia
              </CardTitle>
              <CardDescription className="text-xs mt-0.5">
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
                className="min-h-10 text-xs"
              >
                <Sliders className="h-3.5 w-3.5 text-[#F5A114]" />
                Alterar Equipamentos
              </Button>
            )}
          </div>
        </CardHeader>

        <CardContent className="p-0">
          <div className="divide-y divide-[#F1F5F9]">
            <div className="flex flex-col gap-2.5 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3 min-w-0">
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] text-[#11182B]">
                  <Grid2x2 className="h-4 w-4" />
                </span>
                <div className="min-w-0">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                    Arranjo de Módulos
                  </p>
                  <p className="text-sm font-bold text-[#11182B] leading-snug">
                    {project.module_count} ×{" "}
                    {sizing?.module_model || `Módulo ${project.module_power_wp} Wp`}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">
                    Área útil:{" "}
                    <strong className="font-mono text-[#334155]">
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
                  className="shrink-0 min-h-10 text-xs self-start sm:self-center"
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
                  <Eye className="h-3.5 w-3.5 text-[#F5A114]" />
                  Datasheet
                </Button>
              )}
            </div>

            <div className="flex flex-col gap-2.5 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3 min-w-0">
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] text-[#11182B]">
                  <Cpu className="h-4 w-4" />
                </span>
                <div className="min-w-0">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                    Inversor Fotovoltaico
                  </p>
                  <p className="text-sm font-bold text-[#11182B] leading-snug">
                    {project.inverter_model}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">
                    {sizing?.inverter_phase} · FDI/Oversizing:{" "}
                    <strong className="font-mono text-[#334155]">
                      {formatNumberBR(sizing?.fdi_percent ?? 0, 1)}%
                    </strong>{" "}
                    · HSP:{" "}
                    <strong className="font-mono text-[#334155]">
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
                  className="shrink-0 min-h-10 text-xs self-start sm:self-center"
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
                  <Eye className="h-3.5 w-3.5 text-[#F5A114]" />
                  Datasheet
                </Button>
              )}
            </div>

            <div className="flex items-start gap-3 px-5 py-3.5">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] text-[#11182B]">
                <ShieldCheck className="h-4 w-4" />
              </span>
              <div className="min-w-0">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                  Disjuntor e Proteção DPS
                </p>
                <p className="text-sm font-bold text-[#11182B] leading-snug">
                  {sizing?.breaker_specification || `Disjuntor ${project.breaker_rating_a}A`}
                </p>
                <p className="mt-0.5 text-xs text-[#64748B]">
                  Corrente nominal:{" "}
                  <strong className="font-mono text-[#334155]">
                    {formatNumberBR(sizing?.nominal_ac_current_a ?? 0, 1)} A
                  </strong>{" "}
                  · {sizing?.dps_specification}
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3 px-5 py-3.5">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] text-[#11182B]">
                <Cable className="h-4 w-4" />
              </span>
              <div className="min-w-0">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                  Cabeamento CA &amp; CC
                </p>
                <p className="text-sm font-bold text-[#11182B] leading-snug">
                  {sizing?.ac_cable_specification}
                </p>
                <p className="mt-0.5 text-xs text-[#64748B]">
                  {sizing?.dc_cable_specification} · Queda de tensão CA:{" "}
                  <strong className="font-mono text-[#334155]">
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
        <Card className="border-[#E2E8F0] shadow-xs flex flex-col justify-between">
          <div>
            <CardHeader className="pb-3 border-b border-[#F1F5F9]">
              <CardTitle className="flex items-center gap-2 text-base">
                <TrendingUp className="h-4 w-4 text-[#10B981]" />
                Viabilidade &amp; Trilha Comercial
              </CardTitle>
              <CardDescription className="text-xs">
                A Proposta Comercial é paralela e opcional — nunca bloqueia a homologação.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              <div className="divide-y divide-[#F1F5F9] px-5 text-sm">
                <div className="flex items-center justify-between gap-2 py-3">
                  <span className="text-xs text-[#475569]">Investimento estimado (ref.)</span>
                  <span className="font-mono font-bold text-[#11182B] tabular-nums whitespace-nowrap">
                    {sizing?.bom?.totals.unpriced ? "Parcial · " : ""}
                    {formatCurrencyBRL(sizing?.estimated_capex_brl ?? 0)}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-2 py-3">
                  <span className="text-xs text-[#475569]">Economia acumulada (25 anos)</span>
                  <span className="font-mono font-bold text-[#047857] tabular-nums whitespace-nowrap">
                    {formatCurrencyBRL(sizing?.estimated_25y_savings_brl ?? 0)}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-2 py-3">
                  <span className="inline-flex items-center gap-1.5 text-xs text-[#475569]">
                    <Leaf className="h-3.5 w-3.5 text-[#10B981]" />
                    CO₂ evitado por ano
                  </span>
                  <span className="font-mono font-bold text-[#047857] tabular-nums whitespace-nowrap">
                    {formatNumberBR(sizing?.co2_avoided_kg_year ?? 0, 0)} kg/ano
                  </span>
                </div>
              </div>
            </CardContent>
          </div>
          <div className="border-t border-[#F1F5F9] p-4 bg-[#F8FAFC]/60">
            <Button
              type="button"
              className="w-full min-h-11"
              onClick={() => onSelectEtapa("proposta")}
            >
              <FileText className="h-4 w-4" />
              Abrir Gerador de Proposta PDF (Opcional)
              <ArrowRight className="h-3.5 w-3.5 ml-auto" />
            </Button>
          </div>
        </Card>

        <Card id="card-lgpd-privacy" className="border-[#E2E8F0] shadow-xs flex flex-col justify-between">
          <div>
            <CardHeader className="pb-3 border-b border-[#F1F5F9]">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Paperclip className="h-4 w-4 text-[#F5A114]" />
                    Fatura, Anexos &amp; Contato
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Documentos vinculados e privacidade LGPD.
                  </CardDescription>
                </div>
                {project.anonimizado_lgpd && (
                  <Badge variant="amber" className="text-[10px]">
                    Anonimizado
                  </Badge>
                )}
              </div>
            </CardHeader>

            <CardContent className="p-4 space-y-3.5">
              <div className="space-y-2">
                {project.attachments.length === 0 ? (
                  <p className="rounded-lg bg-[#F8FAFC] px-3 py-2.5 text-xs text-[#64748B]">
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
                      className="flex w-full min-h-11 items-center justify-between gap-3 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-left hover:border-[#F5A114] hover:bg-white transition-all cursor-pointer"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <Badge
                            variant={att.category === "invoice" ? "amber" : "outline"}
                            className="text-[10px]"
                          >
                            {att.category === "invoice" ? "Fatura" : "Documento"}
                          </Badge>
                          <span className="font-mono text-[11px] text-[#64748B]">
                            {formatFileSize(att.file_size)}
                          </span>
                        </div>
                        <p className="mt-1 truncate text-xs font-bold text-[#11182B]">
                          {att.original_filename}
                        </p>
                      </div>
                      {openingDocId === att.id ? (
                        <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#F5A114]" />
                      ) : (
                        <ExternalLink className="h-3.5 w-3.5 shrink-0 text-[#64748B]" />
                      )}
                    </button>
                  ))
                )}
              </div>

              {(project.client_phone || project.client_email) && (
                <div className="space-y-1.5 pt-1 border-t border-[#F1F5F9] text-xs text-[#334155]">
                  {project.client_phone && (
                    <p className="flex items-center gap-2">
                      <Phone className="h-3.5 w-3.5 text-[#94A3B8] shrink-0" />
                      <span>{project.client_phone}</span>
                    </p>
                  )}
                  {project.client_email && (
                    <p className="flex items-center gap-2 truncate">
                      <Mail className="h-3.5 w-3.5 text-[#94A3B8] shrink-0" />
                      <span className="truncate">{project.client_email}</span>
                    </p>
                  )}
                </div>
              )}
            </CardContent>
          </div>

          <div className="border-t border-[#F1F5F9] bg-[#F8FAFC]/60 px-4 py-3 space-y-2.5">
            {project.cliente_id && !project.anonimizado_lgpd && confirmAnonymize ? (
              <div
                id="lgpd-confirm-box"
                className="rounded-lg border border-red-300 bg-red-50 p-3 space-y-2.5"
              >
                <div className="flex items-start gap-2 text-xs text-red-800">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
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
                    className="flex-1 min-h-10 text-xs"
                    onClick={() => onSetConfirmAnonymize(false)}
                    disabled={anonymizing}
                  >
                    Cancelar
                  </Button>
                  <Button
                    id="btn-confirm-anonymize-lgpd"
                    type="button"
                    size="sm"
                    className="flex-1 min-h-10 text-xs bg-red-600 text-white hover:bg-red-700"
                    onClick={onAnonymizeClient}
                    disabled={anonymizing}
                  >
                    {anonymizing ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Trash2 className="h-3.5 w-3.5" />
                    )}
                    Confirmar
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                <Link
                  href="/politica-de-dados"
                  className="font-semibold text-[#64748B] hover:text-[#11182B] underline underline-offset-2"
                >
                  Política de Dados
                </Link>
                {project.cliente_id && !project.anonimizado_lgpd && (
                  <button
                    id="btn-anonymize-lgpd"
                    type="button"
                    onClick={() => onSetConfirmAnonymize(true)}
                    className="inline-flex items-center gap-1 font-semibold text-red-600 hover:text-red-700 cursor-pointer"
                  >
                    <Trash2 className="h-3 w-3" />
                    Anonimizar dados do cliente
                  </button>
                )}
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* 4. Histórico de Consumo 12 Meses */}
      <Card className="border-[#E2E8F0] shadow-xs">
        <CardHeader className="pb-3 border-b border-[#F1F5F9]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <BarChart3 className="h-4 w-4 text-[#F5A114]" />
                Histórico de Consumo (12 Meses)
              </CardTitle>
              <CardDescription className="text-xs">
                Média mensal de{" "}
                <strong className="font-mono text-[#11182B]">
                  {formatNumberBR(project.average_consumption_kwh, 1)} kWh/mês
                </strong>
              </CardDescription>
            </div>
            <Badge variant="outline" className="font-mono text-xs bg-[#F8FAFC]">
              Total anual: {formatNumberBR(annualConsumptionKwh, 0)} kWh
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="p-5 space-y-4">
          <div className="relative h-36 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 pt-6 pb-3">
            <div
              className="pointer-events-none absolute inset-x-4 border-t border-dashed border-[#F5A114]/80 z-10 flex justify-end"
              style={{ bottom: `calc(${avgLinePct}% * 0.78 + 12px)` }}
            >
              <span className="-mt-4 rounded bg-[#FFFBEB] border border-[#FDE68A] px-1.5 py-0.5 font-mono text-[9.5px] font-bold text-[#92400E]">
                Média {formatNumberBR(project.average_consumption_kwh, 0)} kWh
              </span>
            </div>
            <div className="relative z-0 h-full flex items-end gap-2">
              {project.consumption_history.map((item, idx) => {
                const pct = Math.max((item.kwh / maxMonthKwh) * 100, 6);
                const isPeak = item.kwh >= maxMonthKwh;
                return (
                  <div
                    key={`${item.month}-${idx}`}
                    className="flex-1 flex flex-col items-center h-full justify-end group"
                  >
                    <div
                      title={`${item.month}: ${item.kwh} kWh`}
                      className={cn(
                        "w-full max-w-[30px] rounded-t-md transition-all",
                        isPeak ? "bg-[#F5A114]" : "bg-[#11182B] group-hover:bg-[#1E293B]",
                      )}
                      style={{ height: `${pct}%` }}
                    />
                  </div>
                );
              })}
            </div>
          </div>
          <div className="grid grid-cols-3 sm:grid-cols-6 gap-x-2 gap-y-2 rounded-xl border border-[#E2E8F0] bg-white p-3">
            {project.consumption_history.map((item, idx) => (
              <div
                key={`cell-${item.month}-${idx}`}
                className="rounded-lg bg-[#F8FAFC] px-2 py-1.5 text-center"
              >
                <p className="text-[10px] font-bold uppercase text-[#64748B]">{item.month}</p>
                <p className="font-mono text-xs font-bold text-[#11182B] tabular-nums">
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
