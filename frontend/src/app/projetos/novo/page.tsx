"use client";

import React, { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, CheckCircle2, FileText, MapPin, Zap } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
  uploadComplementaryAttachment,
} from "@/lib/api";
import { buildDefault12Months, maskCpfOrCnpj } from "@/lib/formatters";
import {
  CONNECTION_TYPES,
  type ConcessionariaSummary,
  type ConnectionType,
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
    // ignora restrição de storage do navegador
  }
}

export default function NewProjectWizardPage() {
  const router = useRouter();
  const { user } = useAuth();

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
  const [modulePowerWp, setModulePowerWp] = useState<number>(555);
  const [completeOverrides, setCompleteOverrides] = useState<CompleteSizingOverrides>({
    moduleDocId: null,
    inverterDocId: null,
    moduleCountOverride: null,
    inverterQuantity: null,
    structureType: "Telhado Cerâmico",
  });
  const [notes, setNotes] = useState("");

  // Estado de anexos e extração inteligente
  const [extracting, setExtracting] = useState(false);
  const [extractionResult, setExtractionResult] = useState<InvoiceExtractionResponse | null>(null);
  const [extractionError, setExtractionError] = useState<string | null>(null);
  const [invoiceAttachment, setInvoiceAttachment] = useState<UploadedFileRef | null>(null);
  const [complementaryAttachments, setComplementaryAttachments] = useState<UploadedFileRef[]>([]);
  const [uploadingComplementary, setUploadingComplementary] = useState(false);

  // Estado do Dimensionamento Rápido em tempo real
  const [sizing, setSizing] = useState<QuickSizingResponse | null>(null);
  const [sizingLoading, setSizingLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Verifica quantidade de usos iniciais da integradora (projetos criados + testes rápidos)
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

  // Recalcula o Dimensionamento sempre que consumo, concessionária, ligação, tarifa ou equipamentos mudarem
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
        module_doc_id: completeOverrides.moduleDocId,
        inverter_doc_id: completeOverrides.inverterDocId,
        module_count_override: completeOverrides.moduleCountOverride,
        inverter_quantity: completeOverrides.inverterQuantity,
        structure_type: completeOverrides.structureType,
      })
        .then((res) => setSizing(res))
        .catch(() => {
          // Mantém o último dimensionamento válido em caso de erro transitório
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
    completeOverrides,
  ]);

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
      if (ext.client_document) setClientDocument(ext.client_document);
      if (ext.installation_address) setInstallationAddress(ext.installation_address);
      setUtilityCompany(ext.utility_company);
      setConnectionType(ext.connection_type);
      setTariffBrlKwh(String(ext.tariff_brl_kwh));
      if (ext.consumption_history.length > 0) {
        setConsumptionHistory(ext.consumption_history);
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

  async function handleSaveProject() {
    setFormError(null);
    if (!clientName.trim() || clientName.trim().length < 2) {
      setFormError("Informe o Nome do Cliente para salvar o projeto.");
      return;
    }
    if (!installationAddress.trim() || installationAddress.trim().length < 5) {
      setFormError("Informe o Endereço da Instalação para salvar o projeto.");
      return;
    }

    const parsedTariff = Number(tariffBrlKwh.replace(",", "."));
    if (!Number.isFinite(parsedTariff) || parsedTariff <= 0.1 || parsedTariff > 5) {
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
        module_doc_id: completeOverrides.moduleDocId ?? sizing?.selected_module_doc_id ?? null,
        inverter_doc_id: completeOverrides.inverterDocId ?? sizing?.selected_inverter_doc_id ?? null,
        module_count_override: completeOverrides.moduleCountOverride,
        inverter_quantity: completeOverrides.inverterQuantity,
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
      {/* Cabeçalho + Progresso do Wizard */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <Badge variant="amber">Passo 1 de 2</Badge>
            <span className="text-xs font-semibold text-[#64748B]">
              Wizard de Engenharia Fotovoltaica
            </span>
          </div>
          <h1 className="mt-1.5 font-display text-2xl sm:text-3xl font-extrabold text-[#0F172A]">
            Novo Projeto Solar
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Anexe a fatura de energia do cliente para leitura automática (OCR/IA) e gere o dimensionamento elétrico instantâneo.
          </p>
        </div>

        {/* Trilha enxuta das etapas */}
        <div className="flex items-center gap-2 rounded-xl border border-[#E2E8F0] bg-white px-3.5 py-2.5 text-xs">
          <span className="flex items-center gap-1.5 font-bold text-[#0F172A]">
            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#F59E0B] text-[11px] font-extrabold text-[#0F172A]">
              1
            </span>
            Fatura & Dimensionamento
          </span>
          <span className="text-[#CBD5E1]">→</span>
          <span className="flex items-center gap-1.5 font-medium text-[#94A3B8]">
            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#F1F5F9] text-[11px] font-bold text-[#94A3B8]">
              2
            </span>
            Proposta, ART, CAD &amp; Homologação
          </span>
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

      {/* Grid 2 Colunas: Formulário + Dimensionamento Rápido ao vivo */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 items-start">
        <div className="lg:col-span-7 space-y-6">
          {/* Card 1: Upload Fatura e Anexos */}
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F172A] text-[#F59E0B]">
                  <FileText className="h-4 w-4" />
                </div>
                <div>
                  <CardTitle>1. Fatura de Energia & Documentos</CardTitle>
                  <CardDescription>
                    Arraste a conta de luz do cliente (PDF, JPG ou PNG) para extração automática.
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

          {/* Card 2: Dados do Cliente e Unidade Consumidora */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F172A] text-[#F59E0B]">
                    <MapPin className="h-4 w-4" />
                  </div>
                  <div>
                    <CardTitle>2. Dados do Cliente & Unidade Consumidora</CardTitle>
                    <CardDescription>
                      Confirme os dados extraídos da fatura ou preencha manualmente para dimensionar o sistema.
                    </CardDescription>
                  </div>
                </div>
                {extractionResult && (
                  <Badge variant="emerald" className="hidden sm:inline-flex">
                    <CheckCircle2 className="h-3 w-3" />
                    Preenchido da fatura
                  </Badge>
                )}
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="client-name">Nome do Cliente / Titular da UC *</Label>
                  <Input
                    id="client-name"
                    required
                    placeholder="Ex: Carlos Eduardo Mendes Ferreira"
                    value={clientName}
                    onChange={(e) => setClientName(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="client-document">CPF ou CNPJ</Label>
                  <Input
                    id="client-document"
                    placeholder="000.000.000-00 ou 00.000.000/0000-00"
                    className="font-mono"
                    value={clientDocument}
                    onChange={(e) => setClientDocument(maskCpfOrCnpj(e.target.value))}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="utility-company">Concessionária de Energia (Brasil) *</Label>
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
                      Norma <span className="font-mono font-semibold text-[#11182B]">{selectedUtilityMeta.norm_code}</span> ·{" "}
                      {selectedUtilityMeta.states.join("/")} · {selectedUtilityMeta.mandatory_deliverables_count} entregas obrigatórias
                    </p>
                  )}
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

                <div className="space-y-1.5">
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
                  <Label htmlFor="installation-address">Endereço da Instalação *</Label>
                  <Input
                    id="installation-address"
                    required
                    placeholder="Rua Barão de Jaguara, 845 - Cambuí, Campinas - SP, CEP 13015-001"
                    value={installationAddress}
                    onChange={(e) => setInstallationAddress(e.target.value)}
                  />
                </div>

                {/* Tipo de ligação em botões segmentados */}
                <div className="space-y-1.5 sm:col-span-2 md:col-span-1">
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

                <div className="space-y-1.5 sm:col-span-2 md:col-span-1">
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
            </CardContent>
          </Card>

          {/* Card 3: Histórico de Consumo (12 meses) */}
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F172A] text-[#F59E0B]">
                  <Zap className="h-4 w-4" />
                </div>
                <div>
                  <CardTitle>3. Histórico de Consumo (12 Meses)</CardTitle>
                  <CardDescription>
                    Ajuste qualquer mês diretamente para atualizar o dimensionamento em tempo real.
                  </CardDescription>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <ConsumptionHistoryGrid
                history={consumptionHistory}
                onChange={setConsumptionHistory}
              />

              <div className="space-y-1.5 pt-2">
                <Label htmlFor="project-notes">Observações Técnicas de Campo (Opcional)</Label>
                <Textarea
                  id="project-notes"
                  placeholder="Ex: Telhado colonial face Norte, distância quadro-inversor 12m, previsão de ampliação futura..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Coluna Direita Sticky: Dimensionamento Rápido & Completo */}
        <div className="lg:col-span-5">
          <QuickSizingPanel
            sizing={sizing}
            loading={sizingLoading}
            saving={saving}
            modulePowerWp={modulePowerWp}
            onModulePowerChange={setModulePowerWp}
            completeOverrides={completeOverrides}
            onCompleteOverridesChange={setCompleteOverrides}
            onSaveProject={handleSaveProject}
            canSave={canSave}
          />
        </div>
      </div>
    </div>
  );
}
