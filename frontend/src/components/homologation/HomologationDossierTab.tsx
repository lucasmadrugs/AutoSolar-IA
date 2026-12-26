"use client";

import { consumerClasses, withSavedValue } from "@/lib/utilityFields";
import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Archive,
  BookOpenCheck,
  Camera,
  CheckCircle2,
  Download,
  ExternalLink,
  Eye,
  FileCheck2,
  FileSpreadsheet,
  FileText,
  FolderArchive,
  Globe,
  Loader2,
  Plus,
  RefreshCw,
  Save,
  Scale,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  Upload,
  XCircle,
  Zap,
} from "lucide-react";

import { NORMA_CATEGORIA_MAP, NORMA_STATUS_META } from "@/components/library/normasConstants";
import { UtilityNormasDrawer } from "@/components/library/UtilityNormasDrawer";
import { NormaDownloadButton } from "@/components/library/NormaDownloadButton";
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
  createEquipmentDocument,
  downloadHomologationDocument,
  downloadHomologationUnifiedPdf,
  downloadHomologationZip,
  getProjectHomologation,
  listEquipmentLibrary,
  listNormasConcessionarias,
  previewProjectHomologation,
  resolveAssetUrl,
  saveProjectHomologationConfig,
  syncEquipmentSuppliers,
  uploadHomologationPhoto,
} from "@/lib/api";
import { formatFileSize, formatNumberBR } from "@/lib/formatters";
import type {
  ConcessionariaNormasSummary,
  CreditAllocationItem,
  OfficialForms,
  EquipmentCategory,
  EquipmentDocument,
  HomologationConfigInput,
  HomologationDocumentKey,
  HomologationDossier,
  Project,
} from "@/lib/types";
import { cn } from "@/lib/utils";

import { useAuth } from "@/components/auth/AuthProvider";
import { EnergisaSurvey } from "./EnergisaSurvey";
import type { SiteSurvey } from "@/lib/types";
import { EnergisaForms } from "./EnergisaForms";

interface HomologationDossierTabProps {
  project: Project;
  onConfigUpdated?: () => void;
}

const SUBGROUP_OPTIONS = [
  "Grupo B — Baixa Tensão",
  "Grupo B1 — Residencial BT",
  "Grupo B3 — Comercial BT",
];

const PHASE_OPTIONS = {
  "Monofásico": ["L1", "L2", "L3"],
  "Bifásico": ["L1-L2", "L1-L3", "L2-L3"],
  "Trifásico": ["L1-L2-L3"],
};

const QUICK_BREAKERS = [20, 32, 40, 50, 63, 100];

