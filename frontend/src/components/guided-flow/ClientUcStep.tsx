"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  Camera,
  CheckCircle2,
  ExternalLink,
  Loader2,
  Save,
  Upload,
  User,
  Zap,
} from "lucide-react";

import { SirgasCoordinatePicker } from "./SirgasCoordinatePicker";
import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  getDocumentSignedDownloadUrl,
  getProjectHomologation,
  resolveAssetUrl,
  saveProjectHomologationConfig,
  updateProject,
  updateProjectGuidedFlow,
  uploadHomologationPhoto,
} from "@/lib/api";
import { formatFileSize } from "@/lib/formatters";
import type {
  ConnectionType,
  GuidedFlowResponse,
  HomologationConfigInput,
  HomologationDossier,
  Project,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface ClientUcStepProps {
  project: Project;
  flow: GuidedFlowResponse;
  focusField?: string | null;
  compactEntryOnly?: boolean;
  onUtilityChanged: (nextUtility: string) => Promise<void>;
  onSaved: (updatedProject: Project, updatedFlow: GuidedFlowResponse) => void;
}

function validateCpfCnpjInline(raw: string): string | null {
  const digits = raw.replace(/\D/g, "");
  if (!digits) return null; // Falta não gera warning inline; só erro de formato
  if (digits.length !== 11 && digits.length !== 14) {
    return "CPF deve ter 11 dígitos ou CNPJ deve ter 14 dígitos.";
  }
  if (/^(\d)\1+$/.test(digits)) {
    return "CPF/CNPJ com todos os dígitos repetidos é inválido.";
  }
  if (digits.length === 11) {
    let sum = 0;
    for (let i = 0; i < 9; i++) sum += Number(digits[i]) * (10 - i);
    let d1 = (sum * 10) % 11;
    if (d1 === 10) d1 = 0;
    if (d1 !== Number(digits[9])) return "Dígito verificador de CPF inválido.";
    sum = 0;
    for (let i = 0; i < 10; i++) sum += Number(digits[i]) * (11 - i);
    let d2 = (sum * 10) % 11;
    if (d2 === 10) d2 = 0;
    if (d2 !== Number(digits[10])) return "Dígito verificador de CPF inválido.";
  } else {
    const w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
    const w2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
    let sum = 0;
    for (let i = 0; i < 12; i++) sum += Number(digits[i]) * w1[i];
    const d1 = sum % 11 < 2 ? 0 : 11 - (sum % 11);
    if (d1 !== Number(digits[12])) return "Dígito verificador de CNPJ inválido.";
    sum = 0;
    for (let i = 0; i < 13; i++) sum += Number(digits[i]) * w2[i];
    const d2 = sum % 11 < 2 ? 0 : 11 - (sum % 11);
    if (d2 !== Number(digits[13])) return "Dígito verificador de CNPJ inválido.";
  }
  return null;
}

export function ClientUcStep({
  project,
  flow,
  focusField,
  compactEntryOnly = false,
  onUtilityChanged,
  onSaved,
}: ClientUcStepProps) {
  const [dossier, setDossier] = useState<HomologationDossier | null>(null);
  const [loadingDossier, setLoadingDossier] = useState(true);

  const [clientName, setClientName] = useState(project.client_name);
  const [clientDocument, setClientDocument] = useState(project.client_document || "");
  const [clientPhone, setClientPhone] = useState(project.client_phone || "");
  const [clientEmail, setClientEmail] = useState(project.client_email || "");
  const [installationAddress, setInstallationAddress] = useState(project.installation_address || "");
  const [connectionType, setConnectionType] = useState<ConnectionType>(project.connection_type);

  const normalizeConsumerClass = (raw: string): string => {
    const map: Record<string, string> = {
      Residencial: "B1 — Residencial",
      Rural: "B2 — Rural",
      Comercial: "B3 — Comercial / Serviços",
      Industrial: "B3 — Industrial BT",
      "Poder Público": "B4 — Poder Público",
    };
    return map[raw] ?? raw;
  };

  const homInit = (project.homologation_config || {}) as Record<string, unknown>;
  const [ucNumber, setUcNumber] = useState<string>(String(homInit.uc_number || ""));
  const [consumerClass, setConsumerClass] = useState<string>(
    normalizeConsumerClass(String(homInit.consumer_class || "")),
  );
  const [subgroup, setSubgroup] = useState<string>(
    String(homInit.subgroup || "Grupo B — Baixa Tensão"),
  );
  const [gridVoltage, setGridVoltage] = useState<string>(String(homInit.grid_voltage || ""));
  const [inverterPhases, setInverterPhases] = useState<string>(
    String(homInit.inverter_phases || ""),
  );
  const [entranceBreakerA, setEntranceBreakerA] = useState<string>(
    homInit.entrance_breaker_a !== null && homInit.entrance_breaker_a !== undefined
      ? String(homInit.entrance_breaker_a)
      : "",
  );
  const [entranceEnvironment, setEntranceEnvironment] = useState<string>(
    String(homInit.entrance_environment || ""),
  );
  const [generationInstalled, setGenerationInstalled] = useState<string>(
    homInit.generation_installed === true
      ? "sim"
      : homInit.generation_installed === false
        ? "nao"
        : "",
  );
  const [entrancePhotoUrl, setEntrancePhotoUrl] = useState<string | null>(
    typeof homInit.entrance_photo_url === "string" ? homInit.entrance_photo_url : null,
  );
  const [breakerPhotoUrl, setBreakerPhotoUrl] = useState<string | null>(
    typeof homInit.breaker_photo_url === "string" ? homInit.breaker_photo_url : null,
  );

  const [latitude, setLatitude] = useState(flow.coordenadas_sirgas.latitude_str || "");
  const [longitude, setLongitude] = useState(flow.coordenadas_sirgas.longitude_str || "");
  const [coordConfirmed, setCoordConfirmed] = useState(flow.coordenadas_sirgas.confirmada);

  const [uploadingPhoto, setUploadingPhoto] = useState<"entrance_photo" | "breaker_photo" | null>(
    null,
  );
  const [saving, setSaving] = useState(false);
  const [changingUtility, setChangingUtility] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  useEffect(() => {
    let mounted = true;
    getProjectHomologation(project.id)
      .then((d) => {
        if (!mounted) return;
        setDossier(d);
        setUcNumber(d.uc_number || "");
        setConsumerClass(normalizeConsumerClass(d.consumer_class || ""));
        setSubgroup(d.subgroup || "Grupo B — Baixa Tensão");
        setGridVoltage(d.grid_voltage || "");
        setInverterPhases(d.inverter_phases || "");
        setEntranceBreakerA(
          d.declared_entrance_breaker_a !== null && d.declared_entrance_breaker_a !== undefined
            ? String(d.declared_entrance_breaker_a)
            : "",
        );
        setEntranceEnvironment(d.entrance_environment || "");
        setGenerationInstalled(
          d.generation_installed === true
            ? "sim"
            : d.generation_installed === false
              ? "nao"
              : "",
        );
        setEntrancePhotoUrl(d.entrance_photo_url);
        setBreakerPhotoUrl(d.breaker_photo_url);
      })
      .finally(() => {
        if (mounted) setLoadingDossier(false);
      });
    return () => {
      mounted = false;
    };
  }, [project.id, project.utility_company]);

  useEffect(() => {
    if (!focusField) return;
    const el = document.getElementById(`field-${focusField}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      el.focus();
    }
  }, [focusField]);

  const docFormatError = validateCpfCnpjInline(clientDocument);
  const breakerNum = entranceBreakerA.trim() ? Number(entranceBreakerA) : null;
  const breakerFormatError =
    entranceBreakerA.trim() && (!Number.isFinite(breakerNum) || (breakerNum ?? 0) <= 0 || (breakerNum ?? 0) > 1000)
      ? "Informe uma corrente nominal válida entre 1 A e 1000 A."
      : null;

  async function handlePhotoUpload(kind: "entrance_photo" | "breaker_photo", file: File | null) {
    if (!file) return;
    setUploadingPhoto(kind);
    setFeedback(null);
    try {
      const res = await uploadHomologationPhoto(project.id, kind, file);
      if (kind === "entrance_photo") setEntrancePhotoUrl(res.file_url);
      else setBreakerPhotoUrl(res.file_url);
      setFeedback({ type: "success", text: `Foto enviada: ${res.original_filename}.` });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao enviar foto.",
      });
    } finally {
      setUploadingPhoto(null);
    }
  }

  async function handleOpenAttachment(docId: string) {
    try {
      const signed = await getDocumentSignedDownloadUrl(docId);
      const url = resolveAssetUrl(signed.download_url) || signed.download_url;
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao abrir anexo.",
      });
    }
  }

  async function handleSave(advance: boolean) {
    if (docFormatError || breakerFormatError) {
      setFeedback({
        type: "error",
        text: "Corrija o formato inválido destacado antes de salvar.",
      });
      return;
    }
    setSaving(true);
    setFeedback(null);
    try {
      const updatedProject = await updateProject(project.id, {
        client_name: clientName.trim() || project.client_name,
        client_document: clientDocument.trim(),
        client_phone: clientPhone.trim(),
        client_email: clientEmail.trim(),
        installation_address: installationAddress.trim(),
        connection_type: connectionType,
      });

      const homPayload: HomologationConfigInput = {
        uc_number: ucNumber.trim(),
        consumer_class: consumerClass,
        subgroup,
        entrance_breaker_a: breakerNum ? Math.round(breakerNum) : null,
        grid_voltage: (gridVoltage || null) as HomologationConfigInput["grid_voltage"],
        inverter_phases: (inverterPhases || null) as HomologationConfigInput["inverter_phases"],
        entrance_environment: (entranceEnvironment || null) as HomologationConfigInput["entrance_environment"],
        generation_installed:
          generationInstalled === "sim" ? true : generationInstalled === "nao" ? false : null,
        dc_cable_distance_m: dossier?.calculations.dc_cable_distance_m ?? 12,
        ac_cable_distance_m: dossier?.calculations.ac_cable_distance_m ?? 15,
        min_ambient_temp_c: dossier?.calculations.min_ambient_temp_c ?? 5,
        remote_self_consumption: dossier?.remote_self_consumption ?? false,
        credit_allocations: dossier?.credit_allocations ?? [],
        entrance_photo_url: entrancePhotoUrl,
        breaker_photo_url: breakerPhotoUrl,
        module_doc_id: dossier?.linked_module_doc?.id ?? null,
        inverter_doc_id: dossier?.linked_inverter_doc?.id ?? null,
      };
      await saveProjectHomologationConfig(project.id, homPayload);

      const updatedFlow = await updateProjectGuidedFlow(project.id, {
        etapa_atual: "cliente_uc",
        avancar: advance,
        latitude: latitude.trim(),
        longitude: longitude.trim(),
        coordenada_confirmada: coordConfirmed,
      });

      onSaved(updatedProject, updatedFlow);
      if (!advance) {
        setFeedback({ type: "success", text: "Rascunho da etapa Cliente e UC salvo." });
      }
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Não foi possível salvar os dados desta etapa.",
      });
    } finally {
      setSaving(false);
    }
  }

  const availableGrids =
    dossier?.redes_disponiveis && dossier.redes_disponiveis.length > 0
      ? dossier.redes_disponiveis
      : ["127/220", "220/380", "120/240", "115/230", "127/254"];

  return (
    <div className="space-y-5">
      {feedback && (
        <div
          role={feedback.type === "error" ? "alert" : "status"}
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

      {/* Bloco 1: Fatura & Identificação do Titular (ocultado quando ClientSiteTab já exibe a fonte única) */}
      {!compactEntryOnly && (
      <Card className="border-[var(--border)] shadow-xs">
        <CardHeader className="border-b border-[var(--border)] pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <User className="h-4 w-4 text-[var(--amber-500)]" />
            1. Titular, Fatura e Endereço da UC
          </CardTitle>
          <CardDescription className="text-xs">
            Dados canônicos reutilizados automaticamente em todos os anexos, memorial, espelho para emissão e diagramas.
          </CardDescription>
        </CardHeader>
        <CardContent className="p-5 space-y-4">
          {project.attachments.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
              <span className="text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                Faturas e anexos:
              </span>
              {project.attachments.map((att) => (
                <button
                  key={att.id}
                  type="button"
                  onClick={() => handleOpenAttachment(att.id)}
                  className="inline-flex min-h-9 items-center gap-1.5 rounded-md border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] cursor-pointer"
                >
                  <ExternalLink className="h-3.5 w-3.5 text-[var(--amber-700)]" />
                  <span>{att.original_filename}</span>
                  <span className="font-mono text-[10px] text-[var(--ink-muted)]">
                    ({formatFileSize(att.file_size)})
                  </span>
                </button>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="sm:col-span-2 lg:col-span-1">
              <Label htmlFor="field-client_name" className="text-xs font-semibold">
                Nome do titular / Razão social
              </Label>
              <Input
                id="field-client_name"
                value={clientName}
                onChange={(e) => setClientName(e.target.value)}
                className="mt-1 min-h-11"
              />
            </div>

            <div>
              <Label htmlFor="field-client_document" className="text-xs font-semibold">
                CPF / CNPJ
              </Label>
              <Input
                id="field-client_document"
                value={clientDocument}
                placeholder="000.000.000-00"
                onChange={(e) => setClientDocument(e.target.value)}
                aria-invalid={Boolean(docFormatError)}
                className={cn(
                  "mt-1 min-h-11 font-mono",
                  docFormatError && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
                )}
              />
              {docFormatError && (
                <p role="alert" className="mt-1 text-[11px] font-semibold text-[var(--danger-text)]">
                  {docFormatError}
                </p>
              )}
            </div>

            <div>
              <Label htmlFor="field-uc_number" className="text-xs font-semibold">
                Número da UC (fatura)
              </Label>
              <Input
                id="field-uc_number"
                value={ucNumber}
                placeholder="Ex.: 1002345678"
                onChange={(e) => setUcNumber(e.target.value)}
                className="mt-1 min-h-11 font-mono"
              />
            </div>

            <div className="sm:col-span-2">
              <Label htmlFor="field-installation_address" className="text-xs font-semibold">
                Endereço completo da instalação
              </Label>
              <Input
                id="field-installation_address"
                value={installationAddress}
                onChange={(e) => setInstallationAddress(e.target.value)}
                className="mt-1 min-h-11"
              />
            </div>

            <div>
              <Label htmlFor="field-client_phone" className="text-xs font-semibold">
                Telefone do titular
              </Label>
              <Input
                id="field-client_phone"
                value={clientPhone}
                onChange={(e) => setClientPhone(e.target.value)}
                className="mt-1 min-h-11"
              />
            </div>

            <div>
              <Label htmlFor="field-client_email" className="text-xs font-semibold">
                E-mail do titular
              </Label>
              <Input
                id="field-client_email"
                type="email"
                value={clientEmail}
                onChange={(e) => setClientEmail(e.target.value)}
                className="mt-1 min-h-11"
              />
            </div>
          </div>

          <SirgasCoordinatePicker
            projectId={project.id}
            installationAddress={installationAddress}
            initialCoords={flow.coordenadas_sirgas}
            latitude={latitude}
            longitude={longitude}
            confirmada={coordConfirmed}
            onChange={(next) => {
              setLatitude(next.latitude);
              setLongitude(next.longitude);
              setCoordConfirmed(next.confirmada);
            }}
          />
        </CardContent>
      </Card>
      )}

      {/* Bloco 2: Distribuidora & Padrão de Entrada */}
      <Card className="border-[var(--border)] shadow-xs">
        <CardHeader className="border-b border-[var(--border)] pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Zap className="h-4 w-4 text-[var(--amber-500)]" />
            2. Distribuidora e Padrão de Entrada
          </CardTitle>
          <CardDescription className="text-xs">
            Informe os dados reais levantados no padrão de entrada — sem estimativas silenciosas.
          </CardDescription>
        </CardHeader>
        <CardContent className="p-5 space-y-4">
          {loadingDossier ? (
            <div className="flex items-center gap-2 py-4 text-xs text-[var(--ink-muted)]">
              <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-500)]" />
              Carregando configuração elétrica da UC...
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div className="sm:col-span-2 lg:col-span-1">
                  <Label htmlFor="field-utility_company" className="text-xs font-semibold">
                    Concessionária / Distribuidora
                  </Label>
                  <div className="mt-1">
                    <UtilitySearchCombobox
                      id="field-utility_company"
                      value={project.utility_company}
                      disabled={changingUtility}
                      onChange={async (nextKey) => {
                        setChangingUtility(true);
                        try {
                          await onUtilityChanged(nextKey);
                        } finally {
                          setChangingUtility(false);
                        }
                      }}
                    />
                  </div>
                </div>

                <div>
                  <Label htmlFor="field-connection_type" className="text-xs font-semibold">
                    Tipo de ligação
                  </Label>
                  <Select
                    id="field-connection_type"
                    value={connectionType}
                    onChange={(e) => setConnectionType(e.target.value as ConnectionType)}
                    className="mt-1 min-h-11"
                  >
                    <option value="Monofásico">Monofásico</option>
                    <option value="Bifásico">Bifásico</option>
                    <option value="Trifásico">Trifásico</option>
                  </Select>
                </div>

                <div>
                  <Label htmlFor="field-grid_voltage" className="text-xs font-semibold">
                    Tensão nominal da rede (V)
                  </Label>
                  <Select
                    id="field-grid_voltage"
                    value={gridVoltage}
                    onChange={(e) => setGridVoltage(e.target.value)}
                    className="mt-1 min-h-11"
                  >
                    <option value="">Selecione conforme fatura/padrão</option>
                    {availableGrids.map((g) => (
                      <option key={g} value={g}>
                        {g} V
                      </option>
                    ))}
                  </Select>
                </div>

                <div>
                  <Label htmlFor="field-entrance_breaker_a" className="text-xs font-semibold">
                    Corrente do disjuntor geral (A)
                  </Label>
                  <Input
                    id="field-entrance_breaker_a"
                    type="number"
                    min={1}
                    max={1000}
                    value={entranceBreakerA}
                    placeholder="Ex.: 50, 63, 70, 100"
                    onChange={(e) => setEntranceBreakerA(e.target.value)}
                    aria-invalid={Boolean(breakerFormatError)}
                    className={cn(
                      "mt-1 min-h-11 font-mono",
                      breakerFormatError && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
                    )}
                  />
                  {breakerFormatError && (
                    <p role="alert" className="mt-1 text-[11px] font-semibold text-[var(--danger-text)]">
                      {breakerFormatError}
                    </p>
                  )}
                </div>

                <div>
                  <Label htmlFor="field-inverter_phases" className="text-xs font-semibold">
                    Fases de conexão do inversor
                  </Label>
                  <Select
                    id="field-inverter_phases"
                    value={inverterPhases}
                    onChange={(e) => setInverterPhases(e.target.value)}
                    className="mt-1 min-h-11"
                  >
                    <option value="">Selecione as fases de saída</option>
                    <option value="L1">L1 (Monofásico F+N)</option>
                    <option value="L1-L2">L1-L2 (Bifásico / F+F)</option>
                    <option value="L1-L2-L3">L1-L2-L3 (Trifásico)</option>
                  </Select>
                </div>

                <div>
                  <Label htmlFor="field-consumer_class" className="text-xs font-semibold">
                    Classe de consumo
                  </Label>
                  <Select
                    id="field-consumer_class"
                    value={consumerClass}
                    onChange={(e) => setConsumerClass(e.target.value)}
                    className="mt-1 min-h-11"
                  >
                    <option value="">Selecione a classe de consumo</option>
                    <option value="B1 — Residencial">B1 — Residencial</option>
                    <option value="B2 — Rural">B2 — Rural</option>
                    <option value="B3 — Comercial / Serviços">B3 — Comercial / Serviços</option>
                    <option value="B3 — Industrial BT">B3 — Industrial BT</option>
                    <option value="B4 — Poder Público">B4 — Poder Público</option>
                    <option value="Serviço Público">Serviço Público</option>
                  </Select>
                </div>

                <div>
                  <Label htmlFor="field-subgroup" className="text-xs font-semibold">
                    Grupo / Subgrupo tarifário
                  </Label>
                  <Select
                    id="field-subgroup"
                    value={subgroup}
                    onChange={(e) => setSubgroup(e.target.value)}
                    className="mt-1 min-h-11"
                  >
                    <option value="Grupo B — Baixa Tensão">Grupo B — Baixa Tensão</option>
                    <option value="Grupo A — Média Tensão">Grupo A — Média Tensão</option>
                  </Select>
                </div>

                <div>
                  <Label htmlFor="field-entrance_environment" className="text-xs font-semibold">
                    Ambiente da instalação (DPS)
                  </Label>
                  <Select
                    id="field-entrance_environment"
                    value={entranceEnvironment}
                    onChange={(e) => setEntranceEnvironment(e.target.value)}
                    className="mt-1 min-h-11"
                  >
                    <option value="">Selecione o ambiente</option>
                    <option value="urbano_sem_pda">Urbano sem SPDA/PDA</option>
                    <option value="urbano_com_pda">Urbano com SPDA/PDA</option>
                    <option value="rural">Rural</option>
                  </Select>
                </div>

                <div>
                  <Label htmlFor="field-generation_installed" className="text-xs font-semibold">
                    Geração já instalada no local?
                  </Label>
                  <Select
                    id="field-generation_installed"
                    value={generationInstalled}
                    onChange={(e) => setGenerationInstalled(e.target.value)}
                    className="mt-1 min-h-11"
                  >
                    <option value="">Selecione</option>
                    <option value="nao">Não (projeto novo)</option>
                    <option value="sim">Sim (já instalada / expansão)</option>
                  </Select>
                </div>
              </div>

              {/* Fotos do Padrão de Entrada e Disjuntor Geral */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 pt-2">
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-[var(--ink)]">
                      <Camera className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                      Foto do padrão de entrada
                    </p>
                    <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                      {entrancePhotoUrl ? "Foto vinculada ao projeto." : "JPG, PNG ou WEBP."}
                    </p>
                  </div>
                  <label
                    htmlFor="field-entrance_photo"
                    className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] cursor-pointer"
                  >
                    {uploadingPhoto === "entrance_photo" ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : entrancePhotoUrl ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success-text)]" />
                    ) : (
                      <Upload className="h-3.5 w-3.5" />
                    )}
                    {entrancePhotoUrl ? "Substituir" : "Enviar foto"}
                    <input
                      id="field-entrance_photo"
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp"
                      className="sr-only"
                      onChange={(e) => handlePhotoUpload("entrance_photo", e.target.files?.[0] ?? null)}
                    />
                  </label>
                </div>

                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-[var(--ink)]">
                      <Camera className="h-3.5 w-3.5 text-[var(--amber-500)]" />
                      Foto do disjuntor geral
                    </p>
                    <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                      {breakerPhotoUrl ? "Foto vinculada ao projeto." : "Evidência da corrente nominal (A)."}
                    </p>
                  </div>
                  <label
                    htmlFor="field-breaker_photo"
                    className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] cursor-pointer"
                  >
                    {uploadingPhoto === "breaker_photo" ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : breakerPhotoUrl ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success-text)]" />
                    ) : (
                      <Upload className="h-3.5 w-3.5" />
                    )}
                    {breakerPhotoUrl ? "Substituir" : "Enviar foto"}
                    <input
                      id="field-breaker_photo"
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp"
                      className="sr-only"
                      onChange={(e) => handlePhotoUpload("breaker_photo", e.target.files?.[0] ?? null)}
                    />
                  </label>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {/* Barra de ações da etapa */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 shadow-xs">
        <Badge variant="outline" className="bg-[var(--surface-subtle)] text-xs font-semibold">
          Etapa 1 de 7 · Cliente e UC
        </Badge>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            id="btn-step1-save-draft"
            type="button"
            variant="outline"
            disabled={saving}
            onClick={() => handleSave(false)}
            className="min-h-11"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Salvar rascunho
          </Button>
          <Button
            id="btn-step1-continue"
            type="button"
            variant="navy"
            disabled={saving}
            onClick={() => handleSave(true)}
            className="min-h-11"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            Salvar e Continuar
            <ArrowRight className="h-4 w-4 text-[var(--amber-500)]" />
          </Button>
        </div>
      </div>
    </div>
  );
}
