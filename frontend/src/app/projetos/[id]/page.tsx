"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  Cable,
  CheckCircle2,
  ClipboardCheck,
  Cpu,
  ExternalLink,
  Eye,
  FileCode2,
  FileSignature,
  FileText,
  FolderArchive,
  Grid2x2,
  Loader2,
  MapPin,
  Paperclip,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Trash2,
  TrendingUp,
  Zap,
} from "lucide-react";

import { ArtGeneratorTab } from "@/components/art/ArtGeneratorTab";
import { UnifilarCadTab } from "@/components/cad/UnifilarCadTab";
import { HomologationDossierTab } from "@/components/homologation/HomologationDossierTab";
import { UtilityDeliveryChecklistSidebar } from "@/components/project/UtilityDeliveryChecklistSidebar";
import { CommercialProposalTab } from "@/components/proposal/CommercialProposalTab";
import { CompleteSizingTab } from "@/components/sizing/CompleteSizingTab";
import {
  DatasheetPreviewModal,
  type DatasheetPreviewTarget,
} from "@/components/sizing/DatasheetPreviewModal";
import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  anonymizeClienteLgpd,
  getDocumentSignedDownloadUrl,
  getProject,
  resolveAssetUrl,
  updateProject,
} from "@/lib/api";
import {
  formatCurrencyBRL,
  formatDateBR,
  formatFileSize,
  formatNumberBR,
} from "@/lib/formatters";
import type { Project } from "@/lib/types";
import { cn } from "@/lib/utils";

