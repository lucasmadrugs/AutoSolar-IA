"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  BadgeCheck,
  Check,
  CheckCircle2,
  ClipboardCopy,
  Code2,
  Download,
  FileSignature,
  Loader2,
  MapPin,
  PenTool,
  Save,
  ShieldCheck,
  UserCheck,
  Zap,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import {
  downloadProjectArtPdf,
  getProjectArtDraft,
  previewProjectArtDraft,
  resolveAssetUrl,
  saveProjectArtConfig,
} from "@/lib/api";
import { formatCurrencyBRL, formatNumberBR } from "@/lib/formatters";
import type {
  ArtConfigInput,
  ArtDocumentType,
  ArtDraft,
  ArtServicePresetKey,
  ArtSignatureMode,
  ArtVoltageOption,
  Project,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface ArtGeneratorTabProps {
  project: Project;
  guidedMode?: boolean;
  onDataChanged?: () => void;
}

export function ArtGeneratorTab({ project, guidedMode = false, onDataChanged }: ArtGeneratorTabProps) {
  const [draft, setDraft] = useState<ArtDraft | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  // Estado dos campos editáveis da ART/TRT
  const [docType, setDocType] = useState<ArtDocumentType>("ART");
  const [councilName, setCouncilName] = useState<string>("CREA-SP");
  const [protocolNumber, setProtocolNumber] = useState<string>("");
  const [servicePreset, setServicePreset] = useState<ArtServicePresetKey>("projeto_execucao");
  const [voltageLevel, setVoltageLevel] = useState<ArtVoltageOption>("127V/220V");
  const [contractValue, setContractValue] = useState<string>("");
  const [startDate, setStartDate] = useState<string>("");
  const [expectedEndDate, setExpectedEndDate] = useState<string>("");
  const [latitude, setLatitude] = useState<string>("");
  const [longitude, setLongitude] = useState<string>("");
  const [signatureMode, setSignatureMode] = useState<ArtSignatureMode>("digitalized");
  const [observations, setObservations] = useState<string>("");
  const [obsEditedManually, setObsEditedManually] = useState(false);

  // Estado do recurso "Copiar Dados Estruturados"
  const [copyFormat, setCopyFormat] = useState<"text" | "json">("text");
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [showStructuredPreview, setShowStructuredPreview] = useState(false);
  const [activeSection, setActiveSection] = useState<"form" | "signature">("form");

  const initializedRef = useRef(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    let mounted = true;
    getProjectArtDraft(project.id)
      .then((data) => {
        if (!mounted) return;
        setDraft(data);
        setDocType(data.document_type);
        setCouncilName(data.council_name);
        setProtocolNumber(data.protocol_number);
        setServicePreset(data.quantification.service_preset);
        setVoltageLevel(data.quantification.voltage_level);
        setContractValue(String(data.contract_value_brl));
        setStartDate(data.start_date);
        setExpectedEndDate(data.expected_end_date);
        setLatitude(data.client_site.latitude);
        setLongitude(data.client_site.longitude);
        setSignatureMode(data.signature_mode);
        setObservations(data.technical_observations);
        initializedRef.current = true;
      })
      .catch((err) => {
        if (mounted) {
          setFeedback({
            type: "error",
            text: err instanceof Error ? err.message : "Erro ao carregar dados da ART/TRT.",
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

  function buildPayload(includeCustomObs = true): ArtConfigInput {
    const parsedVal = Number(contractValue.replace(",", "."));
    return {
      document_type: docType,
      council_name: councilName.trim() || undefined,
      protocol_number: protocolNumber.trim(),
      service_preset: servicePreset,
      voltage_level: voltageLevel,
      contract_value_brl: Number.isFinite(parsedVal) && parsedVal >= 0 ? parsedVal : undefined,
      start_date: startDate || undefined,
      expected_end_date: expectedEndDate || undefined,
      latitude: latitude.trim() || (draft?.status_assinatura ? "" : undefined),
      longitude: longitude.trim() || (draft?.status_assinatura ? "" : undefined),
      signature_mode: signatureMode,
      technical_observations: includeCustomObs && obsEditedManually ? observations : undefined,
    };
  }

  // Atualiza rascunho estruturado ao vivo quando campos-chave mudam
  useEffect(() => {
    if (!initializedRef.current) return;
    if (debounceRef.current) clearTimeout(debounceRef.current);

    debounceRef.current = setTimeout(() => {
      setSyncing(true);
      previewProjectArtDraft(project.id, buildPayload(true))
        .then((next) => {
          setDraft(next);
          if (!obsEditedManually) {
            setObservations(next.technical_observations);
          }
        })
        .catch(() => {
          // mantém o rascunho atual
        })
        .finally(() => setSyncing(false));
    }, 200);

    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    docType,
    councilName,
    protocolNumber,
    servicePreset,
    voltageLevel,
    contractValue,
    startDate,
    expectedEndDate,
    latitude,
    longitude,
    signatureMode,
    observations,
  ]);

  function handleSelectPreset(presetKey: ArtServicePresetKey) {
    setServicePreset(presetKey);
    // Ao trocar o preset com 1 clique, regenera automaticamente as observações normativas
    setObsEditedManually(false);
  }

  async function handleSaveConfig() {
    setSaving(true);
    setFeedback(null);
    try {
      const saved = await saveProjectArtConfig(project.id, buildPayload(true));
      setDraft(saved);
      onDataChanged?.();
      setFeedback({
        type: "success",
        text: `Configuração de ${saved.document_type} (${saved.council_name}) salva no projeto com sucesso!`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar rascunho da ART.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleDownloadPdf() {
    setDownloading(true);
    setFeedback(null);
    try {
      const payload = buildPayload(true);
      const saved = await saveProjectArtConfig(project.id, payload);
      setDraft(saved);
      onDataChanged?.();
      const res = await downloadProjectArtPdf(project.id, project.code, payload);
      setFeedback({
        type: "success",
        text: `Espelho ${saved.document_type} gerado e baixado (${res.filename} · ${(res.size / 1024).toFixed(0)} KB).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao gerar o PDF da ART.",
      });
    } finally {
      setDownloading(false);
    }
  }

  async function copyToClipboard(content: string, key: string, label: string) {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedKey(key);
      setFeedback({
        type: "success",
        text: `${label} copiado para a área de transferência! Pronto para colar no portal ${draft?.council_name || "CREA/CFT"}.`,
      });
      setTimeout(() => setCopiedKey(null), 2600);
    } catch {
      // Fallback para ambientes sem API clipboard ativa
      const ta = document.createElement("textarea");
      ta.value = content;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      setCopiedKey(key);
      setFeedback({
        type: "success",
        text: `${label} copiado para a área de transferência!`,
      });
      setTimeout(() => setCopiedKey(null), 2600);
    }
  }

  if (loading || !draft) {
    return (
      <div className="flex items-center justify-center py-16 text-sm text-[#64748B] gap-2">
        <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
        Preparando rascunho automático de ART/TRT com dados do Perfil Técnico e do Projeto...
      </div>
    );
  }

  const resolvedSignature = resolveAssetUrl(draft.responsible.signature_url);
  const structuredPayloadText =
    copyFormat === "json"
      ? JSON.stringify(draft.structured_json, null, 2)
      : draft.structured_text;

  return (
    <div className="space-y-5">
      {/* Alerta se Perfil Técnico estiver incompleto (suprimido no modo guiado — pendências só aparecem na Revisão final) */}
      {!guidedMode && !draft.responsible.profile_complete && (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3.5">
          <div className="flex items-start gap-2.5 text-xs sm:text-sm text-[#92400E]">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#D97706]" />
            <div>
              <p className="font-bold text-[#11182B]">
                Perfil Técnico incompleto — dados do Responsável Técnico pendentes
              </p>
              <p className="text-xs text-[#64748B]">
                Preencha CREA/CFT, RNP, empresa e assinatura PNG transparente em Meu Perfil Técnico para autopreenchimento completo da ART.
              </p>
            </div>
          </div>
          <Button asChild variant="navy" size="sm" className="shrink-0">
            <Link href="/perfil">Completar Perfil Técnico</Link>
          </Button>
        </div>
      )}

      {feedback && (
        <div
          id="art-feedback-banner"
          className={cn(
            "flex items-center gap-2.5 rounded-xl border px-4 py-3 text-xs sm:text-sm font-medium",
            feedback.type === "success"
              ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]"
              : "border-red-200 bg-red-50 text-red-700",
          )}
        >
          {feedback.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[#10B981]" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* 1. Cabeçalho Executivo + Quantificação Técnica */}
      <Card className="border-[#E2E8F0] shadow-xs">
        <CardContent className="p-4 sm:p-5 space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3 min-w-0">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#11182B] text-[#F5A114]">
                <FileSignature className="h-5 w-5" />
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-display text-base sm:text-lg font-extrabold text-[#11182B]">
                    Espelho {draft.document_type} Automático
                  </h2>
                  <Badge variant="navy" className="font-mono text-[10px]">
                    {draft.council_name}
                  </Badge>
                  {syncing && (
                    <Badge variant="amber" className="text-[10px]">
                      <Loader2 className="h-3 w-3 animate-spin" />
                      Atualizando...
                    </Badge>
                  )}
                </div>
                <p className="text-xs text-[#64748B]">
                  Autopreenchido com Perfil Técnico e Projeto — pronto para cópia rápida no portal {draft.council_name} e PDF.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button
                id="btn-copy-art-structured"
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  copyToClipboard(
                    structuredPayloadText,
                    "structured",
                    copyFormat === "json"
                      ? "JSON estruturado da ART"
                      : `Dados estruturados (${draft.council_name})`,
                  )
                }
              >
                {copiedKey === "structured" ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-[#10B981]" />
                    Copiado!
                  </>
                ) : (
                  <>
                    <ClipboardCopy className="h-3.5 w-3.5 text-[#F5A114]" />
                    Copiar p/ Portal
                  </>
                )}
              </Button>

              <Button
                id="btn-save-art-config"
                type="button"
                variant="outline"
                size="sm"
                disabled={saving || downloading}
                onClick={handleSaveConfig}
              >
                {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                Salvar
              </Button>

              <Button
                id="btn-download-art-pdf"
                type="button"
                size="sm"
                disabled={downloading}
                onClick={handleDownloadPdf}
                className="font-bold"
              >
                {downloading ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Gerando PDF...
                  </>
                ) : (
                  <>
                    <Download className="h-3.5 w-3.5" />
                    Baixar {draft.document_type} PDF
                  </>
                )}
              </Button>
            </div>
          </div>

          {/* 4 KPIs de Quantificação Técnica */}
          <div className="grid grid-cols-2 gap-3 2xl:grid-cols-4">
            <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB]/60 p-3.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#92400E]">
                Potência CC
              </span>
              <p
                id="art-quant-kwp"
                className="mt-1 font-mono text-lg font-extrabold text-[#11182B]"
              >
                {formatNumberBR(draft.quantification.system_power_kwp, 2)} kWp
              </p>
              <p className="text-[11px] text-[#78350F]">
                {draft.quantification.module_count} mód. × {draft.quantification.module_power_wp} Wp
              </p>
            </div>

            <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB]/60 p-3.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#92400E]">
                Potência Inversor (CA)
              </span>
              <p
                id="art-quant-kw"
                className="mt-1 font-mono text-lg font-extrabold text-[#11182B]"
              >
                {formatNumberBR(draft.quantification.inverter_power_kw, 2)} kW
              </p>
              <p className="text-[11px] text-[#78350F] truncate">
                {draft.quantification.inverter_model}
              </p>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                Tensão &amp; Padrão
              </span>
              <p
                id="art-quant-voltage"
                className="mt-1 font-mono text-sm sm:text-base font-extrabold text-[#11182B]"
              >
                {voltageLevel} · {draft.quantification.connection_type}
              </p>
              <p className="text-[11px] text-[#64748B] truncate">
                {draft.client_site.utility_company} · {draft.quantification.breaker_specification.split("—")[0].trim()}
              </p>
            </div>

            <div className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5]/60 p-3.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#047857]">
                Valor do Contrato
              </span>
              <p
                id="art-quant-contract"
                className="mt-1 font-mono text-lg font-extrabold text-[#047857]"
              >
                {formatCurrencyBRL(draft.contract_value_brl)}
              </p>
              <p className="text-[11px] text-[#065F46]">Sincronizado c/ Proposta</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 2. Navegação em 2 Etapas Claras */}
      <div className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-[#E2E8F0] bg-[#F1F5F9] p-1">
        <button
          id="subtab-art-form"
          type="button"
          onClick={() => setActiveSection("form")}
          className={cn(
            "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3.5 py-2 text-xs font-bold transition-all cursor-pointer",
            activeSection === "form"
              ? "bg-[#11182B] text-white shadow-xs"
              : "text-[#475569] hover:text-[#11182B]",
          )}
        >
          <FileSignature className={cn("h-3.5 w-3.5", activeSection === "form" && "text-[#F5A114]")} />
          1. Escopo &amp; Dados Oficiais
        </button>
        <button
          id="subtab-art-signature"
          type="button"
          onClick={() => setActiveSection("signature")}
          className={cn(
            "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3.5 py-2 text-xs font-bold transition-all cursor-pointer",
            activeSection === "signature"
              ? "bg-[#11182B] text-white shadow-xs"
              : "text-[#475569] hover:text-[#11182B]",
          )}
        >
          <PenTool className={cn("h-3.5 w-3.5", activeSection === "signature" && "text-[#F5A114]")} />
          2. Assinatura, Conferência &amp; Portal
        </button>
      </div>

      {/* ==================== ETAPA 1: ESCOPO & DADOS OFICIAIS ==================== */}
      {activeSection === "form" && (
        <div className="space-y-5">
          {/* Seleção 1-Clique de Tipo de Serviço */}
          <Card className="border-[#E2E8F0] shadow-xs">
            <CardHeader className="pb-3 border-b border-[#F1F5F9]">
              <CardTitle className="text-base">Escopo Técnico Pré-Moldado (1 Clique)</CardTitle>
              <CardDescription className="text-xs">
                Preenche automaticamente as atividades e observações normativas para o conselho.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-4 sm:p-5">
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {draft.available_presets.map((preset) => {
                  const selected = servicePreset === preset.key;
                  return (
                    <button
                      key={preset.key}
                      id={`btn-art-preset-${preset.key}`}
                      type="button"
                      onClick={() => handleSelectPreset(preset.key)}
                      className={cn(
                        "rounded-xl border p-3.5 text-left transition-all cursor-pointer",
                        selected
                          ? "border-[#11182B] bg-[#11182B] text-white shadow-xs"
                          : "border-[#E2E8F0] bg-[#F8FAFC] text-[#11182B] hover:border-[#F5A114] hover:bg-white",
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-extrabold uppercase tracking-wide">
                          {preset.short_label}
                        </span>
                        {selected && (
                          <span className="rounded bg-[#F5A114] px-1.5 py-0.5 text-[10px] font-extrabold text-[#11182B]">
                            ATIVO
                          </span>
                        )}
                      </div>
                      <p
                        className={cn(
                          "mt-1 text-xs leading-snug",
                          selected ? "text-slate-300" : "text-[#64748B]",
                        )}
                      >
                        {preset.full_title}
                      </p>
                    </button>
                  );
                })}
              </div>
            </CardContent>
          </Card>

          {/* Dados Oficiais organizados em 2 blocos limpos */}
          <Card className="border-[#E2E8F0] shadow-xs">
            <CardHeader className="pb-3 border-b border-[#F1F5F9]">
              <CardTitle className="text-base">Dados Oficiais da {draft.document_type}</CardTitle>
              <CardDescription className="text-xs">
                Campos sincronizados com o espelho PDF e com a exportação para o portal {draft.council_name}.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-5 space-y-5">
              {/* Grupo A: Conselho & Contrato */}
              <div className="space-y-3">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                  Conselho &amp; Contrato
                </p>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="art-doc-type">Documento / Conselho</Label>
                    <Select
                      id="art-doc-type"
                      value={docType}
                      onChange={(e) => {
                        const next = e.target.value as ArtDocumentType;
                        setDocType(next);
                        if (next === "TRT" && councilName.startsWith("CREA")) {
                          setCouncilName("CFT / CRT");
                        } else if (next === "ART" && councilName.startsWith("CFT")) {
                          setCouncilName(`CREA-${draft.client_site.detected_state}`);
                        }
                      }}
                    >
                      <option value="ART">ART — CREA (Engenharia)</option>
                      <option value="TRT">TRT — CFT (Técnico Industrial)</option>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="art-council-name">Conselho Regional</Label>
                    <Input
                      id="art-council-name"
                      placeholder="Ex: CREA-SP"
                      className="font-mono"
                      value={councilName}
                      onChange={(e) => setCouncilName(e.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="art-protocol-number">Nº Protocolo / Rascunho CREA/CFT</Label>
                    <Input
                      id="art-protocol-number"
                      placeholder="Ex: 28027230261234567"
                      className="font-mono"
                      value={protocolNumber}
                      onChange={(e) => setProtocolNumber(e.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="art-contract-value">Valor do Contrato (R$)</Label>
                    <Input
                      id="art-contract-value"
                      type="number"
                      step="100"
                      min="0"
                      className="font-mono font-semibold"
                      value={contractValue}
                      onChange={(e) => setContractValue(e.target.value)}
                    />
                  </div>
                </div>
              </div>

              <Separator />

              {/* Grupo B: Obra, Tensão & Cronograma */}
              <div className="space-y-3">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                  Obra, Tensão &amp; Cronograma
                </p>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="art-voltage-level">Tensão de Atendimento</Label>
                    <Select
                      id="art-voltage-level"
                      value={voltageLevel}
                      onChange={(e) => {
                        setVoltageLevel(e.target.value as ArtVoltageOption);
                        setObsEditedManually(false);
                      }}
                    >
                      <option value="127V/220V">127V / 220V (Baixa Tensão)</option>
                      <option value="220V/380V">220V / 380V (Baixa Tensão)</option>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label>Coordenadas (Lat / Long)</Label>
                    <div className="grid grid-cols-2 gap-2">
                      <Input
                        id="art-latitude"
                        placeholder="Latitude"
                        className="font-mono text-xs px-2.5"
                        value={latitude}
                        onChange={(e) => setLatitude(e.target.value)}
                      />
                      <Input
                        id="art-longitude"
                        placeholder="Longitude"
                        className="font-mono text-xs px-2.5"
                        value={longitude}
                        onChange={(e) => setLongitude(e.target.value)}
                      />
                    </div>
                    <p className="text-[10px] text-[#64748B]">
                      {draft.client_site.coordinates_source === "manual"
                        ? "Coordenadas personalizadas"
                        : draft.status_assinatura ? "Informe as coordenadas WGS 84 levantadas na instalação." : `Ref. automática: ${draft.client_site.detected_location}`}
                    </p>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="art-start-date">Data de Início</Label>
                    <Input
                      id="art-start-date"
                      type="date"
                      className="font-mono"
                      value={startDate}
                      onChange={(e) => setStartDate(e.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="art-end-date">Previsão de Término</Label>
                    <Input
                      id="art-end-date"
                      type="date"
                      className="font-mono"
                      value={expectedEndDate}
                      onChange={(e) => setExpectedEndDate(e.target.value)}
                    />
                  </div>
                </div>
              </div>

              <Separator />

              {/* Observações Normativas */}
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Label htmlFor="art-observations">
                    Observações / Descrição Complementar das Atividades Técnicas
                  </Label>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-7 text-xs"
                    onClick={() => copyToClipboard(observations, "obs", "Texto de observações da ART")}
                  >
                    {copiedKey === "obs" ? (
                      <>
                        <Check className="h-3.5 w-3.5 text-[#10B981]" />
                        Observações copiadas
                      </>
                    ) : (
                      <>
                        <ClipboardCopy className="h-3.5 w-3.5" />
                        Copiar somente observações
                      </>
                    )}
                  </Button>
                </div>
                <Textarea
                  id="art-observations"
                  className="min-h-[100px] text-xs leading-relaxed"
                  value={observations}
                  onChange={(e) => {
                    setObsEditedManually(true);
                    setObservations(e.target.value);
                  }}
                />
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* ==================== ETAPA 2: ASSINATURA, CONFERÊNCIA & PORTAL ==================== */}
      {activeSection === "signature" && (
        <div className="space-y-5">
          {/* Modo de Assinatura */}
          <Card className="border-[#E2E8F0] shadow-xs">
            <CardHeader className="pb-3 border-b border-[#F1F5F9]">
              <CardTitle className="flex items-center gap-2 text-base">
                <PenTool className="h-4 w-4 text-[#F5A114]" />
                Modo de Assinatura no Espelho PDF
              </CardTitle>
              <CardDescription className="text-xs">
                {draft.status_assinatura ?? "Use a assinatura PNG do perfil ou reserve espaço para assinatura eletrônica."}
              </CardDescription>
            </CardHeader>
            <CardContent className="p-5 space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {!draft.status_assinatura && <button
                  id="btn-sig-mode-digitalized"
                  type="button"
                  onClick={() => setSignatureMode("digitalized")}
                  className={cn(
                    "rounded-xl border p-4 text-left transition-all cursor-pointer flex flex-col justify-between gap-3",
                    signatureMode === "digitalized"
                      ? "border-[#10B981] bg-[#ECFDF5]/65 ring-2 ring-[#10B981]/20"
                      : "border-[#E2E8F0] bg-white hover:border-[#CBD5E1]",
                  )}
                >
                  <div className="space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-extrabold uppercase tracking-wide text-[#11182B]">
                        A · Assinatura Digitalizada
                      </span>
                      {signatureMode === "digitalized" && <Badge variant="emerald">Ativo</Badge>}
                    </div>
                    <p className="text-xs text-[#475569]">
                      Insere automaticamente o PNG transparente salvo em Meu Perfil Técnico acima do carimbo do RT.
                    </p>
                  </div>

                  <div className="rounded-lg border border-[#E2E8F0] bg-white p-2.5 h-16 flex items-center justify-center transparency-checkerboard">
                    {resolvedSignature ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={resolvedSignature}
                        alt="Assinatura digitalizada do RT"
                        className="max-h-12 max-w-full object-contain"
                      />
                    ) : (
                      <span className="text-[11px] italic text-[#94A3B8]">
                        Nenhuma assinatura PNG cadastrada
                      </span>
                    )}
                  </div>
                </button>}

                <button
                  id="btn-sig-mode-icp"
                  type="button"
                  onClick={() => setSignatureMode("icp_brasil")}
                  className={cn(
                    "rounded-xl border p-4 text-left transition-all cursor-pointer flex flex-col justify-between gap-3",
                    signatureMode === "icp_brasil"
                      ? "border-[#11182B] bg-[#F8FAFC] ring-2 ring-[#11182B]/15"
                      : "border-[#E2E8F0] bg-white hover:border-[#CBD5E1]",
                  )}
                >
                  <div className="space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-extrabold uppercase tracking-wide text-[#11182B]">
                        {draft.status_assinatura ? "ICP-Brasil" : "B · Gov.br / ICP-Brasil"}
                      </span>
                      {signatureMode === "icp_brasil" && <Badge variant="navy">Ativo</Badge>}
                    </div>
                    <p className="text-xs text-[#475569]">
                      Reserva espaço no PDF para o responsável técnico assinar com seu certificado.
                    </p>
                  </div>

                  <div className="rounded-lg border border-dashed border-blue-400 bg-blue-50/50 p-2.5 h-16 flex flex-col items-center justify-center text-center">
                    <ShieldCheck className="h-4 w-4 text-blue-700" />
                    <span className="mt-1 text-[10px] font-bold text-blue-800">
                      {draft.status_assinatura ? "Área reservada ICP-Brasil" : "Área reservada ICP-Brasil / Gov.br"}
                    </span>
                  </div>
                </button>
              </div>

              {/* Exportação Estruturada */}
              <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Code2 className="h-4 w-4 text-[#11182B]" />
                    <span className="text-xs font-bold uppercase tracking-wide text-[#11182B]">
                      Exportação Estruturada ({draft.council_name})
                    </span>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      id="btn-art-format-text"
                      type="button"
                      onClick={() => setCopyFormat("text")}
                      className={cn(
                        "rounded-md px-2.5 py-1 text-xs font-semibold transition-colors cursor-pointer",
                        copyFormat === "text"
                          ? "bg-[#11182B] text-white"
                          : "bg-white border border-[#E2E8F0] text-[#475569]",
                      )}
                    >
                      Texto Limpo
                    </button>
                    <button
                      id="btn-art-format-json"
                      type="button"
                      onClick={() => setCopyFormat("json")}
                      className={cn(
                        "rounded-md px-2.5 py-1 text-xs font-semibold transition-colors cursor-pointer",
                        copyFormat === "json"
                          ? "bg-[#11182B] text-white"
                          : "bg-white border border-[#E2E8F0] text-[#475569]",
                      )}
                    >
                      JSON
                    </button>
                    <Button
                      id="btn-toggle-structured-preview"
                      type="button"
                      variant="outline"
                      size="sm"
                      className="h-7 text-xs bg-white"
                      onClick={() => setShowStructuredPreview((v) => !v)}
                    >
                      {showStructuredPreview ? "Ocultar" : "Visualizar"}
                    </Button>
                  </div>
                </div>

                {showStructuredPreview && (
                  <pre
                    id="art-structured-preview"
                    className="max-h-72 overflow-auto rounded-lg border border-[#CBD5E1] bg-[#11182B] p-3.5 font-mono text-[11px] leading-relaxed text-slate-100 whitespace-pre-wrap"
                  >
                    {structuredPayloadText}
                  </pre>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Conferência dos Dados Puxados Automaticamente */}
          <Card className="border-[#E2E8F0] shadow-xs">
            <CardHeader className="pb-3 border-b border-[#F1F5F9]">
              <CardTitle className="flex items-center gap-2 text-base">
                <BadgeCheck className="h-4 w-4 text-[#10B981]" />
                Conferência dos Dados Autopreenchidos
              </CardTitle>
              <CardDescription className="text-xs">
                Sincronizados automaticamente com seu Perfil Técnico e com o Projeto.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-5 space-y-4 text-xs">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5">
                  <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                    <UserCheck className="h-3.5 w-3.5 text-[#F5A114]" />
                    Responsável Técnico &amp; Contratada
                  </div>
                  <p className="font-bold text-sm text-[#11182B]">
                    {draft.responsible.engineer_name || "Não preenchido"}
                  </p>
                  <p className="text-[#475569]">
                    {draft.responsible.professional_title} ·{" "}
                    <span className="font-mono font-semibold text-[#11182B]">
                      {draft.responsible.registration_number || "CREA/CFT pendente"}
                    </span>
                  </p>
                  {draft.responsible.rnp && (
                    <p className="font-mono text-[#64748B]">RNP: {draft.responsible.rnp}</p>
                  )}
                  <Separator className="my-1.5" />
                  <p className="font-semibold text-[#11182B]">
                    {draft.responsible.company_name || "Empresa não cadastrada"}
                  </p>
                  <p className="font-mono text-[#64748B]">
                    CNPJ: {draft.responsible.company_cnpj || "N/A"}
                  </p>
                </div>

                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5">
                  <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                    <MapPin className="h-3.5 w-3.5 text-[#F5A114]" />
                    Contratante &amp; Local da Obra
                  </div>
                  <p className="font-bold text-sm text-[#11182B]">{draft.client_site.client_name}</p>
                  <p className="font-mono text-[#475569]">
                    CPF/CNPJ: {draft.client_site.client_document || "Não informado"}
                  </p>
                  <p className="text-[#475569] leading-snug">
                    {draft.client_site.installation_address}
                  </p>
                  <p className="font-mono text-[11px] text-[#64748B]">
                    {latitude && longitude ? `WGS-84 · ${latitude}, ${longitude}` : "Coordenadas pendentes"}
                  </p>
                </div>
              </div>

              <div className="rounded-xl border border-[#E2E8F0] bg-white p-3.5 space-y-1.5">
                <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                  <Zap className="h-3.5 w-3.5 text-[#F5A114]" />
                  Atividades Inclusas na {draft.document_type}
                </div>
                <ul className="space-y-1 pl-4 list-disc text-[#334155]">
                  {draft.quantification.activities.map((act, idx) => (
                    <li key={idx}>{act}</li>
                  ))}
                </ul>
                <p className="pt-1 font-mono text-[10px] text-[#64748B]">
                  {draft.quantification.tos_reference}
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
