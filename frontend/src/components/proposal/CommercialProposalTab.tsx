"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  BarChart3,
  CheckCircle2,
  CreditCard,
  Download,
  FilePenLine,
  FileSpreadsheet,
  FileText,
  Loader2,
  MapPin,
  Palette,
  Percent,
  Save,
  Scale,
  ShieldCheck,
  SlidersHorizontal,
  TrendingUp,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ContractPanel } from "./ContractPanel";
import { ProposalDocumentEditor } from "./ProposalDocumentEditor";
import { ProposalTermsFields, readTerms } from "./ProposalTermsFields";
import { Textarea } from "@/components/ui/textarea";
import {
  DEFAULT_PROPOSAL_BRANDING,
} from "@/components/proposal/ProposalBrandingPanel";
import {
  useSectionAutosave,
  type ProjectAutosaveCoordinator,
} from "@/hooks/useProjectAutosave";
import {
  downloadProjectProposalPdf,
  getProjectProposal,
  getTechnicalProfile,
  previewProjectProposal,
  saveProjectProposalConfig,
  updateProject,
} from "@/lib/api";
import { formatCurrencyBRL, formatNumberBR } from "@/lib/formatters";
import { createSerialWriteQueue, isVersionConflictError, type AutosavePhase } from "@/lib/projectAutosave";
import type {
  Project,
  ProjectUpdateInput,
  ProposalAnalysis,
  ProposalBrandingConfig,
  ProposalConfigInput,
  ProposalDetailMode,
  TechnicalProfile,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface CommercialProposalTabProps {
  project: Project;
  onSaved?: () => void;
  onProjectUpdated?: (updated: Project) => void;
  coordinator?: ProjectAutosaveCoordinator | null;
  onReloadProject?: () => Promise<void>;
}

const MARGIN_PRESETS = [20, 28, 35, 45];
const MILESTONE_YEARS = new Set([1, 2, 3, 4, 5, 10, 15, 20, 25]);

export function CommercialProposalTab({
  project,
  onSaved,
  onProjectUpdated,
  coordinator = null,
  onReloadProject,
}: CommercialProposalTabProps) {
  const [analysis, setAnalysis] = useState<ProposalAnalysis | null>(null);
  const [profile, setProfile] = useState<TechnicalProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [previewing, setPreviewing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [activeSection, setActiveSection] = useState<"config" | "analysis" | "editor">("config");

  const [clientName, setClientName] = useState<string>(project.client_name ?? "");
  const [installationAddress, setInstallationAddress] = useState<string>(
    project.installation_address ?? "",
  );
  const [prevProjectSyncKey, setPrevProjectSyncKey] = useState(
    `${project.id}:${project.versao ?? 1}:${project.client_name}:${project.installation_address}`,
  );
  const [clientDirty, setClientDirty] = useState(false);
  const clientBaselineRef = useRef({
    client_name: project.client_name ?? "",
    installation_address: project.installation_address ?? "",
  });
  const [localPhase, setLocalPhase] = useState<AutosavePhase>("idle");
  const [localLastSavedAt, setLocalLastSavedAt] = useState<Date | null>(
    project.updated_at ? new Date(project.updated_at) : null,
  );
  const [localErrorMessage, setLocalErrorMessage] = useState<string | null>(null);
  const [localVersao, setLocalVersao] = useState<number>(project.versao ?? 1);
  const [localWrites] = useState(createSerialWriteQueue);
  const localVersaoRef = useRef<number>(project.versao ?? 1);
  const localProposalTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const localClientTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const clientDraftRef = useRef({
    client_name: project.client_name ?? "",
    installation_address: project.installation_address ?? "",
  });

  const nextProjectSyncKey = `${project.id}:${project.versao ?? 1}:${project.client_name}:${project.installation_address}`;
  if (nextProjectSyncKey !== prevProjectSyncKey) {
    setPrevProjectSyncKey(nextProjectSyncKey);
    if (!clientDirty) {
      setClientName(project.client_name ?? "");
      setInstallationAddress(project.installation_address ?? "");
      setLocalVersao(project.versao ?? 1);
    }
  }

  useEffect(() => {
    if (!clientDirty) {
      const nextClient = {
        client_name: project.client_name ?? "",
        installation_address: project.installation_address ?? "",
      };
      clientDraftRef.current = nextClient;
      clientBaselineRef.current = nextClient;
      localVersaoRef.current = project.versao ?? 1;
    }
  }, [project.id, project.versao, project.client_name, project.installation_address, clientDirty]);

  // Identidade visual ativa (herdada do Meu Perfil Técnico) + formato da proposta (Simples vs Detalhada)
  const [branding, setBranding] = useState<ProposalBrandingConfig>(DEFAULT_PROPOSAL_BRANDING);

  // Campos controlados de precificação e premissas
  const [baseCost, setBaseCost] = useState<string>("");
  const [marginPct, setMarginPct] = useState<string>("28");
  const [finalPrice, setFinalPrice] = useState<string>("");
  const bom=project.sizing_details.bom
  const [pricingDriver, setPricingDriver] = useState<"saved" | "margin" | "price">("saved");
  const [terms, setTerms] = useState(() => readTerms({}));
  const [cashDiscount, setCashDiscount] = useState<string>("0");
  const [previewFailed, setPreviewFailed] = useState(false);
  const [validityDays, setValidityDays] = useState<string>("15");
  const [cipMonthly, setCipMonthly] = useState<string>("28.5");
  const [energyInflation, setEnergyInflation] = useState<string>("8");
  const [discountRate, setDiscountRate] = useState<string>("10");
  const [simultaneity, setSimultaneity] = useState<string>("30");
  const [systemLosses, setSystemLosses] = useState<string>("19");
  const [financingRate, setFinancingRate] = useState<string>("1.49");
  const [proposalTitle, setProposalTitle] = useState<string>("");
  const [commercialNotes, setCommercialNotes] = useState<string>("");

  const initializedRef = useRef(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const baselineRef = useRef<Record<string, unknown> | null>(null);

  function snapshotConfigValues(data: ProposalAnalysis): Record<string, unknown> {
    return {
      ...readTerms(data),
      base_cost_brl: data.base_cost_brl,
      margin_percent: data.margin_percent,
      final_price_brl: data.final_price_brl,
      cash_discount_percent: data.cash_discount_percent,
      validity_days: data.validity_days,
      cip_monthly_brl: data.cip_monthly_brl,
      energy_inflation_annual_pct: data.energy_inflation_annual_pct,
      discount_rate_annual_pct: data.discount_rate_annual_pct,
      simultaneity_pct: data.simultaneity_pct,
      system_losses_pct: data.system_losses_pct,
      financing_monthly_rate_pct: data.financing_options[0]?.monthly_rate_pct ?? 1.49,
      proposal_title: data.proposal_title,
      commercial_notes: data.commercial_notes,
      proposal_type: data.branding?.proposal_type ?? "detailed",
    };
  }

  // Carga inicial da análise financeira salva no projeto + perfil técnico (identidade visual)
  useEffect(() => {
    let mounted = true;
    Promise.all([getProjectProposal(project.id), getTechnicalProfile().catch(() => null)])
      .then(([data, prof]) => {
        if (!mounted) return;
        setAnalysis(data);
        setProfile(prof);
        setTerms(readTerms(data));
        setPricingDriver("saved");
        setBaseCost(String(data.base_cost_brl));
        setMarginPct(String(data.margin_percent));
        setFinalPrice(String(data.final_price_brl));
        setCashDiscount(String(data.cash_discount_percent));
        setValidityDays(String(data.validity_days));
        setCipMonthly(String(data.cip_monthly_brl));
        setEnergyInflation(String(data.energy_inflation_annual_pct));
        setDiscountRate(String(data.discount_rate_annual_pct));
        setSimultaneity(String(data.simultaneity_pct));
        setSystemLosses(String(data.system_losses_pct));
        setProposalTitle(data.proposal_title);
        setCommercialNotes(data.commercial_notes);
        if (data.branding) {
          setBranding(data.branding);
        }
        if (data.financing_options[0]) {
          setFinancingRate(String(data.financing_options[0].monthly_rate_pct));
        }
        baselineRef.current = snapshotConfigValues(data);
        initializedRef.current = true;
      })
      .catch((err) => {
        if (mounted) {
          setFeedback({
            type: "error",
            text: err instanceof Error ? err.message : "Erro ao carregar análise da proposta.",
          });
        }
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [project.id]);

  function buildPayload(): ProposalConfigInput {
    const num = (val: string, fallback: number) => {
      const parsed = Number(val.replace(",", "."));
      return Number.isFinite(parsed) ? parsed : fallback;
    };

    const payload: ProposalConfigInput = {
      ...terms,
      base_cost_brl: num(baseCost, 0),
      cash_discount_percent: Math.min(30, Math.max(0, num(cashDiscount, 0))),
      validity_days: Math.min(90, Math.max(1, Math.round(num(validityDays, 15)))),
      cip_monthly_brl: Math.max(0, num(cipMonthly, 28.5)),
      energy_inflation_annual_pct: Math.min(25, Math.max(0, num(energyInflation, 8))),
      discount_rate_annual_pct: Math.min(30, Math.max(1, num(discountRate, 10))),
      simultaneity_pct: Math.min(85, Math.max(5, num(simultaneity, 30))),
      system_losses_pct: Math.min(35, Math.max(12, num(systemLosses, 19))),
      financing_monthly_rate_pct: Math.min(5, Math.max(0.2, num(financingRate, 1.49))),
      proposal_title: proposalTitle,
      commercial_notes: commercialNotes,
      proposal_type: branding.proposal_type,
    };

    if (pricingDriver === "price") {
      payload.final_price_brl = num(finalPrice, 0);
    } else if (pricingDriver === "margin") {
      payload.margin_percent = Math.min(200, Math.max(0, num(marginPct, 28)));
    }
    return payload;
  }

  function buildDiffPayload(overrides?: Partial<ProposalConfigInput>): ProposalConfigInput {
    const base = baselineRef.current;
    const current = { ...buildPayload(), ...overrides } as Record<string, unknown>;
    if (!base) return current as ProposalConfigInput;
    const diff: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(current)) {
      if (v === undefined) continue;
      if (JSON.stringify(v) !== JSON.stringify(base[k])) {
        diff[k] = v;
      }
    }
    // Confirmar o preço calculado também é uma alteração, mesmo sem mudar os centavos.
    if (current.final_price_brl && !analysis?.price_entered) diff.final_price_brl = current.final_price_brl;
    return diff as ProposalConfigInput;
  }

  const proposalAutosave = useSectionAutosave<Record<string, unknown>>({
    coordinator,
    sectionId: "proposta",
    draftEtapa: "proposta",
    saveFn: async (diff, opts) => {
      const saved = await saveProjectProposalConfig(project.id, diff as ProposalConfigInput, {
        ...opts,
        draftMode: true,
      });
      setPreviewFailed(false);
      setAnalysis(saved);
      baselineRef.current = snapshotConfigValues(saved);
      onSaved?.();
      return saved.project_versao;
    },
    onReloadSection: async () => {
      if (onReloadProject) await onReloadProject();
    },
    onApplyToDuplicate: async (dupId, snapshot) => {
      await saveProjectProposalConfig(dupId, snapshot as ProposalConfigInput, {
        versaoBase: 1,
        draftMode: true,
        draftEtapa: "proposta",
      });
    },
  });

  const projectClientAutosave = useSectionAutosave<Record<string, unknown>>({
    coordinator,
    sectionId: "proposta_cliente",
    debounceMs: 700,
    draftEtapa: "proposta",
    saveFn: async (diff, opts) => {
      const saved = await updateProject(project.id, diff as ProjectUpdateInput, {
        ...opts,
        draftMode: true,
        draftEtapa: "proposta",
      });
      clientBaselineRef.current = {
        client_name: saved.client_name ?? clientDraftRef.current.client_name,
        installation_address:
          saved.installation_address ?? clientDraftRef.current.installation_address,
      };
      setClientDirty(false);
      const nextVersao = saved.versao ?? localVersaoRef.current;
      localVersaoRef.current = nextVersao;
      setLocalVersao(nextVersao);
      onProjectUpdated?.(saved);
      onSaved?.();
      return saved.versao;
    },
    onReloadSection: async () => {
      setClientDirty(false);
      if (onReloadProject) await onReloadProject();
    },
    onApplyToDuplicate: async (dupId, snapshot) => {
      await updateProject(dupId, snapshot as ProjectUpdateInput, {
        versaoBase: 1,
        draftMode: true,
        draftEtapa: "proposta",
      });
    },
  });

  useEffect(() => {
    const pTimer = localProposalTimerRef;
    const cTimer = localClientTimerRef;
    return () => {
      if (pTimer.current) clearTimeout(pTimer.current);
      if (cTimer.current) clearTimeout(cTimer.current);
    };
  }, []);

  async function flushLocalClientSave(): Promise<boolean> {
    if (localClientTimerRef.current) {
      clearTimeout(localClientTimerRef.current);
      localClientTimerRef.current = null;
    }
    return localWrites.enqueue(saveLocalClient);
  }

  async function saveLocalClient(): Promise<boolean> {
    const diff: ProjectUpdateInput = {};
    const cur = clientDraftRef.current;
    const base = clientBaselineRef.current;
    if (cur.client_name.trim() !== base.client_name.trim()) diff.client_name = cur.client_name.trim();
    if (cur.installation_address.trim() !== base.installation_address.trim()) {
      diff.installation_address = cur.installation_address.trim();
    }
    if (Object.keys(diff).length === 0) return true;
    setLocalPhase("saving");
    setLocalErrorMessage(null);
    try {
      const saved = await updateProject(project.id, diff, {
        versaoBase: localVersaoRef.current,
        draftMode: true,
        draftEtapa: "proposta",
      });
      clientBaselineRef.current = {
        client_name: saved.client_name ?? cur.client_name,
        installation_address: saved.installation_address ?? cur.installation_address,
      };
      setClientDirty(false);
      const nextVersao = saved.versao ?? localVersaoRef.current;
      localVersaoRef.current = nextVersao;
      setLocalVersao(nextVersao);
      setLocalPhase("saved");
      setLocalLastSavedAt(new Date());
      onProjectUpdated?.(saved);
      onSaved?.();
      return true;
    } catch (err) {
      setLocalPhase("error");
      setLocalErrorMessage(err instanceof Error ? err.message : "Erro ao salvar dados do cliente.");
      return false;
    }
  }

  async function flushLocalProposalSave(overrides?: Partial<ProposalConfigInput>): Promise<boolean> {
    if (localProposalTimerRef.current) {
      clearTimeout(localProposalTimerRef.current);
      localProposalTimerRef.current = null;
    }
    return localWrites.enqueue(() => saveLocalProposal(overrides));
  }

  async function saveLocalProposal(overrides?: Partial<ProposalConfigInput>): Promise<boolean> {
    if (!initializedRef.current) return true;
    const diff = buildDiffPayload(overrides);
    if (Object.keys(diff).length === 0) return true;
    setLocalPhase("saving");
    setLocalErrorMessage(null);
    try {
      const saved = await saveProjectProposalConfig(project.id, diff, {
        versaoBase: localVersaoRef.current,
        draftMode: true,
        draftEtapa: "proposta",
      });
      setPreviewFailed(false);
      setAnalysis(saved);
      baselineRef.current = snapshotConfigValues(saved);
      const nextVersao = saved.project_versao ?? localVersaoRef.current;
      localVersaoRef.current = nextVersao;
      setLocalVersao(nextVersao);
      setLocalPhase("saved");
      setLocalLastSavedAt(new Date());
      onSaved?.();
      return true;
    } catch (err) {
      setLocalPhase("error");
      setLocalErrorMessage(err instanceof Error ? err.message : "Erro ao salvar proposta.");
      return false;
    }
  }

  function scheduleProposalDiff(overrides?: Partial<ProposalConfigInput>) {
    if (!initializedRef.current) return;
    const diff = buildDiffPayload(overrides);
    if (coordinator) {
      if (Object.keys(diff).length > 0) {
        proposalAutosave.scheduleSave(diff as Record<string, unknown>);
      } else {
        proposalAutosave.cancelPending();
      }
      return;
    }
    if (localProposalTimerRef.current) clearTimeout(localProposalTimerRef.current);
    if (Object.keys(diff).length > 0) {
      setLocalPhase("dirty");
      localProposalTimerRef.current = setTimeout(() => {
        void flushLocalProposalSave(overrides);
      }, 700);
    }
  }

  function handleProjectClientFieldChange(
    field: "client_name" | "installation_address",
    value: string,
  ) {
    const next = { ...clientDraftRef.current, [field]: value };
    clientDraftRef.current = next;
    setClientDirty(true);
    if (field === "client_name") setClientName(value);
    else setInstallationAddress(value);

    const diff: ProjectUpdateInput = {};
    const base = clientBaselineRef.current;
    if (next.client_name.trim() !== base.client_name.trim()) diff.client_name = next.client_name.trim();
    if (next.installation_address.trim() !== base.installation_address.trim()) {
      diff.installation_address = next.installation_address.trim();
    }
    if (Object.keys(diff).length === 0) {
      setClientDirty(false);
      if (coordinator) projectClientAutosave.cancelPending();
      return;
    }
    if (coordinator) {
      projectClientAutosave.scheduleSave(diff as Record<string, unknown>);
    } else {
      setLocalPhase("dirty");
      if (localClientTimerRef.current) clearTimeout(localClientTimerRef.current);
      localClientTimerRef.current = setTimeout(() => {
        void flushLocalClientSave();
      }, 700);
    }
  }

  function handleProposalEditorChange(patch: Partial<import("@/lib/documentEditorRules").ProposalEditorDraft>) {
    const overrides: Partial<ProposalConfigInput> = {};
    if (patch.proposal_title !== undefined) {
      setProposalTitle(patch.proposal_title);
      overrides.proposal_title = patch.proposal_title;
    }
    if (patch.commercial_notes !== undefined) {
      setCommercialNotes(patch.commercial_notes);
      overrides.commercial_notes = patch.commercial_notes;
    }
    if (patch.validity_days !== undefined) {
      setValidityDays(patch.validity_days ? String(patch.validity_days) : "");
      if (patch.validity_days) overrides.validity_days = patch.validity_days;
    }
    const termPatch: Partial<import("@/lib/types").ProposalTerms> = {};
    if (patch.sales_consultant !== undefined) {
      termPatch.sales_consultant = patch.sales_consultant;
      overrides.sales_consultant = patch.sales_consultant;
    }
    if (patch.included_services !== undefined) {
      termPatch.included_services = patch.included_services;
      overrides.included_services = patch.included_services;
    }
    if (patch.exclusions !== undefined) {
      termPatch.exclusions = patch.exclusions;
      overrides.exclusions = patch.exclusions;
    }
    if (patch.price_adjustment !== undefined) {
      termPatch.price_adjustment = patch.price_adjustment;
      overrides.price_adjustment = patch.price_adjustment;
    }
    if (patch.installation_days !== undefined) {
      termPatch.installation_days = patch.installation_days;
      overrides.installation_days = patch.installation_days ?? undefined;
    }
    if (patch.workmanship_months !== undefined) {
      termPatch.workmanship_months = patch.workmanship_months;
      overrides.workmanship_months = patch.workmanship_months ?? undefined;
    }
    if (Object.keys(termPatch).length > 0) {
      setTerms((prev) => ({ ...prev, ...termPatch }));
    }
    scheduleProposalDiff(overrides);
  }

  async function flushAllEditorAutosaves(): Promise<boolean> {
    if (coordinator) {
      const okClient = await projectClientAutosave.flush();
      const okProp = await proposalAutosave.flush();
      return okClient && okProp;
    }
    const okClient = await flushLocalClientSave();
    const okProp = await flushLocalProposalSave();
    return okClient && okProp;
  }

  // Recalcula preview financeiro ao vivo quando o integrador altera margem, preço ou premissas
  useEffect(() => {
    if (!initializedRef.current) return;
    let stale = false;
    if (debounceRef.current) clearTimeout(debounceRef.current);

    debounceRef.current = setTimeout(() => {
      setPreviewing(true);
      const payload = buildPayload();
      previewProjectProposal(project.id, payload)
        .then((next) => {
          if (stale) return;
          setPreviewFailed(false);
          setAnalysis(next);
          if (pricingDriver === "margin") {
            setFinalPrice(String(next.final_price_brl));
          } else {
            setMarginPct(String(next.margin_percent));
          }
        })
        .catch(() => {
          if (!stale) setPreviewFailed(true);
        })
        .finally(() => { if (!stale) setPreviewing(false); });
    }, 220);

    return () => {
      stale = true;
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    baseCost,
    marginPct,
    finalPrice,
    pricingDriver,
    cashDiscount,
    validityDays,
    cipMonthly,
    energyInflation,
    discountRate,
    simultaneity,
    systemLosses,
    financingRate,
    terms,
    proposalTitle,
    commercialNotes,
  ]);

  async function handleSaveConfig() {
    setSaving(true);
    setFeedback(null);
    const payload = buildPayload();
    try {
      const saved = await saveBeforeExport(payload);
      onSaved?.();
      setBaseCost(String(saved.base_cost_brl));
      setMarginPct(String(saved.margin_percent));
      setFinalPrice(String(saved.final_price_brl));
      if (saved.branding) {
        setBranding(saved.branding);
      }
      setFeedback({
        type: "success",
        text: "Condições comerciais e premissas financeiras salvas no projeto!",
      });
    } catch (err) {
      if (isVersionConflictError(err) && coordinator) {
        const diff = buildDiffPayload();
        coordinator.reportConflict({
          sectionId: "proposta",
          conflict: err.conflict,
          localSnapshot: (Object.keys(diff).length > 0 ? diff : payload) as Record<string, unknown>,
          onApplyResolved: async (merged, targetVersion) => {
            const saved = await saveProjectProposalConfig(project.id, merged as ProposalConfigInput, {
              versaoBase: targetVersion,
              draftEtapa: "proposta",
            });
            coordinator.clearConflict();
            coordinator.syncServerVersion(saved.project_versao, {
              section: "proposta",
              broadcast: true,
              markSaved: true,
            });
            setAnalysis(saved);
            baselineRef.current = snapshotConfigValues(saved);
            onSaved?.();
          },
          onReloadSection: async () => {
            proposalAutosave.cancelPending();
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
          },
          onApplyToDuplicate: async (dupId) => {
            await saveProjectProposalConfig(dupId, payload, {
              versaoBase: 1,
              draftMode: true,
            });
            coordinator.clearConflict();
          },
        });
        return;
      }
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar condições comerciais.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function saveBeforeExport(payload = buildPayload()) {
    const clientSaved = coordinator ? await projectClientAutosave.flush() : await flushLocalClientSave();
    if (!clientSaved) throw new Error("Confira os dados do cliente. Não foi possível salvar a alteração do editor.");

    // Só substitui o autosave da proposta quando o cadastro já está salvo.
    proposalAutosave.cancelPending();
    if (localProposalTimerRef.current) {
      clearTimeout(localProposalTimerRef.current);
      localProposalTimerRef.current = null;
    }
    const write = async () => {
      if (coordinator?.isBlockedByConflictOrTab()) {
        throw new Error("Resolva o conflito de edição antes de gerar o documento.");
      }
      const saved = await saveProjectProposalConfig(project.id, payload, {
        versaoBase: coordinator?.getVersao() ?? localVersaoRef.current,
        draftEtapa: "proposta",
      });
      coordinator?.syncServerVersion(saved.project_versao, {
        section: "proposta",
        broadcast: true,
        markSaved: true,
      });
      if (saved.project_versao) {
        localVersaoRef.current = saved.project_versao;
        setLocalVersao(saved.project_versao);
      }
      setLocalPhase("saved");
      setLocalLastSavedAt(new Date());
      setLocalErrorMessage(null);
      setPreviewFailed(false);
      baselineRef.current = snapshotConfigValues(saved);
      setAnalysis(saved);
      return saved;
    };
    return coordinator ? coordinator.enqueueWrite(write) : localWrites.enqueue(write);
  }

  async function handleDownloadPdf() {
    setDownloading(true);
    setFeedback(null);
    try {
      const saved = await saveBeforeExport();
      if (saved.export_issues?.length) return;
      const res = await downloadProjectProposalPdf(project.id, project.code);
      const modeDesc = branding.proposal_type === "simple" ? "Simples (5 págs)" : "Detalhada (6 págs)";
      setFeedback({
        type: "success",
        text: `Proposta ${modeDesc} gerada e baixada com sucesso (${res.filename} · ${(res.size / 1024).toFixed(0)} KB).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao gerar o PDF da proposta comercial.",
      });
    } finally {
      setDownloading(false);
    }
  }

  if (loading || !analysis) {
    return (
      <div role="status" aria-live="polite" className="flex items-center justify-center py-16 text-sm text-[var(--ink-muted)] gap-2">
        <Loader2 className="h-5 w-5 animate-spin text-[var(--amber-600)]" aria-hidden="true" />
        Calculando engenharia financeira (Lei 14.300, TIR, VPL e Fluxo de 25 anos)...
      </div>
    );
  }

  // Dados para gráfico SVG Payback 25 anos
  const cfPoints = [
    { year: 0, simple: -analysis.final_price_brl, disc: -analysis.final_price_brl },
    ...analysis.cash_flow_25y.map((r) => ({
      year: r.year_index,
      simple: r.cumulative_simple_brl,
      disc: r.cumulative_discounted_brl,
    })),
  ];
  const minCf = Math.min(...cfPoints.map((p) => Math.min(p.simple, p.disc)), -analysis.final_price_brl);
  const maxCf = Math.max(...cfPoints.map((p) => Math.max(p.simple, p.disc)), 10000);
  const cfRange = Math.max(maxCf - minCf, 1);
  const svgW = 640;
  const svgH = 210;
  const padL = 58;
  const padR = 16;
  const padT = 16;
  const padB = 28;
  const plotW = svgW - padL - padR;
  const plotH = svgH - padT - padB;
  const toX = (yr: number) => padL + (yr / 25) * plotW;
  const toY = (val: number) => padT + ((maxCf - val) / cfRange) * plotH;
  const zeroY = toY(0);
  const simplePath = cfPoints
    .map((p, idx) => `${idx === 0 ? "M" : "L"} ${toX(p.year).toFixed(1)} ${toY(p.simple).toFixed(1)}`)
    .join(" ");
  const discPath = cfPoints
    .map((p, idx) => `${idx === 0 ? "M" : "L"} ${toX(p.year).toFixed(1)} ${toY(p.disc).toFixed(1)}`)
    .join(" ");

  const maxEnergy = Math.max(
    ...analysis.monthly_comparison.map((m) => Math.max(m.consumption_kwh, m.generation_kwh)),
    100,
  );

  const proposalTabs: Array<{ id: "config" | "analysis" | "editor"; label: string; icon: typeof CreditCard }> = [
    { id: "config", label: "1. Precificação, Formato & Pagamento", icon: CreditCard },
    { id: "analysis", label: "2. Gráficos, Fluxo 25 Anos & Escopo", icon: BarChart3 },
    { id: "editor", label: "3. Editor do Documento (A4)", icon: FilePenLine },
  ];

  return (
    <div className="space-y-5">
      {/* Barra de feedback */}
      {feedback && (
        <div
          id="proposal-feedback-banner"
          role={feedback.type === "error" ? "alert" : "status"}
          aria-live={feedback.type === "error" ? "assertive" : "polite"}
          className={cn(
            "flex items-center gap-2.5 rounded-xl border px-4 py-3 text-xs sm:text-sm font-medium",
            feedback.type === "success"
              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
              : "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
          )}
        >
          {feedback.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--success-text)]" aria-hidden="true" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0 text-[var(--danger)]" aria-hidden="true" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* 1. Cabeçalho Executivo + Ações Principais */}
      <Card className="border-[var(--border)] shadow-xs">
        <CardContent className="p-4 sm:p-5 space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3 min-w-0">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--navy-950)] text-[var(--amber-500)]">
                <FileText className="h-5 w-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-sans text-base sm:text-lg font-extrabold text-[var(--ink)]">
                    Proposta Comercial PDF
                  </h2>
                  {previewing && (
                    <Badge role="status" aria-live="polite" variant="amber" className="text-[10px]">
                      <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
                      Recalculando...
                    </Badge>
                  )}
                </div>
                <p className="text-xs text-[var(--ink-muted)]">
                  Configure preço, formato e financiamento e exporte o PDF A4 com a marca da sua integradora.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button
                id="btn-open-proposal-editor"
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  setActiveSection("editor");
                  document.getElementById("subtab-proposal-editor")?.focus();
                }}
              >
                <FilePenLine className="h-3.5 w-3.5" aria-hidden="true" />
                Abrir no editor A4
              </Button>
              <Button
                id="btn-save-proposal-config"
                type="button"
                variant="outline"
                size="sm"
                disabled={saving || downloading}
                onClick={handleSaveConfig}
              >
                {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : <Save className="h-3.5 w-3.5" aria-hidden="true" />}
                Salvar
              </Button>
              <Button
                id="btn-download-proposal-pdf"
                type="button"
                size="sm"
                disabled={saving || downloading || previewing || previewFailed || !!analysis.export_issues?.length}
                aria-describedby={analysis.export_issues?.length ? "proposal-pending" : undefined}
                onClick={handleDownloadPdf}
                className="font-bold"
              >
                {downloading ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Gerando PDF...
                  </>
                ) : (
                  <>
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    {branding.proposal_type === "simple"
                      ? "Baixar Simples (5 págs)"
                      : "Baixar Detalhada (6 págs)"}
                  </>
                )}
              </Button>
            </div>
          </div>

          {!!analysis.export_warnings?.length && (
            <div id="proposal-warnings" role="status" className="rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4 text-sm text-[var(--ink)]">
              <strong>Aviso sem bloqueio de exportação</strong>
              {analysis.export_warnings.map(warning => <p key={warning}>{warning}</p>)}
            </div>
          )}
          {!!analysis.export_issues?.length && (
            <div id="proposal-pending" role="status" className="rounded-lg border border-[var(--amber-border)] bg-[var(--amber-bg)] p-4 text-sm text-[var(--ink)]">
              <strong>Simulação disponível. Antes de baixar o PDF, revise estes dados.</strong>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {analysis.export_issues.map(issue => <li key={issue}>{issue}</li>)}
              </ul>
            </div>
          )}
          {previewFailed && <p role="alert">Não foi possível atualizar a simulação. Confira os valores e tente salvar novamente.</p>}

          {/* 4 KPIs de Fechamento sempre visíveis */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 2xl:grid-cols-4">
            <div className="rounded-xl bg-[var(--navy-950)] p-4 text-[var(--surface)]">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-subtle)]">
                Investimento Total
              </span>
              <p
                id="proposal-kpi-price"
                className="mt-1.5 font-sans text-xl font-bold text-[var(--amber-500)] tabular-nums"
              >
                {formatCurrencyBRL(analysis.final_price_brl)}
              </p>
              <p className="mt-1 text-[11px] font-sans text-[var(--surface)]/75 tabular-nums">
                À vista: {formatCurrencyBRL(analysis.cash_price_brl)} (-{formatNumberBR(analysis.cash_discount_percent, 1)}%)
              </p>
            </div>

            <div className="rounded-xl border border-[var(--amber-border)] bg-[var(--amber-bg)]/65 p-4">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[var(--warning-text)]">
                Payback Estimado
              </span>
              <p
                id="proposal-kpi-payback"
                className="mt-1.5 font-sans text-xl font-extrabold text-[var(--ink)]"
              >
                {analysis.simple_payback_label}
              </p>
              <p className="mt-1 text-[11px] text-[var(--warning-text)]">
                Descontado (TMA {formatNumberBR(analysis.discount_rate_annual_pct, 0)}%):{" "}
                <strong>{analysis.discounted_payback_label}</strong>
              </p>
            </div>

            <div className="rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)]/65 p-4">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[var(--success-text)]">
                Economia no 1º Ano
              </span>
              <p
                id="proposal-kpi-year1-savings"
                className="mt-1.5 font-sans text-xl font-bold text-[var(--success-text)] tabular-nums"
              >
                {formatCurrencyBRL(analysis.annual_savings_year1_brl)}
              </p>
              <p className="mt-1 text-[11px] font-sans text-[var(--success-text)] tabular-nums">
                Média {formatCurrencyBRL(analysis.avg_monthly_savings_brl)}/mês
              </p>
            </div>

            <div className="rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)]/65 p-4">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[var(--success-text)]">
                Redução na Fatura
              </span>
              <p
                id="proposal-kpi-reduction"
                className="mt-1.5 font-sans text-xl font-bold text-[var(--success-text)] tabular-nums"
              >
                {formatNumberBR(analysis.bill_reduction_pct, 1)}%
              </p>
              <p className="mt-1 text-[11px] font-sans text-[var(--success-text)] tabular-nums">
                {formatCurrencyBRL(analysis.avg_bill_without_solar_brl)} →{" "}
                {formatCurrencyBRL(analysis.avg_bill_with_solar_brl)}/mês
              </p>
            </div>
          </div>

          {/* Faixa enxuta de telemetria financeira & Lei 14.300 */}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] px-3.5 py-2.5 text-xs">
            <span className="inline-flex items-center gap-1.5">
              <Percent className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
              <span className="text-[var(--ink-muted)]">TIR:</span>
              <strong id="proposal-kpi-irr" className="font-mono text-[var(--success-text)]">
                {analysis.irr_annual_pct == null ? "Pendente" : formatNumberBR(analysis.irr_annual_pct, 1) + "% a.a."}
              </strong>
            </span>
            <span className="inline-flex items-center gap-1.5">
              <TrendingUp className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
              <span className="text-[var(--ink-muted)]">VPL 25a:</span>
              <strong id="proposal-kpi-npv" className="font-sans font-bold text-[var(--success-text)] tabular-nums">
                {analysis.npv_brl == null ? "Pendente" : formatCurrencyBRL(analysis.npv_brl)}
              </strong>
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="text-[var(--ink-muted)]">Saldo estimado em 25 anos</span>
              <strong className="font-sans font-bold text-[var(--ink)] tabular-nums">
                {analysis.net_profit_25y_brl == null ? "Pendente" : formatCurrencyBRL(analysis.net_profit_25y_brl)}
              </strong>
            </span>
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
              <strong className="font-mono text-[var(--ink)]">
                HSP {formatNumberBR(analysis.hsp_annual_avg, 2)}
              </strong>
              <span className="text-[var(--ink-muted)]">({analysis.detected_location} · {analysis.irradiation_detail ?? analysis.irradiation_source})</span>
            </span>
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-[var(--ink)]" aria-hidden="true" />
              <span className="text-[var(--ink-muted)]">Lei 14.300:</span>
              <strong className="font-mono text-[var(--ink)]">
                {analysis.zero_export ? "Grid Zero · sem compensação" : "Fio B " + analysis.fio_b_year1_transition_pct + "%"}
              </strong>
            </span>
          </div>
        </CardContent>
      </Card>

      {/* 2. Alternador de Visão Limpa (2 modos objetivos) */}
      <div
        role="tablist"
        aria-label="Seções da proposta comercial"
        className="flex flex-wrap items-center gap-1 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-1 sm:inline-flex"
        onKeyDown={(e) => {
          const idx = proposalTabs.findIndex((t) => t.id === activeSection);
          let nextIdx = -1;
          if (e.key === "ArrowRight") nextIdx = (idx + 1) % proposalTabs.length;
          else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + proposalTabs.length) % proposalTabs.length;
          else if (e.key === "Home") nextIdx = 0;
          else if (e.key === "End") nextIdx = proposalTabs.length - 1;
          if (nextIdx >= 0) {
            e.preventDefault();
            const next = proposalTabs[nextIdx];
            setActiveSection(next.id);
            document.getElementById(`subtab-proposal-${next.id}`)?.focus();
          }
        }}
      >
        {proposalTabs.map((tab) => {
          const Icon = tab.icon;
          const selected = activeSection === tab.id;
          return (
            <button
              key={tab.id}
              id={`subtab-proposal-${tab.id}`}
              role="tab"
              type="button"
              tabIndex={selected ? 0 : -1}
              aria-selected={selected}
              aria-controls={`tabpanel-proposal-${tab.id}`}
              onClick={() => setActiveSection(tab.id)}
              className={cn(
                "app-focus inline-flex min-h-11 items-center gap-1.5 whitespace-normal rounded-lg px-3.5 py-2 text-left text-xs font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer sm:min-h-9",
                selected
                  ? "bg-[var(--navy-950)] text-[var(--surface)] shadow-xs"
                  : "text-[var(--ink-muted)] hover:text-[var(--ink)]",
              )}
            >
              <Icon className={cn("h-3.5 w-3.5 shrink-0", selected && "text-[var(--amber-500)]")} aria-hidden="true" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* ==================== VISÃO 1: PRECIFICAÇÃO, FORMATO & PAGAMENTO ==================== */}
      {activeSection === "config" && (
        <div
          id="tabpanel-proposal-config"
          role="tabpanel"
          aria-labelledby="subtab-proposal-config"
          className="space-y-5"
        >
          {/* Card de Precificação */}
          <Card className="border-[var(--border)] shadow-xs">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="text-base">Precificação &amp; Condições Comerciais</CardTitle>
              <CardDescription className="text-xs">
                {bom?"Custo, margem, perdas, simultaneidade e valor final vêm de Equipamentos.":"Altere custo, margem ou preço final para recalcular os indicadores e parcelas."}
                {bom?.totals.unpriced?<strong className="block text-[var(--warning-text)]">Orçamento parcial · {bom.totals.unpriced} itens sem preço. Revise antes de enviar.</strong>:null}
              </CardDescription>
            </CardHeader>
            <CardContent className="p-5 space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div className="space-y-1.5">
                  <Label htmlFor="proposal-base-cost">Custo Base (R$)</Label>
                  <Input
                    id="proposal-base-cost" disabled={!!bom}
                    type="number"
                    step="100"
                    min="1000"
                    className="font-mono"
                    value={baseCost}
                    onChange={(e) => {
                      setPricingDriver("margin");
                      setBaseCost(e.target.value);
                      const v = Number(e.target.value.replace(",", "."));
                      if (Number.isFinite(v) && v >= 1000) scheduleProposalDiff({ base_cost_brl: v, margin_percent: Number(marginPct), final_price_brl: undefined });
                    }}
                    onBlur={() => void proposalAutosave.flush()}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="proposal-margin">Margem (%)</Label>
                  <Input
                    id="proposal-margin" disabled={!!bom}
                    type="number"
                    step="0.5"
                    min="0"
                    max="200"
                    className="font-mono font-semibold"
                    value={marginPct}
                    onChange={(e) => {
                      setPricingDriver("margin");
                      setMarginPct(e.target.value);
                      const v = Number(e.target.value.replace(",", "."));
                      if (Number.isFinite(v) && v >= 0 && v <= 200) scheduleProposalDiff({ margin_percent: v, final_price_brl: undefined });
                    }}
                    onBlur={() => void proposalAutosave.flush()}
                  />
                  <div className="flex flex-wrap gap-1.5">
                    {!bom&&MARGIN_PRESETS.map((preset) => (
                      <button
                        key={preset}
                        type="button"
                        aria-pressed={Number(marginPct) === preset}
                        aria-label={`Definir margem em ${preset}%`}
                        onClick={() => {
                          setPricingDriver("margin");
                          setMarginPct(String(preset));
                          scheduleProposalDiff({ margin_percent: preset, final_price_brl: undefined });
                        }}
                        className={cn(
                          "app-focus min-h-11 min-w-11 rounded px-2.5 py-1 text-[11px] font-mono font-bold transition-colors cursor-pointer sm:min-h-9 sm:min-w-10",
                          Number(marginPct) === preset
                            ? "bg-[var(--navy-950)] text-[var(--surface)]"
                            : "bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:bg-[var(--border)]",
                        )}
                      >
                        {preset}%
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="proposal-final-price">Preço Final (R$)</Label>
                  <Input
                    id="proposal-final-price" disabled={!!bom}
                    type="number"
                    step="100"
                    min="1000"
                    className="font-mono font-bold border-[var(--amber-500)] bg-[var(--amber-bg)]/40"
                    value={finalPrice}
                    onChange={(e) => {
                      setPricingDriver("price");
                      setFinalPrice(e.target.value);
                      const v = Number(e.target.value.replace(",", "."));
                      if (Number.isFinite(v) && v >= 1000) scheduleProposalDiff({ final_price_brl: v });
                    }}
                    onBlur={() => void proposalAutosave.flush()}
                  />
                  <p className="text-[11px] font-sans text-[var(--ink-muted)] tabular-nums">
                    {formatCurrencyBRL(analysis.price_per_wp_brl)}/Wp instalado
                  </p>
                  {!bom && !analysis.price_entered && (
                    <button type="button" className="app-focus min-h-11 text-sm font-semibold underline"
                      disabled={previewing || !(Number(finalPrice) > 0)}
                      onClick={() => {
                        setPricingDriver("price");
                        scheduleProposalDiff({ final_price_brl: Number(finalPrice) });
                      }}>
                      Confirmar este preço para a proposta
                    </button>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="proposal-cash-discount">Desc. à Vista (%)</Label>
                  <Input
                    id="proposal-cash-discount"
                    type="number"
                    step="0.5"
                    min="0"
                    max="30"
                    className="font-mono"
                    value={cashDiscount}
                    onChange={(e) => {
                      setCashDiscount(e.target.value);
                      const v = Number(e.target.value.replace(",", "."));
                      if (Number.isFinite(v)) scheduleProposalDiff({ cash_discount_percent: Math.min(30, Math.max(0, v)) });
                    }}
                    onBlur={() => void proposalAutosave.flush()}
                  />
                  <p className="text-[11px] font-sans text-[var(--success-text)] font-semibold tabular-nums">
                    À vista: {formatCurrencyBRL(analysis.cash_price_brl)}
                  </p>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="proposal-validity">Validade (dias)</Label>
                  <Input
                    id="proposal-validity"
                    type="number"
                    min="1"
                    max="90"
                    className="font-mono"
                    value={validityDays}
                    onChange={(e) => {
                      setValidityDays(e.target.value);
                      const v = Number(e.target.value.replace(",", "."));
                      if (Number.isFinite(v)) scheduleProposalDiff({ validity_days: Math.min(90, Math.max(1, Math.round(v))) });
                    }}
                    onBlur={() => void proposalAutosave.flush()}
                  />
                  <p className="text-[11px] text-[var(--ink-muted)]">Válida até {analysis.valid_until_br}</p>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="proposal-fin-rate-quick">Taxa Financiamento (% a.m.)</Label>
                  <Input
                    id="proposal-fin-rate-quick"
                    type="number"
                    step="0.05"
                    min="0.2"
                    max="5"
                    className="font-mono"
                    value={financingRate}
                    onChange={(e) => {
                      setFinancingRate(e.target.value);
                      const v = Number(e.target.value.replace(",", "."));
                      if (Number.isFinite(v)) scheduleProposalDiff({ financing_monthly_rate_pct: Math.min(5, Math.max(0.2, v)) });
                    }}
                    onBlur={() => void proposalAutosave.flush()}
                  />
                  <p className="text-[11px] text-[var(--ink-muted)]">Usada na tabela de parcelas abaixo</p>
                </div>
              </div>

              {/* Premissas Avançadas retráteis */}
              <div className="pt-2 border-t border-[var(--border)]">
                <button
                  id="btn-toggle-advanced-assumptions"
                  type="button"
                  aria-expanded={showAdvanced}
                  aria-controls="proposal-advanced-assumptions"
                  onClick={() => setShowAdvanced((v) => !v)}
                  className="app-focus inline-flex min-h-11 items-center gap-1.5 rounded px-1 text-xs font-semibold text-[var(--ink-muted)] hover:text-[var(--ink)] transition-colors cursor-pointer sm:min-h-9"
                >
                  <SlidersHorizontal className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
                  {showAdvanced
                    ? "Ocultar premissas financeiras e texto da capa"
                    : "Premissas avançadas (CIP, Inflação, Simultaneidade, Perdas, TMA e Texto)"}
                </button>
              </div>

              {showAdvanced && (
                <div id="proposal-advanced-assumptions" className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4 space-y-4">
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                    <div className="space-y-1">
                      <Label htmlFor="proposal-cip">CIP (R$/mês)</Label>
                      <Input
                        id="proposal-cip"
                        type="number"
                        step="1"
                        min="0"
                        className="font-mono h-9 text-xs bg-[var(--surface)]"
                        value={cipMonthly}
                        onChange={(e) => {
                          setCipMonthly(e.target.value);
                          const v = Number(e.target.value.replace(",", "."));
                          if (Number.isFinite(v)) scheduleProposalDiff({ cip_monthly_brl: Math.max(0, v) });
                        }}
                        onBlur={() => void proposalAutosave.flush()}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="proposal-inflation">Inflação Energ. (%)</Label>
                      <Input
                        id="proposal-inflation"
                        type="number"
                        step="0.5"
                        min="0"
                        max="25"
                        className="font-mono h-9 text-xs bg-[var(--surface)]"
                        value={energyInflation}
                        onChange={(e) => {
                          setEnergyInflation(e.target.value);
                          const v = Number(e.target.value.replace(",", "."));
                          if (Number.isFinite(v)) scheduleProposalDiff({ energy_inflation_annual_pct: Math.min(25, Math.max(0, v)) });
                        }}
                        onBlur={() => void proposalAutosave.flush()}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="proposal-tma">TMA Anual (%)</Label>
                      <Input
                        id="proposal-tma"
                        type="number"
                        step="0.5"
                        min="1"
                        max="30"
                        className="font-mono h-9 text-xs bg-[var(--surface)]"
                        value={discountRate}
                        onChange={(e) => {
                          setDiscountRate(e.target.value);
                          const v = Number(e.target.value.replace(",", "."));
                          if (Number.isFinite(v)) scheduleProposalDiff({ discount_rate_annual_pct: Math.min(30, Math.max(1, v)) });
                        }}
                        onBlur={() => void proposalAutosave.flush()}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="proposal-simultaneity">Simultaneidade (%)</Label>
                      <Input
                        id="proposal-simultaneity" disabled={!!bom}
                        type="number"
                        step="5"
                        min="5"
                        max="85"
                        className="font-mono h-9 text-xs bg-[var(--surface)]"
                        value={simultaneity}
                        onChange={(e) => {
                          setSimultaneity(e.target.value);
                          const v = Number(e.target.value.replace(",", "."));
                          if (Number.isFinite(v)) scheduleProposalDiff({ simultaneity_pct: Math.min(85, Math.max(5, v)) });
                        }}
                        onBlur={() => void proposalAutosave.flush()}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="proposal-losses">Perdas Globais (%)</Label>
                      <Input
                        id="proposal-losses" disabled={!!bom}
                        type="number"
                        step="0.5"
                        min="12"
                        max="30"
                        className="font-mono h-9 text-xs bg-[var(--surface)]"
                        value={systemLosses}
                        onChange={(e) => {
                          setSystemLosses(e.target.value);
                          const v = Number(e.target.value.replace(",", "."));
                          if (Number.isFinite(v)) scheduleProposalDiff({ system_losses_pct: Math.min(35, Math.max(12, v)) });
                        }}
                        onBlur={() => void proposalAutosave.flush()}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="proposal-fin-rate">Juros Fin. (% a.m.)</Label>
                      <Input
                        id="proposal-fin-rate"
                        type="number"
                        step="0.05"
                        min="0.2"
                        max="5"
                        className="font-mono h-9 text-xs bg-[var(--surface)]"
                        value={financingRate}
                        onChange={(e) => {
                          setFinancingRate(e.target.value);
                          const v = Number(e.target.value.replace(",", "."));
                          if (Number.isFinite(v)) scheduleProposalDiff({ financing_monthly_rate_pct: Math.min(5, Math.max(0.2, v)) });
                        }}
                        onBlur={() => void proposalAutosave.flush()}
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="proposal-title-input">Subtítulo da proposta</Label>
                      <Input
                        id="proposal-title-input" maxLength={180}
                        className="bg-[var(--surface)]"
                        value={proposalTitle}
                        onChange={(e) => {
                          setProposalTitle(e.target.value);
                          scheduleProposalDiff({ proposal_title: e.target.value });
                        }}
                        onBlur={() => void proposalAutosave.flush()}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="proposal-notes-input">Observações Comerciais (Aceite)</Label>
                      <Textarea
                        id="proposal-notes-input" maxLength={240}
                        className="min-h-[60px] text-xs bg-[var(--surface)]"
                        value={commercialNotes}
                        onChange={(e) => {
                          setCommercialNotes(e.target.value);
                          scheduleProposalDiff({ commercial_notes: e.target.value });
                        }}
                        onBlur={() => void proposalAutosave.flush()}
                      />
                    </div>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          <ProposalTermsFields terms={terms} profile={profile} change={patch => {
            setTerms(current => ({ ...current, ...patch }));
            scheduleProposalDiff(patch);
          }} flush={() => void proposalAutosave.flush()} />

          <ContractPanel key={project.id}
            project={{ ...project, client_name: clientName, installation_address: installationAddress }}
            profile={profile} analysis={analysis} terms={terms}
            disabled={saving || downloading || previewFailed}
            change={contract => {
              setTerms(current => ({ ...current, contract }));
              scheduleProposalDiff({ contract });
            }}
            saveBeforeExport={saveBeforeExport}
          />

          {/* Formato do PDF + Identidade Visual */}
          <Card className="border-[var(--border)] shadow-xs">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="text-base">Formato do Documento &amp; Identidade Visual</CardTitle>
              <CardDescription className="text-xs">
                Escolha o nível de detalhamento do PDF. Cores e logotipo seguem seu Perfil Técnico.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-4 sm:p-5 space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {(
                  [
                    {
                      id: "simple" as ProposalDetailMode,
                      title: "Proposta Simples",
                      pages: "5 páginas A4",
                      desc: "Resumo, geração, sistema, condições e aceite.",
                      icon: FileText,
                    },
                    {
                      id: "detailed" as ProposalDetailMode,
                      title: "Proposta Detalhada",
                      pages: "6 páginas A4",
                      desc: "Inclui uma página de desempenho e o gráfico do saldo estimado em 25 anos.",
                      icon: FileSpreadsheet,
                    },
                  ] as const
                ).map((item) => {
                  const active = branding.proposal_type === item.id;
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.id}
                      id={`btn-proposal-type-${item.id}`}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setBranding((prev) => ({ ...prev, proposal_type: item.id }))}
                      className={cn(
                        "app-focus flex flex-col items-start rounded-xl border p-3.5 text-left transition-colors duration-[var(--duration-quick)] cursor-pointer",
                        active
                          ? "border-[var(--navy-950)] bg-[var(--surface-subtle)] ring-2 ring-[var(--amber-500)]/45"
                          : "border-[var(--border)] bg-[var(--surface)] hover:border-[var(--line)]",
                      )}
                    >
                      <div className="flex w-full items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span
                            className={cn(
                              "flex h-7 w-7 items-center justify-center rounded-lg",
                              active ? "bg-[var(--navy-950)] text-[var(--amber-500)]" : "bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
                            )}
                          >
                            <Icon className="h-4 w-4" aria-hidden="true" />
                          </span>
                          <span className="text-sm font-bold text-[var(--ink)]">{item.title}</span>
                        </div>
                        <Badge
                          variant={active ? "amber" : "outline"}
                          className="text-[10px] whitespace-nowrap shrink-0"
                        >
                          {item.pages}
                        </Badge>
                      </div>
                      <p className="mt-1.5 text-xs leading-relaxed text-[var(--ink-muted)]">{item.desc}</p>
                    </button>
                  );
                })}
              </div>

              <div className="flex flex-col gap-2.5 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] px-3.5 py-2.5 text-xs text-[var(--ink-muted)] sm:flex-row sm:items-center sm:justify-between">
                <div className="flex flex-wrap items-center gap-2">
                  <Palette className="h-3.5 w-3.5 shrink-0 text-[var(--amber-500)]" aria-hidden="true" />
                  <span>Papel claro · {profile?.company_name || "Informe a razão social no perfil"}</span>
                  {[branding.primary_color, branding.accent_color, branding.highlight_color].map((color, index) => (
                    <span key={index} className="size-4 rounded-full border" aria-hidden="true" style={{ backgroundColor: color }} />
                  ))}
                  {!profile?.logo_url && branding.show_company_logo && (
                    <span>Logotipo ausente. O PDF sairá sem imagem.</span>
                  )}
                  {profile?.logo_url && branding.show_company_logo && (
                    <Badge variant="emerald" className="text-[10px]">
                      Logo ativa
                    </Badge>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-3 shrink-0">
                  <Link
                    id="link-proposal-edit-branding"
                    href="/perfil"
                    className="app-focus inline-flex min-h-11 items-center rounded font-semibold text-[var(--ink)] underline underline-offset-2 hover:text-[var(--amber-700)] sm:min-h-9"
                  >
                    Personalizar no Perfil Técnico →
                  </Link>
                  <Link
                    href="/politica-de-dados?secao=conformidade"
                    className="app-focus inline-flex min-h-11 items-center gap-1 rounded font-medium text-[var(--ink-muted)] hover:text-[var(--ink)] sm:min-h-9"
                  >
                    <Scale className="h-3 w-3" aria-hidden="true" />
                    Normas
                  </Link>
                </div>
              </div>
            </CardContent>
          </Card>

          {!analysis.partial_budget && (
          <Card className="border-[var(--border)] shadow-xs">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <CreditCard className="h-4 w-4 text-[var(--amber-500)]" aria-hidden="true" />
                    Simulação de financiamento
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Somente o prazo escolhido entra no PDF. Comparativo entre parcela mensal e economia estimada ({formatCurrencyBRL(analysis.avg_monthly_savings_brl)}/mês).
                  </CardDescription>
                </div>
                <Badge variant="emerald" className="font-sans text-xs tabular-nums">
                  À vista: {formatCurrencyBRL(analysis.cash_price_brl)}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="p-5 space-y-4">
              <div
                tabIndex={0}
                role="region"
                aria-label="Tabela de simulação de financiamento"
                className="app-focus overflow-x-auto rounded"
              >
                <table className="w-full text-left border-collapse text-xs sm:text-sm">
                  <caption className="sr-only">Opções de financiamento comparadas à economia mensal estimada</caption>
                  <thead>
                    <tr className="border-b border-[var(--border)] text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                      <th scope="col" className="py-2 pr-3">Prazo / Taxa</th>
                      <th scope="col" className="py-2 px-3 text-right">Parcela Estimada</th>
                      <th scope="col" className="py-2 pl-3 text-right">Saldo Mensal vs. Economia</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)] font-mono tabular-nums">
                    {analysis.financing_options.map((opt) => (
                      <tr key={opt.months} className="hover:bg-[var(--surface-subtle)]">
                        <th scope="row" className="py-2.5 pr-3 font-sans font-bold text-[var(--ink)]">
                          {opt.months}x{" "}
                          <span className="font-mono font-normal text-[var(--ink-muted)]">
                            ({formatNumberBR(opt.monthly_rate_pct, 2)}% a.m.)
                          </span>
                        </th>
                        <td className="py-2.5 px-3 text-right font-bold text-[var(--ink)]">
                          {formatCurrencyBRL(opt.installment_brl)}
                        </td>
                        <td
                          className={cn(
                            "py-2.5 pl-3 text-right font-bold",
                            opt.monthly_net_delta_brl >= 0 ? "text-[var(--success-text)]" : "text-[var(--ink-muted)]",
                          )}
                        >
                          {opt.monthly_net_delta_brl >= 0 ? "+" : ""}
                          {formatCurrencyBRL(opt.monthly_net_delta_brl)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

            </CardContent>
          </Card>)}
        </div>
      )}

      {/* ==================== VISÃO 2: GRÁFICOS, FLUXO 25 ANOS & ESCOPO ==================== */}
      {activeSection === "analysis" && (
        <div
          id="tabpanel-proposal-analysis"
          role="tabpanel"
          aria-labelledby="subtab-proposal-analysis"
          className="space-y-5"
        >
          {/* Gráfico 1: Consumo vs Geração Mensal (Largura Total) */}
          <Card className="border-[var(--border)] shadow-xs">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <BarChart3 className="h-4 w-4 text-[var(--amber-500)] shrink-0" aria-hidden="true" />
                    Consumo vs. Geração Estimada (12 Meses)
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Consumo médio {formatNumberBR(analysis.avg_monthly_consumption_kwh, 0)} kWh vs. geração{" "}
                    {formatNumberBR(analysis.avg_monthly_generation_kwh, 0)} kWh/mês
                  </CardDescription>
                </div>
                <Badge variant="outline" className="font-mono text-xs whitespace-nowrap shrink-0 bg-[var(--surface-subtle)]">
                  {formatNumberBR(analysis.annual_generation_year1_kwh, 0)} kWh/ano
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="p-5 space-y-3">
              <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--ink-muted)]">
                <span className="inline-flex items-center gap-1.5 font-semibold">
                  <span aria-hidden="true" className="h-2.5 w-2.5 rounded-xs bg-[var(--navy-950)]" />
                  Consumo (kWh)
                </span>
                <span className="inline-flex items-center gap-1.5 font-semibold">
                  <span aria-hidden="true" className="h-2.5 w-2.5 rounded-xs bg-[var(--amber-500)]" />
                  Geração Estimada (kWh)
                </span>
              </div>

              <div
                role="img"
                aria-label={`Gráfico mensal de 12 meses: consumo médio ${formatNumberBR(analysis.avg_monthly_consumption_kwh, 0)} kWh e geração média ${formatNumberBR(analysis.avg_monthly_generation_kwh, 0)} kWh (${formatNumberBR(analysis.annual_generation_year1_kwh, 0)} kWh/ano)`}
                className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4"
              >
                <div aria-hidden="true" className="h-44 flex items-end gap-2">
                  {analysis.monthly_comparison.map((m, idx) => {
                    const consPct = Math.max((m.consumption_kwh / maxEnergy) * 100, 4);
                    const genPct = Math.max((m.generation_kwh / maxEnergy) * 100, 4);
                    return (
                      <div
                        key={`${m.month}-${idx}`}
                        className="flex-1 flex flex-col items-center h-full justify-end"
                      >
                        <div className="w-full h-full flex items-end justify-center gap-1">
                          <div
                            title={`${m.month} — Consumo: ${m.consumption_kwh} kWh`}
                            className="flex-1 max-w-[16px] rounded-t-sm bg-[var(--navy-950)] transition-[height] duration-[var(--duration-fast)] ease-[var(--ease-smooth-out)] motion-reduce:transition-none"
                            style={{ height: `${consPct}%` }}
                          />
                          <div
                            title={`${m.month} — Geração: ${m.generation_kwh} kWh`}
                            className="flex-1 max-w-[16px] rounded-t-sm bg-[var(--amber-500)] transition-[height] duration-[var(--duration-fast)] ease-[var(--ease-smooth-out)] motion-reduce:transition-none"
                            style={{ height: `${genPct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
                <div aria-hidden="true" className="mt-2 flex gap-2">
                  {analysis.monthly_comparison.map((m, idx) => (
                    <div
                      key={`lbl-${m.month}-${idx}`}
                      className="flex-1 text-center text-[10px] font-bold text-[var(--ink-muted)]"
                    >
                      {m.month.split("/")[0]}
                    </div>
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>

          {analysis.partial_budget ? (
            <p className="rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4 text-sm text-[var(--warning-text)]">
              Complete os preços em Equipamentos para calcular o retorno e o fluxo de caixa.
            </p>
          ) : (<>
          <Card className="border-[var(--border)] shadow-xs">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <TrendingUp className="h-4 w-4 text-[var(--success-text)] shrink-0" aria-hidden="true" />
                    Curva de Retorno Acumulado (25 Anos)
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Fluxo acumulado simples vs. descontado (TMA {formatNumberBR(analysis.discount_rate_annual_pct, 0)}% a.a.)
                  </CardDescription>
                </div>
                <Badge variant="emerald" className="whitespace-nowrap shrink-0">
                  Payback {analysis.simple_payback_label}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="p-5 space-y-3">
              <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--ink-muted)]">
                <span className="inline-flex items-center gap-1.5 font-semibold">
                  <span aria-hidden="true" className="h-0.5 w-4 bg-[var(--success)]" />
                  Acumulado Simples
                </span>
                <span className="inline-flex items-center gap-1.5 font-semibold">
                  <span aria-hidden="true" className="h-0.5 w-4 border-t-2 border-dashed border-[var(--navy-950)]" />
                  Acumulado Descontado
                </span>
              </div>

              <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
                <svg
                  role="img"
                  aria-label={`Curva de retorno acumulado em 25 anos com payback simples estimado de ${analysis.simple_payback_label}. Valores tabulados abaixo.`}
                  viewBox={`0 0 ${svgW} ${svgH}`}
                  className="w-full h-48 overflow-visible"
                >
                  <line
                    x1={padL}
                    y1={toY(maxCf / 2)}
                    x2={svgW - padR}
                    y2={toY(maxCf / 2)}
                    stroke="var(--border)"
                    strokeWidth="1"
                  />
                  <text x={padL - 8} y={toY(maxCf / 2) + 3} textAnchor="end" fontSize="10" fill="var(--ink-subtle)">
                    {`R$ ${Math.round(maxCf / 2000)}k`}
                  </text>

                  <line
                    x1={padL}
                    y1={zeroY}
                    x2={svgW - padR}
                    y2={zeroY}
                    stroke="var(--line)"
                    strokeWidth="1"
                    strokeDasharray="4 3"
                  />
                  <text x={padL - 8} y={zeroY + 3} textAnchor="end" fontSize="10" fontWeight="600" fill="var(--ink-muted)">
                    R$ 0
                  </text>
                  <text x={padL - 8} y={padT + 8} textAnchor="end" fontSize="10" fontWeight="600" fill="var(--success-text)">
                    {`R$ ${Math.round(maxCf / 1000)}k`}
                  </text>
                  {svgH - padB - zeroY > 14 && (
                    <text x={padL - 8} y={svgH - padB + 4} textAnchor="end" fontSize="10" fill="var(--danger-text)">
                      {`-R$ ${Math.round(Math.abs(minCf) / 1000)}k`}
                    </text>
                  )}

                  <path d={discPath} fill="none" stroke="var(--navy-950)" strokeWidth="1.8" strokeDasharray="5 4" />
                  <path d={simplePath} fill="none" stroke="var(--success)" strokeWidth="2.8" />

                  {analysis.simple_payback_years != null && analysis.simple_payback_years > 0 && analysis.simple_payback_years < 25 && (
                    <g>
                      <circle
                        cx={toX(analysis.simple_payback_years)}
                        cy={zeroY}
                        r="5"
                        fill="var(--amber-500)"
                        stroke="var(--navy-950)"
                        strokeWidth="1.5"
                      />
                    </g>
                  )}

                  {[0, 5, 10, 15, 20, 25].map((yr) => (
                    <text
                      key={yr}
                      x={toX(yr)}
                      y={svgH - 6}
                      textAnchor="middle"
                      fontSize="10"
                      fill="var(--ink-muted)"
                    >
                      Ano {yr}
                    </text>
                  ))}
                </svg>
              </div>
            </CardContent>
          </Card>

          {/* Tabela Resumida de Fluxo de Caixa (25 anos) */}
          <Card className="border-[var(--border)] shadow-xs">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="text-base">Fluxo de Caixa Projetado — 25 Anos (Lei 14.300)</CardTitle>
              <CardDescription className="text-xs">
                {analysis.zero_export ? "Grid Zero sem injeção ou créditos" : "Escalonamento Fio B (" + analysis.fio_b_share_pct + "% da tarifa)"}, degradação 0,55%/ano, O&amp;M 0,4%/ano e inflação energética de {formatNumberBR(analysis.energy_inflation_annual_pct, 1)}% a.a.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-4 sm:p-5">
              <div
                tabIndex={0}
                role="region"
                aria-label="Tabela de fluxo de caixa projetado para 25 anos"
                className="app-focus overflow-x-auto rounded"
              >
                <table className="w-full text-left border-collapse text-xs">
                  <caption className="sr-only">Fluxo de caixa projetado em marcos de 1 a 25 anos</caption>
                  <thead>
                    <tr className="border-b border-[var(--border)] text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                      <th scope="col" className="py-2 pr-3">Período</th>
                      <th scope="col" className="py-2 px-2 text-center">Fio B</th>
                      <th scope="col" className="py-2 px-2 text-right">Geração</th>
                      <th scope="col" className="py-2 px-2 text-right">Tarifa</th>
                      <th scope="col" className="py-2 px-2 text-right">Economia/Ano</th>
                      <th scope="col" className="py-2 px-2 text-right">Acum. Simples</th>
                      <th scope="col" className="py-2 pl-2 text-right">Acum. Desc.</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)] font-mono tabular-nums">
                    {analysis.cash_flow_25y
                      .filter((row) => MILESTONE_YEARS.has(row.year_index))
                      .map((row) => (
                        <tr
                          key={row.year_index}
                          className={cn(
                            row.year_index === 25 ? "bg-[var(--success-bg)]/60 font-bold" : "hover:bg-[var(--surface-subtle)]",
                          )}
                        >
                          <th scope="row" className="py-2.5 pr-3 font-sans font-semibold text-[var(--ink)] whitespace-nowrap">
                            Ano {row.year_index}{" "}
                            <span className="text-[11px] font-normal text-[var(--ink-muted)]">
                              ({row.calendar_year})
                            </span>
                          </th>
                          <td className="py-2.5 px-2 text-center text-[var(--ink-muted)]">
                            {row.fio_b_transition_pct}%
                          </td>
                          <td className="py-2.5 px-2 text-right text-[var(--ink)]">
                            {formatNumberBR(row.generation_kwh, 0)}
                          </td>
                          <td className="py-2.5 px-2 text-right text-[var(--ink)]">
                            {formatCurrencyBRL(row.tariff_brl_kwh)}
                          </td>
                          <td className="py-2.5 px-2 text-right font-semibold text-[var(--success-text)]">
                            {formatCurrencyBRL(row.annual_savings_brl)}
                          </td>
                          <td
                            className={cn(
                              "py-2.5 px-2 text-right font-bold",
                              row.cumulative_simple_brl >= 0 ? "text-[var(--success-text)]" : "text-[var(--danger)]",
                            )}
                          >
                            {formatCurrencyBRL(row.cumulative_simple_brl)}
                          </td>
                          <td
                            className={cn(
                              "py-2.5 pl-2 text-right",
                              row.cumulative_discounted_brl >= 0
                                ? "text-[var(--success-text)] font-semibold"
                                : "text-[var(--ink-muted)]",
                            )}
                          >
                            {formatCurrencyBRL(row.cumulative_discounted_brl)}
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>

          </>)}
          {/* Escopo Técnico da Proposta */}
          <Card className="border-[var(--border)] shadow-xs">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="text-base">Escopo Técnico, Equipamentos e Garantias</CardTitle>
              <CardDescription className="text-xs">
                A simulação usa os dados de Equipamentos. A oferta exige modelos verificados e garantia do fabricante.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-4 sm:p-5">
              <div
                tabIndex={0}
                role="region"
                aria-label="Tabela de escopo técnico, equipamentos e garantias"
                className="app-focus overflow-x-auto rounded"
              >
                <table className="w-full text-left border-collapse text-xs">
                  <caption className="sr-only">Equipamentos e garantias exibidos na proposta comercial</caption>
                  <thead>
                    <tr className="border-b border-[var(--border)] text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                      <th scope="col" className="py-2 pr-3">Item</th>
                      <th scope="col" className="py-2 px-2">Marca / Modelo</th>
                      <th scope="col" className="py-2 px-2 text-center">Qtd.</th>
                      <th scope="col" className="py-2 pl-2">Garantia</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {analysis.equipment_scope.map((eq, idx) => (
                      <tr key={idx} className="hover:bg-[var(--surface-subtle)]">
                        <th scope="row" className="py-2.5 pr-3 font-semibold text-[var(--ink)] whitespace-nowrap">
                          {eq.category}
                        </th>
                        <td className="py-2.5 px-2 text-[var(--ink)]">
                          <span className="font-semibold text-[var(--ink)]">{eq.brand}</span> — {eq.model}
                        </td>
                        <td className="py-2.5 px-2 text-center font-mono font-semibold text-[var(--ink)] whitespace-nowrap">
                          {eq.quantity}
                        </td>
                        <td className="py-2.5 pl-2 font-medium text-[var(--success-text)]">{eq.warranty}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* ==================== VISÃO 3: EDITOR DO DOCUMENTO (A4) ==================== */}
      {activeSection === "editor" && (
        <div
          id="tabpanel-proposal-editor"
          role="tabpanel"
          aria-labelledby="subtab-proposal-editor"
        >
          <ProposalDocumentEditor
            project={project}
            analysis={analysis}
            draft={{
              client_name: clientName,
              installation_address: installationAddress,
              proposal_title: proposalTitle,
              sales_consultant: terms.sales_consultant,
              included_services: terms.included_services,
              exclusions: terms.exclusions,
              price_adjustment: terms.price_adjustment,
              installation_days: terms.installation_days,
              workmanship_months: terms.workmanship_months,
              validity_days: validityDays ? Number(validityDays) : null,
              commercial_notes: commercialNotes,
            }}
            autosave={
              coordinator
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
                    onRetry: () => void flushAllEditorAutosaves(),
                  }
            }
            downloading={downloading}
            disabled={saving || previewing || previewFailed}
            onProjectFieldChange={handleProjectClientFieldChange}
            onProposalFieldChange={handleProposalEditorChange}
            onFlush={flushAllEditorAutosaves}
            onDownloadPdf={handleDownloadPdf}
          />
        </div>
      )}
    </div>
  );
}
