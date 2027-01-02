"use client";

import { HelpCenter } from "@/components/HelpCenter";
import { ProjectReview } from "@/components/ProjectReview";
import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { SolarHistory } from "@/components/sizing/SolarHistory";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  ClipboardCheck,
  FileCheck2,
  FolderCog,
  Loader2,
  MapPin,
  Scale,
  X,
} from "lucide-react";

import { ClientSiteTab } from "@/components/location/ClientSiteTab";
import { RtBoundary } from "@/components/project/ProjectRecovery";
import { ArtMirrorTab } from "@/components/art/ArtMirrorTab";
import { UnifilarCadTab } from "@/components/cad/UnifilarCadTab";
import { ClientUcStep } from "@/components/guided-flow/ClientUcStep";
import { DiagramNormCards, DiagramStepLayout } from "@/components/guided-flow/DiagramStepLayout";
import { DossierExportStep } from "@/components/guided-flow/DossierExportStep";
import { FinalReviewStep } from "@/components/guided-flow/FinalReviewStep";
import { canVisit, destination, journey } from "@/lib/journey";
import { GuidedFlowStepper } from "@/components/guided-flow/GuidedFlowStepper";
import { ProjectOverviewHub } from "@/components/guided-flow/ProjectOverviewHub";
import { UtilityDocumentsStep } from "@/components/guided-flow/UtilityDocumentsStep";
import { UtilityNormasDrawer } from "@/components/library/UtilityNormasDrawer";
import { usePlatformContext } from "@/components/layout/PlatformContext";
import { ExtractionEntitlementDialog } from "@/components/project/ExtractionEntitlementDialog";
import { PreviewWatermarkOverlay } from "@/components/project/PreviewWatermarkOverlay";
import { ProjectEntitlementBanner } from "@/components/project/ProjectEntitlementBanner";
import { ProjectAutosaveStatus } from "@/components/project/ProjectAutosaveStatus";
import { ProjectConflictDialog } from "@/components/project/ProjectConflictDialog";
import { ProjectCrmCard } from "@/components/project/ProjectCrmCard";
import { ProjectOtherTabBanner } from "@/components/project/ProjectOtherTabBanner";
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
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { StatusAlert } from "@/components/ui/status-alert";
import { useProjectAutosaveCoordinator } from "@/hooks/useProjectAutosave";
import {
  anonymizeClienteLgpd,
  duplicateProject,
  getDocumentSignedDownloadUrl,
  getProject,
  getProjectEntitlement,
  getProjectGuidedFlow,
  resolveAssetUrl,
  updateProject,
  updateProjectGuidedFlow,
} from "@/lib/api";
import { formatDateBR } from "@/lib/formatters";
import { isVersionConflictError } from "@/lib/projectAutosave";
import type {
  EtapaFluxoId,
  GuidedFlowResponse,
  Project,
  ProjectEntitlementStatus,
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

function ProjectDetailContent() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const searchParams = useSearchParams();
  const justCreated = searchParams.get("created") === "1";
  const tabParam = searchParams.get("tab");
  const [project, setProject] = useState<Project | null>(null);
  const [flow, setFlow] = useState<GuidedFlowResponse | null>(null);
  const [activeEtapa, setActiveEtapa] = useState<EtapaFluxoId>("visao_geral");
  const [etapa4View, setEtapa4View] = useState<"documentos" | "avancado">("documentos");
  const [focusSubetapa, setFocusRequest] = useState<{ id: string } | null>(null);
  // Uma nova solicitação também reposiciona a mesma subetapa depois de uma edição.
  function setFocusSubetapa(id: string | null) {
    setFocusRequest(id ? { id } : null);
  }
  const [focusField, setFocusField] = useState<string | null>(null);
  const [siteNotice, setSiteNotice] = useState("");
  const [reloadNonce, setReloadNonce] = useState(0);
  const [entitlement, setEntitlement] = useState<ProjectEntitlementStatus | null>(null);

  const [datasheetPreview, setDatasheetPreview] = useState<DatasheetPreviewTarget | null>(null);
  const [updatingUtility, setUpdatingUtility] = useState<boolean>(false);
  const [advancingStep, setAdvancingStep] = useState<boolean>(false);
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

  const coordinator = useProjectAutosaveCoordinator({
    projectId: project?.id ?? params?.id ?? "",
    initialVersion: project?.versao ?? 1,
    initialUpdatedAt: project?.updated_at ?? null,
  });

  const refreshFlow = useCallback(async (projectId: string) => {
    const nextFlow = await getProjectGuidedFlow(projectId);
    setFlow(nextFlow);
    if (nextFlow.project_versao) {
      coordinator.syncServerVersion(nextFlow.project_versao);
    }
    return nextFlow;
  }, [coordinator]);

  const reloadProjectAndFlow = useCallback(async () => {
    const targetId = project?.id ?? params?.id;
    if (!targetId) return;
    const [projData, flowData] = await Promise.all([
      getProject(targetId),
      getProjectGuidedFlow(targetId),
    ]);
    setProject(projData);
    setFlow(flowData);
    coordinator.clearOtherTabNotice();
    coordinator.clearConflict();
    coordinator.syncServerVersion(projData.versao, { updatedAt: projData.updated_at });
    setReloadNonce((n) => n + 1);
  }, [coordinator, params?.id, project?.id]);

  const handleDuplicateFromConflict = useCallback(async () => {
    if (!project || !coordinator.activeConflict) return;
    const dup = await duplicateProject(project.id);
    await coordinator.activeConflict.onApplyToDuplicate(dup.id);
    router.push(`/projetos/${dup.id}`);
  }, [coordinator, project, router]);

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
    const projectId = project?.id;
    if (!projectId) return;
    let active = true;
    const loadEntitlement = () => {
      getProjectEntitlement(projectId)
        .then((data) => {
          if (active) setEntitlement(data);
        })
        .catch(() => {
          // prévia e rascunhos seguem acessíveis mesmo sem status carregado
        });
    };
    loadEntitlement();
    window.addEventListener("autosolar:entitlement-updated", loadEntitlement);
    return () => {
      active = false;
      window.removeEventListener("autosolar:entitlement-updated", loadEntitlement);
    };
  }, [project?.id, reloadNonce]);

  useEffect(() => {
    if (!params?.id) return;
    let mounted = true;
    Promise.all([getProject(params.id), getProjectGuidedFlow(params.id)])
      .then(([projData, flowData]) => {
        if (!mounted) return;
        setProject(projData);
        setFlow(flowData);

        const requested = mapLegacyTabParam(tabParam);
        if (requested && canVisit(flowData, requested)) {
          setActiveEtapa(requested);
          setFocusSubetapa(null);
        } else {
          setActiveEtapa(flowData.etapa_atual);
          setFocusSubetapa(flowData.subetapa_atual ?? null);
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

  async function handleSelectEtapa(next: EtapaFluxoId, sub?: string | null, field?: string | null) {
    if (!project || !flow) return;
    const target = destination(flow, next, sub, field);
    if (!target || !(await coordinator.flushAll())) return;
    const previousEtapa = activeEtapa;
    const previousFocusField = focusField;
    if (target.id === "documentos_concessionaria") setEtapa4View("documentos");
    setFocusField(target.field);
    setFocusSubetapa(target.sub);
    setActiveEtapa(target.id);
    requestAnimationFrame(() => {
      const control = target.field && document.getElementById(`field-${target.field}`);
      const anchor = document.getElementById(target.id === "visao_geral" ? "project-journey" : "journey-content");
      const element = control || anchor;
      element?.focus({ preventScroll: true });
      element?.scrollIntoView({ block: control ? "center" : "start" });
    });
    try {
      const updated = await updateProjectGuidedFlow(
        project.id,
        // null explícito limpa a subetapa salva no servidor.
        { etapa_atual: target.id, subetapa_atual: target.sub },
        { versaoBase: coordinator.getVersao() },
      );
      coordinator.syncServerVersion(updated.project_versao);
      setFlow(updated);
    } catch (err) {
      // Reverte a etapa otimista e mostra a causa real (ex.: 422 etapa
      // ainda não desbloqueada), não uma mensagem genérica.
      setActiveEtapa(previousEtapa);
      setFocusField(previousFocusField);
      setFocusSubetapa(flow.subetapa_atual ?? null);
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Não foi possível registrar a mudança de etapa. Tente novamente.",
      });
    }
  }

  async function handleContinueFromStep(currentStep: EtapaFluxoId) {
    if (!project) return;
    setAdvancingStep(true);
    setFeedback(null);
    try {
      const flushed = await coordinator.flushAll();
      if (!flushed) return;
      const updated = await updateProjectGuidedFlow(
        project.id,
        {
          etapa_atual: currentStep,
          avancar: true,
        },
        { versaoBase: coordinator.getVersao() },
      );
      coordinator.syncServerVersion(updated.project_versao, {
        section: currentStep,
        broadcast: true,
        markSaved: true,
      });
      setFlow(updated);
      setActiveEtapa(updated.etapa_atual);
      setFocusField(null);
      setFocusSubetapa(null);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      if (isVersionConflictError(err)) {
        coordinator.reportConflict({
          sectionId: currentStep,
          conflict: err.conflict,
          localSnapshot: {},
          onApplyResolved: async () => {
            await reloadProjectAndFlow();
          },
          onReloadSection: async () => {
            await reloadProjectAndFlow();
          },
          onApplyToDuplicate: async () => {
            coordinator.clearConflict();
          },
        });
        return;
      }
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Não foi possível avançar para a próxima etapa.",
      });
    } finally {
      setAdvancingStep(false);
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
      coordinator.syncServerVersion(refreshedProj.versao, { updatedAt: refreshedProj.updated_at });
      setReloadNonce((n) => n + 1);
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
    const flushed = await coordinator.flushAll();
    if (!flushed) return;
    setUpdatingUtility(true);
    setFeedback(null);
    try {
      const updated = await updateProject(
        project.id,
        { utility_company: nextUtility },
        { versaoBase: coordinator.getVersao() },
      );
      coordinator.syncServerVersion(updated.versao, {
        section: "cliente_uc",
        broadcast: true,
        markSaved: true,
        updatedAt: updated.updated_at,
      });
      const nextFlow = await getProjectGuidedFlow(project.id);
      setProject(updated);
      setFlow(nextFlow);
      setReloadNonce((n) => n + 1);
    } catch (err) {
      if (isVersionConflictError(err)) {
        coordinator.reportConflict({
          sectionId: "cliente_uc",
          conflict: err.conflict,
          localSnapshot: { utility_company: nextUtility },
          onApplyResolved: async (merged, targetVersion) => {
            const updated = await updateProject(project.id, merged, { versaoBase: targetVersion });
            coordinator.clearConflict();
            coordinator.syncServerVersion(updated.versao, {
              section: "cliente_uc",
              broadcast: true,
              markSaved: true,
              updatedAt: updated.updated_at,
            });
            setProject(updated);
            setFlow(await getProjectGuidedFlow(project.id));
            setReloadNonce((n) => n + 1);
          },
          onReloadSection: async () => {
            await reloadProjectAndFlow();
          },
          onApplyToDuplicate: async (dupId) => {
            await updateProject(dupId, { utility_company: nextUtility }, { versaoBase: 1, draftMode: true });
            coordinator.clearConflict();
          },
        });
        return;
      }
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
      const updated = await updateProjectGuidedFlow(
        project.id,
        { dispensar_aviso_troca: true },
        { versaoBase: coordinator.getVersao() },
      );
      coordinator.syncServerVersion(updated.project_versao, {
        section: "cliente_uc",
        broadcast: true,
      });
      setFlow(updated);
    } catch {
      // ignora
    }
  }

  if (loading) {
    return (
      <SkeletonGroup label="Carregando fluxo guiado do projeto…" className="space-y-5">
        <div className="surface-sheet space-y-3 p-5">
          <div className="flex gap-2">
            <Skeleton className="h-5 w-28" />
            <Skeleton className="h-5 w-20" />
          </div>
          <Skeleton className="h-8 w-72 max-w-full" />
          <Skeleton className="h-4 w-96 max-w-full" />
        </div>
        <div className="surface-sheet flex gap-2 p-2.5 overflow-hidden">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-12 w-36 shrink-0" />
          ))}
        </div>
        <div className="surface-sheet h-64 w-full" />
      </SkeletonGroup>
    );
  }

  if (error || !project || !flow) {
    return (
      <div className="space-y-4">
        <Button asChild variant="outline" size="sm" className="min-h-11">
          <Link href="/projetos">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Voltar para Meus Projetos
          </Link>
        </Button>
        <StatusAlert
          severity="blocking"
          severityLabel="Erro"
          title="Não foi possível abrir o projeto"
          description={error || "Projeto não encontrado."}
        />
      </div>
    );
  }

  const refreshSavedProject = () => {
    void Promise.all([getProject(project.id), getProjectGuidedFlow(project.id)])
      .then(([saved, nextFlow]) => {
        setProject(saved);
        setFlow(nextFlow);
        coordinator.syncServerVersion(saved.versao, { updatedAt: saved.updated_at });
      })
      .catch(() =>
        setFeedback({ type: "error", text: "Reabra o projeto para conferir os dados atualizados." }),
      );
  };

  return (
    <>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Button asChild variant="outline" size="sm" className="min-h-11">
            <Link href="/projetos">
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Meus Projetos
            </Link>
          </Button>
        </div>

        {justCreated && (
          <StatusAlert
            id="project-created-banner"
            severity="success"
            severityLabel="Criado"
            title={`Projeto ${project.code} criado com sucesso`}
            description="Siga o fluxo guiado a partir da Etapa 1."
          />
        )}

        {/* Aviso imediato de ação do usuário ao trocar concessionária */}
        {flow.aviso_troca_concessionaria && (
          <StatusAlert
            id="utility-switch-notice-banner"
            severity="warning"
            severityLabel="Concessionária alterada"
            title={`${flow.aviso_troca_concessionaria.anterior} → ${flow.aviso_troca_concessionaria.atual}`}
            description={flow.aviso_troca_concessionaria.mensagem}
            action={
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Dispensar aviso de troca de concessionária"
                onClick={handleDismissUtilitySwitchNotice}
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </Button>
            }
          />
        )}

        {coordinator.otherTabNotice && (
          <ProjectOtherTabBanner
            notice={coordinator.otherTabNotice}
            onReload={() => void reloadProjectAndFlow()}
          />
        )}

        {feedback && (
          <StatusAlert
            id="project-feedback-banner"
            severity={feedback.type === "success" ? "success" : "blocking"}
            severityLabel={feedback.type === "success" ? "Atualizado" : "Erro"}
            title={feedback.text}
            action={
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="min-h-11"
                onClick={() => setFeedback(null)}
              >
                Fechar
              </Button>
            }
          />
        )}

        {/* Cabeçalho do Projeto como folha técnica + Distribuidora */}
        <section className="surface-sheet flex flex-col gap-4 p-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="flex min-w-0 flex-col gap-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="navy" className="font-mono">
                {project.code}
              </Badge>
              <Badge variant="outline">{project.connection_type}</Badge>
              <HelpCenter screen="Jornada do projeto" step={flow.etapas.find((e) => e.id === activeEtapa)?.numero} />
              {!project.anonimizado_lgpd && (
                <ProjectReview key={project.id} coordinator={coordinator} code={project.code} />
              )}
              <span className="text-xs text-[var(--ink-muted)]">
                Criado em {formatDateBR(project.created_at)}
              </span>
            </div>
            <h1 className="font-sans text-2xl font-bold tracking-[-0.025em] text-[var(--ink)] sm:text-[26px]">
              {project.client_name}
            </h1>
            <button
              type="button"
              onClick={() => handleSelectEtapa("cliente_uc")}
              aria-label={`Editar dados de Cliente e UC: ${project.installation_address}${project.client_document ? ` · ${project.client_document}` : ""}`}
              className="app-focus flex min-h-11 max-w-full cursor-pointer items-center gap-1.5 rounded-[var(--radius-stamp)] py-1.5 text-left text-xs text-[var(--ink-muted)] hover:text-[var(--ink)] hover:underline sm:text-sm"
            >
              <MapPin className="h-3.5 w-3.5 shrink-0 text-[var(--ink-subtle)]" aria-hidden="true" />
              <span className="min-w-0 break-words sm:truncate">
                {project.installation_address}
                {project.client_document ? (
                  <>
                    {" · "}
                    <span className="font-mono">{project.client_document}</span>
                  </>
                ) : null}
              </span>
            </button>
          </div>

          <div className="w-full shrink-0 space-y-1.5 sm:w-72">
            <label
              htmlFor="project-header-utility-search"
              className="block text-xs font-semibold text-[var(--ink-muted)]"
            >
              Concessionária
            </label>
            <UtilitySearchCombobox
              id="project-header-utility-search"
              value={project.utility_company}
              disabled={updatingUtility}
              compact
              onChange={(nextKey) => handleChangeUtility(nextKey)}
            />
            <Button
              disabled={project.revisao_distribuidora_pendente}
              id="btn-project-view-utility-normas"
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setNormasDrawerOpen(true)}
              className="min-h-11 w-full justify-center text-xs"
            >
              <Scale className="h-3.5 w-3.5 shrink-0 text-[var(--amber-700)]" aria-hidden="true" />
              <span className="truncate">
                Normas e modelos ({project.utility_company})
              </span>
            </Button>
            {!project.revisao_distribuidora_pendente && (
              <Button
                asChild
                id="btn-project-view-utility-requirements"
                variant="outline"
                size="sm"
                className="min-h-11 w-full justify-center text-xs"
              >
                <Link
                  href={`/exigencias?concessionaria=${encodeURIComponent(project.utility_company)}&projeto=${encodeURIComponent(project.id)}`}
                >
                  <ClipboardCheck
                    className="h-3.5 w-3.5 shrink-0 text-[var(--amber-700)]"
                    aria-hidden="true"
                  />
                  <span className="truncate">O que a concessionária exige</span>
                </Link>
              </Button>
            )}
          </div>
        </section>

        <GuidedFlowStepper
          flow={flow}
          active={activeEtapa}
          navigate={handleSelectEtapa}
          disabled={advancingStep || updatingUtility}
          saveStatus={
            <ProjectAutosaveStatus
              phase={coordinator.phase}
              lastSavedAt={coordinator.lastSavedAt}
              errorMessage={coordinator.errorMessage}
              versao={coordinator.versao}
              onRetry={coordinator.retryNow}
            />
          }
        />

        <div id="journey-content" tabIndex={-1} className="scroll-mt-48 space-y-5 focus:outline-none lg:scroll-mt-44">
        <ProjectEntitlementBanner
          projectId={project.id}
          activeEtapa={activeEtapa}
          entitlement={entitlement}
          onEntitlementUpdated={(next) => {
            setEntitlement(next);
            window.dispatchEvent(new CustomEvent("autosolar:entitlement-updated"));
          }}
          onGoToClientStep={() => void handleSelectEtapa("cliente_uc")}
        />
        {entitlement?.preview_watermark_required &&
          !entitlement.blocked_code?.startsWith("FREE_QUOTA") &&
          activeEtapa === "dossie" && (
            <div>
              <PreviewWatermarkOverlay />
            </div>
          )}
        {/* CRM preservado na Visão geral */}
        <div hidden={activeEtapa !== "visao_geral"}>
          <ProjectCrmCard
            key={`${project.id}-${project.anonimizado_lgpd}-${reloadNonce}`}
            projectId={project.id}
            coordinator={coordinator}
          />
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
              onSelectEtapa={handleSelectEtapa}
              onOpenSignedDocument={handleOpenSignedDocument}
              onSetConfirmAnonymize={setConfirmAnonymize}
              onAnonymizeClient={handleAnonymizeClient}
              onPreviewDatasheet={setDatasheetPreview}
            />
            {!project.anonimizado_lgpd && (
              <SolarHistory
                key={project.id + project.location.version + reloadNonce}
                project={project}
                versaoBase={coordinator.versao}
                onVersionUpdated={(v) =>
                  coordinator.syncServerVersion(v, { section: "visao_geral", broadcast: true, markSaved: true })
                }
                onChange={(saved) => {
                  setProject(saved);
                  coordinator.syncServerVersion(saved.versao, { updatedAt: saved.updated_at });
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
              <StatusAlert
                severity="success"
                severityLabel="Salvo"
                title={siteNotice}
              />
            )}
            <ClientSiteTab
              key={`${project.id}-${reloadNonce}`}
              project={project}
              coordinator={coordinator}
              onReloadProject={reloadProjectAndFlow}
              onSaved={(saved, opts) => {
                setProject(saved);
                if (!opts?.fromAutosave) {
                  setSiteNotice("Dados da instalação salvos. Espelho e dossiê atualizados.");
                }
                void refreshFlow(saved.id);
              }}
            />
            <ClientUcStep
              key={`${project.id}-${project.utility_company}-${reloadNonce}`}
              project={project}
              flow={flow}
              focusField={focusField}
              compactEntryOnly
              coordinator={coordinator}
              onReloadProject={reloadProjectAndFlow}
              onUtilityChanged={handleChangeUtility}
              onAutosaved={(updatedProj, updatedFlow) => {
                if (updatedProj) setProject(updatedProj);
                if (updatedFlow) setFlow(updatedFlow);
                else void refreshFlow(project.id);
              }}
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
              key={`${project.id}-${project.utility_company}-${project.connection_type}-${reloadNonce}`}
              project={project}
              coordinator={coordinator}
              onReloadProject={reloadProjectAndFlow}
              onProjectUpdated={async (updated) => {
                setProject(updated);
                await refreshFlow(updated.id);
              }}
              onNavigateTab={(tab) => {
                const mapped = mapLegacyTabParam(tab);
                if (mapped) handleSelectEtapa(mapped);
              }}
            />

            <div className="surface-sheet flex flex-wrap items-center justify-between gap-3 p-4">
              <Button
                type="button"
                variant="outline"
                className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
                onClick={() => handleSelectEtapa("cliente_uc")}
              >
                <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
                Voltar (Cliente e UC)
              </Button>
              <Button
                id="btn-step2-continue"
                type="button"
                variant="navy"
                className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
                loading={advancingStep}
                onClick={() => handleContinueFromStep("equipamentos")}
              >
                Continuar para RT e ART/TRT
                <ArrowRight className="h-4 w-4 shrink-0 text-[var(--amber-500)]" aria-hidden="true" />
              </Button>
            </div>
          </div>
        )}

        {/* ==================== ETAPA 3: RT E ART/TRT ==================== */}
        {activeEtapa === "rt_art" && (
          <RtBoundary key={project.id} onBack={() => handleSelectEtapa("equipamentos")}>
            <div className="space-y-5">
              <ArtMirrorTab
                key={`${project.id}-${reloadNonce}`}
                projectId={project.id}
                coordinator={coordinator}
                onReloadProject={reloadProjectAndFlow}
                focusField={focusField}
                onJump={(step, field) => handleSelectEtapa(step, null, field)}
                onProposal={() => handleSelectEtapa("proposta")}
                onDataChanged={() => {
                  void refreshFlow(project.id);
                  refreshSavedProject();
                }}
              />

              <div className="surface-sheet flex flex-wrap items-center justify-between gap-3 p-4">
                <Button
                  type="button"
                  variant="outline"
                  className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
                  onClick={() => handleSelectEtapa("equipamentos")}
                >
                  <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
                  Voltar (Equipamentos)
                </Button>
                <Button
                  id="btn-step3-continue"
                  type="button"
                  variant="navy"
                  className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
                  loading={advancingStep}
                  onClick={() => handleContinueFromStep("rt_art")}
                >
                  Continuar para Documentos da concessionária
                  <ArrowRight className="h-4 w-4 shrink-0 text-[var(--amber-500)]" aria-hidden="true" />
                </Button>
              </div>
            </div>
          </RtBoundary>
        )}

        {/* ==================== ETAPA 4: DOCUMENTOS DA CONCESSIONÁRIA ==================== */}
        {activeEtapa === "documentos_concessionaria" && (
          <div className="space-y-5">
            <div
              role="tablist"
              aria-label="Seções de documentos da concessionária"
              className="surface-sheet inline-flex w-full flex-wrap gap-1.5 p-1.5 sm:w-auto"
              onKeyDown={(e) => {
                if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
                const tabs = Array.from(
                  e.currentTarget.querySelectorAll<HTMLButtonElement>('[role="tab"]'),
                );
                const idx = tabs.indexOf(e.target as HTMLButtonElement);
                if (idx < 0 || tabs.length === 0) return;
                e.preventDefault();
                const nextIdx =
                  e.key === "Home"
                    ? 0
                    : e.key === "End"
                      ? tabs.length - 1
                      : (idx + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
                const nextTab = tabs[nextIdx];
                setEtapa4View(nextTab.id === "tab-etapa4-avancado" ? "avancado" : "documentos");
                nextTab.focus();
              }}
            >
              <button
                id="tab-etapa4-documentos"
                role="tab"
                type="button"
                tabIndex={etapa4View === "documentos" ? 0 : -1}
                aria-selected={etapa4View === "documentos"}
                aria-controls="panel-etapa4-documentos"
                onClick={() => setEtapa4View("documentos")}
                className={cn(
                  "app-focus inline-flex min-h-11 flex-1 cursor-pointer items-center justify-center gap-2 rounded-[var(--radius-control)] px-4 py-2 text-center text-xs font-semibold transition-colors duration-[var(--duration-quick)] sm:flex-none",
                  etapa4View === "documentos"
                    ? "border border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                    : "text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]",
                )}
              >
                <FileCheck2
                  className={cn(
                    "h-4 w-4 shrink-0",
                    etapa4View === "documentos"
                      ? "text-[var(--amber-400)]"
                      : "text-[var(--ink-muted)]",
                  )}
                  aria-hidden="true"
                />
                Documentos da concessionária
              </button>
              <button
                id="tab-etapa4-avancado"
                role="tab"
                type="button"
                tabIndex={etapa4View === "avancado" ? 0 : -1}
                aria-selected={etapa4View === "avancado"}
                aria-controls="panel-etapa4-avancado"
                onClick={() => setEtapa4View("avancado")}
                className={cn(
                  "app-focus inline-flex min-h-11 flex-1 cursor-pointer items-center justify-center gap-2 rounded-[var(--radius-control)] px-4 py-2 text-center text-xs font-semibold transition-colors duration-[var(--duration-quick)] sm:flex-none",
                  etapa4View === "avancado"
                    ? "border border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                    : "text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]",
                )}
              >
                <FolderCog
                  className={cn(
                    "h-4 w-4 shrink-0",
                    etapa4View === "avancado"
                      ? "text-[var(--amber-400)]"
                      : "text-[var(--ink-muted)]",
                  )}
                  aria-hidden="true"
                />
                Conferência avançada (técnica)
              </button>
            </div>

            {etapa4View === "documentos" ? (
              <div id="panel-etapa4-documentos" role="tabpanel" aria-labelledby="tab-etapa4-documentos">
                <UtilityDocumentsStep
                  key={`${project.id}-${flow.manifesto.identidade.id}-${reloadNonce}`}
                  project={project}
                  flow={flow}
                  focusSubetapa={focusSubetapa}
                  focusField={focusField}
                  coordinator={coordinator}
                  onReloadProject={reloadProjectAndFlow}
                  onNavigateEtapa={(step, field) => handleSelectEtapa(step, null, field)}
                  onFlowUpdated={(nextFlow) => {
                    setFlow(nextFlow);
                    if (nextFlow.etapa_atual !== activeEtapa) {
                      setActiveEtapa(nextFlow.etapa_atual);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }
                  }}
                  onProjectUpdated={() => {
                    refreshSavedProject();
                  }}
                />
              </div>
            ) : (
              <div id="panel-etapa4-avancado" role="tabpanel" aria-labelledby="tab-etapa4-avancado">
                <HomologationDossierTab
                  key={`${project.id}-${project.utility_company}-${reloadNonce}`}
                  project={project}
                  onNavigateEtapa={(step, subetapa, field) =>
                    handleSelectEtapa(step, subetapa ?? null, field ?? null)
                  }
                  onConfigUpdated={() => {
                    void refreshFlow(project.id);
                    refreshSavedProject();
                  }}
                />
              </div>
            )}
          </div>
        )}

        {/* ==================== ETAPA 5: DIAGRAMAS ==================== */}
        {activeEtapa === "diagramas" && (
          <DiagramStepLayout
            previewSlot={
              <UnifilarCadTab
                key={`${project.id}-${project.utility_company}-${reloadNonce}`}
                project={project}
                guidedMode
                coordinator={coordinator}
                onReloadProject={reloadProjectAndFlow}
                onArtifactGenerated={() => {
                  void refreshFlow(project.id);
                }}
              />
            }
            normCardSlot={<DiagramNormCards manifesto={flow.manifesto} />}
            footerSlot={
              <div className="surface-sheet flex flex-wrap items-center justify-between gap-3 p-4">
                <Button
                  type="button"
                  variant="outline"
                  className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
                  onClick={() => handleSelectEtapa("documentos_concessionaria")}
                >
                  <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
                  Voltar (Documentos da concessionária)
                </Button>
                <Button
                  id="btn-step5-continue"
                  type="button"
                  variant="navy"
                  className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
                  loading={advancingStep}
                  onClick={() => handleContinueFromStep("diagramas")}
                >
                  Continuar para Revisão final
                  <ArrowRight className="h-4 w-4 shrink-0 text-[var(--amber-500)]" aria-hidden="true" />
                </Button>
              </div>
            }
          />
        )}

        {/* ==================== ETAPA 6: REVISÃO FINAL ==================== */}
        {activeEtapa === "revisao_final" && (
          <FinalReviewStep
            projectId={project.id}
            flow={flow}
            coordinator={coordinator}
            onReloadProject={reloadProjectAndFlow}
            onJumpToIssue={handleSelectEtapa}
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
            coordinator={coordinator}
            onReloadProject={reloadProjectAndFlow}
            onProjectUpdated={(updated) => {
              setProject(updated);
              void refreshFlow(updated.id);
            }}
            onNavigateEtapa={handleSelectEtapa}
            onExportCompleted={async () => {
              await refreshFlow(project.id);
            }}
          />
        )}

        {/* ==================== TRILHA PARALELA OPCIONAL: PROPOSTA ==================== */}
        {activeEtapa === "proposta" && (
          <div className="space-y-4">
            <StatusAlert
              severity="info"
              severityLabel="Opcional"
              title="Trilha comercial paralela"
              description="A Proposta Comercial não bloqueia o fluxo de homologação."
              action={
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => handleSelectEtapa(journey(flow).next?.id ?? "visao_geral")}
                  className="min-h-11 text-xs"
                >
                  Voltar ao fluxo de homologação
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              }
            />
            <CommercialProposalTab
              onSaved={refreshSavedProject}
              onProjectUpdated={(updated) => {
                setProject(updated);
                void refreshFlow(updated.id);
              }}
              key={`${project.id}-${project.utility_company}-${reloadNonce}`}
              project={project}
              coordinator={coordinator}
              onReloadProject={reloadProjectAndFlow}
            />
          </div>
        )}
        </div>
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
      <ProjectConflictDialog
        handler={coordinator.activeConflict}
        onDuplicateProject={handleDuplicateFromConflict}
      />
      <ExtractionEntitlementDialog projectCode={project.code} />
    </>
  );
}

export default function ProjectDetailPage() {
  return (
    <Suspense
      fallback={
        <div
          role="status"
          className="flex items-center justify-center gap-2 py-20 text-sm text-[var(--ink-muted)]"
        >
          <Loader2 className="h-5 w-5 animate-spin text-[var(--amber-600)]" aria-hidden="true" />
          Carregando fluxo guiado do projeto…
        </div>
      }
    >
      <ProjectDetailContent />
    </Suspense>
  );
}
