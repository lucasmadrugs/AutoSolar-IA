"use client";

import { consumerClasses, tariffGroups, withSavedValue } from "@/lib/utilityFields";
import React, { useEffect, useRef, useState } from "react";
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
  useSectionAutosave,
  type ProjectAutosaveCoordinator,
} from "@/hooks/useProjectAutosave";
import {
  getDocumentSignedDownloadUrl,
  getProject,
  getProjectHomologation,
  resolveAssetUrl,
  saveProjectHomologationConfig,
  updateProject,
  updateProjectGuidedFlow,
  uploadHomologationPhoto,
} from "@/lib/api";
import { formatFileSize, validateCpfCnpjInline } from "@/lib/formatters";
import { firstStepFormatError, isVersionConflictError } from "@/lib/projectAutosave";
import type {
  ConnectionType,
  GuidedFlowResponse,
  HomologationConfigInput,
  HomologationDossier,
  Project,
  ProjectUpdateInput,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface ClientUcStepProps {
  project: Project;
  flow: GuidedFlowResponse;
  focusField?: string | null;
  compactEntryOnly?: boolean;
  onUtilityChanged: (nextUtility: string) => Promise<void>;
  onSaved: (updatedProject: Project, updatedFlow: GuidedFlowResponse) => void;
  onAutosaved?: (updatedProject?: Project, updatedFlow?: GuidedFlowResponse) => void;
  coordinator?: ProjectAutosaveCoordinator | null;
  onReloadProject?: () => Promise<void>;
}

interface EntryDraftValues {
  clientName: string;
  clientDocument: string;
  clientPhone: string;
  clientEmail: string;
  installationAddress: string;
  connectionType: ConnectionType;
  ucNumber: string;
  consumerClass: string;
  subgroup: string;
  gridVoltage: string;
  inverterPhases: string;
  entranceBreakerA: string;
  entranceEnvironment: string;
  generationInstalled: string;
  latitude: string;
  longitude: string;
  coordConfirmed: boolean;
}

export function ClientUcStep({
  project,
  flow,
  focusField,
  compactEntryOnly = false,
  onUtilityChanged,
  onSaved,
  onAutosaved,
  coordinator = null,
  onReloadProject,
}: ClientUcStepProps) {
  const isEnergisaStep = flow.manifesto.identidade.id.startsWith("energisa");
  const [dossier, setDossier] = useState<HomologationDossier | null>(null);
  const [loadingDossier, setLoadingDossier] = useState(true);

  const [clientName, setClientName] = useState(project.client_name);
  const [clientDocument, setClientDocument] = useState(project.client_document || "");
  const [clientPhone, setClientPhone] = useState(project.client_phone || "");
  const [clientEmail, setClientEmail] = useState(project.client_email || "");
  const [installationAddress, setInstallationAddress] = useState(project.installation_address || "");
  const [connectionType, setConnectionType] = useState<ConnectionType>(project.connection_type);

  const homInit = (project.homologation_config || {}) as Record<string, unknown>;
  const [ucNumber, setUcNumber] = useState<string>(String(homInit.uc_number || ""));
  const [consumerClass, setConsumerClass] = useState<string>(
    String(homInit.consumer_class || ""),
  );
  const [subgroup, setSubgroup] = useState<string>(
    String(homInit.subgroup || ""),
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

  const baselineRef = useRef<EntryDraftValues>({
    clientName: project.client_name,
    clientDocument: project.client_document || "",
    clientPhone: project.client_phone || "",
    clientEmail: project.client_email || "",
    installationAddress: project.installation_address || "",
    connectionType: project.connection_type,
    ucNumber: String(homInit.uc_number || ""),
    consumerClass: String(homInit.consumer_class || ""),
    subgroup: String(homInit.subgroup || ""),
    gridVoltage: String(homInit.grid_voltage || ""),
    inverterPhases: String(homInit.inverter_phases || ""),
    entranceBreakerA:
      homInit.entrance_breaker_a !== null && homInit.entrance_breaker_a !== undefined
        ? String(homInit.entrance_breaker_a)
        : "",
    entranceEnvironment: String(homInit.entrance_environment || ""),
    generationInstalled:
      homInit.generation_installed === true
        ? "sim"
        : homInit.generation_installed === false
          ? "nao"
          : "",
    latitude: flow.coordenadas_sirgas.latitude_str || "",
    longitude: flow.coordenadas_sirgas.longitude_str || "",
    coordConfirmed: flow.coordenadas_sirgas.confirmada,
  });

  const editedFieldsRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    // Documento corrigido no ClientSiteTab reflete aqui (sem edição local).
    if (
      clientDocument === baselineRef.current.clientDocument &&
      (project.client_document || "") !== clientDocument
    ) {
      baselineRef.current.clientDocument = project.client_document || "";
      setClientDocument(project.client_document || "");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project.client_document]);

  useEffect(() => {
    let mounted = true;
    getProjectHomologation(project.id)
      .then((d) => {
        if (!mounted) return;
        const initBreaker =
          d.declared_entrance_breaker_a !== null && d.declared_entrance_breaker_a !== undefined
            ? String(d.declared_entrance_breaker_a)
            : "";
        const initGen =
          d.generation_installed === true
            ? "sim"
            : d.generation_installed === false
              ? "nao"
              : "";
        setDossier(d);
        // Não sobrescreve campo já editado enquanto o dossiê carregava
        // (ex.: disjuntor corrigido voltava ao valor velho = aviso fantasma).
        const edited = editedFieldsRef.current;
        const nextBaseline = { ...baselineRef.current };
        if (!edited.has("ucNumber")) { setUcNumber(d.uc_number || ""); nextBaseline.ucNumber = d.uc_number || ""; }
        if (!edited.has("consumerClass")) { setConsumerClass(d.consumer_class || ""); nextBaseline.consumerClass = d.consumer_class || ""; }
        if (!edited.has("subgroup")) { setSubgroup(d.subgroup || ""); nextBaseline.subgroup = d.subgroup || ""; }
        if (!edited.has("gridVoltage")) { setGridVoltage(d.grid_voltage || ""); nextBaseline.gridVoltage = d.grid_voltage || ""; }
        if (!edited.has("inverterPhases")) { setInverterPhases(d.inverter_phases || ""); nextBaseline.inverterPhases = d.inverter_phases || ""; }
        if (!edited.has("entranceBreakerA")) { setEntranceBreakerA(initBreaker); nextBaseline.entranceBreakerA = initBreaker; }
        if (!edited.has("entranceEnvironment")) { setEntranceEnvironment(d.entrance_environment || ""); nextBaseline.entranceEnvironment = d.entrance_environment || ""; }
        if (!edited.has("generationInstalled")) { setGenerationInstalled(initGen); nextBaseline.generationInstalled = initGen; }
        setEntrancePhotoUrl(d.entrance_photo_url);
        setBreakerPhotoUrl(d.breaker_photo_url);
        baselineRef.current = nextBaseline;
      })
      .finally(() => {
        if (mounted) setLoadingDossier(false);
      });
    return () => {
      mounted = false;
    };
  }, [project.id, project.utility_company]);

  useEffect(() => {
    if (!focusField || loadingDossier) return;
    const el = document.getElementById(`field-${focusField}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      el.focus();
    }
  }, [focusField, loadingDossier]);

  // Estado único do documento: em modo compacto quem edita é o ClientSiteTab,
  // então valida o valor do projeto — nunca a cópia oculta/velha deste form,
  // que gerava o aviso fantasma mesmo depois da correção no outro formulário.
  const docFormatError = validateCpfCnpjInline(
    compactEntryOnly ? project.client_document || "" : clientDocument,
  );
  const breakerNum = entranceBreakerA.trim() ? Number(entranceBreakerA) : null;
  const breakerFormatError =
    entranceBreakerA.trim() && (!Number.isFinite(breakerNum) || (breakerNum ?? 0) <= 0 || (breakerNum ?? 0) > 1000)
      ? "Informe uma corrente nominal válida entre 1 A e 1000 A."
      : null;

  // Aviso de formato some assim que o campo é corrigido (derivado, sem efeito).
  const visibleFeedback =
    feedback?.type === "error" &&
    feedback.text.startsWith("Corrija o campo") &&
    !docFormatError &&
    !breakerFormatError
      ? null
      : feedback;

  function focusFormatField(fieldId: string) {
    const el = document.getElementById(fieldId);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    el.focus();
  }

  function buildCurrentValues(overrides?: Partial<EntryDraftValues>): EntryDraftValues {
    return {
      clientName,
      clientDocument,
      clientPhone,
      clientEmail,
      installationAddress,
      connectionType,
      ucNumber,
      consumerClass,
      subgroup,
      gridVoltage,
      inverterPhases,
      entranceBreakerA,
      entranceEnvironment,
      generationInstalled,
      latitude,
      longitude,
      coordConfirmed,
      ...overrides,
    };
  }

  function buildDiffFromValues(vals: EntryDraftValues): Record<string, unknown> {
    const base = baselineRef.current;
    const diff: Record<string, unknown> = {};
    if (vals.connectionType !== base.connectionType) diff.connection_type = vals.connectionType;
    if (vals.consumerClass !== base.consumerClass) diff.consumer_class = vals.consumerClass;
    if (vals.subgroup !== base.subgroup) diff.subgroup = vals.subgroup;
    if (vals.gridVoltage !== base.gridVoltage) diff.grid_voltage = vals.gridVoltage || null;
    if (vals.inverterPhases !== base.inverterPhases) diff.inverter_phases = vals.inverterPhases || null;
    if (vals.entranceBreakerA !== base.entranceBreakerA) {
      const parsed = vals.entranceBreakerA.trim() ? Number(vals.entranceBreakerA) : null;
      if (parsed === null || Number.isFinite(parsed)) {
        diff.entrance_breaker_a = parsed === null ? null : Math.round(parsed);
      }
    }
    if (isEnergisaStep) {
      if (vals.entranceEnvironment !== base.entranceEnvironment) {
        diff.entrance_environment = vals.entranceEnvironment || null;
      }
      if (vals.generationInstalled !== base.generationInstalled) {
        diff.generation_installed =
          vals.generationInstalled === "sim" ? true : vals.generationInstalled === "nao" ? false : null;
      }
    }
    if (!compactEntryOnly) {
      if (vals.clientName !== base.clientName) diff.client_name = vals.clientName;
      if (vals.clientDocument !== base.clientDocument) diff.client_document = vals.clientDocument;
      if (vals.clientPhone !== base.clientPhone) diff.client_phone = vals.clientPhone;
      if (vals.clientEmail !== base.clientEmail) diff.client_email = vals.clientEmail;
      if (vals.installationAddress !== base.installationAddress) {
        diff.installation_address = vals.installationAddress;
      }
      if (vals.ucNumber !== base.ucNumber) diff.uc_number = vals.ucNumber.trim();
      if (vals.latitude !== base.latitude) diff.latitude = vals.latitude.trim();
      if (vals.longitude !== base.longitude) diff.longitude = vals.longitude.trim();
      if (vals.coordConfirmed !== base.coordConfirmed) {
        diff.coordenada_confirmada = vals.coordConfirmed;
      }
    }
    return diff;
  }

  async function applyDiffPayload(
    diff: Record<string, unknown>,
    startVersao: number,
    mutationId?: string,
    draftMode = true,
  ): Promise<{ version: number; updatedProj?: Project; updatedFlow?: GuidedFlowResponse }> {
    let currentVersion = startVersao;
    let updatedProj: Project | undefined;
    let updatedFlow: GuidedFlowResponse | undefined;

    const projDiff: Record<string, unknown> = {};
    for (const k of ["connection_type", "client_name", "client_document", "client_phone", "client_email", "installation_address"]) {
      if (Object.prototype.hasOwnProperty.call(diff, k)) projDiff[k] = diff[k];
    }
    if (Object.keys(projDiff).length > 0) {
      updatedProj = await updateProject(project.id, projDiff as ProjectUpdateInput, {
        versaoBase: currentVersion,
        mutationId: mutationId ? `${mutationId}-p` : undefined,
        draftMode,
        draftEtapa: "cliente_uc",
      });
      currentVersion = updatedProj.versao;
      coordinator?.syncServerVersion(currentVersion, { section: "cliente_uc", broadcast: true, markSaved: true });
      if ("connection_type" in projDiff) baselineRef.current.connectionType = String(projDiff.connection_type) as ConnectionType;
      if ("client_name" in projDiff) baselineRef.current.clientName = String(projDiff.client_name ?? "");
      if ("client_document" in projDiff) baselineRef.current.clientDocument = String(projDiff.client_document ?? "");
      if ("client_phone" in projDiff) baselineRef.current.clientPhone = String(projDiff.client_phone ?? "");
      if ("client_email" in projDiff) baselineRef.current.clientEmail = String(projDiff.client_email ?? "");
      if ("installation_address" in projDiff) baselineRef.current.installationAddress = String(projDiff.installation_address ?? "");
    }

    const homDiff: Record<string, unknown> = {};
    for (const k of ["uc_number", "consumer_class", "subgroup", "grid_voltage", "inverter_phases", "entrance_breaker_a", "entrance_environment", "generation_installed"]) {
      if (Object.prototype.hasOwnProperty.call(diff, k)) homDiff[k] = diff[k];
    }
    if (Object.keys(homDiff).length > 0) {
      const savedDossier = await saveProjectHomologationConfig(project.id, homDiff as Partial<HomologationConfigInput>, {
        versaoBase: currentVersion,
        mutationId: mutationId ? `${mutationId}-h` : undefined,
        draftMode,
        draftEtapa: "cliente_uc",
      });
      setDossier(savedDossier);
      if (savedDossier.project_versao) currentVersion = savedDossier.project_versao;
      coordinator?.syncServerVersion(currentVersion, { section: "cliente_uc", broadcast: true, markSaved: true });
      if ("uc_number" in homDiff) baselineRef.current.ucNumber = String(homDiff.uc_number ?? "");
      if ("consumer_class" in homDiff) baselineRef.current.consumerClass = String(homDiff.consumer_class ?? "");
      if ("subgroup" in homDiff) baselineRef.current.subgroup = String(homDiff.subgroup ?? "");
      if ("grid_voltage" in homDiff) baselineRef.current.gridVoltage = String(homDiff.grid_voltage ?? "");
      if ("inverter_phases" in homDiff) baselineRef.current.inverterPhases = String(homDiff.inverter_phases ?? "");
      if ("entrance_breaker_a" in homDiff) {
        baselineRef.current.entranceBreakerA =
          homDiff.entrance_breaker_a !== null && homDiff.entrance_breaker_a !== undefined
            ? String(homDiff.entrance_breaker_a)
            : "";
      }
      if ("entrance_environment" in homDiff) baselineRef.current.entranceEnvironment = String(homDiff.entrance_environment ?? "");
      if ("generation_installed" in homDiff) {
        baselineRef.current.generationInstalled =
          homDiff.generation_installed === true ? "sim" : homDiff.generation_installed === false ? "nao" : "";
      }
    }

    const flowDiff: Record<string, unknown> = {};
    for (const k of ["latitude", "longitude", "coordenada_confirmada"]) {
      if (Object.prototype.hasOwnProperty.call(diff, k)) flowDiff[k] = diff[k];
    }
    if (Object.keys(flowDiff).length > 0) {
      updatedFlow = await updateProjectGuidedFlow(
        project.id,
        { etapa_atual: "cliente_uc", ...flowDiff },
        {
          versaoBase: currentVersion,
          mutationId: mutationId ? `${mutationId}-f` : undefined,
          draftMode,
          draftEtapa: "cliente_uc",
        },
      );
      if (updatedFlow.project_versao) currentVersion = updatedFlow.project_versao;
      coordinator?.syncServerVersion(currentVersion, { section: "cliente_uc", broadcast: true, markSaved: true });
      if ("latitude" in flowDiff) baselineRef.current.latitude = String(flowDiff.latitude ?? "");
      if ("longitude" in flowDiff) baselineRef.current.longitude = String(flowDiff.longitude ?? "");
      if ("coordenada_confirmada" in flowDiff) baselineRef.current.coordConfirmed = Boolean(flowDiff.coordenada_confirmada);
    }

    return { version: currentVersion, updatedProj, updatedFlow };
  }

  const autosave = useSectionAutosave<Record<string, unknown>>({
    coordinator,
    sectionId: "cliente_uc_entry",
    draftEtapa: "cliente_uc",
    saveFn: async (diff, opts) => {
      const res = await applyDiffPayload(
        diff,
        opts.versaoBase ?? coordinator?.getVersao() ?? project.versao,
        opts.mutationId,
        true,
      );
      onAutosaved?.(res.updatedProj, res.updatedFlow);
      return res.version;
    },
    onReloadSection: async () => {
      if (onReloadProject) await onReloadProject();
    },
    onApplyToDuplicate: async (dupId, snapshot) => {
      let dupVer = 1;
      const projDiff: Record<string, unknown> = {};
      for (const k of ["connection_type", "client_name", "client_document", "client_phone", "client_email", "installation_address"]) {
        if (k in snapshot) projDiff[k] = snapshot[k];
      }
      if (Object.keys(projDiff).length > 0) {
        const up = await updateProject(dupId, projDiff as ProjectUpdateInput, { versaoBase: dupVer, draftMode: true });
        dupVer = up.versao;
      }
      const homDiff: Record<string, unknown> = {};
      for (const k of ["uc_number", "consumer_class", "subgroup", "grid_voltage", "inverter_phases", "entrance_breaker_a", "entrance_environment", "generation_installed"]) {
        if (k in snapshot) homDiff[k] = snapshot[k];
      }
      if (Object.keys(homDiff).length > 0) {
        const hd = await saveProjectHomologationConfig(dupId, homDiff as Partial<HomologationConfigInput>, {
          versaoBase: dupVer,
          draftMode: true,
        });
        if (hd.project_versao) dupVer = hd.project_versao;
      }
      const flowDiff: Record<string, unknown> = {};
      for (const k of ["latitude", "longitude", "coordenada_confirmada"]) {
        if (k in snapshot) flowDiff[k] = snapshot[k];
      }
      if (Object.keys(flowDiff).length > 0) {
        await updateProjectGuidedFlow(dupId, { etapa_atual: "cliente_uc", ...flowDiff }, {
          versaoBase: dupVer,
          draftMode: true,
        });
      }
    },
  });

  function scheduleEntryChange(overrides: Partial<EntryDraftValues>) {
    for (const key of Object.keys(overrides)) editedFieldsRef.current.add(key);
    if (overrides.clientName !== undefined) setClientName(overrides.clientName);
    if (overrides.clientDocument !== undefined) setClientDocument(overrides.clientDocument);
    if (overrides.clientPhone !== undefined) setClientPhone(overrides.clientPhone);
    if (overrides.clientEmail !== undefined) setClientEmail(overrides.clientEmail);
    if (overrides.installationAddress !== undefined) setInstallationAddress(overrides.installationAddress);
    if (overrides.connectionType !== undefined) setConnectionType(overrides.connectionType);
    if (overrides.ucNumber !== undefined) setUcNumber(overrides.ucNumber);
    if (overrides.consumerClass !== undefined) setConsumerClass(overrides.consumerClass);
    if (overrides.subgroup !== undefined) setSubgroup(overrides.subgroup);
    if (overrides.gridVoltage !== undefined) setGridVoltage(overrides.gridVoltage);
    if (overrides.inverterPhases !== undefined) setInverterPhases(overrides.inverterPhases);
    if (overrides.entranceBreakerA !== undefined) setEntranceBreakerA(overrides.entranceBreakerA);
    if (overrides.entranceEnvironment !== undefined) setEntranceEnvironment(overrides.entranceEnvironment);
    if (overrides.generationInstalled !== undefined) setGenerationInstalled(overrides.generationInstalled);
    if (overrides.latitude !== undefined) setLatitude(overrides.latitude);
    if (overrides.longitude !== undefined) setLongitude(overrides.longitude);
    if (overrides.coordConfirmed !== undefined) setCoordConfirmed(overrides.coordConfirmed);
    const diff = buildDiffFromValues(buildCurrentValues(overrides));
    if (Object.keys(diff).length > 0) {
      autosave.scheduleSave(diff);
    } else {
      autosave.cancelPending();
    }
  }

  async function handlePhotoUpload(kind: "entrance_photo" | "breaker_photo", file: File | null) {
    if (!file) return;
    setUploadingPhoto(kind);
    setFeedback(null);
    try {
      const res = await (coordinator
        ? coordinator.enqueueWrite(() =>
            uploadHomologationPhoto(project.id, kind, file, {
              versaoBase: coordinator.getVersao(),
            }),
          )
        : uploadHomologationPhoto(project.id, kind, file, {}));
      if (kind === "entrance_photo") setEntrancePhotoUrl(res.file_url);
      else setBreakerPhotoUrl(res.file_url);
      const nextVer = res.project_versao ? Number(res.project_versao) : undefined;
      if (nextVer && Number.isInteger(nextVer)) {
        coordinator?.syncServerVersion(nextVer, {
          section: "cliente_uc",
          broadcast: true,
          markSaved: true,
        });
      }
      setFeedback({ type: "success", text: `Foto enviada: ${res.original_filename}.` });
    } catch (err) {
      if (isVersionConflictError(err) && coordinator) {
        coordinator.reportConflict({
          sectionId: "cliente_uc_entry",
          conflict: err.conflict,
          localSnapshot: {},
          onApplyResolved: async () => {
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
          },
          onReloadSection: async () => {
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
          },
          onApplyToDuplicate: async () => {
            coordinator.clearConflict();
          },
        });
        return;
      }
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
    setSaving(true);
    setFeedback(null);
    try {
      if (advance && coordinator) {
        // Flush de TODAS as seções antes de validar: a correção do documento
        // pode estar pendente no ClientSiteTab (debounce) — validar antes
        // disso era o aviso fantasma.
        const flushedAll = await coordinator.flushAll();
        if (!flushedAll && coordinator.activeConflict) return;
      }
      if (advance) {
        const freshDocument = compactEntryOnly
          ? (await getProject(project.id).catch(() => project)).client_document || ""
          : clientDocument;
        const formatError = firstStepFormatError({
          documentError: validateCpfCnpjInline(freshDocument),
          breakerError: breakerFormatError,
        });
        if (formatError) {
          setFeedback({ type: "error", text: formatError.message });
          focusFormatField(formatError.fieldId);
          return;
        }
      }
      const diff = buildDiffFromValues(buildCurrentValues());
      if (Object.keys(diff).length > 0 && coordinator) {
        const ok = await autosave.flush(diff, { draftMode: !advance });
        if (!ok) return;
      } else if (Object.keys(diff).length > 0) {
        await applyDiffPayload(diff, project.versao, undefined, !advance);
      }

      let updatedFlow: GuidedFlowResponse;
      if (advance) {
        // Na fila serial, lendo a versão ao rodar (não a de antes do flush).
        const advanceWrite = async () => {
          const flow = await updateProjectGuidedFlow(
            project.id,
            {
              etapa_atual: "cliente_uc",
              avancar: true,
            },
            { versaoBase: coordinator?.getVersao() ?? project.versao },
          );
          coordinator?.syncServerVersion(flow.project_versao, {
            section: "cliente_uc",
            broadcast: true,
            markSaved: true,
          });
          return flow;
        };
        updatedFlow = coordinator ? await coordinator.enqueueWrite(advanceWrite) : await advanceWrite();
      } else {
        updatedFlow = await updateProjectGuidedFlow(project.id, {
          etapa_atual: "cliente_uc",
        });
      }

      onSaved(await getProject(project.id), updatedFlow);
      if (!advance) {
        setFeedback({ type: "success", text: "Rascunho da etapa Cliente e UC salvo." });
      }
    } catch (err) {
      if (isVersionConflictError(err) && coordinator) {
        coordinator.reportConflict({
          sectionId: "cliente_uc_entry",
          conflict: err.conflict,
          localSnapshot: buildDiffFromValues(buildCurrentValues()),
          onApplyResolved: async (merged, targetVersion) => {
            await applyDiffPayload(merged, targetVersion, undefined, true);
            coordinator.clearConflict();
            onSaved(await getProject(project.id), flow);
          },
          onReloadSection: async () => {
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
          },
          onApplyToDuplicate: async () => {
            coordinator.clearConflict();
          },
        });
        return;
      }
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
      {visibleFeedback && (
        <div
          role={visibleFeedback.type === "error" ? "alert" : "status"}
          className={cn(
            "rounded-xl border px-4 py-3 text-xs font-semibold",
            visibleFeedback.type === "success"
              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
              : "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
          )}
        >
          {visibleFeedback.text}
        </div>
      )}

      {/* Bloco 1: Fatura & Identificação do Titular (ocultado quando ClientSiteTab já exibe a fonte única) */}
      {!compactEntryOnly && (
      <Card className="border-[var(--border)] shadow-xs">
        <CardHeader className="border-b border-[var(--border)] pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <User className="h-4 w-4 text-[var(--amber-500)]" aria-hidden="true" />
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
                  className="app-focus inline-flex min-h-11 items-center gap-1.5 rounded-md border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] cursor-pointer"
                >
                  <ExternalLink className="h-3.5 w-3.5 shrink-0 text-[var(--amber-700)]" aria-hidden="true" />
                  <span>{att.original_filename}</span>
                  <span className="font-mono text-[10px] text-[var(--ink-muted)]">
                    ({formatFileSize(att.file_size)})
                  </span>
                  <span className="sr-only"> (abre em nova aba)</span>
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
                onChange={(e) => scheduleEntryChange({ clientName: e.target.value })}
                onBlur={() => void autosave.flush()}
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
                onChange={(e) => scheduleEntryChange({ clientDocument: e.target.value })}
                onBlur={() => void autosave.flush()}
                aria-invalid={Boolean(docFormatError)}
                aria-describedby={docFormatError ? "field-client_document-error" : undefined}
                className={cn(
                  "mt-1 min-h-11 font-mono",
                  docFormatError && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
                )}
              />
              {docFormatError && (
                <p id="field-client_document-error" role="alert" className="mt-1 text-[11px] font-semibold text-[var(--danger-text)]">
                  CPF / CNPJ: {docFormatError}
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
                onChange={(e) => scheduleEntryChange({ ucNumber: e.target.value })}
                onBlur={() => void autosave.flush()}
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
                onChange={(e) => scheduleEntryChange({ installationAddress: e.target.value })}
                onBlur={() => void autosave.flush()}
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
                onChange={(e) => scheduleEntryChange({ clientPhone: e.target.value })}
                onBlur={() => void autosave.flush()}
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
                onChange={(e) => scheduleEntryChange({ clientEmail: e.target.value })}
                onBlur={() => void autosave.flush()}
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
              scheduleEntryChange({
                latitude: next.latitude,
                longitude: next.longitude,
                coordConfirmed: next.confirmada,
              });
            }}
          />
        </CardContent>
      </Card>
      )}

      {/* Bloco 2: Distribuidora & Padrão de Entrada */}
      <Card className="border-[var(--border)] shadow-xs">
        <CardHeader className="border-b border-[var(--border)] pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Zap className="h-4 w-4 text-[var(--amber-500)]" aria-hidden="true" />
            2. Distribuidora e Padrão de Entrada
          </CardTitle>
          <CardDescription className="text-xs">
            Informe os dados reais levantados no padrão de entrada — sem estimativas silenciosas.
          </CardDescription>
        </CardHeader>
        <CardContent className="p-5 space-y-4">
          {loadingDossier ? (
            <div role="status" className="flex items-center gap-2 py-4 text-xs text-[var(--ink-muted)]">
              <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-500)]" aria-hidden="true" />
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
                    onChange={(e) => scheduleEntryChange({ connectionType: e.target.value as ConnectionType })}
                    onBlur={() => void autosave.flush()}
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
                    onChange={(e) => scheduleEntryChange({ gridVoltage: e.target.value })}
                    onBlur={() => void autosave.flush()}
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
                    onChange={(e) => scheduleEntryChange({ entranceBreakerA: e.target.value })}
                    onBlur={() => void autosave.flush()}
                    aria-invalid={Boolean(breakerFormatError)}
                    aria-describedby={breakerFormatError ? "field-entrance_breaker_a-error" : undefined}
                    className={cn(
                      "mt-1 min-h-11 font-mono",
                      breakerFormatError && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
                    )}
                  />
                  {breakerFormatError && (
                    <p id="field-entrance_breaker_a-error" role="alert" className="mt-1 text-[11px] font-semibold text-[var(--danger-text)]">
                      Corrente do disjuntor geral (A): {breakerFormatError}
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
                    onChange={(e) => scheduleEntryChange({ inverterPhases: e.target.value })}
                    onBlur={() => void autosave.flush()}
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
                    onChange={(e) => scheduleEntryChange({ consumerClass: e.target.value })}
                    onBlur={() => void autosave.flush()}
                    className="mt-1 min-h-11"
                  >
                    <option value="">Selecione a classe de consumo</option>
                    {withSavedValue([...consumerClasses, "Serviço Público"], consumerClass).map((value) => (
                      <option key={value} value={value}>{value}</option>
                    ))}
                  </Select>
                </div>

                <div>
                  <Label htmlFor="field-subgroup" className="text-xs font-semibold">
                    Grupo / Subgrupo tarifário
                  </Label>
                  <Select
                    id="field-subgroup"
                    value={subgroup}
                    onChange={(e) => scheduleEntryChange({ subgroup: e.target.value })}
                    onBlur={() => void autosave.flush()}
                    className="mt-1 min-h-11"
                  >
                    <option value="">Selecione o grupo / subgrupo</option>
                    {withSavedValue(tariffGroups, subgroup).map((value) => (
                      <option key={value} value={value}>{value}</option>
                    ))}
                  </Select>
                </div>

                {Boolean(flow.manifesto.identidade.id.startsWith("energisa")) && (
                  <>
                    <div>
                      <Label htmlFor="field-entrance_environment" className="text-xs font-semibold">
                        Ambiente da instalação (DPS)
                      </Label>
                      <Select
                        id="field-entrance_environment"
                        value={entranceEnvironment}
                        onChange={(e) => scheduleEntryChange({ entranceEnvironment: e.target.value })}
                        onBlur={() => void autosave.flush()}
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
                        onChange={(e) => scheduleEntryChange({ generationInstalled: e.target.value })}
                        onBlur={() => void autosave.flush()}
                        className="mt-1 min-h-11"
                      >
                        <option value="">Selecione</option>
                        <option value="nao">Não (projeto novo)</option>
                        <option value="sim">Sim (já instalada / expansão)</option>
                      </Select>
                    </div>
                  </>
                )}
              </div>

              {/* Fotos do Padrão de Entrada e Disjuntor Geral */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 pt-2">
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5">
                  <div className="min-w-0">
                    <p id="entrance-photo-title" className="flex items-center gap-1.5 text-xs font-bold text-[var(--ink)]">
                      <Camera className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
                      Foto do padrão de entrada
                    </p>
                    <p id="entrance-photo-help" className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                      {entrancePhotoUrl ? "Foto vinculada ao projeto." : "JPG, PNG ou WEBP."}
                    </p>
                  </div>
                  <label
                    htmlFor="field-entrance_photo"
                    className="inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] focus-within:outline-[3px] focus-within:outline-offset-2 focus-within:outline-[var(--focus-ring)] focus-within:shadow-[var(--focus-halo)]"
                  >
                    {uploadingPhoto === "entrance_photo" ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : entrancePhotoUrl ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
                    ) : (
                      <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>
                      {entrancePhotoUrl ? "Substituir" : "Enviar foto"}
                      <span className="sr-only"> — Foto do padrão de entrada</span>
                    </span>
                    <input
                      id="field-entrance_photo"
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp"
                      aria-describedby="entrance-photo-help"
                      className="sr-only"
                      onChange={(e) => handlePhotoUpload("entrance_photo", e.target.files?.[0] ?? null)}
                    />
                  </label>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5">
                  <div className="min-w-0">
                    <p id="breaker-photo-title" className="flex items-center gap-1.5 text-xs font-bold text-[var(--ink)]">
                      <Camera className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
                      Foto do disjuntor geral
                    </p>
                    <p id="breaker-photo-help" className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                      {breakerPhotoUrl ? "Foto vinculada ao projeto." : "Evidência da corrente nominal (A)."}
                    </p>
                  </div>
                  <label
                    htmlFor="field-breaker_photo"
                    className="inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] focus-within:outline-[3px] focus-within:outline-offset-2 focus-within:outline-[var(--focus-ring)] focus-within:shadow-[var(--focus-halo)]"
                  >
                    {uploadingPhoto === "breaker_photo" ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : breakerPhotoUrl ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
                    ) : (
                      <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>
                      {breakerPhotoUrl ? "Substituir" : "Enviar foto"}
                      <span className="sr-only"> — Foto do disjuntor geral</span>
                    </span>
                    <input
                      id="field-breaker_photo"
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp"
                      aria-describedby="breaker-photo-help"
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
            loading={saving}
            onClick={() => handleSave(false)}
            className="min-h-11"
          >
            {!saving && <Save className="h-4 w-4" aria-hidden="true" />}
            Salvar rascunho
          </Button>
          <Button
            id="btn-step1-continue"
            type="button"
            variant="navy"
            loading={saving}
            onClick={() => handleSave(true)}
            className="min-h-11"
          >
            Salvar e Continuar
            <ArrowRight className="h-4 w-4 text-[var(--amber-500)]" aria-hidden="true" />
          </Button>
        </div>
      </div>
    </div>
  );
}