export function HomologationDossierTab({ project, onConfigUpdated }: HomologationDossierTabProps) {
  const { user } = useAuth();
  const canSyncGlobalCatalog = Boolean(
    user?.platform_permissions?.includes("global_catalog:sync"),
  );
  const [dossier, setDossier] = useState<HomologationDossier | null>(null);
  const [library, setLibrary] = useState<EquipmentDocument[]>([]);
  const [utilityNormas, setUtilityNormas] = useState<ConcessionariaNormasSummary | null>(null);
  const [normasDrawerOpen, setNormasDrawerOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [reviewProject, setReviewProject] = useState<string | null>(null);
  const acknowledged = reviewProject === project.id;
  const [downloadingKey, setDownloadingKey] = useState<string | null>(null);
  const [uploadingPhoto, setUploadingPhoto] = useState<"entrance_photo" | "breaker_photo" | null>(
    null,
  );
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );
  const [activeSection, setActiveSection] = useState<"uc" | "files" | "calc" | "library">("uc");

  const bom = project.sizing_details.bom;
  // Campos de configuração da homologação
  const [ucNumber, setUcNumber] = useState("");
  const [consumerClass, setConsumerClass] = useState("");
  const [subgroup, setSubgroup] = useState("");
  const [entranceBreakerA, setEntranceBreakerA] = useState<string>("");
  const [phases, setPhases] = useState<HomologationConfigInput["inverter_phases"]>(null);
  const [grid, setGrid] = useState<HomologationConfigInput["grid_voltage"]>(null);
  const [spdSide,setSpdSide] = useState<HomologationConfigInput["ac_spd_side"]>(null);
  const [trifilar, setTrifilar] = useState(false);
  const [survey,setSurvey] = useState<SiteSurvey|null>(null);
  const [singlePole, setSinglePole] = useState(false);
  const [environment, setEnvironment] = useState<HomologationConfigInput["entrance_environment"]>(null);
  const [modalities, setModalities] = useState({ zero_grid: false, bess: false, power_reduction: false, emuc: false, existing_generation:false, coupling_transformer:false, indirect_metering:false, off_grid:false, multiple_units:false, scrpi:false });
  const [installed, setInstalled] = useState<boolean | null>(null);
  const [dcDistanceM, setDcDistanceM] = useState<string>("12");
  const [acDistanceM, setAcDistanceM] = useState<string>("15");
  const [minAmbientTempC, setMinAmbientTempC] = useState<string>("5");
  const [remoteSelfConsumption, setRemoteSelfConsumption] = useState(false);
  const draftForms = useRef<OfficialForms>({});
  const [forms, setForms] = useState<OfficialForms | null>(null);
  const [creditAllocations, setCreditAllocations] = useState<CreditAllocationItem[]>([]);
  const [entrancePhotoUrl, setEntrancePhotoUrl] = useState<string | null>(null);
  const [breakerPhotoUrl, setBreakerPhotoUrl] = useState<string | null>(null);
  const [moduleDocId, setModuleDocId] = useState<string>("");
  const [inverterDocId, setInverterDocId] = useState<string>("");

  // Painel de cadastro na biblioteca INMETRO
  const [showAddEquipment, setShowAddEquipment] = useState(false);
  const [newEqCategory, setNewEqCategory] = useState<EquipmentCategory>("module");
  const [newEqBrand, setNewEqBrand] = useState("");
  const [newEqModel, setNewEqModel] = useState("");
  const [newEqPower, setNewEqPower] = useState("");
  const [newEqInmetro, setNewEqInmetro] = useState("");
  const [newEqDatasheetFile, setNewEqDatasheetFile] = useState<File | null>(null);
  const [newEqInmetroFile, setNewEqInmetroFile] = useState<File | null>(null);
  const [creatingEq, setCreatingEq] = useState(false);
  const [syncingLibrary, setSyncingLibrary] = useState(false);
  const [datasheetPreview, setDatasheetPreview] = useState<DatasheetPreviewTarget | null>(null);
  const [previewInitialTab, setPreviewInitialTab] = useState<"datasheet" | "inmetro">("datasheet");

  const handleSyncLibraryFromDossier = async () => {
    setSyncingLibrary(true);
    setFeedback(null);
    try {
      const res = await syncEquipmentSuppliers();
      const updated = await listEquipmentLibrary();
      setLibrary(updated);
      setFeedback({
        type: "success",
        text: `Biblioteca sincronizada com ${res.suppliers_count} grandes fornecedores: ${res.total_synced} equipamentos e ${res.official_datasheets_count} datasheets oficiais PDF.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao sincronizar biblioteca de equipamentos.",
      });
    } finally {
      setSyncingLibrary(false);
    }
  };

  const initializedRef = useRef(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    let mounted = true;
    Promise.all([
      getProjectHomologation(project.id),
      listEquipmentLibrary(),
      listNormasConcessionarias({ concessionaria_id: project.utility_company }).catch(() => null),
    ])
      .then(([homData, libData, normasRes]) => {
        if (!mounted) return;
        setDossier(homData);
        setLibrary(libData);
        setUtilityNormas(homData.revisao_distribuidora_pendente ? null : normasRes?.concessionarias?.[0] ?? null);
        setUcNumber(homData.uc_number);
        setConsumerClass(homData.consumer_class);
        setSubgroup(homData.subgroup);
        setEntranceBreakerA(String(homData.declared_entrance_breaker_a ?? ""));
        setPhases(homData.inverter_phases ?? null);
        setGrid(homData.grid_voltage ?? null);
        setSpdSide(homData.ac_spd_side ?? null);
        setTrifilar(!!homData.include_trifilar);
        setSurvey(homData.site_survey ?? null);
        setSinglePole(homData.mono_fv_single_pole ?? false);
        setEnvironment(homData.entrance_environment ?? null);
        setInstalled(homData.generation_installed ?? null);
        setModalities({ zero_grid: !!homData.zero_grid, bess: !!homData.bess,
          power_reduction: !!homData.power_reduction, emuc: !!homData.emuc,
          existing_generation:!!homData.existing_generation, coupling_transformer:!!homData.coupling_transformer,
          indirect_metering:!!homData.indirect_metering, off_grid:!!homData.off_grid,
          multiple_units:!!homData.multiple_units, scrpi:!!homData.scrpi });
        setDcDistanceM(String(homData.calculations.dc_cable_distance_m));
        setAcDistanceM(String(homData.calculations.ac_cable_distance_m));
        setMinAmbientTempC(String(homData.calculations.min_ambient_temp_c));
        setRemoteSelfConsumption(homData.remote_self_consumption);
        setCreditAllocations(homData.credit_allocations);
        draftForms.current = homData.official_forms ?? {};
        setForms(homData.official_forms ?? (homData.form_options && !homData.uc_number ? {} : null));
        setEntrancePhotoUrl(homData.entrance_photo_url);
        setBreakerPhotoUrl(homData.breaker_photo_url);
        setModuleDocId(homData.linked_module_doc?.id || "");
        setInverterDocId(homData.linked_inverter_doc?.id || "");
        initializedRef.current = true;
      })
      .catch((err) => {
        if (mounted) {
          setFeedback({
            type: "error",
            text:
              err instanceof Error
                ? err.message
                : "Erro ao carregar dados do dossiê de homologação.",
          });
        }
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [project.id, project.utility_company]);

  const buildPayload = (): HomologationConfigInput => {
    const parsedBreaker = Number(entranceBreakerA);
    const parsedDc = Number.parseFloat(dcDistanceM);
    const parsedAc = Number.parseFloat(acDistanceM);
    const parsedTemp = Number.parseFloat(minAmbientTempC);

    const validAllocations = creditAllocations
      .filter(
        (item) =>
          item.uc_number.trim().length >= 2 &&
          item.holder_name.trim().length >= 2 &&
          Number(item.percentage) > 0,
      )
      .map((item) => ({
        uc_number: item.uc_number.trim(),
        holder_name: item.holder_name.trim(),
        address: item.address.trim(),
        percentage: Math.min(100, Math.max(0.1, Number(item.percentage))),
      }));

    return {
      uc_number: ucNumber.trim(),
      consumer_class: consumerClass,
      subgroup,
      inverter_phases: phases,
      grid_voltage: grid,
      mono_fv_single_pole: singlePole,
      entrance_environment: environment,
      generation_installed: installed,
      ...modalities,
      entrance_breaker_a:
        Number.isInteger(parsedBreaker) && parsedBreaker >= 10 && parsedBreaker <= 400
          ? parsedBreaker
          : null,
      dc_cable_distance_m: Number.isFinite(parsedDc) ? Math.min(120, Math.max(2, parsedDc)) : 12,
      ac_cable_distance_m: Number.isFinite(parsedAc) ? Math.min(150, Math.max(2, parsedAc)) : 15,
      min_ambient_temp_c: Number.isFinite(parsedTemp)
        ? Math.min(25, Math.max(-10, parsedTemp))
        : 5,
      remote_self_consumption: remoteSelfConsumption,
      ...(dossier?.form_options ? { official_forms: forms, site_survey: survey, include_trifilar: trifilar, ac_spd_side: spdSide } : {}),
      credit_allocations: forms ? (remoteSelfConsumption ? creditAllocations : []) : validAllocations,
      entrance_photo_url: entrancePhotoUrl,
      breaker_photo_url: breakerPhotoUrl,
      module_doc_id: moduleDocId || null,
      inverter_doc_id: inverterDocId || null,
    };
  };

  // Recalcula checklist e memória de cálculo em tempo real com debounce suave
  useEffect(() => {
    if (!initializedRef.current) return;
    let active = true;
    if (debounceRef.current) clearTimeout(debounceRef.current);

    debounceRef.current = setTimeout(async () => {
      setSyncing(true);
      try {
        const updated = await previewProjectHomologation(project.id, buildPayload());
        if (active) setDossier(updated);
      } catch {
        // ignora erros transitórios de digitação incompleta
      } finally {
        if (active) setSyncing(false);
      }
    }, 320);

    return () => {
      active = false;
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    ucNumber,
    consumerClass,
    subgroup,
    entranceBreakerA,
    phases,
    grid,
    singlePole,
    environment,
    installed,
    modalities,
    dcDistanceM,
    acDistanceM,
    minAmbientTempC,
    remoteSelfConsumption,
    forms,
    survey,
    trifilar,
    spdSide,
    creditAllocations,
    entrancePhotoUrl,
    breakerPhotoUrl,
    moduleDocId,
    inverterDocId,
  ]);

  const handleSaveConfig = async () => {
    setSaving(true);
    setFeedback(null);
    try {
      const saved = await saveProjectHomologationConfig(project.id, buildPayload());
      setDossier(saved);
      onConfigUpdated?.();
      setFeedback({
        type: "success",
        text: "Configurações de homologação, padrão de entrada e vínculos INMETRO salvas no projeto!",
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar configuração de homologação.",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleDownloadSingleDoc = async (docKey: HomologationDocumentKey, label: string) => {
    const savedOnly = dossier?.sigla_distribuidora === "ESS";
    if (savedOnly && !window.confirm(
      "O documento usará os dados salvos no projeto. Se você fez alterações, cancele, salve e confira antes de baixar. Continuar?"
    )) return;
    setDownloadingKey(docKey);
    setFeedback(null);
    try {
      const payload = savedOnly ? undefined : buildPayload();
      const result = await downloadHomologationDocument(project.id, project.code, docKey, payload);
      setFeedback({
        type: "success",
        text: `${label} gerado com sucesso: ${result.filename} (${formatFileSize(result.size)}).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : `Erro ao gerar ${label}.`,
      });
    } finally {
      setDownloadingKey(null);
    }
  };

  const handleDownloadZip = async () => {
    setDownloadingKey("zip");
    setFeedback(null);
    try {
      const payload = buildPayload();
      await saveProjectHomologationConfig(project.id, payload);
      onConfigUpdated?.();
      const result = await downloadHomologationZip(acknowledged, project.id, project.code, payload);
      setFeedback({
        type: "success",
        text: `Dossiê Completo (.ZIP) empacotado com os 8 arquivos padronizados: ${result.filename} (${formatFileSize(result.size)}).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao empacotar Dossiê Completo (.ZIP).",
      });
    } finally {
      setDownloadingKey(null);
    }
  };

  const handleDownloadUnifiedPdf = async () => {
    setDownloadingKey("unified");
    setFeedback(null);
    try {
      const payload = buildPayload();
      await saveProjectHomologationConfig(project.id, payload);
      onConfigUpdated?.();
      const result = await downloadHomologationUnifiedPdf(acknowledged, project.id, project.code, payload);
      setFeedback({
        type: "success",
        text: `Dossiê Unificado (PDF Único com Capa e Índice Paginado) gerado: ${result.filename} (${formatFileSize(result.size)}).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao gerar Dossiê Unificado (PDF Único).",
      });
    } finally {
      setDownloadingKey(null);
    }
  };

  const handlePhotoUpload = async (
    photoType: "entrance_photo" | "breaker_photo",
    file: File | undefined,
  ) => {
    if (!file) return;
    setUploadingPhoto(photoType);
    setFeedback(null);
    try {
      const res = await uploadHomologationPhoto(project.id, photoType, file);
      if (photoType === "entrance_photo") {
        setEntrancePhotoUrl(res.file_url);
      } else {
        setBreakerPhotoUrl(res.file_url);
      }
      onConfigUpdated?.();
      setFeedback({
        type: "success",
        text:
          photoType === "entrance_photo"
            ? `Foto do Padrão de Entrada anexada (${res.original_filename}).`
            : `Foto do Disjuntor Geral anexada (${res.original_filename}).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao enviar foto para o Memorial.",
      });
    } finally {
      setUploadingPhoto(null);
    }
  };

  const handleToggleRemote = () => {
    const next = !remoteSelfConsumption;
    setRemoteSelfConsumption(next);
    if (next && creditAllocations.length === 0) {
      setCreditAllocations([
        {
          uc_number: "",
          holder_name: project.client_name,
          address: "",
          percentage: 100,
        },
      ]);
    }
  };

  const handleAddAllocationRow = () => {
    const currentSum = creditAllocations.reduce((acc, item) => acc + (Number(item.percentage) || 0), 0);
    const remaining = Math.max(0, Number((100 - currentSum).toFixed(forms ? 2 : 1)));
    setCreditAllocations((prev) => [
      ...prev,
      {
        uc_number: "",
        holder_name: project.client_name,
        address: "",
        percentage: remaining > 0 ? remaining : 10,
      },
    ]);
  };

  const handleUpdateAllocation = (
    idx: number,
    field: keyof CreditAllocationItem,
    value: string | number,
  ) => {
    setCreditAllocations((prev) =>
      prev.map((row, i) => (i === idx ? { ...row, [field]: value } : row)),
    );
  };

  const handleRemoveAllocation = (idx: number) => {
    setCreditAllocations((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleCreateEquipment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newEqBrand.trim() || !newEqModel.trim()) {
      setFeedback({
        type: "error",
        text: "Informe a marca e o modelo do equipamento para cadastrar na biblioteca.",
      });
      return;
    }
    setCreatingEq(true);
    setFeedback(null);
    try {
      const created = await createEquipmentDocument({
        category: newEqCategory,
        brand: newEqBrand.trim(),
        model_name: newEqModel.trim(),
        power_label: newEqPower.trim(),
        inmetro_registry: newEqInmetro.trim(),
        datasheet_file: newEqDatasheetFile,
        inmetro_file: newEqInmetroFile,
      });
      const updatedLib = await listEquipmentLibrary();
      setLibrary(updatedLib);
      if (!bom && created.category === "module") {
        setModuleDocId(created.id);
      } else if (!bom) {
        setInverterDocId(created.id);
      }
      setNewEqBrand("");
      setNewEqModel("");
      setNewEqPower("");
      setNewEqInmetro("");
      setNewEqDatasheetFile(null);
      setNewEqInmetroFile(null);
      setShowAddEquipment(false);
      setFeedback({
        type: "success",
        text: bom ? "Cadastro salvo. Selecione o novo equipamento na aba Equipamentos." : `${created.model_name} cadastrado e vinculado a este projeto!`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text:
          err instanceof Error
            ? err.message
            : "Erro ao cadastrar equipamento na biblioteca INMETRO.",
      });
    } finally {
      setCreatingEq(false);
    }
  };

  if (loading || !dossier) {
    return (
      <div className="flex items-center justify-center py-16 text-sm text-[var(--ink-muted)] gap-2">
        <Loader2 className="h-5 w-5 animate-spin text-[var(--amber-600)]" />
        Calculando memória de engenharia e checklist de homologação...
      </div>
    );
  }

  const calc = dossier.calculations;
  const entry = dossier.checklist.find((item) => item.code === "BT_ENTRY");
  const invalidRow = !!forms && remoteSelfConsumption && creditAllocations.some(item =>
    item.uc_number.trim().length < 2 || item.holder_name.trim().length < 2 || !(item.percentage > 0 && item.percentage <= 100));
  const blocked = invalidRow || dossier.bloqueios_exportacao.length > 0;
  const needsEntry = !dossier.apto_para_protocolo || entry?.status !== "ok";
  const readiness = dossier.has_blocking_errors ? "Pendência crítica"
    : needsEntry ? (entry ? "Revisar com RT" : "Entrada pendente") : "Apto para protocolo";
  const moduleDocs = library.filter((d) => d.category === "module");
  const inverterDocs = library.filter((d) => d.category === "inverter");
  const allocationTotal = creditAllocations.reduce(
    (sum, item) => sum + (Number(item.percentage) || 0),
    0,
  );
  const allocationIs100 = forms ? allocationTotal > 0 && allocationTotal <= 100 + 1e-9 : Math.abs(allocationTotal - 100) <= 0.1;

  const sortedChecklist = dossier.checklist.filter(item => item.code !== "PROTOCOL").sort((a, b) => {
    const order = { error: 0, warning: 1, ok: 2 } as const;
    return order[a.status] - order[b.status];
  });

  const getDirectDownloadMeta = (
    filename: string,
  ): { key: HomologationDocumentKey; btnId: string; label: string } | null => {
    if (dossier.form_options) {
      const found = Object.entries(dossier.form_options.filenames).find(([,name]) => name === filename);
      if (found) return {key: found[0] as HomologationDocumentKey, btnId: "btn-" + found[0], label: filename};
      if (filename.startsWith("03C_")) return {key:filename.endsWith(".pdf") ? "tri_pdf":"tri_dxf",btnId:"btn-"+filename,label:filename};
      if (filename.startsWith("03B_")) return {key:filename.endsWith(".pdf") ? "site_pdf":"site_dxf",btnId:"btn-"+filename,label:filename};
      if (filename.startsWith("03_")) return {key:filename.endsWith(".pdf") ? "cad_pdf":"cad_dxf",btnId:"btn-"+filename,label:filename};
    }
    if (!filename.endsWith(".pdf")) return null;
    if (filename.startsWith("01_")) {
      return {
        key: "access_form",
        btnId: "btn-download-access-form-pdf",
        label: "Formulário de Solicitação de Acesso",
      };
    }
    if (filename.startsWith("02_")) {
      return {
        key: "memorial",
        btnId: "btn-download-memorial-pdf",
        label: "Memorial Descritivo Técnico",
      };
    }
    if (filename.startsWith("05_")) {
      return {
        key: "datasheets",
        btnId: "btn-download-datasheets-pdf",
        label: "Datasheets e INMETRO",
      };
    }
    if (filename.startsWith("06_")) {
      return {
        key: "procuracao",
        btnId: "btn-download-procuracao-pdf",
        label: "Procuração do Cliente",
      };
    }
    if (filename.startsWith("07_")) {
      return {
        key: "plaque",
        btnId: "btn-download-plaque-pdf",
        label: "Placa de advertência",
      };
    }
    return null;
  };

  return (
    <div className="space-y-5">
      {/* 1. Cabeçalho Executivo de Empacotamento e Exportação */}
      <Card className="border-[var(--border)]">
        <CardContent className="p-4 sm:p-5 space-y-4">
          <div className="flex flex-col gap-3.5 sm:flex-row sm:items-start sm:justify-between">
            <div className="space-y-1.5 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="navy" className="font-mono text-[10px]">
                  {dossier.sigla_distribuidora ?? (dossier.utility_company || "Selecione a distribuidora")} · {dossier.norm_code}
                </Badge>
                <Badge
                  id="badge-checklist-score"
                  variant={
                    dossier.has_blocking_errors
                      ? "destructive"
                      : dossier.checklist_passed === dossier.checklist_total
                        ? "emerald"
                        : "amber"
                  }
                  className="text-[10px]"
                >
                  {dossier.checklist_passed}/{dossier.checklist_total} conformes
                </Badge>
                {syncing && (
                  <span className="inline-flex items-center gap-1 text-[11px] text-[var(--ink-muted)]">
                    <Loader2 className="h-3 w-3 animate-spin text-[var(--amber-500)]" />
                    Validando...
                  </span>
                )}
              </div>
              <h2 className="font-sans text-base sm:text-lg font-extrabold text-[var(--ink)]">
                Dossiê de Homologação
              </h2>
              <p className="text-xs text-[var(--ink-muted)]">
                Lei 14.300 · ANEEL REN 1.000/1.059 · ABNT NBR 16690 / NBR 5410 ·{" "}
                {dossier.utility_display_name}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button
                id="btn-save-homologation-config"
                type="button"
                variant="outline"
                size="sm"
                onClick={handleSaveConfig}
                disabled={saving || invalidRow}
              >
                {saving ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Save className="h-3.5 w-3.5" />
                )}
                Salvar
              </Button>
              <Button
                id="btn-download-dossier-unified-pdf"
                type="button"
                variant="navy"
                size="sm"
                onClick={handleDownloadUnifiedPdf}
                disabled={blocked || syncing || !acknowledged || downloadingKey !== null}
              >
                {downloadingKey === "unified" ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <FileText className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                )}
                PDF Unificado
              </Button>
              <Button
                id="btn-download-dossier-zip"
                type="button"
                size="sm"
                onClick={handleDownloadZip}
                disabled={blocked || syncing || !acknowledged || downloadingKey !== null}
                className="font-bold"
              >
                {downloadingKey === "zip" ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <FolderArchive className="h-3.5 w-3.5" />
                )}
                Baixar Dossiê (.ZIP)
              </Button>
            </div>
          </div>

          <Separator />

          {invalidRow && <p role="alert" className="text-sm text-[var(--danger-text)]">Anexo III · complete UC, titular e percentual de cada linha antes de salvar.</p>}
          {blocked && (
            <section role="alert" className="rounded-xl border border-[var(--danger-border)] bg-[var(--danger-bg)] p-3 text-xs leading-5 text-[var(--danger-text)]">
              <h3 className="font-bold">Exportação bloqueada</h3>
              <ul className="list-disc space-y-1 pl-4">
                {dossier.bloqueios_exportacao.map(reason => <li key={reason}>{reason}</li>)}
              </ul>
            </section>
          )}
          {dossier.modulo_normativo && (
            <section className="space-y-2 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-3 text-xs leading-5 text-[var(--warning-text)]">
              <div className="flex flex-wrap items-center gap-2">
                <strong>{dossier.sigla_distribuidora} · {dossier.status_desenho}</strong>
                <span>{dossier.status_assinatura}</span>
              </div>
              {dossier.utm && <p className="font-mono">SIRGAS 2000 · UTM {dossier.utm.fuso}{dossier.utm.hemisferio[0]} · E {dossier.utm.easting.toFixed(6)} m · N {dossier.utm.northing.toFixed(6)} m</p>}
              {!forms && <p>Estudo com anexos genéricos. Para preencher os modelos oficiais, selecione a opção em Anexos da Energisa.</p>}
              <p>{dossier.alertas_normativos[0]}</p>
              <details>
                <summary className="cursor-pointer font-semibold">Conferir entregáveis e ressalvas da norma</summary>
                <dl className="my-2 divide-y divide-[var(--warning-border)]">
                  {Object.entries(dossier.entregaveis).map(([name, status]) => (
                    <div className="flex flex-wrap justify-between gap-x-2 py-1" key={name}>
                      <dt>{name}</dt><dd className="font-semibold">{status === "genérico com warning" ? "Modelo genérico" : status}</dd>
                    </div>
                  ))}
                </dl>
                <ul className="list-disc space-y-1 pl-4">
                  {dossier.alertas_normativos.slice(1).map(note => <li key={note}>{note}</li>)}
                </ul>
              </details>
            </section>
          )}
          <label className="flex min-h-11 items-start gap-3 text-sm leading-6 text-[var(--ink)]">
            <input type="checkbox" disabled={blocked} checked={acknowledged}
              onChange={e => setReviewProject(e.target.checked ? project.id : null)}
              className="mt-1 size-4 shrink-0 accent-[var(--navy-950)]" />
            Para exportar o PDF ou ZIP, confirmo que o dossiê deve ser revisado por profissional habilitado antes do protocolo ou da execução.
          </label>

          {/* Barra enxuta de status técnico instantâneo */}
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <div
              className={cn(
                "rounded-lg border px-3 py-2",
                calc.power_within_limit
                  ? "border-[var(--success-border)] bg-[var(--success-bg)]/60"
                  : "border-[var(--danger-border)] bg-[var(--danger-bg)]/80",
              )}
            >
              <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                P_disp / P_inv
              </p>
              <p className="mt-0.5 font-mono text-xs sm:text-sm font-extrabold text-[var(--ink)]">
                {formatNumberBR(calc.available_power_kw, 1)} / {formatNumberBR(calc.inverter_power_kw, 1)} kW
              </p>
            </div>
            <div
              className={cn(
                "rounded-lg border px-3 py-2",
                calc.voc_within_limit
                  ? "border-[var(--border)] bg-[var(--surface-subtle)]"
                  : "border-[var(--danger-border)] bg-[var(--danger-bg)]/80",
              )}
            >
              <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                Voc,max ({calc.min_ambient_temp_c}°C)
              </p>
              <p className="mt-0.5 font-mono text-xs sm:text-sm font-extrabold text-[var(--ink)]">
                {formatNumberBR(calc.voc_max_corrected_v, 0)}V{" "}
                <span className="text-[10px] font-normal text-[var(--ink-muted)]">/ {calc.dc_voltage_limit_v ?? calc.inverter_max_dc_v}V</span>
              </p>
            </div>
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] px-3 py-2">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                Quedas CC / CA
              </p>
              <p className="mt-0.5 font-mono text-xs sm:text-sm font-extrabold text-[var(--ink)]">
                {formatNumberBR(calc.dc_voltage_drop_pct, 2)}% · {formatNumberBR(calc.ac_voltage_drop_pct, 2)}%
              </p>
            </div>
            <div
              className={cn(
                "rounded-lg border px-3 py-2",
                dossier.has_blocking_errors
                  ? "border-[var(--danger-border)] bg-[var(--danger-bg)]/80"
                  : needsEntry ? "border-[var(--warning-border)] bg-[var(--warning-bg)]" : "border-[var(--success-border)] bg-[var(--success-bg)]/60",
              )}
            >
              <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                Status Protocolo
              </p>
              <p
                className={cn(
                  "mt-0.5 text-xs font-extrabold",
                  dossier.has_blocking_errors ? "text-[var(--danger-text)]" : needsEntry ? "text-[var(--warning-text)]" : "text-[var(--success-text)]",
                )}
              >
                {readiness}
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {feedback && (
        <div
          id="homologation-feedback-banner"
          className={cn(
            "flex items-center gap-2.5 rounded-xl border px-4 py-3 text-xs sm:text-sm font-medium",
            feedback.type === "success"
              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
              : "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
          )}
        >
          {feedback.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--success-text)]" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0 text-[var(--danger)]" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* 2. Navegação Guiada em 4 Etapas Claras */}
      <div className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-1">
        <button
          id="subtab-dossier-uc"
          type="button"
          onClick={() => setActiveSection("uc")}
          className={cn(
            "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer",
            activeSection === "uc"
              ? "bg-[var(--navy-950)] text-[var(--surface)]"
              : "text-[var(--ink-muted)] hover:text-[var(--ink)]",
          )}
        >
          <ShieldCheck className={cn("h-3.5 w-3.5", activeSection === "uc" && "text-[var(--amber-500)]")} />
          1. Conferência &amp; UC
        </button>
        <button
          id="subtab-dossier-files"
          type="button"
          onClick={() => setActiveSection("files")}
          className={cn(
            "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer",
            activeSection === "files"
              ? "bg-[var(--navy-950)] text-[var(--surface)]"
              : "text-[var(--ink-muted)] hover:text-[var(--ink)]",
          )}
        >
          <Archive className={cn("h-3.5 w-3.5", activeSection === "files" && "text-[var(--amber-500)]")} />
          2. Arquivos ({dossier.package_files.length})
        </button>
        <button
          id="subtab-dossier-calc"
          type="button"
          onClick={() => setActiveSection("calc")}
          className={cn(
            "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer",
            activeSection === "calc"
              ? "bg-[var(--navy-950)] text-[var(--surface)]"
              : "text-[var(--ink-muted)] hover:text-[var(--ink)]",
          )}
        >
          <FileSpreadsheet className={cn("h-3.5 w-3.5", activeSection === "calc" && "text-[var(--amber-500)]")} />
          3. Memória de Cálculo
        </button>
        <button
          id="subtab-dossier-library"
          type="button"
          onClick={() => setActiveSection("library")}
          className={cn(
            "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer",
            activeSection === "library"
              ? "bg-[var(--navy-950)] text-[var(--surface)]"
              : "text-[var(--ink-muted)] hover:text-[var(--ink)]",
          )}
        >
          <BookOpenCheck className={cn("h-3.5 w-3.5", activeSection === "library" && "text-[var(--amber-500)]")} />
          4. Datasheets &amp; INMETRO
        </button>
      </div>

      {/* Card Automático: Exigências & Modelos Oficiais da Concessionária (Normas & Concessionárias) */}
      {utilityNormas && (activeSection === "uc" || activeSection === "files") && (
        <Card id="card-dossier-utility-normas" className="border-[var(--border)] bg-[var(--surface)]">
          <CardHeader className="pb-3 border-b border-[var(--border)] bg-[var(--surface)] rounded-t-xl">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="space-y-0.5 min-w-0">
                <CardTitle className="flex flex-wrap items-center gap-2 text-sm sm:text-base text-[var(--ink)]">
                  <Scale className="h-4 w-4 text-[var(--amber-700)] shrink-0" />
                  <span>Exigências &amp; Modelos Oficiais — {utilityNormas.sigla}</span>
                  <Badge variant="outline" className="bg-[var(--surface)] font-mono text-[10px]">
                    {utilityNormas.ufs.join(" · ")}
                  </Badge>
                  <span className="rounded-md border border-[var(--success-border)] bg-[var(--success-bg)] px-2 py-0.5 font-mono text-[10px] font-bold text-[var(--success-text)]">
                    {utilityNormas.categorias_cobertas}/{utilityNormas.total_categorias} categorias
                  </span>
                </CardTitle>
                <CardDescription className="text-xs">
                  Referências e modelos disponíveis para {utilityNormas.nome_oficial}.
                </CardDescription>
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {utilityNormas.url_portal_gd && (
                  <Button asChild variant="outline" size="sm" className="h-8 text-xs bg-[var(--surface)]">
                    <a href={utilityNormas.url_portal_gd} target="_blank" rel="noopener noreferrer">
                      <Globe className="h-3.5 w-3.5 text-[var(--amber-700)]" />
                      Portal GD
                    </a>
                  </Button>
                )}
                <Button
                  id="btn-dossier-open-normas-drawer"
                  type="button"
                  variant="navy"
                  size="sm"
                  className="h-8 text-xs"
                  onClick={() => setNormasDrawerOpen(true)}
                >
                  <Scale className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                  Ver todos os {utilityNormas.total_docs} itens
                </Button>
              </div>
            </div>
          </CardHeader>

          <CardContent className="p-4 sm:p-5 space-y-4">
            {/* Badges objetivos de regras de projeto */}
            <div className="flex flex-wrap gap-1.5 text-[11px]">
              <span className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] px-2 py-0.5 font-semibold text-[var(--navy-800)]">
                Formatos:{" "}
                <span className="font-mono">
                  {(utilityNormas.regras_projeto.formatos_aceitos || ["PDF"]).join(" / ")}
                </span>
              </span>
              {utilityNormas.regras_projeto.assinatura_aceita && (
                <span className="rounded-[var(--radius-stamp)] border border-[var(--success-border)] bg-[var(--success-bg)] px-2 py-0.5 font-semibold text-[var(--success-text)]">
                  Assinatura: {utilityNormas.regras_projeto.assinatura_aceita}
                </span>
              )}
              {utilityNormas.regras_projeto.exige_modelo_memorial_proprio && (
                <span className="rounded-[var(--radius-stamp)] border border-[var(--line)] bg-[var(--surface-subtle)] px-2 py-0.5 font-semibold text-[var(--ink)]">
                  Memorial modelo próprio
                </span>
              )}
              {utilityNormas.regras_projeto.exige_modelo_procuracao_proprio && (
                <span className="rounded-[var(--radius-stamp)] border border-[var(--line)] bg-[var(--surface-subtle)] px-2 py-0.5 font-semibold text-[var(--ink)]">
                  Procuração modelo próprio
                </span>
              )}
              {utilityNormas.regras_projeto.exige_dwg_dxf && (
                <span className="rounded-[var(--radius-stamp)] border border-[var(--navy-950)] bg-[var(--navy-950)] px-2 py-0.5 font-semibold text-[var(--surface)]">
                  Exige DWG/DXF
                </span>
              )}
              {utilityNormas.regras_projeto.exige_dsv_ca && (
                <span className="rounded-[var(--radius-stamp)] border border-[var(--danger-border)] bg-[var(--danger-bg)] px-2 py-0.5 font-semibold text-[var(--danger-text)]">
                  Exige DSV CA
                </span>
              )}
              {utilityNormas.regras_projeto.atencao_inversao_fluxo && (
                <span className="inline-flex items-center gap-1 rounded-[var(--radius-stamp)] border border-[var(--warning-border)] bg-[var(--warning-bg)] px-2 py-0.5 font-bold text-[var(--warning-text)]">
                  <AlertTriangle className="h-3 w-3 text-[var(--warning)]" aria-hidden="true" />
                  Atenção: Inversão de Fluxo
                </span>
              )}
            </div>

            {/* Cards dos Modelos Essenciais de Protocolo (Memorial, Procuração, Formulários, Norma MMGD, Padrão) */}
            <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 xl:grid-cols-3">
              {utilityNormas.documentos
                .filter((d) =>
                  ["memorial", "procuracao", "formularios", "norma_mmgd", "padrao_entrada", "cad_unifilar"].includes(
                    d.categoria,
                  ),
                )
                .slice(0, 6)
                .map((doc) => {
                  const catMeta = NORMA_CATEGORIA_MAP[doc.categoria];
                  const stMeta = NORMA_STATUS_META[doc.status_verificacao];
                  return (
                    <div
                      key={doc.id}
                      className="flex flex-col justify-between rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)]/60 p-3 space-y-2"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center justify-between gap-1.5">
                          <span
                            className={cn(
                              "rounded-md border px-1.5 py-0.5 text-[9px] font-bold uppercase",
                              catMeta?.badgeClass,
                            )}
                          >
                            {catMeta?.shortBadge || doc.categoria_label}
                          </span>
                          <span
                            className={cn(
                              "inline-flex items-center gap-1 rounded-full border px-1.5 py-0.5 text-[9px] font-bold",
                              stMeta.pillClass,
                            )}
                          >
                            <span className={cn("h-1.5 w-1.5 rounded-full", stMeta.dotClass)} />
                            {stMeta.label}
                          </span>
                        </div>
                        <p className="line-clamp-2 text-xs font-bold text-[var(--ink)] leading-snug">
                          {doc.titulo}
                        </p>
                        {doc.codigo_norma && (
                          <p className="font-mono text-[10px] text-[var(--ink-muted)]">
                            {doc.codigo_norma} · {doc.revisao || "Revisão não informada"}
                          </p>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5 pt-1">
                        {doc.has_uploaded_file ? (
                          <NormaDownloadButton doc={doc} variant="outline" className="h-7 flex-1 text-[11px] bg-[var(--surface)]">
                            Baixar ({doc.formato})
                          </NormaDownloadButton>
                        ) : doc.url_oficial ? (
                          <Button asChild variant="outline" size="sm" className="h-7 flex-1 text-[11px] bg-[var(--surface)]">
                            <a href={doc.url_oficial} target="_blank" rel="noopener noreferrer">
                              <ExternalLink className="h-3 w-3 text-[var(--amber-700)]" />
                              Abrir Fonte ({doc.formato})
                            </a>
                          </Button>
                        ) : (
                          <span className="text-[10px] font-medium text-[var(--warning-text)]">
                            Pendente upload na Biblioteca
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })}
            </div>

            {/* Pegadinhas da concessionária */}
            {utilityNormas.regras_projeto.pegadinhas_reprovacao &&
              utilityNormas.regras_projeto.pegadinhas_reprovacao.length > 0 && (
                <div className="rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)]/55 px-3.5 py-2.5 text-xs">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--warning-text)]">
                    Pontos críticos para evitar reprovação na {utilityNormas.sigla}
                  </p>
                  <ul className="mt-1 grid grid-cols-1 gap-x-4 gap-y-0.5 sm:grid-cols-2 list-disc pl-4 text-[11px] text-[var(--ink)]">
                    {utilityNormas.regras_projeto.pegadinhas_reprovacao.slice(0, 4).map((p, i) => (
                      <li key={i}>{p}</li>
                    ))}
                  </ul>
                </div>
              )}
          </CardContent>
        </Card>
      )}

      {/* ==================== ETAPA 1: CONFERÊNCIA, UC, FOTOS & RATEIO ==================== */}
      {activeSection === "uc" && (
        <div className="space-y-5">
          {/* Auditoria Anti-Reprovação (Lista limpa ordenada por prioridade) */}
          <Card
            id="anti-rejection-checklist"
            className={cn(
              "shadow-xs",
              dossier.has_blocking_errors ? "border-[var(--danger-border)]" : "border-[var(--border)]",
            )}
          >
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    {dossier.has_blocking_errors || needsEntry ? (
                      <ShieldAlert className="h-4 w-4 text-[var(--danger)]" />
                    ) : (
                      <ShieldCheck className="h-4 w-4 text-[var(--success-text)]" />
                    )}
                    Auditoria Anti-Reprovação ({dossier.utility_company})
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Verificação automática antes do protocolo para evitar exigências ou indeferimento.
                  </CardDescription>
                </div>
                <Badge
                  variant={dossier.has_blocking_errors ? "destructive" : needsEntry ? "amber" : "emerald"}
                  className="text-[11px]"
                >
                  {readiness}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="p-0">
              <div className="divide-y divide-[var(--border)]">
                {sortedChecklist.map((item) => {
                  const isOk = item.status === "ok";
                  const isError = item.status === "error";
                  return (
                    <div
                      key={item.code}
                      data-check-code={item.code}
                      data-check-status={item.status}
                      className={cn(
                        "flex items-start gap-3 px-5 py-3 transition-colors",
                        isError
                          ? "bg-[var(--danger-bg)]/75"
                          : !isOk
                            ? "bg-[var(--warning-bg)]/55"
                            : "bg-[var(--surface)] hover:bg-[var(--surface-subtle)]",
                      )}
                    >
                      {isOk ? (
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--success-text)]" />
                      ) : isError ? (
                        <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--danger)]" />
                      ) : (
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--amber-700)]" />
                      )}
                      <div className="min-w-0 flex-1 space-y-0.5">
                        <p className="text-xs font-bold text-[var(--ink)]">{item.title}</p>
                        <p className="text-xs text-[var(--ink-muted)] leading-relaxed">{item.detail}</p>
                        {item.recommendation && (
                          <p
                            className={cn(
                              "text-[11px] font-semibold pt-0.5",
                              isError ? "text-[var(--danger-text)]" : "text-[var(--warning-text)]",
                            )}
                          >
                            Ação: {item.recommendation}
                          </p>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>

          {/* Dados da UC e Padrão de Entrada */}
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="flex items-center gap-2 text-base">
                <Zap className="h-4 w-4 text-[var(--amber-500)]" />
                Unidade Consumidora &amp; Padrão de Entrada
              </CardTitle>
              <CardDescription className="text-xs">
                {bom ? "Ajuste os equipamentos, as distâncias e a temperatura na aba Equipamentos." : "Informe a UC, o disjuntor geral e distâncias para recalcular a potência disponibilizada e quedas de tensão."}
              </CardDescription>
            </CardHeader>
            <CardContent className="p-5 space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="input-uc-number">Nº da Unidade Consumidora (UC)</Label>
                  <Input
                    id="input-uc-number"
                    value={ucNumber}
                    onChange={(e) => setUcNumber(e.target.value)}
                    placeholder="Ex: 400981234"
                    className="font-mono"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="select-consumer-class">Classe de Consumo</Label>
                  <Select
                    id="select-consumer-class"
                    value={consumerClass}
                    onChange={(e) => setConsumerClass(e.target.value)}
                  >
                    <option value="">Selecione a classe de consumo</option>
                    {withSavedValue(forms ? [...consumerClasses, "Serviço Público"] : consumerClasses, consumerClass).map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="select-subgroup">Subgrupo Tarifário</Label>
                  <Select
                    id="select-subgroup"
                    value={subgroup}
                    onChange={(e) => setSubgroup(e.target.value)}
                  >
                    <option value="">Selecione o subgrupo</option>
                    {withSavedValue(SUBGROUP_OPTIONS, subgroup).map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <Label htmlFor="input-entrance-breaker">Disjuntor Geral do Padrão (A)</Label>
                    <span className="font-mono text-[11px] font-bold text-[var(--success-text)]">
                      {dossier.declared_entrance_breaker_a == null ? "Estimativa" : "P_disp"} = {formatNumberBR(calc.available_power_kw, 2)} kW
                    </span>
                  </div>
                  <Input
                    id="input-entrance-breaker"
                    type="number"
                    min={10}
                    max={400}
                    placeholder="Informar valor da UC"
                    value={entranceBreakerA}
                    onChange={(e) => setEntranceBreakerA(e.target.value)}
                    className="font-mono"
                  />
                  <div className="flex flex-wrap gap-1 pt-0.5">
                    {QUICK_BREAKERS.map((amp) => (
                      <button
                        key={amp}
                        type="button"
                        onClick={() => setEntranceBreakerA(String(amp))}
                        className={cn(
                          "rounded-md border px-2 py-0.5 font-mono text-[11px] font-semibold transition-colors cursor-pointer",
                          Number(entranceBreakerA) === amp
                            ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                            : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:border-[var(--amber-600)]",
                        )}
                      >
                        {amp}A
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {(entry || dossier.modulo_normativo) && (
                <div className="space-y-3 rounded-lg border border-[var(--border)] p-3">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="grid-voltage">Tensão da rede (fase-neutro / fase-fase)</Label>
                      <Select id="grid-voltage" value={grid ?? ""} onChange={(e) => {
                        setGrid((e.target.value || null) as typeof grid);
                        setSinglePole(false);
                      }}>
                        <option value="">Confirmar com a distribuidora</option>
                        {grid && dossier.modulo_normativo && !dossier.redes_disponiveis.includes(grid) && (
                          <option value={grid}>{grid} V · revisar</option>
                        )}
                        {(dossier.modulo_normativo ? dossier.redes_disponiveis : ["127/220", "220/380"]).map(value => (
                          <option key={value} value={value}>{value} V</option>
                        ))}
                      </Select>
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="inverter-phases">Fases do inversor</Label>
                      <Select id="inverter-phases" value={phases ?? ""} onChange={(e) => {
                        setPhases((e.target.value || null) as typeof phases);
                        setSinglePole(false);
                      }}>
                        <option value="">Conferir na instalação</option>
                        {PHASE_OPTIONS[project.connection_type].map((value) => (
                          <option key={value} value={value}>{value}{project.connection_type === "Monofásico" ? "-N" : ""}</option>
                        ))}
                      </Select>
                    </div>
                  </div>
                  {dossier.modulo_normativo && (
                    <fieldset className="grid gap-2 text-xs sm:grid-cols-2">
                      <legend className="mb-2 font-semibold">Modalidades adicionais da instalação</legend>
                      {([["zero_grid", "Grid Zero"], ["bess", "Armazenamento / híbrido"],
                        ["power_reduction", "Redução de potência"], ["emuc", "Agrupamento / EMUC"],
                        ["existing_generation","Ampliação de GD existente"], ["coupling_transformer","Transformador de acoplamento"],
                        ["indirect_metering","Medição indireta"], ["off_grid","Operação isolada"],
                        ["multiple_units","Múltiplas unidades"], ["scrpi","Controle de redução de potência"]] as const).map(([key, name]) => (
                        <label key={key} className="flex items-center gap-2">
                          <input type="checkbox" checked={modalities[key]} onChange={event =>
                            setModalities({ ...modalities, [key]: event.target.checked })} />{name}
                        </label>
                      ))}
                    </fieldset>
                  )}
                  {dossier.modulo_normativo && (
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <Label htmlFor="energisa-pda">DPS de entrada · NDU-001</Label>
                        <Select id="energisa-pda" value={environment ?? ""} onChange={(e) =>
                          setEnvironment((e.target.value || null) as typeof environment)}>
                          <option value="">Confirmar local e proteção contra descargas</option>
                          <option value="urbano_sem_pda">Urbano sem proteção contra descargas atmosféricas</option>
                          <option value="urbano_com_pda">Urbano com proteção contra descargas atmosféricas</option>
                          <option value="rural">Rural</option>
                        </Select>
                      </div>
                      <div>
                        <Label htmlFor="energisa-installed">A geração já está instalada?</Label>
                        <Select id="energisa-installed" value={installed === null ? "" : String(installed)}
                          onChange={(e) => setInstalled(e.target.value ? e.target.value === "true" : null)}>
                          <option value="">A confirmar</option>
                          <option value="true">Sim</option>
                          <option value="false">Não</option>
                        </Select>
                      </div>
                    </div>
                  )}
                  {project.connection_type === "Monofásico" && dossier.sigla_distribuidora === "ESS" && (
                    <p className="text-xs text-[var(--ink)]">
                      A Tabela 5 admite até 8,8 kW a 127 V fase-neutro. Confira a carga, a categoria M1, M2 ou M3
                      e o disjuntor da UC. Em Dimensionamento, escolha a ficha de 127 V e recalcule.
                      A rede de 254 V exige análise específica.
                    </p>
                  )}
                  {project.connection_type === "Monofásico" && (grid === "220/380" || (dossier.sigla_distribuidora === "ESS" && grid === "127/220")) && phases && (
                    <label className="flex items-center gap-2 text-sm">
                      <input type="checkbox" checked={singlePole} onChange={(e) => setSinglePole(e.target.checked)} />
                      O RT definiu disjuntor FV unipolar na fase, com neutro contínuo.
                    </label>
                  )}
                  <p className={cn("text-xs", needsEntry ? "text-[var(--warning-text)]" : "text-[var(--ink-muted)]")}>
                    {entry?.detail}
                  </p>
                </div>
              )}

              <Separator />

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <Label htmlFor="input-dc-distance">Trecho CC (m)</Label>
                  <Input
                    id="input-dc-distance" disabled={!!bom}
                    type="number"
                    min={2}
                    max={120}
                    step="1"
                    value={dcDistanceM}
                    onChange={(e) => setDcDistanceM(e.target.value)}
                    className="font-mono"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="input-ac-distance">Trecho CA (m)</Label>
                  <Input
                    id="input-ac-distance" disabled={!!bom}
                    type="number"
                    min={2}
                    max={150}
                    step="1"
                    value={acDistanceM}
                    onChange={(e) => setAcDistanceM(e.target.value)}
                    className="font-mono"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="input-min-temp">Temp. Mínima (°C)</Label>
                  <Input
                    id="input-min-temp" disabled={!!bom}
                    type="number"
                    min={-10}
                    max={25}
                    step="1"
                    value={minAmbientTempC}
                    onChange={(e) => setMinAmbientTempC(e.target.value)}
                    className="font-mono"
                  />
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Anexo Fotográfico */}
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="flex items-center gap-2 text-base">
                <Camera className="h-4 w-4 text-[var(--amber-500)]" />
                Anexo Fotográfico do Memorial (Opcional)
              </CardTitle>
              <CardDescription className="text-xs">
                Fotos inseridas automaticamente na Página 4 do Memorial Descritivo PDF.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-5">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {/* Foto 01 */}
                <div className="rounded-xl border border-dashed border-[var(--line)] bg-[var(--surface-subtle)] p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-[var(--ink)]">
                      Foto 01 · Padrão de Entrada
                    </span>
                    {entrancePhotoUrl && <Badge variant="emerald">Anexada</Badge>}
                  </div>
                  {entrancePhotoUrl ? (
                    <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)] p-1.5">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={resolveAssetUrl(entrancePhotoUrl) || ""}
                        alt="Foto do Padrão de Entrada"
                        className="h-32 w-full object-contain rounded"
                      />
                    </div>
                  ) : (
                    <div className="flex h-24 flex-col items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface)] text-xs text-[var(--ink-muted)]">
                      <Camera className="mb-1 h-5 w-5 text-[var(--ink-subtle)]" />
                      <span>Caixa de medição / fachada</span>
                    </div>
                  )}
                  <label className="inline-flex w-full cursor-pointer items-center justify-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] transition-colors">
                    {uploadingPhoto === "entrance_photo" ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--amber-500)]" />
                    ) : (
                      <Upload className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                    )}
                    {entrancePhotoUrl ? "Substituir Foto" : "Enviar Foto (JPG/PNG)"}
                    <input
                      id="input-photo-entrance"
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      className="hidden"
                      onChange={(e) => handlePhotoUpload("entrance_photo", e.target.files?.[0])}
                    />
                  </label>
                </div>

                {/* Foto 02 */}
                <div className="rounded-xl border border-dashed border-[var(--line)] bg-[var(--surface-subtle)] p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-[var(--ink)]">
                      Foto 02 · Disjuntor geral {dossier.declared_entrance_breaker_a ? `(${dossier.declared_entrance_breaker_a} A)` : ""}
                    </span>
                    {breakerPhotoUrl && <Badge variant="emerald">Anexada</Badge>}
                  </div>
                  {breakerPhotoUrl ? (
                    <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)] p-1.5">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={resolveAssetUrl(breakerPhotoUrl) || ""}
                        alt="Foto do Disjuntor Geral"
                        className="h-32 w-full object-contain rounded"
                      />
                    </div>
                  ) : (
                    <div className="flex h-24 flex-col items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface)] text-xs text-[var(--ink-muted)]">
                      <Camera className="mb-1 h-5 w-5 text-[var(--ink-subtle)]" />
                      <span>Detalhe da corrente nominal</span>
                    </div>
                  )}
                  <label className="inline-flex w-full cursor-pointer items-center justify-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] transition-colors">
                    {uploadingPhoto === "breaker_photo" ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--amber-500)]" />
                    ) : (
                      <Upload className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                    )}
                    {breakerPhotoUrl ? "Substituir Foto" : "Enviar Foto (JPG/PNG)"}
                    <input
                      id="input-photo-breaker"
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      className="hidden"
                      onChange={(e) => handlePhotoUpload("breaker_photo", e.target.files?.[0])}
                    />
                  </label>
                </div>
              </div>
            </CardContent>
          </Card>

          {dossier.form_options && (trifilar || project.connection_type === "Trifásico") && (
            <div className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={trifilar} onChange={event=>setTrifilar(event.target.checked)} />
              Incluir trifilar A1 de estudo (NDU 013.04) junto ao unifilar. Apenas 3F+N+PE, sem transformador e com uma string por MPPT.
            </label>
            <Label htmlFor="ac-spd-side">Posição do DPS CA em relação ao disjuntor FV</Label>
            <Select id="ac-spd-side" value={spdSide ?? ""} onChange={event=>setSpdSide((event.target.value || null) as typeof spdSide)}>
              <option value="">A confirmar pelo RT</option>
              <option value="rede">Lado da rede · desenho 013.01, p. 72</option>
              <option value="inversor">Lado do inversor · desenho 013.04, p. 75</option>
            </Select>
            <p className="text-xs text-[var(--ink-muted)]">Os dois desenhos da NDU 013 diferem neste ponto. Confira o circuito real com o RT. A mesma posição será usada nas duas pranchas. Sem escolha, o unifilar segue a página 72 e o trifilar fica pendente.</p>
            </div>
          )}
          {dossier.form_options && <EnergisaSurvey value={survey} onChange={setSurvey} dossier={dossier} uc={ucNumber} />}

          {dossier.form_options && <EnergisaForms value={forms} onChange={value => {
            if (!value) draftForms.current = forms ?? {};
            setForms(value && !forms ? draftForms.current : value);
          }}
            declarations={dossier.form_options.declarations} allocation={remoteSelfConsumption} />}

          {/* Autoconsumo Remoto / Rateio (Opcional) */}
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="text-base">
                    Autoconsumo Remoto / Rateio de Créditos (Opcional)
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Inclui a tabela de rateio entre múltiplas UCs no formulário de acesso.
                  </CardDescription>
                </div>
                <Button
                  id="toggle-remote-self-consumption"
                  type="button"
                  size="sm"
                  variant={remoteSelfConsumption ? "navy" : "outline"}
                  onClick={handleToggleRemote}
                >
                  {remoteSelfConsumption ? "Ativo (Múltiplas UCs)" : "Ativar Rateio"}
                </Button>
              </div>
            </CardHeader>
            {remoteSelfConsumption && (
              <CardContent className="pt-0 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] px-3 py-2">
                  <span className="text-xs font-semibold text-[var(--ink)]">
                    {forms ? "Soma das UCs beneficiárias. O saldo fica na geradora." : "Soma obrigatória das UCs beneficiárias"}
                  </span>
                  <Badge
                    id="badge-allocation-sum"
                    variant={allocationIs100 ? "emerald" : "destructive"}
                    className="font-mono"
                  >
                    Total: {formatNumberBR(allocationTotal, forms ? 2 : 1)}%{" "}
                    {allocationIs100 ? "(OK)" : forms ? "(Máximo de 100%)" : "(Deve somar 100%)"}
                  </Badge>
                </div>

                <div className="space-y-2.5">
                  {creditAllocations.map((row, idx) => (
                    <div
                      key={idx}
                      className="grid grid-cols-1 gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3 sm:grid-cols-12 sm:items-end"
                    >
                      <div className="sm:col-span-3 space-y-1">
                        <Label className="text-[11px]">Nº UC Beneficiária</Label>
                        <Input
                          id={`alloc-uc-${idx}`}
                          value={row.uc_number}
                          onChange={(e) =>
                            handleUpdateAllocation(idx, "uc_number", e.target.value)
                          }
                          placeholder="Ex: 400981235"
                          className="h-8 font-mono text-xs"
                        />
                      </div>
                      <div className="sm:col-span-4 space-y-1">
                        <Label className="text-[11px]">Titular da UC</Label>
                        <Input
                          id={`alloc-holder-${idx}`}
                          value={row.holder_name}
                          onChange={(e) =>
                            handleUpdateAllocation(idx, "holder_name", e.target.value)
                          }
                          placeholder="Nome do titular"
                          className="h-8 text-xs"
                        />
                      </div>
                      <div className="sm:col-span-3 space-y-1">
                        {forms && <label className="block text-[11px]">CPF/CNPJ
                          <Input value={row.document ?? ""} maxLength={20} className="h-8 text-xs"
                            onChange={e => handleUpdateAllocation(idx,"document",e.target.value)} />
                        </label>}
                        <Label className="text-[11px]">{forms ? "Endereço completo" : "Cidade / Endereço"}</Label>
                        <Input
                          id={`alloc-address-${idx}`}
                          value={row.address}
                          onChange={(e) => handleUpdateAllocation(idx, "address", e.target.value)}
                          placeholder="Campinas - SP"
                          className="h-8 text-xs"
                        />
                      </div>
                      <div className="sm:col-span-2 flex items-end gap-1.5">
                        <div className="flex-1 space-y-1">
                          <Label className="text-[11px]">%</Label>
                          <Input
                            id={`alloc-pct-${idx}`}
                            type="number"
                            min={forms ? 0.01 : 0.1}
                            max={100}
                            step={forms ? "0.01" : "0.5"}
                            value={row.percentage}
                            onChange={(e) =>
                              handleUpdateAllocation(
                                idx,
                                "percentage",
                                Number.parseFloat(e.target.value) || 0,
                              )
                            }
                            className="h-8 font-mono text-xs"
                          />
                        </div>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8 text-[var(--danger)] hover:bg-[var(--danger-bg)] hover:text-[var(--danger-text)]"
                          onClick={() => handleRemoveAllocation(idx)}
                          title="Remover UC"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>

                <Button
                  id="btn-add-credit-uc"
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleAddAllocationRow}
                >
                  <Plus className="h-3.5 w-3.5" />
                  Adicionar UC Beneficiária
                </Button>
              </CardContent>
            )}
          </Card>
        </div>
      )}

      {/* ==================== ETAPA 2: ARQUIVOS & DOWNLOADS UNIFICADOS ==================== */}
      {activeSection === "files" && (
        <Card className="border-[var(--border)]">
          <CardHeader className="pb-3 border-b border-[var(--border)]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Archive className="h-4 w-4 text-[var(--amber-500)]" />
                  Arquivos do Dossiê Padronizado ({dossier.package_files.length} itens)
                </CardTitle>
                <CardDescription className="text-xs">
                  Baixe qualquer documento avulso ou exporte o pacote completo (.ZIP / PDF Unificado) no topo.
                </CardDescription>
              </div>
              <Badge variant="emerald" className="text-[10px]">
                <FileCheck2 className="h-3 w-3 mr-1" />
                Nomenclatura padrão GD
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            <div className="divide-y divide-[var(--border)]">
              {dossier.package_files.map((item) => {
                const dl = getDirectDownloadMeta(item.filename);
                const isBusy = dl !== null && downloadingKey === dl.key;
                return (
                  <div
                    key={item.filename}
                    className="flex flex-col gap-2.5 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between hover:bg-[var(--surface-subtle)] transition-colors"
                  >
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge
                          variant={item.file_type === "DXF" ? "navy" : "amber"}
                          className="font-mono text-[10px] shrink-0"
                        >
                          {item.file_type}
                        </Badge>
                        <p className="font-mono text-xs font-bold text-[var(--ink)] truncate">
                          {item.filename}
                        </p>
                      </div>
                      <p className="text-xs font-semibold text-[var(--ink)]">{item.title}</p>
                      <p className="text-[11px] text-[var(--ink-muted)]">{item.note}</p>
                    </div>

                    <div className="shrink-0">
                      {dl ? (
                        <Button
                          id={dl.btnId}
                          type="button"
                          variant="outline"
                          size="sm"
                          className="h-8 text-xs bg-[var(--surface)]"
                          disabled={blocked || syncing || downloadingKey !== null}
                          onClick={() => handleDownloadSingleDoc(dl.key, dl.label)}
                        >
                          {isBusy ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--amber-500)]" />
                          ) : (
                            <Download className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                          )}
                          Baixar {item.file_type}
                        </Button>
                      ) : (
                        <Badge variant="outline" className="text-[10px] bg-[var(--surface)]">
                          {item.file_type === "PDF" ? "No ZIP e PDF" : "No ZIP"}
                        </Badge>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      )}

      {/* ==================== ETAPA 3: MEMÓRIA DE CÁLCULO & NORMAS ==================== */}
      {activeSection === "calc" && (
        <div className="space-y-5">
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="text-base">
                Memória de Cálculo de Engenharia (NBR 16690 / NBR 5410)
              </CardTitle>
              <CardDescription className="text-xs">
                Fórmulas exatas impressas no Memorial Descritivo Técnico.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-5 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div
                  className={cn(
                    "rounded-xl border p-3",
                    calc.power_within_limit
                      ? "border-[var(--success-border)] bg-[var(--success-bg)]/60"
                      : "border-[var(--danger-border)] bg-[var(--danger-bg)]",
                  )}
                >
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">P_disp / P_inv</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--ink)]">
                    {formatNumberBR(calc.available_power_kw, 1)} /{" "}
                    {formatNumberBR(calc.inverter_power_kw, 1)} kW
                  </p>
                  <p
                    className={cn(
                      "text-[10px] font-bold",
                      calc.power_within_limit ? "text-[var(--success-text)]" : "text-[var(--danger-text)]",
                    )}
                  >
                    {calc.power_within_limit ? "Conforme" : "Aumento de carga"}
                  </p>
                </div>

                <div
                  className={cn(
                    "rounded-xl border p-3",
                    calc.voc_within_limit
                      ? "border-[var(--border)] bg-[var(--surface-subtle)]"
                      : "border-[var(--danger-border)] bg-[var(--danger-bg)]",
                  )}
                >
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">
                    Voc,max ({calc.min_ambient_temp_c}°C)
                  </p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--ink)]">
                    {formatNumberBR(calc.voc_max_corrected_v, 1)} V
                  </p>
                  <p className="text-[10px] text-[var(--ink-muted)]">Limite {calc.dc_voltage_limit_v ?? calc.inverter_max_dc_v} V CC</p>
                </div>

                <div
                  className={cn(
                    "rounded-xl border p-3",
                    calc.dc_voltage_drop_pct <= 3
                      ? "border-[var(--border)] bg-[var(--surface-subtle)]"
                      : "border-[var(--danger-border)] bg-[var(--danger-bg)]",
                  )}
                >
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">Queda CC (ΔV%)</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--ink)]">
                    {formatNumberBR(calc.dc_voltage_drop_pct, 2)}%
                  </p>
                  <p className="text-[10px] text-[var(--ink-muted)]">
                    Cabo {formatNumberBR(calc.dc_cable_section_mm2, 0)} mm² Solar
                  </p>
                </div>

                <div
                  className={cn(
                    "rounded-xl border p-3",
                    calc.ac_voltage_drop_pct <= 2.0
                      ? "border-[var(--border)] bg-[var(--surface-subtle)]"
                      : "border-[var(--danger-border)] bg-[var(--danger-bg)]",
                  )}
                >
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">Queda CA (ΔV%)</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--ink)]">
                    {formatNumberBR(calc.ac_voltage_drop_pct, 2)}%
                  </p>
                  <p className="text-[10px] text-[var(--ink-muted)]">
                    Cabo {formatNumberBR(calc.ac_cable_section_mm2, 0)} mm² Cu
                  </p>
                </div>
              </div>

              <div className="space-y-2.5">
                <div className="rounded-lg border border-[var(--amber-border)] bg-[var(--surface-subtle)] p-3">
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">
                    Fórmula Queda de Tensão CC (Iz&apos; ={" "}
                    {formatNumberBR(calc.dc_ampacity_corrected_a, 1)} A ≥ I_proj ={" "}
                    {formatNumberBR(calc.dc_design_current_a, 2)} A)
                  </p>
                  <p className="mt-1 font-mono text-xs text-[var(--ink)] break-all">
                    {calc.dc_formula_text}
                  </p>
                </div>
                <div className="rounded-lg border border-[var(--line)] bg-[var(--surface-subtle)] p-3">
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">
                    Fórmula Queda de Tensão CA (Iz&apos; ={" "}
                    {formatNumberBR(calc.ac_ampacity_corrected_a, 1)} A ≥ I_proj ={" "}
                    {formatNumberBR(calc.ac_design_current_a, 1)} A)
                  </p>
                  <p className="mt-1 font-mono text-xs text-[var(--ink)] break-all">
                    {calc.ac_formula_text}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5 text-xs sm:grid-cols-2">
                <div>
                  <span className="text-[var(--ink-muted)]">HSP · {calc.irradiation_detail ?? calc.irradiation_source}</span>{" "}
                  <strong className="text-[var(--ink)]">
                    {calc.detected_location} ({formatNumberBR(calc.hsp_annual_avg, 2)} kWh/m²·dia)
                  </strong>
                </div>
                <div>
                  <span className="text-[var(--ink-muted)]">Geração Anual Estimada:</span>{" "}
                  <strong className="font-mono text-[var(--success-text)]">
                    {formatNumberBR(calc.annual_generation_kwh, 0)} kWh/ano
                  </strong>
                </div>
                <div className="sm:col-span-2">
                  <span className="text-[var(--ink-muted)]">Proteção &amp; Aterramento:</span>{" "}
                  <strong className="text-[var(--ink)]">
                    {calc.ac_breaker_specification} · {calc.grounding_specification}
                  </strong>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card className="border-[var(--border)]">
            <CardHeader className="pb-2 border-b border-[var(--border)]">
              <CardTitle className="text-sm">Fundamentação Normativa Incluída</CardTitle>
            </CardHeader>
            <CardContent className="p-4 sm:p-5">
              <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs text-[var(--ink)]">
                {dossier.applicable_norms.map((norm) => (
                  <li key={norm} className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--success-text)]" />
                    <span>{norm}</span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </div>
      )}

      {/* ==================== ETAPA 4: BIBLIOTECA DATASHEETS & INMETRO ==================== */}
      {activeSection === "library" && (
        <Card id="equipment-inmetro-library-card" className="border-[var(--border)]">
          <CardHeader className="pb-3 border-b border-[var(--border)]">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <CardTitle className="flex items-center gap-2 text-base">
                  <BookOpenCheck className="h-4 w-4 shrink-0 text-[var(--success-text)]" />
                  Biblioteca Datasheets &amp; Certificados INMETRO
                </CardTitle>
                <CardDescription className="text-xs mt-0.5">
                  Documentos mesclados automaticamente em{" "}
                  <code className="font-mono">05_Datasheets_e_Inmetro.pdf</code>.
                </CardDescription>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {canSyncGlobalCatalog && (
                  <Button
                    id="btn-sync-suppliers-dossier"
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={syncingLibrary}
                    onClick={handleSyncLibraryFromDossier}
                    className="h-8 text-xs"
                  >
                    {syncingLibrary ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--amber-500)]" />
                    ) : (
                      <RefreshCw className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                    )}
                    Sincronizar Fornecedores
                  </Button>
                )}
                <Button
                  id="btn-toggle-add-equipment"
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowAddEquipment((v) => !v)}
                  className="h-8 text-xs"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Novo
                </Button>
              </div>
            </div>
          </CardHeader>

          <CardContent className="p-5 space-y-5">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {/* Módulo Vinculado */}
              <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4">
                <Label htmlFor="select-module-doc" className="text-xs font-bold">
                  Módulo Fotovoltaico Vinculado
                </Label>
                <Select
                  id="select-module-doc" disabled={!!bom}
                  value={moduleDocId}
                  onChange={(e) => setModuleDocId(e.target.value)}
                  className="bg-[var(--surface)]"
                >
                  {moduleDocs.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {doc.is_popular ? "★ " : ""}
                      {doc.model_name} ({doc.power_label || doc.brand})
                    </option>
                  ))}
                </Select>
                {dossier.linked_module_doc && (
                  <div className="pt-1 space-y-2 text-[11px]">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {dossier.linked_module_doc.datasheet_source_type === "official_pdf" && (
                        <Badge variant="emerald" className="text-[10px]">
                          PDF Oficial
                        </Badge>
                      )}
                      {dossier.linked_module_doc.is_popular && (
                        <Badge variant="amber" className="text-[10px]">
                          Mais Usado BR
                        </Badge>
                      )}
                      <span className="font-mono text-[var(--ink-muted)]">
                        {dossier.linked_module_doc.inmetro_registry}
                      </span>
                    </div>
                    <div className="flex flex-wrap items-center gap-2.5">
                      {dossier.linked_module_doc.datasheet_url && (
                        <>
                          <button
                            id="btn-dossier-preview-module-ds"
                            type="button"
                            onClick={() => {
                              if (!dossier.linked_module_doc) return;
                              setPreviewInitialTab("datasheet");
                              setDatasheetPreview(
                                equipmentDocToPreviewTarget(dossier.linked_module_doc),
                              );
                            }}
                            className="inline-flex items-center gap-1 font-bold text-[var(--ink)] hover:text-[var(--amber-700)] cursor-pointer"
                          >
                            <Eye className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                            Averiguar Datasheet
                          </button>
                          <a
                            href={resolveAssetUrl(dossier.linked_module_doc.datasheet_url) || "#"}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-[var(--ink-muted)] underline hover:text-[var(--ink)]"
                          >
                            Nova aba <ExternalLink className="h-3 w-3" />
                          </a>
                        </>
                      )}
                      {dossier.linked_module_doc.inmetro_url && (
                        <button
                          type="button"
                          onClick={() => {
                            if (!dossier.linked_module_doc) return;
                            setPreviewInitialTab("inmetro");
                            setDatasheetPreview(
                              equipmentDocToPreviewTarget(dossier.linked_module_doc),
                            );
                          }}
                          className="inline-flex items-center gap-1 font-semibold text-[var(--success-text)] hover:underline cursor-pointer"
                        >
                          <ShieldCheck className="h-3.5 w-3.5" />
                          Cert. INMETRO
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>

              {/* Inversor Vinculado */}
              <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4">
                <Label htmlFor="select-inverter-doc" className="text-xs font-bold">
                  Inversor Interativo Vinculado
                </Label>
                <Select
                  id="select-inverter-doc" disabled={!!bom}
                  value={inverterDocId}
                  onChange={(e) => setInverterDocId(e.target.value)}
                  className="bg-[var(--surface)]"
                >
                  {inverterDocs.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {doc.is_popular ? "★ " : ""}
                      {doc.model_name} ({doc.power_label || doc.brand})
                    </option>
                  ))}
                </Select>
                {dossier.linked_inverter_doc && (
                  <div className="pt-1 space-y-2 text-[11px]">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {dossier.linked_inverter_doc.datasheet_source_type === "official_pdf" && (
                        <Badge variant="emerald" className="text-[10px]">
                          PDF Oficial
                        </Badge>
                      )}
                      {dossier.linked_inverter_doc.is_popular && (
                        <Badge variant="amber" className="text-[10px]">
                          Mais Usado BR
                        </Badge>
                      )}
                      <span className="font-mono text-[var(--ink-muted)]">
                        {dossier.linked_inverter_doc.inmetro_registry}
                      </span>
                    </div>
                    <div className="flex flex-wrap items-center gap-2.5">
                      {dossier.linked_inverter_doc.datasheet_url && (
                        <>
                          <button
                            id="btn-dossier-preview-inverter-ds"
                            type="button"
                            onClick={() => {
                              if (!dossier.linked_inverter_doc) return;
                              setPreviewInitialTab("datasheet");
                              setDatasheetPreview(
                                equipmentDocToPreviewTarget(dossier.linked_inverter_doc),
                              );
                            }}
                            className="inline-flex items-center gap-1 font-bold text-[var(--ink)] hover:text-[var(--amber-700)] cursor-pointer"
                          >
                            <Eye className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                            Averiguar Datasheet
                          </button>
                          <a
                            href={resolveAssetUrl(dossier.linked_inverter_doc.datasheet_url) || "#"}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-[var(--ink-muted)] underline hover:text-[var(--ink)]"
                          >
                            Nova aba <ExternalLink className="h-3 w-3" />
                          </a>
                        </>
                      )}
                      {dossier.linked_inverter_doc.inmetro_url && (
                        <button
                          type="button"
                          onClick={() => {
                            if (!dossier.linked_inverter_doc) return;
                            setPreviewInitialTab("inmetro");
                            setDatasheetPreview(
                              equipmentDocToPreviewTarget(dossier.linked_inverter_doc),
                            );
                          }}
                          className="inline-flex items-center gap-1 font-semibold text-[var(--success-text)] hover:underline cursor-pointer"
                        >
                          <ShieldCheck className="h-3.5 w-3.5" />
                          Cert. INMETRO
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Formulário de Novo Equipamento na Biblioteca */}
            {showAddEquipment && (
              <form
                onSubmit={handleCreateEquipment}
                className="space-y-3 rounded-xl border border-[var(--amber-500)]/50 bg-[var(--warning-bg)]/45 p-4"
              >
                <p className="text-xs font-bold text-[var(--ink)]">
                  Cadastrar Novo Módulo ou Inversor (Reutilizável)
                </p>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="space-y-1">
                    <Label className="text-[11px]">Categoria</Label>
                    <Select
                      id="input-eq-category"
                      value={newEqCategory}
                      onChange={(e) => setNewEqCategory(e.target.value as EquipmentCategory)}
                      className="bg-[var(--surface)]"
                    >
                      <option value="module">Módulo FV</option>
                      <option value="inverter">Inversor</option>
                    </Select>
                  </div>
                  <div className="space-y-1">
                    <Label className="text-[11px]">Fabricante</Label>
                    <Input
                      id="input-eq-brand"
                      value={newEqBrand}
                      onChange={(e) => setNewEqBrand(e.target.value)}
                      placeholder="Ex: WEG / Fronius"
                      className="h-9 text-xs bg-[var(--surface)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-[11px]">Modelo Completo</Label>
                    <Input
                      id="input-eq-model"
                      value={newEqModel}
                      onChange={(e) => setNewEqModel(e.target.value)}
                      placeholder="Ex: WEG 575W N-Type"
                      className="h-9 text-xs bg-[var(--surface)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-[11px]">Potência</Label>
                    <Input
                      id="input-eq-power"
                      value={newEqPower}
                      onChange={(e) => setNewEqPower(e.target.value)}
                      placeholder="Ex: 575 Wp ou 6,0 kW"
                      className="h-9 text-xs bg-[var(--surface)]"
                    />
                  </div>
                </div>
                <div className="space-y-1">
                  <Label className="text-[11px]">Registro INMETRO (Portaria 140/2022)</Label>
                  <Input
                    id="input-eq-inmetro"
                    value={newEqInmetro}
                    onChange={(e) => setNewEqInmetro(e.target.value)}
                    placeholder="Ex: 008421/2024 — Portaria INMETRO 140/2022"
                    className="h-9 font-mono text-xs bg-[var(--surface)]"
                  />
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="space-y-1">
                    <Label className="text-[11px]">Datasheet (PDF)</Label>
                    <input
                      id="input-eq-datasheet-file"
                      type="file"
                      accept="application/pdf"
                      onChange={(e) => setNewEqDatasheetFile(e.target.files?.[0] || null)}
                      className="block w-full text-[11px] text-[var(--ink-muted)] file:mr-2 file:rounded file:border-0 file:bg-[var(--navy-950)] file:px-2.5 file:py-1 file:text-[11px] file:font-semibold file:text-[var(--surface)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-[11px]">Cert. INMETRO (PDF)</Label>
                    <input
                      id="input-eq-inmetro-file"
                      type="file"
                      accept="application/pdf"
                      onChange={(e) => setNewEqInmetroFile(e.target.files?.[0] || null)}
                      className="block w-full text-[11px] text-[var(--ink-muted)] file:mr-2 file:rounded file:border-0 file:bg-[var(--success)] file:px-2.5 file:py-1 file:text-[11px] file:font-semibold file:text-[var(--surface)]"
                    />
                  </div>
                </div>
                <div className="flex justify-end gap-2 pt-1">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setShowAddEquipment(false)}
                  >
                    Cancelar
                  </Button>
                  <Button
                    id="btn-submit-new-equipment"
                    type="submit"
                    size="sm"
                    disabled={creatingEq}
                  >
                    {creatingEq ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Save className="h-3.5 w-3.5" />
                    )}
                    Salvar na Biblioteca
                  </Button>
                </div>
              </form>
            )}

            <p className="text-[11px] text-[var(--ink-muted)]">
              Total na biblioteca:{" "}
              <strong className="text-[var(--ink)]">{moduleDocs.length} módulos</strong> e{" "}
              <strong className="text-[var(--ink)]">{inverterDocs.length} inversores</strong> disponíveis
              para mesclagem automática.
            </p>
          </CardContent>
        </Card>
      )}

      <DatasheetPreviewModal
        target={datasheetPreview}
        initialDoc={previewInitialTab}
        onClose={() => setDatasheetPreview(null)}
      />
      <UtilityNormasDrawer
        open={normasDrawerOpen}
        utilityKey={project.utility_company}
        onClose={() => setNormasDrawerOpen(false)}
      />
    </div>
  );
}
