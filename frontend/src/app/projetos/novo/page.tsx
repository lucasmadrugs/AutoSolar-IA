"use client";

import { HelpCenter } from "@/components/HelpCenter";
import { acceptCandidate, replaceInvoice, type InvoiceForm } from "@/lib/invoiceForm";
import React, { useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  Boxes,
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
  Scale,
  Sliders,
  Star,
  Zap,
} from "lucide-react";

import { projectEquipment } from "@/lib/companyCatalog";
import { useAuth } from "@/components/auth/AuthProvider";
import { UtilityNormasDrawer } from "@/components/library/UtilityNormasDrawer";
import {
  DatasheetPreviewModal,
  equipmentDocToPreviewTarget,
  type DatasheetPreviewTarget,
} from "@/components/sizing/DatasheetPreviewModal";
import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { StatusAlert } from "@/components/ui/status-alert";
import { Textarea } from "@/components/ui/textarea";
import { ConsumptionHistoryGrid } from "@/components/wizard/ConsumptionHistoryGrid";
import { LocationPicker, MailingAddress } from "@/components/location/LocationPicker";
import type { VerifiedPoint } from "@/lib/types";
import { NewProjectKits, useNewProjectKits } from "@/components/wizard/NewProjectKits";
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
  bomLibrary,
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

const STEPS: { id: 1 | 2; title: string; subtitle: string }[] = [
  { id: 1, title: "Dados do Cliente e Fatura", subtitle: "Titular, conta de luz e consumo" },
  { id: 2, title: "Equipamentos", subtitle: "Escolha do kit e resumo do sistema" },
];

export default function NewProjectWizardPage() {
  return (
    <React.Suspense fallback={<Loader2 role="img" aria-label="Abrindo novo projeto" className="mx-auto my-8 size-6 animate-spin text-[var(--amber-600)]" />}>
      <WizardRoute />
    </React.Suspense>
  );
}

function WizardRoute() {
  const initialKit = useSearchParams().get("kit");
  return <NewProjectWizard key={initialKit} initialKit={initialKit} />;
}

