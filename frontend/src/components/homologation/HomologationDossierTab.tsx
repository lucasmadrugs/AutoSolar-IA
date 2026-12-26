"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Archive,
  ArrowUpRight,
  BookOpenCheck,
  CheckCircle2,
  Download,
  ExternalLink,
  Eye,
  FileCheck2,
  FileText,
  FolderArchive,
  Loader2,
  RefreshCw,
  Scale,
  ShieldAlert,
  ShieldCheck,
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
import { Separator } from "@/components/ui/separator";
import {
  downloadHomologationDocument,
  downloadHomologationUnifiedPdf,
  downloadHomologationZip,
  getProjectHomologation,
  listNormasConcessionarias,
} from "@/lib/api";
import { formatFileSize, formatNumberBR } from "@/lib/formatters";
import type {
  ConcessionariaNormasSummary,
  EquipmentDocument,
  EtapaDestinoId,
  HomologationDocumentKey,
  HomologationDossier,
  Project,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { AdvancedAuditSection } from "./AdvancedAuditSection";

interface HomologationDossierTabProps {
  project: Project;
  onConfigUpdated?: () => void;
  onNavigateEtapa?: (
    etapa: EtapaDestinoId,
    subetapa?: string | null,
    field?: string | null,
  ) => void;
}

type SectionId = "audit" | "files" | "calc" | "library";

function deriveVoltageLevel(dossier: HomologationDossier): "BT" | "MT" {
  const subgroup = (dossier.entry_summary?.subgroup ?? dossier.subgroup ?? "").trim().toUpperCase();
  if (subgroup.startsWith("A") || dossier.calculations.inverter_power_kw > 75) {
    return "MT";
  }
  return "BT";
}

function getDirectDownloadMeta(
  dossier: HomologationDossier,
  filename: string,
): { key: HomologationDocumentKey; btnId: string; label: string } | null {
  if (dossier.form_options) {
    const found = Object.entries(dossier.form_options.filenames).find(([, name]) => name === filename);
    if (found) {
      return { key: found[0] as HomologationDocumentKey, btnId: `btn-${found[0]}`, label: filename };
    }
    if (filename.startsWith("03C_")) {
      return { key: filename.endsWith(".pdf") ? "tri_pdf" : "tri_dxf", btnId: `btn-${filename}`, label: filename };
    }
    if (filename.startsWith("03B_")) {
      return { key: filename.endsWith(".pdf") ? "site_pdf" : "site_dxf", btnId: `btn-${filename}`, label: filename };
    }
    if (filename.startsWith("03_")) {
      return { key: filename.endsWith(".pdf") ? "cad_pdf" : "cad_dxf", btnId: `btn-${filename}`, label: filename };
    }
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
}

function sourceTypeLabel(sourceType?: string): string {
  if (sourceType === "official_pdf") return "PDF oficial";
  if (sourceType === "custom_upload") return "Upload próprio";
  return "Referência";
}

function LinkedEquipmentCard({
  label,
  doc,
  expectedModel,
  onPreview,
}: {
  label: string;
  doc: EquipmentDocument | null;
  expectedModel: string;
  onPreview: (doc: EquipmentDocument, tab: "datasheet" | "inmetro") => void;
}) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4 space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-bold text-[var(--ink)]">{label}</p>
        <Badge variant={doc ? "emerald" : "amber"} className="text-[10px]">
          {doc ? "Vinculado" : "Pendente"}
        </Badge>
      </div>
      <p className="font-mono text-xs text-[var(--ink)]">{expectedModel || "Modelo não selecionado"}</p>
      {doc ? (
        <div className="space-y-2 text-[11px]">
          <p className="text-[var(--ink-muted)]">
            Registro INMETRO:{" "}
            <strong className="font-mono text-[var(--ink)]">
              {doc.inmetro_registry || "Não informado"}
            </strong>{" "}
            ({sourceTypeLabel(doc.datasheet_source_type)})
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="h-8 text-xs bg-[var(--surface)]"
              onClick={() => onPreview(doc, "datasheet")}
            >
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
              Ver datasheet
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="h-8 text-xs bg-[var(--surface)]"
              onClick={() => onPreview(doc, "inmetro")}
            >
              <ShieldCheck className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
              Ver INMETRO
            </Button>
          </div>
        </div>
      ) : (
        <p className="text-[11px] text-[var(--ink-muted)]">
          Nenhum datasheet/certificado vinculado para este equipamento.
        </p>
      )}
    </div>
  );
}

