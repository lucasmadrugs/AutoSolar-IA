"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Download, FilePenLine } from "lucide-react";

import { DocumentMissingFieldsBar } from "@/components/documents/DocumentMissingFieldsBar";
import { InlineDocumentField } from "@/components/documents/InlineDocumentField";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogBody,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  useSectionAutosave,
  type ProjectAutosaveCoordinator,
} from "@/hooks/useProjectAutosave";
import { updateProject } from "@/lib/api";
import { formatDocumentDisplayName } from "@/lib/documentDisplayNames";
import {
  buildProjectSingleSourceDiff,
  createHomologationDraft,
  evaluateHomologationMissingFields,
  formatExportBlockMessage,
  type HomologationEditorDraft,
  type MappedSlotId,
} from "@/lib/documentEditorRules";
import { formatNumberBR, validateCpfCnpjInline } from "@/lib/formatters";
import { normLabel } from "@/lib/journey";
import type { AutosavePhase } from "@/lib/projectAutosave";
import type {
  GuidedFlowResponse,
  HomologationDocumentKey,
  HomologationDossier,
  Project,
  ProjectUpdateInput,
} from "@/lib/types";
import { consumerClasses, tariffGroups, withSavedValue } from "@/lib/utilityFields";
import s from "./abntDocumentPaperStyles";

export type AbntPreviewDocId = "cover" | "memorial" | "access_form" | "procuracao";

interface AbntDocumentPreviewModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  initialDoc?: AbntPreviewDocId;
  project: Project;
  flow: GuidedFlowResponse;
  dossier: HomologationDossier;
  onDownloadDoc?: (docKey: HomologationDocumentKey) => void;
  exporting?: string | null;
  coordinator?: ProjectAutosaveCoordinator | null;
  onProjectUpdated?: (updated: Project) => void;
  onDossierUpdated?: (next: HomologationDossier) => void;
  onReloadProject?: () => Promise<void>;
}

function docDownloadKey(tab: AbntPreviewDocId): HomologationDocumentKey | null {
  if (tab === "memorial") return "memorial";
  if (tab === "access_form") return "access_form";
  if (tab === "procuracao") return "procuracao";
  return null;
}