function NewProjectWizard({ initialKit }: { initialKit: string | null }) {
  const router = useRouter();
  const { user } = useAuth();

  // Navegação limpa em 2 etapas: 1) Dados do Cliente e Fatura | 2) Equipamentos (+ Resumo do Sistema)
  const [declared, setDeclared] = useState(false);
  const [step, setStep] = useState<1 | 2>(1);
  const [showDetailedMonths, setShowDetailedMonths] = useState(false);
  const [showOptionalClient, setShowOptionalClient] = useState(false);

  // Controle de exibição do teste rápido apenas nos 3 primeiros usos da plataforma
  const [platformUses, setPlatformUses] = useState<number>(QUICK_SAMPLE_MAX_USES);
  const [usageLoaded, setUsageLoaded] = useState<boolean>(false);

  // Estado dos dados da unidade consumidora
  const [unit, setUnit] = useState({uc_number:"", consumer_class:"", subgroup:"", grid_voltage:""});
  const [clientName, setClientName] = useState("");
  const [clientDocument, setClientDocument] = useState("");
  const [clientPhone, setClientPhone] = useState("");
  const [clientEmail, setClientEmail] = useState("");
  const [mailing,setMailing] = useState<string|null>(null);
  const [verified,setVerified] = useState<VerifiedPoint|null>(null);
  const [mapOpen,setMapOpen] = useState(false);
  const [manualAddress,setManualAddress] = useState(false);
  const [installationAddress, setInstallationAddress] = useState("");
  const [utilityCompany, setUtilityCompany] = useState<UtilityCompany>("");
  const [selectedUtilityMeta, setSelectedUtilityMeta] = useState<ConcessionariaSummary | null>(null);
  const [normasDrawerOpen, setNormasDrawerOpen] = useState(false);
  const [connectionType, setConnectionType] = useState<ConnectionType | "">("");
  const [tariffBrlKwh, setTariffBrlKwh] = useState<string>("");
  const [consumptionHistory, setConsumptionHistory] = useState<MonthlyConsumptionItem[]>(() =>
    buildDefault12Months(0),
  );
  const [avgKwhInput, setAvgKwhInput] = useState<string>("");
  const [notes, setNotes] = useState("");

  // Equipamentos (Etapa 2)
  const [equipmentMode, setEquipmentMode] = useState<"auto" | "kit" | "custom">(
    initialKit ? "kit" : "auto",
  );
  const [modulePowerWp, setModulePowerWp] = useState<number>(555);
  const [completeOverrides, setCompleteOverrides] = useState<CompleteSizingOverrides>({
    moduleDocId: null,
    inverterDocId: null,
    moduleCountOverride: null,
    inverterQuantity: null,
    structureType: "Telhado Cerâmico",
  });
  const [libraryWarning, setLibraryWarning] = useState<string | null>(null);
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
  const [accepted, setAccepted] = useState<string[]>([]);
  const [extractionError, setExtractionError] = useState<string | null>(null);
  const [invoiceAttachment, setInvoiceAttachment] = useState<UploadedFileRef | null>(null);
  const [complementaryAttachments, setComplementaryAttachments] = useState<UploadedFileRef[]>([]);
  const [uploadingComplementary, setUploadingComplementary] = useState(false);

  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    projectEquipment(listEquipmentLibrary(), bomLibrary()).then(({ documents, warning }) => {
      if (!active) return;
      if (documents) setLibrary(documents);
      setLibraryWarning(warning);
      setLibLoading(false);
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

  const site = useMemo(() => ({
    installation_address: installationAddress.trim(),
    utility_company: utilityCompany,
    connection_type: connectionType as ConnectionType,
    tariff_brl_kwh: Number(tariffBrlKwh.replace(",", ".")),
    consumption_history: consumptionHistory,
    module_power_wp: modulePowerWp,
  }), [installationAddress, utilityCompany, connectionType, tariffBrlKwh, consumptionHistory, modulePowerWp]);

  const manual = equipmentMode === "custom";
  const usingKit = equipmentMode === "kit";
  const sizingInput = useMemo(() => ({
    installation_address: site.installation_address,
    utility_company: utilityCompany,
    connection_type: connectionType as ConnectionType,
    tariff_brl_kwh: site.tariff_brl_kwh,
    consumption_history: consumptionHistory,
    module_power_wp: modulePowerWp,
    module_doc_id: manual ? completeOverrides.moduleDocId : null,
    inverter_doc_id: manual ? completeOverrides.inverterDocId : null,
    module_count_override: manual ? completeOverrides.moduleCountOverride : null,
    inverter_quantity: manual ? completeOverrides.inverterQuantity : null,
    structure_type: completeOverrides.structureType,
  }), [site.installation_address, utilityCompany, connectionType, site.tariff_brl_kwh, consumptionHistory, modulePowerWp, manual, completeOverrides]);
  const [calculation, setCalculation] = useState<{
    input: typeof sizingInput;
    data?: QuickSizingResponse;
    error?: string;
  }>();
  const tariffReview = extractionResult && extractionResult.extracted.fields?.tariff_brl_kwh?.state !== "lido" &&
    Math.abs(extractionResult.extracted.tariff_brl_kwh - site.tariff_brl_kwh) < 0.005;
  const inputsReady = (!tariffReview || accepted.includes("tariff_brl_kwh")) && !!utilityCompany && !!connectionType && site.tariff_brl_kwh > 0.1 &&
    site.tariff_brl_kwh <= 5 && consumptionHistory.some(m => m.kwh > 0) && !extracting;
  useEffect(() => {
    if (!inputsReady) return;
    let active = true;
    const timer = setTimeout(() => {
      calculateQuickSizing(sizingInput)
        .then((data) => { if (active) setCalculation({ input: sizingInput, data }); })
        .catch((err) => { if (active) setCalculation({ input: sizingInput, error: err.message }); });
    }, 180);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [sizingInput, inputsReady]);

  const result = calculation?.input === sizingInput ? calculation : null;
  const sizing = result?.data ?? null;
  const kits = useNewProjectKits(step === 2 && usingKit && !!result, site, initialKit, sizing?.system_power_kwp);
  const review = usingKit ? kits.sizing : sizing;
  const ready = inputsReady && !!review && (!usingKit || (!!kits.selection && !review.bom?.alerts.some(a => a.level === "error")));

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
    if (Number.isFinite(val) && val >= 0) {
      setConsumptionHistory((prev) => prev.map((m) => ({ ...m, origin:"estimado", kwh: Math.round(val) })));
    }
  }

  function registerPlatformUsage() {
    if (!user?.integrador_id) return;
    const next = Math.max(platformUses, readStoredUsageCount(user.integrador_id)) + 1;
    writeStoredUsageCount(user.integrador_id, next);
    setPlatformUses(next);
  }

  const [referenceMonth, setReferenceMonth] = useState("");
  const derived = React.useRef<Partial<InvoiceForm>>({});
  const empty = useMemo<InvoiceForm>(() => ({
    client_name:"", client_document:"", installation_address:"", mailing_address:"",
    utility_company:"", uc_number:"", consumer_class:"", subgroup:"", nominal_voltage:"",
    connection_type:"", tariff_brl_kwh:"", consumption_history:buildDefault12Months(0), reference_month:"",
  }), []);
  const current = React.useRef(empty);
  React.useLayoutEffect(() => {
    current.current = {
      client_name:clientName, client_document:clientDocument, installation_address:installationAddress,
      mailing_address:mailing ?? "", utility_company:utilityCompany, uc_number:unit.uc_number,
      consumer_class:unit.consumer_class, subgroup:unit.subgroup, nominal_voltage:unit.grid_voltage,
      connection_type:connectionType, tariff_brl_kwh:tariffBrlKwh, consumption_history:consumptionHistory,
      reference_month:referenceMonth,
    };
  });

  function applyValues(values: InvoiceForm) {
    setClientName(values.client_name);
    setClientDocument(values.client_document);
    if (values.client_document) setShowOptionalClient(true);
    setInstallationAddress(values.installation_address);
    setMailing(values.mailing_address || null);
    setUtilityCompany(values.utility_company);
    setUnit({uc_number:values.uc_number, consumer_class:values.consumer_class,
      subgroup:values.subgroup, grid_voltage:values.nominal_voltage});
    setReferenceMonth(values.reference_month);
    setConnectionType(values.connection_type);
    setTariffBrlKwh(values.tariff_brl_kwh);
    setConsumptionHistory(values.consumption_history);
    if (current.current.consumption_history !== values.consumption_history) {
      const months = values.consumption_history.filter(m => m.kwh > 0);
      setAvgKwhInput(months.length ? String(Math.round(months.reduce((sum,m) => sum+m.kwh,0)/months.length)) : "");
    }
    if (values.installation_address !== current.current.installation_address || values.uc_number !== current.current.uc_number) setVerified(null);
    if (values.utility_company !== current.current.utility_company) setSelectedUtilityMeta(null);
  }

  function acceptField(key: string) {
    if (!extractionResult || extracting) return;
    const patch = acceptCandidate(extractionResult,key);
    applyValues({...current.current,...patch});
    Object.assign(derived.current,patch);
    setAccepted(prev => [...new Set([...prev,...Object.keys(patch)])]);
  }

  const sequence = React.useRef(0);
  async function handleInvoiceFile(file: File) {
    const request = ++sequence.current;
    setExtracting(true);
    setExtractionError(null);
    setFormError(null);
    try {
      const result = await extractInvoice(declared, file, modulePowerWp);
      if (request !== sequence.current) return;
      const next = replaceInvoice(current.current,derived.current,result,empty);
      derived.current = next.derived;
      setAccepted([]);
      setExtractionResult(result);
      setInvoiceAttachment(result.attachment);
      setVerified(null);
      setSelectedUtilityMeta(null);
      setMapOpen(true);
      applyValues(next.values);
    } catch (err) {
      if (request === sequence.current) setExtractionError(
        err instanceof Error ? err.message : "Não foi possível processar o arquivo enviado.",
      );
    } finally {
      if (request === sequence.current) setExtracting(false);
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
        const ref = await uploadComplementaryAttachment(declared, file);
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
      const { documents, warning } = await projectEquipment(listEquipmentLibrary(), bomLibrary());
      setLibraryWarning(warning);
      if (!documents) return;
      setLibrary(documents);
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
      setStep(1);
      setFormError("Informe o Nome do Cliente para criar o projeto.");
      return;
    }
    if (!installationAddress.trim() || installationAddress.trim().length < 5) {
      setStep(1);
      setFormError("Informe o Endereço da Instalação para criar o projeto.");
      return;
    }

    const parsedTariff = Number(tariffBrlKwh.replace(",", "."));
    if (!Number.isFinite(parsedTariff) || parsedTariff <= 0.1 || parsedTariff > 5) {
      setStep(1);
      setFormError("Informe uma tarifa válida em R$/kWh (ex: 0.92).");
      return;
    }

    if (mailing !== null && mailing.trim().length<5) {
      setFormError("Informe o endereço de correspondência ou vincule à instalação.");
      setStep(1); return;
    }
    if (!ready || saving) return;
    setSaving(true);
    try {
      const attachments: UploadedFileRef[] = [
        ...(invoiceAttachment ? [invoiceAttachment] : []),
        ...complementaryAttachments,
      ];

      const ext = extractionResult?.extracted;
      const created = await createProject(declared, {
        client_name: clientName.trim(),
        client_document: clientDocument.trim(),
        client_phone: clientPhone.trim(),
        client_email: clientEmail.trim(),
        ...unit,
        invoice_acceptances: accepted,
        reference_month: referenceMonth || undefined,
        mailing_address: mailing || undefined,
        installation_address_structured: installationAddress === ext?.installation_address ? ext.installation_address_structured ?? undefined : undefined,
        mailing_address_structured: mailing && mailing === ext?.mailing_address ? ext.mailing_address_structured ?? undefined : undefined,
        field_provenance: extractionResult?.field_provenance,
        ...site,
        location:{version:"",mailing,uc:unit.uc_number,points:verified?{entrada:verified}:{}},
        ...(usingKit ? { kit: kits.selection } : {
          ...sizingInput,
          module_power_wp: sizing?.module_power_wp || modulePowerWp,
          module_doc_id: sizingInput.module_doc_id ?? sizing?.selected_module_doc_id ?? null,
          inverter_doc_id: sizingInput.inverter_doc_id ?? sizing?.selected_inverter_doc_id ?? null,
        }),
        notes: notes.trim() || undefined,
        attachments,
      });

      registerPlatformUsage();
      const destination = new URLSearchParams({ created: "1" });
      if (usingKit) destination.set("tab", "dimensionamento");
      router.push(`/projetos/${created.id}?${destination}`);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Erro ao salvar projeto.");
      if (usingKit) kits.reload();
      window.scrollTo({ top: 0, behavior: "smooth" });
      setSaving(false);
    }
  }

  const canSave = declared && inputsReady && clientName.trim().length >= 2 && installationAddress.trim().length >= 5;
  const remainingQuickSamples = Math.max(0, QUICK_SAMPLE_MAX_USES - platformUses);
  const showQuickSample = usageLoaded && remainingQuickSamples > 0;

  return (
    <div className="space-y-6">
      {/* Cabeçalho limpo + Stepper de 2 etapas */}
      <div className="space-y-4">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 className="font-sans text-2xl sm:text-3xl font-extrabold tracking-tight text-[var(--ink)]">
              Novo Projeto
            </h1>
            <HelpCenter screen="Novo Projeto" step={step} />
          </div>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Preencha os dados do cliente e a fatura, depois escolha os equipamentos para gerar o
            projeto.
          </p>
        </div>

        <div
          id="new-project-stepper"
          className="surface-sheet grid grid-cols-1 gap-2 p-2 sm:grid-cols-2"
        >
          {STEPS.map((item) => {
            const isActive = step === item.id;
            const isDone = item.id === 1 && canSave && step > 1;

            return (
              <button
                key={item.id}
                id={`btn-step-${item.id}`}
                type="button"
                disabled={saving || (item.id === 2 && (!declared || !inputsReady))}
                onClick={() => {
                  setFormError(null);
                  setStep(item.id);
                }}
                className={cn(
                  "flex min-h-11 items-center gap-3 rounded-[var(--radius-control)] px-4 py-2.5 text-left transition-colors cursor-pointer",
                  isActive
                    ? "app-focus-dark bg-[var(--navy-950)] text-[var(--surface)]"
                    : "app-focus text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)]",
                )}
              >
                <span
                  className={cn(
                    "flex h-7 w-7 shrink-0 items-center justify-center rounded-[var(--radius-stamp)] font-mono text-xs font-bold tabular-nums",
                    isActive
                      ? "bg-[var(--amber-500)] text-[var(--navy-950)]"
                      : isDone
                        ? "bg-[var(--success)] text-[var(--surface)]"
                        : "border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
                  )}
                >
                  {isDone && !isActive ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : item.id}
                </span>
                <div className="min-w-0">
                  <p
                    className={cn(
                      "truncate text-xs font-bold sm:text-sm",
                      isActive ? "text-[var(--surface)]" : "text-[var(--ink)]",
                    )}
                  >
                    {item.title}
                  </p>
                  <p
                    className={cn(
                      "truncate text-[11px]",
                      isActive ? "text-[var(--surface)]/75" : "text-[var(--ink-muted)]",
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
        <StatusAlert
          id="wizard-error-banner"
          severity="blocking"
          severityLabel="Erro"
          title="Não foi possível continuar"
          description={formError}
        />
      )}

      {/* ==================== ETAPA 1: DADOS DO CLIENTE + FATURA E CONSUMO (SEM RESUMO DO SISTEMA) ==================== */}
      {step === 1 && (
        <div className="mx-auto max-w-4xl space-y-6">
          {/* Seção 1: Dados do Cliente */}
          <Card id="card-client-data">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--navy-950)] text-[var(--amber-600)]">
                    <MapPin className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div>
                    <CardTitle className="text-base">Dados do Cliente</CardTitle>
                    <CardDescription className="text-xs">
                      Preencha os dados da unidade consumidora. Confira os campos sugeridos pelo PDF.
                    </CardDescription>
                  </div>
                </div>
                {extractionResult && (
                  <Badge variant="emerald" className="hidden sm:inline-flex">
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                    Fatura anexada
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

                {([["uc_number", "UC"], ["consumer_class", "Classe"], ["subgroup", "Subgrupo"]] as const).map(([key,label]) => (
                  <div className="space-y-1.5" key={key}>
                    <Label htmlFor={key}>{label}</Label>
                    <Input id={key} aria-describedby={key === "uc_number" ? "uc-help" : undefined} value={unit[key]} onChange={event => {
                      setUnit({ ...unit, [key]: event.target.value });
                      if (key === "uc_number") setVerified(null);
                    }}/>
                    {key === "uc_number" && (
                      <p id="uc-help" className="text-xs text-[var(--ink-muted)]">
                        O número da unidade consumidora na fatura identifica a instalação do projeto.
                      </p>
                    )}
                  </div>
                ))}
                <div className="space-y-1.5">
                  <Label htmlFor="grid-voltage">Tensão da rede (V)</Label>
                  <Select id="grid-voltage" value={unit.grid_voltage}
                    onChange={event => setUnit({ ...unit, grid_voltage: event.target.value })}>
                    <option value="">A confirmar</option>
                    {["127/220", "220/380", "127/254", "120/240", "115/230", "220/440"].map(value =>
                      <option key={value} value={value}>{value}</option>
                    )}
                  </Select>
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="installation-address">Endereço da Instalação *</Label>
                  <Input
                    id="installation-address"
                    required
                    placeholder="Rua Barão de Jaguara, 845 - Campinas - SP"
                    value={installationAddress}
                    maxLength={500}
                    onChange={e=>{setInstallationAddress(e.target.value);setManualAddress(!!e.target.value);setVerified(null);}}
                  />
                  <MailingAddress address={installationAddress} value={mailing} onChange={m=>{setMailing(m);setManualAddress(true);}}/>
                  {manualAddress && extractionResult?.extracted.installation_address && installationAddress!==extractionResult.extracted.installation_address &&
                    <p className="text-xs text-[var(--warning-text)]">Instalação manual preservada. Endereço lido · {extractionResult.extracted.installation_address}</p>}
                  {installationAddress.trim().length>=5 && <details open={mapOpen} onToggle={event=>setMapOpen(event.currentTarget.open)} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3">
                    <summary className="cursor-pointer text-xs font-semibold text-[var(--ink)]">Mapa da instalação · {verified?"ponto conferido":"conferir localização"}</summary>
                    {mapOpen && <div className="mt-3"><LocationPicker key={installationAddress} wizard address={installationAddress} role="entrada" invoice={!!invoiceAttachment && !manualAddress}
                      saved={verified} onConfirm={setVerified} onDirty={()=>setVerified(null)}/></div>}
                  </details>}
                </div>

                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="utility-company">Concessionária de Energia *</Label>
                  <UtilitySearchCombobox
                    id="utility-company"
                    value={utilityCompany}
                    onChange={(nextKey, detail) => {
                      setUtilityCompany(nextKey);
                      setSelectedUtilityMeta(detail ?? null);
                    }}
                  />
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5">
                    {selectedUtilityMeta ? (
                      <p className="text-[11px] text-[var(--ink-muted)]">
                        Norma{" "}
                        <span className="font-mono font-semibold text-[var(--ink)]">
                          {selectedUtilityMeta.norm_code}
                        </span>{" "}
                        · {selectedUtilityMeta.states.join("/")}
                      </p>
                    ) : (
                      <span className="text-xs text-[var(--warning-text)]">{!utilityCompany && "Selecione a distribuidora para continuar."}</span>
                    )}
                    <button
                      hidden={!utilityCompany}
                      disabled={!utilityCompany}
                      id="btn-wizard-view-utility-normas"
                      type="button"
                      onClick={() => setNormasDrawerOpen(true)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] hover:bg-[var(--amber-bg)] transition-colors cursor-pointer"
                    >
                      <Scale className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                      Ver exigências e modelos da {selectedUtilityMeta?.short_name || utilityCompany}
                    </button>
                  </div>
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
                          "h-10 rounded-lg border text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                          connectionType === type
                            ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)] shadow-xs"
                            : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]",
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
                    <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-xs font-bold text-[var(--ink-muted)]">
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
                      onChange={(e) => {
                        setTariffBrlKwh(e.target.value);
                        setAccepted(prev => prev.filter(key => key !== "tariff_brl_kwh"));
                      }}
                    />
                  </div>
                  {tariffReview && (
                    <label className="text-xs text-[var(--warning-text)]">
                      <input type="checkbox" checked={accepted.includes("tariff_brl_kwh")}
                        onChange={e => setAccepted(e.target.checked ? [...accepted,"tariff_brl_kwh"] : accepted.filter(key => key !== "tariff_brl_kwh"))} />
                      {" "}Conferi a tarifa sugerida e autorizo seu uso no cálculo.
                    </label>
                  )}
                </div>
              </div>

              {/* Campos complementares recolhíveis */}
              <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)]">
                <button
                  id="btn-toggle-optional-client"
                  type="button"
                  onClick={() => setShowOptionalClient((v) => !v)}
                  className="flex w-full items-center justify-between px-3.5 py-2.5 text-xs font-semibold text-[var(--ink-muted)] hover:text-[var(--ink)] cursor-pointer"
                >
                  <span>CPF/CNPJ, contatos e observações (opcional)</span>
                  {showOptionalClient ? (
                    <ChevronUp className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <ChevronDown className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>

                {showOptionalClient && (
                  <div className="border-t border-[var(--border)] bg-[var(--surface)] p-4 grid grid-cols-1 gap-4 sm:grid-cols-2 rounded-b-xl">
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

          {/* Seção 2: Fatura e Consumo (separado logo em sequência) */}
          <Card id="card-invoice-consumption">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--navy-950)] text-[var(--amber-600)]">
                    <FileText className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div>
                    <CardTitle className="text-base">Fatura e Consumo</CardTitle>
                    <CardDescription className="text-xs">
                      Preencha o consumo manualmente ou confirme a declaração para enviar a fatura.
                      A declaração também é necessária para salvar o projeto.
                    </CardDescription>
                  </div>
                </div>
                <Badge variant="outline" className="shrink-0 whitespace-nowrap font-mono text-xs">
                  {formatNumberBR(avgConsumptionKwh, 0)} kWh/mês
                </Badge>
              </div>
            </CardHeader>

            <CardContent className="space-y-5">
              <Checkbox
                checked={declared}
                onChange={(e) => setDeclared(e.target.checked)}
                label="Declaro que tenho base legal para usar e compartilhar os dados deste cliente neste projeto."
              />
              {declared && <InvoiceDropzone
                accepted={accepted} onAccept={acceptField}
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
              />}

              <Separator />

              {consumptionHistory.some(m => m.origin === "estimado") && (
                <p className="text-xs text-[var(--warning-text)]">O histórico inclui estimativas. Confira cada mês nos detalhes.</p>
              )}
              {!inputsReady && <p className="text-sm">Para calcular, informe distribuidora, ligação, tarifa e consumo.</p>}
              {/* Consumo Mensal */}
              <div className="space-y-4">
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
                    className="flex h-10 items-center justify-between rounded-lg border border-[var(--line)] bg-[var(--surface-subtle)] px-3.5 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] transition-colors cursor-pointer"
                  >
                    <span>Detalhar mês a mês (12 meses)</span>
                    {showDetailedMonths ? (
                      <ChevronUp className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                    ) : (
                      <ChevronDown className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                    )}
                  </button>
                </div>

                {showDetailedMonths && (
                  <div className="pt-2 border-t border-[var(--border)]">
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
              </div>
            </CardContent>
          </Card>

          <div className="flex justify-end">
            <Button
              id="btn-next-to-equipments"
              disabled={!declared || !inputsReady}
              type="button"
              size="lg"
              onClick={() => {
                setFormError(null);
                setStep(2);
                window.scrollTo({ top: 0 });
              }}
            >
              Continuar para Equipamentos
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
        </div>
      )}

      {/* ==================== ETAPA 2: EQUIPAMENTOS + RESUMO DO SISTEMA ==================== */}
      {step === 2 && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 items-start">
          <div className="min-w-0 lg:col-span-7 space-y-5">
            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--navy-950)] text-[var(--amber-600)]">
                    <Cpu className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div>
                    <CardTitle className="text-base">Escolha dos Equipamentos</CardTitle>
                    <CardDescription className="text-xs">
                      Dimensione pelo consumo, reutilize um kit ou escolha os modelos.
                    </CardDescription>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-5">
                {libraryWarning && (
                  <p role="alert" className="text-sm text-[var(--warning-text)]">{libraryWarning}</p>
                )}
                <div className="grid grid-cols-3 gap-1 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-1">
                  {([
                    ["auto", "quick", Zap, "Automático"],
                    ["kit", "kit", Boxes, "Kits da empresa"],
                    ["custom", "complete", Sliders, "Manual"],
                  ] as const).map(([mode, id, Icon, label]) => (
                    <button
                      key={mode}
                      id={`btn-mode-${id}-sizing`}
                      type="button"
                      disabled={saving}
                      aria-pressed={equipmentMode === mode}
                      onClick={() => { setEquipmentMode(mode); setFormError(null); }}
                      className="flex cursor-pointer flex-col items-center justify-center gap-1 rounded-lg px-1 py-2 text-center text-[11px] font-bold text-[var(--ink-muted)] transition hover:bg-[var(--surface-subtle)] aria-pressed:bg-[var(--navy-950)] aria-pressed:text-[var(--surface)] sm:flex-row sm:gap-2 sm:text-xs"
                    >
                      <Icon className="size-4 shrink-0 text-[var(--amber-600)]" aria-hidden="true" />
                      {label}
                    </button>
                  ))}
                </div>

                {usingKit ? (
                  <NewProjectKits state={kits} editSite={() => setStep(1)} />
                ) : equipmentMode === "auto" ? (
                  <div className="space-y-3">
                    <Label>Potência do Módulo Fotovoltaico</Label>
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                      {MODULE_POWER_OPTIONS.map((wp) => (
                        <button
                          key={wp}
                          type="button"
                          onClick={() => setModulePowerWp(wp)}
                          className={cn(
                            "rounded-xl border py-3 font-mono text-sm font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                            modulePowerWp === wp
                              ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--amber-600)] shadow-xs"
                              : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--navy-950)]",
                          )}
                        >
                          {wp} Wp
                        </button>
                      ))}
                    </div>
                    <p className="text-xs text-[var(--ink-muted)]">
                      Você poderá trocar os modelos ou ajustar strings depois na aba{" "}
                      <strong className="text-[var(--ink)]">Equipamentos</strong> do projeto.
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
                          "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                          popularOnly
                            ? "border-[var(--amber-500)] bg-[var(--amber-bg)] text-[var(--warning-text)]"
                            : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-muted)] hover:border-[var(--amber-600)]",
                        )}
                      >
                        <Star
                          className={cn(
                            "h-3.5 w-3.5",
                            popularOnly && "fill-[var(--amber-500)] text-[var(--amber-600)]",
                          )}
                        aria-hidden="true" />
                        Mais Usados BR
                      </button>
                      {user?.platform_permissions?.includes("global_catalog:sync") && (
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
                            <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--amber-600)]" aria-hidden="true" />
                          ) : (
                            <RefreshCw className="h-3.5 w-3.5 text-[var(--amber-600)]" aria-hidden="true" />
                          )}
                          Sincronizar Fornecedores
                        </Button>
                      )}
                    </div>

                    {syncNotice && (
                      <p className="rounded-lg border border-[var(--success-border)] bg-[var(--success-bg)] px-3 py-2 text-xs text-[var(--success-text)]">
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
                            className="inline-flex items-center gap-1 text-xs font-bold text-[var(--ink)] hover:text-[var(--amber-700)] cursor-pointer"
                          >
                            <Eye className="h-3.5 w-3.5 text-[var(--amber-600)]" aria-hidden="true" />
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
                            className="inline-flex items-center gap-1 text-xs font-bold text-[var(--ink)] hover:text-[var(--amber-700)] cursor-pointer"
                          >
                            <Eye className="h-3.5 w-3.5 text-[var(--amber-600)]" aria-hidden="true" />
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
                                ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                                : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:border-[var(--navy-950)]",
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
                          <Label htmlFor="wizard-module-count">Quantidade de Módulos</Label>
                          {completeOverrides.moduleCountOverride !== null && (
                            <button
                              type="button"
                              onClick={() =>
                                setCompleteOverrides({
                                  ...completeOverrides,
                                  moduleCountOverride: null,
                                })
                              }
                              className="text-[11px] font-semibold text-[var(--amber-700)] underline cursor-pointer"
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
                            aria-label="Diminuir quantidade de módulos"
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
                            <Minus className="h-3.5 w-3.5" aria-hidden="true" />
                          </Button>
                          <Input
                            id="wizard-module-count"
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
                            aria-label="Aumentar quantidade de módulos"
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
                            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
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

                <div className="flex items-center gap-2 rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)]/60 px-3.5 py-2.5 text-xs text-[var(--success-text)]">
                  <FileCheck2 className="h-4 w-4 shrink-0 text-[var(--success-text)]" aria-hidden="true" />
                  <span>
                    O dossiê inclui as fichas disponíveis. Confira os registros INMETRO aplicáveis.
                  </span>
                </div>
              </CardContent>
            </Card>

            <div className="flex items-center justify-between gap-3">
              <Button type="button" variant="outline" disabled={saving} onClick={() => setStep(1)}>
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                Voltar para Dados e Fatura
              </Button>
            </div>
          </div>

          {/* Coluna Direita Sticky: Resumo do Sistema (apenas na etapa de Equipamentos) */}
          <div className="min-w-0 lg:col-span-5 lg:sticky lg:top-6">
            <QuickSizingPanel
              sizing={review}
              kitMode={usingKit}
              reference={sizing}
              sizingError={usingKit ? kits.error : result?.error}
              loading={!result || kits.loading}
              saving={saving}
              onGoToClientStep={() => {
                setFormError(null);
                setStep(1);
              }}
              onSaveProject={handleSaveProject}
              canSave={canSave}
            />
          </div>
        </div>
      )}

      <DatasheetPreviewModal target={previewTarget} onClose={() => setPreviewTarget(null)} />
      <UtilityNormasDrawer
        open={normasDrawerOpen}
        utilityKey={utilityCompany}
        onClose={() => setNormasDrawerOpen(false)}
      />
    </div>
  );
}
