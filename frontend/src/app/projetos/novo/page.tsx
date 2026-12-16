"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Eye,
  FileCheck2,
  FileText,
  Loader2,
  MapPin,
  Minus,
  Plus,
  RefreshCw,
  Save,
  Sliders,
  Star,
  Zap,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import {
  DatasheetPreviewModal,
  equipmentDocToPreviewTarget,
  type DatasheetPreviewTarget,
} from "@/components/sizing/DatasheetPreviewModal";
import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { ConsumptionHistoryGrid } from "@/components/wizard/ConsumptionHistoryGrid";
import { InvoiceDropzone } from "@/components/wizard/InvoiceDropzone";
import {
  QuickSizingPanel,
  type CompleteSizingOverrides,
} from "@/components/wizard/QuickSizingPanel";
import {
  calculateQuickSizing,
  createProject,
  extractInvoice,
  fetchSampleInvoiceFile,
  getDashboardSummary,
  listEquipmentLibrary,
  syncEquipmentSuppliers,
  uploadComplementaryAttachment,
} from "@/lib/api";
import { buildDefault12Months, formatNumberBR, maskCpfOrCnpj } from "@/lib/formatters";
import {
  CONNECTION_TYPES,
  MODULE_POWER_OPTIONS,
  ROOF_STRUCTURE_TYPES,
  type ConcessionariaSummary,
  type ConnectionType,
  type EquipmentDocument,
  type InverterTopologyType,
  type InvoiceExtractionResponse,
  type MonthlyConsumptionItem,
  type QuickSizingResponse,
  type UploadedFileRef,
  type UtilityCompany,
} from "@/lib/types";
import { cn } from "@/lib/utils";

const QUICK_SAMPLE_MAX_USES = 3;

function getUsageStorageKey(integradorId: string): string {
  return `autosolar_platform_usage_count_${integradorId}`;
}

function readStoredUsageCount(integradorId: string): number {
  if (typeof window === "undefined") return 0;
  try {
    const raw = window.localStorage.getItem(getUsageStorageKey(integradorId));
    const parsed = raw ? Number.parseInt(raw, 10) : 0;
    return Number.isFinite(parsed) && parsed > 0 ? parsed : 0;
  } catch {
    return 0;
  }
}

function writeStoredUsageCount(integradorId: string, count: number): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(getUsageStorageKey(integradorId), String(count));
  } catch {
    // ignora restrição de storage
  }
}

const STEPS: { id: 1 | 2 | 3; title: string; subtitle: string }[] = [
  { id: 1, title: "Fatura e Consumo", subtitle: "Conta de luz ou média mensal" },
  { id: 2, title: "Dados do Cliente", subtitle: "Titular, endereço e rede" },
  { id: 3, title: "Equipamentos", subtitle: "Automático ou biblioteca" },
];