export function AbntDocumentPreviewModal({
  open,
  onOpenChange,
  initialDoc = "cover",
  project,
  flow,
  dossier,
  onDownloadDoc,
  exporting = null,
  coordinator = null,
  onProjectUpdated,
  onDossierUpdated,
  onReloadProject,
}: AbntDocumentPreviewModalProps) {
  const tabs = useMemo(() => {
    const list: Array<{ id: AbntPreviewDocId; label: string }> = [
      { id: "cover", label: "Capa e índice" },
      { id: "memorial", label: "Memorial descritivo" },
      { id: "access_form", label: "Formulário de acesso" },
    ];
    if (!flow.applicant_is_holder) {
      list.push({ id: "procuracao", label: "Procuração particular" });
    }
    return list;
  }, [flow.applicant_is_holder]);

  const resolvedInitial = tabs.some((t) => t.id === initialDoc) ? initialDoc : "cover";
  const [activeDoc, setActiveDoc] = useState<AbntPreviewDocId>(resolvedInitial);
  const [prevOpen, setPrevOpen] = useState(open);
  const [prevInitial, setPrevInitial] = useState(initialDoc);
  const [prevProjectKey, setPrevProjectKey] = useState(`${project.id}:${project.versao ?? 1}`);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const initialDraft = useMemo(
    () => createHomologationDraft(project, dossier),
    [project, dossier],
  );
  const [draft, setDraft] = useState<HomologationEditorDraft>(initialDraft);
  const draftRef = useRef<HomologationEditorDraft>(initialDraft);
  const baselineRef = useRef<HomologationEditorDraft>(initialDraft);
  const [isDirty, setIsDirty] = useState(false);
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [showValidation, setShowValidation] = useState(false);
  const [exportBlockError, setExportBlockError] = useState<string | null>(null);
  const [liveAnnouncement, setLiveAnnouncement] = useState("");

  // Fallback local de autosave quando o modal é aberto sem coordinator (ex.: harness isolado)
  const [localPhase, setLocalPhase] = useState<AutosavePhase>("idle");
  const [localLastSavedAt, setLocalLastSavedAt] = useState<Date | null>(
    project.updated_at ? new Date(project.updated_at) : null,
  );
  const [localErrorMessage, setLocalErrorMessage] = useState<string | null>(null);
  const [localVersao, setLocalVersao] = useState<number>(project.versao ?? 1);
  const localTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const localPendingRef = useRef<ProjectUpdateInput | null>(null);

  if (open !== prevOpen || initialDoc !== prevInitial) {
    setPrevOpen(open);
    setPrevInitial(initialDoc);
    if (open) {
      setActiveDoc(resolvedInitial);
      setShowValidation(false);
      setExportBlockError(null);
      const fresh = createHomologationDraft(project, dossier);
      setDraft(fresh);
      setIsDirty(false);
      setTouched({});
    }
  }

  const nextProjectKey = `${project.id}:${project.versao ?? 1}`;
  if (nextProjectKey !== prevProjectKey) {
    setPrevProjectKey(nextProjectKey);
    const nextDraft = createHomologationDraft(project, dossier);
    if (!isDirty) {
      setDraft(nextDraft);
      setLocalVersao(project.versao ?? 1);
    }
  }

  useEffect(() => {
    draftRef.current = draft;
  }, [draft]);

  useEffect(() => {
    if (open) {
      const fresh = createHomologationDraft(project, dossier);
      baselineRef.current = fresh;
      draftRef.current = fresh;
    }
    // Sincroniza baseline ao abrir ou trocar projeto
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, project.id]);

  useEffect(() => {
    const pendingDiff = buildProjectSingleSourceDiff(draftRef.current, baselineRef.current);
    if (Object.keys(pendingDiff).length === 0) {
      baselineRef.current = createHomologationDraft(project, dossier);
    }
  }, [project, dossier]);

  useEffect(() => {
    return () => {
      if (localTimerRef.current) clearTimeout(localTimerRef.current);
    };
  }, []);

  const applySavedProject = useCallback(
    (saved: Project) => {
      const savedHom = (saved.homologation_config || {}) as Record<string, unknown>;
      const nextBaseline: HomologationEditorDraft = {
        client_name: saved.client_name ?? draftRef.current.client_name,
        client_document: saved.client_document ?? draftRef.current.client_document,
        uc_number: String(savedHom.uc_number ?? draftRef.current.uc_number),
        consumer_class: String(savedHom.consumer_class ?? draftRef.current.consumer_class),
        subgroup: String(savedHom.subgroup ?? draftRef.current.subgroup),
        installation_address: saved.installation_address ?? draftRef.current.installation_address,
      };
      baselineRef.current = nextBaseline;
      setIsDirty(false);
      setLocalVersao(saved.versao ?? localVersao);
      onProjectUpdated?.(saved);
      onDossierUpdated?.({
        ...dossier,
        uc_number: nextBaseline.uc_number,
        consumer_class: nextBaseline.consumer_class,
        subgroup: nextBaseline.subgroup,
      });
    },
    [dossier, localVersao, onDossierUpdated, onProjectUpdated],
  );

  const editorAutosave = useSectionAutosave<Record<string, unknown>>({
    coordinator,
    sectionId: "editor_documento",
    debounceMs: 700,
    draftEtapa: "dossie",
    saveFn: async (diff, opts) => {
      const saved = await updateProject(project.id, diff as ProjectUpdateInput, {
        ...opts,
        draftMode: true,
        draftEtapa: "dossie",
      });
      applySavedProject(saved);
      return saved.versao;
    },
    onReloadSection: async () => {
      if (onReloadProject) await onReloadProject();
    },
    onApplyToDuplicate: async (dupId, snapshot) => {
      await updateProject(dupId, snapshot as ProjectUpdateInput, {
        versaoBase: 1,
        draftMode: true,
        draftEtapa: "dossie",
      });
    },
  });

  const flushLocalSave = useCallback(async (): Promise<boolean> => {
    if (localTimerRef.current) {
      clearTimeout(localTimerRef.current);
      localTimerRef.current = null;
    }
    const diff =
      localPendingRef.current ??
      buildProjectSingleSourceDiff(draftRef.current, baselineRef.current);
    localPendingRef.current = null;
    if (Object.keys(diff).length === 0) return true;

    setLocalPhase("saving");
    setLocalErrorMessage(null);
    try {
      const saved = await updateProject(project.id, diff, {
        versaoBase: localVersao,
        draftMode: true,
        draftEtapa: "dossie",
      });
      applySavedProject(saved);
      setLocalPhase("saved");
      setLocalLastSavedAt(new Date());
      return true;
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Erro ao salvar alterações.";
      setLocalPhase("error");
      setLocalErrorMessage(msg);
      return false;
    }
  }, [applySavedProject, localVersao, project.id]);

  const scheduleSingleSourceSave = useCallback(
    (nextDraft: HomologationEditorDraft) => {
      const diff = buildProjectSingleSourceDiff(nextDraft, baselineRef.current);
      if (Object.keys(diff).length === 0) {
        if (coordinator) {
          editorAutosave.cancelPending();
        } else if (localTimerRef.current) {
          clearTimeout(localTimerRef.current);
          localTimerRef.current = null;
          localPendingRef.current = null;
        }
        return;
      }

      if (coordinator) {
        editorAutosave.scheduleSave(diff as Record<string, unknown>);
        return;
      }

      localPendingRef.current = diff;
      setLocalPhase("dirty");
      if (localTimerRef.current) clearTimeout(localTimerRef.current);
      localTimerRef.current = setTimeout(() => {
        void flushLocalSave();
      }, 700);
    },
    [coordinator, editorAutosave, flushLocalSave],
  );

  const flushAutosave = useCallback(async (): Promise<boolean> => {
    if (coordinator) {
      const diff = buildProjectSingleSourceDiff(draftRef.current, baselineRef.current);
      if (Object.keys(diff).length > 0) {
        editorAutosave.scheduleSave(diff as Record<string, unknown>);
      }
      return editorAutosave.flush();
    }
    return flushLocalSave();
  }, [coordinator, editorAutosave, flushLocalSave]);

  function handleFieldChange(field: MappedSlotId, value: string) {
    const nextDraft = { ...draftRef.current, [field]: value };
    draftRef.current = nextDraft;
    setDraft(nextDraft);
    const diff = buildProjectSingleSourceDiff(nextDraft, baselineRef.current);
    setIsDirty(Object.keys(diff).length > 0);
    scheduleSingleSourceSave(nextDraft);
    if (exportBlockError) {
      const remaining = evaluateHomologationMissingFields(activeDoc, nextDraft);
      setExportBlockError(remaining.length > 0 ? formatExportBlockMessage(remaining) : null);
    }
  }

  function handleFieldBlur(field: MappedSlotId) {
    setTouched((prev) => ({ ...prev, [field]: true }));
    const err = getFieldError(field);
    if (err) {
      setLiveAnnouncement(`${labelForSlot(field)}: ${err}`);
    }
    void flushAutosave();
  }

  const officialDocs = flow.manifesto.documentos.filter(
    (d) => d.status_template === "oficial_preenchido",
  );
  const nonOfficialDocs = flow.manifesto.documentos.filter(
    (d) => d.status_template !== "oficial_preenchido",
  );
  const nonApplicableSubs = flow.subetapas_avaliadas.filter((sub) => !sub.aplicavel);
  const accessFormIsOfficial = Boolean(
    dossier.official_forms ||
      officialDocs.some((d) => d.adapter_gerador === "access_form"),
  );
  const memorialIsOfficial = Boolean(
    dossier.official_forms ||
      officialDocs.some((d) => d.adapter_gerador === "memorial"),
  );
  const isCurrentTabOfficial =
    (activeDoc === "access_form" && accessFormIsOfficial) ||
    (activeDoc === "memorial" && memorialIsOfficial);

  const normSummary =
    flow.manifesto.identidade.normas.map(normLabel).join(" · ") || dossier.norm_code;
  const calc = dossier.calculations;
  const isWatermarked = Boolean(dossier.preview_watermark_applied);
  const readinessLabel =
    flow.honest_status?.rotulo ??
    dossier.honest_status?.rotulo ??
    (dossier.apto_para_protocolo
      ? "Apto para conferência final e protocolo (após assinaturas exigidas)"
      : "Pacote de estudo / conferência — revisar pendências antes do protocolo");
  const currentDownloadKey = docDownloadKey(activeDoc);
  const downloadLabel =
    activeDoc === "access_form" && accessFormIsOfficial
      ? "Baixar formulário oficial"
      : activeDoc === "memorial" && memorialIsOfficial
        ? "Baixar documento oficial"
        : "Baixar PDF";

  const missingFields = useMemo(
    () => evaluateHomologationMissingFields(activeDoc, draft),
    [activeDoc, draft],
  );
  const missingById = useMemo(
    () => new Map(missingFields.map((item) => [item.id, item])),
    [missingFields],
  );
  const equipmentWarnings = flow.revisao_final.avisos_equipamentos ?? [];

  function labelForSlot(field: MappedSlotId): string {
    const labels: Record<MappedSlotId, string> = {
      client_name: "Titular / Acessante",
      client_document: "CPF / CNPJ",
      uc_number: "Unidade consumidora (UC)",
      consumer_class: "Classe de consumo",
      subgroup: "Subgrupo tarifário",
      installation_address: "Endereço da instalação",
    };
    return labels[field];
  }

  function getFieldError(field: MappedSlotId): string | null {
    if (field === "client_document" && draft.client_document.trim()) {
      const fmtError = validateCpfCnpjInline(draft.client_document.trim());
      if (fmtError && (touched[field] || showValidation)) {
        return fmtError;
      }
    }
    const missingItem = missingById.get(field);
    if (missingItem && (touched[field] || showValidation)) {
      return missingItem.reason;
    }
    return null;
  }

  function focusEditorField(inputId: string) {
    if (!inputId) return;
    const slot = inputId.replace("doc-field-", "") as MappedSlotId;
    if (activeDoc === "cover") {
      setActiveDoc("memorial");
      setTimeout(() => {
        const el = document.getElementById(inputId);
        el?.scrollIntoView({ block: "center", behavior: "smooth" });
        el?.focus();
      }, 40);
      setLiveAnnouncement(`Navegando para ${labelForSlot(slot)} no memorial descritivo.`);
      return;
    }
    const target = document.getElementById(inputId);
    if (target) {
      target.scrollIntoView({ block: "center", behavior: "smooth" });
      target.focus();
      const missingItem = missingById.get(slot);
      setLiveAnnouncement(
        missingItem
          ? `${missingItem.label}. ${missingItem.reason}`
          : `Campo ${labelForSlot(slot)} focado.`,
      );
    } else if (activeDoc === "procuracao" && slot === "consumer_class") {
      setActiveDoc("memorial");
      setTimeout(() => {
        document.getElementById(inputId)?.focus();
      }, 40);
    }
  }

  async function handleDownloadClick() {
    if (!currentDownloadKey || !onDownloadDoc) return;
    const latestMissing = evaluateHomologationMissingFields(activeDoc, draftRef.current);
    if (latestMissing.length > 0) {
      setShowValidation(true);
      const message = formatExportBlockMessage(latestMissing);
      setExportBlockError(message);
      setLiveAnnouncement(message);
      const firstNavigable = latestMissing.find((item) => Boolean(item.inputId));
      if (firstNavigable) {
        document.getElementById(firstNavigable.inputId)?.focus();
      }
      return;
    }

    setExportBlockError(null);
    await flushAutosave();
    onDownloadDoc(currentDownloadKey);
  }

  function handleTabKeyDown(event: React.KeyboardEvent<HTMLButtonElement>, index: number) {
    let nextIndex: number | null = null;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
    else if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = tabs.length - 1;
    if (nextIndex === null) return;
    event.preventDefault();
    const nextTab = tabs[nextIndex];
    setActiveDoc(nextTab.id);
    setExportBlockError(null);
    tabRefs.current[nextIndex]?.focus();
  }

  const activeTabLabel = tabs.find((t) => t.id === activeDoc)?.label ?? "Documento";
  const autosaveSnapshot = coordinator
    ? {
        phase: coordinator.phase,
        lastSavedAt: coordinator.lastSavedAt,
        errorMessage: coordinator.errorMessage,
        versao: coordinator.versao,
        onRetry: coordinator.retryNow,
      }
    : {
        phase: localPhase,
        lastSavedAt: localLastSavedAt,
        errorMessage: localErrorMessage,
        versao: localVersao,
        onRetry: () => void flushLocalSave(),
      };

  const classOptions = withSavedValue(consumerClasses, draft.consumer_class);
  const subgroupOptions = withSavedValue(tariffGroups, draft.subgroup);

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) {
      void flushAutosave();
    }
    onOpenChange(nextOpen);
  };

  return (
    <Dialog
      open={open}
      onOpenChange={handleOpenChange}
      labelledBy="abnt-preview-dialog-title"
      className="w-[min(960px,96vw)] overflow-hidden"
    >
      <DialogHeader onClose={() => handleOpenChange(false)}>
        <DialogTitle id="abnt-preview-dialog-title" className="flex items-center gap-2">
          <FilePenLine className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" aria-hidden="true" />
          Editor de documentos — padrão visual inspirado na ABNT
        </DialogTitle>
        <DialogDescription className="text-xs">
          Prévia resumida editável em papel A4 claro (margens 30/20/20/30 mm, paginação e tabelas
          sóbrias no PDF) para documentos gerados pela AutoSolar IA — projeto{" "}
          <span className="font-mono">{project.code}</span>. As alterações salvam direto na fonte
          única do projeto; sem logotipo, assinatura ou dados inventados.
        </DialogDescription>
      </DialogHeader>

      <div className="shrink-0 border-b border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 sm:px-6">
        <div
          role="tablist"
          aria-label="Documentos do projeto"
          className="flex flex-wrap gap-1.5"
        >
          {tabs.map((tab, index) => {
            const selected = activeDoc === tab.id;
            return (
              <button
                key={tab.id}
                ref={(el) => {
                  tabRefs.current[index] = el;
                }}
                id={`abnt-tab-${tab.id}`}
                type="button"
                role="tab"
                aria-selected={selected}
                aria-controls={`abnt-panel-${tab.id}`}
                tabIndex={selected ? 0 : -1}
                onClick={() => {
                  setActiveDoc(tab.id);
                  setExportBlockError(null);
                }}
                onKeyDown={(e) => handleTabKeyDown(e, index)}
                className={
                  selected
                    ? "app-focus min-h-11 rounded border border-[var(--ink)] bg-[var(--ink)] px-3 text-xs font-bold text-[var(--surface)] sm:min-h-9"
                    : "app-focus min-h-11 rounded border border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--line)] sm:min-h-9"
                }
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      <DocumentMissingFieldsBar
        missing={missingFields}
        exportBlockError={exportBlockError}
        autosave={autosaveSnapshot}
        autosaveStatusId="doc-modal-autosave-status"
        onFocusField={focusEditorField}
        liveAnnouncement={liveAnnouncement}
        officialLocked={isCurrentTabOfficial}
        officialNotice={
          officialDocs.length === 1
            ? `${officialDocs[0].nome_oficial} preserva o layout original da concessionária e não é reformatado pela AutoSolar.`
            : officialDocs.length > 1
              ? `${officialDocs.map((d) => d.nome_oficial).join("; ")} preservam o layout original da concessionária e não são reformatados pela AutoSolar.`
              : undefined
        }
      />

      <DialogBody tabIndex={0} ariaLabel="Conteúdo da prévia documental" className="p-0">
        <div
          id={`abnt-panel-${activeDoc}`}
          role="tabpanel"
          aria-labelledby={`abnt-tab-${activeDoc}`}
          className={s.desk}
        >
          <article
            data-document-paper="true"
            data-abnt-doc={activeDoc}
            data-official-locked={isCurrentTabOfficial ? "true" : "false"}
            data-free-edit="false"
            aria-label={`Prévia resumida A4: ${activeTabLabel}`}
            className={`document-paper ${s.sheet}`}
          >
            {activeDoc !== "cover" && (
              <header className={s.runningHeader}>
                <span>
                  {activeTabLabel} · {project.code}
                </span>
                <span className={s.runningPage}>Prévia resumida</span>
              </header>
            )}

            {isWatermarked && (
              <div className={s.watermark} role="status">
                Prévia com marca d&apos;água — detalhamento técnico completo liberado após vincular o direito do projeto
              </div>
            )}

            {activeDoc === "cover" && (
              <>
                <header className={s.docHeader}>
                  <div className={s.docHeaderMain}>
                    <p className={s.kicker}>
                      Dossiê de homologação · Lei 14.300 / REN 1.000 (1.059)
                    </p>
                    <h3 className={s.title}>
                      Solicitação de Acesso — Microgeração Fotovoltaica
                    </h3>
                    <p className={s.subtitle}>
                      {draft.client_name || "Titular pendente"} · UC{" "}
                      {draft.uc_number || "Pendente"} ·{" "}
                      {formatNumberBR(project.system_power_kwp, 2)} kWp (CC) /{" "}
                      {formatNumberBR(project.inverter_power_kw, 2)} kW (CA)
                    </p>
                  </div>
                  <div className={s.headerAside}>
                    <div className={s.mono}>
                      <strong>{project.code}</strong>
                    </div>
                    <div>
                      {dossier.utility_display_name} ({dossier.norm_code})
                    </div>
                  </div>
                </header>

                <div className={s.notice}>
                  <p>
                    <strong>Estado do pacote:</strong> {readinessLabel}
                  </p>
                  <p>
                    <strong>Norma e escopo:</strong> {normSummary} · Ligações{" "}
                    {flow.manifesto.escopo.ligacoes_suportadas.join(", ")} · até{" "}
                    {flow.manifesto.escopo.potencia_max_kw} kW.
                  </p>
                  {nonOfficialDocs.length > 0 && (
                    <p>
                      <strong>Sem modelo oficial gerado pela plataforma:</strong>{" "}
                      {nonOfficialDocs.map((d) => d.nome_oficial).join("; ")}.
                    </p>
                  )}
                  {nonApplicableSubs.length > 0 && (
                    <p>
                      <strong>Não aplicáveis:</strong>{" "}
                      {nonApplicableSubs
                        .map((sub) => `${sub.titulo} (${sub.motivo_nao_aplicavel || "não aplicável"})`)
                        .join("; ")}
                      .
                    </p>
                  )}
                </div>

                <h4 className={s.sectionHeading}>1 Índice do dossiê técnico</h4>
                {isWatermarked && dossier.package_files.length === 0 ? (
                  <p className={s.notice}>
                    A relação completa de arquivos do pacote é exibida quando o direito de extração
                    está vinculado ao projeto.
                  </p>
                ) : (
                  <div
                    tabIndex={0}
                    role="region"
                    aria-label="Índice do dossiê técnico"
                    className={s.tableRegion}
                  >
                    <table className={s.table}>
                      <caption>Composição prevista do pacote consolidado</caption>
                      <thead>
                        <tr>
                          <th scope="col" className={s.centerCell}>Item</th>
                          <th scope="col">Documento</th>
                          <th scope="col" className={s.centerCell}>Formato</th>
                          <th scope="col" className={s.numCell}>Situação</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dossier.package_files.map((item, idx) => (
                          <tr key={item.filename}>
                            <td className={`${s.mono} ${s.centerCell}`}>
                              {String(idx + 1).padStart(2, "0")}
                            </td>
                            <td>{formatDocumentDisplayName(item.filename, item.title)}</td>
                            <td className={`${s.mono} ${s.centerCell}`}>{item.file_type}</td>
                            <td className={s.numCell}>
                              {item.status === "ready" ? "Pronto" : "Conferir"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                <footer className={s.runningFooter}>
                  <span>Dossiê consolidado via AutoSolar IA</span>
                  <span>
                    Conformidade: {dossier.checklist_passed}/{dossier.checklist_total} itens
                  </span>
                </footer>
              </>
            )}

            {activeDoc === "memorial" && (
              <>
                <header className={s.docHeader}>
                  <div className={s.docHeaderMain}>
                    <p className={s.kicker}>
                      Solicitação de acesso · Microgeração distribuída on-grid
                    </p>
                    <h3 className={s.title}>Memorial Descritivo Técnico e de Cálculo</h3>
                    <p className={s.subtitle}>
                      {formatNumberBR(project.system_power_kwp, 2)} kWp (CC) /{" "}
                      {formatNumberBR(project.inverter_power_kw, 2)} kW (CA) ·{" "}
                      {dossier.utility_display_name} ({dossier.norm_code})
                    </p>
                  </div>
                  <div className={s.headerAside}>
                    <div className={s.mono}>{project.code}</div>
                  </div>
                </header>

                {memorialIsOfficial ? (
                  <div className={s.notice}>
                    <p>
                      <strong>Modelo oficial da concessionária (layout intocável):</strong> sem
                      edição livre. A AutoSolar não reformata o layout oficial; preencha apenas as
                      caixas mapeadas da fonte única abaixo.
                    </p>
                  </div>
                ) : (
                  <div className={s.notice}>
                    <p>
                      <strong>Prévia resumida (seções 1–4):</strong> o PDF completo do memorial
                      reúne as 11 seções técnicas, gráfico mensal de geração, anexo fotográfico,
                      placa de advertência e responsabilidade técnica. Edite os campos da fonte
                      única diretamente abaixo.
                    </p>
                  </div>
                )}

                {equipmentWarnings.length > 0 && (
                  <div
                    id="doc-editor-equipment-warnings"
                    role="status"
                    className="mb-3 border border-[#92400e]! border-l-[3px] bg-[#fffbeb]! px-3 py-2 text-[11.5px] leading-snug text-[#78350f]!"
                  >
                    <strong className="text-[#111111]!">Aviso sem bloqueio de exportação:</strong>{" "}
                    {equipmentWarnings.join(" ")}
                  </div>
                )}

                <h4 className={s.sectionHeading}>
                  1 Identificação da unidade consumidora e padrão de entrada
                </h4>
                <div
                  tabIndex={0}
                  role="region"
                  aria-label="Identificação da unidade consumidora"
                  className={s.tableRegion}
                >
                  <table className={s.table}>
                    <caption>Dados cadastrais editáveis da fonte única do projeto</caption>
                    <tbody>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-client_name">
                            Titular / Acessante <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-client_name"
                            name="client_name"
                            label="Titular / Acessante"
                            hideVisibleLabel
                            required
                            mappedSlot="client_name"
                            value={draft.client_name}
                            missing={missingById.has("client_name")}
                            error={getFieldError("client_name")}
                            placeholder="Nome completo ou razão social"
                            onChange={(val) => handleFieldChange("client_name", val)}
                            onBlur={() => handleFieldBlur("client_name")}
                            onEnterFlush={() => void flushAutosave()}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-client_document">
                            CPF / CNPJ <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-client_document"
                            name="client_document"
                            label="CPF / CNPJ"
                            hideVisibleLabel
                            required
                            mono
                            inputMode="numeric"
                            mappedSlot="client_document"
                            value={draft.client_document}
                            missing={missingById.has("client_document")}
                            error={getFieldError("client_document")}
                            placeholder="000.000.000-00 ou CNPJ"
                            onChange={(val) => handleFieldChange("client_document", val)}
                            onBlur={() => handleFieldBlur("client_document")}
                            onEnterFlush={() => void flushAutosave()}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-uc_number">
                            Unidade consumidora (UC) <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-uc_number"
                            name="uc_number"
                            label="Unidade consumidora (UC)"
                            hideVisibleLabel
                            required
                            mono
                            mappedSlot="uc_number"
                            value={draft.uc_number}
                            missing={missingById.has("uc_number")}
                            error={getFieldError("uc_number")}
                            placeholder="Informe o número da UC"
                            onChange={(val) => handleFieldChange("uc_number", val)}
                            onBlur={() => handleFieldBlur("uc_number")}
                            onEnterFlush={() => void flushAutosave()}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-consumer_class">
                            Classe de consumo <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-consumer_class"
                            name="consumer_class"
                            label="Classe de consumo"
                            hideVisibleLabel
                            required
                            mappedSlot="consumer_class"
                            value={draft.consumer_class}
                            options={classOptions}
                            missing={missingById.has("consumer_class")}
                            error={getFieldError("consumer_class")}
                            placeholder="Selecione a classe…"
                            onChange={(val) => handleFieldChange("consumer_class", val)}
                            onBlur={() => handleFieldBlur("consumer_class")}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-subgroup">Subgrupo tarifário</label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-subgroup"
                            name="subgroup"
                            label="Subgrupo tarifário"
                            hideVisibleLabel
                            mappedSlot="subgroup"
                            value={draft.subgroup}
                            options={subgroupOptions}
                            placeholder="Selecione o subgrupo…"
                            onChange={(val) => handleFieldChange("subgroup", val)}
                            onBlur={() => handleFieldBlur("subgroup")}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-installation_address">
                            Endereço da instalação <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-installation_address"
                            name="installation_address"
                            label="Endereço da instalação"
                            hideVisibleLabel
                            required
                            mappedSlot="installation_address"
                            value={draft.installation_address}
                            missing={missingById.has("installation_address")}
                            error={getFieldError("installation_address")}
                            placeholder="Logradouro, número, bairro, cidade/UF"
                            onChange={(val) => handleFieldChange("installation_address", val)}
                            onBlur={() => handleFieldBlur("installation_address")}
                            onEnterFlush={() => void flushAutosave()}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Coordenadas (SIRGAS 2000)</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          Lat {dossier.latitude || "Pendente"} | Long{" "}
                          {dossier.longitude || "Pendente"}
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Ligação / Tensão / Disjuntor</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {project.connection_type} · {calc.voltage_label} ·{" "}
                          {calc.entrance_breaker_a > 0
                            ? `${calc.entrance_breaker_a} A (${formatNumberBR(calc.available_power_kw, 2)} kW)`
                            : "Disjuntor não declarado"}
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Potência de geração (inversor)</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {formatNumberBR(calc.inverter_power_kw, 2)} kW{" "}
                          <span className={calc.power_within_limit ? s.stampOk : s.stampAlert}>
                            {calc.power_within_limit ? "CONFORME" : "AUMENTO CARGA"}
                          </span>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                <h4 className={s.sectionHeading}>
                  2 Memória de cálculo e proteções (NBR 16690 / NBR 5410)
                </h4>
                <div className={s.formula}>{calc.dc_formula_text}</div>
                <div className={s.formula}>{calc.ac_formula_text}</div>
                <div
                  tabIndex={0}
                  role="region"
                  aria-label="Resumo de proteções elétricas"
                  className={s.tableRegion}
                >
                  <table className={s.table}>
                    <caption>Especificações de proteção e aterramento</caption>
                    <tbody>
                      <tr>
                        <th scope="row">Disjuntor de proteção CA</th>
                        <td className={s.kvValue}>{calc.ac_breaker_specification}</td>
                      </tr>
                      <tr>
                        <th scope="row">Proteção contra surtos (DPS)</th>
                        <td className={s.kvValue}>{calc.dps_specification}</td>
                      </tr>
                      <tr>
                        <th scope="row">Aterramento / equipotencialização</th>
                        <td className={s.kvValue}>{calc.grounding_specification}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                <h4 className={s.sectionHeading}>3 Fundamentação normativa aplicável</h4>
                {isWatermarked && dossier.applicable_norms.length === 0 ? (
                  <p className={s.notice}>
                    Lista normativa detalhada liberada no PDF gerado após vincular o direito do projeto.
                  </p>
                ) : (
                  <ul className={s.normsList}>
                    {dossier.applicable_norms.map((norm) => (
                      <li key={norm}>{norm}</li>
                    ))}
                  </ul>
                )}

                <h4 className={s.sectionHeading}>4 Responsabilidade técnica</h4>
                <div className={s.sigGrid}>
                  <div className={s.sigCol}>
                    <div className={s.sigSpace} aria-hidden="true" />
                    <div className={s.sigLine}>
                      <strong>Responsável técnico</strong>
                      <br />
                      Espaço reservado para assinatura
                    </div>
                  </div>
                </div>
              </>
            )}

            {activeDoc === "access_form" && (
              <>
                <header className={s.docHeader}>
                  <div className={s.docHeaderMain}>
                    <p className={s.kicker}>
                      Anexo I — REN ANEEL nº 1.000/2021 (1.059/2023)
                    </p>
                    <h3 className={s.title}>Formulário de Solicitação de Acesso</h3>
                    <p className={s.subtitle}>
                      {dossier.utility_display_name} ({dossier.norm_code}) · Projeto{" "}
                      <span className={s.mono}>{project.code}</span>
                    </p>
                  </div>
                </header>

                {accessFormIsOfficial ? (
                  <div className={s.notice}>
                    <p>
                      <strong>Modelo oficial da concessionária (layout intocável):</strong> sem
                      edição livre. A AutoSolar não reformata o layout oficial; preencha apenas as
                      caixas mapeadas da fonte única abaixo.
                    </p>
                  </div>
                ) : (
                  <div className={s.notice}>
                    <p>
                      Prévia resumida do formulário genérico de estudo gerado pela AutoSolar IA em
                      padrão visual inspirado na ABNT (margens 30/20/20/30 mm, paginação e tabelas
                      sóbrias). Conferir exigências locais antes do protocolo.
                    </p>
                  </div>
                )}

                <h4 className={s.sectionHeading}>1 Dados da UC e da central geradora</h4>
                <div
                  tabIndex={0}
                  role="region"
                  aria-label="Dados da UC e central geradora"
                  className={s.tableRegion}
                >
                  <table className={s.table}>
                    <caption>
                      {accessFormIsOfficial
                        ? "Caixas mapeadas da fonte única (layout oficial travado)"
                        : "Resumo para solicitação de orçamento de conexão"}
                    </caption>
                    <tbody>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-client_name">
                            Titular / Razão social <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-client_name"
                            name="client_name"
                            label="Titular / Acessante"
                            hideVisibleLabel
                            required
                            mappedSlot="client_name"
                            value={draft.client_name}
                            missing={missingById.has("client_name")}
                            error={getFieldError("client_name")}
                            placeholder="Nome completo ou razão social"
                            onChange={(val) => handleFieldChange("client_name", val)}
                            onBlur={() => handleFieldBlur("client_name")}
                            onEnterFlush={() => void flushAutosave()}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-client_document">
                            CPF / CNPJ <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-client_document"
                            name="client_document"
                            label="CPF / CNPJ"
                            hideVisibleLabel
                            required
                            mono
                            inputMode="numeric"
                            mappedSlot="client_document"
                            value={draft.client_document}
                            missing={missingById.has("client_document")}
                            error={getFieldError("client_document")}
                            placeholder="000.000.000-00 ou CNPJ"
                            onChange={(val) => handleFieldChange("client_document", val)}
                            onBlur={() => handleFieldBlur("client_document")}
                            onEnterFlush={() => void flushAutosave()}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-uc_number">
                            Nº da UC <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-uc_number"
                            name="uc_number"
                            label="Unidade consumidora (UC)"
                            hideVisibleLabel
                            required
                            mono
                            mappedSlot="uc_number"
                            value={draft.uc_number}
                            missing={missingById.has("uc_number")}
                            error={getFieldError("uc_number")}
                            placeholder="Informe o número da UC"
                            onChange={(val) => handleFieldChange("uc_number", val)}
                            onBlur={() => handleFieldBlur("uc_number")}
                            onEnterFlush={() => void flushAutosave()}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-consumer_class">
                            Classe de consumo <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-consumer_class"
                            name="consumer_class"
                            label="Classe de consumo"
                            hideVisibleLabel
                            required
                            mappedSlot="consumer_class"
                            value={draft.consumer_class}
                            options={classOptions}
                            missing={missingById.has("consumer_class")}
                            error={getFieldError("consumer_class")}
                            placeholder="Selecione a classe…"
                            onChange={(val) => handleFieldChange("consumer_class", val)}
                            onBlur={() => handleFieldBlur("consumer_class")}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-subgroup">Subgrupo tarifário</label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-subgroup"
                            name="subgroup"
                            label="Subgrupo tarifário"
                            hideVisibleLabel
                            mappedSlot="subgroup"
                            value={draft.subgroup}
                            options={subgroupOptions}
                            placeholder="Selecione o subgrupo…"
                            onChange={(val) => handleFieldChange("subgroup", val)}
                            onBlur={() => handleFieldBlur("subgroup")}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">
                          <label htmlFor="doc-field-installation_address">
                            Endereço <span aria-hidden="true">*</span>
                          </label>
                        </th>
                        <td>
                          <InlineDocumentField
                            id="doc-field-installation_address"
                            name="installation_address"
                            label="Endereço da instalação"
                            hideVisibleLabel
                            required
                            mappedSlot="installation_address"
                            value={draft.installation_address}
                            missing={missingById.has("installation_address")}
                            error={getFieldError("installation_address")}
                            placeholder="Endereço completo da unidade"
                            onChange={(val) => handleFieldChange("installation_address", val)}
                            onBlur={() => handleFieldBlur("installation_address")}
                            onEnterFlush={() => void flushAutosave()}
                          />
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Potência módulos / inversor</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {formatNumberBR(project.system_power_kwp, 2)} kWp /{" "}
                          {formatNumberBR(project.inverter_power_kw, 2)} kW
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Modalidade SCEE</th>
                        <td className={s.kvValue}>
                          {dossier.remote_self_consumption
                            ? "Autoconsumo remoto"
                            : "Geração na própria UC"}
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                <div className={s.sigGrid}>
                  <div className={s.sigCol}>
                    <div className={s.sigSpace} aria-hidden="true" />
                    <div className={s.sigLine}>
                      <strong>Responsável técnico</strong>
                    </div>
                  </div>
                  <div className={s.sigCol}>
                    <div className={s.sigSpace} aria-hidden="true" />
                    <div className={s.sigLine}>
                      <strong>{draft.client_name || "Titular da UC"}</strong>
                      <br />
                      Titular da UC
                    </div>
                  </div>
                </div>
              </>
            )}

            {activeDoc === "procuracao" && !flow.applicant_is_holder && (
              <>
                <h3 className={s.legalTitle}>Procuração Particular</h3>
                <p className={s.legalSubtitle}>
                  Outorga de poderes para solicitação de acesso · {dossier.utility_display_name}
                </p>

                <div className={`${s.partyBlock} space-y-2.5`}>
                  <p className="m-0 font-bold">
                    OUTORGANTE (TITULAR DA UNIDADE CONSUMIDORA):
                  </p>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                    <InlineDocumentField
                      id="doc-field-client_name"
                      name="client_name"
                      label="Titular / Outorgante"
                      required
                      mappedSlot="client_name"
                      value={draft.client_name}
                      missing={missingById.has("client_name")}
                      error={getFieldError("client_name")}
                      placeholder="Nome completo ou razão social"
                      onChange={(val) => handleFieldChange("client_name", val)}
                      onBlur={() => handleFieldBlur("client_name")}
                      onEnterFlush={() => void flushAutosave()}
                    />
                    <InlineDocumentField
                      id="doc-field-client_document"
                      name="client_document"
                      label="CPF / CNPJ"
                      required
                      mono
                      inputMode="numeric"
                      mappedSlot="client_document"
                      value={draft.client_document}
                      missing={missingById.has("client_document")}
                      error={getFieldError("client_document")}
                      placeholder="000.000.000-00 ou CNPJ"
                      onChange={(val) => handleFieldChange("client_document", val)}
                      onBlur={() => handleFieldBlur("client_document")}
                      onEnterFlush={() => void flushAutosave()}
                    />
                    <InlineDocumentField
                      id="doc-field-uc_number"
                      name="uc_number"
                      label="Unidade consumidora (UC)"
                      required
                      mono
                      mappedSlot="uc_number"
                      value={draft.uc_number}
                      missing={missingById.has("uc_number")}
                      error={getFieldError("uc_number")}
                      placeholder="Número da UC"
                      onChange={(val) => handleFieldChange("uc_number", val)}
                      onBlur={() => handleFieldBlur("uc_number")}
                      onEnterFlush={() => void flushAutosave()}
                    />
                    <InlineDocumentField
                      id="doc-field-installation_address"
                      name="installation_address"
                      label="Endereço da instalação"
                      required
                      mappedSlot="installation_address"
                      value={draft.installation_address}
                      missing={missingById.has("installation_address")}
                      error={getFieldError("installation_address")}
                      placeholder="Endereço completo da unidade"
                      onChange={(val) => handleFieldChange("installation_address", val)}
                      onBlur={() => handleFieldBlur("installation_address")}
                      onEnterFlush={() => void flushAutosave()}
                    />
                  </div>
                </div>

                <div className={s.partyBlock}>
                  <strong>OUTORGADO:</strong> Identificação da empresa integradora e do responsável
                  técnico preenchida automaticamente a partir do Perfil Técnico no PDF exportado.
                </div>

                <p className={s.legalParagraph}>
                  Pelo presente instrumento particular de mandato, o(a) OUTORGANTE nomeia e constitui
                  o(a) OUTORGADO(A) como seu bastante procurador para, perante a concessionária{" "}
                  <strong>{dossier.utility_display_name}</strong>, praticar os atos necessários ao
                  protocolo, acompanhamento, cumprimento de exigências técnicas, solicitação de
                  vistoria e homologação do sistema de microgeração distribuída fotovoltaica de{" "}
                  <strong>{formatNumberBR(project.system_power_kwp, 2)} kWp</strong> (inversor{" "}
                  <strong>{formatNumberBR(project.inverter_power_kw, 2)} kW</strong>), nos termos da
                  Lei nº 14.300/2022 e da REN ANEEL nº 1.000/2021 (1.059/2023), referente ao projeto{" "}
                  <span className={s.mono}>{project.code}</span>.
                </p>

                <p className={s.legalDate}>
                  Local e data: ________________________, ______ de __________________ de ________.
                </p>

                <div className={s.sigGrid}>
                  <div className={s.sigCol}>
                    <div className={s.sigSpace} aria-hidden="true" />
                    <div className={s.sigLine}>
                      <strong>{draft.client_name || "Outorgante"}</strong>
                      <br />
                      Outorgante · CPF/CNPJ:{" "}
                      <span className={s.mono}>
                        {draft.client_document || "______________________"}
                      </span>
                    </div>
                  </div>
                </div>
              </>
            )}
          </article>
        </div>
      </DialogBody>

      <DialogFooter className="justify-between">
        <p className="text-[11.5px] text-[var(--ink-muted)]">
          Papel A4 mantido claro nos dois temas. Padrão visual inspirado na ABNT (margens
          30/20/20/30 mm, paginação e tabelas sóbrias no PDF).
        </p>
        <div className="flex flex-wrap items-center gap-2">
          {currentDownloadKey && onDownloadDoc && (
            <Button
              id="btn-abnt-preview-download"
              type="button"
              variant="outline"
              size="sm"
              loading={exporting === currentDownloadKey}
              disabled={Boolean(exporting)}
              onClick={() => void handleDownloadClick()}
              className="min-h-11 text-xs sm:min-h-9"
            >
              {exporting !== currentDownloadKey && (
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {downloadLabel}
            </Button>
          )}
          <Button
            type="button"
            variant="navy"
            size="sm"
            onClick={() => handleOpenChange(false)}
            className="min-h-11 text-xs sm:min-h-9"
          >
            Fechar
          </Button>
        </div>
      </DialogFooter>
    </Dialog>
  );
}

export const DocumentEditorModal = AbntDocumentPreviewModal;
