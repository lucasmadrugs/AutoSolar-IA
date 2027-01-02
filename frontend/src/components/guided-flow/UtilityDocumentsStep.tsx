"use client";

import React, { useEffect, useRef, useState } from "react";
import { normLabel } from "@/lib/journey";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  Download,
  ExternalLink,
  FileCheck2,
  FileText,
  Info,
  Loader2,
  Plus,
  Save,
  Trash2,
  Upload,
} from "lucide-react";

import { maskCpfOrCnpj, validateCpfCnpjInline } from "@/lib/formatters";
import { hasUnsavedDocumentChanges, neoReviewReason, validateNeoRateio } from "@/lib/neoReview";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { CpflGuidedBlocks } from "./CpflGuidedBlocks";
import { DocumentsChecklistSidebar } from "./DocumentsChecklistSidebar";
import { EnergisaGuidedFormsPanel } from "./EnergisaGuidedFormsPanel";
import { NeoElektroBlocks } from "./NeoElektroBlocks";
import { formatDocumentDisplayName } from "@/lib/documentDisplayNames";
import {
  deriveDocumentsChecklist,
  type DocumentChecklistEntry,
} from "@/lib/documentsChecklist";
import {
  useSectionAutosave,
  type ProjectAutosaveCoordinator,
} from "@/hooks/useProjectAutosave";
import {
  downloadHomologationDocument,
  downloadModuleConferencePdf,
  getProjectHomologation,
  saveProjectHomologationConfig,
  updateProjectGuidedFlow,
  uploadGuidedFlowDocument,
} from "@/lib/api";
import { isVersionConflictError } from "@/lib/projectAutosave";
import type {
  CampoResolvido,
  CreditAllocationItem,
  EtapaDestinoId,
  GuidedFlowResponse,
  GuidedUploadKind,
  HomologationConfigInput,
  HomologationDossier,
  OfficialForms,
  Project,
  SiteSurvey,
} from "@/lib/types";
import { documentFieldText } from "@/lib/utilityFields";
import { cn } from "@/lib/utils";

interface UtilityDocumentsStepProps {
  project: Project;
  flow: GuidedFlowResponse;
  focusSubetapa?: { id: string } | null;
  focusField?: string | null;
  onNavigateEtapa: (etapa: EtapaDestinoId, field?: string) => void;
  onFlowUpdated: (nextFlow: GuidedFlowResponse) => void;
  onProjectUpdated?: () => void;
  coordinator?: ProjectAutosaveCoordinator | null;
  onReloadProject?: () => Promise<void>;
}

const ORIGIN_LABELS: Record<string, string> = {
  fatura: "Fatura / UC",
  equipamento: "Equipamentos",
  calculo: "Cálculo automático",
  perfil_rt: "Responsável Técnico",
  coordenada: "SIRGAS 2000",
  manual: "Entrada manual",
  upload: "Anexo",
};

const MODULE_STATUS_BADGE: Record<string, { label: string; variant: "navy" | "amber" | "outline" | "emerald" }> = {
  referencia: { label: "Módulo de referência", variant: "navy" },
  ativo_sp: { label: "Módulo declarativo SP", variant: "emerald" },
  estacionado: { label: "Módulo em estudo", variant: "amber" },
  generico: { label: "Modo genérico ABNT", variant: "outline" },
};

function focusDocumentControl(id: string) {
  let target = document.getElementById(`field-${id}`);
  if (id === "credit_allocations" && !target) {
    target = document.getElementById("btn-add-beneficiary") ?? document.getElementById("field-remote_self_consumption");
  }
  target?.scrollIntoView({ behavior: "smooth", block: "center" });
  target?.focus();
}

function validateExtraFieldInline(campo: CampoResolvido, rawValue: unknown): string | null {
  if (rawValue === null || rawValue === undefined || String(rawValue).trim() === "") {
    return null; // Falta não gera warning inline durante o preenchimento
  }
  const strVal = String(rawValue).trim();
  if (campo.validacao_formato === "percentual_0_100") {
    const n = Number(strVal.replace(",", "."));
    if (!Number.isFinite(n) || n < 0 || n > 100) {
      return "Informe um percentual entre 0 e 100%.";
    }
  } else if (campo.validacao_formato === "inteiro_positivo") {
    const n = Number(strVal);
    if (!Number.isInteger(n) || n <= 0) {
      return "Informe um número inteiro positivo.";
    }
  } else if (campo.validacao_formato === "numero_positivo") {
    const n = Number(strVal.replace(",", "."));
    if (!Number.isFinite(n) || n <= 0) {
      return "Informe um valor numérico positivo.";
    }
  } else if (campo.validacao_formato === "cnae") {
    const digits = strVal.replace(/\D/g, "");
    if (digits.length < 4 || digits.length > 7) {
      return "Formato de CNAE inválido (ex.: 4711-3/02 ou 4 dígitos).";
    }
  } else if (campo.id === "neo_ordem_data" || (campo.id.startsWith("cpfl_") && campo.validacao_formato === "data_br")) {
    const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(strVal);
    if (!m) {
      return "Informe a data no formato DD/MM/AAAA.";
    }
    const day = Number(m[1]);
    const month = Number(m[2]);
    const year = Number(m[3]);
    const dt = new Date(year, month - 1, day);
    if (dt.getFullYear() !== year || dt.getMonth() !== month - 1 || dt.getDate() !== day) {
      return "Informe uma data de calendário válida (DD/MM/AAAA).";
    }
  }
  return null;
}