export function HomologationDossierTab({
  project,
  onConfigUpdated,
  onNavigateEtapa,
}: HomologationDossierTabProps) {
  const [dossier, setDossier] = useState<HomologationDossier | null>(null);
  const [utilityNormas, setUtilityNormas] = useState<ConcessionariaNormasSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [activeSection, setActiveSection] = useState<SectionId>("audit");
  const [acknowledged, setAcknowledged] = useState(false);
  const [downloadingKey, setDownloadingKey] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [normasDrawerOpen, setNormasDrawerOpen] = useState(false);
  const [datasheetPreview, setDatasheetPreview] = useState<DatasheetPreviewTarget | null>(null);
  const [previewInitialTab, setPreviewInitialTab] = useState<"datasheet" | "inmetro">("datasheet");

  const loadData = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const homData = await getProjectHomologation(project.id);
      setDossier(homData);
      if (homData.revisao_distribuidora_pendente || !project.utility_company) {
        setUtilityNormas(null);
      } else {
        const level = deriveVoltageLevel(homData);
        const normasRes = await listNormasConcessionarias({
          concessionaria_id: project.utility_company,
          nivel_tensao: level,
          potencia_kw: homData.calculations.inverter_power_kw,
        }).catch(() => null);
        setUtilityNormas(normasRes?.concessionarias?.[0] ?? null);
      }
    } catch (err) {
      setLoadError(
        err instanceof Error
          ? err.message
          : "Não foi possível carregar a conferência avançada do dossiê.",
      );
    } finally {
      setLoading(false);
    }
  }, [project.id, project.utility_company]);

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(() => {
      if (active) {
        void loadData();
      }
    });
    return () => {
      active = false;
    };
  }, [loadData]);

  const handleDownloadSingleDoc = async (docKey: HomologationDocumentKey, label: string) => {
    setDownloadingKey(docKey);
    setFeedback(null);
    try {
      const result = await downloadHomologationDocument(project.id, project.code, docKey);
      setFeedback({
        type: "success",
        text: `${label} gerado com os dados salvos: ${result.filename} (${formatFileSize(result.size)}).`,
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
    if (!dossier) return;
    setDownloadingKey("zip");
    setFeedback(null);
    try {
      const result = await downloadHomologationZip(acknowledged, project.id, project.code);
      setFeedback({
        type: "success",
        text: `Dossiê (.ZIP) gerado com os dados salvos (${dossier.package_files.length} arquivos listados no pacote): ${result.filename} (${formatFileSize(result.size)}).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao empacotar Dossiê (.ZIP).",
      });
    } finally {
      setDownloadingKey(null);
    }
  };

  const handleDownloadUnifiedPdf = async () => {
    setDownloadingKey("unified");
    setFeedback(null);
    try {
      const result = await downloadHomologationUnifiedPdf(acknowledged, project.id, project.code);
      setFeedback({
        type: "success",
        text: `Dossiê Unificado (PDF) gerado com os dados salvos: ${result.filename} (${formatFileSize(result.size)}).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao gerar Dossiê Unificado (PDF).",
      });
    } finally {
      setDownloadingKey(null);
    }
  };

  if (loading) {
    return (
      <Card className="border-[var(--border)]">
        <CardContent className="flex items-center justify-center gap-2 p-10 text-sm text-[var(--ink-muted)]">
          <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-500)]" />
          Carregando conferência avançada (somente leitura)...
        </CardContent>
      </Card>
    );
  }

  if (loadError || !dossier) {
    return (
      <Card className="border-[var(--danger-border)] bg-[var(--danger-bg)]">
        <CardContent className="space-y-3 p-6 text-sm text-[var(--danger-text)]">
          <p className="font-bold">{loadError ?? "Dossiê indisponível no momento."}</p>
          <Button type="button" variant="outline" size="sm" onClick={() => void loadData()}>
            <RefreshCw className="h-3.5 w-3.5" />
            Tentar novamente
          </Button>
        </CardContent>
      </Card>
    );
  }

  const calc = dossier.calculations;
  const blocked = dossier.bloqueios_exportacao.length > 0;
  const voltageLevel = deriveVoltageLevel(dossier);
  const entry = dossier.entry_summary;
  const honestStatusLabel =
    dossier.honest_status?.rotulo ||
    (blocked
      ? "Estudo bloqueado — corrija erros graves antes de exportar"
      : dossier.apto_para_protocolo
        ? "Pronto para conferência final e protocolo"
        : "Estudo exportável — não pronto para protocolo");
  const honestStatusVariant =
    dossier.honest_status?.tom === "error"
      ? "destructive"
      : dossier.honest_status?.tom === "ok"
        ? "emerald"
        : dossier.honest_status?.tom === "warning"
          ? "amber"
          : blocked
            ? "destructive"
            : dossier.apto_para_protocolo
              ? "emerald"
              : "amber";

  return (
    <div className="space-y-5" data-testid="advanced-dossier-readonly">
      {/* Cabeçalho executivo (somente leitura) */}
      <Card className="border-[var(--border)]">
        <CardContent className="p-4 sm:p-5 space-y-4">
          <div className="flex flex-col gap-3.5 lg:flex-row lg:items-start lg:justify-between">
            <div className="space-y-1.5 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="navy" className="font-mono text-[10px]">
                  {dossier.sigla_distribuidora ?? (dossier.utility_company || "Distribuidora")} ·{" "}
                  {dossier.norm_code}
                </Badge>
                <Badge
                  id="badge-checklist-score"
                  variant={honestStatusVariant}
                  className="text-[10px]"
                >
                  {honestStatusLabel}
                </Badge>
                <Badge variant="outline" className="text-[10px]">
                  {dossier.checklist_passed}/{dossier.checklist_total} conformes
                </Badge>
              </div>
              <h2 className="font-sans text-base sm:text-lg font-extrabold text-[var(--ink)]">
                Conferência Avançada do Dossiê (somente leitura)
              </h2>
              <p className="text-xs text-[var(--ink-muted)]">
                {dossier.utility_display_name} · As exportações usam exclusivamente os dados já salvos na fonte única.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  onConfigUpdated?.();
                  void loadData();
                }}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Atualizar
              </Button>
              {dossier.portal_gd_url && (
                <a
                  href={dossier.portal_gd_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)]"
                >
                  Portal GD
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
              )}
              <Button
                id="btn-download-dossier-unified-pdf"
                type="button"
                variant="navy"
                size="sm"
                onClick={() => void handleDownloadUnifiedPdf()}
                disabled={blocked || !acknowledged || downloadingKey !== null}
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
                onClick={() => void handleDownloadZip()}
                disabled={blocked || !acknowledged || downloadingKey !== null}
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

          <label className="flex items-start gap-2.5 text-xs text-[var(--ink)] cursor-pointer">
            <input
              type="checkbox"
              checked={acknowledged}
              onChange={(e) => setAcknowledged(e.target.checked)}
              className="mt-0.5 h-4 w-4 accent-[var(--navy-950)]"
            />
            <span>
              Declaro que conferi os dados salvos do projeto e compreendo que este pacote é exportado em modo de estudo até que todas as conferências obrigatórias sejam concluídas.
            </span>
          </label>

          {feedback && (
            <p
              role={feedback.type === "error" ? "alert" : "status"}
              className={cn(
                "rounded-lg border px-3 py-2 text-xs font-medium",
                feedback.type === "success"
                  ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
                  : "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
              )}
            >
              {feedback.text}
            </p>
          )}

          {blocked && (
            <section
              role="alert"
              className="rounded-xl border border-[var(--danger-border)] bg-[var(--danger-bg)] p-3 text-xs leading-5 text-[var(--danger-text)]"
            >
              <h3 className="font-bold">Exportação bloqueada</h3>
              <ul className="list-disc space-y-1 pl-4">
                {dossier.bloqueios_exportacao.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
            </section>
          )}

          {dossier.modulo_normativo && (
            <section className="space-y-1.5 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-3 text-xs leading-5 text-[var(--warning-text)]">
              <div className="flex flex-wrap items-center gap-2">
                <strong>
                  {dossier.sigla_distribuidora} · {dossier.status_desenho}
                </strong>
                {dossier.status_assinatura && <span>{dossier.status_assinatura}</span>}
              </div>
              {dossier.utm && (
                <p className="font-mono text-[11px]">
                  SIRGAS 2000 · UTM {dossier.utm.fuso}
                  {dossier.utm.hemisferio[0]} · E {dossier.utm.easting.toFixed(2)} m · N{" "}
                  {dossier.utm.northing.toFixed(2)} m
                </p>
              )}
              {dossier.alertas_normativos[0] && <p>{dossier.alertas_normativos[0]}</p>}
            </section>
          )}

          {/* Resumo estruturado da fonte única (somente leitura) */}
          <div className="grid grid-cols-1 gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <p className="text-[10px] font-bold uppercase tracking-wide text-[var(--ink-muted)]">
                UC / Titular
              </p>
              <p className="font-mono font-bold text-[var(--ink)]">{dossier.uc_number || "Pendente"}</p>
              <p className="text-[11px] text-[var(--ink-muted)] truncate">{project.client_name}</p>
            </div>
            <div className="space-y-1">
              <p className="text-[10px] font-bold uppercase tracking-wide text-[var(--ink-muted)]">
                Classe / Subgrupo (separados)
              </p>
              <p className="font-semibold text-[var(--ink)]">
                Classe: {entry?.consumer_class || dossier.consumer_class || "Não informada"}
              </p>
              <p className="text-[11px] text-[var(--ink-muted)]">
                Subgrupo: {entry?.subgroup || dossier.subgroup || "Não informado"}
              </p>
            </div>
            <div className="space-y-1">
              <p className="text-[10px] font-bold uppercase tracking-wide text-[var(--ink-muted)]">
                Ligação / Fases / Proteção
              </p>
              <p className="font-semibold text-[var(--ink)]">
                {entry?.connection_type || project.connection_type} ·{" "}
                {entry?.grid_voltage || entry?.voltage_label || calc.voltage_label}
              </p>
              <p className="font-mono text-[11px] text-[var(--ink-muted)]">
                Fases: {entry?.inverter_phases || "Não declaradas"} · DJ:{" "}
                {entry?.entrance_breaker_a ? `${entry.entrance_breaker_a} A` : "Pendente"}
              </p>
            </div>
            <div className="space-y-1 flex flex-col justify-between">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wide text-[var(--ink-muted)]">
                  Potência &amp; Padrão
                </p>
                <p className="font-mono font-semibold text-[var(--ink)]">
                  P_disp: {formatNumberBR(entry?.available_power_kw ?? calc.available_power_kw, 2)} kW
                </p>
                {entry?.comparison && (
                  <p className="text-[11px] text-[var(--ink-muted)]">{entry.comparison}</p>
                )}
                {entry?.entrance_spd && (
                  <p className="text-[11px] text-[var(--ink-muted)]">DPS: {entry.entrance_spd}</p>
                )}
              </div>
              {onNavigateEtapa && (
                <button
                  type="button"
                  onClick={() => onNavigateEtapa("cliente_uc", null, "uc_number")}
                  className="mt-1 inline-flex items-center gap-1 self-start text-[11px] font-semibold text-[var(--amber-700)] hover:underline cursor-pointer"
                >
                  Editar na origem
                  <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                </button>
              )}
            </div>
          </div>

          {/* Modalidades vindas do manifesto da concessionária */}
          {dossier.available_modalities && dossier.available_modalities.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-[11px]">
              <span className="font-semibold text-[var(--ink-muted)]">Modalidades do módulo:</span>
              {dossier.available_modalities.map((mod) => (
                <Badge
                  key={mod.id}
                  variant={mod.aplicavel ? "outline" : "amber"}
                  className="text-[10px]"
                  title={mod.nota ?? undefined}
                >
                  {mod.rotulo}
                  {mod.aplicavel ? "" : " (não aplicável)"}
                </Badge>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Navegação das 4 seções somente leitura */}
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Seções da conferência avançada">
        {[
          { id: "audit" as const, label: `1. Auditoria (${dossier.checklist.length})` },
          { id: "files" as const, label: `2. Arquivos (${dossier.package_files.length})` },
          { id: "calc" as const, label: "3. Memória e Normas" },
          { id: "library" as const, label: "4. Datasheets & INMETRO" },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeSection === tab.id}
            onClick={() => setActiveSection(tab.id)}
            className={cn(
              "min-h-10 rounded-lg border px-3.5 text-xs font-bold transition-colors cursor-pointer",
              activeSection === tab.id
                ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--amber-600)]",
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* 1. AUDITORIA EM 4 GRUPOS */}
      {activeSection === "audit" && (
        <AdvancedAuditSection items={dossier.checklist} onNavigate={onNavigateEtapa} />
      )}

      {/* 2. ARQUIVOS DO DOSSIÊ */}
      {activeSection === "files" && (
        <Card className="border-[var(--border)]">
          <CardHeader className="pb-3 border-b border-[var(--border)]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Archive className="h-4 w-4 text-[var(--amber-500)]" />
                  Arquivos do Dossiê ({dossier.package_files.length} itens)
                </CardTitle>
                <CardDescription className="text-xs">
                  Baixe qualquer documento avulso ou exporte o pacote completo com os dados já salvos.
                </CardDescription>
              </div>
              <Badge variant="emerald" className="text-[10px]">
                <FileCheck2 className="h-3 w-3 mr-1" />
                Nomenclatura padrão
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            <div className="divide-y divide-[var(--border)]">
              {dossier.package_files.map((item) => {
                const dl = getDirectDownloadMeta(dossier, item.filename);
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
                          disabled={blocked || downloadingKey !== null}
                          onClick={() => void handleDownloadSingleDoc(dl.key, dl.label)}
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

      {/* 3. MEMÓRIA DE CÁLCULO & NORMAS FILTRADAS */}
      {activeSection === "calc" && (
        <div className="space-y-5">
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="flex items-center gap-2 text-base">
                <Zap className="h-4 w-4 text-[var(--amber-500)]" />
                Memória de Cálculo (NBR 16690 / NBR 5410)
              </CardTitle>
              <CardDescription className="text-xs">
                Resumo somente leitura calculado a partir da fonte única salva.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-5 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">P_disp / P_inv</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--ink)]">
                    {formatNumberBR(calc.available_power_kw, 1)} /{" "}
                    {formatNumberBR(calc.inverter_power_kw, 1)} kW
                  </p>
                </div>
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">
                    Voc,max ({calc.min_ambient_temp_c}°C)
                  </p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--ink)]">
                    {formatNumberBR(calc.voc_max_corrected_v, 1)} V
                  </p>
                </div>
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">Queda CC (ΔV%)</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--ink)]">
                    {formatNumberBR(calc.dc_voltage_drop_pct, 2)}%
                  </p>
                </div>
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
                  <p className="text-[10px] font-bold uppercase text-[var(--ink-muted)]">Queda CA (ΔV%)</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--ink)]">
                    {formatNumberBR(calc.ac_voltage_drop_pct, 2)}%
                  </p>
                </div>
              </div>
              <div className="space-y-2 text-xs">
                <p className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-3 font-mono break-all">
                  {calc.dc_formula_text}
                </p>
                <p className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-3 font-mono break-all">
                  {calc.ac_formula_text}
                </p>
              </div>
            </CardContent>
          </Card>

          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2 text-sm">
                    <Scale className="h-4 w-4 text-[var(--amber-500)]" />
                    Normas aplicáveis ({voltageLevel} · {formatNumberBR(calc.inverter_power_kw, 1)} kW)
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Filtradas por distribuidora, nível de tensão e potência do projeto.
                  </CardDescription>
                </div>
                <Button type="button" size="sm" variant="outline" onClick={() => setNormasDrawerOpen(true)}>
                  Ver biblioteca filtrada
                </Button>
              </div>
            </CardHeader>
            <CardContent className="p-4 sm:p-5 space-y-4">
              <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs text-[var(--ink)]">
                {dossier.applicable_norms.map((norm) => (
                  <li key={norm} className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--success-text)]" />
                    <span>{norm}</span>
                  </li>
                ))}
              </ul>

              {utilityNormas && utilityNormas.documentos.length > 0 && (
                <div className="divide-y divide-[var(--border)] rounded-xl border border-[var(--border)]">
                  {utilityNormas.documentos.map((doc) => {
                    const st = NORMA_STATUS_META[doc.status_verificacao];
                    const cat = NORMA_CATEGORIA_MAP[doc.categoria];
                    return (
                      <div
                        key={doc.id}
                        className="flex flex-col gap-2 p-3 sm:flex-row sm:items-center sm:justify-between text-xs"
                      >
                        <div className="min-w-0 space-y-0.5">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Badge variant="outline" className="text-[10px]">
                              {cat?.label ?? doc.categoria_label}
                            </Badge>
                            {doc.codigo_norma && (
                              <span className="font-mono text-[10.5px] font-bold text-[var(--ink)]">
                                {doc.codigo_norma}
                              </span>
                            )}
                            <Badge
                              variant="outline"
                              className={cn("text-[10px]", st?.pillClass)}
                            >
                              {doc.status_label}
                            </Badge>
                          </div>
                          <p className="font-semibold text-[var(--ink)]">{doc.titulo}</p>
                          {doc.aplicabilidade && (
                            <p className="text-[11px] text-[var(--ink-muted)]">{doc.aplicabilidade}</p>
                          )}
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          {doc.has_uploaded_file && <NormaDownloadButton doc={doc} />}
                          {doc.url_oficial && (
                            <a
                              href={doc.url_oficial}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex h-8 items-center gap-1 rounded border border-[var(--border)] px-2.5 text-[11px] font-semibold text-[var(--ink)] hover:border-[var(--amber-600)]"
                            >
                              Fonte
                              <ExternalLink className="h-3 w-3" aria-hidden="true" />
                            </a>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* 4. DATASHEETS & INMETRO (SOMENTE LEITURA) */}
      {activeSection === "library" && (
        <Card id="equipment-inmetro-library-card" className="border-[var(--border)]">
          <CardHeader className="pb-3 border-b border-[var(--border)]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2 text-base">
                  <BookOpenCheck className="h-4 w-4 text-[var(--success-text)]" />
                  Datasheets e Certificados INMETRO (somente leitura)
                </CardTitle>
                <CardDescription className="text-xs">
                  Para trocar equipamentos ou enviar registros oficiais faltantes, edite na etapa de origem.
                </CardDescription>
              </div>
              {onNavigateEtapa && (
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => onNavigateEtapa("equipamentos")}
                  >
                    Trocar equipamentos
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => onNavigateEtapa("documentos_concessionaria", null)}
                  >
                    Anexos da distribuidora
                  </Button>
                </div>
              )}
            </div>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 p-4 sm:grid-cols-2 sm:p-5">
            <LinkedEquipmentCard
              label="Módulo fotovoltaico"
              doc={dossier.linked_module_doc}
              expectedModel={calc.module_model}
              onPreview={(doc, tab) => {
                setPreviewInitialTab(tab);
                setDatasheetPreview(equipmentDocToPreviewTarget(doc));
              }}
            />
            <LinkedEquipmentCard
              label="Inversor fotovoltaico"
              doc={dossier.linked_inverter_doc}
              expectedModel={project.inverter_model || ""}
              onPreview={(doc, tab) => {
                setPreviewInitialTab(tab);
                setDatasheetPreview(equipmentDocToPreviewTarget(doc));
              }}
            />
            <div className="sm:col-span-2 flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-3 text-xs text-[var(--ink-muted)]">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" aria-hidden="true" />
              <span>
                Os certificados INMETRO pré-cadastrados na biblioteca servem apenas como referência de estudo até validação com o extrato oficial do portal registro.inmetro.gov.br.
              </span>
            </div>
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
        nivelTensao={voltageLevel}
        potenciaKw={calc.inverter_power_kw}
        onClose={() => setNormasDrawerOpen(false)}
      />
    </div>
  );
}
