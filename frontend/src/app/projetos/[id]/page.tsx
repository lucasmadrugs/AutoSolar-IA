"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { SolarHistory } from "@/components/sizing/SolarHistory";
import { useParams, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  BarChart3,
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
  Leaf,
  Loader2,
  Mail,
  MapPin,
  Paperclip,
  Phone,
  Scale,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Trash2,
  TrendingUp,
  Zap,
} from "lucide-react";

import { ClientSiteTab } from "@/components/location/ClientSiteTab";
import { ArtGeneratorTab } from "@/components/art/ArtGeneratorTab";
import { UnifilarCadTab } from "@/components/cad/UnifilarCadTab";
import { HomologationDossierTab } from "@/components/homologation/HomologationDossierTab";
import { UtilityNormasDrawer } from "@/components/library/UtilityNormasDrawer";
import { ProjectCrmCard } from "@/components/project/ProjectCrmCard";
import {
  UtilityDeliveryChecklistSidebar,
  type ChecklistSummaryMeta,
} from "@/components/project/UtilityDeliveryChecklistSidebar";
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
  const initialTab = tabParam === "cliente" ? "cliente" :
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
  const [siteNotice,setSiteNotice] = useState("");
  const [activeTab, setActiveTab] = useState<string>(initialTab);
  const [datasheetPreview, setDatasheetPreview] = useState<DatasheetPreviewTarget | null>(null);
  const [showDeliverySidebar, setShowDeliverySidebar] = useState<boolean>(true);
  const [mobileChecklistOpen, setMobileChecklistOpen] = useState<boolean>(false);
  const [checklistSummary, setChecklistSummary] = useState<ChecklistSummaryMeta | null>(null);
  const [checklistRefreshSignal, setChecklistRefreshSignal] = useState<number>(0);
  const [updatingUtility, setUpdatingUtility] = useState<boolean>(false);
  const [normasDrawerOpen, setNormasDrawerOpen] = useState<boolean>(false);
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

  const refreshSavedProject = () => {
    void getProject(project.id)
      .then((saved) => setProject((previous) =>
        previous?.id === saved.id && previous.updated_at === project.updated_at ? saved : previous,
      ))
      .catch(() => setLgpdFeedback({type: "error", text: "Reabra o projeto para conferir os dados atualizados."}));
  };
  const sizing = project.sizing_details;
  const maxMonthKwh = Math.max(...project.consumption_history.map((m) => m.kwh), 100);
  const annualConsumptionKwh = project.average_consumption_kwh * 12;
  const generationCoveragePct =
    project.average_consumption_kwh > 0
      ? Math.round((project.estimated_monthly_generation_kwh / project.average_consumption_kwh) * 100)
      : 0;
  const avgLinePct = Math.min(
    94,
    Math.max(10, (project.average_consumption_kwh / maxMonthKwh) * 100),
  );

  return (
    <>
      <div
        className={cn(
          "space-y-5 transition-[padding] duration-300 ease-in-out",
          showDeliverySidebar ? "xl:pr-[332px] 2xl:pr-[372px]" : "xl:pr-12",
        )}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Button asChild variant="outline" size="sm">
            <Link href="/projetos">
              <ArrowLeft className="h-4 w-4" />
              Meus Projetos
            </Link>
          </Button>

          {/* Mobile / Tablet (< xl): Abrir gaveta lateral */}
          <Button
            id="btn-open-mobile-checklist"
            type="button"
            variant="navy"
            size="sm"
            className="xl:hidden"
            onClick={() => setMobileChecklistOpen(true)}
          >
            <ClipboardCheck className="h-4 w-4 text-[#F5A114]" />
            Checklist Entregas
            {checklistSummary && (
              <span className="ml-0.5 rounded-full bg-[#F5A114]/20 px-1.5 py-0.5 font-mono text-[10px] font-extrabold text-[#F5A114]">
                {checklistSummary.progressPercent}%
              </span>
            )}
          </Button>
        </div>

        {justCreated && (
          <div
            id="project-created-banner"
            className="flex items-center gap-2.5 rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3 text-sm font-semibold text-[#047857]"
          >
            <CheckCircle2 className="h-5 w-5 shrink-0 text-[#10B981]" />
            Projeto {project.code} criado com sucesso!
          </div>
        )}

        {lgpdFeedback && (
          <div
            id="lgpd-feedback-banner"
            className={cn(
              "flex items-center justify-between gap-2 rounded-xl border px-4 py-3 text-xs font-semibold",
              lgpdFeedback.type === "success"
                ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]"
                : "border-red-200 bg-red-50 text-red-700",
            )}
          >
            <span>{lgpdFeedback.text}</span>
            <button
              type="button"
              onClick={() => setLgpdFeedback(null)}
              className="text-[11px] opacity-70 hover:opacity-100 cursor-pointer"
            >
              Fechar
            </button>
          </div>
        )}

        {/* Cabeçalho limpo do Projeto + Concessionária */}
        <div className="flex flex-col gap-3.5 lg:flex-row lg:items-end lg:justify-between">
          <div className="flex flex-col gap-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="navy" className="font-mono">
                {project.code}
              </Badge>
              <Badge variant="outline" className="bg-white">
                {project.connection_type}
              </Badge>
              <span className="text-xs text-[#64748B]">
                Criado em {formatDateBR(project.created_at)}
              </span>
            </div>
            <h1 className="font-display text-2xl sm:text-[26px] font-extrabold tracking-tight text-[#11182B]">
              {project.client_name}
            </h1>
            <button type="button" onClick={()=>setActiveTab("cliente")} className="flex max-w-full items-center gap-1.5 text-left text-xs text-[#64748B] hover:underline sm:text-sm">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-[#94A3B8]" />
              <span className="truncate">
                {project.installation_address}
                {project.client_document ? ` · ${project.client_document}` : ""}
              </span>
            </button>
          </div>

          <div className="w-full sm:w-64 shrink-0 space-y-1">
            <span className="block text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
              Concessionária
            </span>
            <UtilitySearchCombobox
              id="project-header-utility-search"
              value={project.utility_company}
              disabled={updatingUtility}
              compact
              onChange={(nextKey) => handleChangeUtility(nextKey)}
            />
            {project.revisao_distribuidora_pendente && (
              <p role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-2 text-xs text-amber-950">
                Distribuidora pendente de revisão. Selecione a empresa atual para liberar as exportações.
              </p>
            )}
            <button
              disabled={project.revisao_distribuidora_pendente}
              id="btn-project-view-utility-normas"
              type="button"
              onClick={() => setNormasDrawerOpen(true)}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-1 text-[11px] font-semibold text-[#11182B] hover:border-[#F5A114] hover:bg-[#FFFBEB] transition-colors cursor-pointer"
            >
              <Scale className="h-3 w-3 shrink-0 text-[#D97706]" />
              <span className="truncate">
                Ver exigências e modelos da {project.utility_company}
              </span>
            </button>
          </div>
        </div>

        {/* Navegação principal do fluxo do projeto */}
        <Tabs
          value={activeTab}
          onValueChange={(next) => {
            setSiteNotice("");
            setActiveTab(next);
            setChecklistRefreshSignal((n) => n + 1);
          }}
          className="w-full"
        >
          <TabsList className="flex-wrap h-auto gap-1 w-full justify-start bg-white border border-[#E2E8F0] shadow-xs p-1.5">
            <TabsTrigger
              id="tab-visao-tecnica"
              value="tecnico"
              className="px-2.5 py-1.5 text-xs gap-1.5 [&[data-state=active]_svg]:text-[#F5A114]"
            >
              <Zap className="h-3.5 w-3.5 shrink-0" />
              Resumo
            </TabsTrigger>
            <TabsTrigger id="tab-cliente" value="cliente" className="gap-1.5 px-2.5 py-1.5 text-xs [&[data-state=active]_svg]:text-[#F5A114]">
              <MapPin className="size-3.5"/>Cliente e UC
            </TabsTrigger>
            <TabsTrigger
              id="tab-dimensionamento-completo"
              value="dimensionamento"
              className="px-2.5 py-1.5 text-xs gap-1.5 [&[data-state=active]_svg]:text-[#F5A114]"
            >
              <Sliders className="h-3.5 w-3.5 shrink-0" />
              Equipamentos
            </TabsTrigger>
            <TabsTrigger
              id="tab-proposta-comercial"
              value="proposta"
              className="px-2.5 py-1.5 text-xs gap-1.5 [&[data-state=active]_svg]:text-[#F5A114]"
            >
              <FileText className="h-3.5 w-3.5 shrink-0" />
              Proposta
            </TabsTrigger>
            <TabsTrigger
              id="tab-art-crea"
              value="art"
              className="px-2.5 py-1.5 text-xs gap-1.5 [&[data-state=active]_svg]:text-[#F5A114]"
            >
              <FileSignature className="h-3.5 w-3.5 shrink-0" />
              ART/TRT
            </TabsTrigger>
            <TabsTrigger
              id="tab-unifilar-cad"
              value="cad"
              className="px-2.5 py-1.5 text-xs gap-1.5 [&[data-state=active]_svg]:text-[#F5A114]"
            >
              <FileCode2 className="h-3.5 w-3.5 shrink-0" />
              Diagramas
            </TabsTrigger>
            <TabsTrigger
              id="tab-homologacao"
              value="homologacao"
              className="px-2.5 py-1.5 text-xs gap-1.5 [&[data-state=active]_svg]:text-[#F5A114]"
            >
              <FolderArchive className="h-3.5 w-3.5 shrink-0" />
              Dossiê
            </TabsTrigger>
          </TabsList>

          {/* Preserva as alterações ainda não salvas ao navegar pelas abas técnicas. */}
          <div hidden={activeTab !== "tecnico"} className="mt-5">
            <ProjectCrmCard key={`${project.id}-${project.anonimizado_lgpd}`} projectId={project.id} />
          </div>

          {/* ==================== ABA 1: RESUMO ==================== */}
          <TabsContent value="tecnico" className="space-y-5">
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
                    {sizing?.bom?.totals.unpriced || sizing?.estimated_payback_years == null ? "Retorno pendente de preços" : `Retorno estimado ~${formatNumberBR(sizing?.estimated_payback_years ?? 0, 1)} anos`}
                  </p>
                </CardContent>
              </Card>
            </div>

            {!project.anonimizado_lgpd && (
              <SolarHistory key={project.id + project.location.version} project={project} onChange={(saved) => {
                setProject(saved);
                setChecklistRefreshSignal((n) => n + 1);
              }} />
            )}

            {/* 2. Especificação Técnica do Sistema (Largura total, sem cards aninhados) */}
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
                  <Button
                    id="btn-goto-complete-sizing"
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setActiveTab("dimensionamento")}
                    className="h-8 text-xs"
                  >
                    <Sliders className="h-3.5 w-3.5 text-[#F5A114]" />
                    Alterar Equipamentos
                  </Button>
                </div>
              </CardHeader>

              <CardContent className="p-0">
                <div className="divide-y divide-[#F1F5F9]">
                  {/* Linha 1: Módulos */}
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
                        className="shrink-0 h-8 text-xs self-start sm:self-center"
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
                        <Eye className="h-3.5 w-3.5 text-[#F5A114]" />
                        Datasheet
                      </Button>
                    )}
                  </div>

                  {/* Linha 2: Inversor */}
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
                        </p>
                      </div>
                    </div>
                    {sizing?.inverter_datasheet_url && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="shrink-0 h-8 text-xs self-start sm:self-center"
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
                        <Eye className="h-3.5 w-3.5 text-[#F5A114]" />
                        Datasheet
                      </Button>
                    )}
                  </div>

                  {/* Linha 3: Proteção */}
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

                  {/* Linha 4: Cabeamento */}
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

                {project.notes && (
                  <div className="border-t border-[#E2E8F0] bg-[#F8FAFC] px-5 py-3.5">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                      Observações Técnicas
                    </p>
                    <p className="mt-1 text-xs text-[#334155] leading-relaxed whitespace-pre-line">
                      {project.notes}
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* 3. Bloco Intermediário Equilibrado: Financeiro + Fatura/Cliente */}
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              {/* Resumo Financeiro & Próximos Passos */}
              <Card className="border-[#E2E8F0] shadow-xs flex flex-col justify-between">
                <div>
                  <CardHeader className="pb-3 border-b border-[#F1F5F9]">
                    <CardTitle className="flex items-center gap-2 text-base">
                      <TrendingUp className="h-4 w-4 text-[#10B981]" />
                      Viabilidade &amp; Sustentabilidade
                    </CardTitle>
                    <CardDescription className="text-xs">
                      Estimativa preliminar com base na tarifa e irradiação local.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="p-0">
                    <div className="divide-y divide-[#F1F5F9] px-5 text-sm">
                      <div className="flex items-center justify-between gap-2 py-3">
                        <span className="text-xs text-[#475569]">Investimento estimado (ref.)</span>
                        <span className="font-mono font-bold text-[#11182B] tabular-nums whitespace-nowrap">
                          {sizing?.bom?.totals.unpriced ? "Parcial · " : ""}{formatCurrencyBRL(sizing?.estimated_capex_brl ?? 0)}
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

                <div className="border-t border-[#F1F5F9] p-4 space-y-2.5 bg-[#F8FAFC]/60">
                  <Button
                    type="button"
                    className="w-full"
                    onClick={() => setActiveTab("proposta")}
                  >
                    <FileText className="h-4 w-4" />
                    Abrir Gerador de Proposta PDF
                    <ArrowRight className="h-3.5 w-3.5 ml-auto" />
                  </Button>
                  <div className="grid grid-cols-3 gap-1.5">
                    <button
                      type="button"
                      onClick={() => setActiveTab("art")}
                      className="rounded-lg border border-[#E2E8F0] bg-white py-1.5 text-[11px] font-semibold text-[#334155] hover:border-[#11182B] hover:text-[#11182B] transition-colors cursor-pointer"
                    >
                      ART/TRT →
                    </button>
                    <button
                      type="button"
                      onClick={() => setActiveTab("cad")}
                      className="rounded-lg border border-[#E2E8F0] bg-white py-1.5 text-[11px] font-semibold text-[#334155] hover:border-[#11182B] hover:text-[#11182B] transition-colors cursor-pointer"
                    >
                      Diagramas →
                    </button>
                    <button
                      type="button"
                      onClick={() => setActiveTab("homologacao")}
                      className="rounded-lg border border-[#E2E8F0] bg-white py-1.5 text-[11px] font-semibold text-[#334155] hover:border-[#11182B] hover:text-[#11182B] transition-colors cursor-pointer"
                    >
                      Dossiê →
                    </button>
                  </div>
                </div>
              </Card>

              {/* Fatura, Anexos & Contato do Cliente */}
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
                          Documentos vinculados e dados do titular da UC.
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
                    {/* Anexos */}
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
                            onClick={() => handleOpenSignedDocument(att.id)}
                            className="flex w-full items-center justify-between gap-3 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2.5 text-left hover:border-[#F5A114] hover:bg-white transition-all cursor-pointer"
                          >
                            <div className="min-w-0">
                              <div className="flex items-center gap-1.5">
                                <Badge variant={att.category === "invoice" ? "amber" : "outline"} className="text-[10px]">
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

                    {/* Contato do cliente */}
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

                {/* Rodapé discreto de gestão de dados */}
                <div className="border-t border-[#F1F5F9] bg-[#F8FAFC]/60 px-4 py-3 space-y-2.5">
                  {project.cliente_id && !project.anonimizado_lgpd && confirmAnonymize ? (
                    <div
                      id="lgpd-confirm-box"
                      className="rounded-lg border border-red-300 bg-red-50 p-3 space-y-2.5"
                    >
                      <div className="flex items-start gap-2 text-xs text-red-800">
                        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                        <span>
                          <strong>Ação irreversível.</strong> Esta ação substitui dados de identificação em
                          todos os projetos deste cliente na empresa e solicita a exclusão dos anexos
                          e fotos. Os parâmetros técnicos e as cópias já exportadas permanecem.
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <Button
                          id="btn-cancel-anonymize-lgpd"
                          type="button"
                          variant="outline"
                          size="sm"
                          className="flex-1 h-8 text-xs"
                          onClick={() => setConfirmAnonymize(false)}
                          disabled={anonymizing}
                        >
                          Cancelar
                        </Button>
                        <Button
                          id="btn-confirm-anonymize-lgpd"
                          type="button"
                          size="sm"
                          className="flex-1 h-8 text-xs bg-red-600 text-white hover:bg-red-700"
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
                          onClick={() => setConfirmAnonymize(true)}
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

            {/* 4. Histórico de Consumo 12 Meses (Gráfico limpo com linha média e valores integrados) */}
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
                  {/* Linha tracejada de referência da média mensal */}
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
                              isPeak
                                ? "bg-[#F5A114]"
                                : "bg-[#11182B] group-hover:bg-[#1E293B]",
                            )}
                            style={{ height: `${pct}%` }}
                          />
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Tabela limpa de meses sem caixas aninhadas */}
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
          </TabsContent>

        <TabsContent value="cliente" className="space-y-3">
          {siteNotice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{siteNotice}</p>}
          <ClientSiteTab key={project.updated_at} project={project} onSaved={p=>{
            setProject(p);setSiteNotice("Dados da instalação salvos. ART e dossiê atualizados.");
            setChecklistRefreshSignal(n=>n+1);
          }}/>
        </TabsContent>
        <TabsContent value="dimensionamento">
          <CompleteSizingTab
            initialKit={searchParams.get("kit")}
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
            onSaved={refreshSavedProject}
            key={`${project.id}-${project.utility_company}`}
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
              key={`${project.id}-${project.utility_company}`}
              project={project}
              onConfigUpdated={() => {
                setChecklistRefreshSignal((n) => n + 1);
                refreshSavedProject();
              }}
            />
          </TabsContent>
        </Tabs>
      </div>

      {/* Coluna Recolhível Fixa à Direita (Desktop xl+) + Gaveta Lateral (Mobile/Tablet) */}
      <UtilityDeliveryChecklistSidebar
        projectId={project.id}
        utilityCompany={project.utility_company}
        refreshSignal={checklistRefreshSignal}
        isOpen={showDeliverySidebar}
        onToggleOpen={() => setShowDeliverySidebar((v) => !v)}
        mobileOpen={mobileChecklistOpen}
        onCloseMobile={() => setMobileChecklistOpen(false)}
        onSummaryChange={setChecklistSummary}
        onNavigateTab={(tab) => {
          setActiveTab(tab);
          setMobileChecklistOpen(false);
        }}
      />

      <DatasheetPreviewModal
        target={datasheetPreview}
        onClose={() => setDatasheetPreview(null)}
      />
      <UtilityNormasDrawer
        open={normasDrawerOpen}
        utilityKey={project.utility_company}
        onClose={() => setNormasDrawerOpen(false)}
      />
    </>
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
