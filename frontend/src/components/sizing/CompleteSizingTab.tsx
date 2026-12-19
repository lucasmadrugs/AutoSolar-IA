"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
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
  Info,
  Loader2,
  Minus,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  ShieldCheck,
  Sliders,
  Star,
  Wrench,
  X,
} from "lucide-react";

import {
  DatasheetPreviewModal,
  equipmentDocToPreviewTarget,
  type DatasheetPreviewTarget,
} from "@/components/sizing/DatasheetPreviewModal";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import {
  calculateQuickSizing,
  createEquipmentDocument,
  listEquipmentLibrary,
  listMajorSuppliers,
  syncEquipmentSuppliers,
  updateProject,
} from "@/lib/api";
import { formatCurrencyBRL, formatNumberBR } from "@/lib/formatters";
import {
  ROOF_STRUCTURE_TYPES,
  type EquipmentCategory,
  type EquipmentDocument,
  type InverterTopologyType,
  type Project,
  type QuickSizingResponse,
  type SupplierInfo,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface CompleteSizingTabProps {
  project: Project;
  onProjectUpdated: (updated: Project) => void;
  onNavigateTab?: (tab: string) => void;
}

function getInverterTopologyLabel(type?: string): string {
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

function isPhaseCompatibleHint(invPhase: string | undefined, connType: string): boolean {
  if (!invPhase) return true;
  const p = invPhase.toLowerCase();
  const c = connType.toLowerCase();
  if (c.includes("trif")) return true;
  if ((c.includes("bif") || c.includes("mono")) && p.includes("trif")) return false;
  return true;
}

export function CompleteSizingTab({
  project,
  onProjectUpdated,
  onNavigateTab,
}: CompleteSizingTabProps) {
  const initialSizing = project.sizing_details;
  const homConfig = (project.homologation_config || {}) as Record<string, unknown>;

  // Sub-aba ativa (evita empilhar tudo de uma vez)
  const [activeSection, setActiveSection] = useState<"module" | "inverter" | "tuning">("module");

  // Biblioteca e Fornecedores
  const [library, setLibrary] = useState<EquipmentDocument[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierInfo[]>([]);
  const [loadingLib, setLoadingLib] = useState(true);
  const [syncingSuppliers, setSyncingSuppliers] = useState(false);

  // Filtros
  const [selectedSupplier, setSelectedSupplier] = useState<string>("ALL");
  const [moduleSearch, setModuleSearch] = useState("");
  const [moduleBrand, setModuleBrand] = useState("ALL");
  const [modulePopularOnly, setModulePopularOnly] = useState(false);

  const [inverterSearch, setInverterSearch] = useState("");
  const [inverterBrand, setInverterBrand] = useState("ALL");
  const [inverterTypeFilter, setInverterTypeFilter] = useState<"ALL" | InverterTopologyType>("ALL");
  const [inverterPopularOnly, setInverterPopularOnly] = useState(false);

  // Seleção ativa do dimensionamento
  const [selectedModuleDocId, setSelectedModuleDocId] = useState<string | null>(
    (initialSizing?.selected_module_doc_id as string | undefined) ||
      (homConfig.module_doc_id as string | undefined) ||
      null,
  );
  const [selectedInverterDocId, setSelectedInverterDocId] = useState<string | null>(
    (initialSizing?.selected_inverter_doc_id as string | undefined) ||
      (homConfig.inverter_doc_id as string | undefined) ||
      null,
  );
  const [modulePowerWp, setModulePowerWp] = useState<number>(project.module_power_wp || 555);
  const [moduleCountOverride, setModuleCountOverride] = useState<number | null>(null);
  const [inverterQuantity, setInverterQuantity] = useState<number | null>(null);
  const [structureType, setStructureType] = useState<string>(
    initialSizing?.structure_type || "Telhado Cerâmico",
  );
  const [performanceRatioPct, setPerformanceRatioPct] = useState<number>(
    Math.round((initialSizing?.performance_ratio || 0.78) * 100),
  );
  const [dcCableDistanceM, setDcCableDistanceM] = useState<number>(
    initialSizing?.dc_cable_distance_m ?? Number(homConfig.dc_cable_distance_m || 12),
  );
  const [acCableDistanceM, setAcCableDistanceM] = useState<number>(
    initialSizing?.ac_cable_distance_m ?? Number(homConfig.ac_cable_distance_m || 15),
  );
  const [temperatureInput, setTemperatureInput] = useState(
    String(initialSizing?.min_ambient_temp_c ?? homConfig.min_ambient_temp_c ?? 5),
  );
  const minAmbientTempC = temperatureInput === "" ? 5 : Number(temperatureInput);

  // Cálculo ao vivo & persistência
  const [liveSizing, setLiveSizing] = useState<QuickSizingResponse>(initialSizing);
  const [calculating, setCalculating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  // Modal de Averiguação de Datasheet / INMETRO
  const [previewTarget, setPreviewTarget] = useState<DatasheetPreviewTarget | null>(null);
  const [previewInitialDoc, setPreviewInitialDoc] = useState<"datasheet" | "inmetro">("datasheet");

  // Cadastro rápido de equipamento próprio
  const [showCustomForm, setShowCustomForm] = useState(false);
  const [customCategory, setCustomCategory] = useState<EquipmentCategory>("module");
  const [customBrand, setCustomBrand] = useState("");
  const [customModel, setCustomModel] = useState("");
  const [customPower, setCustomPower] = useState("");
  const [customInmetro, setCustomInmetro] = useState("");
  const [customPowerNumeric, setCustomPowerNumeric] = useState("585");
  const [customVocOrMaxDc, setCustomVocOrMaxDc] = useState("51.8");
  const [customInverterType, setCustomInverterType] = useState<InverterTopologyType>("string");
  const [customPhase, setCustomPhase] = useState("Monofásico 220V");
  const [customDatasheetFile, setCustomDatasheetFile] = useState<File | null>(null);
  const [customInmetroFile, setCustomInmetroFile] = useState<File | null>(null);
  const [creatingCustom, setCreatingCustom] = useState(false);

  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const firstCalcRef = useRef(true);

  const consumptionHistoryKey = useMemo(
    () => JSON.stringify(project.consumption_history || []),
    [project.consumption_history],
  );
  const currentInputsSignature = useMemo(
    () =>
      JSON.stringify({
        utility: project.utility_company,
        conn: project.connection_type,
        tariff: project.tariff_brl_kwh,
        hist: consumptionHistoryKey,
        avg: project.average_consumption_kwh,
        wp: modulePowerWp,
        modId: selectedModuleDocId,
        invId: selectedInverterDocId,
        modQty: moduleCountOverride,
        invQty: inverterQuantity,
        struct: structureType,
        pr: performanceRatioPct,
        dcM: dcCableDistanceM,
        acM: acCableDistanceM,
        tempC: minAmbientTempC,
      }),
    [
      project.utility_company,
      project.connection_type,
      project.tariff_brl_kwh,
      consumptionHistoryKey,
      project.average_consumption_kwh,
      modulePowerWp,
      selectedModuleDocId,
      selectedInverterDocId,
      moduleCountOverride,
      inverterQuantity,
      structureType,
      performanceRatioPct,
      dcCableDistanceM,
      acCableDistanceM,
      minAmbientTempC,
    ],
  );
  const [savedSignature, setSavedSignature] = useState<string>(currentInputsSignature);
  const hasUnsavedChanges = currentInputsSignature !== savedSignature;

  useEffect(() => {
    let mounted = true;
    Promise.all([listEquipmentLibrary(), listMajorSuppliers()])
      .then(([docs, supList]) => {
        if (!mounted) return;
        setLibrary(docs);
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

  useEffect(() => {
    if (firstCalcRef.current) {
      firstCalcRef.current = false;
      return;
    }

    let active = true;
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      setCalculating(true);
      calculateQuickSizing({
        utility_company: project.utility_company,
        connection_type: project.connection_type,
        tariff_brl_kwh: project.tariff_brl_kwh,
        consumption_history: project.consumption_history,
        average_consumption_kwh: project.average_consumption_kwh,
        module_power_wp: modulePowerWp,
        performance_ratio: Math.min(0.88, Math.max(0.65, performanceRatioPct / 100)),
        cable_distance_m: Math.min(150, Math.max(2, acCableDistanceM)),
        dc_cable_distance_m: Math.min(150, Math.max(2, dcCableDistanceM)),
        min_ambient_temp_c: Math.min(25, Math.max(-10, minAmbientTempC)),
        module_doc_id: selectedModuleDocId,
        inverter_doc_id: selectedInverterDocId,
        module_count_override: moduleCountOverride,
        inverter_quantity: inverterQuantity,
        structure_type: structureType,
      })
        .then((res) => {
          if (active) setLiveSizing(res);
        })
        .catch((err) => {
          if (!active) return;
          setFeedback({
            type: "error",
            text:
              err instanceof Error
                ? err.message
                : "Erro ao recalcular o dimensionamento completo.",
          });
        })
        .finally(() => {
          if (active) setCalculating(false);
        });
    }, 180);

    return () => {
      active = false;
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentInputsSignature]);

  const allModules = useMemo(() => library.filter((d) => d.category === "module"), [library]);
  const allInverters = useMemo(() => library.filter((d) => d.category === "inverter"), [library]);
  const officialPdfCount = useMemo(
    () => library.filter((d) => d.datasheet_source_type === "official_pdf").length,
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
      if (selectedSupplier !== "ALL") {
        const supMatch = (doc.suppliers_json || []).some((s) =>
          s.toLowerCase().includes(selectedSupplier.toLowerCase()),
        );
        if (!supMatch) return false;
      }
      if (moduleBrand !== "ALL" && doc.brand !== moduleBrand) return false;
      if (modulePopularOnly && !doc.is_popular) return false;
      if (q) {
        const hay = `${doc.brand} ${doc.model_name} ${doc.power_label} ${doc.inmetro_registry} ${doc.specs_json?.technology || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [allModules, selectedSupplier, moduleBrand, modulePopularOnly, moduleSearch]);

  const filteredInverters = useMemo(() => {
    const q = inverterSearch.trim().toLowerCase();
    return allInverters.filter((doc) => {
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
        const hay = `${doc.brand} ${doc.model_name} ${doc.power_label} ${doc.inmetro_registry} ${doc.specs_json?.phase || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [
    allInverters,
    selectedSupplier,
    inverterBrand,
    inverterPopularOnly,
    inverterTypeFilter,
    inverterSearch,
  ]);

  const activeModuleId = liveSizing.selected_module_doc_id || selectedModuleDocId;
  const activeModuleDoc = activeModuleId
    ? allModules.find((m) => m.id === activeModuleId) || null
    : null;

  const activeInverterId = liveSizing.selected_inverter_doc_id || selectedInverterDocId;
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
      setFeedback({
        type: "success",
        text: `Catálogo sincronizado: ${res.total_synced} equipamentos (${res.official_datasheets_count} datasheets oficiais PDF de ${res.suppliers_count} distribuidores).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao sincronizar fornecedores.",
      });
    } finally {
      setSyncingSuppliers(false);
    }
  }

  function handleSelectModule(doc: EquipmentDocument) {
    setSelectedModuleDocId(doc.id);
    const wp = Number(doc.specs_json?.power_wp);
    if (Number.isFinite(wp) && wp >= 330 && wp <= 750) {
      setModulePowerWp(Math.round(wp));
    }
  }

  function handleSelectInverter(doc: EquipmentDocument) {
    setSelectedInverterDocId(doc.id);
    setInverterQuantity(null);
  }

  function openEquipmentPreview(doc: EquipmentDocument, tab: "datasheet" | "inmetro" = "datasheet") {
    setPreviewInitialDoc(tab);
    setPreviewTarget(equipmentDocToPreviewTarget(doc));
  }

  function openSelectedSummaryPreview(kind: "module" | "inverter", tab: "datasheet" | "inmetro") {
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
          power_kw: liveSizing.inverter_unit_power_kw || liveSizing.inverter_power_kw,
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
      const updated = await updateProject(project.id, {
        module_power_wp: liveSizing.module_power_wp || modulePowerWp,
        module_doc_id: liveSizing.selected_module_doc_id ?? selectedModuleDocId,
        inverter_doc_id: liveSizing.selected_inverter_doc_id ?? selectedInverterDocId,
        module_count_override: moduleCountOverride,
        inverter_quantity: inverterQuantity,
        performance_ratio: Math.min(0.88, Math.max(0.65, performanceRatioPct / 100)),
        cable_distance_m: Math.min(150, Math.max(2, acCableDistanceM)),
        dc_cable_distance_m: Math.min(150, Math.max(2, dcCableDistanceM)),
        min_ambient_temp_c: Math.min(25, Math.max(-10, minAmbientTempC)),
        structure_type: structureType,
      });
      setLiveSizing(updated.sizing_details);
      setSavedSignature(currentInputsSignature);
      onProjectUpdated(updated);
      setFeedback({
        type: "success",
        text: `Equipamentos aplicados ao projeto ${updated.code}! Proposta, diagramas e datasheets do dossiê atualizados.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar alterações no projeto.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateCustomEquipment(e: React.FormEvent) {
    e.preventDefault();
    if (!customBrand.trim() || !customModel.trim()) {
      setFeedback({ type: "error", text: "Informe fabricante e modelo para cadastrar." });
      return;
    }
    setCreatingCustom(true);
    setFeedback(null);
    try {
      const numVal = Number.parseFloat(customPowerNumeric.replace(",", "."));
      const secVal = Number.parseFloat(customVocOrMaxDc.replace(",", "."));
      const specsJson =
        customCategory === "module"
          ? {
              power_wp: Number.isFinite(numVal) ? Math.round(numVal) : 585,
              voc_v: Number.isFinite(secVal) ? secVal : 51.5,
              vmpp_v: Number.isFinite(secVal) ? Number((secVal * 0.84).toFixed(2)) : 43.2,
              isc_a: 14.3,
              imp_a: 13.5,
              beta_voc: -0.25,
              efficiency_pct: 22.3,
              area_m2: 2.58,
              technology: "Personalizado",
            }
          : {
              power_kw: Number.isFinite(numVal) ? numVal : 5.0,
              inverter_type: customInverterType,
              phase: customPhase,
              voltage_v: customPhase.includes("380") ? 380 : 220,
              mppt_count: customInverterType === "micro" ? 4 : 2,
              strings_per_mppt: 1,
              max_dc_voltage_v: Number.isFinite(secVal)
                ? Math.round(secVal)
                : customInverterType === "micro"
                  ? 65
                  : 600,
              max_input_current_a: 16.0,
              warranty_years: 10,
            };

      const created = await createEquipmentDocument({
        category: customCategory,
        brand: customBrand.trim(),
        model_name: customModel.trim(),
        power_label:
          customPower.trim() ||
          (customCategory === "module" ? `${customPowerNumeric} Wp` : `${customPowerNumeric} kW`),
        inmetro_registry: customInmetro.trim() || "Portaria INMETRO 140/2022",
        datasheet_file: customDatasheetFile,
        inmetro_file: customInmetroFile,
        specs_json: specsJson,
      });

      const refreshed = await listEquipmentLibrary();
      setLibrary(refreshed);
      if (created.category === "module") {
        handleSelectModule(created);
      } else {
        handleSelectInverter(created);
      }
      setShowCustomForm(false);
      setCustomBrand("");
      setCustomModel("");
      setCustomPower("");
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
        text: err instanceof Error ? err.message : "Erro ao cadastrar equipamento.",
      });
    } finally {
      setCreatingCustom(false);
    }
  }

  return (
    <div id="complete-sizing-tab" className="space-y-5">
      {feedback && (
        <div
          id="complete-sizing-feedback"
          className={cn(
            "flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-xs font-semibold",
            feedback.type === "success"
              ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]"
              : "border-red-200 bg-red-50 text-red-700",
          )}
        >
          <div className="flex items-start gap-2">
            {feedback.type === "success" ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" />
            ) : (
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
            )}
            <span>{feedback.text}</span>
          </div>
          <button
            type="button"
            onClick={() => setFeedback(null)}
            className="opacity-60 hover:opacity-100 cursor-pointer"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* 1. Cartão Principal: Kit Selecionado + Saúde Técnica + Aplicar */}
      <Card id="card-complete-sizing-summary" className="border-[#E2E8F0] shadow-xs">
        <CardHeader className="pb-3 border-b border-[#F1F5F9]">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="text-base">Kit Fotovoltaico Selecionado</CardTitle>
                {calculating && <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" />}
                {hasUnsavedChanges ? (
                  <Badge variant="amber" className="text-[10px]">
                    Alterações pendentes
                  </Badge>
                ) : (
                  <Badge variant="emerald" className="text-[10px]">
                    Aplicado no projeto
                  </Badge>
                )}
              </div>
              <CardDescription className="text-xs mt-0.5">
                <strong className="font-mono text-[#11182B]">
                  {formatNumberBR(liveSizing.system_power_kwp, 2)} kWp
                </strong>{" "}
                · {formatNumberBR(liveSizing.estimated_monthly_generation_kwh, 0)} kWh/mês · Economia{" "}
                <strong className="font-mono text-[#047857]">
                  {formatCurrencyBRL(liveSizing.estimated_monthly_savings_brl)}/mês
                </strong>
              </CardDescription>
            </div>

            <Button
              id="btn-save-complete-sizing"
              type="button"
              size="sm"
              disabled={saving || calculating}
              onClick={handleSaveSizingToProject}
              className={cn(
                "shrink-0 font-bold transition-all",
                hasUnsavedChanges
                  ? "bg-[#F5A114] text-[#11182B] hover:bg-[#D98B08] shadow-xs"
                  : "bg-[#11182B] text-white hover:bg-[#1E293B]",
              )}
            >
              {saving ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Save className={cn("h-3.5 w-3.5", !hasUnsavedChanges && "text-[#F5A114]")} />
              )}
              {hasUnsavedChanges ? "Salvar & Aplicar no Projeto" : "Aplicar no Projeto & Dossiê"}
            </Button>
          </div>
        </CardHeader>

        <CardContent className="p-4 space-y-4">
          {/* Equipamentos ativos lado a lado */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {/* Módulo Ativo */}
            <div className="flex flex-col justify-between gap-2.5 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                    <Grid2x2 className="h-3.5 w-3.5 text-[#F5A114]" />
                    Módulo ({liveSizing.module_count} un.)
                  </span>
                  <Badge variant="outline" className="font-mono text-[10px] bg-white">
                    {liveSizing.module_power_wp} Wp
                  </Badge>
                </div>
                <p id="selected-module-title" className="mt-1.5 text-sm font-bold text-[#11182B] leading-snug">
                  {liveSizing.module_model}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[#E2E8F0]/70">
                <Button
                  id="btn-inspect-selected-module-datasheet"
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={!liveSizing.module_datasheet_url && !activeModuleDoc?.datasheet_url}
                  onClick={() => openSelectedSummaryPreview("module", "datasheet")}
                  className="h-7 text-[11px] bg-white"
                >
                  <Eye className="h-3 w-3 text-[#F5A114]" />
                  Datasheet PDF
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  disabled={!liveSizing.module_inmetro_url && !activeModuleDoc?.inmetro_url}
                  onClick={() => openSelectedSummaryPreview("module", "inmetro")}
                  className="h-7 text-[11px] text-[#047857]"
                >
                  <ShieldCheck className="h-3 w-3" />
                  INMETRO
                </Button>
              </div>
            </div>

            {/* Inversor Ativo */}
            <div className="flex flex-col justify-between gap-2.5 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                    <Cpu className="h-3.5 w-3.5 text-[#11182B]" />
                    Inversor ({liveSizing.inverter_quantity || 1} un.)
                  </span>
                  <Badge
                    variant={getInverterTopologyBadgeVariant(liveSizing.inverter_type)}
                    className="text-[10px]"
                  >
                    {getInverterTopologyLabel(liveSizing.inverter_type)} ·{" "}
                    {formatNumberBR(liveSizing.inverter_power_kw, 1)} kW
                  </Badge>
                </div>
                <p id="selected-inverter-title" className="mt-1.5 text-sm font-bold text-[#11182B] leading-snug">
                  {liveSizing.inverter_model}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[#E2E8F0]/70">
                <Button
                  id="btn-inspect-selected-inverter-datasheet"
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={!liveSizing.inverter_datasheet_url && !activeInverterDoc?.datasheet_url}
                  onClick={() => openSelectedSummaryPreview("inverter", "datasheet")}
                  className="h-7 text-[11px] bg-white"
                >
                  <Eye className="h-3 w-3 text-[#F5A114]" />
                  Datasheet PDF
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  disabled={!liveSizing.inverter_inmetro_url && !activeInverterDoc?.inmetro_url}
                  onClick={() => openSelectedSummaryPreview("inverter", "inmetro")}
                  className="h-7 text-[11px] text-[#047857]"
                >
                  <ShieldCheck className="h-3 w-3" />
                  INMETRO
                </Button>
              </div>
            </div>
          </div>

          {/* 4 Indicadores de Validação Elétrica em Tempo Real */}
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <div
              className={cn(
                "rounded-lg border px-3 py-2",
                liveSizing.fdi_status === "error"
                  ? "border-red-200 bg-red-50/70"
                  : liveSizing.fdi_status === "warning"
                    ? "border-amber-200 bg-amber-50/70"
                    : "border-[#A7F3D0] bg-[#ECFDF5]/60",
              )}
            >
              <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                FDI / Oversizing
              </p>
              <p
                className={cn(
                  "mt-0.5 font-mono text-sm font-extrabold",
                  liveSizing.fdi_status === "error"
                    ? "text-red-700"
                    : liveSizing.fdi_status === "warning"
                      ? "text-amber-800"
                      : "text-[#047857]",
                )}
              >
                {formatNumberBR(liveSizing.fdi_percent, 0)}%
              </p>
            </div>

            <div
              className={cn(
                "rounded-lg border px-3 py-2",
                liveSizing.voc_within_limit === false
                  ? "border-red-200 bg-red-50/70"
                  : "border-[#E2E8F0] bg-[#F8FAFC]",
              )}
            >
              <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                Tensão Voc Máx.
              </p>
              <p
                className={cn(
                  "mt-0.5 font-mono text-sm font-extrabold",
                  liveSizing.voc_within_limit === false ? "text-red-700" : "text-[#11182B]",
                )}
              >
                {formatNumberBR(liveSizing.voc_max_corrected_v || 0, 0)}V{" "}
                <span className="text-[11px] font-normal text-[#64748B]">
                  / {liveSizing.dc_voltage_limit_v ?? liveSizing.inverter_max_dc_v ?? 600}V
                </span>
              </p>
            </div>

            <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                Proteção CA
              </p>
              <p className="mt-0.5 font-mono text-sm font-extrabold text-[#11182B]">
                {liveSizing.breaker_rating_a}A{" "}
                <span className="text-[11px] font-normal text-[#64748B]">
                  · {liveSizing.ac_cable_section_mm2}mm²
                </span>
              </p>
            </div>

            <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 flex flex-col justify-between">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                Arranjo Strings
              </p>
              <p className="mt-0.5 text-xs font-bold text-[#11182B] truncate" title={liveSizing.string_configuration}>
                {liveSizing.string_configuration}
              </p>
            </div>
          </div>

          {onNavigateTab && (
            <div className="flex items-center justify-between text-[11px] text-[#64748B] pt-0.5">
              <span>Datasheets oficiais vinculados são incluídos automaticamente no dossiê.</span>
              <button
                type="button"
                onClick={() => onNavigateTab("homologacao")}
                className="inline-flex items-center gap-1 font-bold text-[#047857] hover:underline cursor-pointer shrink-0"
              >
                <FileCheck2 className="h-3.5 w-3.5" />
                Ver no Dossiê →
              </button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* 2. Biblioteca Organizada em 3 Etapas Limpas */}
      <Card className="border-[#E2E8F0] shadow-xs">
        <CardHeader className="pb-3 border-b border-[#F1F5F9] space-y-3">
          {/* Barra superior: 3 sub-abas + ações de catálogo */}
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <div className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-[#E2E8F0] bg-[#F1F5F9] p-1">
              <button
                id="subtab-select-module"
                type="button"
                onClick={() => setActiveSection("module")}
                className={cn(
                  "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-bold transition-all cursor-pointer",
                  activeSection === "module"
                    ? "bg-[#11182B] text-white shadow-xs"
                    : "text-[#475569] hover:text-[#11182B]",
                )}
              >
                <Grid2x2 className={cn("h-3.5 w-3.5 shrink-0", activeSection === "module" && "text-[#F5A114]")} />
                1. Módulos ({allModules.length})
              </button>
              <button
                id="subtab-select-inverter"
                type="button"
                onClick={() => setActiveSection("inverter")}
                className={cn(
                  "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-bold transition-all cursor-pointer",
                  activeSection === "inverter"
                    ? "bg-[#11182B] text-white shadow-xs"
                    : "text-[#475569] hover:text-[#11182B]",
                )}
              >
                <Cpu className={cn("h-3.5 w-3.5 shrink-0", activeSection === "inverter" && "text-[#F5A114]")} />
                2. Inversores ({allInverters.length})
              </button>
              <button
                id="subtab-select-tuning"
                type="button"
                onClick={() => setActiveSection("tuning")}
                className={cn(
                  "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-bold transition-all cursor-pointer",
                  activeSection === "tuning"
                    ? "bg-[#11182B] text-white shadow-xs"
                    : "text-[#475569] hover:text-[#11182B]",
                )}
              >
                <Sliders className={cn("h-3.5 w-3.5 shrink-0", activeSection === "tuning" && "text-[#F5A114]")} />
                3. Ajustes Técnicos
              </button>
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
              <Button
                id="btn-sync-suppliers"
                type="button"
                variant="outline"
                size="sm"
                disabled={syncingSuppliers}
                onClick={handleSyncSuppliers}
                className="h-8 text-xs whitespace-nowrap"
                title={`${officialPdfCount} datasheets oficiais de ${suppliers.length || 10} distribuidores`}
              >
                {syncingSuppliers ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-[#F5A114]" />
                ) : (
                  <RefreshCw className="h-3.5 w-3.5 text-[#F5A114]" />
                )}
                Sincronizar
              </Button>
              <Button
                id="btn-open-custom-equipment"
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setShowCustomForm((v) => !v)}
                className="h-8 text-xs whitespace-nowrap"
              >
                <Plus className="h-3.5 w-3.5" />
                Novo
              </Button>
            </div>
          </div>

          {/* Formulário inline opcional para equipamento próprio */}
          {showCustomForm && (
            <form
              id="form-custom-equipment"
              onSubmit={handleCreateCustomEquipment}
              className="rounded-xl border border-[#F59E0B]/50 bg-[#FFFBEB]/40 p-4 space-y-3"
            >
              <div className="flex items-center justify-between">
                <p className="text-xs font-bold text-[#0F172A]">
                  Cadastrar Equipamento Próprio na Biblioteca
                </p>
                <button
                  type="button"
                  onClick={() => setShowCustomForm(false)}
                  className="text-xs text-[#64748B] hover:text-[#0F172A] cursor-pointer"
                >
                  Fechar
                </button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="space-y-1">
                  <Label className="text-[11px]">Categoria *</Label>
                  <Select
                    value={customCategory}
                    onChange={(e) => {
                      const nextCat = e.target.value as EquipmentCategory;
                      setCustomCategory(nextCat);
                      setCustomPowerNumeric(nextCat === "module" ? "585" : "5.0");
                      setCustomVocOrMaxDc(nextCat === "module" ? "51.8" : "600");
                    }}
                  >
                    <option value="module">Módulo FV</option>
                    <option value="inverter">Inversor / Micro / Híbrido</option>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label className="text-[11px]">Fabricante *</Label>
                  <Input
                    value={customBrand}
                    onChange={(e) => setCustomBrand(e.target.value)}
                    placeholder="Ex: Astronergy / Sungrow"
                    className="h-9 text-xs bg-white"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-[11px]">Modelo *</Label>
                  <Input
                    value={customModel}
                    onChange={(e) => setCustomModel(e.target.value)}
                    placeholder="Ex: Modelo 585W"
                    className="h-9 text-xs bg-white"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-[11px]">
                    {customCategory === "module" ? "Potência (Wp)" : "Potência CA (kW)"}
                  </Label>
                  <Input
                    type="number"
                    step={customCategory === "module" ? "5" : "0.5"}
                    value={customPowerNumeric}
                    onChange={(e) => {
                      setCustomPowerNumeric(e.target.value);
                      setCustomPower(
                        customCategory === "module"
                          ? `${e.target.value} Wp`
                          : `${e.target.value} kW`,
                      );
                    }}
                    className="h-9 font-mono text-xs bg-white"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-[11px]">
                    {customCategory === "module" ? "Voc STC (V)" : "Máx. CC (V)"}
                  </Label>
                  <Input
                    type="number"
                    step="0.1"
                    value={customVocOrMaxDc}
                    onChange={(e) => setCustomVocOrMaxDc(e.target.value)}
                    className="h-9 font-mono text-xs bg-white"
                  />
                </div>
                {customCategory === "inverter" && (
                  <>
                    <div className="space-y-1">
                      <Label className="text-[11px]">Tipo</Label>
                      <Select
                        value={customInverterType}
                        onChange={(e) =>
                          setCustomInverterType(e.target.value as InverterTopologyType)
                        }
                      >
                        <option value="string">String</option>
                        <option value="micro">Microinversor</option>
                        <option value="hybrid">Híbrido</option>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[11px]">Fase</Label>
                      <Select value={customPhase} onChange={(e) => setCustomPhase(e.target.value)}>
                        <option value="Monofásico 220V">Mono / Bifásico 220V</option>
                        <option value="Trifásico 220V">Trifásico 220V</option>
                        <option value="Trifásico 380V">Trifásico 380V</option>
                      </Select>
                    </div>
                  </>
                )}
                <div className="space-y-1">
                  <Label className="text-[11px]">Registro INMETRO</Label>
                  <Input
                    value={customInmetro}
                    onChange={(e) => setCustomInmetro(e.target.value)}
                    placeholder="Ex: 009120/2025"
                    className="h-9 font-mono text-xs bg-white"
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label className="text-[11px]">Datasheet (PDF)</Label>
                  <input
                    type="file"
                    accept="application/pdf"
                    onChange={(e) => setCustomDatasheetFile(e.target.files?.[0] || null)}
                    className="block w-full text-xs text-[#475569] file:mr-2 file:rounded-md file:border-0 file:bg-[#0F172A] file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-white"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-[11px]">Cert. INMETRO (PDF opcional)</Label>
                  <input
                    type="file"
                    accept="application/pdf"
                    onChange={(e) => setCustomInmetroFile(e.target.files?.[0] || null)}
                    className="block w-full text-xs text-[#475569] file:mr-2 file:rounded-md file:border-0 file:bg-[#10B981] file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-white"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <Button type="button" variant="ghost" size="sm" onClick={() => setShowCustomForm(false)}>
                  Cancelar
                </Button>
                <Button type="submit" size="sm" disabled={creatingCustom}>
                  {creatingCustom ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                  Salvar e Selecionar
                </Button>
              </div>
            </form>
          )}
        </CardHeader>

        <CardContent className="space-y-4">
          {/* ==================== SUB-ABA 1: MÓDULOS ==================== */}
          {activeSection === "module" && (
            <div id="section-select-module" className="space-y-4">
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-12">
                <div className="relative sm:col-span-12 2xl:col-span-5">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#94A3B8]" />
                  <Input
                    id="search-module-input"
                    value={moduleSearch}
                    onChange={(e) => setModuleSearch(e.target.value)}
                    placeholder="Buscar módulo (585W, Jinko, Trina...)"
                    className="pl-8 h-9 text-xs"
                  />
                </div>
                <div className="sm:col-span-4 2xl:col-span-3">
                  <Select
                    id="filter-module-brand"
                    value={moduleBrand}
                    onChange={(e) => setModuleBrand(e.target.value)}
                    className="h-9 text-xs"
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
                    className="h-9 text-xs"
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
                    onClick={() => setModulePopularOnly((v) => !v)}
                    className={cn(
                      "flex h-9 w-full items-center justify-center gap-1.5 whitespace-nowrap rounded-lg border px-2.5 text-xs font-semibold transition-all cursor-pointer",
                      modulePopularOnly
                        ? "border-[#F59E0B] bg-[#FEF3C7] text-[#92400E]"
                        : "border-[#CBD5E1] bg-white text-[#475569] hover:border-[#F59E0B]",
                    )}
                  >
                    <Star
                      className={cn("h-3 w-3 shrink-0", modulePopularOnly && "fill-[#F59E0B] text-[#F59E0B]")}
                    />
                    Mais Usados
                  </button>
                </div>
              </div>

              {loadingLib ? (
                <div className="flex items-center justify-center py-10 text-xs text-[#64748B] gap-2">
                  <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />
                  Carregando módulos...
                </div>
              ) : filteredModules.length === 0 ? (
                <div className="rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] p-6 text-center text-xs text-[#64748B]">
                  Nenhum módulo encontrado.{" "}
                  <button
                    type="button"
                    onClick={() => {
                      setModuleSearch("");
                      setModuleBrand("ALL");
                      setModulePopularOnly(false);
                      setSelectedSupplier("ALL");
                    }}
                    className="font-bold text-[#0F172A] underline cursor-pointer"
                  >
                    Limpar filtros
                  </button>
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 max-h-[440px] overflow-y-auto pr-1">
                  {filteredModules.map((doc) => {
                    const isSelected = activeModuleId === doc.id;
                    const specs = doc.specs_json || {};
                    return (
                      <div
                        key={doc.id}
                        id={`module-card-${doc.id}`}
                        role="button"
                        tabIndex={0}
                        onClick={() => handleSelectModule(doc)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            handleSelectModule(doc);
                          }
                        }}
                        className={cn(
                          "flex flex-col justify-between gap-2.5 rounded-xl border p-3.5 text-left transition-all cursor-pointer",
                          isSelected
                            ? "border-[#0F172A] bg-[#FFFBEB]/70 ring-2 ring-[#F59E0B]/60"
                            : "border-[#E2E8F0] bg-white hover:border-[#94A3B8]",
                        )}
                      >
                        <div className="space-y-1.5">
                          <div className="flex items-center justify-between gap-1.5">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <Badge variant="navy" className="font-mono text-[10px]">
                                {doc.power_label}
                              </Badge>
                              {doc.is_popular && (
                                <Badge variant="amber" className="text-[10px]">
                                  ★ Mais Usado
                                </Badge>
                              )}
                              {doc.datasheet_source_type === "official_pdf" && (
                                <Badge variant="emerald" className="text-[10px]">
                                  PDF Oficial
                                </Badge>
                              )}
                            </div>
                            {isSelected && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-[#0F172A] px-2 py-0.5 text-[10px] font-bold text-[#F59E0B]">
                                <Check className="h-3 w-3" />
                                Ativo
                              </span>
                            )}
                          </div>

                          <p className="text-sm font-bold text-[#0F172A] leading-snug">
                            {doc.model_name}
                          </p>
                          <p className="font-mono text-[11px] text-[#64748B]">
                            {doc.brand}
                            {specs.voc_v ? ` · Voc ${formatNumberBR(specs.voc_v, 1)}V` : ""}
                            {specs.efficiency_pct
                              ? ` · Ef. ${formatNumberBR(specs.efficiency_pct, 1)}%`
                              : ""}
                          </p>
                        </div>

                        <div className="flex items-center justify-between gap-2 border-t border-[#F1F5F9] pt-2">
                          <div className="flex items-center gap-1.5">
                            {doc.datasheet_url && (
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  openEquipmentPreview(doc, "datasheet");
                                }}
                                className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-2 py-1 text-[11px] font-semibold text-[#0F172A] hover:border-[#F59E0B] cursor-pointer"
                              >
                                <FileText className="h-3 w-3 text-[#F59E0B]" />
                                Datasheet
                              </button>
                            )}
                            {doc.inmetro_url && (
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  openEquipmentPreview(doc, "inmetro");
                                }}
                                className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-2 py-1 text-[11px] font-semibold text-[#047857] hover:border-[#10B981] cursor-pointer"
                              >
                                <ShieldCheck className="h-3 w-3" />
                                INMETRO
                              </button>
                            )}
                          </div>
                          <span className="text-[11px] font-bold text-[#0F172A]">
                            {isSelected ? "Selecionado" : "Escolher →"}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* ==================== SUB-ABA 2: INVERSORES ==================== */}
          {activeSection === "inverter" && (
            <div id="section-select-inverter" className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  {(
                    [
                      { id: "ALL", label: "Todos" },
                      { id: "string", label: "String" },
                      { id: "micro", label: "Microinversor" },
                      { id: "hybrid", label: "Híbrido" },
                    ] as const
                  ).map((tab) => (
                    <button
                      key={tab.id}
                      id={`btn-inv-type-${tab.id}`}
                      type="button"
                      onClick={() => setInverterTypeFilter(tab.id)}
                      className={cn(
                        "rounded-lg border px-2.5 py-1 text-xs font-semibold transition-all cursor-pointer",
                        inverterTypeFilter === tab.id
                          ? "border-[#0F172A] bg-[#0F172A] text-white"
                          : "border-[#E2E8F0] bg-[#F8FAFC] text-[#475569] hover:border-[#0F172A]",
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
                    setSelectedInverterDocId(null);
                    setInverterQuantity(null);
                  }}
                  className="h-8 text-xs"
                >
                  <RotateCcw className="h-3 w-3" />
                  Automático
                </Button>
              </div>

              <div className="grid grid-cols-1 gap-2 sm:grid-cols-12">
                <div className="relative sm:col-span-12 2xl:col-span-5">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#94A3B8]" />
                  <Input
                    id="search-inverter-input"
                    value={inverterSearch}
                    onChange={(e) => setInverterSearch(e.target.value)}
                    placeholder="Buscar inversor (Growatt, Solis, Hoymiles...)"
                    className="pl-8 h-9 text-xs"
                  />
                </div>
                <div className="sm:col-span-4 2xl:col-span-3">
                  <Select
                    id="filter-inverter-brand"
                    value={inverterBrand}
                    onChange={(e) => setInverterBrand(e.target.value)}
                    className="h-9 text-xs"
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
                    className="h-9 text-xs"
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
                    onClick={() => setInverterPopularOnly((v) => !v)}
                    className={cn(
                      "flex h-9 w-full items-center justify-center gap-1.5 whitespace-nowrap rounded-lg border px-2.5 text-xs font-semibold transition-all cursor-pointer",
                      inverterPopularOnly
                        ? "border-[#F59E0B] bg-[#FEF3C7] text-[#92400E]"
                        : "border-[#CBD5E1] bg-white text-[#475569] hover:border-[#F59E0B]",
                    )}
                  >
                    <Star
                      className={cn(
                        "h-3 w-3 shrink-0",
                        inverterPopularOnly && "fill-[#F59E0B] text-[#F59E0B]",
                      )}
                    />
                    Mais Usados
                  </button>
                </div>
              </div>

              {loadingLib ? (
                <div className="flex items-center justify-center py-10 text-xs text-[#64748B] gap-2">
                  <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />
                  Carregando inversores...
                </div>
              ) : filteredInverters.length === 0 ? (
                <div className="rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] p-6 text-center text-xs text-[#64748B]">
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
                    className="font-bold text-[#0F172A] underline cursor-pointer"
                  >
                    Limpar filtros
                  </button>
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 max-h-[440px] overflow-y-auto pr-1">
                  {filteredInverters.map((doc) => {
                    const isSelected = activeInverterId === doc.id;
                    const specs = doc.specs_json || {};
                    const invType = (specs.inverter_type || "string").toString();
                    const phaseOk = isPhaseCompatibleHint(specs.phase, project.connection_type);

                    return (
                      <div
                        key={doc.id}
                        id={`inverter-card-${doc.id}`}
                        role="button"
                        tabIndex={0}
                        onClick={() => handleSelectInverter(doc)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            handleSelectInverter(doc);
                          }
                        }}
                        className={cn(
                          "flex flex-col justify-between gap-2.5 rounded-xl border p-3.5 text-left transition-all cursor-pointer",
                          isSelected
                            ? "border-[#0F172A] bg-[#FFFBEB]/70 ring-2 ring-[#F59E0B]/60"
                            : "border-[#E2E8F0] bg-white hover:border-[#94A3B8]",
                        )}
                      >
                        <div className="space-y-1.5">
                          <div className="flex items-center justify-between gap-1.5">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <Badge variant="navy" className="font-mono text-[10px]">
                                {doc.power_label}
                              </Badge>
                              <Badge
                                variant={getInverterTopologyBadgeVariant(invType)}
                                className="text-[10px]"
                              >
                                {getInverterTopologyLabel(invType)}
                              </Badge>
                              {doc.datasheet_source_type === "official_pdf" && (
                                <Badge variant="emerald" className="text-[10px]">
                                  PDF Oficial
                                </Badge>
                              )}
                            </div>
                            {isSelected && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-[#0F172A] px-2 py-0.5 text-[10px] font-bold text-[#F59E0B]">
                                <Check className="h-3 w-3" />
                                Ativo
                              </span>
                            )}
                          </div>

                          <p className="text-sm font-bold text-[#0F172A] leading-snug">
                            {doc.model_name}
                          </p>
                          <p className="font-mono text-[11px] text-[#64748B]">
                            {specs.phase || "220V"}
                            {specs.mppt_count ? ` · ${specs.mppt_count} MPPT` : ""}
                            {specs.max_dc_voltage_v ? ` · Máx ${specs.max_dc_voltage_v}V CC` : ""}
                            {!phaseOk && (
                              <span className="ml-1 font-sans font-semibold text-amber-700">
                                (Trifásico)
                              </span>
                            )}
                          </p>
                        </div>

                        <div className="flex items-center justify-between gap-2 border-t border-[#F1F5F9] pt-2">
                          <div className="flex items-center gap-1.5">
                            {doc.datasheet_url && (
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  openEquipmentPreview(doc, "datasheet");
                                }}
                                className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-2 py-1 text-[11px] font-semibold text-[#0F172A] hover:border-[#F59E0B] cursor-pointer"
                              >
                                <FileText className="h-3 w-3 text-[#F59E0B]" />
                                Datasheet
                              </button>
                            )}
                            {doc.inmetro_url && (
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  openEquipmentPreview(doc, "inmetro");
                                }}
                                className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-2 py-1 text-[11px] font-semibold text-[#047857] hover:border-[#10B981] cursor-pointer"
                              >
                                <ShieldCheck className="h-3 w-3" />
                                INMETRO
                              </button>
                            )}
                          </div>
                          <span className="text-[11px] font-bold text-[#0F172A]">
                            {isSelected ? "Selecionado" : "Escolher →"}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* ==================== SUB-ABA 3: AJUSTES DE ENGENHARIA ==================== */}
          {activeSection === "tuning" && (
            <div id="section-engineering-tuning" className="space-y-5">
              <div className="space-y-2.5">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                  Quantidades &amp; Estrutura de Fixação
                </p>
                <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
                  {/* Quantidade de Módulos */}
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-2">
                    <div className="flex items-center justify-between">
                      <Label className="text-xs font-bold text-[#11182B]">Qtd. Módulos</Label>
                      {moduleCountOverride !== null ? (
                        <button
                          type="button"
                          onClick={() => setModuleCountOverride(null)}
                          className="text-[10px] font-bold text-[#D97706] underline cursor-pointer"
                        >
                          Voltar p/ Auto
                        </button>
                      ) : (
                        <Badge variant="outline" className="text-[10px] bg-white">
                          Auto
                        </Badge>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        className="h-9 w-9 bg-white"
                        onClick={() =>
                          setModuleCountOverride(
                            Math.max(1, (moduleCountOverride ?? liveSizing.module_count) - 1),
                          )
                        }
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </Button>
                      <Input
                        id="input-module-count-override"
                        type="number"
                        min={1}
                        max={2000}
                        value={moduleCountOverride ?? liveSizing.module_count}
                        onChange={(e) => {
                          const n = Number.parseInt(e.target.value, 10);
                          if (Number.isFinite(n) && n >= 1) setModuleCountOverride(n);
                        }}
                        className="h-9 text-center font-mono font-bold bg-white"
                      />
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        className="h-9 w-9 bg-white"
                        onClick={() =>
                          setModuleCountOverride((moduleCountOverride ?? liveSizing.module_count) + 1)
                        }
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </div>

                  {/* Quantidade de Inversores */}
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-2">
                    <div className="flex items-center justify-between">
                      <Label className="text-xs font-bold text-[#11182B]">
                        Qtd. {liveSizing.inverter_type === "micro" ? "Microinversores" : "Inversores"}
                      </Label>
                      {inverterQuantity !== null ? (
                        <button
                          type="button"
                          onClick={() => setInverterQuantity(null)}
                          className="text-[10px] font-bold text-[#D97706] underline cursor-pointer"
                        >
                          Voltar p/ Auto
                        </button>
                      ) : (
                        <Badge variant="outline" className="text-[10px] bg-white">
                          Auto
                        </Badge>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        className="h-9 w-9 bg-white"
                        onClick={() =>
                          setInverterQuantity(
                            Math.max(1, (inverterQuantity ?? liveSizing.inverter_quantity ?? 1) - 1),
                          )
                        }
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </Button>
                      <Input
                        id="input-inverter-qty-override"
                        type="number"
                        min={1}
                        max={200}
                        value={inverterQuantity ?? liveSizing.inverter_quantity ?? 1}
                        onChange={(e) => {
                          const n = Number.parseInt(e.target.value, 10);
                          if (Number.isFinite(n) && n >= 1) setInverterQuantity(n);
                        }}
                        className="h-9 text-center font-mono font-bold bg-white"
                      />
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        className="h-9 w-9 bg-white"
                        onClick={() =>
                          setInverterQuantity(
                            (inverterQuantity ?? liveSizing.inverter_quantity ?? 1) + 1,
                          )
                        }
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </div>

                  {/* Estrutura */}
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-2">
                    <Label
                      htmlFor="select-structure-type"
                      className="text-xs font-bold text-[#11182B] flex items-center gap-1.5"
                    >
                      <Wrench className="h-3.5 w-3.5 text-[#F5A114]" />
                      Tipo de Estrutura
                    </Label>
                    <Select
                      id="select-structure-type"
                      value={structureType}
                      onChange={(e) => setStructureType(e.target.value)}
                      className="h-9 text-xs bg-white"
                    >
                      {ROOF_STRUCTURE_TYPES.map((st) => (
                        <option key={st} value={st}>
                          {st}
                        </option>
                      ))}
                    </Select>
                  </div>
                </div>
              </div>

              <Separator />

              <div className="space-y-2.5">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                  Parâmetros Elétricos e Climáticos (NBR 16690 / NBR 5410)
                </p>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 items-end">
                  <div className="space-y-1">
                    <Label htmlFor="input-pr-pct" className="text-xs whitespace-nowrap">
                      Eficiência PR (%)
                    </Label>
                    <Input
                      id="input-pr-pct"
                      type="number"
                      min={65}
                      max={88}
                      value={performanceRatioPct}
                      onChange={(e) => setPerformanceRatioPct(Number(e.target.value) || 78)}
                      className="h-9 font-mono text-xs"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="input-dc-dist" className="text-xs">
                      Cabo CC (m)
                    </Label>
                    <Input
                      id="input-dc-dist"
                      type="number"
                      min={2}
                      max={150}
                      value={dcCableDistanceM}
                      onChange={(e) => setDcCableDistanceM(Number(e.target.value) || 12)}
                      className="h-9 font-mono text-xs"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="input-ac-dist" className="text-xs">
                      Cabo CA (m)
                    </Label>
                    <Input
                      id="input-ac-dist"
                      type="number"
                      min={2}
                      max={150}
                      value={acCableDistanceM}
                      onChange={(e) => setAcCableDistanceM(Number(e.target.value) || 15)}
                      className="h-9 font-mono text-xs"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="input-min-ambient-temp" className="text-xs">
                      Temp. Mínima (°C)
                    </Label>
                    <Input
                      id="input-min-ambient-temp"
                      type="number"
                      min={-10}
                      max={25}
                      value={temperatureInput}
                      onChange={(e) => setTemperatureInput(e.target.value)}
                      onBlur={() => setTemperatureInput(String(Math.min(25, Math.max(-10, minAmbientTempC))))}
                      className="h-9 font-mono text-xs"
                    />
                  </div>
                </div>
              </div>

              {liveSizing.engineering_notes && liveSizing.engineering_notes.length > 0 && (
                <>
                  <Separator />
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                      Observações de Engenharia
                    </p>
                    {liveSizing.engineering_notes.map((note, idx) => (
                      <div key={idx} className="flex items-start gap-2 text-xs text-[#475569]">
                        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#64748B]" />
                        <span>{note}</span>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
          )}

          {/* Rodapé discreto de fornecedores */}
          {suppliers.length > 0 && (
            <div className="flex items-center gap-2 pt-1 text-[11px] text-[#64748B]">
              <Building2 className="h-3.5 w-3.5 shrink-0 text-[#94A3B8]" />
              <span className="truncate">
                Catálogo sincronizado com {suppliers.length} grandes distribuidores do Brasil (
                {officialPdfCount} datasheets oficiais em PDF).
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