export default function NewProjectWizardPage() {
  const router = useRouter();
  const { user } = useAuth();

  // Navegação em 3 etapas limpas
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [showDetailedMonths, setShowDetailedMonths] = useState(false);
  const [showOptionalClient, setShowOptionalClient] = useState(false);

  // Controle de exibição do teste rápido apenas nos 3 primeiros usos da plataforma
  const [platformUses, setPlatformUses] = useState<number>(QUICK_SAMPLE_MAX_USES);
  const [usageLoaded, setUsageLoaded] = useState<boolean>(false);

  // Estado dos dados da unidade consumidora
  const [clientName, setClientName] = useState("");
  const [clientDocument, setClientDocument] = useState("");
  const [clientPhone, setClientPhone] = useState("");
  const [clientEmail, setClientEmail] = useState("");
  const [installationAddress, setInstallationAddress] = useState("");
  const [utilityCompany, setUtilityCompany] = useState<UtilityCompany>("CPFL Paulista");
  const [selectedUtilityMeta, setSelectedUtilityMeta] = useState<ConcessionariaSummary | null>(null);
  const [connectionType, setConnectionType] = useState<ConnectionType>("Bifásico");
  const [tariffBrlKwh, setTariffBrlKwh] = useState<string>("0.91");
  const [consumptionHistory, setConsumptionHistory] = useState<MonthlyConsumptionItem[]>(() =>
    buildDefault12Months(550),
  );
  const [avgKwhInput, setAvgKwhInput] = useState<string>("550");
  const [notes, setNotes] = useState("");

  // Equipamentos (Passo 3)
  const [equipmentMode, setEquipmentMode] = useState<"auto" | "custom">("auto");
  const [modulePowerWp, setModulePowerWp] = useState<number>(555);
  const [completeOverrides, setCompleteOverrides] = useState<CompleteSizingOverrides>({
    moduleDocId: null,
    inverterDocId: null,
    moduleCountOverride: null,
    inverterQuantity: null,
    structureType: "Telhado Cerâmico",
  });
  const [library, setLibrary] = useState<EquipmentDocument[]>([]);
  const [libLoading, setLibLoading] = useState(true);
  const [syncingSuppliers, setSyncingSuppliers] = useState(false);
  const [syncNotice, setSyncNotice] = useState<string | null>(null);
  const [popularOnly, setPopularOnly] = useState(false);
  const [invTypeFilter, setInvTypeFilter] = useState<"ALL" | InverterTopologyType>("ALL");
  const [previewTarget, setPreviewTarget] = useState<DatasheetPreviewTarget | null>(null);

  // Estado de anexos e extração inteligente
  const [extracting, setExtracting] = useState(false);
  const [extractionResult, setExtractionResult] = useState<InvoiceExtractionResponse | null>(null);
  const [extractionError, setExtractionError] = useState<string | null>(null);
  const [invoiceAttachment, setInvoiceAttachment] = useState<UploadedFileRef | null>(null);
  const [complementaryAttachments, setComplementaryAttachments] = useState<UploadedFileRef[]>([]);
  const [uploadingComplementary, setUploadingComplementary] = useState(false);

  // Estado do Dimensionamento ao vivo
  const [sizing, setSizing] = useState<QuickSizingResponse | null>(null);
  const [sizingLoading, setSizingLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    let active = true;
    listEquipmentLibrary()
      .then((docs) => {
        if (active) setLibrary(docs);
      })
      .catch(() => {
        // fallback silencioso
      })
      .finally(() => {
        if (active) setLibLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!user?.integrador_id) return;
    let active = true;
    const integradorId = user.integrador_id;
    const storedCount = readStoredUsageCount(integradorId);

    getDashboardSummary()
      .then((summary) => {
        if (!active) return;
        const effectiveUses = Math.max(storedCount, summary.total_projects || 0);
        writeStoredUsageCount(integradorId, effectiveUses);
        setPlatformUses(effectiveUses);
      })
      .catch(() => {
        if (active) setPlatformUses(storedCount);
      })
      .finally(() => {
        if (active) setUsageLoaded(true);
      });

    return () => {
      active = false;
    };
  }, [user?.integrador_id]);

  // Recalcula o Dimensionamento em tempo real
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);

    const parsedTariff = Number(tariffBrlKwh.replace(",", "."));
    const safeTariff = Number.isFinite(parsedTariff) && parsedTariff > 0.1 ? parsedTariff : 0.92;

    debounceRef.current = setTimeout(() => {
      setSizingLoading(true);
      calculateQuickSizing({
        utility_company: utilityCompany,
        connection_type: connectionType,
        tariff_brl_kwh: safeTariff,
        consumption_history: consumptionHistory,
        module_power_wp: modulePowerWp,
        module_doc_id: equipmentMode === "custom" ? completeOverrides.moduleDocId : null,
        inverter_doc_id: equipmentMode === "custom" ? completeOverrides.inverterDocId : null,
        module_count_override:
          equipmentMode === "custom" ? completeOverrides.moduleCountOverride : null,
        inverter_quantity: equipmentMode === "custom" ? completeOverrides.inverterQuantity : null,
        structure_type: completeOverrides.structureType,
      })
        .then((res) => setSizing(res))
        .catch(() => {
          // Mantém o último cálculo válido
        })
        .finally(() => setSizingLoading(false));
    }, 180);

    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [
    utilityCompany,
    connectionType,
    tariffBrlKwh,
    consumptionHistory,
    modulePowerWp,
    equipmentMode,
    completeOverrides,
  ]);

  const modules = useMemo(
    () => library.filter((d) => d.category === "module" && (!popularOnly || d.is_popular)),
    [library, popularOnly],
  );
  const inverters = useMemo(
    () =>
      library.filter((d) => {
        if (d.category !== "inverter") return false;
        if (popularOnly && !d.is_popular) return false;
        if (invTypeFilter !== "ALL") {
          const t = (d.specs_json?.inverter_type || "string").toString();
          if (t !== invTypeFilter) return false;
        }
        return true;
      }),
    [library, popularOnly, invTypeFilter],
  );

  const selectedModuleDoc =
    library.find((d) => d.id === (completeOverrides.moduleDocId || sizing?.selected_module_doc_id)) ||
    null;
  const selectedInverterDoc =
    library.find(
      (d) => d.id === (completeOverrides.inverterDocId || sizing?.selected_inverter_doc_id),
    ) || null;

  const avgConsumptionKwh = useMemo(() => {
    const valid = consumptionHistory.filter((i) => i.kwh > 0).map((i) => i.kwh);
    if (valid.length === 0) return 0;
    return Math.round(valid.reduce((acc, v) => acc + v, 0) / valid.length);
  }, [consumptionHistory]);

  function handleSimpleAverageChange(raw: string) {
    setAvgKwhInput(raw);
    const val = Number(raw.replace(",", "."));
    if (Number.isFinite(val) && val >= 50) {
      setConsumptionHistory((prev) => prev.map((m) => ({ ...m, kwh: Math.round(val) })));
    }
  }

  function registerPlatformUsage() {
    if (!user?.integrador_id) return;
    const next = Math.max(platformUses, readStoredUsageCount(user.integrador_id)) + 1;
    writeStoredUsageCount(user.integrador_id, next);
    setPlatformUses(next);
  }

  async function handleInvoiceFile(file: File) {
    setExtracting(true);
    setExtractionError(null);
    setFormError(null);
    try {
      const result = await extractInvoice(file, modulePowerWp);
      setExtractionResult(result);
      setInvoiceAttachment(result.attachment);

      const ext = result.extracted;
      if (ext.client_name) setClientName(ext.client_name);
      if (ext.client_document) {
        setClientDocument(ext.client_document);
        setShowOptionalClient(true);
      }
      if (ext.installation_address) setInstallationAddress(ext.installation_address);
      setUtilityCompany(ext.utility_company);
      setConnectionType(ext.connection_type);
      setTariffBrlKwh(String(ext.tariff_brl_kwh));
      if (ext.consumption_history.length > 0) {
        setConsumptionHistory(ext.consumption_history);
        setAvgKwhInput(String(Math.round(ext.average_consumption_kwh || 550)));
      }
      setSizing(result.quick_sizing);
    } catch (err) {
      setExtractionError(
        err instanceof Error ? err.message : "Não foi possível processar o arquivo enviado.",
      );
    } finally {
      setExtracting(false);
    }
  }

  async function handleSampleInvoice(profile: "cpfl_residencial" | "cemig_comercial") {
    setExtracting(true);
    setExtractionError(null);
    try {
      const sampleFile = await fetchSampleInvoiceFile(profile);
      await handleInvoiceFile(sampleFile);
      registerPlatformUsage();
    } catch (err) {
      setExtractionError(
        err instanceof Error ? err.message : "Erro ao gerar fatura PDF de demonstração.",
      );
      setExtracting(false);
    }
  }

  async function handleComplementaryFiles(files: File[]) {
    setUploadingComplementary(true);
    setFormError(null);
    try {
      const uploaded: UploadedFileRef[] = [];
      for (const file of files) {
        const ref = await uploadComplementaryAttachment(file);
        uploaded.push(ref);
      }
      setComplementaryAttachments((prev) => [...prev, ...uploaded]);
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Erro ao anexar documento complementar.",
      );
    } finally {
      setUploadingComplementary(false);
    }
  }

  function handleRemoveComplementary(storedFilename: string) {
    setComplementaryAttachments((prev) =>
      prev.filter((item) => item.stored_filename !== storedFilename),
    );
  }

  async function handleSyncSuppliers() {
    setSyncingSuppliers(true);
    setSyncNotice(null);
    try {
      const res = await syncEquipmentSuppliers();
      const updated = await listEquipmentLibrary();
      setLibrary(updated);
      setSyncNotice(
        `${res.total_synced} equipamentos atualizados com ${res.official_datasheets_count} datasheets oficiais de ${res.suppliers_count} distribuidores BR.`,
      );
    } catch {
      setSyncNotice("Não foi possível atualizar o catálogo agora.");
    } finally {
      setSyncingSuppliers(false);
    }
  }

  async function handleSaveProject() {
    setFormError(null);
    if (!clientName.trim() || clientName.trim().length < 2) {
      setStep(2);
      setFormError("Informe o Nome do Cliente para criar o projeto.");
      return;
    }
    if (!installationAddress.trim() || installationAddress.trim().length < 5) {
      setStep(2);
      setFormError("Informe o Endereço da Instalação para criar o projeto.");
      return;
    }

    const parsedTariff = Number(tariffBrlKwh.replace(",", "."));
    if (!Number.isFinite(parsedTariff) || parsedTariff <= 0.1 || parsedTariff > 5) {
      setStep(2);
      setFormError("Informe uma tarifa válida em R$/kWh (ex: 0.92).");
      return;
    }

    setSaving(true);
    try {
      const attachments: UploadedFileRef[] = [
        ...(invoiceAttachment ? [invoiceAttachment] : []),
        ...complementaryAttachments,
      ];

      const created = await createProject({
        client_name: clientName.trim(),
        client_document: clientDocument.trim(),
        client_phone: clientPhone.trim(),
        client_email: clientEmail.trim(),
        installation_address: installationAddress.trim(),
        utility_company: utilityCompany,
        connection_type: connectionType,
        tariff_brl_kwh: parsedTariff,
        consumption_history: consumptionHistory,
        module_power_wp: sizing?.module_power_wp || modulePowerWp,
        module_doc_id:
          equipmentMode === "custom"
            ? (completeOverrides.moduleDocId ?? sizing?.selected_module_doc_id ?? null)
            : (sizing?.selected_module_doc_id ?? null),
        inverter_doc_id:
          equipmentMode === "custom"
            ? (completeOverrides.inverterDocId ?? sizing?.selected_inverter_doc_id ?? null)
            : (sizing?.selected_inverter_doc_id ?? null),
        module_count_override:
          equipmentMode === "custom" ? completeOverrides.moduleCountOverride : null,
        inverter_quantity: equipmentMode === "custom" ? completeOverrides.inverterQuantity : null,
        structure_type: completeOverrides.structureType,
        notes: notes.trim() || undefined,
        attachments,
      });

      registerPlatformUsage();
      router.push(`/projetos/${created.id}?created=1`);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Erro ao salvar projeto.");
      setSaving(false);
    }
  }

  const canSave = clientName.trim().length >= 2 && installationAddress.trim().length >= 5;
  const remainingQuickSamples = Math.max(0, QUICK_SAMPLE_MAX_USES - platformUses);
  const showQuickSample = usageLoaded && remainingQuickSamples > 0;

  return (
    <div className="space-y-6">
      {/* Cabeçalho limpo + Stepper horizontal de 3 passos */}
      <div className="space-y-4">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[#0F172A]">
            Novo Projeto
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Siga as 3 etapas para dimensionar o sistema e gerar proposta, diagramas e dossiê.
          </p>
        </div>

        {/* Barra de Etapas Clicável */}
        <div
          id="new-project-stepper"
          className="grid grid-cols-1 gap-2 sm:grid-cols-3 rounded-2xl border border-[#E2E8F0] bg-white p-2"
        >
          {STEPS.map((item) => {
            const isActive = step === item.id;
            const isDone =
              (item.id === 1 && (Boolean(invoiceAttachment) || step > 1)) ||
              (item.id === 2 && canSave && step > 2);

            return (
              <button
                key={item.id}
                id={`btn-step-${item.id}`}
                type="button"
                onClick={() => {
                  setFormError(null);
                  setStep(item.id);
                }}
                className={cn(
                  "flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-left transition-all cursor-pointer",
                  isActive
                    ? "bg-[#0F172A] text-white shadow-xs"
                    : "hover:bg-[#F8FAFC] text-[#475569]",
                )}
              >
                <span
                  className={cn(
                    "flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-extrabold",
                    isActive
                      ? "bg-[#F59E0B] text-[#0F172A]"
                      : isDone
                        ? "bg-[#10B981] text-white"
                        : "bg-[#F1F5F9] text-[#64748B]",
                  )}
                >
                  {isDone && !isActive ? <Check className="h-3.5 w-3.5" /> : item.id}
                </span>
                <div className="min-w-0">
                  <p
                    className={cn(
                      "text-xs font-bold truncate",
                      isActive ? "text-white" : "text-[#0F172A]",
                    )}
                  >
                    {item.title}
                  </p>
                  <p
                    className={cn(
                      "text-[11px] truncate",
                      isActive ? "text-slate-300" : "text-[#64748B]",
                    )}
                  >
                    {item.subtitle}
                  </p>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {formError && (
        <div
          id="wizard-error-banner"
          className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700"
        >
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
          <span className="font-medium">{formError}</span>
        </div>
      )}

      {/* Grid Principal: Etapa Ativa (7 cols) + Resumo Limpo (5 cols) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 items-start">
        <div className="lg:col-span-7 space-y-5">
          {/* ==================== ETAPA 1: FATURA E CONSUMO ==================== */}
          {step === 1 && (
            <>
              <Card>
                <CardHeader className="pb-3">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0F172A] text-[#F59E0B]">
                      <FileText className="h-4 w-4" />
                    </div>
                    <div>
                      <CardTitle className="text-base">Conta de Luz (Opcional)</CardTitle>
                      <CardDescription className="text-xs">
                        Envie a fatura em PDF ou foto para preencher cliente e consumo
                        automaticamente.
                      </CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <InvoiceDropzone
                    extracting={extracting}
                    extractionResult={extractionResult}
                    extractionError={extractionError}
                    invoiceAttachment={invoiceAttachment}
                    complementaryAttachments={complementaryAttachments}
                    uploadingComplementary={uploadingComplementary}
                    showQuickSample={showQuickSample}
                    remainingQuickSamples={remainingQuickSamples}
                    onInvoiceFile={handleInvoiceFile}
                    onSampleInvoice={handleSampleInvoice}
                    onComplementaryFiles={handleComplementaryFiles}
                    onRemoveComplementary={handleRemoveComplementary}
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0F172A] text-[#F59E0B]">
                        <Zap className="h-4 w-4" />
                      </div>
                      <div>
                        <CardTitle className="text-base">Consumo de Energia</CardTitle>
                        <CardDescription className="text-xs">
                          Informe a média mensal ou detalhe os últimos 12 meses.
                        </CardDescription>
                      </div>
                    </div>
                    <Badge variant="outline" className="font-mono text-xs">
                      {formatNumberBR(avgConsumptionKwh, 0)} kWh/mês
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 sm:items-end">
                    <div className="space-y-1.5">
                      <Label htmlFor="simple-avg-kwh">Consumo Médio Mensal (kWh/mês)</Label>
                      <Input
                        id="simple-avg-kwh"
                        type="number"
                        min={50}
                        step={10}
                        className="font-mono font-bold text-base"
                        value={avgKwhInput}
                        onChange={(e) => handleSimpleAverageChange(e.target.value)}
                      />
                    </div>
                    <button
                      id="btn-toggle-detailed-months"
                      type="button"
                      onClick={() => setShowDetailedMonths((v) => !v)}
                      className="flex h-10 items-center justify-between rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] px-3.5 text-xs font-semibold text-[#0F172A] hover:border-[#F59E0B] transition-colors cursor-pointer"
                    >
                      <span>Detalhar mês a mês (12 meses)</span>
                      {showDetailedMonths ? (
                        <ChevronUp className="h-4 w-4 text-[#64748B]" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-[#64748B]" />
                      )}
                    </button>
                  </div>

                  {showDetailedMonths && (
                    <div className="pt-2 border-t border-[#E2E8F0]">
                      <ConsumptionHistoryGrid
                        history={consumptionHistory}
                        onChange={(next) => {
                          setConsumptionHistory(next);
                          const valid = next.filter((i) => i.kwh > 0).map((i) => i.kwh);
                          if (valid.length > 0) {
                            setAvgKwhInput(
                              String(
                                Math.round(valid.reduce((acc, v) => acc + v, 0) / valid.length),
                              ),
                            );
                          }
                        }}
                      />
                    </div>
                  )}
                </CardContent>
              </Card>

              <div className="flex justify-end">
                <Button id="btn-next-to-step-2" type="button" size="lg" onClick={() => setStep(2)}>
                  Continuar para Dados do Cliente
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </div>
            </>
          )}

          {/* ==================== ETAPA 2: DADOS DO CLIENTE ==================== */}
          {step === 2 && (
            <>
              <Card>
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0F172A] text-[#F59E0B]">
                        <MapPin className="h-4 w-4" />
                      </div>
                      <div>
                        <CardTitle className="text-base">Dados do Cliente e Conexão</CardTitle>
                        <CardDescription className="text-xs">
                          Preencha os dados principais da unidade consumidora.
                        </CardDescription>
                      </div>
                    </div>
                    {extractionResult && (
                      <Badge variant="emerald" className="hidden sm:inline-flex">
                        <CheckCircle2 className="h-3 w-3" />
                        Lido da fatura
                      </Badge>
                    )}
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5 sm:col-span-2">
                      <Label htmlFor="client-name">Nome do Cliente / Titular *</Label>
                      <Input
                        id="client-name"
                        required
                        placeholder="Ex: Carlos Eduardo Mendes Ferreira"
                        value={clientName}
                        onChange={(e) => setClientName(e.target.value)}
                      />
                    </div>

                    <div className="space-y-1.5 sm:col-span-2">
                      <Label htmlFor="installation-address">Endereço da Instalação *</Label>
                      <Input
                        id="installation-address"
                        required
                        placeholder="Rua Barão de Jaguara, 845 - Campinas - SP"
                        value={installationAddress}
                        onChange={(e) => setInstallationAddress(e.target.value)}
                      />
                    </div>

                    <div className="space-y-1.5 sm:col-span-2">
                      <Label htmlFor="utility-company">Concessionária de Energia *</Label>
                      <UtilitySearchCombobox
                        id="utility-company"
                        value={utilityCompany}
                        onChange={(nextKey, detail) => {
                          setUtilityCompany(nextKey);
                          setSelectedUtilityMeta(detail ?? null);
                          if (detail && !extractionResult) {
                            setTariffBrlKwh(detail.default_tariff_brl_kwh.toFixed(2));
                          }
                        }}
                      />
                      {selectedUtilityMeta && (
                        <p className="text-[11px] text-[#64748B]">
                          Norma{" "}
                          <span className="font-mono font-semibold text-[#11182B]">
                            {selectedUtilityMeta.norm_code}
                          </span>{" "}
                          · {selectedUtilityMeta.states.join("/")}
                        </p>
                      )}
                    </div>

                    <div className="space-y-1.5">
                      <Label>Tipo de Ligação *</Label>
                      <div className="grid grid-cols-3 gap-1.5">
                        {CONNECTION_TYPES.map((type) => (
                          <button
                            key={type}
                            id={`btn-conn-${type.toLowerCase()}`}
                            type="button"
                            onClick={() => setConnectionType(type)}
                            className={cn(
                              "h-10 rounded-lg border text-xs font-semibold transition-all cursor-pointer",
                              connectionType === type
                                ? "border-[#0F172A] bg-[#0F172A] text-white shadow-xs"
                                : "border-[#CBD5E1] bg-white text-[#475569] hover:bg-[#F8FAFC] hover:text-[#0F172A]",
                            )}
                          >
                            {type}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      <Label htmlFor="tariff-brl">Tarifa de Energia (R$/kWh) *</Label>
                      <div className="relative">
                        <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-xs font-bold text-[#64748B]">
                          R$
                        </span>
                        <Input
                          id="tariff-brl"
                          type="number"
                          step="0.01"
                          min="0.2"
                          max="4.0"
                          className="pl-9 font-mono font-semibold"
                          value={tariffBrlKwh}
                          onChange={(e) => setTariffBrlKwh(e.target.value)}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Campos complementares recolhíveis */}
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC]">
                    <button
                      id="btn-toggle-optional-client"
                      type="button"
                      onClick={() => setShowOptionalClient((v) => !v)}
                      className="flex w-full items-center justify-between px-3.5 py-2.5 text-xs font-semibold text-[#475569] hover:text-[#0F172A] cursor-pointer"
                    >
                      <span>CPF/CNPJ, contatos e observações (opcional)</span>
                      {showOptionalClient ? (
                        <ChevronUp className="h-4 w-4" />
                      ) : (
                        <ChevronDown className="h-4 w-4" />
                      )}
                    </button>

                    {showOptionalClient && (
                      <div className="border-t border-[#E2E8F0] bg-white p-4 grid grid-cols-1 gap-4 sm:grid-cols-2 rounded-b-xl">
                        <div className="space-y-1.5">
                          <Label htmlFor="client-document">CPF ou CNPJ</Label>
                          <Input
                            id="client-document"
                            placeholder="000.000.000-00"
                            className="font-mono"
                            value={clientDocument}
                            onChange={(e) => setClientDocument(maskCpfOrCnpj(e.target.value))}
                          />
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="client-phone">Telefone / WhatsApp</Label>
                          <Input
                            id="client-phone"
                            placeholder="(19) 99999-9999"
                            value={clientPhone}
                            onChange={(e) => setClientPhone(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1.5 sm:col-span-2">
                          <Label htmlFor="client-email">E-mail do Cliente</Label>
                          <Input
                            id="client-email"
                            type="email"
                            placeholder="cliente@exemplo.com.br"
                            value={clientEmail}
                            onChange={(e) => setClientEmail(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1.5 sm:col-span-2">
                          <Label htmlFor="project-notes">Observações Técnicas</Label>
                          <Textarea
                            id="project-notes"
                            placeholder="Ex: Telhado colonial face Norte, previsão de ampliação futura..."
                            value={notes}
                            onChange={(e) => setNotes(e.target.value)}
                          />
                        </div>
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>

              <div className="flex items-center justify-between gap-3">
                <Button type="button" variant="outline" onClick={() => setStep(1)}>
                  <ArrowLeft className="h-4 w-4" />
                  Voltar
                </Button>
                <Button id="btn-next-to-step-3" type="button" size="lg" onClick={() => setStep(3)}>
                  Continuar para Equipamentos
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </div>
            </>
          )}

          {/* ==================== ETAPA 3: EQUIPAMENTOS E FINALIZAÇÃO ==================== */}
          {step === 3 && (
            <>
              <Card>
                <CardHeader className="pb-3">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0F172A] text-[#F59E0B]">
                      <Cpu className="h-4 w-4" />
                    </div>
                    <div>
                      <CardTitle className="text-base">Escolha dos Equipamentos</CardTitle>
                      <CardDescription className="text-xs">
                        Use o dimensionamento automático ou selecione modelos específicos da
                        biblioteca.
                      </CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-5">
                  {/* Alternador Automático vs Biblioteca */}
                  <div className="grid grid-cols-2 gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-1.5">
                    <button
                      id="btn-mode-quick-sizing"
                      type="button"
                      onClick={() => setEquipmentMode("auto")}
                      className={cn(
                        "flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-bold transition-all cursor-pointer",
                        equipmentMode === "auto"
                          ? "bg-[#0F172A] text-white shadow-xs"
                          : "text-[#475569] hover:text-[#0F172A]",
                      )}
                    >
                      <Zap className="h-3.5 w-3.5 text-[#F59E0B]" />
                      Automático (Rápido)
                    </button>
                    <button
                      id="btn-mode-complete-sizing"
                      type="button"
                      onClick={() => setEquipmentMode("custom")}
                      className={cn(
                        "flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-bold transition-all cursor-pointer",
                        equipmentMode === "custom"
                          ? "bg-[#0F172A] text-white shadow-xs"
                          : "text-[#475569] hover:text-[#0F172A]",
                      )}
                    >
                      <Sliders className="h-3.5 w-3.5 text-[#F59E0B]" />
                      Escolher Equipamentos
                    </button>
                  </div>

                  {equipmentMode === "auto" ? (
                    <div className="space-y-3">
                      <Label>Potência do Módulo Fotovoltaico</Label>
                      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                        {MODULE_POWER_OPTIONS.map((wp) => (
                          <button
                            key={wp}
                            type="button"
                            onClick={() => setModulePowerWp(wp)}
                            className={cn(
                              "rounded-xl border py-3 font-mono text-sm font-bold transition-all cursor-pointer",
                              modulePowerWp === wp
                                ? "border-[#0F172A] bg-[#0F172A] text-[#F59E0B] shadow-xs"
                                : "border-[#CBD5E1] bg-white text-[#334155] hover:border-[#0F172A]",
                            )}
                          >
                            {wp} Wp
                          </button>
                        ))}
                      </div>
                      <p className="text-xs text-[#64748B]">
                        Você poderá trocar os modelos ou ajustar strings depois na aba{" "}
                        <strong className="text-[#0F172A]">Equipamentos</strong> do projeto.
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-4">
                      {/* Filtros e sincronização */}
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <button
                          id="btn-wizard-popular-only"
                          type="button"
                          onClick={() => setPopularOnly((v) => !v)}
                          className={cn(
                            "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-all cursor-pointer",
                            popularOnly
                              ? "border-[#F59E0B] bg-[#FEF3C7] text-[#92400E]"
                              : "border-[#CBD5E1] bg-white text-[#475569] hover:border-[#F59E0B]",
                          )}
                        >
                          <Star
                            className={cn(
                              "h-3.5 w-3.5",
                              popularOnly && "fill-[#F59E0B] text-[#F59E0B]",
                            )}
                          />
                          Mais Usados BR
                        </button>
                        <Button
                          id="btn-wizard-sync-suppliers"
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={syncingSuppliers}
                          onClick={handleSyncSuppliers}
                          className="h-8 text-xs"
                        >
                          {syncingSuppliers ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin text-[#F59E0B]" />
                          ) : (
                            <RefreshCw className="h-3.5 w-3.5 text-[#F59E0B]" />
                          )}
                          Sincronizar Fornecedores
                        </Button>
                      </div>

                      {syncNotice && (
                        <p className="rounded-lg border border-[#A7F3D0] bg-[#ECFDF5] px-3 py-2 text-xs text-[#047857]">
                          {syncNotice}
                        </p>
                      )}

                      {/* Módulo */}
                      <div className="space-y-1.5">
                        <div className="flex items-center justify-between">
                          <Label htmlFor="wizard-select-module-doc">
                            Módulo Fotovoltaico ({modules.length})
                          </Label>
                          {selectedModuleDoc?.datasheet_url && (
                            <button
                              id="btn-wizard-preview-module-ds"
                              type="button"
                              onClick={() =>
                                setPreviewTarget(equipmentDocToPreviewTarget(selectedModuleDoc))
                              }
                              className="inline-flex items-center gap-1 text-xs font-bold text-[#0F172A] hover:text-[#D97706] cursor-pointer"
                            >
                              <Eye className="h-3.5 w-3.5 text-[#F59E0B]" />
                              Averiguar Datasheet
                            </button>
                          )}
                        </div>
                        <Select
                          id="wizard-select-module-doc"
                          value={completeOverrides.moduleDocId || ""}
                          disabled={libLoading}
                          onChange={(e) => {
                            const nextId = e.target.value || null;
                            const doc = modules.find((m) => m.id === nextId);
                            const wp = Number(doc?.specs_json?.power_wp);
                            if (Number.isFinite(wp) && wp >= 330 && wp <= 750) {
                              setModulePowerWp(Math.round(wp));
                            }
                            setCompleteOverrides({ ...completeOverrides, moduleDocId: nextId });
                          }}
                        >
                          <option value="">Automático ({modulePowerWp} Wp mais usado)</option>
                          {modules.map((m) => (
                            <option key={m.id} value={m.id}>
                              {m.is_popular ? "★ " : ""}
                              {m.model_name} ({m.power_label})
                            </option>
                          ))}
                        </Select>
                      </div>

                      {/* Inversor */}
                      <div className="space-y-1.5">
                        <div className="flex items-center justify-between">
                          <Label htmlFor="wizard-select-inverter-doc">
                            Inversor / Micro / Híbrido ({inverters.length})
                          </Label>
                          {selectedInverterDoc?.datasheet_url && (
                            <button
                              id="btn-wizard-preview-inverter-ds"
                              type="button"
                              onClick={() =>
                                setPreviewTarget(equipmentDocToPreviewTarget(selectedInverterDoc))
                              }
                              className="inline-flex items-center gap-1 text-xs font-bold text-[#0F172A] hover:text-[#D97706] cursor-pointer"
                            >
                              <Eye className="h-3.5 w-3.5 text-[#F59E0B]" />
                              Averiguar Datasheet
                            </button>
                          )}
                        </div>

                        <div className="grid grid-cols-4 gap-1.5">
                          {(
                            [
                              { id: "ALL", label: "Todos" },
                              { id: "string", label: "String" },
                              { id: "micro", label: "Micro" },
                              { id: "hybrid", label: "Híbrido" },
                            ] as const
                          ).map((t) => (
                            <button
                              key={t.id}
                              type="button"
                              onClick={() => setInvTypeFilter(t.id)}
                              className={cn(
                                "rounded-lg border py-1.5 text-xs font-semibold transition-colors cursor-pointer",
                                invTypeFilter === t.id
                                  ? "border-[#0F172A] bg-[#0F172A] text-white"
                                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#475569] hover:border-[#0F172A]",
                              )}
                            >
                              {t.label}
                            </button>
                          ))}
                        </div>

                        <Select
                          id="wizard-select-inverter-doc"
                          value={completeOverrides.inverterDocId || ""}
                          disabled={libLoading}
                          onChange={(e) =>
                            setCompleteOverrides({
                              ...completeOverrides,
                              inverterDocId: e.target.value || null,
                              inverterQuantity: null,
                            })
                          }
                        >
                          <option value="">Automático (ideal para potência e fase)</option>
                          {inverters.map((inv) => (
                            <option key={inv.id} value={inv.id}>
                              {inv.is_popular ? "★ " : ""}
                              {inv.model_name} — {inv.specs_json?.phase || "220V"}
                            </option>
                          ))}
                        </Select>
                      </div>

                      {/* Qtd. Módulos + Estrutura */}
                      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                        <div className="space-y-1.5">
                          <div className="flex items-center justify-between">
                            <Label>Quantidade de Módulos</Label>
                            {completeOverrides.moduleCountOverride !== null && (
                              <button
                                type="button"
                                onClick={() =>
                                  setCompleteOverrides({
                                    ...completeOverrides,
                                    moduleCountOverride: null,
                                  })
                                }
                                className="text-[11px] font-semibold text-[#D97706] underline cursor-pointer"
                              >
                                Voltar p/ Auto
                              </button>
                            )}
                          </div>
                          <div className="flex items-center gap-2">
                            <Button
                              type="button"
                              variant="outline"
                              size="icon"
                              className="h-9 w-9"
                              onClick={() =>
                                setCompleteOverrides({
                                  ...completeOverrides,
                                  moduleCountOverride: Math.max(
                                    1,
                                    (completeOverrides.moduleCountOverride ??
                                      sizing?.module_count ??
                                      8) - 1,
                                  ),
                                })
                              }
                            >
                              <Minus className="h-3.5 w-3.5" />
                            </Button>
                            <Input
                              type="number"
                              min={1}
                              max={2000}
                              value={completeOverrides.moduleCountOverride ?? sizing?.module_count ?? ""}
                              onChange={(e) => {
                                const n = Number.parseInt(e.target.value, 10);
                                setCompleteOverrides({
                                  ...completeOverrides,
                                  moduleCountOverride: Number.isFinite(n) && n >= 1 ? n : null,
                                });
                              }}
                              className="h-9 text-center font-mono font-bold"
                            />
                            <Button
                              type="button"
                              variant="outline"
                              size="icon"
                              className="h-9 w-9"
                              onClick={() =>
                                setCompleteOverrides({
                                  ...completeOverrides,
                                  moduleCountOverride:
                                    (completeOverrides.moduleCountOverride ??
                                      sizing?.module_count ??
                                      8) + 1,
                                })
                              }
                            >
                              <Plus className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        </div>

                        <div className="space-y-1.5">
                          <Label>Estrutura de Fixação</Label>
                          <Select
                            value={completeOverrides.structureType}
                            onChange={(e) =>
                              setCompleteOverrides({
                                ...completeOverrides,
                                structureType: e.target.value,
                              })
                            }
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
                  )}

                  <div className="flex items-center gap-2 rounded-xl border border-[#A7F3D0] bg-[#ECFDF5]/60 px-3.5 py-2.5 text-xs text-[#065F46]">
                    <FileCheck2 className="h-4 w-4 shrink-0 text-[#10B981]" />
                    <span>
                      Os datasheets oficiais e registros INMETRO dos equipamentos selecionados são
                      anexados automaticamente ao Dossiê de Homologação.
                    </span>
                  </div>
                </CardContent>
              </Card>

              <div className="flex items-center justify-between gap-3">
                <Button type="button" variant="outline" onClick={() => setStep(2)}>
                  <ArrowLeft className="h-4 w-4" />
                  Voltar
                </Button>
                <Button
                  id="btn-save-project-step3"
                  type="button"
                  size="lg"
                  disabled={!canSave || saving}
                  onClick={handleSaveProject}
                >
                  {saving ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Salvando projeto...
                    </>
                  ) : (
                    <>
                      <Save className="h-4 w-4" />
                      Salvar Projeto Fotovoltaico
                    </>
                  )}
                </Button>
              </div>
            </>
          )}
        </div>

        {/* Coluna Direita Sticky: Resumo Limpo */}
        <div className="lg:col-span-5">
          <QuickSizingPanel
            sizing={sizing}
            loading={sizingLoading}
            saving={saving}
            currentStep={step}
            onGoToStep={(nextStep) => {
              setFormError(null);
              setStep(nextStep);
            }}
            onSaveProject={handleSaveProject}
            canSave={canSave}
          />
        </div>
      </div>

      <DatasheetPreviewModal target={previewTarget} onClose={() => setPreviewTarget(null)} />
    </div>
  );
}
