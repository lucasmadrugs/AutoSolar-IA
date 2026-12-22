"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { SolarHistory } from "@/components/sizing/SolarHistory";
import { useParams, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  ArrowRightLeft,
  CheckCircle2,
  ExternalLink,
  Loader2,
  MapPin,
  Scale,
  Upload,
  X,
} from "lucide-react";

import { ClientSiteTab } from "@/components/location/ClientSiteTab";
import { ArtGeneratorTab } from "@/components/art/ArtGeneratorTab";
import { UnifilarCadTab } from "@/components/cad/UnifilarCadTab";
import { ClientUcStep } from "@/components/guided-flow/ClientUcStep";
import { DossierExportStep } from "@/components/guided-flow/DossierExportStep";
import { FinalReviewStep } from "@/components/guided-flow/FinalReviewStep";
import { GuidedFlowStepper } from "@/components/guided-flow/GuidedFlowStepper";
import { ProjectOverviewHub } from "@/components/guided-flow/ProjectOverviewHub";
import { UtilityDocumentsStep } from "@/components/guided-flow/UtilityDocumentsStep";
import { UtilityNormasDrawer } from "@/components/library/UtilityNormasDrawer";
import { usePlatformContext } from "@/components/layout/PlatformContext";
import { ProjectCrmCard } from "@/components/project/ProjectCrmCard";
import { HomologationDossierTab } from "@/components/homologation/HomologationDossierTab";
import { CommercialProposalTab } from "@/components/proposal/CommercialProposalTab";
import { CompleteSizingTab } from "@/components/sizing/CompleteSizingTab";
import {
  DatasheetPreviewModal,
  type DatasheetPreviewTarget,
} from "@/components/sizing/DatasheetPreviewModal";
import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  anonymizeClienteLgpd,
  getDocumentSignedDownloadUrl,
  getProject,
  getProjectGuidedFlow,
  resolveAssetUrl,
  updateProject,
  updateProjectGuidedFlow,
  uploadGuidedFlowDocument,
} from "@/lib/api";
import { formatDateBR } from "@/lib/formatters";
import type {
  EtapaDestinoId,
  EtapaFluxoId,
  GuidedFlowResponse,
  Project,
} from "@/lib/types";
import { cn } from "@/lib/utils";

function mapLegacyTabParam(tabParam: string | null): EtapaFluxoId | null {
  if (!tabParam) return null;
  if (tabParam === "tecnico" || tabParam === "visao_geral") return "visao_geral";
  if (tabParam === "cliente" || tabParam === "cliente_uc") return "cliente_uc";
  if (tabParam === "dimensionamento" || tabParam === "equipamentos") return "equipamentos";
  if (tabParam === "art" || tabParam === "rt_art") return "rt_art";
  if (tabParam === "documentos_concessionaria") return "documentos_concessionaria";
  if (tabParam === "cad" || tabParam === "diagramas") return "diagramas";
  if (tabParam === "revisao_final") return "revisao_final";
  if (tabParam === "homologacao" || tabParam === "dossie") return "dossie";
  if (tabParam === "proposta") return "proposta";
  return null;
}

const STEP_NUM_BY_ID: Partial<Record<EtapaFluxoId, number>> = {
  cliente_uc: 1,
  equipamentos: 2,
  rt_art: 3,
  documentos_concessionaria: 4,
  diagramas: 5,
  revisao_final: 6,
  dossie: 7,
};

