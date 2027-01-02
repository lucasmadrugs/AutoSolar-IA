"use client";

import { EquipmentView, useEquipmentView } from "@/components/library/EquipmentView";

import { ManualModuleFields, moduleSpecs } from "../library/ManualModuleFields";
import { inmetroLabel, isRegistryQuery } from "@/lib/inmetro";

import React, { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Building2,
  Check,
  CheckCircle2,
  Cpu,
  Eye,
  FileCheck2,
  FileText,
  Grid2x2,
  Loader2,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  ShieldCheck,
  Star,
  X,
} from "lucide-react";

import {
  DatasheetPreviewModal,
  equipmentDocToPreviewTarget,
  type DatasheetPreviewTarget,
} from "@/components/sizing/DatasheetPreviewModal";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/components/auth/AuthProvider";
import {
  useSectionAutosave,
  type ProjectAutosaveCoordinator,
} from "@/hooks/useProjectAutosave";
import { SavedConfigurations } from "@/components/library/KitCatalog";
import { BomNav, BomEditor, NewMaterial, Presets } from "./BomEditor";
import { BomSummary } from "./BomSummary";
import type { Configuration, Library } from "@/lib/bom";
import { isVersionConflictError } from "@/lib/projectAutosave";
import {
  bomLibrary,
  previewBom,
  createEquipmentDocument,
  listEquipmentLibrary,
  listMajorSuppliers,
  syncEquipmentSuppliers,
  updateProject,
} from "@/lib/api";
import {
  formatCurrencyBRL,
  formatKwpBR,
  formatNumberBR,
} from "@/lib/formatters";
import {
  type EquipmentCategory,
  type EquipmentDocument,
  type InverterTopologyType,
  type Project,
  type QuickSizingResponse,
  type SupplierInfo,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface CompleteSizingTabProps {
  initialKit?: string | null;
  project: Project;
  onProjectUpdated: (updated: Project, opts?: { fromAutosave?: boolean }) => void;
  onNavigateTab?: (tab: string) => void;
  coordinator?: ProjectAutosaveCoordinator | null;
  onReloadProject?: () => Promise<void>;
}

function getInverterTopologyLabel(type?: string): string {
  if (type === "mlpe") return "MLPE / Otimizado";
  if (type === "micro") return "Microinversor";
  if (type === "hybrid") return "Híbrido";
  return "String";
}

function getInverterTopologyBadgeVariant(
  type?: string,
): "amber" | "navy" | "emerald" | "outline" {
  if (type === "micro") return "amber";
  if (type === "hybrid") return "navy";
  return "outline";
}

function isPhaseCompatibleHint(
  invPhase: string | undefined,
  connType: string,
): boolean {
  if (!invPhase) return true;
  const p = invPhase.toLowerCase();
  const c = connType.toLowerCase();
  if (c.includes("trif")) return true;
  if ((c.includes("bif") || c.includes("mono")) && p.includes("trif"))
    return false;
  return true;
}

export function CompleteSizingTab({
  initialKit,
  project,
  onProjectUpdated,
  onNavigateTab,
  coordinator = null,
  onReloadProject,
}: CompleteSizingTabProps) {
  const { user } = useAuth();
  const canSyncGlobalCatalog = Boolean(
    user?.platform_permissions?.includes("global_catalog:sync"),
  );
  const initialSizing = project.sizing_details;
  const [section, setSection] = useState(1);
  const [config, setConfig] = useState<Configuration | undefined>(
    initialSizing.bom?.config,
  );
  const [bomLib, setBomLib] = useState<Library>();
  const [component, setComponent] = useState(false);
  const [problem, setProblem] = useState("");
  const [manualSpecs, setManualSpecs] = useState<Record<string, number>>({});
  const [price, setPrice] = useState("");
  const [dirty, setDirty] = useState(false);
  const hasUnsavedChanges = dirty || !initialSizing.bom;
  const selectedModuleDocId = config?.module_doc_id;
  const selectedInverterDocId = config?.inverter_doc_id;

  const bomAutosave = useSectionAutosave<Record<string, unknown>>({
    coordinator,
    sectionId: "equipamentos",
    draftEtapa: "equipamentos",
    saveFn: async (payload, opts) => {
      const updated = await updateProject(project.id, payload, {
        ...opts,
        draftMode: true,
      });
      setLiveSizing(updated.sizing_details);
      setDirty(false);
      onProjectUpdated(updated, { fromAutosave: true });
      return updated.versao;
    },
    onReloadSection: async () => {
      if (onReloadProject) await onReloadProject();
    },
    onApplyToDuplicate: async (dupId, snapshot) => {
      await updateProject(dupId, snapshot, {
        versaoBase: 1,
        draftMode: true,
        draftEtapa: "equipamentos",
      });
    },
  });

  async function reload() {
    setBomLib(await bomLibrary());
  }
  function update(next: Configuration) {
    const cloned = { ...next };
    setConfig(cloned);
    setDirty(true);
    setCalculating(true);
    setProblem("");
    setFeedback(null);
    bomAutosave.scheduleSave({ bom: cloned });
  }
  function notify(text: string, error = false) {
    setFeedback({ text, type: error ? "error" : "success" });
  }

  // Biblioteca e Fornecedores
  const [library, setLibrary] = useState<EquipmentDocument[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierInfo[]>([]);
  const [loadingLib, setLoadingLib] = useState(true);
  const [syncingSuppliers, setSyncingSuppliers] = useState(false);

  // Filtros
  const [selectedSupplier, setSelectedSupplier] = useState<string>("ALL");
  const view = useEquipmentView();
  const [moduleSearch, setModuleSearch] = useState("");
  const [moduleBrand, setModuleBrand] = useState("ALL");
  const [modulePopularOnly, setModulePopularOnly] = useState(false);

  const [inverterSearch, setInverterSearch] = useState("");
  const [inverterBrand, setInverterBrand] = useState("ALL");
  const [inverterTypeFilter, setInverterTypeFilter] = useState<
    "ALL" | InverterTopologyType
  >("ALL");
  const [inverterPopularOnly, setInverterPopularOnly] = useState(false);

  // Cálculo ao vivo & persistência
  const [liveSizing, setLiveSizing] =
    useState<QuickSizingResponse>(initialSizing);
  const [calculating, setCalculating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Modal de Averiguação de Datasheet / INMETRO
  const [previewTarget, setPreviewTarget] =
    useState<DatasheetPreviewTarget | null>(null);
  const [previewInitialDoc, setPreviewInitialDoc] = useState<
    "datasheet" | "inmetro"
  >("datasheet");

  // Cadastro rápido de equipamento próprio
  const [showCustomForm, setShowCustomForm] = useState(false);
  const [customCategory, setCustomCategory] =
    useState<EquipmentCategory>("module");
  const [customBrand, setCustomBrand] = useState("");
  const [customModel, setCustomModel] = useState("");

  const [customInmetro, setCustomInmetro] = useState("");
  const [customPowerNumeric, setCustomPowerNumeric] = useState("");
  const [customVocOrMaxDc, setCustomVocOrMaxDc] = useState("");
  const [customInverterType, setCustomInverterType] =
    useState<InverterTopologyType>("string");
  const [customPhase, setCustomPhase] = useState("Monofásico 220V");
  const [customDatasheetFile, setCustomDatasheetFile] = useState<File | null>(
    null,
  );
  const [customInmetroFile, setCustomInmetroFile] = useState<File | null>(null);
  const [creatingCustom, setCreatingCustom] = useState(false);

  useEffect(() => {
    // Não recotar um snapshot salvo ou repetir a abertura de um legado.
    if (!calculating && config) return;
    const controller = new AbortController();
    const timer = setTimeout(
      () => {
        previewBom(project.id, config, controller.signal)
          .then((next) => {
            if (controller.signal.aborted) return;
            setLiveSizing(next);
            if (!config) setConfig(next.bom?.config);
            setProblem("");
          })
          .catch((err) => {
            if (!controller.signal.aborted) setProblem(err.message);
          })
          .finally(() => {
            if (!controller.signal.aborted) setCalculating(false);
          });
      },
      config ? 200 : 0,
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [project.id, config, calculating]);

  useEffect(() => {
    let mounted = true;
    Promise.all([listEquipmentLibrary(), listMajorSuppliers(), bomLibrary()])
      .then(([docs, supList, lib]) => {
        if (!mounted) return;
        setLibrary(docs);
        setBomLib(lib);
        setSuppliers(supList);
      })
      .catch((err) => {
        if (mounted) {
          setFeedback({
            type: "error",
            text:
              err instanceof Error
                ? err.message
                : "Não foi possível carregar a biblioteca de equipamentos.",
          });
        }
      })
      .finally(() => {
        if (mounted) setLoadingLib(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const allModules = useMemo(
    () => library.filter((d) => d.category === "module"),
    [library],
  );
  const allInverters = useMemo(
    () => library.filter((d) => d.category === "inverter"),
    [library],
  );
  const officialPdfCount = useMemo(
    () =>
      library.filter((d) => d.datasheet_source_type === "official_pdf").length,
    [library],
  );
  const moduleBrands = useMemo(
    () => Array.from(new Set(allModules.map((m) => m.brand))).sort(),
    [allModules],
  );
  const inverterBrands = useMemo(
    () => Array.from(new Set(allInverters.map((i) => i.brand))).sort(),
    [allInverters],
  );

  const filteredModules = useMemo(() => {
    const q = moduleSearch.trim().toLowerCase();
    return allModules.filter((doc) => {
      if (bomLib?.archived?.includes(`${doc.category}:${doc.id}`)) return false;
      if (selectedSupplier !== "ALL") {
        const supMatch = (doc.suppliers_json || []).some((s) =>
          s.toLowerCase().includes(selectedSupplier.toLowerCase()),
        );
        if (!supMatch) return false;
      }
      if (moduleBrand !== "ALL" && doc.brand !== moduleBrand) return false;
      if (modulePopularOnly && !doc.is_popular) return false;
      if (q) {
        const hay =
          `${doc.brand} ${doc.model_name} ${doc.power_label} ${doc.inmetro_registry} ${doc.specs_json?.technology || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [
    allModules,
    bomLib,
    selectedSupplier,
    moduleBrand,
    modulePopularOnly,
    moduleSearch,
  ]);

  const filteredInverters = useMemo(() => {
    const q = inverterSearch.trim().toLowerCase();
    return allInverters.filter((doc) => {
      if (bomLib?.archived?.includes(`${doc.category}:${doc.id}`)) return false;
      if (selectedSupplier !== "ALL") {
        const supMatch = (doc.suppliers_json || []).some((s) =>
          s.toLowerCase().includes(selectedSupplier.toLowerCase()),
        );
        if (!supMatch) return false;
      }
      if (inverterBrand !== "ALL" && doc.brand !== inverterBrand) return false;
      if (inverterPopularOnly && !doc.is_popular) return false;
      if (inverterTypeFilter !== "ALL") {
        const t = (doc.specs_json?.inverter_type || "string").toString();
        if (t !== inverterTypeFilter) return false;
      }
      if (q) {
        const hay =
          `${doc.brand} ${doc.model_name} ${doc.power_label} ${doc.inmetro_registry} ${doc.specs_json?.phase || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [
    allInverters,
    bomLib,
    selectedSupplier,
    inverterBrand,
    inverterPopularOnly,
    inverterTypeFilter,
    inverterSearch,
  ]);

  const activeModuleId =
    liveSizing.selected_module_doc_id || selectedModuleDocId;
  const activeModuleDoc = activeModuleId
    ? allModules.find((m) => m.id === activeModuleId) || null
    : null;

  const activeInverterId =
    liveSizing.selected_inverter_doc_id || selectedInverterDocId;
  const activeInverterDoc = activeInverterId
    ? allInverters.find((i) => i.id === activeInverterId) || null
    : null;

  async function handleSyncSuppliers() {
    setSyncingSuppliers(true);
    setFeedback(null);
    try {
      const res = await syncEquipmentSuppliers();
      setSuppliers(res.suppliers);
      const updatedDocs = await listEquipmentLibrary();
      setLibrary(updatedDocs);
      await reload();
      const lines = { ...config?.lines };
      for (const [key, line] of Object.entries(lines)) {
        if (
          line.preco_unitario ===
          initialSizing.bom?.config.lines?.[key]?.preco_unitario
        ) {
          lines[key] = { ...line, preco_unitario: undefined };
        }
      }
      update({ ...config, lines });
      setFeedback({
        type: "success",
        text: `Catálogo sincronizado: ${res.total_synced} equipamentos (${res.official_datasheets_count} datasheets oficiais PDF de ${res.suppliers_count} distribuidores).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text:
          err instanceof Error
            ? err.message
            : "Erro ao sincronizar fornecedores.",
      });
    } finally {
      setSyncingSuppliers(false);
    }
  }

  function selectDocument(
    doc: EquipmentDocument | null,
    section: number,
    unitPrice?: string,
  ) {
    const values = { ...config?.values };
    for (const [name, field] of Object.entries(bomLib?.fields || {})) {
      if (field.section === section && name !== "modules") delete values[name];
    }
    const lines = { ...config?.lines };
    if (doc && unitPrice)
      lines[doc.category + ":" + doc.id] = {
        preco_unitario: Number(unitPrice),
      };
    update({
      ...config,
      kit_id: undefined,
      values,
      lines,
      ...(section === 1
        ? { module_doc_id: doc?.id }
        : { inverter_doc_id: doc?.id ?? null, inverters: [] }),
    });
  }
  function handleSelectModule(doc: EquipmentDocument) {
    selectDocument(doc, 1);
  }
  function handleSelectInverter(doc: EquipmentDocument) {
    selectDocument(doc, 2);
  }

  function openEquipmentPreview(
    doc: EquipmentDocument,
    tab: "datasheet" | "inmetro" = "datasheet",
  ) {
    setPreviewInitialDoc(tab);
    setPreviewTarget(equipmentDocToPreviewTarget(doc));
  }

  function openSelectedSummaryPreview(
    kind: "module" | "inverter",
    tab: "datasheet" | "inmetro",
  ) {
    if (kind === "module") {
      if (activeModuleDoc) {
        openEquipmentPreview(activeModuleDoc, tab);
        return;
      }
      setPreviewInitialDoc(tab);
      setPreviewTarget({
        title: liveSizing.module_model,
        brand: liveSizing.module_brand,
        powerLabel: `${liveSizing.module_power_wp} Wp`,
        category: "module",
        inmetroRegistry: liveSizing.module_inmetro_registry,
        datasheetUrl: liveSizing.module_datasheet_url,
        inmetroUrl: liveSizing.module_inmetro_url,
        sourceType: "official_pdf",
        specs: {
          voc_v: liveSizing.module_voc_v,
          vmpp_v: liveSizing.module_vmpp_v,
          isc_a: liveSizing.module_isc_a,
          imp_a: liveSizing.module_imp_a,
          efficiency_pct: liveSizing.module_efficiency_pct,
        },
      });
    } else {
      if (activeInverterDoc) {
        openEquipmentPreview(activeInverterDoc, tab);
        return;
      }
      setPreviewInitialDoc(tab);
      setPreviewTarget({
        title: liveSizing.inverter_model,
        brand: liveSizing.inverter_brand,
        powerLabel: `${formatNumberBR(liveSizing.inverter_unit_power_kw || liveSizing.inverter_power_kw, 1)} kW`,
        category: "inverter",
        inmetroRegistry: liveSizing.inverter_inmetro_registry,
        datasheetUrl: liveSizing.inverter_datasheet_url,
        inmetroUrl: liveSizing.inverter_inmetro_url,
        sourceType: "official_pdf",
        specs: {
          power_kw:
            liveSizing.inverter_unit_power_kw || liveSizing.inverter_power_kw,
          phase: liveSizing.inverter_phase,
          mppt_count: liveSizing.inverter_mppt_count,
          max_dc_voltage_v: liveSizing.inverter_max_dc_v,
        },
      });
    }
  }

  async function handleSaveSizingToProject() {
    setSaving(true);
    setFeedback(null);
    try {
      const updated = await updateProject(
        project.id,
        { bom: config },
        { versaoBase: coordinator?.getVersao(), draftEtapa: "equipamentos" },
      );
      bomAutosave.cancelPending();
      coordinator?.syncServerVersion(updated.versao, {
        section: "equipamentos",
        broadcast: true,
        markSaved: true,
      });
      setLiveSizing(updated.sizing_details);
      setConfig(updated.sizing_details.bom?.config);
      setDirty(false);
      onProjectUpdated(updated);
      setFeedback({
        type: "success",
        text: `Equipamentos aplicados ao projeto ${updated.code}! Proposta, diagramas e datasheets do dossiê atualizados.`,
      });
    } catch (err) {
      if (isVersionConflictError(err) && coordinator) {
        coordinator.reportConflict({
          sectionId: "equipamentos",
          conflict: err.conflict,
          localSnapshot: { bom: config },
          onApplyResolved: async (merged, targetVersion) => {
            const updated = await updateProject(project.id, merged, {
              versaoBase: targetVersion,
              draftEtapa: "equipamentos",
            });
            bomAutosave.cancelPending();
            coordinator.clearConflict();
            coordinator.syncServerVersion(updated.versao, {
              section: "equipamentos",
              broadcast: true,
              markSaved: true,
            });
            setLiveSizing(updated.sizing_details);
            setConfig(updated.sizing_details.bom?.config);
            setDirty(false);
            onProjectUpdated(updated);
          },
          onReloadSection: async () => {
            bomAutosave.cancelPending();
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
          },
          onApplyToDuplicate: async (dupId) => {
            await updateProject(dupId, { bom: config }, {
              versaoBase: 1,
              draftMode: true,
              draftEtapa: "equipamentos",
            });
            coordinator.clearConflict();
          },
        });
        return;
      }
      setFeedback({
        type: "error",
        text:
          err instanceof Error
            ? err.message
            : "Erro ao salvar alterações no projeto.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateCustomEquipment(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!customBrand.trim() || !customModel.trim()) {
      setFeedback({
        type: "error",
        text: "Informe fabricante e modelo para cadastrar.",
      });
      return;
    }
    setCreatingCustom(true);
    setFeedback(null);
    try {
      const numVal = Number.parseFloat(customPowerNumeric.replace(",", "."));
      const secVal = Number.parseFloat(customVocOrMaxDc.replace(",", "."));
      if (
        !Number.isFinite(numVal) ||
        numVal <= 0 ||
        (customCategory === "inverter" && (!Number.isFinite(secVal) || secVal <= 0))
      )
        throw new Error("Informe potência e tensão da ficha.");
      const specsJson =
        customCategory === "module"
          ? moduleSpecs(e.currentTarget, numVal)
          : {
              power_kw: numVal,
              max_dc_voltage_v: secVal,
              inverter_type: customInverterType,
              phase: customPhase,
              voltage_v: Number(customPhase.match(/\d+/)?.[0]),
              ...manualSpecs,
            };

      const created = await createEquipmentDocument({
        category: customCategory,
        brand: customBrand.trim(),
        model_name: customModel.trim(),
        power_label:
          customCategory === "module"
            ? `${customPowerNumeric} Wp`
            : `${customPowerNumeric} kW`,
        inmetro_registry: customInmetro.trim(),
        datasheet_file: customDatasheetFile,
        inmetro_file: customInmetroFile,
        specs_json: specsJson,
      });

      const refreshed = await listEquipmentLibrary();
      setLibrary(refreshed);
      const target = created.category === "module" ? 1 : 2;
      setSection(target);
      selectDocument(created, target, price);
      setManualSpecs({});
      setPrice("");
      setShowCustomForm(false);
      setCustomBrand("");
      setCustomModel("");

      setCustomInmetro("");
      setCustomDatasheetFile(null);
      setCustomInmetroFile(null);
      setFeedback({
        type: "success",
        text: `Equipamento "${created.model_name}" cadastrado e selecionado neste projeto!`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text:
          err instanceof Error ? err.message : "Erro ao cadastrar equipamento.",
      });
    } finally {
      setCreatingCustom(false);
    }
  }

  const bom = liveSizing.bom;
  const editor =
    bomLib && bom && config
      ? {
          section,
          library: bomLib,
          bom,
          config,
          update,
          reload,
          notify,
          pending: calculating || saving || !!problem,
        }
      : null;
  const blocked =
    !!problem || !editor || bom?.alerts.some((a) => a.level === "error");
  return (
    <div
      id="complete-sizing-tab"
      className="min-w-0 space-y-5 [overflow-wrap:anywhere]"
    >
      {problem && (
        <p
          role="alert"
          className="rounded-lg bg-[var(--danger-bg)] p-3 text-sm text-[var(--danger-text)]"
        >
          {problem}
        </p>
      )}
      {feedback && (
        <div
          id="complete-sizing-feedback"
          role={feedback.type === "error" ? "alert" : "status"}
          aria-live={feedback.type === "error" ? "assertive" : "polite"}
          className={cn(
            "flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-xs font-semibold",
            feedback.type === "success"
              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
              : "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
          )}
        >
          <div className="flex items-start gap-2">
            {feedback.type === "success" ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--success-text)]" aria-hidden="true" />
            ) : (
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--danger)]" aria-hidden="true" />
            )}
            <span>{feedback.text}</span>
          </div>
          <button
            type="button"
            aria-label="Fechar aviso"
            onClick={() => setFeedback(null)}
            className="app-focus -mr-2 -mt-2 grid min-h-11 min-w-11 shrink-0 cursor-pointer place-items-center rounded-md opacity-75 hover:opacity-100"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      )}

      {/* 1. Cartão Principal: Kit Selecionado + Saúde Técnica + Aplicar */}
      <Card
        id="card-complete-sizing-summary"
        className="border-[var(--border)] shadow-xs"
      >
        <CardHeader className="pb-3 border-b border-[var(--border)]">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-sans text-base font-bold leading-snug tracking-[-0.02em] text-[var(--ink)]">
                  Kit Fotovoltaico Selecionado
                </h2>
                {calculating && (
                  <span role="status" className="inline-flex items-center">
                    <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-500)]" aria-hidden="true" />
                    <span className="sr-only">Recalculando…</span>
                  </span>
                )}
                {hasUnsavedChanges ? (
                  <Badge variant="amber" className="text-[10px]">
                    {dirty ? "Alterações pendentes" : "Recomendação inicial"}
                  </Badge>
                ) : (
                  <Badge variant="emerald" className="text-[10px]">
                    Aplicado no projeto
                  </Badge>
                )}
              </div>
              <CardDescription className="text-xs mt-0.5">
                <strong className="font-mono text-[var(--ink)]">
                  {formatKwpBR(liveSizing.system_power_kwp)} kWp
                </strong>{" "}
                ·{" "}
                {formatNumberBR(liveSizing.estimated_monthly_generation_kwh, 0)}{" "}
                kWh/mês · Economia{" "}
                <strong className="font-mono text-[var(--success-text)]">
                  {formatCurrencyBRL(liveSizing.estimated_monthly_savings_brl)}
                  /mês
                </strong>
              </CardDescription>
            </div>

            <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto [&>button]:grow">
              {editor && (
                <SavedConfigurations
                  project_id={project.id}
                  target={liveSizing.system_power_kwp}
                  connection={project.connection_type}
                  presets={(close) => <Presets {...editor} close={close} />}
                  config={config}
                  current={liveSizing}
                  blocked={!!blocked}
                  pending={calculating || saving}
                  dirty={dirty}
                  initialKit={initialKit}
                  load={(next, name) => {
                    setLiveSizing(next);
                    setConfig(next.bom?.config);
                    setDirty(true);
                    setProblem("");
                    setShowCustomForm(false);
                    setSection(1);
                    notify(
                      `Kit “${name}” carregado na prévia. Confira os alertas e aplique para atualizar o projeto.`,
                    );
                  }}
                />
              )}
              <Button
                id="btn-save-complete-sizing"
                type="button"
                size="sm"
                disabled={saving || calculating || blocked}
                onClick={handleSaveSizingToProject}
                className={cn(
                  "h-auto min-h-11 max-w-full shrink-0 whitespace-normal py-2 text-center font-bold transition-colors duration-[var(--duration-quick)] sm:min-h-9",
                  hasUnsavedChanges
                    ? "bg-[var(--amber-500)] text-[var(--ink)] hover:bg-[var(--amber-600)] shadow-xs"
                    : "bg-[var(--navy-950)] text-[var(--surface)] hover:bg-[var(--navy-800)]",
                )}
              >
                {saving ? (
                  <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin" aria-hidden="true" />
                ) : (
                  <Save
                    aria-hidden="true"
                    className={cn(
                      "h-3.5 w-3.5 shrink-0",
                      !hasUnsavedChanges && "text-[var(--amber-500)]",
                    )}
                  />
                )}
                Aplicar no Projeto &amp; Dossiê
              </Button>
            </div>
          </div>
        </CardHeader>

        <CardContent className="p-4 space-y-4">
          {/* Equipamentos ativos lado a lado */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {/* Módulo Ativo */}
            <div className="flex flex-col justify-between gap-2.5 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                    <Grid2x2 className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
                    Módulo ({liveSizing.module_count} un.)
                  </span>
                  <Badge
                    variant="outline"
                    className="font-mono text-[10px] bg-[var(--surface)]"
                  >
                    {liveSizing.module_power_wp} Wp
                  </Badge>
                </div>
                <p
                  id="selected-module-title"
                  className="mt-1.5 text-sm font-bold text-[var(--ink)] leading-snug"
                >
                  {liveSizing.module_model}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border)]/70">
                <Button
                  id="btn-inspect-selected-module-datasheet"
                  type="button"
                  size="sm"
                  variant="outline"
                  aria-label={`Datasheet PDF do módulo ${liveSizing.module_model}`}
                  disabled={
                    !liveSizing.module_datasheet_url &&
                    !activeModuleDoc?.datasheet_url
                  }
                  onClick={() =>
                    openSelectedSummaryPreview("module", "datasheet")
                  }
                  className="min-h-11 bg-[var(--surface)] text-[11px] sm:min-h-9"
                >
                  <Eye className="h-3 w-3 text-[var(--amber-500)]" aria-hidden="true" />
                  Datasheet PDF
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  disabled={
                    !liveSizing.module_inmetro_url &&
                    !activeModuleDoc?.inmetro_url
                  }
                  onClick={() =>
                    openSelectedSummaryPreview("module", "inmetro")
                  }
                  className="h-auto min-h-11 max-w-full whitespace-normal py-1 text-left text-[11px] text-[var(--success-text)] sm:min-h-9"
                >
                  <ShieldCheck className="h-3 w-3 shrink-0" aria-hidden="true" />
                  {(liveSizing.module_inmetro_url || activeModuleDoc?.inmetro_url)
                    ? inmetroLabel(liveSizing.module_inmetro_url || activeModuleDoc?.inmetro_url)
                    : liveSizing.module_inmetro_registry
                      ? "INMETRO"
                      : "INMETRO a verificar"}
                </Button>
              </div>
            </div>

            {/* Inversor Ativo */}
            <div className="flex flex-col justify-between gap-2.5 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                    <Cpu className="h-3.5 w-3.5 text-[var(--ink)]" aria-hidden="true" />
                    Inversor ({liveSizing.inverter_quantity || 1} un.)
                  </span>
                  <Badge
                    variant={getInverterTopologyBadgeVariant(
                      liveSizing.inverter_type,
                    )}
                    className="text-[10px]"
                  >
                    {getInverterTopologyLabel(liveSizing.inverter_type)} ·{" "}
                    {formatNumberBR(liveSizing.inverter_power_kw, 1)} kW
                  </Badge>
                </div>
                <p
                  id="selected-inverter-title"
                  className="mt-1.5 text-sm font-bold text-[var(--ink)] leading-snug"
                >
                  {liveSizing.inverter_model}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border)]/70">
                <Button
                  id="btn-inspect-selected-inverter-datasheet"
                  type="button"
                  size="sm"
                  variant="outline"
                  aria-label={`Datasheet PDF do inversor ${liveSizing.inverter_model}`}
                  disabled={
                    !liveSizing.inverter_datasheet_url &&
                    !activeInverterDoc?.datasheet_url
                  }
                  onClick={() =>
                    openSelectedSummaryPreview("inverter", "datasheet")
                  }
                  className="min-h-11 bg-[var(--surface)] text-[11px] sm:min-h-9"
                >
                  <Eye className="h-3 w-3 text-[var(--amber-500)]" aria-hidden="true" />
                  Datasheet PDF
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  disabled={
                    !liveSizing.inverter_inmetro_url &&
                    !activeInverterDoc?.inmetro_url
                  }
                  onClick={() =>
                    openSelectedSummaryPreview("inverter", "inmetro")
                  }
                  className="h-auto min-h-11 max-w-full whitespace-normal py-1 text-left text-[11px] text-[var(--success-text)] sm:min-h-9"
                >
                  <ShieldCheck className="h-3 w-3 shrink-0" aria-hidden="true" />
                  {isRegistryQuery(liveSizing.inverter_inmetro_url || activeInverterDoc?.inmetro_url)
                    ? "Consulta INMETRO"
                    : bom?.values.inmetro || "INMETRO"}
                </Button>
              </div>
            </div>
          </div>

          <BomSummary s={liveSizing} />
          {onNavigateTab && (
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--ink-muted)] pt-0.5">
              <span>
                Fichas vinculadas e lista de materiais serão incluídas no
                dossiê.
              </span>
              <button
                type="button"
                onClick={() => onNavigateTab("homologacao")}
                className="app-focus inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1 rounded px-2 font-bold text-[var(--success-text)] hover:underline sm:min-h-9"
              >
                <FileCheck2 className="h-3.5 w-3.5" aria-hidden="true" />
                Ver no Dossiê →
              </button>
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="min-w-0 border-[var(--border)] shadow-xs">
        <CardHeader className="min-w-0 space-y-3 border-b border-[var(--border)] p-4">
          <BomNav
            section={section}
            onChange={(next) => {
              setSection(next);
              setShowCustomForm(false);
            }}
          />
          <div className="flex flex-wrap items-center justify-end gap-2.5">
            <div className="flex items-center gap-1.5 shrink-0">
              {canSyncGlobalCatalog && (
                <Button
                  id="btn-sync-suppliers"
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={syncingSuppliers || calculating}
                  onClick={handleSyncSuppliers}
                  className="min-h-11 whitespace-nowrap text-xs sm:min-h-9"
                  title={`${officialPdfCount} datasheets oficiais de ${suppliers.length || 10} distribuidores`}
                >
                  {syncingSuppliers ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--amber-500)]" aria-hidden="true" />
                  ) : (
                    <RefreshCw className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
                  )}
                  Sincronizar
                </Button>
              )}
              <Button
                id="btn-open-custom-equipment"
                disabled={bomLib?.can_edit === false}
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  setComponent(section > 2);
                  setCustomCategory(section === 2 ? "inverter" : "module");
                  setManualSpecs({});
                  setCustomPowerNumeric("");
                  setCustomVocOrMaxDc("");
                  setPrice("");
                  setShowCustomForm((v) => !v);
                }}
                className="min-h-11 whitespace-nowrap text-xs sm:min-h-9"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Novo
              </Button>
            </div>
          </div>

          {/* Formulário inline opcional para equipamento próprio */}
          {showCustomForm && section <= 2 && (
            <button
              type="button"
              className="app-focus inline-flex min-h-11 items-center rounded px-2 text-left text-xs font-bold text-[var(--success-text)] sm:min-h-9"
              onClick={() => setComponent(!component)}
            >
              {component
                ? "Cadastrar módulo ou inversor"
                : "Cadastrar outro componente"}
            </button>
          )}
          {showCustomForm && component && editor && (
            <NewMaterial {...editor} close={() => setShowCustomForm(false)} />
          )}
          {showCustomForm && !component && (
            <form
              id="form-custom-equipment"
              onSubmit={handleCreateCustomEquipment}
              className="rounded-xl border border-[var(--amber-500)]/50 bg-[var(--amber-bg)]/40 p-4 space-y-3"
            >
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-bold text-[var(--ink)]">
                  Cadastrar Equipamento Próprio na Biblioteca
                </p>
                <button
                  type="button"
                  onClick={() => setShowCustomForm(false)}
                  className="app-focus inline-flex min-h-11 cursor-pointer items-center rounded px-2 text-xs text-[var(--ink-muted)] hover:text-[var(--ink)] sm:min-h-9"
                >
                  Fechar
                </button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="space-y-1">
                  <Label htmlFor="custom-eq-category" className="text-[11px]">Categoria *</Label>
                  <Select
                    id="custom-eq-category"
                    value={customCategory}
                    onChange={(e) => {
                      const nextCat = e.target.value as EquipmentCategory;
                      setCustomCategory(nextCat);
                      setCustomPowerNumeric("");
                      setManualSpecs({});
                      setCustomVocOrMaxDc("");
                    }}
                  >
                    <option value="module">Módulo FV</option>
                    <option value="inverter">Inversor / Micro / Híbrido</option>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="custom-eq-brand" className="text-[11px]">Fabricante *</Label>
                  <Input
                    id="custom-eq-brand"
                    required
                    value={customBrand}
                    onChange={(e) => setCustomBrand(e.target.value)}
                    placeholder="Ex: Astronergy / Sungrow"
                    className="h-9 text-xs bg-[var(--surface)]"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="custom-eq-model" className="text-[11px]">Modelo / código exato *</Label>
                  <Input
                    id="custom-eq-model"
                    required
                    value={customModel}
                    onChange={(e) => setCustomModel(e.target.value)}
                    placeholder="Código do fabricante"
                    className="h-9 text-xs bg-[var(--surface)]"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="custom-eq-power" className="text-[11px]">
                    {customCategory === "module"
                      ? "Potência (Wp)"
                      : "Potência CA (kW)"}
                  </Label>
                  <Input
                    id="custom-eq-power"
                    type="number"
                    step="any"
                    required
                    min={customCategory === "module" ? 330 : 0.5}
                    max={customCategory === "module" ? 750 : 10000}
                    value={customPowerNumeric}
                    onChange={(e) => {
                      setCustomPowerNumeric(e.target.value);
                    }}
                    className="h-9 font-mono text-xs bg-[var(--surface)]"
                  />
                </div>
                {customCategory === "inverter" && (
                  <label className="space-y-1 text-xs">
                    Máx. CC (V)
                    <Input type="number" step="any" required min="0.1" value={customVocOrMaxDc}
                      onChange={(e) => setCustomVocOrMaxDc(e.target.value)} />
                  </label>
                )}
                <label className="space-y-1 text-xs">
                  Preço unitário (R$)
                  <Input
                    type="number"
                    step="0.0001"
                    min="0"
                    placeholder="Não precificado"
                    value={price}
                    onChange={(e) => setPrice(e.target.value)}
                  />
                </label>
                {customCategory === "module" ? <ManualModuleFields /> : [
                      "mppt_count",
                      "strings_per_mppt",
                      "mppt_min_v",
                      "mppt_max_v",
                      "max_input_current_a",
                      "max_isc",
                    ].map((k) => (
                  <label key={k} className="space-y-1 text-xs">
                    {bomLib?.fields[k]?.label}
                    <Input
                      required
                      type="number"
                      min={bomLib?.fields[k]?.low}
                      max={bomLib?.fields[k]?.high}
                      step={bomLib?.fields[k]?.integer ? 1 : "any"}
                      onChange={(e) =>
                        setManualSpecs({
                          ...manualSpecs,
                          [k]: Number(e.target.value),
                        })
                      }
                    />
                  </label>
                ))}
                {customCategory === "inverter" && (
                  <>
                    <div className="space-y-1">
                      <Label htmlFor="custom-eq-inv-type" className="text-[11px]">Tipo</Label>
                      <Select
                        id="custom-eq-inv-type"
                        value={customInverterType}
                        onChange={(e) =>
                          setCustomInverterType(
                            e.target.value as InverterTopologyType,
                          )
                        }
                      >
                        <option value="string">String</option>
                        <option value="micro">Microinversor</option>
                        <option value="hybrid">Híbrido</option>
                        <option value="mlpe">MLPE / Otimizado</option>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="custom-eq-phase" className="text-[11px]">Fase</Label>
                      <Select
                        id="custom-eq-phase"
                        value={customPhase}
                        onChange={(e) => setCustomPhase(e.target.value)}
                      >
                        <option value="Monofásico 127V">Monofásico 127V</option>
                        <option value="Monofásico 220V">
                          Mono / Bifásico 220V
                        </option>
                        <option value="Trifásico 220V">Trifásico 220V</option>
                        <option value="Trifásico 380V">Trifásico 380V</option>
                        <option value="Trifásico 440V">Trifásico 440V</option>
                      </Select>
                    </div>
                  </>
                )}
                <div className="space-y-1">
                  <Label htmlFor="custom-eq-inmetro" className="text-[11px]">Registro INMETRO</Label>
                  <Input
                    id="custom-eq-inmetro"
                    value={customInmetro}
                    onChange={(e) => setCustomInmetro(e.target.value)}
                    placeholder="Somente registro documentado"
                    className="h-9 font-mono text-xs bg-[var(--surface)]"
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="custom-eq-datasheet-pdf" className="text-[11px]">Datasheet (PDF){customCategory === "module" && " obrigatório"}</Label>
                  <input
                    id="custom-eq-datasheet-pdf"
                    required={customCategory === "module"}
                    type="file"
                    accept="application/pdf"
                    onChange={(e) =>
                      setCustomDatasheetFile(e.target.files?.[0] || null)
                    }
                    className="app-focus block min-h-11 w-full rounded-md py-1.5 text-xs text-[var(--ink-muted)] file:mr-2 file:rounded-md file:border-0 file:bg-[var(--navy-950)] file:px-2.5 file:py-1.5 file:text-xs file:font-semibold file:text-[var(--surface)]"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="custom-eq-inmetro-pdf" className="text-[11px]">
                    Cert. INMETRO (PDF opcional)
                  </Label>
                  <input
                    id="custom-eq-inmetro-pdf"
                    type="file"
                    accept="application/pdf"
                    onChange={(e) =>
                      setCustomInmetroFile(e.target.files?.[0] || null)
                    }
                    className="app-focus block min-h-11 w-full rounded-md py-1.5 text-xs text-[var(--ink-muted)] file:mr-2 file:rounded-md file:border-0 file:bg-[var(--success)] file:px-2.5 file:py-1.5 file:text-xs file:font-semibold file:text-[var(--surface)]"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setShowCustomForm(false)}
                >
                  Cancelar
                </Button>
                <Button type="submit" size="sm" disabled={creatingCustom}>
                  {creatingCustom ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <Save className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  Salvar e Selecionar
                </Button>
              </div>
            </form>
          )}
        </CardHeader>

        <CardContent className="space-y-4 pt-4">
          {bom?.alerts.some((a) => a.level === "error") && (
            <div
              role="alert"
              className="space-y-1 rounded-lg bg-[var(--danger-bg)] p-3 text-xs text-[var(--danger-text)]"
            >
              {bom.alerts
                .filter((a) => a.level === "error")
                .map((a) => (
                  <p key={a.code}>{a.message}</p>
                ))}
            </div>
          )}
          {editor && (
            <BomEditor {...editor} s={liveSizing} inverters={allInverters} />
          )}
          {problem && <p className="text-sm text-[var(--danger-text)]">{problem}</p>}
          {feedback && (
            <p
              className={
                feedback.type === "error"
                  ? "text-xs text-[var(--danger-text)]"
                  : "text-xs text-[var(--success-text)]"
              }
            >
              {feedback.text}
            </p>
          )}
          {/* ==================== SUB-ABA 1: MÓDULOS ==================== */}
          {section === 1 && (
            <div id="section-select-module" className="space-y-4">
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-12">
                <div className="relative sm:col-span-12 2xl:col-span-5">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-subtle)]" aria-hidden="true" />
                  <Input
                    id="search-module-input"
                    aria-label="Buscar módulo por potência ou fabricante"
                    value={moduleSearch}
                    onChange={(e) => setModuleSearch(e.target.value)}
                    placeholder="Buscar módulo (585W, Jinko, Trina...)"
                    className="pl-8 min-h-11 sm:min-h-9 text-xs"
                  />
                </div>
                <div className="sm:col-span-4 2xl:col-span-3">
                  <Select
                    id="filter-module-brand"
                    aria-label="Filtrar módulos por marca"
                    value={moduleBrand}
                    onChange={(e) => setModuleBrand(e.target.value)}
                    className="min-h-11 sm:min-h-9 text-xs"
                  >
                    <option value="ALL">Todas as marcas</option>
                    {moduleBrands.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="sm:col-span-4 2xl:col-span-2">
                  <Select
                    id="filter-supplier-select"
                    value={selectedSupplier}
                    onChange={(e) => setSelectedSupplier(e.target.value)}
                    className="min-h-11 sm:min-h-9 text-xs"
                    aria-label="Filtrar por distribuidor"
                  >
                    <option value="ALL">Todos distribuidores</option>
                    {suppliers.map((sup) => (
                      <option key={sup.id} value={sup.name}>
                        {sup.name}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="sm:col-span-4 2xl:col-span-2">
                  <button
                    id="toggle-popular-modules"
                    type="button"
                    aria-pressed={modulePopularOnly}
                    onClick={() => setModulePopularOnly((v) => !v)}
                    className={cn(
                      "app-focus flex min-h-11 w-full items-center justify-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-center text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer sm:min-h-9",
                      modulePopularOnly
                        ? "border-[var(--amber-500)] bg-[var(--amber-bg)] text-[var(--warning-text)]"
                        : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-muted)] hover:border-[var(--amber-600)]",
                    )}
                  >
                    <Star
                      aria-hidden="true"
                      className={cn(
                        "h-3 w-3 shrink-0",
                        modulePopularOnly && "fill-[var(--amber-500)] text-[var(--amber-600)]",
                      )}
                    />
                    Mais Usados
                  </button>
                </div>
              </div>

              <EquipmentView view={view} />
              {loadingLib ? (
                <div role="status" className="flex items-center justify-center py-10 text-xs text-[var(--ink-muted)] gap-2">
                  <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-600)]" aria-hidden="true" />
                  Carregando módulos...
                </div>
              ) : filteredModules.length === 0 ? (
                <div className="rounded-xl border border-dashed border-[var(--line)] bg-[var(--surface-subtle)] p-6 text-center text-xs text-[var(--ink-muted)]">
                  Nenhum módulo encontrado.{" "}
                  <button
                    type="button"
                    onClick={() => {
                      setModuleSearch("");
                      setModuleBrand("ALL");
                      setModulePopularOnly(false);
                      setSelectedSupplier("ALL");
                    }}
                    className="app-focus inline-flex min-h-11 items-center px-1 font-bold text-[var(--ink)] underline cursor-pointer sm:min-h-9"
                  >
                    Limpar filtros
                  </button>
                </div>
              ) : (
                <div className={cn("@container grid max-h-[60dvh] grid-cols-1 gap-3 overflow-y-auto p-1 sm:max-h-[440px]", view === "grid" && "md:grid-cols-2")}>
                  {filteredModules.map((doc) => {
                    const isSelected = activeModuleId === doc.id;
                    const specs = doc.specs_json || {};
                    return (
                      <div
                        key={doc.id}
                        id={`module-card-${doc.id}`}
                        className={cn(
                          "relative flex min-w-0 flex-col justify-between gap-2.5 rounded-xl border p-3.5 text-left transition-colors duration-[var(--duration-quick)]",
                          view === "list" && "@2xl:flex-row @2xl:items-center",
                          isSelected
                            ? "border-[var(--navy-950)] bg-[var(--amber-bg)]/70 ring-2 ring-[var(--amber-500)]/60"
                            : "border-[var(--border)] bg-[var(--surface)] hover:border-[var(--line)]",
                        )}
                      >
                        <div className="space-y-1.5">
                          <div className="flex items-center justify-between gap-1.5">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <Badge
                                variant="navy"
                                className="font-mono text-[10px]"
                              >
                                {doc.power_label}
                              </Badge>
                              {doc.is_popular && (
                                <Badge variant="amber" className="text-[10px]">
                                  ★ Mais Usado
                                </Badge>
                              )}
                              {doc.datasheet_source_type === "official_pdf" && (
                                <Badge
                                  variant="emerald"
                                  className="text-[10px]"
                                >
                                  PDF Oficial
                                </Badge>
                              )}
                            </div>
                            {isSelected && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-[var(--navy-950)] px-2 py-0.5 text-[10px] font-bold text-[var(--amber-600)]">
                                <Check className="h-3 w-3" aria-hidden="true" />
                                Ativo
                              </span>
                            )}
                          </div>

                          <p className="text-sm font-bold text-[var(--ink)] leading-snug">
                            {doc.model_name}
                          </p>
                          <p className="font-mono text-[11px] text-[var(--ink-muted)]">
                            {doc.brand}
                            {specs.voc_v
                              ? ` · Voc ${formatNumberBR(specs.voc_v, 1)}V`
                              : ""}
                            {specs.efficiency_pct
                              ? ` · Ef. ${formatNumberBR(specs.efficiency_pct, 1)}%`
                              : ""}
                          </p>
                        </div>

                        <div className={cn("flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-2", view === "list" && "@2xl:shrink-0 @2xl:border-0 @2xl:pt-0")}>
                          <div className="relative z-10 flex flex-wrap items-center gap-1.5">
                            {doc.datasheet_url && (
                              <button
                                type="button"
                                aria-label={`Datasheet do módulo ${doc.model_name}`}
                                onClick={() => openEquipmentPreview(doc, "datasheet")}
                                className="app-focus inline-flex min-h-11 items-center gap-1 rounded-md border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] cursor-pointer sm:min-h-9"
                              >
                                <FileText className="h-3 w-3 text-[var(--amber-600)]" aria-hidden="true" />
                                Datasheet
                              </button>
                            )}
                            {doc.inmetro_url && (
                              <button
                                type="button"
                                aria-label={`INMETRO do módulo ${doc.model_name}`}
                                onClick={() => openEquipmentPreview(doc, "inmetro")}
                                className="app-focus inline-flex min-h-11 items-center gap-1 rounded-md border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-semibold text-[var(--success-text)] hover:border-[var(--success)] cursor-pointer sm:min-h-9"
                              >
                                <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                                INMETRO
                              </button>
                            )}
                          </div>
                          <button
                            type="button"
                            aria-pressed={isSelected}
                            aria-label={`${isSelected ? "Selecionado" : "Escolher"} módulo ${doc.model_name} (${doc.power_label})`}
                            onClick={() => handleSelectModule(doc)}
                            className="app-focus inline-flex min-h-11 cursor-pointer items-center rounded-md px-2 text-[11px] font-bold text-[var(--ink)] after:absolute after:inset-0 after:rounded-xl after:content-[''] sm:min-h-9"
                          >
                            {isSelected ? "Selecionado" : "Escolher →"}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* ==================== SUB-ABA 2: INVERSORES ==================== */}
          {section === 2 && (
            <div id="section-select-inverter" className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filtrar inversores por topologia">
                  {(
                    [
                      { id: "ALL", label: "Todos" },
                      { id: "string", label: "String" },
                      { id: "micro", label: "Microinversor" },
                      { id: "hybrid", label: "Híbrido" },
                      { id: "mlpe", label: "MLPE" },
                    ] as const
                  ).map((tab) => (
                    <button
                      key={tab.id}
                      id={`btn-inv-type-${tab.id}`}
                      type="button"
                      aria-pressed={inverterTypeFilter === tab.id}
                      onClick={() => setInverterTypeFilter(tab.id)}
                      className={cn(
                        "app-focus min-h-11 rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer sm:min-h-9",
                        inverterTypeFilter === tab.id
                          ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                          : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:border-[var(--navy-950)]",
                      )}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                <Button
                  id="btn-auto-select-inverter"
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    selectDocument(null, 2);
                  }}
                  className="min-h-11 text-xs sm:min-h-9"
                >
                  <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  Automático
                </Button>
              </div>

              <div className="grid grid-cols-1 gap-2 sm:grid-cols-12">
                <div className="relative sm:col-span-12 2xl:col-span-5">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-subtle)]" aria-hidden="true" />
                  <Input
                    id="search-inverter-input"
                    aria-label="Buscar inversor por fabricante ou modelo"
                    value={inverterSearch}
                    onChange={(e) => setInverterSearch(e.target.value)}
                    placeholder="Buscar inversor (Growatt, Solis, Hoymiles...)"
                    className="pl-8 min-h-11 sm:min-h-9 text-xs"
                  />
                </div>
                <div className="sm:col-span-4 2xl:col-span-3">
                  <Select
                    id="filter-inverter-brand"
                    aria-label="Filtrar inversores por marca"
                    value={inverterBrand}
                    onChange={(e) => setInverterBrand(e.target.value)}
                    className="min-h-11 sm:min-h-9 text-xs"
                  >
                    <option value="ALL">Todas as marcas</option>
                    {inverterBrands.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="sm:col-span-4 2xl:col-span-2">
                  <Select
                    value={selectedSupplier}
                    onChange={(e) => setSelectedSupplier(e.target.value)}
                    className="min-h-11 sm:min-h-9 text-xs"
                    aria-label="Filtrar por distribuidor"
                  >
                    <option value="ALL">Todos distribuidores</option>
                    {suppliers.map((sup) => (
                      <option key={sup.id} value={sup.name}>
                        {sup.name}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="sm:col-span-4 2xl:col-span-2">
                  <button
                    id="toggle-popular-inverters"
                    type="button"
                    aria-pressed={inverterPopularOnly}
                    onClick={() => setInverterPopularOnly((v) => !v)}
                    className={cn(
                      "app-focus flex min-h-11 w-full items-center justify-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-center text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer sm:min-h-9",
                      inverterPopularOnly
                        ? "border-[var(--amber-500)] bg-[var(--amber-bg)] text-[var(--warning-text)]"
                        : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-muted)] hover:border-[var(--amber-600)]",
                    )}
                  >
                    <Star
                      aria-hidden="true"
                      className={cn(
                        "h-3 w-3 shrink-0",
                        inverterPopularOnly && "fill-[var(--amber-500)] text-[var(--amber-600)]",
                      )}
                    />
                    Mais Usados
                  </button>
                </div>
              </div>

              <EquipmentView view={view} />
              {loadingLib ? (
                <div role="status" className="flex items-center justify-center py-10 text-xs text-[var(--ink-muted)] gap-2">
                  <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-600)]" aria-hidden="true" />
                  Carregando inversores...
                </div>
              ) : filteredInverters.length === 0 ? (
                <div className="rounded-xl border border-dashed border-[var(--line)] bg-[var(--surface-subtle)] p-6 text-center text-xs text-[var(--ink-muted)]">
                  Nenhum inversor encontrado.{" "}
                  <button
                    type="button"
                    onClick={() => {
                      setInverterSearch("");
                      setInverterBrand("ALL");
                      setInverterTypeFilter("ALL");
                      setInverterPopularOnly(false);
                      setSelectedSupplier("ALL");
                    }}
                    className="app-focus inline-flex min-h-11 items-center px-1 font-bold text-[var(--ink)] underline cursor-pointer sm:min-h-9"
                  >
                    Limpar filtros
                  </button>
                </div>
              ) : (
                <div className={cn("@container grid max-h-[60dvh] grid-cols-1 gap-3 overflow-y-auto p-1 sm:max-h-[440px]", view === "grid" && "md:grid-cols-2")}>
                  {filteredInverters.map((doc) => {
                    const isSelected = activeInverterId === doc.id;
                    const specs = doc.specs_json || {};
                    const invType = (
                      specs.inverter_type || "string"
                    ).toString();
                    const phaseOk = isPhaseCompatibleHint(
                      specs.phase,
                      project.connection_type,
                    );

                    return (
                      <div
                        key={doc.id}
                        id={`inverter-card-${doc.id}`}
                        className={cn(
                          "relative flex min-w-0 flex-col justify-between gap-2.5 rounded-xl border p-3.5 text-left transition-colors duration-[var(--duration-quick)]",
                          view === "list" && "@2xl:flex-row @2xl:items-center",
                          isSelected
                            ? "border-[var(--navy-950)] bg-[var(--amber-bg)]/70 ring-2 ring-[var(--amber-500)]/60"
                            : "border-[var(--border)] bg-[var(--surface)] hover:border-[var(--line)]",
                        )}
                      >
                        <div className="space-y-1.5">
                          <div className="flex items-center justify-between gap-1.5">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <Badge
                                variant="navy"
                                className="font-mono text-[10px]"
                              >
                                {doc.power_label}
                              </Badge>
                              <Badge
                                variant={getInverterTopologyBadgeVariant(
                                  invType,
                                )}
                                className="text-[10px]"
                              >
                                {getInverterTopologyLabel(invType)}
                              </Badge>
                              {doc.datasheet_source_type === "official_pdf" && (
                                <Badge
                                  variant="emerald"
                                  className="text-[10px]"
                                >
                                  PDF Oficial
                                </Badge>
                              )}
                            </div>
                            {isSelected && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-[var(--navy-950)] px-2 py-0.5 text-[10px] font-bold text-[var(--amber-600)]">
                                <Check className="h-3 w-3" aria-hidden="true" />
                                Ativo
                              </span>
                            )}
                          </div>

                          <p className="text-sm font-bold text-[var(--ink)] leading-snug">
                            {doc.model_name}
                          </p>
                          <p className="font-mono text-[11px] text-[var(--ink-muted)]">
                            {specs.phase || "220V"}
                            {specs.mppt_count
                              ? ` · ${specs.mppt_count} MPPT`
                              : ""}
                            {specs.max_dc_voltage_v
                              ? ` · Máx ${specs.max_dc_voltage_v}V CC`
                              : ""}
                            {!phaseOk && (
                              <span className="ml-1 font-sans font-semibold text-[var(--amber-700)]">
                                (Trifásico)
                              </span>
                            )}
                          </p>
                        </div>

                        <div className={cn("flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-2", view === "list" && "@2xl:shrink-0 @2xl:border-0 @2xl:pt-0")}>
                          <div className="relative z-10 flex flex-wrap items-center gap-1.5">
                            {doc.datasheet_url && (
                              <button
                                type="button"
                                aria-label={`Datasheet do inversor ${doc.model_name}`}
                                onClick={() => openEquipmentPreview(doc, "datasheet")}
                                className="app-focus inline-flex min-h-11 items-center gap-1 rounded-md border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] cursor-pointer sm:min-h-9"
                              >
                                <FileText className="h-3 w-3 text-[var(--amber-600)]" aria-hidden="true" />
                                Datasheet
                              </button>
                            )}
                            {doc.inmetro_url && (
                              <button
                                type="button"
                                aria-label={`INMETRO do inversor ${doc.model_name}`}
                                onClick={() => openEquipmentPreview(doc, "inmetro")}
                                className="app-focus inline-flex min-h-11 items-center gap-1 rounded-md border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-semibold text-[var(--success-text)] hover:border-[var(--success)] cursor-pointer sm:min-h-9"
                              >
                                <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                                INMETRO
                              </button>
                            )}
                          </div>
                          <button
                            type="button"
                            aria-pressed={isSelected}
                            aria-label={`${isSelected ? "Selecionado" : "Escolher"} inversor ${doc.model_name} (${doc.power_label})`}
                            onClick={() => handleSelectInverter(doc)}
                            className="app-focus inline-flex min-h-11 cursor-pointer items-center rounded-md px-2 text-[11px] font-bold text-[var(--ink)] after:absolute after:inset-0 after:rounded-xl after:content-[''] sm:min-h-9"
                          >
                            {isSelected ? "Selecionado" : "Escolher →"}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* Rodapé discreto de fornecedores */}
          {suppliers.length > 0 && (
            <div className="flex items-center gap-2 pt-1 text-[11px] text-[var(--ink-muted)]">
              <Building2 className="h-3.5 w-3.5 shrink-0 text-[var(--ink-subtle)]" aria-hidden="true" />
              <span className="min-w-0">
                Catálogo sincronizado com {suppliers.length} grandes
                distribuidores do Brasil ({officialPdfCount} datasheets oficiais
                em PDF).
              </span>
            </div>
          )}
        </CardContent>
      </Card>

      <DatasheetPreviewModal
        target={previewTarget}
        initialDoc={previewInitialDoc}
        onClose={() => setPreviewTarget(null)}
      />
    </div>
  );
}