function ProjectDetailContent() {
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const justCreated = searchParams.get("created") === "1";
  const tabParam = searchParams.get("tab");
  const initialTab =
    tabParam === "dimensionamento"
      ? "dimensionamento"
      : tabParam === "proposta"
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
  const [datasheetPreview, setDatasheetPreview] = useState<DatasheetPreviewTarget | null>(null);
  const [showDeliverySidebar, setShowDeliverySidebar] = useState<boolean>(true);
  const [checklistRefreshSignal, setChecklistRefreshSignal] = useState<number>(0);
  const [updatingUtility, setUpdatingUtility] = useState<boolean>(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openingDocId, setOpeningDocId] = useState<string | null>(null);
  const [confirmAnonymize, setConfirmAnonymize] = useState(false);
  const [anonymizing, setAnonymizing] = useState(false);
  const [lgpdFeedback, setLgpdFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  useEffect(() => {
    if (!params?.id) return;
    let mounted = true;
    getProject(params.id)
      .then((data) => {
        if (mounted) {
          setProject(data);
        }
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

  async function handleOpenSignedDocument(docId: string) {
    setOpeningDocId(docId);
    setLgpdFeedback(null);
    try {
      const signed = await getDocumentSignedDownloadUrl(docId);
      const resolved = resolveAssetUrl(signed.download_url) || signed.download_url;
      window.open(resolved, "_blank", "noopener,noreferrer");
      setLgpdFeedback({
        type: "success",
        text: `Documento aberto: ${signed.original_filename}.`,
      });
    } catch (err) {
      setLgpdFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Não foi possível abrir o documento.",
      });
    } finally {
      setOpeningDocId(null);
    }
  }

  async function handleAnonymizeClient() {
    if (!project?.cliente_id) return;
    setAnonymizing(true);
    setLgpdFeedback(null);
    try {
      const res = await anonymizeClienteLgpd(project.cliente_id);
      const refreshed = await getProject(project.id);
      setProject(refreshed);
      setConfirmAnonymize(false);
      setLgpdFeedback({
        type: "success",
        text: res.mensagem,
      });
    } catch (err) {
      setLgpdFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao anonimizar dados do cliente.",
      });
    } finally {
      setAnonymizing(false);
    }
  }

  async function handleChangeUtility(nextUtility: string) {
    if (!project || !nextUtility || nextUtility === project.utility_company) return;
    setUpdatingUtility(true);
    setLgpdFeedback(null);
    try {
      const updated = await updateProject(project.id, { utility_company: nextUtility });
      setProject(updated);
      setChecklistRefreshSignal((n) => n + 1);
      setLgpdFeedback({
        type: "success",
        text: `Concessionária alterada para ${updated.utility_company}. Dimensionamento, normas CAD e Checklist de Entregas sincronizados!`,
      });
    } catch (err) {
      setLgpdFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao atualizar concessionária do projeto.",
      });
    } finally {
      setUpdatingUtility(false);
    }
  }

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
            id="btn-quick-open-sizing"
            type="button"
            variant={activeTab === "dimensionamento" ? "navy" : "outline"}
            size="sm"
            onClick={() => setActiveTab("dimensionamento")}
          >
            <Sliders className="h-4 w-4 text-[#F59E0B]" />
            Dimensionamento Completo
          </Button>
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
            Unifilar / Multifilar (.DXF)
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
          <Button
            id="btn-toggle-delivery-sidebar"
            type="button"
            variant={showDeliverySidebar ? "navy" : "outline"}
            size="sm"
            onClick={() => setShowDeliverySidebar((v) => !v)}
          >
            <ClipboardCheck className="h-4 w-4 text-[#F5A114]" />
            Checklist Entregas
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

      {/* Cabeçalho do Projeto + Pesquisa Rápida de Concessionária */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div className="flex flex-col gap-2 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="navy" className="font-mono">
              {project.code}
            </Badge>
            <Badge variant="outline">{project.utility_company}</Badge>
            <Badge variant="default">{project.connection_type}</Badge>
            <Badge variant="emerald">Dimensionado</Badge>
            <span className="text-xs text-[#64748B]">Criado em {formatDateBR(project.created_at)}</span>
          </div>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#11182B]">
            {project.client_name}
          </h1>
          <p className="flex items-center gap-1.5 text-sm text-[#64748B]">
            <MapPin className="h-4 w-4 shrink-0" />
            {project.installation_address}
            {project.client_document ? ` · CPF/CNPJ: ${project.client_document}` : ""}
          </p>
        </div>

        <div className="w-full sm:w-80 shrink-0 space-y-1">
          <span className="block text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
            Concessionária do Projeto (Pesquisar Brasil)
          </span>
          <UtilitySearchCombobox
            id="project-header-utility-search"
            value={project.utility_company}
            disabled={updatingUtility}
            compact
            onChange={(nextKey) => handleChangeUtility(nextKey)}
          />
        </div>
      </div>

      {/* Layout Principal + Checklist Lateral de Entregas da Concessionária */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12 items-start">
        <div className={cn(showDeliverySidebar ? "xl:col-span-8 2xl:col-span-9" : "xl:col-span-12", "min-w-0")}>
          {/* Abas do Projeto: Engenharia, Dimensionamento Completo, Proposta Comercial, ART/TRT, Diagramas CAD & Homologação */}
          <Tabs
            value={activeTab}
            onValueChange={(next) => {
              setActiveTab(next);
              setChecklistRefreshSignal((n) => n + 1);
            }}
            className="w-full"
          >
            <TabsList className="flex-wrap h-auto">
              <TabsTrigger id="tab-visao-tecnica" value="tecnico">
                <Zap className="h-4 w-4" />
                Engenharia &amp; Consumo
              </TabsTrigger>
              <TabsTrigger id="tab-dimensionamento-completo" value="dimensionamento">
                <Sliders className="h-4 w-4" />
                Dimensionamento Completo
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
                Diagramas (Unifilar / Multifilar)
              </TabsTrigger>
              <TabsTrigger id="tab-homologacao" value="homologacao">
                <FolderArchive className="h-4 w-4" />
                Homologação &amp; Dossiê
              </TabsTrigger>
            </TabsList>

        <TabsContent value="tecnico" className="space-y-6">
          {/* KPIs principais */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 2xl:grid-cols-4">
            <Card>
              <CardContent className="p-4">
                <p className="text-[11px] font-bold uppercase tracking-wide text-[#64748B]">
                  Potência do Sistema
                </p>
                <p className="mt-1.5 font-mono text-xl 2xl:text-2xl font-extrabold text-[#0F172A] tabular-nums">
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
                <p className="mt-1.5 font-mono text-xl 2xl:text-2xl font-extrabold text-[#0F172A] tabular-nums">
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
                <p className="mt-1.5 font-mono text-xl 2xl:text-2xl font-extrabold text-[#047857] tabular-nums">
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
                <p className="mt-1.5 font-mono text-xl 2xl:text-2xl font-extrabold text-[#047857] tabular-nums">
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
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <CardTitle className="flex items-center gap-2">
                        <Zap className="h-4 w-4 text-[#F59E0B]" />
                        Especificação de Engenharia (NBR 5410 / NBR 16690)
                      </CardTitle>
                      <CardDescription>
                        Memória de cálculo determinística salva no projeto.
                      </CardDescription>
                    </div>
                    <Button
                      id="btn-goto-complete-sizing"
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setActiveTab("dimensionamento")}
                      className="text-xs"
                    >
                      <Sliders className="h-3.5 w-3.5 text-[#F59E0B]" />
                      Alterar Equipamentos
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex items-start justify-between gap-3 rounded-lg border border-[#E2E8F0] p-3.5">
                    <div className="flex items-start gap-3 min-w-0">
                      <Grid2x2 className="mt-0.5 h-5 w-5 text-[#0F172A] shrink-0" />
                      <div className="min-w-0">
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
                    {sizing?.module_datasheet_url && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="shrink-0 h-8 text-xs"
                        onClick={() =>
                          setDatasheetPreview({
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
                        <Eye className="h-3.5 w-3.5 text-[#F59E0B]" />
                        Datasheet
                      </Button>
                    )}
                  </div>

                  <div className="flex items-start justify-between gap-3 rounded-lg border border-[#E2E8F0] p-3.5">
                    <div className="flex items-start gap-3 min-w-0">
                      <Cpu className="mt-0.5 h-5 w-5 text-[#0F172A] shrink-0" />
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-[#64748B]">Inversor Fotovoltaico</p>
                        <p className="text-sm font-bold text-[#0F172A]">{project.inverter_model}</p>
                        <p className="text-xs text-[#64748B]">
                          {sizing?.inverter_phase} · FDI/Oversizing:{" "}
                          {formatNumberBR(sizing?.fdi_percent ?? 0, 1)}% · HSP referência:{" "}
                          {formatNumberBR(sizing?.hsp_kwh_m2_day ?? 0, 2)} kWh/m²·dia
                        </p>
                      </div>
                    </div>
                    {sizing?.inverter_datasheet_url && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="shrink-0 h-8 text-xs"
                        onClick={() =>
                          setDatasheetPreview({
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
                        <Eye className="h-3.5 w-3.5 text-[#F59E0B]" />
                        Datasheet
                      </Button>
                    )}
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

            {/* Anexos Privados + Projeção financeira + Privacidade LGPD */}
            <div className="lg:col-span-5 space-y-6">
              {lgpdFeedback && (
                <div
                  id="lgpd-feedback-banner"
                  className={
                    lgpdFeedback.type === "success"
                      ? "rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3 text-xs font-semibold text-[#047857]"
                      : "rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-700"
                  }
                >
                  {lgpdFeedback.text}
                </div>
              )}

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Paperclip className="h-4 w-4 text-[#F59E0B]" />
                    Fatura &amp; Documentos
                  </CardTitle>
                  <CardDescription>
                    Fatura de energia e anexos vinculados a este projeto.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {project.attachments.length === 0 ? (
                    <p className="text-sm text-[#64748B]">
                      {project.anonimizado_lgpd
                        ? "Os documentos pessoais deste cliente foram removidos conforme solicitação de anonimização."
                        : "Nenhum anexo vinculado a este projeto."}
                    </p>
                  ) : (
                    project.attachments.map((att) => (
                      <button
                        key={att.id}
                        id={`btn-signed-doc-${att.id}`}
                        type="button"
                        disabled={openingDocId === att.id}
                        onClick={() => handleOpenSignedDocument(att.id)}
                        className="flex w-full items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-left hover:border-[#F59E0B] hover:bg-white transition-all cursor-pointer"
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
                        {openingDocId === att.id ? (
                          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#F59E0B]" />
                        ) : (
                          <ExternalLink className="h-4 w-4 shrink-0 text-[#64748B]" />
                        )}
                      </button>
                    ))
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

              {/* Card enxuto de Contato & Gestão de Dados do Cliente */}
              {(project.client_phone || project.client_email || project.cliente_id) && (
                <Card id="card-lgpd-privacy" className="border-[#E2E8F0]">
                  <CardHeader className="pb-3">
                    <div className="flex items-center justify-between gap-2">
                      <CardTitle className="flex items-center gap-2 text-sm">
                        <ShieldCheck className="h-4 w-4 text-[#10B981]" />
                        Contato &amp; Gestão de Dados
                      </CardTitle>
                      {project.anonimizado_lgpd && (
                        <Badge variant="amber" className="text-[10px]">
                          Anonimizado
                        </Badge>
                      )}
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {(project.client_phone || project.client_email) && (
                      <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5 text-xs space-y-1">
                        {project.client_phone && (
                          <p className="text-[#334155]">
                            <strong className="text-[#0F172A]">Telefone:</strong> {project.client_phone}
                          </p>
                        )}
                        {project.client_email && (
                          <p className="text-[#334155]">
                            <strong className="text-[#0F172A]">E-mail:</strong> {project.client_email}
                          </p>
                        )}
                      </div>
                    )}

                    {project.cliente_id && !project.anonimizado_lgpd && (
                      !confirmAnonymize ? (
                        <Button
                          id="btn-anonymize-lgpd"
                          type="button"
                          variant="outline"
                          size="sm"
                          className="w-full border-red-200 text-red-700 hover:bg-red-50 hover:text-red-800"
                          onClick={() => setConfirmAnonymize(true)}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Anonimizar Dados do Cliente
                        </Button>
                      ) : (
                        <div
                          id="lgpd-confirm-box"
                          className="rounded-xl border border-red-300 bg-red-50 p-3 space-y-2.5"
                        >
                          <div className="flex items-start gap-2 text-xs text-red-800">
                            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                            <span>
                              <strong>Ação irreversível:</strong> excluirá permanentemente os anexos
                              e dados pessoais deste cliente, mantendo apenas os parâmetros técnicos
                              do sistema (kWp, concessionária e data).
                            </span>
                          </div>
                          <div className="flex items-center gap-2">
                            <Button
                              id="btn-cancel-anonymize-lgpd"
                              type="button"
                              variant="outline"
                              size="sm"
                              className="flex-1"
                              onClick={() => setConfirmAnonymize(false)}
                              disabled={anonymizing}
                            >
                              Cancelar
                            </Button>
                            <Button
                              id="btn-confirm-anonymize-lgpd"
                              type="button"
                              size="sm"
                              className="flex-1 bg-red-600 text-white hover:bg-red-700"
                              onClick={handleAnonymizeClient}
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
                      )
                    )}

                    <div className="pt-0.5 text-right">
                      <Link
                        href="/politica-de-dados"
                        className="text-[11px] font-semibold text-[#64748B] hover:text-[#0F172A] underline underline-offset-2"
                      >
                        Consultar Política de Dados e Conformidade →
                      </Link>
                    </div>
                  </CardContent>
                </Card>
              )}
            </div>
          </div>
        </TabsContent>

        <TabsContent value="dimensionamento">
          <CompleteSizingTab
            key={`${project.id}-${project.utility_company}-${project.connection_type}`}
            project={project}
            onProjectUpdated={(updated) => {
              setProject(updated);
              setChecklistRefreshSignal((n) => n + 1);
            }}
            onNavigateTab={(tab) => setActiveTab(tab)}
          />
        </TabsContent>

        <TabsContent value="proposta">
          <CommercialProposalTab
            key={`${project.id}-${project.utility_company}-${project.updated_at}`}
            project={project}
          />
        </TabsContent>

        <TabsContent value="art">
          <ArtGeneratorTab
            key={`${project.id}-${project.utility_company}-${project.updated_at}`}
            project={project}
          />
        </TabsContent>

        <TabsContent value="cad">
          <UnifilarCadTab
            key={`${project.id}-${project.utility_company}-${project.updated_at}`}
            project={project}
          />
        </TabsContent>

            <TabsContent value="homologacao">
              <HomologationDossierTab
                key={`${project.id}-${project.utility_company}-${project.updated_at}`}
                project={project}
                onConfigUpdated={() => setChecklistRefreshSignal((n) => n + 1)}
              />
            </TabsContent>
          </Tabs>
        </div>

        {/* Checklist Lateral de Entregas da Concessionária Selecionada */}
        {showDeliverySidebar && (
          <aside className="xl:col-span-4 2xl:col-span-3 min-w-0">
            <UtilityDeliveryChecklistSidebar
              projectId={project.id}
              utilityCompany={project.utility_company}
              refreshSignal={checklistRefreshSignal}
              onNavigateTab={(tab) => setActiveTab(tab)}
            />
          </aside>
        )}
      </div>

      <DatasheetPreviewModal
        target={datasheetPreview}
        onClose={() => setDatasheetPreview(null)}
      />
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