function ProjectDetailContent() {
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const justCreated = searchParams.get("created") === "1";
  const tabParam = searchParams.get("tab");
  const [project, setProject] = useState<Project | null>(null);
  const [flow, setFlow] = useState<GuidedFlowResponse | null>(null);
  const [activeEtapa, setActiveEtapa] = useState<EtapaFluxoId>("visao_geral");
  const [focusSubetapa, setFocusSubetapa] = useState<string | null>(null);
  const [focusField, setFocusField] = useState<string | null>(null);
  const [siteNotice, setSiteNotice] = useState("");

  const [datasheetPreview, setDatasheetPreview] = useState<DatasheetPreviewTarget | null>(null);
  const [updatingUtility, setUpdatingUtility] = useState<boolean>(false);
  const [advancingStep, setAdvancingStep] = useState<boolean>(false);
  const [uploadingArt, setUploadingArt] = useState<boolean>(false);
  const [normasDrawerOpen, setNormasDrawerOpen] = useState<boolean>(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openingDocId, setOpeningDocId] = useState<string | null>(null);
  const [confirmAnonymize, setConfirmAnonymize] = useState(false);
  const [anonymizing, setAnonymizing] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  const { setProjectContext } = usePlatformContext();

  const refreshFlow = useCallback(async (projectId: string) => {
    const nextFlow = await getProjectGuidedFlow(projectId);
    setFlow(nextFlow);
    return nextFlow;
  }, []);

  useEffect(() => {
    if (!project) {
      setProjectContext(null);
      return;
    }
    const numberedSteps = flow?.etapas.filter((e) => e.numero !== null) ?? [];
    const currentStep = flow?.etapas.find((e) => e.id === activeEtapa);
    setProjectContext({
      code: project.code,
      clientName: project.client_name,
      utilityCompany: project.utility_company,
      currentStepLabel: currentStep?.titulo,
      stepNumber: currentStep?.numero ?? null,
      totalSteps: numberedSteps.length || undefined,
    });
  }, [project, flow, activeEtapa, setProjectContext]);

  useEffect(() => {
    return () => setProjectContext(null);
  }, [setProjectContext]);

  useEffect(() => {
    if (!params?.id) return;
    let mounted = true;
    Promise.all([getProject(params.id), getProjectGuidedFlow(params.id)])
      .then(([projData, flowData]) => {
        if (!mounted) return;
        setProject(projData);
        setFlow(flowData);

        const requested = mapLegacyTabParam(tabParam);
        if (requested) {
          const reqNum = STEP_NUM_BY_ID[requested];
          if (!reqNum || reqNum <= flowData.maior_etapa_desbloqueada) {
            setActiveEtapa(requested);
          } else {
            setActiveEtapa(flowData.etapa_atual);
          }
        } else {
          setActiveEtapa(flowData.etapa_atual);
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
  }, [params?.id, tabParam]);

  async function handleSelectEtapa(next: EtapaFluxoId) {
    if (!project || !flow) return;
    const reqNum = STEP_NUM_BY_ID[next];
    if (reqNum && reqNum > flow.maior_etapa_desbloqueada) {
      return; // Bloqueia pulo para etapa não visitada
    }
    setFocusField(null);
    setFocusSubetapa(null);
    setActiveEtapa(next);
    try {
      const updated = await updateProjectGuidedFlow(project.id, { etapa_atual: next });
      setFlow(updated);
    } catch {
      // mantém estado local em caso de erro transitório
    }
  }

  async function handleContinueFromStep(currentStep: EtapaFluxoId) {
    if (!project) return;
    setAdvancingStep(true);
    setFeedback(null);
    try {
      const updated = await updateProjectGuidedFlow(project.id, {
        etapa_atual: currentStep,
        avancar: true,
      });
      setFlow(updated);
      setActiveEtapa(updated.etapa_atual);
      setFocusField(null);
      setFocusSubetapa(null);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Não foi possível avançar para a próxima etapa.",
      });
    } finally {
      setAdvancingStep(false);
    }
  }

  function handleContinueWhereLeftOff() {
    if (!flow) return;
    const target = flow.etapas.find((e) => e.numero === flow.maior_etapa_desbloqueada);
    handleSelectEtapa(target ? target.id : "cliente_uc");
  }

  async function handleJumpToIssue(
    etapa: EtapaDestinoId,
    subetapa?: string | null,
    campo?: string | null,
  ) {
    if (!project || !flow) return;
    setFocusSubetapa(subetapa ?? null);
    setFocusField(campo ?? null);
    setActiveEtapa(etapa);
    try {
      const updated = await updateProjectGuidedFlow(project.id, {
        etapa_atual: etapa,
        subetapa_atual: subetapa ?? undefined,
      });
      setFlow(updated);
    } catch {
      // ignora erro secundário de persistência da navegação
    }
  }

  async function handleOpenSignedDocument(docId: string) {
    setOpeningDocId(docId);
    setFeedback(null);
    try {
      const signed = await getDocumentSignedDownloadUrl(docId);
      const resolved = resolveAssetUrl(signed.download_url) || signed.download_url;
      window.open(resolved, "_blank", "noopener,noreferrer");
      setFeedback({ type: "success", text: `Documento aberto: ${signed.original_filename}.` });
    } catch (err) {
      setFeedback({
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
    setFeedback(null);
    try {
      const res = await anonymizeClienteLgpd(project.cliente_id);
      const [refreshedProj, refreshedFlow] = await Promise.all([
        getProject(project.id),
        getProjectGuidedFlow(project.id),
      ]);
      setProject(refreshedProj);
      setFlow(refreshedFlow);
      setConfirmAnonymize(false);
      setFeedback({ type: "success", text: res.mensagem });
    } catch (err) {
      setFeedback({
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
    setFeedback(null);
    try {
      const updated = await updateProject(project.id, { utility_company: nextUtility });
      const nextFlow = await getProjectGuidedFlow(project.id);
      setProject(updated);
      setFlow(nextFlow);
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao atualizar concessionária do projeto.",
      });
    } finally {
      setUpdatingUtility(false);
    }
  }

  async function handleDismissUtilitySwitchNotice() {
    if (!project) return;
    try {
      const updated = await updateProjectGuidedFlow(project.id, { dispensar_aviso_troca: true });
      setFlow(updated);
    } catch {
      // ignora
    }
  }

  async function handleUploadSignedArt(file: File | null) {
    if (!project || !file) return;
    setUploadingArt(true);
    setFeedback(null);
    try {
      const res = await uploadGuidedFlowDocument(project.id, "art_assinada", file);
      await refreshFlow(project.id);
      setFeedback({ type: "success", text: `ART/TRT assinada anexada: ${res.original_filename}.` });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao enviar ART/TRT assinada.",
      });
    } finally {
      setUploadingArt(false);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20 text-sm text-[#64748B] gap-2">
        <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
        Carregando fluxo guiado do projeto...
      </div>
    );
  }

  if (error || !project || !flow) {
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
    void Promise.all([getProject(project.id), getProjectGuidedFlow(project.id)])
      .then(([saved, nextFlow]) => {
        setProject((previous) =>
          previous?.id === saved.id && previous.updated_at === project.updated_at ? saved : previous,
        );
        setFlow(nextFlow);
      })
      .catch(() =>
        setFeedback({ type: "error", text: "Reabra o projeto para conferir os dados atualizados." }),
      );
  };
  const artUpload = flow.uploads.art_assinada;

  return (
    <>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Button asChild variant="outline" size="sm" className="min-h-10">
            <Link href="/projetos">
              <ArrowLeft className="h-4 w-4" />
              Meus Projetos
            </Link>
          </Button>
          <Badge variant="outline" className="bg-white font-mono text-[11px]">
            {flow.manifesto.identidade.grupo} · {flow.manifesto.identidade.normas[0]?.codigo || "ABNT"}
          </Badge>
        </div>

        {justCreated && (
          <div
            id="project-created-banner"
            className="flex items-center gap-2.5 rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3 text-sm font-semibold text-[#047857]"
          >
            <CheckCircle2 className="h-5 w-5 shrink-0 text-[#10B981]" />
            Projeto {project.code} criado com sucesso! Siga o fluxo guiado a partir da Etapa 1.
          </div>
        )}

        {/* Aviso imediato de ação do usuário ao trocar concessionária (não é warning de falta) */}
        {flow.aviso_troca_concessionaria && (
          <div
            id="utility-switch-notice-banner"
            role="status"
            className="flex items-start justify-between gap-3 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3 text-xs text-[#92400E]"
          >
            <div className="flex items-start gap-2.5">
              <ArrowRightLeft className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" />
              <div>
                <p className="font-bold text-[#11182B]">
                  Concessionária alterada: {flow.aviso_troca_concessionaria.anterior} →{" "}
                  {flow.aviso_troca_concessionaria.atual}
                </p>
                <p className="mt-0.5">{flow.aviso_troca_concessionaria.mensagem}</p>
              </div>
            </div>
            <button
              type="button"
              aria-label="Dispensar aviso de troca de concessionária"
              onClick={handleDismissUtilitySwitchNotice}
              className="rounded-md p-1 text-[#92400E] hover:bg-amber-100 cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {feedback && (
          <div
            id="project-feedback-banner"
            className={cn(
              "flex items-center justify-between gap-2 rounded-xl border px-4 py-3 text-xs font-semibold",
              feedback.type === "success"
                ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]"
                : "border-red-200 bg-red-50 text-red-700",
            )}
          >
            <span>{feedback.text}</span>
            <button
              type="button"
              onClick={() => setFeedback(null)}
              className="text-[11px] opacity-70 hover:opacity-100 cursor-pointer"
            >
              Fechar
            </button>
          </div>
        )}

        {/* Cabeçalho do Projeto + Distribuidora */}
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
            <button type="button" onClick={() => handleSelectEtapa("cliente_uc")} className="flex max-w-full items-center gap-1.5 text-left text-xs text-[#64748B] hover:underline sm:text-sm">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-[#94A3B8]" />
              <span className="truncate">
                {project.installation_address}
                {project.client_document ? ` · ${project.client_document}` : ""}
              </span>
            </button>
          </div>

          <div className="w-full sm:w-64 shrink-0 space-y-1.5">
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
            <button
              disabled={project.revisao_distribuidora_pendente}
              id="btn-project-view-utility-normas"
              type="button"
              onClick={() => setNormasDrawerOpen(true)}
              className="inline-flex min-h-9 w-full items-center justify-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-1 text-[11px] font-semibold text-[#11182B] hover:border-[#F5A114] hover:bg-[#FFFBEB] transition-colors cursor-pointer"
            >
              <Scale className="h-3 w-3 shrink-0 text-[#D97706]" />
              <span className="truncate">
                Normas e modelos ({project.utility_company})
              </span>
            </button>
          </div>
        </div>

        {/* Stepper Universal do Fluxo Guiado (Visão geral + Etapas 1–7 + Proposta opcional) */}
        <GuidedFlowStepper
          etapas={flow.etapas}
          etapaAtual={activeEtapa}
          onSelectEtapa={handleSelectEtapa}
          disabled={advancingStep || updatingUtility}
        />

        {/* CRM preservado na Visão geral */}
        <div hidden={activeEtapa !== "visao_geral"}>
          <ProjectCrmCard key={`${project.id}-${project.anonimizado_lgpd}`} projectId={project.id} />
        </div>

        {/* ==================== VISÃO GERAL (HUB) ==================== */}
        {activeEtapa === "visao_geral" && (
          <div className="space-y-5">
            <ProjectOverviewHub
              project={project}
              flow={flow}
              openingDocId={openingDocId}
              confirmAnonymize={confirmAnonymize}
              anonymizing={anonymizing}
              onContinueWhereLeftOff={handleContinueWhereLeftOff}
              onSelectEtapa={handleSelectEtapa}
              onOpenSignedDocument={handleOpenSignedDocument}
              onSetConfirmAnonymize={setConfirmAnonymize}
              onAnonymizeClient={handleAnonymizeClient}
              onPreviewDatasheet={setDatasheetPreview}
            />
            {!project.anonimizado_lgpd && (
              <SolarHistory
                key={project.id + project.location.version}
                project={project}
                onChange={(saved) => {
                  setProject(saved);
                  void refreshFlow(saved.id);
                }}
              />
            )}
          </div>
        )}

        {/* ==================== ETAPA 1: CLIENTE E UC ==================== */}
        {activeEtapa === "cliente_uc" && (
          <div className="space-y-5">
            {siteNotice && (
              <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">
                {siteNotice}
              </p>
            )}
            <ClientSiteTab
              key={project.updated_at}
              project={project}
              onSaved={(saved) => {
                setProject(saved);
                setSiteNotice("Dados da instalação salvos. ART e dossiê atualizados.");
                void refreshFlow(saved.id);
              }}
            />
            <ClientUcStep
              key={`${project.id}-${project.utility_company}-${project.updated_at}-${flow.coordenadas_sirgas.latitude_str}-${flow.coordenadas_sirgas.longitude_str}`}
              project={project}
              flow={flow}
              focusField={focusField}
              onUtilityChanged={handleChangeUtility}
              onSaved={(updatedProj, updatedFlow) => {
                setProject(updatedProj);
                setFlow(updatedFlow);
                setActiveEtapa(updatedFlow.etapa_atual);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
            />
          </div>
        )}

        {/* ==================== ETAPA 2: EQUIPAMENTOS ==================== */}
        {activeEtapa === "equipamentos" && (
          <div className="space-y-5">
            <CompleteSizingTab
              initialKit={searchParams.get("kit")}
              key={`${project.id}-${project.utility_company}-${project.connection_type}`}
              project={project}
              onProjectUpdated={async (updated) => {
                setProject(updated);
                await refreshFlow(updated.id);
              }}
              onNavigateTab={(tab) => {
                const mapped = mapLegacyTabParam(tab);
                if (mapped) handleSelectEtapa(mapped);
              }}
            />

            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white p-4 shadow-xs">
              <Button
                type="button"
                variant="outline"
                onClick={() => handleSelectEtapa("cliente_uc")}
                className="min-h-11"
              >
                <ArrowLeft className="h-4 w-4" />
                Voltar (Cliente e UC)
              </Button>
              <Button
                id="btn-step2-continue"
                type="button"
                variant="navy"
                disabled={advancingStep}
                onClick={() => handleContinueFromStep("equipamentos")}
                className="min-h-11"
              >
                {advancingStep ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Continuar para RT e ART/TRT
                <ArrowRight className="h-4 w-4 text-[#F5A114]" />
              </Button>
            </div>
          </div>
        )}

        {/* ==================== ETAPA 3: RT E ART/TRT ==================== */}
        {activeEtapa === "rt_art" && (
          <div className="space-y-5">
            {/* Cartão neutro de acesso ao Perfil do RT + Upload de ART/TRT assinada */}
            <Card className="border-[#E2E8F0] shadow-xs">
              <CardContent className="p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="text-xs">
                  <p className="font-bold text-[#11182B]">
                    Responsável Técnico &amp; Anexo de ART/TRT assinada
                  </p>
                  <p className="text-[#64748B] mt-0.5">
                    {artUpload?.enviado
                      ? `ART/TRT assinada anexada: ${artUpload.original_filename}`
                      : "Gere o espelho abaixo, emita no CREA/CFT e anexe aqui o PDF assinado quando disponível."}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Button asChild variant="outline" size="sm" className="min-h-11 text-xs">
                    <Link href="/perfil">
                      <ExternalLink className="h-3.5 w-3.5" />
                      Dados do RT (/perfil)
                    </Link>
                  </Button>
                  <label
                    htmlFor="field-art_assinada"
                    className="inline-flex min-h-11 items-center gap-1.5 rounded-lg border border-[#CBD5E1] bg-white px-3 text-xs font-semibold text-[#11182B] hover:border-[#F5A114] cursor-pointer"
                  >
                    {uploadingArt ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Upload className="h-3.5 w-3.5 text-[#D97706]" />
                    )}
                    {artUpload?.enviado ? "Substituir ART/TRT" : "Anexar ART/TRT assinada"}
                    <input
                      id="field-art_assinada"
                      type="file"
                      accept=".pdf,.jpg,.jpeg,.png,.webp"
                      className="sr-only"
                      onChange={(e) => handleUploadSignedArt(e.target.files?.[0] ?? null)}
                    />
                  </label>
                </div>
              </CardContent>
            </Card>

            <ArtGeneratorTab
              key={`${project.id}-${project.utility_company}-${project.updated_at}`}
              project={project}
              guidedMode
              onDataChanged={() => {
                refreshFlow(project.id);
                refreshSavedProject();
              }}
            />

            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white p-4 shadow-xs">
              <Button
                type="button"
                variant="outline"
                onClick={() => handleSelectEtapa("equipamentos")}
                className="min-h-11"
              >
                <ArrowLeft className="h-4 w-4" />
                Voltar (Equipamentos)
              </Button>
              <Button
                id="btn-step3-continue"
                type="button"
                variant="navy"
                disabled={advancingStep}
                onClick={() => handleContinueFromStep("rt_art")}
                className="min-h-11"
              >
                {advancingStep ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Continuar para Documentos da concessionária
                <ArrowRight className="h-4 w-4 text-[#F5A114]" />
              </Button>
            </div>
          </div>
        )}

        {/* ==================== ETAPA 4: DOCUMENTOS DA CONCESSIONÁRIA ==================== */}
        {activeEtapa === "documentos_concessionaria" && (
          <div className="space-y-5">
            <UtilityDocumentsStep
            key={`${project.id}-${flow.manifesto.identidade.id}`}
            project={project}
            flow={flow}
            focusSubetapa={focusSubetapa}
            focusField={focusField}
            onNavigateEtapa={handleSelectEtapa}
            onFlowUpdated={(nextFlow) => {
              setFlow(nextFlow);
              if (nextFlow.etapa_atual !== activeEtapa) {
                setActiveEtapa(nextFlow.etapa_atual);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }
              }}
            />
            <HomologationDossierTab
              key={`${project.id}-${project.utility_company}-${project.updated_at}`}
              project={project}
              onConfigUpdated={() => {
                void refreshFlow(project.id);
                refreshSavedProject();
              }}
            />
          </div>
        )}

        {/* ==================== ETAPA 5: DIAGRAMAS ==================== */}
        {activeEtapa === "diagramas" && (
          <div className="space-y-5">
            {/* Requisitos gráficos vindos do manifesto da concessionária (informativo neutro) */}
            <Card className="border-[#E2E8F0] shadow-xs">
              <CardContent className="p-4 grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
                <div>
                  <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#64748B]">
                    Diagramas exigidos ({flow.manifesto.identidade.grupo})
                  </p>
                  <p className="mt-1 font-semibold text-[#11182B]">
                    {flow.manifesto.diagramas.tipos_exigidos.join(" · ")}
                  </p>
                </div>
                <div>
                  <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#64748B]">
                    Placa de advertência
                  </p>
                  <p className="mt-1 text-[#334155]">
                    {flow.manifesto.diagramas.placa_advertencia.dimensoes_mm
                      ? `${flow.manifesto.diagramas.placa_advertencia.dimensoes_mm} · `
                      : ""}
                    {flow.manifesto.diagramas.placa_advertencia.texto} (
                    {flow.manifesto.diagramas.placa_advertencia.norma_ref})
                  </p>
                </div>
                <div>
                  <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#64748B]">
                    Regras gráficas
                  </p>
                  <p className="mt-1 text-[#334155]">
                    {flow.manifesto.diagramas.regras_graficas[0] ||
                      "Padrão técnico conforme norma da distribuidora."}
                  </p>
                </div>
              </CardContent>
            </Card>

            <UnifilarCadTab
              key={`${project.id}-${project.utility_company}-${project.updated_at}`}
              project={project}
              guidedMode
              onArtifactGenerated={() => {
                refreshFlow(project.id);
              }}
            />

            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white p-4 shadow-xs">
              <Button
                type="button"
                variant="outline"
                onClick={() => handleSelectEtapa("documentos_concessionaria")}
                className="min-h-11"
              >
                <ArrowLeft className="h-4 w-4" />
                Voltar (Documentos da concessionária)
              </Button>
              <Button
                id="btn-step5-continue"
                type="button"
                variant="navy"
                disabled={advancingStep}
                onClick={() => handleContinueFromStep("diagramas")}
                className="min-h-11"
              >
                {advancingStep ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Continuar para Revisão final
                <ArrowRight className="h-4 w-4 text-[#F5A114]" />
              </Button>
            </div>
          </div>
        )}

        {/* ==================== ETAPA 6: REVISÃO FINAL (ÚNICO LUGAR DE PENDÊNCIAS) ==================== */}
        {activeEtapa === "revisao_final" && (
          <FinalReviewStep
            projectId={project.id}
            flow={flow}
            onJumpToIssue={handleJumpToIssue}
            onNavigateEtapa={handleSelectEtapa}
            onFlowUpdated={(nextFlow) => {
              setFlow(nextFlow);
              setActiveEtapa(nextFlow.etapa_atual);
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
          />
        )}

        {/* ==================== ETAPA 7: DOSSIÊ ==================== */}
        {activeEtapa === "dossie" && (
          <DossierExportStep
            project={project}
            flow={flow}
            onNavigateEtapa={handleSelectEtapa}
            onExportCompleted={async () => {
              await refreshFlow(project.id);
            }}
          />
        )}

        {/* ==================== TRILHA PARALELA OPCIONAL: PROPOSTA ==================== */}
        {activeEtapa === "proposta" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-2.5 text-xs text-[#475569]">
              <span>
                <strong>Trilha comercial paralela (opcional):</strong> a Proposta Comercial não
                bloqueia o fluxo de homologação.
              </span>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={handleContinueWhereLeftOff}
                className="min-h-9 text-xs"
              >
                Voltar ao fluxo de homologação →
              </Button>
            </div>
            <CommercialProposalTab
              onSaved={refreshSavedProject}
              key={`${project.id}-${project.utility_company}-${project.updated_at}`}
              project={project}
            />
          </div>
        )}
      </div>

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
          Carregando fluxo guiado do projeto...
        </div>
      }
    >
      <ProjectDetailContent />
    </Suspense>
  );
}