export function UtilityDocumentsStep({
  project,
  flow,
  focusSubetapa,
  focusField,
  onNavigateEtapa,
  onFlowUpdated,
  onProjectUpdated,
  coordinator = null,
  onReloadProject,
}: UtilityDocumentsStepProps) {
  const isNeoUtility = (flow.manifesto?.identidade?.id ?? "").startsWith("neoenergia");
  const isElektro = Boolean(flow.neo_review && flow.neo_portal);
  const applicableSubsteps = flow.subetapas_avaliadas.filter((s) => s.aplicavel);
  const nonApplicableSubsteps = flow.subetapas_avaliadas.filter((s) => !s.aplicavel);

  const [activeSubId, setActiveSubId] = useState<string>(
    focusSubetapa?.id || flow.subetapa_atual || applicableSubsteps[0]?.id || "",
  );
  const [moduleFields, setModuleFields] = useState<Record<string, unknown>>({
    ...(flow.module_fields || {}),
  });
  const [applicantIsHolder, setApplicantIsHolder] = useState<boolean>(flow.applicant_is_holder);
  const [creditChangeRequested, setCreditChangeRequested] = useState<boolean>(
    flow.credit_change_requested,
  );

  // Rateio / Beneficiárias (canônico em homologation_config)
  const [dossier, setDossier] = useState<HomologationDossier | null>(null);
  const [remoteSelfConsumption, setRemoteSelfConsumption] = useState<boolean>(false);
  const [creditAllocations, setCreditAllocations] = useState<CreditAllocationItem[]>([]);
  const [official, setOfficial] = useState(false);
  const [officialForms, setOfficialForms] = useState<OfficialForms | null>(null);
  const [siteSurvey, setSiteSurvey] = useState<SiteSurvey | null>(null);
  const [acSpdSide, setAcSpdSide] = useState<"rede" | "inversor" | null>(null);
  const [includeTrifilar, setIncludeTrifilar] = useState<boolean>(false);

  const [uploadingKind, setUploadingKind] = useState<string | null>(null);
  const [downloadingDoc, setDownloadingDoc] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );
  const docLoadedRef = useRef(false);
  const baselineFlowRef = useRef({
    applicant_is_holder: flow.applicant_is_holder,
    credit_change_requested: flow.credit_change_requested,
    module_fields: { ...(flow.module_fields || {}) } as Record<string, unknown>,
  });
  const baselineHomRef = useRef<{
    remote_self_consumption: boolean;
    credit_allocations: string;
    official: boolean;
    official_forms: string;
    site_survey: string;
    ac_spd_side: "rede" | "inversor" | null;
    include_trifilar: boolean;
  } | null>(null);

  const savedDraft = JSON.stringify(project.homologation_config?.official_forms_draft ?? null);
  const savedOfficialJson = JSON.stringify(project.homologation_config?.official_forms ?? null);
  useEffect(() => {
    let mounted = true;
    getProjectHomologation(project.id).then((d) => {
      if (!mounted) return;
      const draft = JSON.parse(savedDraft) as OfficialForms | null;
      const projectOfficial = JSON.parse(savedOfficialJson) as OfficialForms | null;
      const savedOfficial: OfficialForms | null = d.preview_watermark_applied
        ? projectOfficial
        : (d.official_forms ?? null);
      const saved: OfficialForms = savedOfficial ?? d.official_forms_draft ?? draft ?? {};
      const initForms = {
        ...saved,
        mobile: saved.mobile || project.client_phone || "",
        signing_city: saved.signing_city || saved.city || "",
      };
      const initAllocs = d.credit_allocations || [];
      setDossier(d);
      setRemoteSelfConsumption(d.remote_self_consumption);
      setCreditAllocations(initAllocs);
      setOfficial(Boolean(savedOfficial));
      setOfficialForms(initForms);
      setSiteSurvey(d.site_survey ?? null);
      setAcSpdSide(d.ac_spd_side ?? null);
      setIncludeTrifilar(Boolean(d.include_trifilar));
      baselineHomRef.current = {
        remote_self_consumption: d.remote_self_consumption,
        credit_allocations: JSON.stringify(initAllocs),
        official: Boolean(savedOfficial),
        official_forms: JSON.stringify(initForms),
        site_survey: JSON.stringify(d.site_survey ?? null),
        ac_spd_side: d.ac_spd_side ?? null,
        include_trifilar: Boolean(d.include_trifilar),
      };
      docLoadedRef.current = true;
    }).catch(() => {
      if (mounted) setFeedback({ type: "error", text: "Falha ao carregar os dados do projeto. Recarregue a página." });
    });
    return () => {
      mounted = false;
    };
  }, [project.id, project.utility_company, project.client_phone, savedDraft, savedOfficialJson]);

  // Um redirecionamento seleciona a subetapa sem prender a navegação manual nela.
  const [previousFocus, setPreviousFocus] = useState(focusSubetapa);
  if (previousFocus !== focusSubetapa) {
    setPreviousFocus(focusSubetapa);
    if (focusSubetapa) setActiveSubId(focusSubetapa.id);
  }
  const activeSub =
    applicableSubsteps.find((s) => s.id === activeSubId) ||
    applicableSubsteps[0] ||
    null;

  useEffect(() => {
    if (!focusField) return;
    const timer = setTimeout(() => focusDocumentControl(focusField), 100);
    return () => clearTimeout(timer);
  }, [focusField, focusSubetapa, activeSub?.id, dossier]);

  // Validação inline do rateio (paridade total para todo o Grupo Neoenergia — sem resíduo na geradora)
  const allocationSum = creditAllocations.reduce(
    (acc, item) => acc + (Number.isFinite(item.percentage) ? item.percentage : 0),
    0,
  );
  const neoRateioValidation = isNeoUtility && remoteSelfConsumption
    ? validateNeoRateio(creditAllocations, project.client_document, dossier?.uc_number)
    : null;
  const hasInvalidRowPct = creditAllocations.some(
    (item) => !Number.isFinite(item.percentage) || item.percentage < 0 || item.percentage > 100,
  );
  const allocationInlineError = neoRateioValidation
    ? (neoRateioValidation.errors[0] ?? null)
    : hasInvalidRowPct
      ? "Cada UC beneficiária deve ter percentual entre 0% e 100%."
      : allocationSum > 100.01
        ? `A soma das beneficiárias (${allocationSum.toFixed(1)}%) ultrapassa 100%. Ajuste os percentuais.`
        : null;

  // Validação inline dos campos extras preenchidos na subetapa ativa
  const fieldErrors: Record<string, string> = {};
  for (const sub of applicableSubsteps) {
    for (const campo of sub.campos) {
      if (!campo.canonico) {
        const err = validateExtraFieldInline(campo, moduleFields[campo.id]);
        if (err) fieldErrors[campo.id] = err;
      }
    }
  }
  const documentErrors = isNeoUtility && remoteSelfConsumption
    ? creditAllocations.map(row => row.document ? validateCpfCnpjInline(row.document) : "Informe o CPF ou CNPJ.")
    : [];
  const hasAnyInlineError = Boolean(allocationInlineError) || documentErrors.some(Boolean) || Object.keys(fieldErrors).length > 0;
  const unsavedChanges = isElektro
    ? hasUnsavedDocumentChanges({
        flow, dossier, moduleFields, applicantIsHolder, creditChangeRequested, remoteSelfConsumption, creditAllocations,
      })
    : false;
  const reviewReason = isElektro ? neoReviewReason({
    flow, dossier, moduleFields, applicantIsHolder, creditChangeRequested, remoteSelfConsumption,
    creditAllocations, saving, uploadingKind, hasAnyInlineError,
  }) : null;

  function buildDocDiffs() {
    const homDiff: Partial<HomologationConfigInput> = {};
    if (dossier && baselineHomRef.current) {
      const b = baselineHomRef.current;
      const isEnergisa = Boolean(dossier.form_options);
      if (remoteSelfConsumption !== b.remote_self_consumption) {
        homDiff.remote_self_consumption = remoteSelfConsumption;
      }
      const nextAllocs = remoteSelfConsumption ? creditAllocations : [];
      const sanitizedAllocs = nextAllocs.map((a) => ({
        ...a,
        percentage: Number.isFinite(a.percentage) ? a.percentage : 0,
      }));
      if (JSON.stringify(sanitizedAllocs) !== b.credit_allocations && (remoteSelfConsumption || b.remote_self_consumption)) {
        homDiff.credit_allocations = sanitizedAllocs;
      }
      if (isEnergisa) {
        const formsStr = JSON.stringify(officialForms);
        if (official !== b.official || formsStr !== b.official_forms) {
          if (official) {
            homDiff.official_forms = officialForms;
            homDiff.official_forms_draft = null;
          } else {
            homDiff.official_forms = null;
            homDiff.official_forms_draft = officialForms;
          }
        }
        if (JSON.stringify(siteSurvey) !== b.site_survey) homDiff.site_survey = siteSurvey;
        if (acSpdSide !== b.ac_spd_side) homDiff.ac_spd_side = acSpdSide;
        if (includeTrifilar !== b.include_trifilar) homDiff.include_trifilar = includeTrifilar;
      }
    }

    const bf = baselineFlowRef.current;
    const flowDiff: Record<string, unknown> = {};
    if (applicantIsHolder !== bf.applicant_is_holder) {
      flowDiff.applicant_is_holder = applicantIsHolder;
    }
    if (!isNeoUtility && creditChangeRequested !== bf.credit_change_requested) {
      flowDiff.credit_change_requested = creditChangeRequested;
    }
    const modDiff: Record<string, unknown> = {};
    const keys = new Set([...Object.keys(bf.module_fields), ...Object.keys(moduleFields)]);
    for (const k of keys) {
      if (JSON.stringify(moduleFields[k] ?? null) !== JSON.stringify(bf.module_fields[k] ?? null)) {
        modDiff[k] = moduleFields[k] ?? null;
      }
    }
    if (Object.keys(modDiff).length > 0) {
      flowDiff.module_fields = modDiff;
    }
    return { homDiff, flowDiff };
  }

  async function applyDocDiffs(
    homDiff: Partial<HomologationConfigInput>,
    flowDiff: Record<string, unknown>,
    startVersion: number,
    opts?: { mutationId?: string; draftMode?: boolean; advance?: boolean; nextSubId?: string },
  ) {
    let curVer = startVersion;
    let savedDossier: HomologationDossier | null = null;
    if (Object.keys(homDiff).length > 0) {
      savedDossier = await saveProjectHomologationConfig(project.id, homDiff, {
        versaoBase: curVer,
        mutationId: opts?.mutationId ? `${opts.mutationId}-h` : undefined,
        draftMode: opts?.draftMode ?? true,
        draftEtapa: "documentos_concessionaria",
        draftSubetapa: opts?.nextSubId ?? activeSubId,
      });
      if (savedDossier.project_versao) curVer = savedDossier.project_versao;
      setDossier(savedDossier);
      coordinator?.syncServerVersion(curVer, {
        section: "documentos_concessionaria",
        broadcast: true,
        markSaved: true,
      });
      if (baselineHomRef.current) {
        if ("remote_self_consumption" in homDiff) {
          baselineHomRef.current.remote_self_consumption = Boolean(homDiff.remote_self_consumption);
        }
        if ("credit_allocations" in homDiff) {
          baselineHomRef.current.credit_allocations = JSON.stringify(homDiff.credit_allocations ?? []);
        }
        if ("official_forms" in homDiff || "official_forms_draft" in homDiff) {
          baselineHomRef.current.official = official;
          baselineHomRef.current.official_forms = JSON.stringify(officialForms);
        }
        if ("site_survey" in homDiff) baselineHomRef.current.site_survey = JSON.stringify(siteSurvey);
        if ("ac_spd_side" in homDiff) baselineHomRef.current.ac_spd_side = acSpdSide;
        if ("include_trifilar" in homDiff) baselineHomRef.current.include_trifilar = includeTrifilar;
      }
      onProjectUpdated?.();
    }

    let updatedFlow: GuidedFlowResponse | null = null;
    const hasFlowEdit = Object.keys(flowDiff).length > 0 || Boolean(opts?.advance);
    if (hasFlowEdit) {
      updatedFlow = await updateProjectGuidedFlow(
        project.id,
        {
          etapa_atual: "documentos_concessionaria",
          subetapa_atual: opts?.nextSubId ?? activeSubId,
          ...(opts?.advance ? { avancar: true } : {}),
          ...flowDiff,
        },
        {
          versaoBase: curVer,
          mutationId: opts?.mutationId ? `${opts.mutationId}-f` : undefined,
          draftMode: opts?.draftMode ?? true,
          draftEtapa: "documentos_concessionaria",
          draftSubetapa: opts?.nextSubId ?? activeSubId,
        },
      );
      if (updatedFlow.project_versao) curVer = updatedFlow.project_versao;
      coordinator?.syncServerVersion(curVer, {
        section: "documentos_concessionaria",
        broadcast: true,
        markSaved: true,
      });
      if ("applicant_is_holder" in flowDiff) {
        baselineFlowRef.current.applicant_is_holder = Boolean(flowDiff.applicant_is_holder);
      }
      if ("credit_change_requested" in flowDiff) {
        baselineFlowRef.current.credit_change_requested = Boolean(flowDiff.credit_change_requested);
      }
      if ("module_fields" in flowDiff && flowDiff.module_fields && typeof flowDiff.module_fields === "object") {
        baselineFlowRef.current.module_fields = {
          ...baselineFlowRef.current.module_fields,
          ...(flowDiff.module_fields as Record<string, unknown>),
        };
      }
      onFlowUpdated(updatedFlow);
    }
    return { curVer, savedDossier, updatedFlow };
  }

  const docAutosave = useSectionAutosave<Record<string, unknown>>({
    coordinator,
    sectionId: "documentos_concessionaria",
    draftEtapa: "documentos_concessionaria",
    draftSubetapa: activeSubId || null,
    saveFn: async (snapshot, opts) => {
      const homDiff = (snapshot.homDiff as Partial<HomologationConfigInput>) ?? {};
      const flowDiff = (snapshot.flowDiff as Record<string, unknown>) ?? {};
      const res = await applyDocDiffs(
        homDiff,
        flowDiff,
        opts.versaoBase ?? coordinator?.getVersao() ?? project.versao,
        { mutationId: opts.mutationId, draftMode: true },
      );
      return res.curVer;
    },
    onReloadSection: async () => {
      if (onReloadProject) await onReloadProject();
    },
    onApplyToDuplicate: async (dupId, snapshot) => {
      let dupVer = 1;
      const homDiff = (snapshot.homDiff as Partial<HomologationConfigInput>) ?? {};
      const flowDiff = (snapshot.flowDiff as Record<string, unknown>) ?? {};
      if (Object.keys(homDiff).length > 0) {
        const hd = await saveProjectHomologationConfig(dupId, homDiff, { versaoBase: dupVer, draftMode: true });
        if (hd.project_versao) dupVer = hd.project_versao;
      }
      if (Object.keys(flowDiff).length > 0) {
        await updateProjectGuidedFlow(dupId, { etapa_atual: "documentos_concessionaria", ...flowDiff }, {
          versaoBase: dupVer,
          draftMode: true,
        });
      }
    },
  });

  useEffect(() => {
    if (!docLoadedRef.current || !coordinator) return;
    const { homDiff, flowDiff } = buildDocDiffs();
    if (Object.keys(homDiff).length === 0 && Object.keys(flowDiff).length === 0) {
      return;
    }
    docAutosave.scheduleSave({ homDiff, flowDiff });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    applicantIsHolder,
    creditChangeRequested,
    moduleFields,
    remoteSelfConsumption,
    creditAllocations,
    official,
    officialForms,
    siteSurvey,
    acSpdSide,
    includeTrifilar,
  ]);

  function handleSelectSubstep(nextSubId: string) {
    setActiveSubId(nextSubId);
    void updateProjectGuidedFlow(project.id, {
      etapa_atual: "documentos_concessionaria",
      subetapa_atual: nextSubId,
    }).catch(() => {
      // navegação pura é best-effort
    });
  }

  async function persistAll(advance: boolean, nextSubId?: string) {
    if (isElektro && (!dossier || uploadingKind || saving)) {
      setFeedback({ type: "error", text: reviewReason ?? "Aguarde o carregamento dos dados do projeto." });
      return;
    }
    if (advance && hasAnyInlineError) {
      setFeedback({
        type: "error",
        text: neoRateioValidation && !neoRateioValidation.valid
          ? neoRateioValidation.errors[0]
          : "Corrija o erro de formato ou soma acima de 100% antes de continuar.",
      });
      return;
    }
    setSaving(true);
    setFeedback(null);
    try {
      docAutosave.cancelPending();
      const { homDiff, flowDiff } = buildDocDiffs();
      if (dossier && dossier.form_options && !("official_forms" in homDiff) && !("official_forms_draft" in homDiff)) {
        if (official) {
          homDiff.official_forms = officialForms;
          homDiff.official_forms_draft = null;
        } else {
          homDiff.official_forms = null;
          homDiff.official_forms_draft = officialForms;
        }
      }
      await applyDocDiffs(
        homDiff,
        flowDiff,
        coordinator?.getVersao() ?? project.versao,
        { draftMode: !advance, advance, nextSubId },
      );
      if (!advance) {
        setFeedback({ type: "success", text: "Alterações salvas." });
      }
    } catch (err) {
      if (isVersionConflictError(err) && coordinator) {
        const { homDiff, flowDiff } = buildDocDiffs();
        coordinator.reportConflict({
          sectionId: "documentos_concessionaria",
          conflict: err.conflict,
          localSnapshot: { ...homDiff, ...flowDiff },
          onApplyResolved: async (_merged, targetVersion) => {
            await applyDocDiffs(homDiff, flowDiff, targetVersion, { draftMode: true });
            coordinator.clearConflict();
          },
          onReloadSection: async () => {
            docAutosave.cancelPending();
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
          },
          onApplyToDuplicate: async () => {
            coordinator.clearConflict();
          },
        });
        return;
      }
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar documentos.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function confirmNeoReview() {
    if (!isElektro || !flow.neo_review || reviewReason) return;
    setSaving(true);
    try {
      const updated = await updateProjectGuidedFlow(
        project.id,
        { neo_confirm_hash: flow.neo_review.digest },
        { versaoBase: coordinator?.getVersao() },
      );
      coordinator?.syncServerVersion(updated.project_versao, {
        section: "documentos_concessionaria",
        broadcast: true,
        markSaved: true,
      });
      onFlowUpdated(updated);
      setFeedback({ type: "success", text: "Conferência da versão salva registrada. Consulte as pendências na revisão final." });
    } catch (err) {
      setFeedback({ type: "error", text: err instanceof Error ? err.message : "Revise os dados salvos." });
    } finally {
      setSaving(false);
    }
  }

  async function handleUpload(kind: string, file: File | null) {
    if (!file) return;
    setUploadingKind(kind);
    setFeedback(null);
    try {
      const previous = Object.entries(flow.neo_review?.documents ?? {})
        .find(([path]) => path.startsWith(`Anexos/${kind}/`))?.[1];
      const res = await uploadGuidedFlowDocument(
        project.id,
        kind as GuidedUploadKind,
        file,
        previous,
        { versaoBase: coordinator?.getVersao() },
      );
      const nextVer = res.project_versao ? Number(res.project_versao) : undefined;
      if (nextVer && Number.isInteger(nextVer)) {
        coordinator?.syncServerVersion(nextVer, {
          section: "documentos_concessionaria",
          broadcast: true,
          markSaved: true,
        });
      }
      const refreshed = await updateProjectGuidedFlow(project.id, {
        etapa_atual: "documentos_concessionaria",
        subetapa_atual: activeSubId,
      });
      onFlowUpdated(refreshed);
      setFeedback({ type: "success", text: `Arquivo enviado: ${res.original_filename}.` });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao enviar documento.",
      });
    } finally {
      setUploadingKind(null);
    }
  }

  async function handleDownloadDocPreview(docId: string, adapter: string) {
    setDownloadingDoc(docId);
    setFeedback(null);
    try {
      if (adapter === "access_form") {
        await downloadHomologationDocument(project.id, project.code, "access_form");
      } else if (adapter === "memorial") {
        await downloadHomologationDocument(project.id, project.code, "memorial");
      } else if (adapter === "procuracao") {
        await downloadHomologationDocument(project.id, project.code, "procuracao");
      } else if (adapter === "datasheets") {
        await downloadHomologationDocument(project.id, project.code, "datasheets");
      } else {
        await downloadModuleConferencePdf(project.id, project.code, docId);
      }
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Não foi possível gerar a prévia deste documento.",
      });
    } finally {
      setDownloadingDoc(null);
    }
  }

  const modStatus =
    MODULE_STATUS_BADGE[flow.manifesto.identidade.status_modulo] || MODULE_STATUS_BADGE.generico;

  const representationAndRateioNode = (
    <div className="space-y-4">
      <div className={cn("grid grid-cols-1 gap-3", isNeoUtility ? "md:grid-cols-2" : "md:grid-cols-3")}>
        <label className="flex min-h-11 items-center gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs font-semibold text-[var(--ink)] cursor-pointer">
          <input
            id="field-applicant_is_holder"
            type="checkbox"
            checked={!applicantIsHolder}
            onChange={(e) => setApplicantIsHolder(!e.target.checked)}
            className="h-4 w-4 accent-[var(--navy-950)]"
          />
          <span>Solicitante diferente do titular (exige procuração)</span>
        </label>

        <label className="flex min-h-11 items-center gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs font-semibold text-[var(--ink)] cursor-pointer">
          <input
            id="field-remote_self_consumption"
            type="checkbox"
            checked={remoteSelfConsumption}
            onChange={(e) => setRemoteSelfConsumption(e.target.checked)}
            className="h-4 w-4 accent-[var(--navy-950)]"
          />
          <span>Possui UCs beneficiárias / rateio de créditos</span>
        </label>

        {!isNeoUtility && (
          <label className="flex min-h-11 items-center gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs font-semibold text-[var(--ink)] cursor-pointer">
            <input
              id="field-credit_change_requested"
              type="checkbox"
              checked={creditChangeRequested}
              onChange={(e) => setCreditChangeRequested(e.target.checked)}
              className="h-4 w-4 accent-[var(--navy-950)]"
            />
            <span>Alteração / descadastramento de compensação</span>
          </label>
        )}
      </div>

      {remoteSelfConsumption && (
        <div className="rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs font-bold text-[var(--ink)]">
                Unidades Consumidoras Beneficiárias (Rateio de Créditos)
              </p>
              {isNeoUtility ? (
                <p className="text-[11px] text-[var(--ink-muted)]" role="status" aria-live="polite">
                  Portal GD · {1 + creditAllocations.length} UC(s) incluindo a geradora. Informe somente as beneficiárias abaixo: todas devem ter o <strong>mesmo CPF/CNPJ</strong> do titular, nome, endereço e somar <strong>exatamente 100%</strong> (não há resíduo na geradora). Soma atual:{" "}
                  <strong className="font-mono text-[var(--ink)]">
                    {allocationSum.toFixed(1)}%
                  </strong>
                </p>
              ) : flow.cpfl_portal ? (
                <p className="text-[11px] text-[var(--ink-muted)]" role="status" aria-live="polite">
                  {creditChangeRequested ? "G.2 · até 20 UCs e 4 casas decimais" : "G.1 · até 88 UCs e 2 casas decimais"}.
                  {" "}A soma deve ser 100%. Total informado {allocationSum.toFixed(creditChangeRequested ? 4 : 2).replace(".", ",")}%.
                </p>
              ) : (
                <p className="text-[11px] text-[var(--ink-muted)]" role="status" aria-live="polite">
                  Soma atual:{" "}
                  <strong className="font-mono text-[var(--ink)]">
                    {allocationSum.toFixed(1)}%
                  </strong>{" "}
                  · Resíduo na geradora:{" "}
                  <strong className="font-mono text-[var(--success-text)]">
                    {Math.max(0, 100 - allocationSum).toFixed(1)}%
                  </strong>
                </p>
              )}
            </div>
            <Button
              id="btn-add-beneficiary"
              type="button"
              size="sm"
              variant="outline"
              className="min-h-10 text-xs"
              onClick={() =>
                setCreditAllocations((prev) => {
                  const currentSum = prev.reduce(
                    (acc, row) => acc + (Number.isFinite(row.percentage) ? row.percentage : 0),
                    0,
                  );
                  const scale = flow.cpfl_portal && creditChangeRequested ? 10000 : 100;
                  const remaining = Math.round((100 - currentSum) * scale) / scale;
                  return [
                    ...prev,
                    {
                      uc_number: "",
                      holder_name: isNeoUtility || flow.cpfl_portal ? project.client_name : "",
                      address: "",
                      ...(isNeoUtility && project.client_document
                        ? { document: maskCpfOrCnpj(project.client_document) }
                        : {}),
                      percentage: isNeoUtility ? Math.max(1, remaining) : Math.max(0, remaining),
                    },
                  ];
                })
              }
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Adicionar beneficiária
            </Button>
          </div>

          {allocationInlineError && (
            <p id="beneficiaries-allocation-error" role="alert" className="text-xs font-semibold text-[var(--danger-text)]">
              {allocationInlineError}
            </p>
          )}

          {creditAllocations.length > 0 && (
            <div className="space-y-2">
              {creditAllocations.map((row, idx) => (
                <div
                  key={idx}
                  className="grid grid-cols-1 gap-2 sm:grid-cols-12 items-center rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-2.5"
                >
                  {isNeoUtility && (
                    <div className="sm:col-span-12">
                      <Input
                        inputMode="numeric"
                        aria-invalid={Boolean(documentErrors[idx]) || undefined}
                        aria-describedby={documentErrors[idx] ? `beneficiary-error-${idx}` : undefined}
                        aria-label={`CPF ou CNPJ da beneficiária ${idx + 1}`}
                        placeholder="CPF ou CNPJ da beneficiária"
                        value={maskCpfOrCnpj(row.document ?? "")}
                        onChange={(e) => {
                          const next = [...creditAllocations];
                          next[idx] = { ...next[idx], document: maskCpfOrCnpj(e.target.value) };
                          setCreditAllocations(next);
                        }}
                        className="min-h-10 text-xs bg-[var(--surface)] aria-invalid:border-[var(--danger)]"
                      />
                      {documentErrors[idx] && (
                        <p id={`beneficiary-error-${idx}`} className="mt-1 text-xs text-[var(--danger-text)]" role="alert">
                          {documentErrors[idx]}
                        </p>
                      )}
                    </div>
                  )}
                  <Input
                    aria-label={`Número da UC beneficiária ${idx + 1}`}
                    placeholder="Nº UC beneficiária"
                    value={row.uc_number}
                    onChange={(e) => {
                      const next = [...creditAllocations];
                      next[idx] = { ...next[idx], uc_number: e.target.value };
                      setCreditAllocations(next);
                    }}
                    className="sm:col-span-3 min-h-10 font-mono text-xs bg-[var(--surface)]"
                  />
                  <Input
                    aria-label={`Titular da beneficiária ${idx + 1}`}
                    placeholder="Titular"
                    value={row.holder_name}
                    onChange={(e) => {
                      const next = [...creditAllocations];
                      next[idx] = { ...next[idx], holder_name: e.target.value };
                      setCreditAllocations(next);
                    }}
                    className="sm:col-span-3 min-h-10 text-xs bg-[var(--surface)]"
                  />
                  <Input
                    aria-label={`Endereço da beneficiária ${idx + 1}`}
                    placeholder="Endereço"
                    value={row.address}
                    onChange={(e) => {
                      const next = [...creditAllocations];
                      next[idx] = { ...next[idx], address: e.target.value };
                      setCreditAllocations(next);
                    }}
                    className="sm:col-span-3 min-h-10 text-xs bg-[var(--surface)]"
                  />
                  <Input
                    id={idx === 0 ? "field-credit_allocations" : undefined}
                    type="number"
                    aria-label={`Percentual de rateio da beneficiária ${idx + 1}`}
                    aria-invalid={Boolean(allocationInlineError) || undefined}
                    aria-describedby={allocationInlineError ? "beneficiaries-allocation-error" : undefined}
                    step={flow.cpfl_portal ? (creditChangeRequested ? 0.0001 : 0.01) : 0.1}
                    min={0}
                    max={100}
                    placeholder="%"
                    value={row.percentage}
                    onChange={(e) => {
                      const next = [...creditAllocations];
                      next[idx] = { ...next[idx], percentage: Number(e.target.value) };
                      setCreditAllocations(next);
                    }}
                    className="sm:col-span-2 min-h-10 font-mono text-xs bg-[var(--surface)]"
                  />
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    aria-label={`Remover beneficiária ${idx + 1}`}
                    onClick={() =>
                      setCreditAllocations((prev) => prev.filter((_, i) => i !== idx))
                    }
                    className="sm:col-span-1 min-h-11 px-2 text-[var(--danger)] hover:text-[var(--danger-text)] sm:min-h-10"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </div>
              ))}
            </div>
          )}

          {!isElektro && (
            <div className="flex justify-end">
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={saving || Boolean(allocationInlineError) || documentErrors.some(Boolean)}
                onClick={() => persistAll(false)}
                className="min-h-10 text-xs"
              >
                Aplicar condições e atualizar subetapas
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );

  const checklistSummary = deriveDocumentsChecklist(flow);

  function handleSelectChecklistItem(entry: DocumentChecklistEntry) {
    const focusTarget = () => {
      const el = document.getElementById(entry.targetId);
      if (!el) return;
      const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      el.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
      el.focus({ preventScroll: true });
    };

    if (entry.subetapaId && entry.subetapaId !== activeSubId) {
      handleSelectSubstep(entry.subetapaId);
      window.requestAnimationFrame(() => window.requestAnimationFrame(focusTarget));
      return;
    }
    window.requestAnimationFrame(focusTarget);
  }

  return (
    <div className="flex flex-col gap-5 pb-20 lg:flex-row lg:items-start lg:pb-0">
    <div className="min-w-0 flex-1 space-y-5">
      {feedback && (
        <div
          aria-live="polite" role={feedback.type === "error" ? "alert" : "status"}
          className={cn(
            "rounded-xl border px-4 py-3 text-xs font-semibold",
            feedback.type === "success"
              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
              : "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
          )}
        >
          {feedback.text}
        </div>
      )}

      {/* Cabeçalho compacto focado na ação — normas, versão e escopo atrás de "ver detalhes" */}
      <Card className="border-[var(--border)] shadow-xs">
        <CardHeader className="border-b border-[var(--border)] pb-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0 flex-1 basis-60">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="flex items-center gap-2 font-sans text-base font-bold leading-snug tracking-[-0.02em] text-[var(--ink)]">
                  <FileCheck2 className="h-4 w-4 shrink-0 text-[var(--amber-500)]" aria-hidden="true" />
                  Documentos da Concessionária — {flow.manifesto.identidade.grupo}
                </h2>
                <Badge variant={modStatus.variant}>{modStatus.label}</Badge>
              </div>
              <CardDescription className="mt-1 text-xs">
                Preencha o que falta, anexe os arquivos exigidos e siga para os diagramas.
              </CardDescription>
            </div>
            {flow.manifesto.protocolo.portal_url && (
              <Button asChild variant="outline" size="sm" className="min-h-11 shrink-0 text-xs">
                <a
                  href={flow.manifesto.protocolo.portal_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <ExternalLink className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                  Abrir portal
                  <span className="sr-only"> (abre em nova aba)</span>
                </a>
              </Button>
            )}
          </div>
        </CardHeader>

        <CardContent className="space-y-4 p-4">
          {!isElektro && representationAndRateioNode}

          {!isElektro && dossier?.form_options && (
            <EnergisaGuidedFormsPanel
              projectId={project.id}
              dossier={dossier}
              officialForms={officialForms}
              onOfficialFormsChange={setOfficialForms}
              siteSurvey={siteSurvey}
              onSiteSurveyChange={setSiteSurvey}
              acSpdSide={acSpdSide}
              onAcSpdSideChange={setAcSpdSide}
              includeTrifilar={includeTrifilar}
              onIncludeTrifilarChange={setIncludeTrifilar}
              official={official}
              onModeChange={setOfficial}
              onBeneficiaryImported={(candidate) => {
                setRemoteSelfConsumption(true);
                setCreditAllocations((prev) => [...prev, candidate]);
              }}
            />
          )}

          {!isElektro && (
            <div
              className="flex flex-wrap gap-2 pt-1"
              role="tablist"
              aria-label="Subetapas de documentos"
              onKeyDown={(e) => {
                const idx = applicableSubsteps.findIndex((s) => s.id === activeSub?.id);
                if (idx < 0) return;
                let nextIdx = -1;
                if (e.key === "ArrowRight") nextIdx = (idx + 1) % applicableSubsteps.length;
                else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + applicableSubsteps.length) % applicableSubsteps.length;
                else if (e.key === "Home") nextIdx = 0;
                else if (e.key === "End") nextIdx = applicableSubsteps.length - 1;
                if (nextIdx >= 0) {
                  e.preventDefault();
                  const next = applicableSubsteps[nextIdx];
                  handleSelectSubstep(next.id);
                  document.getElementById(`substep-tab-${next.id}`)?.focus();
                }
              }}
            >
              {applicableSubsteps.map((sub) => {
                const selected = activeSub?.id === sub.id;
                return (
                  <button
                    key={sub.id}
                    id={`substep-tab-${sub.id}`}
                    role="tab"
                    type="button"
                    tabIndex={selected ? 0 : -1}
                    aria-selected={selected}
                    aria-controls={`substep-panel-${sub.id}`}
                    onClick={() => handleSelectSubstep(sub.id)}
                    className={cn(
                      "app-focus min-h-11 rounded-lg border px-3.5 py-2 text-left text-xs font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                      selected
                        ? "border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                        : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--amber-500)]",
                    )}
                  >
                    <span className="font-mono text-[10px] opacity-80 mr-1.5">{sub.codigo}</span>
                    {sub.titulo}
                  </button>
                );
              })}
            </div>
          )}

          <details
            data-testid="docs-norm-details"
            className="group rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)]/70"
          >
            <summary className="app-focus flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold text-[var(--ink)] hover:bg-[var(--surface-subtle)] [&::-webkit-details-marker]:hidden">
              <ChevronDown
                className="h-4 w-4 shrink-0 -rotate-90 text-[var(--ink-muted)] transition-transform group-open:rotate-0 motion-reduce:transition-none"
                aria-hidden="true"
              />
              <span>Ver detalhes técnicos, norma e escopo</span>
            </summary>
            <div className="space-y-3 border-t border-[var(--border)] p-3.5 text-xs">
              <div className="flex flex-col gap-1 text-[var(--ink-muted)] sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
                <p className="font-mono font-semibold text-[var(--ink)]">
                  {flow.manifesto.identidade.normas.map(normLabel).join(" · ")}
                </p>
                <p className="font-semibold text-[var(--ink)]">
                  {flow.manifesto.escopo.ligacoes_suportadas.length > 0
                    ? `Escopo: ${flow.manifesto.escopo.ligacoes_suportadas.join(", ")} · até ${flow.manifesto.escopo.potencia_max_kw} kW`
                    : "Escopo: somente estudo (validação local pendente)"}
                  {flow.manifesto.protocolo.canal_portal
                    ? ` · ${flow.manifesto.protocolo.canal_portal}`
                    : ""}
                </p>
              </div>
              <div className="flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--ink)]">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--ink-muted)]" aria-hidden="true" />
                <span>{flow.manifesto.identidade.promessa_honesta}</span>
              </div>
              {nonApplicableSubsteps.length > 0 && (
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--ink-muted)]">
                  <span className="font-semibold text-[var(--ink)]">Não aplicáveis neste projeto:</span>
                  {nonApplicableSubsteps.map((sub) => (
                    <span
                      key={sub.id}
                      className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-0.5"
                    >
                      <span className="font-mono">{sub.codigo}</span> {sub.titulo}
                      {sub.motivo_nao_aplicavel ? ` (${sub.motivo_nao_aplicavel})` : ""}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </details>
        </CardContent>
      </Card>

      {/* ELEKTRO: 3 BLOCOS ÚNICOS E CLAROS */}
      {isElektro && (
        <NeoElektroBlocks
          flow={flow}
          moduleFields={moduleFields}
          fieldErrors={fieldErrors}
          hasUnsavedChanges={unsavedChanges}
          saving={saving}
          uploadingKind={uploadingKind}
          reviewReason={reviewReason}
          representationAndRateioSlot={representationAndRateioNode}
          onFieldChange={(id, value) => setModuleFields((prev) => ({ ...prev, [id]: value }))}
          onSave={() => void persistAll(false)}
          onUpload={(kind, file) => void handleUpload(kind, file)}
          onConfirmReview={() => void confirmNeoReview()}
          onNavigateEtapa={onNavigateEtapa}
        />
      )}

      {/* CPFL SP: modelos oficiais, espelho Serviço 60 e checklist PF/PJ */}
      {flow.cpfl_portal && (
        <CpflGuidedBlocks
          portal={flow.cpfl_portal}
          downloadingDoc={downloadingDoc}
          onDownload={async (docKey) => {
            setDownloadingDoc(docKey);
            setFeedback(null);
            try {
              const saved = await docAutosave.flush();
              const { homDiff, flowDiff } = buildDocDiffs();
              if (!saved || saving || !dossier || Object.keys(homDiff).length || Object.keys(flowDiff).length) {
                setFeedback({ type: "error", text: "Confira se os dados foram salvos antes de baixar o anexo." });
                return;
              }
              const res = await downloadHomologationDocument(project.id, project.code, docKey);
              setFeedback({ type: "success", text: `Estudo baixado · ${formatDocumentDisplayName(res.filename)}. Confira as pendências do anexo.` });
            } catch (err) {
              setFeedback({ type: "error", text: err instanceof Error ? err.message : "Erro ao gerar documento CPFL." });
            } finally {
              setDownloadingDoc(null);
            }
          }}
        />
      )}

      {/* DEMAIS CONCESSIONÁRIAS (Energisa, CPFL, Neo estudo): subetapa ativa do manifesto */}
      {!isElektro && activeSub && (
        <Card
          id={`substep-panel-${activeSub.id}`}
          role="tabpanel"
          aria-labelledby={`substep-tab-${activeSub.id}`}
          className="border-[var(--border)] shadow-xs"
        >
          <CardHeader className="border-b border-[var(--border)] pb-3">
            <div>
              <CardTitle className="text-base">
                <span className="mr-2 font-mono text-[var(--amber-700)]">{activeSub.codigo}</span>
                {activeSub.titulo}
              </CardTitle>
              <CardDescription className="mt-1 text-xs">{activeSub.descricao}</CardDescription>
            </div>
          </CardHeader>

          <CardContent className="p-5 space-y-5">
            {activeSub.campos.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                  Dados desta subetapa
                </h4>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  {activeSub.campos.map((campo) => {
                    const currentVal = moduleFields[campo.id] ?? campo.valor ?? "";
                    const readOnly = campo.canonico || !campo.editavel;
                    const fieldId = readOnly ? `summary-${campo.id}` : `field-${campo.id}`;
                    const err = !campo.canonico ? fieldErrors[campo.id] : undefined;

                    return (
                      <div
                        key={campo.id}
                        className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)]/70 p-3.5 space-y-1.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <Label htmlFor={fieldId} title={campo.norma_ref} className="text-xs font-bold text-[var(--ink)]">
                            {campo.rotulo}
                          </Label>
                          <div className="flex flex-wrap items-center gap-1">
                            <span className="rounded bg-[var(--surface)] border border-[var(--border)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--ink-muted)]">
                              {ORIGIN_LABELS[campo.origem] || campo.origem}
                            </span>
                            {readOnly && (
                              <button
                                type="button"
                                aria-label={`Editar na origem: ${campo.rotulo}`}
                                onClick={() => {
                                  if (campo.etapa_origem === "documentos_concessionaria") {
                                    focusDocumentControl(campo.id);
                                  } else {
                                    onNavigateEtapa(campo.etapa_origem, campo.id);
                                  }
                                }}
                                className="app-focus inline-flex min-h-11 items-center rounded px-1.5 text-[10px] font-bold text-[var(--amber-700)] hover:underline cursor-pointer sm:min-h-9"
                              >
                                Editar na origem →
                              </button>
                            )}
                          </div>
                        </div>

                        {readOnly ? (
                          <output
                            id={fieldId}
                            className={cn(
                              "block min-h-10 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs",
                              campo.preenchido ? "text-[var(--ink)]" : "font-semibold text-[var(--amber-700)]",
                            )}
                          >
                            {documentFieldText(campo)}
                          </output>
                        ) : campo.tipo === "select" ? (
                          <Select
                            id={`field-${campo.id}`}
                            value={String(currentVal ?? "")}
                            aria-invalid={Boolean(err) || undefined}
                            aria-describedby={err ? `error-${campo.id}` : undefined}
                            onChange={(e) =>
                              setModuleFields((prev) => ({ ...prev, [campo.id]: e.target.value }))
                            }
                            onBlur={() => void docAutosave.flush()}
                            className="min-h-11 bg-[var(--surface)] text-xs"
                          >
                            <option value="">Selecione...</option>
                            {campo.opcoes.map((opt) => (
                              <option key={opt.valor} value={opt.valor}>
                                {opt.rotulo}
                              </option>
                            ))}
                          </Select>
                        ) : campo.tipo === "boolean" ? (
                          <div className="flex min-h-11 items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)]">
                            <input
                              id={`field-${campo.id}`}
                              type="checkbox"
                              checked={Boolean(currentVal)}
                              aria-invalid={Boolean(err) || undefined}
                              aria-describedby={err ? `error-${campo.id}` : undefined}
                              onChange={(e) =>
                                setModuleFields((prev) => ({
                                  ...prev,
                                  [campo.id]: e.target.checked,
                                }))
                              }
                              className="app-focus h-4 w-4 accent-[var(--navy-950)]"
                            />
                            <span aria-hidden="true">Confirmado</span>
                          </div>
                        ) : campo.tipo === "textarea" ? (
                          <Textarea
                            id={`field-${campo.id}`}
                            rows={2}
                            value={String(currentVal ?? "")}
                            aria-invalid={Boolean(err) || undefined}
                            aria-describedby={err ? `error-${campo.id}` : undefined}
                            onChange={(e) =>
                              setModuleFields((prev) => ({ ...prev, [campo.id]: e.target.value }))
                            }
                            onBlur={() => void docAutosave.flush()}
                            className="bg-[var(--surface)] text-xs"
                          />
                        ) : (
                          <Input
                            id={`field-${campo.id}`}
                            value={String(currentVal ?? "")}
                            onChange={(e) =>
                              setModuleFields((prev) => ({ ...prev, [campo.id]: e.target.value }))
                            }
                            onBlur={() => void docAutosave.flush()}
                            aria-invalid={Boolean(err) || undefined}
                            aria-describedby={err ? `error-${campo.id}` : undefined}
                            className={cn(
                              "min-h-11 bg-[var(--surface)] text-xs font-mono",
                              err && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
                            )}
                          />
                        )}

                        {err && (
                          <p id={`error-${campo.id}`} role="alert" className="text-[11px] font-semibold text-[var(--danger-text)]">
                            {err}
                          </p>
                        )}
                        {campo.dica && (
                          <p className="text-[11px] text-[var(--ink-muted)]">{campo.dica}</p>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {activeSub.documentos.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                  Documentos gerados / esperados nesta subetapa
                </h4>
                <div className="space-y-3">
                  {activeSub.documentos.map(({ documento, aplicavel, motivo_nao_aplicavel, pode_gerar_previa }) => (
                    <div
                      key={documento.id}
                      className={cn(
                        "rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2.5",
                        !aplicavel && "bg-[var(--surface-subtle)]/70 opacity-85",
                      )}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="space-y-1 min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <FileText className="h-4 w-4 shrink-0 text-[var(--ink)]" aria-hidden="true" />
                            <p
                              id={`doc-checklist-item-${documento.id}`}
                              tabIndex={-1}
                              className="scroll-mt-48 rounded text-sm font-bold text-[var(--ink)] focus:outline-[3px] focus:outline-offset-2 focus:outline-[var(--focus-ring)] lg:scroll-mt-44"
                            >
                              {documento.nome_oficial}
                            </p>
                            {!aplicavel ? (
                              <Badge variant="outline">Não aplicável</Badge>
                            ) : (
                              <Badge
                                variant={
                                  documento.status_template === "oficial_preenchido"
                                    ? "emerald"
                                    : documento.status_template === "portal_externo"
                                      ? "navy"
                                      : "amber"
                                }
                              >
                                {documento.status_template === "oficial_preenchido"
                                  ? "Modelo oficial"
                                  : documento.status_template === "portal_externo"
                                    ? "Preenchimento no Portal"
                                    : "Conferência / Estudo"}
                              </Badge>
                            )}
                          </div>
                          {!aplicavel && motivo_nao_aplicavel && (
                            <p className="text-[11px] text-[var(--ink-muted)]">
                              Não aplicável neste projeto: {motivo_nao_aplicavel}.
                            </p>
                          )}
                        </div>

                        {aplicavel && pode_gerar_previa && (
                          <Button
                            id={`btn-preview-doc-${documento.id}`}
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={downloadingDoc === documento.id}
                            onClick={() =>
                              handleDownloadDocPreview(documento.id, documento.adapter_gerador || "")
                            }
                            className="min-h-11 shrink-0 text-xs"
                          >
                            {downloadingDoc === documento.id ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                            ) : (
                              <Download className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                            )}
                            {documento.status_template === "oficial_preenchido"
                              ? "Baixar prévia"
                              : "Baixar folha de conferência"}
                          </Button>
                        )}
                      </div>

                      <details className="group rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)]/60">
                        <summary className="app-focus flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)] [&::-webkit-details-marker]:hidden">
                          <ChevronDown
                            className="h-3.5 w-3.5 shrink-0 -rotate-90 text-[var(--ink-muted)] transition-transform group-open:rotate-0 motion-reduce:transition-none"
                            aria-hidden="true"
                          />
                          <span>
                            Ver detalhes do documento
                            {documento.declaracao_ausencia ? " · sem modelo oficial" : ""}
                          </span>
                        </summary>
                        <div className="space-y-1.5 border-t border-[var(--border)] px-3 py-2.5 text-[11.5px] text-[var(--ink-muted)]">
                          <p>
                            Saída esperada:{" "}
                            <strong className="text-[var(--ink)]">
                              {formatDocumentDisplayName(documento.nome_arquivo_saida, documento.nome_oficial)}
                            </strong>{" "}
                            · <span className="font-mono">{documento.norma_ref}</span>
                          </p>
                          <p>
                            <strong className="text-[var(--ink)]">Assinatura:</strong> {documento.assinatura_exigida}
                          </p>
                          {documento.nao_substitui.length > 0 && (
                            <p>Não substitui: {documento.nao_substitui.join(", ")}.</p>
                          )}
                          {documento.declaracao_ausencia && (
                            <div className="rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)]/70 px-3 py-2 text-[var(--warning-text)]">
                              {documento.declaracao_ausencia}
                            </div>
                          )}
                        </div>
                      </details>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeSub.uploads.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                  Anexos assinados / complementares desta subetapa
                </h4>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {activeSub.uploads.map((up) => {
                    const isApplicable =
                      up.aplicavel ??
                      (up.doc_kind === "procuracao_assinada" ? !flow.applicant_is_holder : true);
                    if (up.doc_kind === "art_assinada") {
                      return (
                        <Button
                          key={up.doc_kind}
                          id={`doc-checklist-upload-${up.doc_kind}`}
                          variant="outline"
                          type="button"
                          onClick={() => onNavigateEtapa("rt_art")}
                          className="min-h-11 scroll-mt-48 lg:scroll-mt-44"
                        >
                          {up.enviado ? "Conferir ART/TRT" : "Anexar ART/TRT do conselho"}
                        </Button>
                      );
                    }
                    if (!isApplicable) {
                      return (
                        <div
                          key={up.doc_kind}
                          className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)]/70 p-3.5 opacity-85"
                        >
                          <div className="min-w-0">
                            <p
                              id={`doc-checklist-upload-${up.doc_kind}`}
                              tabIndex={-1}
                              className="scroll-mt-48 rounded text-xs font-bold text-[var(--ink)] focus:outline-[3px] focus:outline-offset-2 focus:outline-[var(--focus-ring)] lg:scroll-mt-44"
                            >
                              {up.rotulo}
                            </p>
                            <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                              {up.motivo_nao_aplicavel || "Não aplicável neste projeto."}
                            </p>
                          </div>
                          <Badge variant="outline" className="shrink-0">
                            Não aplicável
                          </Badge>
                        </div>
                      );
                    }
                    return (
                      <div
                        key={up.doc_kind}
                        className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5"
                      >
                        <div className="min-w-0">
                          <p
                            id={`doc-checklist-upload-${up.doc_kind}`}
                            tabIndex={-1}
                            className="scroll-mt-48 rounded text-xs font-bold text-[var(--ink)] focus:outline-[3px] focus:outline-offset-2 focus:outline-[var(--focus-ring)] lg:scroll-mt-44"
                          >
                            {up.rotulo}
                          </p>
                          <p className="mt-0.5 truncate text-[11px] text-[var(--ink-muted)]">
                            {up.enviado
                              ? `Anexado: ${up.original_filename}`
                              : "PDF, JPG, PNG ou WEBP."}
                          </p>
                        </div>
                        <label
                          htmlFor={`field-${up.doc_kind}`}
                          className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] focus-within:outline-[3px] focus-within:outline-offset-2 focus-within:outline-[var(--focus-ring)] cursor-pointer"
                        >
                          {uploadingKind === up.doc_kind ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                          ) : up.enviado ? (
                            <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
                          ) : (
                            <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                          )}
                          <span>
                            {up.enviado ? "Substituir" : "Anexar"}
                            <span className="sr-only"> {up.rotulo}</span>
                          </span>
                          <input
                            id={`field-${up.doc_kind}`}
                            type="file"
                            accept=".pdf,.jpg,.jpeg,.png,.webp"
                            className="sr-only"
                            onChange={(e) => handleUpload(up.doc_kind, e.target.files?.[0] ?? null)}
                          />
                        </label>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {(activeSub.quando_se_aplica || activeSub.observacoes_norma.length > 0) && (
              <details
                data-testid="docs-substep-norm-details"
                className="group rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)]/70"
              >
                <summary className="app-focus flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold text-[var(--ink)] hover:bg-[var(--surface-subtle)] [&::-webkit-details-marker]:hidden">
                  <ChevronDown
                    className="h-4 w-4 shrink-0 -rotate-90 text-[var(--ink-muted)] transition-transform group-open:rotate-0 motion-reduce:transition-none"
                    aria-hidden="true"
                  />
                  <span>Ver detalhes e observações da norma</span>
                </summary>
                <div className="space-y-2 border-t border-[var(--border)] p-3.5 text-xs">
                  {activeSub.quando_se_aplica && (
                    <p className="text-[var(--ink-muted)]">
                      <strong className="text-[var(--ink)]">Aplicável:</strong> {activeSub.quando_se_aplica}
                    </p>
                  )}
                  {activeSub.observacoes_norma.length > 0 && (
                    <ul className="list-disc space-y-1 pl-4 text-[var(--ink)]">
                      {activeSub.observacoes_norma.map((obs, idx) => (
                        <li key={idx}>{obs}</li>
                      ))}
                    </ul>
                  )}
                  {flow.manifesto.protocolo.portal_url && (
                    <a
                      href={flow.manifesto.protocolo.portal_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="app-focus inline-flex min-h-11 items-center gap-1 rounded px-1 pt-1 text-xs font-bold text-[var(--ink)] hover:text-[var(--amber-700)] sm:min-h-9"
                    >
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      Abrir portal da distribuidora
                      <span className="sr-only"> (abre em nova aba)</span>
                    </a>
                  )}
                </div>
              </details>
            )}
          </CardContent>
        </Card>
      )}

      {/* Barra de navegação da Etapa 4 */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 shadow-xs">
        <Button
          type="button"
          variant="outline"
          onClick={() => onNavigateEtapa("rt_art")}
          className="min-h-11"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Voltar (RT e ART/TRT)
        </Button>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            id="btn-step4-save-draft"
            type="button"
            variant="outline"
            disabled={saving}
            onClick={() => persistAll(false)}
            className="min-h-11"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Save className="h-4 w-4" aria-hidden="true" />}
            Salvar alterações
          </Button>
          <Button
            id="btn-step4-continue"
            type="button"
            variant="navy"
            disabled={saving}
            onClick={() => persistAll(true)}
            className="min-h-11"
          >
            Salvar e Continuar para Diagramas
            <ArrowRight className="h-4 w-4 text-[var(--amber-500)]" aria-hidden="true" />
          </Button>
        </div>
      </div>
    </div>
    <DocumentsChecklistSidebar
      summary={checklistSummary}
      onSelectItem={handleSelectChecklistItem}
    />
    </div>
  );
}
