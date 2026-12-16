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
  Filter,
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
  Sparkles,
  Star,
  Wrench,
  X,
  Zap,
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
  type EquipmentSyncResponse,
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
  return "String On-Grid";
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
  if (c.includes("bif") && p.includes("trif")) return false;
  if (c.includes("mono") && p.includes("trif")) return false;
  return true;
}

export function CompleteSizingTab({
  project,
  onProjectUpdated,
  onNavigateTab,
}: CompleteSizingTabProps) {
  const initialSizing = project.sizing_details;
  const homConfig = (project.homologation_config || {}) as Record<string, unknown>;

  // Biblioteca e Fornecedores
  const [library, setLibrary] = useState<EquipmentDocument[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierInfo[]>([]);
  const [loadingLib, setLoadingLib] = useState(true);
  const [syncingSuppliers, setSyncingSuppliers] = useState(false);
  const [syncInfo, setSyncInfo] = useState<EquipmentSyncResponse | null>(null);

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
  const [minAmbientTempC, setMinAmbientTempC] = useState<number>(
    initialSizing?.min_ambient_temp_c ?? Number(homConfig.min_ambient_temp_c || 5),
  );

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

  // Formulário rápido para cadastrar equipamento próprio com PDF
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

  // Recalcula ao vivo quando o integrador altera equipamento ou parâmetros de engenharia
  useEffect(() => {
    if (firstCalcRef.current) {
      firstCalcRef.current = false;
      return;
    }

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
          setLiveSizing(res);
        })
        .catch((err) => {
          setFeedback({
            type: "error",
            text:
              err instanceof Error
                ? err.message
                : "Erro ao recalcular o dimensionamento completo.",
          });
        })
        .finally(() => setCalculating(false));
    }, 180);

    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentInputsSignature]);

  const allModules = useMemo(
    () => library.filter((d) => d.category === "module"),
    [library],
  );
  const allInverters = useMemo(
    () => library.filter((d) => d.category === "inverter"),
    [library],
  );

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
        const hay = `${doc.brand} ${doc.model_name} ${doc.power_label} ${doc.inmetro_registry} ${doc.specs_json?.technology || ""} ${(doc.suppliers_json || []).join(" ")}`.toLowerCase();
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
        const hay = `${doc.brand} ${doc.model_name} ${doc.power_label} ${doc.inmetro_registry} ${doc.specs_json?.phase || ""} ${doc.specs_json?.inverter_type || ""} ${(doc.suppliers_json || []).join(" ")}`.toLowerCase();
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
      setSyncInfo(res);
      setSuppliers(res.suppliers);
      const updatedDocs = await listEquipmentLibrary();
      setLibrary(updatedDocs);
      setFeedback({
        type: "success",
        text: `Sincronização concluída! ${res.total_synced} equipamentos mais usados no Brasil (${res.total_modules} módulos e ${res.total_inverters} inversores) atualizados com ${res.official_datasheets_count} datasheets oficiais em PDF de ${res.suppliers_count} grandes distribuidores.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text:
          err instanceof Error
            ? err.message
            : "Erro ao sincronizar equipamentos com os fornecedores.",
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
    // Ao trocar de inversor (ex: string -> microinversor), volta quantidade de inversores para automático para evitar conflito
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
        text: `Dimensionamento completo aplicado ao projeto ${updated.code}! Os datasheets de "${updated.sizing_details.module_model}" e "${updated.inverter_model}" já estão vinculados à Proposta, CAD, ART e Dossiê de Homologação.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text:
          err instanceof Error
            ? err.message
            : "Erro ao aplicar o dimensionamento completo no projeto.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateCustomEquipment(e: React.FormEvent) {
    e.preventDefault();
    if (!customBrand.trim() || !customModel.trim()) {
      setFeedback({
        type: "error",
        text: "Informe o fabricante e o modelo do equipamento para cadastrar na biblioteca.",
      });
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
              technology: "Personalizado Integradora",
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
        text: `Equipamento "${created.model_name}" salvo na biblioteca da sua empresa e selecionado neste dimensionamento!`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao cadastrar equipamento na biblioteca.",
      });
    } finally {
      setCreatingCustom(false);
    }
  }

  return (
    <div id="complete-sizing-tab" className="space-y-6">
      {/* Feedback Banner */}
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
            className="text-current opacity-60 hover:opacity-100 cursor-pointer"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* 1. Barra de Sincronização com Grandes Fornecedores Solares do Brasil */}
      <Card id="card-supplier-sync" className="border-[#CBD5E1] overflow-hidden">
        <CardHeader className="bg-gradient-to-r from-[#0F172A] via-[#172542] to-[#0F172A] text-white pb-4">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="amber" className="text-[10px]">
                  <Sparkles className="h-3 w-3" />
                  Catálogo Sincronizado Brasil
                </Badge>
                <Badge
                  variant="outline"
                  className="border-emerald-400/30 bg-emerald-500/15 text-emerald-200 text-[10px]"
                >
                  <FileCheck2 className="h-3 w-3" />
                  {officialPdfCount} Datasheets Oficiais PDF
                </Badge>
                <span className="text-[11px] text-slate-300 font-mono">
                  {allModules.length} módulos · {allInverters.length} inversores · {suppliers.length || 10} distribuidores
                </span>
              </div>
              <CardTitle className="text-white text-lg">
                Dimensionamento Completo &amp; Biblioteca de Equipamentos
              </CardTitle>
              <CardDescription className="text-slate-300 text-xs">
                Escolha exatamente os equipamentos que deseja projetar, consulte os datasheets oficiais
                dos fabricantes e envie tudo automaticamente para o Dossiê de Homologação.
              </CardDescription>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button
                id="btn-sync-suppliers"
                type="button"
                variant="default"
                size="sm"
                disabled={syncingSuppliers}
                onClick={handleSyncSuppliers}
                className="bg-[#F59E0B] text-[#0F172A] hover:bg-[#D97706] font-bold"
              >
                {syncingSuppliers ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <RefreshCw className="h-3.5 w-3.5" />
                )}
                Sincronizar Fornecedores Brasil
              </Button>
              <Button
                id="btn-open-custom-equipment"
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setShowCustomForm((v) => !v)}
                className="border-white/20 bg-white/10 text-white hover:bg-white/20 hover:text-white"
              >
                <Plus className="h-3.5 w-3.5" />
                Cadastrar Equipamento
              </Button>
            </div>
          </div>
        </CardHeader>

        <CardContent className="p-4 space-y-3 bg-[#F8FAFC]">
          {/* Filtro por Grande Distribuidor Solar Brasileiro */}
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#475569]">
                <Building2 className="h-3.5 w-3.5 text-[#F59E0B]" />
                Filtrar por Distribuidor Solar (Brasil):
              </span>
              {syncInfo && (
                <span className="text-[11px] font-medium text-[#047857]">
                  Última sincronização: {syncInfo.total_synced} equipamentos ({syncInfo.official_datasheets_count} PDFs oficiais)
                </span>
              )}
            </div>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => setSelectedSupplier("ALL")}
                className={cn(
                  "rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-all cursor-pointer",
                  selectedSupplier === "ALL"
                    ? "border-[#0F172A] bg-[#0F172A] text-white shadow-xs"
                    : "border-[#CBD5E1] bg-white text-[#475569] hover:border-[#0F172A] hover:text-[#0F172A]",
                )}
              >
                Todos os Distribuidores
              </button>
              {suppliers.map((sup) => (
                <button
                  key={sup.id}
                  id={`btn-supplier-filter-${sup.id}`}
                  type="button"
                  title={`${sup.segment} — Marcas: ${sup.top_brands.join(", ")}`}
                  onClick={() =>
                    setSelectedSupplier((curr) => (curr === sup.name ? "ALL" : sup.name))
                  }
                  className={cn(
                    "rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-all cursor-pointer",
                    selectedSupplier === sup.name
                      ? "border-[#F59E0B] bg-[#FEF3C7] text-[#92400E] shadow-xs"
                      : "border-[#E2E8F0] bg-white text-[#475569] hover:border-[#F59E0B] hover:text-[#0F172A]",
                  )}
                >
                  {sup.name}
                </button>
              ))}
            </div>
          </div>

          {/* Formulário inline para cadastro de equipamento próprio */}
          {showCustomForm && (
            <form
              id="form-custom-equipment"
              onSubmit={handleCreateCustomEquipment}
              className="mt-3 rounded-xl border border-[#F59E0B]/50 bg-white p-4 space-y-3 shadow-xs"
            >
              <div className="flex items-center justify-between">
                <p className="text-xs font-bold text-[#0F172A]">
                  Cadastrar Equipamento Próprio com Datasheet PDF na Biblioteca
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
                    <option value="module">Módulo Fotovoltaico</option>
                    <option value="inverter">Inversor / Micro / Híbrido</option>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label className="text-[11px]">Fabricante *</Label>
                  <Input
                    value={customBrand}
                    onChange={(e) => setCustomBrand(e.target.value)}
                    placeholder="Ex: Astronergy / Sungrow"
                    className="h-9 text-xs"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-[11px]">Modelo Completo *</Label>
                  <Input
                    value={customModel}
                    onChange={(e) => setCustomModel(e.target.value)}
                    placeholder={
                      customCategory === "module"
                        ? "Ex: Astronergy ASTRO N5 585W"
                        : "Ex: Sungrow SG6.0RS (6,0 kW)"
                    }
                    className="h-9 text-xs"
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
                    className="h-9 font-mono text-xs"
                  />
                </div>

                <div className="space-y-1">
                  <Label className="text-[11px]">
                    {customCategory === "module" ? "Voc STC (V)" : "Máx. Tensão CC (V)"}
                  </Label>
                  <Input
                    type="number"
                    step="0.1"
                    value={customVocOrMaxDc}
                    onChange={(e) => setCustomVocOrMaxDc(e.target.value)}
                    className="h-9 font-mono text-xs"
                  />
                </div>

                {customCategory === "inverter" && (
                  <>
                    <div className="space-y-1">
                      <Label className="text-[11px]">Topologia</Label>
                      <Select
                        value={customInverterType}
                        onChange={(e) =>
                          setCustomInverterType(e.target.value as InverterTopologyType)
                        }
                      >
                        <option value="string">String On-Grid</option>
                        <option value="micro">Microinversor</option>
                        <option value="hybrid">Híbrido</option>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[11px]">Rede / Fase</Label>
                      <Select value={customPhase} onChange={(e) => setCustomPhase(e.target.value)}>
                        <option value="Monofásico 220V">Monofásico / Bifásico 220V</option>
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
                    placeholder="Ex: 009120/2025 — Portaria 140/2022"
                    className="h-9 font-mono text-xs"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label className="text-[11px]">Datasheet Oficial (PDF)</Label>
                  <input
                    type="file"
                    accept="application/pdf"
                    onChange={(e) => setCustomDatasheetFile(e.target.files?.[0] || null)}
                    className="block w-full text-xs text-[#475569] file:mr-2 file:rounded-md file:border-0 file:bg-[#0F172A] file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-white"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-[11px]">Certificado INMETRO (PDF opcional)</Label>
                  <input
                    type="file"
                    accept="application/pdf"
                    onChange={(e) => setCustomInmetroFile(e.target.files?.[0] || null)}
                    className="block w-full text-xs text-[#475569] file:mr-2 file:rounded-md file:border-0 file:bg-[#10B981] file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-white"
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
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Save className="h-3.5 w-3.5" />
                  )}
                  Salvar e Selecionar
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>

      {/* 2. Painel Ao Vivo: Resumo de Engenharia + Datasheets Prontos p/ Averiguação & Dossiê */}
      <Card id="card-complete-sizing-summary" className="border-[#0F172A]/20 shadow-sm">
        <CardHeader className="pb-3 border-b border-[#E2E8F0] bg-white">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#0F172A] text-[#F59E0B]">
                <Zap className="h-4 w-4" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle className="text-base">
                    Configuração Ativa &amp; Verificação NBR 16690 / NBR 5410
                  </CardTitle>
                  {calculating && <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />}
                  {hasUnsavedChanges ? (
                    <Badge variant="amber" className="text-[10px]">
                      Alterações não aplicadas
                    </Badge>
                  ) : (
                    <Badge variant="emerald" className="text-[10px]">
                      Aplicado no projeto
                    </Badge>
                  )}
                </div>
                <CardDescription className="text-xs">
                  {project.utility_company} · {project.connection_type} ({liveSizing.nominal_voltage_v}V) ·
                  Consumo médio {formatNumberBR(project.average_consumption_kwh, 0)} kWh/mês
                </CardDescription>
              </div>
            </div>

            <Button
              id="btn-save-complete-sizing"
              type="button"
              size="default"
              disabled={saving || calculating}
              onClick={handleSaveSizingToProject}
              className="shrink-0 bg-[#0F172A] text-white hover:bg-[#1E293B]"
            >
              {saving ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />
                  Aplicando...
                </>
              ) : (
                <>
                  <Save className="h-4 w-4 text-[#F59E0B]" />
                  Aplicar Dimensionamento no Projeto &amp; Dossiê
                </>
              )}
            </Button>
          </div>
        </CardHeader>

        <CardContent className="p-4 sm:p-5 space-y-5">
          {/* KPIs Principais */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 2xl:grid-cols-4">
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 min-w-0">
              <p className="text-[10px] font-bold uppercase tracking-wide text-[#64748B]">
                Potência Instalada
              </p>
              <p
                id="complete-sizing-kwp"
                className="mt-1 font-mono text-xl font-extrabold text-[#0F172A] tabular-nums"
              >
                {formatNumberBR(liveSizing.system_power_kwp, 2)} kWp
              </p>
              <p className="text-[11px] text-[#64748B]">
                {liveSizing.module_count} × {liveSizing.module_power_wp} Wp ·{" "}
                {formatNumberBR(liveSizing.estimated_roof_area_m2, 1)} m²
              </p>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 min-w-0">
              <p className="text-[10px] font-bold uppercase tracking-wide text-[#64748B]">
                Geração Estimada
              </p>
              <p className="mt-1 font-mono text-xl font-extrabold text-[#0F172A] tabular-nums">
                {formatNumberBR(liveSizing.estimated_monthly_generation_kwh, 0)}{" "}
                <span className="text-xs font-semibold text-[#64748B]">kWh/mês</span>
              </p>
              <p className="text-[11px] text-[#64748B]">
                Compensação ~{formatNumberBR(liveSizing.energy_offset_percent, 0)}% · PR{" "}
                {Math.round(liveSizing.performance_ratio * 100)}%
              </p>
            </div>

            <div className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5]/70 p-3.5 min-w-0">
              <p className="text-[10px] font-bold uppercase tracking-wide text-[#047857]">
                Economia Estimada
              </p>
              <p className="mt-1 font-mono text-xl font-extrabold text-[#047857] tabular-nums">
                {formatCurrencyBRL(liveSizing.estimated_monthly_savings_brl)}
                <span className="text-xs font-semibold">/mês</span>
              </p>
              <p className="text-[11px] text-[#065F46] font-mono">
                Payback ~{formatNumberBR(liveSizing.estimated_payback_years, 1)} anos
              </p>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 min-w-0">
              <p className="text-[10px] font-bold uppercase tracking-wide text-[#64748B]">
                Proteção CA &amp; Cabos
              </p>
              <p className="mt-1 font-mono text-base font-extrabold text-[#0F172A] tabular-nums">
                {liveSizing.breaker_rating_a}A · {liveSizing.ac_cable_section_mm2}mm² CA
              </p>
              <p className="text-[11px] text-[#64748B]">
                CC {liveSizing.dc_cable_section_mm2}mm² · ΔV CA{" "}
                {formatNumberBR(liveSizing.voltage_drop_percent, 2)}%
              </p>
            </div>
          </div>

          {/* Verificações Técnicas Automáticas (FDI, Voc_max, MPPT, Fase, Strings) */}
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 2xl:grid-cols-4">
            <div
              className={cn(
                "rounded-lg border px-3 py-2.5 text-xs min-w-0",
                liveSizing.fdi_status === "error"
                  ? "border-red-300 bg-red-50 text-red-800"
                  : liveSizing.fdi_status === "warning"
                    ? "border-amber-300 bg-amber-50 text-amber-900"
                    : "border-[#A7F3D0] bg-[#ECFDF5]/60 text-[#065F46]",
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-0.5 font-bold">
                <span>FDI (CC/CA)</span>
                <span className="font-mono whitespace-nowrap">
                  {formatNumberBR(liveSizing.fdi_percent, 1)}%
                </span>
              </div>
              <p className="mt-0.5 text-[11px] opacity-90">
                {liveSizing.fdi_status === "error"
                  ? "Fora do limite do inversor"
                  : liveSizing.fdi_status === "warning"
                    ? "Oversizing elevado / subdimensionado"
                    : "Faixa ideal de operação"}
              </p>
            </div>

            <div
              className={cn(
                "rounded-lg border px-3 py-2.5 text-xs min-w-0",
                liveSizing.voc_within_limit === false
                  ? "border-red-300 bg-red-50 text-red-800"
                  : "border-[#A7F3D0] bg-[#ECFDF5]/60 text-[#065F46]",
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-0.5 font-bold">
                <span>Voc,máx ({liveSizing.min_ambient_temp_c ?? minAmbientTempC}°C)</span>
                <span className="font-mono whitespace-nowrap">
                  {formatNumberBR(liveSizing.voc_max_corrected_v || 0, 1)} V
                </span>
              </div>
              <p className="mt-0.5 text-[11px] opacity-90">
                Limite inversor: {liveSizing.inverter_max_dc_v || 600} V CC
              </p>
            </div>

            <div
              className={cn(
                "rounded-lg border px-3 py-2.5 text-xs min-w-0",
                liveSizing.mppt_current_compatible === false
                  ? "border-amber-300 bg-amber-50 text-amber-900"
                  : "border-[#A7F3D0] bg-[#ECFDF5]/60 text-[#065F46]",
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-0.5 font-bold">
                <span>Corrente MPPT</span>
                <span className="font-mono whitespace-nowrap">
                  {formatNumberBR(liveSizing.module_imp_a || 13.2, 1)}A /{" "}
                  {formatNumberBR(liveSizing.inverter_max_input_current_a || 16, 1)}A
                </span>
              </div>
              <p className="mt-0.5 text-[11px] opacity-90">
                {liveSizing.mppt_current_compatible === false
                  ? "Verifique corrente máxima por MPPT"
                  : "Compatível com entradas MPPT"}
              </p>
            </div>

            <div
              className={cn(
                "rounded-lg border px-3 py-2.5 text-xs min-w-0",
                liveSizing.phase_compatible === false
                  ? "border-amber-300 bg-amber-50 text-amber-900"
                  : "border-[#A7F3D0] bg-[#ECFDF5]/60 text-[#065F46]",
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-0.5 font-bold">
                <span>Topologia / Fase</span>
                <span className="font-mono text-[11px]">{liveSizing.inverter_phase}</span>
              </div>
              <p className="mt-0.5 text-[11px] opacity-90 leading-snug">
                {liveSizing.string_configuration}
              </p>
            </div>
          </div>

          {/* Datasheets Selecionados (Averiguação Imediata + Inclusão Automática no Dossiê) */}
          <div className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-3.5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FileCheck2 className="h-4 w-4 text-[#10B981]" />
                <span className="text-xs font-bold uppercase tracking-wider text-[#0F172A]">
                  Equipamentos Selecionados &amp; Datasheets no Dossiê
                </span>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant="emerald" className="text-[10px]">
                  <CheckCircle2 className="h-3 w-3" />
                  Inclusos em 05_Datasheets_e_Inmetro.pdf
                </Badge>
                {onNavigateTab && (
                  <button
                    type="button"
                    onClick={() => onNavigateTab("homologacao")}
                    className="text-[11px] font-semibold text-[#0F172A] underline hover:text-[#D97706] cursor-pointer"
                  >
                    Ir ao Dossiê →
                  </button>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {/* Card Módulo Ativo */}
              <div className="flex flex-col justify-between gap-2.5 rounded-xl border border-[#E2E8F0] bg-white p-3">
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase text-[#64748B]">
                      <Grid2x2 className="h-3.5 w-3.5 text-[#F59E0B]" />
                      Módulo ({liveSizing.module_count} un.)
                    </span>
                    <Badge variant="amber" className="font-mono text-[10px]">
                      {liveSizing.module_power_wp} Wp
                    </Badge>
                  </div>
                  <p id="selected-module-title" className="text-sm font-bold text-[#0F172A]">
                    {liveSizing.module_model}
                  </p>
                  <p className="font-mono text-[11px] text-[#475569]">
                    Voc {formatNumberBR(liveSizing.module_voc_v || 50.1, 2)}V · Vmpp{" "}
                    {formatNumberBR(liveSizing.module_vmpp_v || 42.1, 2)}V · Isc{" "}
                    {formatNumberBR(liveSizing.module_isc_a || 14.0, 2)}A · Ef.{" "}
                    {formatNumberBR(liveSizing.module_efficiency_pct || 21.8, 1)}%
                  </p>
                  {liveSizing.module_inmetro_registry && (
                    <p className="text-[11px] text-[#64748B] truncate">
                      INMETRO: <span className="font-mono">{liveSizing.module_inmetro_registry}</span>
                    </p>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <Button
                    id="btn-inspect-selected-module-datasheet"
                    type="button"
                    size="sm"
                    variant="navy"
                    disabled={!liveSizing.module_datasheet_url && !activeModuleDoc?.datasheet_url}
                    onClick={() => openSelectedSummaryPreview("module", "datasheet")}
                    className="h-8 text-xs"
                  >
                    <Eye className="h-3.5 w-3.5 text-[#F59E0B]" />
                    Averiguar Datasheet
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={!liveSizing.module_inmetro_url && !activeModuleDoc?.inmetro_url}
                    onClick={() => openSelectedSummaryPreview("module", "inmetro")}
                    className="h-8 text-xs"
                  >
                    <ShieldCheck className="h-3.5 w-3.5 text-[#10B981]" />
                    INMETRO
                  </Button>
                </div>
              </div>

              {/* Card Inversor Ativo */}
              <div className="flex flex-col justify-between gap-2.5 rounded-xl border border-[#E2E8F0] bg-white p-3">
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase text-[#64748B]">
                      <Cpu className="h-3.5 w-3.5 text-[#0F172A]" />
                      Inversor ({liveSizing.inverter_quantity || 1} un.)
                    </span>
                    <div className="flex items-center gap-1.5">
                      <Badge
                        variant={getInverterTopologyBadgeVariant(liveSizing.inverter_type)}
                        className="text-[10px]"
                      >
                        {getInverterTopologyLabel(liveSizing.inverter_type)}
                      </Badge>
                      <Badge variant="outline" className="font-mono text-[10px]">
                        {formatNumberBR(liveSizing.inverter_power_kw, 1)} kW
                      </Badge>
                    </div>
                  </div>
                  <p id="selected-inverter-title" className="text-sm font-bold text-[#0F172A]">
                    {liveSizing.inverter_model}
                  </p>
                  <p className="font-mono text-[11px] text-[#475569]">
                    {liveSizing.inverter_phase} · {liveSizing.inverter_mppt_count} MPPT · Máx CC{" "}
                    {liveSizing.inverter_max_dc_v || 600}V · Faixa{" "}
                    {liveSizing.inverter_mppt_range_v || "80–550 V"}
                  </p>
                  {liveSizing.inverter_inmetro_registry && (
                    <p className="text-[11px] text-[#64748B] truncate">
                      INMETRO:{" "}
                      <span className="font-mono">{liveSizing.inverter_inmetro_registry}</span>
                    </p>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <Button
                    id="btn-inspect-selected-inverter-datasheet"
                    type="button"
                    size="sm"
                    variant="navy"
                    disabled={
                      !liveSizing.inverter_datasheet_url && !activeInverterDoc?.datasheet_url
                    }
                    onClick={() => openSelectedSummaryPreview("inverter", "datasheet")}
                    className="h-8 text-xs"
                  >
                    <Eye className="h-3.5 w-3.5 text-[#F59E0B]" />
                    Averiguar Datasheet
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={!liveSizing.inverter_inmetro_url && !activeInverterDoc?.inmetro_url}
                    onClick={() => openSelectedSummaryPreview("inverter", "inmetro")}
                    className="h-8 text-xs"
                  >
                    <ShieldCheck className="h-3.5 w-3.5 text-[#10B981]" />
                    INMETRO
                  </Button>
                </div>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 3. Seleção de Módulo Fotovoltaico */}
      <Card id="section-select-module">
        <CardHeader className="pb-3">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Grid2x2 className="h-4 w-4 text-[#F59E0B]" />
                1. Selecionar Módulo Fotovoltaico ({filteredModules.length} disponíveis)
              </CardTitle>
              <CardDescription className="text-xs">
                Módulos Tier-1 mais vendidos pelos grandes distribuidores no Brasil, ordenados por
                popularidade.
              </CardDescription>
            </div>
            <button
              id="toggle-popular-modules"
              type="button"
              onClick={() => setModulePopularOnly((v) => !v)}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-bold transition-all cursor-pointer shrink-0",
                modulePopularOnly
                  ? "border-[#F59E0B] bg-[#FEF3C7] text-[#92400E]"
                  : "border-[#CBD5E1] bg-white text-[#475569] hover:border-[#F59E0B]",
              )}
            >
              <Star className={cn("h-3.5 w-3.5", modulePopularOnly && "fill-[#F59E0B] text-[#F59E0B]")} />
              Mais Usados no Brasil
            </button>
          </div>

          <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-12">
            <div className="relative sm:col-span-8">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#94A3B8]" />
              <Input
                id="search-module-input"
                value={moduleSearch}
                onChange={(e) => setModuleSearch(e.target.value)}
                placeholder="Buscar módulo por marca, potência (585W, 610W), N-Type, Bifacial..."
                className="pl-9 h-9 text-xs"
              />
            </div>
            <div className="sm:col-span-4">
              <Select
                id="filter-module-brand"
                value={moduleBrand}
                onChange={(e) => setModuleBrand(e.target.value)}
                className="h-9 text-xs"
              >
                <option value="ALL">Todas as marcas ({moduleBrands.length})</option>
                {moduleBrands.map((b) => (
                  <option key={b} value={b}>
                    {b}
                  </option>
                ))}
              </Select>
            </div>
          </div>
        </CardHeader>

        <CardContent>
          {loadingLib ? (
            <div className="flex items-center justify-center py-10 text-xs text-[#64748B] gap-2">
              <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />
              Carregando catálogo sincronizado de módulos...
            </div>
          ) : filteredModules.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] p-6 text-center text-xs text-[#64748B]">
              Nenhum módulo encontrado para os filtros aplicados.{" "}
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
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 max-h-[420px] overflow-y-auto pr-1">
              {filteredModules.map((doc) => {
                const isSelected =
                  (liveSizing.selected_module_doc_id || selectedModuleDocId) === doc.id;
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
                        ? "border-[#0F172A] bg-[#FFFBEB]/70 ring-2 ring-[#F59E0B]/60 shadow-xs"
                        : "border-[#E2E8F0] bg-white hover:border-[#94A3B8] hover:bg-[#F8FAFC]/60",
                    )}
                  >
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge variant="navy" className="font-mono text-[10px]">
                            {doc.power_label}
                          </Badge>
                          {doc.is_popular && (
                            <Badge variant="amber" className="text-[10px]">
                              <Star className="h-2.5 w-2.5 fill-current" />
                              Mais Usado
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
                            Selecionado
                          </span>
                        )}
                      </div>

                      <div>
                        <p className="text-sm font-bold text-[#0F172A] leading-snug">
                          {doc.model_name}
                        </p>
                        <p className="text-[11px] text-[#64748B]">
                          {doc.brand}
                          {specs.technology ? ` · ${specs.technology}` : ""}
                          {specs.bifacial ? " · Bifacial" : ""}
                        </p>
                      </div>

                      <div className="flex flex-wrap gap-1.5 font-mono text-[10px] text-[#334155]">
                        {specs.voc_v && (
                          <span className="rounded bg-[#F1F5F9] px-1.5 py-0.5">
                            Voc {formatNumberBR(specs.voc_v, 1)}V
                          </span>
                        )}
                        {specs.vmpp_v && (
                          <span className="rounded bg-[#F1F5F9] px-1.5 py-0.5">
                            Vmpp {formatNumberBR(specs.vmpp_v, 1)}V
                          </span>
                        )}
                        {specs.isc_a && (
                          <span className="rounded bg-[#F1F5F9] px-1.5 py-0.5">
                            Isc {formatNumberBR(specs.isc_a, 1)}A
                          </span>
                        )}
                        {specs.efficiency_pct && (
                          <span className="rounded bg-[#ECFDF5] text-[#047857] px-1.5 py-0.5 font-semibold">
                            Ef. {formatNumberBR(specs.efficiency_pct, 1)}%
                          </span>
                        )}
                      </div>

                      {doc.suppliers_json && doc.suppliers_json.length > 0 && (
                        <p className="text-[10px] text-[#64748B] truncate">
                          Distribuidores: {doc.suppliers_json.slice(0, 3).join(", ")}
                          {doc.suppliers_json.length > 3
                            ? ` +${doc.suppliers_json.length - 3}`
                            : ""}
                        </p>
                      )}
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
                            className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-2 py-1 text-[11px] font-semibold text-[#0F172A] hover:border-[#F59E0B] hover:bg-[#FFFBEB] transition-colors cursor-pointer"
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
                            className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-2 py-1 text-[11px] font-semibold text-[#047857] hover:border-[#10B981] hover:bg-[#ECFDF5] transition-colors cursor-pointer"
                          >
                            <ShieldCheck className="h-3 w-3" />
                            INMETRO
                          </button>
                        )}
                      </div>
                      <span className="text-[11px] font-bold text-[#0F172A]">
                        {isSelected ? "Ativo no projeto" : "Usar módulo →"}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* 4. Seleção de Inversor / Microinversor / Híbrido */}
      <Card id="section-select-inverter">
        <CardHeader className="pb-3">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Cpu className="h-4 w-4 text-[#F59E0B]" />
                2. Selecionar Inversor / Microinversor / Híbrido ({filteredInverters.length}{" "}
                disponíveis)
              </CardTitle>
              <CardDescription className="text-xs">
                Escolha o inversor desejado ou use a seleção automática por potência e tensão da
                concessionária ({project.connection_type}).
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <button
                id="toggle-popular-inverters"
                type="button"
                onClick={() => setInverterPopularOnly((v) => !v)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-bold transition-all cursor-pointer",
                  inverterPopularOnly
                    ? "border-[#F59E0B] bg-[#FEF3C7] text-[#92400E]"
                    : "border-[#CBD5E1] bg-white text-[#475569] hover:border-[#F59E0B]",
                )}
              >
                <Star
                  className={cn(
                    "h-3.5 w-3.5",
                    inverterPopularOnly && "fill-[#F59E0B] text-[#F59E0B]",
                  )}
                />
                Mais Usados
              </button>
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
                <RotateCcw className="h-3.5 w-3.5" />
                Seleção Automática
              </Button>
            </div>
          </div>

          {/* Sub-abas de topologia + busca */}
          <div className="mt-3 space-y-2.5">
            <div className="flex flex-wrap items-center gap-1.5">
              <Filter className="h-3.5 w-3.5 text-[#64748B] mr-0.5" />
              {(
                [
                  { id: "ALL", label: "Todos os Tipos" },
                  { id: "string", label: "String On-Grid" },
                  { id: "micro", label: "Microinversores (MLPE)" },
                  { id: "hybrid", label: "Híbridos (Baterias)" },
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
                      ? "border-[#0F172A] bg-[#0F172A] text-white shadow-xs"
                      : "border-[#E2E8F0] bg-[#F8FAFC] text-[#475569] hover:border-[#0F172A]",
                  )}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-12">
              <div className="relative sm:col-span-8">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#94A3B8]" />
                <Input
                  id="search-inverter-input"
                  value={inverterSearch}
                  onChange={(e) => setInverterSearch(e.target.value)}
                  placeholder="Buscar inversor por marca (Growatt, Solis, Sungrow, Deye, Hoymiles, WEG, Fronius...), kW ou fase..."
                  className="pl-9 h-9 text-xs"
                />
              </div>
              <div className="sm:col-span-4">
                <Select
                  id="filter-inverter-brand"
                  value={inverterBrand}
                  onChange={(e) => setInverterBrand(e.target.value)}
                  className="h-9 text-xs"
                >
                  <option value="ALL">Todas as marcas ({inverterBrands.length})</option>
                  {inverterBrands.map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </Select>
              </div>
            </div>
          </div>
        </CardHeader>

        <CardContent>
          {loadingLib ? (
            <div className="flex items-center justify-center py-10 text-xs text-[#64748B] gap-2">
              <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />
              Carregando catálogo sincronizado de inversores...
            </div>
          ) : filteredInverters.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] p-6 text-center text-xs text-[#64748B]">
              Nenhum inversor encontrado para os filtros aplicados.{" "}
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
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 max-h-[450px] overflow-y-auto pr-1">
              {filteredInverters.map((doc) => {
                const isSelected =
                  (liveSizing.selected_inverter_doc_id || selectedInverterDocId) === doc.id;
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
                        ? "border-[#0F172A] bg-[#FFFBEB]/70 ring-2 ring-[#F59E0B]/60 shadow-xs"
                        : "border-[#E2E8F0] bg-white hover:border-[#94A3B8] hover:bg-[#F8FAFC]/60",
                    )}
                  >
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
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
                          {doc.is_popular && (
                            <Badge variant="amber" className="text-[10px]">
                              <Star className="h-2.5 w-2.5 fill-current" />
                              Mais Usado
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
                            Selecionado
                          </span>
                        )}
                      </div>

                      <div>
                        <p className="text-sm font-bold text-[#0F172A] leading-snug">
                          {doc.model_name}
                        </p>
                        <p className="text-[11px] text-[#64748B]">
                          {doc.brand} · {specs.phase || "220V"}
                          {!phaseOk && (
                            <span className="ml-1.5 font-semibold text-amber-700">
                              (Requer rede trifásica)
                            </span>
                          )}
                        </p>
                      </div>

                      <div className="flex flex-wrap gap-1.5 font-mono text-[10px] text-[#334155]">
                        {specs.mppt_count && (
                          <span className="rounded bg-[#F1F5F9] px-1.5 py-0.5">
                            {specs.mppt_count} MPPT
                          </span>
                        )}
                        {specs.max_dc_voltage_v && (
                          <span className="rounded bg-[#F1F5F9] px-1.5 py-0.5">
                            Máx {specs.max_dc_voltage_v}V CC
                          </span>
                        )}
                        {specs.max_input_current_a && (
                          <span className="rounded bg-[#F1F5F9] px-1.5 py-0.5">
                            I_mppt {formatNumberBR(specs.max_input_current_a, 1)}A
                          </span>
                        )}
                        {specs.warranty_years && (
                          <span className="rounded bg-[#ECFDF5] text-[#047857] px-1.5 py-0.5 font-semibold">
                            Gar. {specs.warranty_years}a
                          </span>
                        )}
                      </div>

                      {doc.suppliers_json && doc.suppliers_json.length > 0 && (
                        <p className="text-[10px] text-[#64748B] truncate">
                          Distribuidores: {doc.suppliers_json.slice(0, 3).join(", ")}
                          {doc.suppliers_json.length > 3
                            ? ` +${doc.suppliers_json.length - 3}`
                            : ""}
                        </p>
                      )}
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
                            className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-2 py-1 text-[11px] font-semibold text-[#0F172A] hover:border-[#F59E0B] hover:bg-[#FFFBEB] transition-colors cursor-pointer"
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
                            className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-2 py-1 text-[11px] font-semibold text-[#047857] hover:border-[#10B981] hover:bg-[#ECFDF5] transition-colors cursor-pointer"
                          >
                            <ShieldCheck className="h-3 w-3" />
                            INMETRO
                          </button>
                        )}
                      </div>
                      <span className="text-[11px] font-bold text-[#0F172A]">
                        {isSelected ? "Ativo no projeto" : "Usar inversor →"}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* 5. Ajuste Fino de Engenharia, Quantidades & Estrutura */}
      <Card id="section-engineering-tuning">
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Sliders className="h-4 w-4 text-[#F59E0B]" />
            3. Ajuste Fino de Engenharia &amp; Estrutura de Fixação
          </CardTitle>
          <CardDescription className="text-xs">
            Personalize quantidades, tipo de telhado, perdas (PR), distâncias dos cabos e
            temperatura mínima local para cálculo exato de Voc,máx.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {/* Quantidade de Módulos */}
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 space-y-2">
              <div className="flex items-center justify-between">
                <Label className="text-xs font-bold text-[#0F172A]">Quantidade de Módulos</Label>
                {moduleCountOverride !== null ? (
                  <button
                    type="button"
                    onClick={() => setModuleCountOverride(null)}
                    className="text-[10px] font-bold text-[#D97706] underline cursor-pointer"
                  >
                    Voltar p/ Auto
                  </button>
                ) : (
                  <Badge variant="outline" className="text-[10px]">
                    Automático
                  </Badge>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className="h-9 w-9"
                  onClick={() =>
                    setModuleCountOverride(Math.max(1, (moduleCountOverride ?? liveSizing.module_count) - 1))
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
                  className="h-9 text-center font-mono font-bold"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className="h-9 w-9"
                  onClick={() =>
                    setModuleCountOverride((moduleCountOverride ?? liveSizing.module_count) + 1)
                  }
                >
                  <Plus className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>

            {/* Quantidade de Inversores / Microinversores */}
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 space-y-2">
              <div className="flex items-center justify-between">
                <Label className="text-xs font-bold text-[#0F172A]">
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
                  <Badge variant="outline" className="text-[10px]">
                    Automático
                  </Badge>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className="h-9 w-9"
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
                  className="h-9 text-center font-mono font-bold"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className="h-9 w-9"
                  onClick={() =>
                    setInverterQuantity((inverterQuantity ?? liveSizing.inverter_quantity ?? 1) + 1)
                  }
                >
                  <Plus className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>

            {/* Estrutura de Fixação */}
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 space-y-2">
              <Label htmlFor="select-structure-type" className="text-xs font-bold text-[#0F172A] flex items-center gap-1.5">
                <Wrench className="h-3.5 w-3.5 text-[#F59E0B]" />
                Estrutura de Fixação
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

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="space-y-1">
              <Label htmlFor="input-pr-pct" className="text-xs">
                Performance Ratio (%)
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
                Distância Cabo CC (m)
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
                Distância Cabo CA (m)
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
                Temp. Mínima Local (°C)
              </Label>
              <Input
                id="input-min-ambient-temp"
                type="number"
                min={-10}
                max={25}
                value={minAmbientTempC}
                onChange={(e) => setMinAmbientTempC(Number(e.target.value) || 5)}
                className="h-9 font-mono text-xs"
              />
            </div>
          </div>

          {liveSizing.engineering_notes && liveSizing.engineering_notes.length > 0 && (
            <>
              <Separator />
              <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[#475569]">
                  Notas de Engenharia &amp; Conformidade
                </p>
                {liveSizing.engineering_notes.map((note, idx) => (
                  <div
                    key={idx}
                    className="flex items-start gap-2 text-xs text-[#334155] leading-relaxed"
                  >
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#64748B]" />
                    <span>{note}</span>
                  </div>
                ))}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {/* Modal de Averiguação de Datasheet / Certificado INMETRO */}
      <DatasheetPreviewModal
        target={previewTarget}
        initialDoc={previewInitialDoc}
        onClose={() => setPreviewTarget(null)}
      />
    </div>
  );
}
