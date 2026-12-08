"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  Cable,
  CheckCircle2,
  Cpu,
  ExternalLink,
  FileCode2,
  FileSignature,
  FileText,
  FolderArchive,
  Grid2x2,
  Loader2,
  MapPin,
  Paperclip,
  ShieldCheck,
  TrendingUp,
  Zap,
} from "lucide-react";

import { ArtGeneratorTab } from "@/components/art/ArtGeneratorTab";
import { UnifilarCadTab } from "@/components/cad/UnifilarCadTab";
import { HomologationDossierTab } from "@/components/homologation/HomologationDossierTab";
import { CommercialProposalTab } from "@/components/proposal/CommercialProposalTab";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { getProject, resolveAssetUrl } from "@/lib/api";
import {
  formatCurrencyBRL,
  formatDateBR,
  formatFileSize,
  formatNumberBR,
} from "@/lib/formatters";
import type { Project } from "@/lib/types";

function ProjectDetailContent() {
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const justCreated = searchParams.get("created") === "1";
  const tabParam = searchParams.get("tab");
  const initialTab =
    tabParam === "proposta"
      ? "proposta"
      : tabParam === "art"
        ? "art"
        : tabParam === "cad"
          ? "cad"
          : tabParam === "homologacao"
            ? "homologacao"
            : "tecnico";

  const [project, setProject] = useState<Project | null>(null);
  const [activeTab, setActiveTab] = useState<string>(initialTab);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.id) return;
    let mounted = true;
    getProject(params.id)
      .then((data) => {
        if (mounted) setProject(data);
      })
      .catch((err) => {
        if (mounted) setError(err instanceof Error ? err.message : "Erro ao carregar projeto.");
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [params?.id]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20 text-sm text-[#64748B] gap-2">
        <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
        Carregando dossiê técnico do projeto...
      </div>
    );
  }

  if (error || !project) {
    return (
      <div className="space-y-4">
        <Button asChild variant="outline" size="sm">
          <Link href="/projetos">
            <ArrowLeft className="h-4 w-4" />
            Voltar para Meus Projetos
          </Link>
        </Button>
        <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
          {error || "Projeto não encontrado."}
        </div>
      </div>
    );
  }

  const sizing = project.sizing_details;
  const maxMonthKwh = Math.max(...project.consumption_history.map((m) => m.kwh), 100);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button asChild variant="outline" size="sm">
          <Link href="/projetos">
            <ArrowLeft className="h-4 w-4" />
            Meus Projetos
          </Link>
        </Button>

        {/* Ações do Projeto */}
        <div className="flex flex-wrap items-center gap-2">
          <Button
            id="btn-quick-open-proposal"
            type="button"
            variant={activeTab === "proposta" ? "navy" : "default"}
            size="sm"
            onClick={() => setActiveTab("proposta")}
          >
            <FileText className="h-4 w-4" />
            Proposta Comercial PDF
          </Button>
          <Button
            id="btn-quick-open-art"
            type="button"
            variant={activeTab === "art" ? "navy" : "outline"}
            size="sm"
            onClick={() => setActiveTab("art")}
          >
            <FileSignature className="h-4 w-4" />
            Gerar ART / TRT
          </Button>
          <Button
            id="btn-quick-open-cad"
            type="button"
            variant={activeTab === "cad" ? "navy" : "outline"}
            size="sm"
            onClick={() => setActiveTab("cad")}
          >
            <FileCode2 className="h-4 w-4" />
            Unifilar CAD (.DXF)
          </Button>
          <Button
            id="btn-quick-open-homologacao"
            type="button"
            variant={activeTab === "homologacao" ? "navy" : "outline"}
            size="sm"
            onClick={() => setActiveTab("homologacao")}
          >
            <FolderArchive className="h-4 w-4" />
            Homologação &amp; Dossiê
          </Button>
        </div>
      </div>

      {justCreated && (
        <div
          id="project-created-banner"
          className="flex items-center gap-2.5 rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3.5 text-sm font-semibold text-[#047857]"
        >
          <CheckCircle2 className="h-5 w-5 shrink-0 text-[#10B981]" />
          Projeto {project.code} salvo com sucesso e dimensionamento validado!
        </div>
      )}

      {/* Cabeçalho do Projeto */}
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="navy" className="font-mono">
            {project.code}
          </Badge>
          <Badge variant="outline">{project.utility_company}</Badge>
          <Badge variant="default">{project.connection_type}</Badge>
          <Badge variant="emerald">Dimensionado</Badge>
          <span className="text-xs text-[#64748B]">Criado em {formatDateBR(project.created_at)}</span>
        </div>
        <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#0F172A]">
          {project.client_name}
        </h1>
        <p className="flex items-center gap-1.5 text-sm text-[#64748B]">
          <MapPin className="h-4 w-4 shrink-0" />
          {project.installation_address}
          {project.client_document ? ` · CPF/CNPJ: ${project.client_document}` : ""}
        </p>
      </div>

      {/* Abas do Projeto: Engenharia, Proposta Comercial, ART/TRT, Unifilar CAD & Homologação */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
        <TabsList className="flex-wrap h-auto">
          <TabsTrigger id="tab-visao-tecnica" value="tecnico">
            <Zap className="h-4 w-4" />
            Engenharia &amp; Consumo
          </TabsTrigger>
          <TabsTrigger id="tab-proposta-comercial" value="proposta">
            <FileText className="h-4 w-4" />
            Proposta Comercial
          </TabsTrigger>
          <TabsTrigger id="tab-art-crea" value="art">
            <FileSignature className="h-4 w-4" />
            ART / TRT
          </TabsTrigger>
          <TabsTrigger id="tab-unifilar-cad" value="cad">
            <FileCode2 className="h-4 w-4" />
            Diagrama Unifilar (CAD)
          </TabsTrigger>
          <TabsTrigger id="tab-homologacao" value="homologacao">
            <FolderArchive className="h-4 w-4" />
            Homologação &amp; Dossiê
          </TabsTrigger>
        </TabsList>

        <TabsContent value="tecnico" className="space-y-6">
          {/* KPIs principais */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardContent className="p-4">
                <p className="text-[11px] font-bold uppercase tracking-wide text-[#64748B]">
                  Potência do Sistema
                </p>
                <p className="mt-1.5 font-mono text-2xl font-extrabold text-[#0F172A] tabular-nums">
                  {formatNumberBR(project.system_power_kwp, 2)} kWp
                </p>
                <p className="mt-0.5 text-xs text-[#64748B]">
                  {project.module_count} módulos × {project.module_power_wp} Wp
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-4">
                <p className="text-[11px] font-bold uppercase tracking-wide text-[#64748B]">
                  Geração Estimada
                </p>
                <p className="mt-1.5 font-mono text-2xl font-extrabold text-[#0F172A] tabular-nums">
                  {formatNumberBR(project.estimated_monthly_generation_kwh, 0)}{" "}
                  <span className="text-sm font-semibold text-[#64748B]">kWh/mês</span>
                </p>
                <p className="mt-0.5 text-xs text-[#64748B]">
                  Consumo médio: {formatNumberBR(project.average_consumption_kwh, 0)} kWh/mês
                </p>
              </CardContent>
            </Card>

            <Card className="border-[#A7F3D0] bg-[#ECFDF5]/60">
              <CardContent className="p-4">
                <p className="text-[11px] font-bold uppercase tracking-wide text-[#047857]">
                  Economia Mensal
                </p>
                <p className="mt-1.5 font-mono text-2xl font-extrabold text-[#047857] tabular-nums">
                  {formatCurrencyBRL(project.estimated_monthly_savings_brl)}
                </p>
                <p className="mt-0.5 text-xs text-[#065F46] font-mono">
                  Tarifa R$ {formatNumberBR(project.tariff_brl_kwh, 2)}/kWh
                </p>
              </CardContent>
            </Card>

            <Card className="border-[#A7F3D0] bg-[#ECFDF5]/60">
              <CardContent className="p-4">
                <p className="text-[11px] font-bold uppercase tracking-wide text-[#047857]">
                  Economia Anual / Payback
                </p>
                <p className="mt-1.5 font-mono text-2xl font-extrabold text-[#047857] tabular-nums">
                  {formatCurrencyBRL(project.estimated_annual_savings_brl)}
                </p>
                <p className="mt-0.5 text-xs text-[#065F46] font-mono">
                  Payback ~{formatNumberBR(sizing?.estimated_payback_years ?? 0, 1)} anos
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Detalhamento Técnico + Consumo */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="lg:col-span-7 space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Zap className="h-4 w-4 text-[#F59E0B]" />
                    Especificação de Engenharia (NBR 5410 / NBR 16690)
                  </CardTitle>
                  <CardDescription>
                    Memória de cálculo determinística salva no projeto.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] p-3.5">
                    <Grid2x2 className="mt-0.5 h-5 w-5 text-[#0F172A] shrink-0" />
                    <div>
                      <p className="text-xs font-semibold text-[#64748B]">Arranjo de Módulos</p>
                      <p className="text-sm font-bold text-[#0F172A]">
                        {project.module_count} ×{" "}
                        {sizing?.module_model || `Módulo ${project.module_power_wp} Wp`}
                      </p>
                      <p className="text-xs text-[#64748B]">
                        Área útil estimada: {formatNumberBR(sizing?.estimated_roof_area_m2 ?? 0, 1)}{" "}
                        m² · {sizing?.string_configuration}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] p-3.5">
                    <Cpu className="mt-0.5 h-5 w-5 text-[#0F172A] shrink-0" />
                    <div>
                      <p className="text-xs font-semibold text-[#64748B]">Inversor Fotovoltaico</p>
                      <p className="text-sm font-bold text-[#0F172A]">{project.inverter_model}</p>
                      <p className="text-xs text-[#64748B]">
                        {sizing?.inverter_phase} · FDI/Oversizing:{" "}
                        {formatNumberBR(sizing?.fdi_percent ?? 0, 1)}% · HSP referência:{" "}
                        {formatNumberBR(sizing?.hsp_kwh_m2_day ?? 0, 2)} kWh/m²·dia
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] p-3.5">
                    <ShieldCheck className="mt-0.5 h-5 w-5 text-[#0F172A] shrink-0" />
                    <div>
                      <p className="text-xs font-semibold text-[#64748B]">Disjuntor e Proteção DPS</p>
                      <p className="text-sm font-bold text-[#0F172A]">
                        {sizing?.breaker_specification || `Disjuntor ${project.breaker_rating_a}A`}
                      </p>
                      <p className="text-xs text-[#64748B]">
                        Corrente nominal: {formatNumberBR(sizing?.nominal_ac_current_a ?? 0, 1)} A ·{" "}
                        {sizing?.dps_specification}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] p-3.5">
                    <Cable className="mt-0.5 h-5 w-5 text-[#0F172A] shrink-0" />
                    <div>
                      <p className="text-xs font-semibold text-[#64748B]">Cabeamento CA &amp; CC</p>
                      <p className="text-sm font-bold text-[#0F172A]">
                        {sizing?.ac_cable_specification}
                      </p>
                      <p className="text-xs text-[#64748B]">
                        {sizing?.dc_cable_specification} · Queda de tensão CA:{" "}
                        {formatNumberBR(sizing?.voltage_drop_percent ?? 0, 2)}%
                      </p>
                    </div>
                  </div>

                  {project.notes && (
                    <>
                      <Separator />
                      <div>
                        <p className="text-xs font-bold uppercase tracking-wide text-[#64748B]">
                          Observações Técnicas
                        </p>
                        <p className="mt-1 text-sm text-[#334155] whitespace-pre-line">
                          {project.notes}
                        </p>
                      </div>
                    </>
                  )}
                </CardContent>
              </Card>

              {/* Histórico de 12 meses */}
              <Card>
                <CardHeader>
                  <CardTitle>Histórico de Consumo (12 Meses)</CardTitle>
                  <CardDescription>
                    Média mensal de {formatNumberBR(project.average_consumption_kwh, 1)} kWh/mês
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="h-32 flex items-end gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 pt-4 pb-3">
                    {project.consumption_history.map((item, idx) => {
                      const pct = Math.max((item.kwh / maxMonthKwh) * 100, 6);
                      return (
                        <div
                          key={`${item.month}-${idx}`}
                          className="flex-1 flex flex-col items-center h-full justify-end"
                        >
                          <div
                            title={`${item.month}: ${item.kwh} kWh`}
                            className="w-full max-w-[32px] rounded-t-md bg-[#0F172A]"
                            style={{ height: `${pct}%` }}
                          />
                        </div>
                      );
                    })}
                  </div>
                  <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
                    {project.consumption_history.map((item, idx) => (
                      <div
                        key={`cell-${item.month}-${idx}`}
                        className="rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-1.5 text-center"
                      >
                        <p className="text-[10px] font-bold text-[#64748B]">{item.month}</p>
                        <p className="font-mono text-xs font-bold text-[#0F172A] tabular-nums">
                          {item.kwh} kWh
                        </p>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Anexos + Projeção financeira */}
            <div className="lg:col-span-5 space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Paperclip className="h-4 w-4 text-[#F59E0B]" />
                    Fatura &amp; Documentos Anexados
                  </CardTitle>
                  <CardDescription>
                    Arquivos preservados junto ao projeto para consulta e homologação.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {project.attachments.length === 0 ? (
                    <p className="text-sm text-[#64748B]">
                      Nenhum anexo vinculado a este projeto.
                    </p>
                  ) : (
                    project.attachments.map((att) => {
                      const url = resolveAssetUrl(att.file_url);
                      return (
                        <a
                          key={att.id}
                          href={url || "#"}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 hover:border-[#F59E0B] hover:bg-white transition-all"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <Badge variant={att.category === "invoice" ? "amber" : "outline"}>
                                {att.category === "invoice" ? "Fatura" : "Documento"}
                              </Badge>
                              <span className="text-xs text-[#64748B]">
                                {formatFileSize(att.file_size)}
                              </span>
                            </div>
                            <p className="mt-1 truncate text-sm font-semibold text-[#0F172A]">
                              {att.original_filename}
                            </p>
                          </div>
                          <ExternalLink className="h-4 w-4 shrink-0 text-[#64748B]" />
                        </a>
                      );
                    })
                  )}
                </CardContent>
              </Card>

              <Card className="border-[#A7F3D0]">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-[#047857]">
                    <TrendingUp className="h-4 w-4 text-[#10B981]" />
                    Resumo Financeiro &amp; Sustentabilidade
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5 text-sm">
                  <div className="flex items-center justify-between py-1">
                    <span className="text-[#475569]">Investimento estimado (ref.)</span>
                    <span className="font-mono font-bold text-[#0F172A]">
                      {formatCurrencyBRL(sizing?.estimated_capex_brl ?? 0)}
                    </span>
                  </div>
                  <Separator />
                  <div className="flex items-center justify-between py-1">
                    <span className="text-[#475569]">Economia acumulada (25 anos)</span>
                    <span className="font-mono font-bold text-[#047857]">
                      {formatCurrencyBRL(sizing?.estimated_25y_savings_brl ?? 0)}
                    </span>
                  </div>
                  <Separator />
                  <div className="flex items-center justify-between py-1">
                    <span className="text-[#475569]">CO₂ evitado por ano</span>
                    <span className="font-mono font-bold text-[#047857]">
                      {formatNumberBR(sizing?.co2_avoided_kg_year ?? 0, 0)} kg/ano
                    </span>
                  </div>
                  <div className="pt-2">
                    <Button
                      type="button"
                      className="w-full"
                      onClick={() => setActiveTab("proposta")}
                    >
                      <FileText className="h-4 w-4" />
                      Abrir Gerador de Proposta PDF
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="proposta">
          <CommercialProposalTab project={project} />
        </TabsContent>

        <TabsContent value="art">
          <ArtGeneratorTab project={project} />
        </TabsContent>

        <TabsContent value="cad">
          <UnifilarCadTab project={project} />
        </TabsContent>

        <TabsContent value="homologacao">
          <HomologationDossierTab project={project} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

export default function ProjectDetailPage() {
  return (
    <Suspense
      fallback={
        <div className="flex items-center justify-center py-20 text-sm text-[#64748B] gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
          Carregando dossiê técnico do projeto...
        </div>
      }
    >
      <ProjectDetailContent />
    </Suspense>
  );
}
