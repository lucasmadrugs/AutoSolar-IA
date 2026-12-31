"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Download,
  FileCode2,
  GitBranch,
  Image as ImageIcon,
  Layers,
  Loader2,
  PencilRuler,
  Search,
  ShieldAlert,
  Sparkles,
} from "lucide-react";

import dynamic from "next/dynamic";
import { DiagramViewport } from "./DiagramViewport";
import { PreviewWatermarkOverlay } from "@/components/project/PreviewWatermarkOverlay";
import { previewMap } from "@/lib/diagramView";
import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";

const DiagramBoard = dynamic(
  () => import("./DiagramBoard").then((mod) => mod.DiagramBoard),
  { ssr: false },
);
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  downloadUnifilarDxf,
  downloadUnifilarPdf,
  downloadUnifilarSvg,
  getDiagramModelsLibrary,
  previewUnifilarCad,
} from "@/lib/api";
import type {
  DiagramLibraryResponse,
  DiagramModelTemplate,
  Project,
  SheetFormat,
  UnifilarMode,
  UnifilarPreview,
  UtilityCompany,
} from "@/lib/types";
import { cn } from "@/lib/utils";

import type { ProjectAutosaveCoordinator } from "@/hooks/useProjectAutosave";

interface UnifilarCadTabProps {
  project: Project;
  guidedMode?: boolean;
  onArtifactGenerated?: () => void;
  coordinator?: ProjectAutosaveCoordinator | null;
  onReloadProject?: () => Promise<void>;
}

export function UnifilarCadTab({
  project,
  guidedMode = false,
  onArtifactGenerated,
  coordinator = null,
  onReloadProject,
}: UnifilarCadTabProps) {
  const [mode, setMode] = useState<UnifilarMode>("complete");
  const [sheetFormat, setSheetFormat] = useState<SheetFormat>();
  const [orientation, setOrientation] = useState<"paisagem" | "retrato">("paisagem");
  const [editing, setEditing] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [utilityOverride, setUtilityOverride] = useState<UtilityCompany | null>(null);
  const utilityRule: UtilityCompany = utilityOverride ?? project.utility_company;
  const [manualBox, setIncludeStringBox] = useState(true);
  const bom = project.sizing_details.bom;
  const includeStringBox = bom ? bom.values.topology === "String Box CC externa" : manualBox;
  const options = useMemo(() => ({
    mode,
    sheet_format: sheetFormat,
    utility_override: utilityRule || null,
    include_string_box: includeStringBox,
    orientacao: orientation,
  }), [mode, sheetFormat, utilityRule, includeStringBox, orientation]);

  const [preview, setPreview] = useState<UnifilarPreview | null>(null);
  const [displayedOptions, setDisplayedOptions] = useState<typeof options>();
  const [fetching, setLoading] = useState<boolean>(true);
  const loading = fetching || options !== displayedOptions;
  const map = preview && !loading ? previewMap(preview, options, project.id) : null;
  const [downloadingPdf, setDownloadingPdf] = useState<boolean>(false);
  const [downloadingDxf, setDownloadingDxf] = useState<boolean>(false);
  const [downloadingSvg, setDownloadingSvg] = useState<boolean>(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  // Inspetor organizado em 3 sub-abas abaixo do desenho
  const [activeInspector, setActiveInspector] = useState<"rules" | "layers" | "library">("rules");

  // Biblioteca de Modelos Unifilares e Multifilares (ABNT + Concessionárias)
  const [libraryScope, setLibraryScope] = useState<"current" | "all">("current");
  const [libraryTypeFilter, setLibraryTypeFilter] = useState<UnifilarMode | "ALL">("ALL");
  const [librarySearch, setLibrarySearch] = useState<string>("");
  const [libraryData, setLibraryData] = useState<DiagramLibraryResponse | null>(null);
  const [libraryLoading, setLibraryLoading] = useState<boolean>(false);
  const editTriggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const data = await previewUnifilarCad(project.id, options);
        if (!cancelled) {
          setPreview(data);
          setDisplayedOptions(options);
        }
      } catch (err) {
        if (!cancelled) {
          setPreview(null);
          setFeedback({
            type: "error",
            text: err instanceof Error ? err.message : "Erro ao gerar pré-visualização CAD.",
          });
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 140);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [project.id, options, refresh]);

  useEffect(() => {
    const handleUpdated = () => setRefresh((v) => v + 1);
    window.addEventListener("autosolar:entitlement-updated", handleUpdated);
    return () => window.removeEventListener("autosolar:entitlement-updated", handleUpdated);
  }, []);

  // Carrega a Biblioteca de Modelos Unifilares/Multifilares quando o usuário acessa a sub-aba Biblioteca
  useEffect(() => {
    if (activeInspector !== "library") return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      setLibraryLoading(true);
      try {
        const res = await getDiagramModelsLibrary({
          utility: libraryScope === "current" ? utilityRule : "ALL",
          diagramType: libraryTypeFilter,
          q: librarySearch.trim() || undefined,
        });
        if (!cancelled) {
          setLibraryData(res);
        }
      } catch {
        // mantém última biblioteca carregada
      } finally {
        if (!cancelled) setLibraryLoading(false);
      }
    }, 140);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [activeInspector, libraryScope, libraryTypeFilter, librarySearch, utilityRule]);

  function handleApplyLibraryModel(model: DiagramModelTemplate) {
    setUtilityOverride(model.utility_key);
    setMode(model.diagram_type);
    setSheetFormat(model.sheet_format);
    setFeedback({
      type: "success",
      text: `Modelo "${model.title}" aplicado ao motor CAD (${model.norm_reference}).`,
    });
  }

  async function handleDownloadPdf() {
    setDownloadingPdf(true);
    setFeedback(null);
    try {
      const res = await downloadUnifilarPdf(project.id, project.code, options);
      onArtifactGenerated?.();
      setFeedback({
        type: "success",
        text: `Diagrama em PDF gerado e baixado (${res.filename} · ${(res.size / 1024).toFixed(1)} KB).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao baixar diagrama em PDF.",
      });
    } finally {
      setDownloadingPdf(false);
    }
  }

  async function handleDownloadDxf() {
    setDownloadingDxf(true);
    setFeedback(null);
    try {
      const res = await downloadUnifilarDxf(project.id, project.code, options);
      onArtifactGenerated?.();
      setFeedback({
        type: "success",
        text: `Arquivo CAD nativo gerado e baixado (${res.filename} · ${(res.size / 1024).toFixed(1)} KB) — compatível com AutoCAD, ZWCAD e LibreCAD.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao baixar arquivo .DXF.",
      });
    } finally {
      setDownloadingDxf(false);
    }
  }

  async function handleDownloadSvg() {
    setDownloadingSvg(true);
    setFeedback(null);
    try {
      const res = await downloadUnifilarSvg(project.id, project.code, options);
      onArtifactGenerated?.();
      setFeedback({
        type: "success",
        text: `Renderização vetorial baixada (${res.filename} · ${(res.size / 1024).toFixed(1)} KB).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao baixar imagem SVG.",
      });
    } finally {
      setDownloadingSvg(false);
    }
  }

  const inspectorTabs: Array<{ id: "rules" | "layers" | "library"; label: string; icon: typeof ShieldAlert }> = [
    { id: "rules", label: "1. Regras & Carimbo", icon: ShieldAlert },
    { id: "layers", label: "2. Camadas .DXF & Strings", icon: Layers },
    { id: "library", label: "3. Biblioteca de Modelos", icon: BookOpen },
  ];

  function closeEditor() {
    setEditing(false);
    window.requestAnimationFrame(() => editTriggerRef.current?.focus());
  }

  return (
    <div className="space-y-5">
      {feedback && (
        <div
          id="cad-feedback-banner"
          role={feedback.type === "error" ? "alert" : "status"}
          className={cn(
            "flex items-center gap-2.5 rounded-xl border px-4 py-3 text-xs sm:text-sm font-medium",
            feedback.type === "success"
              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
              : "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
          )}
        >
          {feedback.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--success-text)]" aria-hidden="true" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0 text-[var(--danger)]" aria-hidden="true" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* 1. Barra de Controle Paramétrico CAD */}
      <Card className="border-[var(--border)]">
        <CardContent className="p-4 sm:p-5 space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3 min-w-0">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--chrome-dark)] text-[var(--amber-400)]">
                <FileCode2 className="h-5 w-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-sans text-base sm:text-lg font-extrabold text-[var(--ink)]">
                    Diagramas CAD Unifilar &amp; Multifilar
                  </h2>
                  {preview && (
                    <Badge variant="navy" className="font-mono text-[10px]">
                      {preview.norm_code}
                    </Badge>
                  )}
                  {loading && (
                    <Badge role="status" aria-live="polite" variant="amber" className="text-[10px]">
                      <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
                      Renderizando...
                    </Badge>
                  )}
                </div>
                {!guidedMode && preview && (preview.bloqueios_exportacao.length > 0 || preview.status_desenho !== "validação pendente") && (
                  <div className="my-2 space-y-1 text-xs leading-5">
                    <p className="font-semibold text-[var(--warning-text)]">{preview.status_desenho}</p>
                    {preview.bloqueios_exportacao.map(reason => <p className="text-[var(--danger-text)]" key={reason}>{reason}</p>)}
                    <p className="text-[var(--warning-text)]">{preview.pendencias_entrada.join(" ")}</p>
                  </div>
                )}
                <p className="text-xs text-[var(--ink-muted)]">
                  No projeto grátis, diagramas e documentos saem somente em PDF; <span className="font-mono">.DXF</span>, <span className="font-mono">.SVG</span>, Excel do memorial e modelos editáveis nos projetos pagos ou mediante concessão do suporte.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button
                id="btn-download-cad-pdf"
                type="button"
                size="sm"
                disabled={downloadingPdf || loading || !preview || !!preview.bloqueios_exportacao.length}
                onClick={handleDownloadPdf}
                className="font-bold"
              >
                {downloadingPdf ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Gerando PDF...
                  </>
                ) : (
                  <>
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    Baixar PDF
                  </>
                )}
              </Button>
              <Button
                id="btn-download-cad-svg"
                type="button"
                variant="outline"
                size="sm"
                title="Disponível em projetos pagos ou com concessão DXF"
                disabled={downloadingSvg || loading || !preview || !!preview.bloqueios_exportacao.length}
                onClick={handleDownloadSvg}
              >
                {downloadingSvg ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <ImageIcon className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                Baixar SVG
              </Button>
              <Button
                id="btn-download-cad-dxf"
                type="button"
                variant="outline"
                size="sm"
                title="Disponível em projetos pagos ou com concessão DXF"
                disabled={downloadingDxf || loading || !preview || !!preview.bloqueios_exportacao.length}
                onClick={handleDownloadDxf}
              >
                {downloadingDxf ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Gerando .DXF...
                  </>
                ) : (
                  <>
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    Baixar .DXF (AutoCAD)
                  </>
                )}
              </Button>
            </div>
          </div>

          {/* Seletor Limpo dos 3 Tipos de Diagrama */}
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            <button
              id="btn-cad-mode-simplified"
              type="button"
              aria-pressed={mode === "simplified"}
              onClick={() => setMode("simplified")}
              className={cn(
                "app-focus rounded-xl border p-3 text-left transition-colors duration-[var(--duration-quick)] cursor-pointer",
                mode === "simplified"
                  ? "border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                  : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)] hover:border-[var(--amber-500)] hover:bg-[var(--surface)]",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-extrabold">1 · Unifilar Simplificado</span>
                {mode === "simplified" && (
                  <span className="rounded bg-[var(--amber-500)] px-1.5 py-0.5 text-[9.5px] font-extrabold text-[var(--on-amber)]">
                    ATIVO
                  </span>
                )}
              </div>
              <p className={cn("mt-1 text-[11px] leading-snug", mode === "simplified" ? "text-[var(--active-fg)]/80" : "text-[var(--ink-muted)]")}>
                Fluxo rápido: Arranjo FV → Inversor → QGBT → Medidor → Rede.
              </p>
            </button>

            <button
              id="btn-cad-mode-complete"
              type="button"
              aria-pressed={mode === "complete"}
              onClick={() => setMode("complete")}
              className={cn(
                "app-focus rounded-xl border p-3 text-left transition-colors duration-[var(--duration-quick)] cursor-pointer",
                mode === "complete"
                  ? "border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                  : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)] hover:border-[var(--amber-500)] hover:bg-[var(--surface)]",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-extrabold">2 · Unifilar Completo</span>
                {mode === "complete" && (
                  <span className="rounded bg-[var(--amber-500)] px-1.5 py-0.5 text-[9.5px] font-extrabold text-[var(--on-amber)]">
                    ATIVO
                  </span>
                )}
              </div>
              <p className={cn("mt-1 text-[11px] leading-snug", mode === "complete" ? "text-[var(--active-fg)]/80" : "text-[var(--ink-muted)]")}>
                NBR 16690: Strings/MPPT, String Box CC, Proteções CA e Malha PE.
              </p>
            </button>

            <button
              id="btn-cad-mode-multifilar"
              type="button"
              aria-pressed={mode === "multifilar"}
              onClick={() => setMode("multifilar")}
              className={cn(
                "app-focus rounded-xl border p-3 text-left transition-colors duration-[var(--duration-quick)] cursor-pointer",
                mode === "multifilar"
                  ? "border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                  : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)] hover:border-[var(--amber-500)] hover:bg-[var(--surface)]",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1 text-xs font-extrabold">
                  <GitBranch className="h-3.5 w-3.5 text-[var(--amber-400)]" aria-hidden="true" />
                  3 · Multifilar
                </span>
                {mode === "multifilar" ? (
                  <span className="rounded bg-[var(--amber-500)] px-1.5 py-0.5 text-[9.5px] font-extrabold text-[var(--on-amber)]">
                    ATIVO
                  </span>
                ) : (
                  <span className="rounded bg-[var(--success-bg)] px-1.5 py-0.5 text-[9px] font-extrabold text-[var(--success-text)]">
                    NBR 5410
                  </span>
                )}
              </div>
              <p className={cn("mt-1 text-[11px] leading-snug", mode === "multifilar" ? "text-[var(--active-fg)]/80" : "text-[var(--ink-muted)]")}>
                Fios individuais: +CC / -CC / PE, fases L1/L2/L3, Neutro e BEP.
              </p>
            </button>
          </div>

          {/* Parâmetros da Prancha */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4 pt-1">
            <div className="space-y-1">
              <Label htmlFor="cad-utility-search" className="text-xs">
                Concessionária &amp; Carimbo
              </Label>
              <UtilitySearchCombobox
                id="cad-utility-search"
                value={utilityRule}
                highlightUtilityKey={project.utility_company}
                compact
                onChange={(nextKey, detail) => { setUtilityOverride(nextKey); setSheetFormat(detail?.default_sheet); }}
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="cad-sheet-format" className="text-xs">
                Formato ABNT
              </Label>
              <Select
                id="cad-sheet-format"
                value={sheetFormat ?? preview?.sheet_format ?? ""}
                onChange={(e) => setSheetFormat(e.target.value as SheetFormat)}
                className="h-9 text-xs"
              >
                <option disabled value="">Automático</option>
                <option value="A1">Folha A1 (841 × 594 mm)</option>
                <option value="A2">Folha A2 (594 × 420 mm)</option>
                <option value="A3">Folha A3 (420 × 297 mm)</option>
                <option value="A4">Folha A4 (297 × 210 mm)</option>
              </Select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="cad-orientation" className="text-xs">Orientação da folha</Label>
              <Select id="cad-orientation" value={orientation} className="h-9 text-xs"
                onChange={(e) => setOrientation(e.target.value as typeof orientation)}>
                <option value="paisagem">Paisagem</option>
                <option value="retrato">Retrato</option>
              </Select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="btn-cad-toggle-stringbox" className="text-xs">Proteção CC externa do modelo base</Label>
              <button
                id="btn-cad-toggle-stringbox"
                type="button"
                aria-pressed={includeStringBox}
                aria-describedby={bom ? "cad-stringbox-reason" : undefined}
                disabled={mode === "simplified" || !!bom}
                title={bom ? "Definido na aba Equipamentos" : undefined}
                onClick={() => setIncludeStringBox((v) => !v)}
                className={cn(
                  "app-focus min-h-11 w-full rounded-lg border px-3 text-xs font-semibold text-left flex items-center justify-between transition-colors cursor-pointer disabled:opacity-50 sm:min-h-9",
                  includeStringBox
                    ? "border-[var(--success)] bg-[var(--success-bg)] text-[var(--success-text)]"
                    : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-muted)]",
                )}
              >
                <span className="truncate">String Box CC (DPS + Secc.)</span>
                <span className="font-mono font-bold shrink-0 ml-2">
                  {includeStringBox ? "SIM" : "NÃO"}
                </span>
              </button>
              {bom && (
                <span id="cad-stringbox-reason" className="sr-only">
                  Definido automaticamente na aba Equipamentos.
                </span>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      {preview?.usa_base_universal && preview.motivo_base_universal && (
        <div className="flex items-start gap-2 rounded-lg border border-[var(--warning-border,#d97706)] bg-[var(--warning-bg,#fffbeb)] px-3 py-2 text-xs text-[var(--ink)]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            <strong>Base universal de estudo.</strong> {preview.motivo_base_universal}
          </span>
        </div>
      )}

      {/* 2. Visualizador CAD Interativo (Hero em Largura Total) */}
      <Card className="overflow-hidden border-[var(--line)]">
        <div className="flex flex-wrap items-center justify-between gap-2 bg-[var(--chrome-dark)] px-4 py-2.5 text-[var(--on-dark)]">
          <div className="flex flex-wrap items-center gap-2 text-xs min-w-0">
            <span className="font-mono font-bold text-[var(--amber-400)] truncate">
              {preview?.dxf_filename || "Diagrama.dxf"}
            </span>
            {preview && (
              <>
                <span className="text-[var(--on-dark)]/60">·</span>
                <span className="text-[var(--on-dark)]/75 text-[11px]">
                  {preview.dxf_entity_count} entidades · {preview.sheet_format} · {preview.dxf_version}
                </span>
              </>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1">
            {preview?.preview_watermark_applied && <PreviewWatermarkOverlay className="mr-2" />}
            {preview?.personalizado && <span className="mr-2 text-xs text-[var(--success-border)]">Personalizado · R{preview.revisao}</span>}
            <Button ref={editTriggerRef} type="button" size="sm" id="btn-edit-diagram" className="mr-2"
              disabled={!preview || loading || project.anonimizado_lgpd}
              onClick={() => setEditing(true)}>
              <PencilRuler aria-hidden="true" /> Editar Diagrama
            </Button>
          </div>
        </div>
        <div id="cad-svg-canvas" className="h-[clamp(360px,68dvh,720px)]">
          {loading || !preview ? (
            <div role="status" aria-live="polite" className="flex h-full items-center justify-center gap-2 text-sm text-[var(--ink-muted)]">
              {fetching && <Loader2 className="size-5 animate-spin" aria-hidden="true" />}
              {fetching ? "Renderizando prancha CAD…" : "Prévia indisponível para esta prancha."}
            </div>
          ) : (
            <DiagramViewport key={map?.variante ?? "sem-mapa"} svg={preview.svg_preview}
              alt={`Prévia CAD ${preview.dxf_filename}`} zones={map?.zones ?? []}
              ratio={map?.canvas.aspect_ratio ?? (orientation === "retrato" ? 1 / Math.SQRT2 : Math.SQRT2)} />
          )}
        </div>
      </Card>

      {editing && preview && (
        <DiagramBoard
          projectId={project.id}
          filename={preview.dxf_filename}
          options={options}
          coordinator={coordinator}
          onReloadProject={onReloadProject}
          onClose={closeEditor}
          onSaved={(revision) => {
            closeEditor();
            setLoading(true);
            setRefresh((value) => value + 1);
            setFeedback({ type: "success", text: `Revisão ${revision} salva. A prévia e os downloads usam esta versão.` });
          }}
        />
      )}

      {/* 3. Inspetor Técnico em 3 Sub-Abas Limpas */}
      <div
        role="tablist"
        aria-label="Inspetor técnico do diagrama"
        className="flex flex-wrap items-center gap-1 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-1 sm:inline-flex"
        onKeyDown={(e) => {
          const idx = inspectorTabs.findIndex((t) => t.id === activeInspector);
          let nextIdx = -1;
          if (e.key === "ArrowRight") nextIdx = (idx + 1) % inspectorTabs.length;
          else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + inspectorTabs.length) % inspectorTabs.length;
          else if (e.key === "Home") nextIdx = 0;
          else if (e.key === "End") nextIdx = inspectorTabs.length - 1;
          if (nextIdx >= 0) {
            e.preventDefault();
            const next = inspectorTabs[nextIdx];
            setActiveInspector(next.id);
            document.getElementById(`subtab-cad-${next.id}`)?.focus();
          }
        }}
      >
        {inspectorTabs.map((tab) => {
          const Icon = tab.icon;
          const selected = activeInspector === tab.id;
          return (
            <button
              key={tab.id}
              id={`subtab-cad-${tab.id}`}
              role="tab"
              type="button"
              tabIndex={selected ? 0 : -1}
              aria-selected={selected}
              aria-controls={`tabpanel-cad-${tab.id}`}
              onClick={() => setActiveInspector(tab.id)}
              className={cn(
                "app-focus inline-flex min-h-11 items-center gap-1.5 whitespace-normal rounded-lg px-3 py-1.5 text-left text-xs font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer sm:min-h-9",
                selected
                  ? "border border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                  : "text-[var(--ink-muted)] hover:text-[var(--ink)]",
              )}
            >
              <Icon className={cn("h-3.5 w-3.5 shrink-0", selected && "text-[var(--amber-400)]")} aria-hidden="true" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* INSPETOR 1: REGRAS DA CONCESSIONÁRIA & CARIMBO */}
      {activeInspector === "rules" && preview && (
        <div
          id="tabpanel-cad-rules"
          role="tabpanel"
          aria-labelledby="subtab-cad-rules"
          className="grid grid-cols-1 gap-5 md:grid-cols-2"
        >
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="flex items-center gap-2 text-base">
                <ShieldAlert className="h-4 w-4 text-[var(--amber-500)]" aria-hidden="true" />
                Regras Aplicadas — {preview.utility_display_name}
              </CardTitle>
              <CardDescription className="text-xs">
                Norma {preview.norm_code} · Selo {preview.title_block.stamp_layout}
              </CardDescription>
            </CardHeader>
            <CardContent className="p-4 sm:p-5 space-y-3 text-xs">
              <div className="rounded-lg border border-[var(--amber-border)] bg-[var(--amber-bg)] p-3 text-[var(--warning-text)] font-semibold">
                {preview.warning_plaque_text}
              </div>
              <ul className="space-y-2 text-[var(--ink)] leading-relaxed">
                {preview.mandatory_notes.map((note, idx) => (
                  <li key={idx}>{note}</li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="text-base">Dados Preenchidos no Carimbo (.DXF)</CardTitle>
              <CardDescription className="text-xs">
                {preview.campos_carimbo.length ? "Campos personalizados nesta revisão." : "Selo técnico inserido automaticamente na prancha."}
              </CardDescription>
            </CardHeader>
            <CardContent className="p-4 sm:p-5 divide-y divide-[var(--border)] text-xs">
              {(preview.campos_carimbo.length ? preview.campos_carimbo : [
                ["Cliente", preview.title_block.client_name],
                ["Potência", preview.title_block.system_power_label],
                ["Concessionária", preview.title_block.utility_label],
                ["Empresa", preview.title_block.company_name],
                ["Responsável técnico", `${preview.title_block.engineer_name} (${preview.title_block.registration_number})`],
                ["Escala / Data", `${preview.title_block.scale_label} · ${preview.title_block.issue_date_br}`],
              ]).map(([label, value], index) => (
                <div key={index} className="flex justify-between gap-2 py-2">
                  <span className="text-[var(--ink-muted)]">{label}</span>
                  <span className="min-w-0 text-right font-semibold break-words">{value}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {/* INSPETOR 2: CAMADAS .DXF & STRINGS CC */}
      {activeInspector === "layers" && preview && (
        <div
          id="tabpanel-cad-layers"
          role="tabpanel"
          aria-labelledby="subtab-cad-layers"
          className="space-y-5"
        >
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3 border-b border-[var(--border)]">
              <CardTitle className="flex items-center gap-2 text-base">
                <Layers className="h-4 w-4 text-[var(--amber-500)]" aria-hidden="true" />
                Camadas (Layers) do Arquivo .DXF
              </CardTitle>
              <CardDescription className="text-xs">
                Organização padronizada pronta para edição em AutoCAD, ZWCAD e LibreCAD.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-4 sm:p-5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {preview.layers.map((layer) => (
                  <div
                    key={layer.name}
                    className="flex items-start gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-2.5"
                  >
                    <span
                      aria-hidden="true"
                      className="mt-1 h-3 w-3 shrink-0 rounded-full border border-black/15"
                      style={{ backgroundColor: layer.color_hex }}
                    />
                    <div className="min-w-0">
                      <p className="font-mono text-xs font-bold text-[var(--ink)]">{layer.name}</p>
                      <p className="text-[11px] text-[var(--ink-muted)] leading-snug">{layer.description}</p>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {(mode === "complete" || mode === "multifilar") && (
            <Card className="border-[var(--border)]">
              <CardHeader className="pb-3 border-b border-[var(--border)]">
                <CardTitle className="text-base">
                  Divisão de Strings CC por MPPT (NBR 16690)
                </CardTitle>
              </CardHeader>
              <CardContent className="p-4 sm:p-5">
                <div
                  tabIndex={0}
                  role="region"
                  aria-label="Tabela de divisão de strings CC por MPPT"
                  className="app-focus overflow-x-auto rounded"
                >
                  <table className="w-full text-left border-collapse text-xs">
                    <caption className="sr-only">Divisão de strings CC por MPPT conforme NBR 16690</caption>
                    <thead>
                      <tr className="border-b border-[var(--border)] text-[10px] font-bold uppercase text-[var(--ink-muted)]">
                        <th scope="col" className="py-2 pr-2">String / MPPT</th>
                        <th scope="col" className="py-2 px-2 text-center">Série</th>
                        <th scope="col" className="py-2 px-2 text-right">Vmpp / Voc</th>
                        <th scope="col" className="py-2 px-2 text-right">Imp</th>
                        <th scope="col" className="py-2 pl-2">Cabo CC / Proteção</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)] font-mono tabular-nums">
                      {preview.strings.map((st) => (
                        <tr key={st.string_index}>
                          <th scope="row" className="py-2.5 pr-2 font-bold text-[var(--ink)]">
                            STR {st.string_index} → MPPT {st.mppt_index}
                          </th>
                          <td className="py-2.5 px-2 text-center">{st.modules_in_series} mód.</td>
                          <td className="py-2.5 px-2 text-right">
                            {st.estimated_vmpp_v}V / {st.estimated_voc_v}V
                          </td>
                          <td className="py-2.5 px-2 text-right">{st.estimated_imp_a} A</td>
                          <td className="py-2.5 pl-2 font-sans text-[var(--ink-muted)]">
                            {st.dc_cable_spec} · {st.fuse_spec}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      {/* INSPETOR 3: BIBLIOTECA DE MODELOS ABNT + CONCESSIONÁRIAS */}
      {activeInspector === "library" && (
        <Card
          id="tabpanel-cad-library"
          role="tabpanel"
          aria-labelledby="subtab-cad-library"
          className="border-[var(--border)]"
        >
          <CardHeader id="diagram-models-library-card" className="pb-3 border-b border-[var(--border)]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle className="text-base">
                    Biblioteca de Modelos Unifilares &amp; Multifilares
                  </CardTitle>
                  {libraryData && (
                    <Badge variant="amber" className="font-mono text-[10px]">
                      {libraryData.total_utilities} distribuidoras · {libraryData.total_utilities * 3} modelos
                    </Badge>
                  )}
                </div>
                <CardDescription className="text-xs mt-0.5">
                  Modelos parametrizados das concessionárias do Brasil conforme ABNT NBR 16690, NBR 5410 e IEC 60617.
                </CardDescription>
              </div>
            </div>
          </CardHeader>

          <CardContent className="p-4 sm:p-5 space-y-4">
            {/* Filtros */}
            <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  aria-pressed={libraryScope === "current"}
                  onClick={() => setLibraryScope("current")}
                  className={cn(
                    "app-focus min-h-11 rounded-lg px-2.5 py-1.5 text-xs font-bold transition-colors cursor-pointer sm:min-h-9",
                    libraryScope === "current"
                      ? "border border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                      : "bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:text-[var(--ink)]",
                  )}
                >
                  {utilityRule} (3)
                </button>
                <button
                  id="btn-library-scope-all"
                  type="button"
                  aria-pressed={libraryScope === "all"}
                  onClick={() => setLibraryScope("all")}
                  className={cn(
                    "app-focus min-h-11 rounded-lg px-2.5 py-1.5 text-xs font-bold transition-colors cursor-pointer sm:min-h-9",
                    libraryScope === "all"
                      ? "border border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                      : "bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:text-[var(--ink)]",
                  )}
                >
                  Todo o Brasil ({libraryData?.total_utilities ?? 66})
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="relative min-w-[200px] flex-1 sm:flex-initial">
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" aria-hidden="true" />
                  <Input
                    id="diagram-library-search-input"
                    aria-label="Buscar modelo, norma ou distribuidora"
                    value={librarySearch}
                    onChange={(e) => {
                      setLibrarySearch(e.target.value);
                      if (e.target.value.trim() && libraryScope === "current") {
                        setLibraryScope("all");
                      }
                    }}
                    placeholder="Buscar modelo, norma ou distribuidora..."
                    className="min-h-11 pl-8 text-xs sm:min-h-10"
                  />
                </div>

                <Select
                  id="diagram-library-type-filter"
                  aria-label="Filtrar modelos por tipo de diagrama"
                  value={libraryTypeFilter}
                  onChange={(e) => setLibraryTypeFilter(e.target.value as UnifilarMode | "ALL")}
                  className="min-h-11 w-auto min-w-[140px] text-xs sm:min-h-10"
                >
                  <option value="ALL">Todos os Tipos</option>
                  <option value="simplified">Unifilar Simplificado</option>
                  <option value="complete">Unifilar Completo</option>
                  <option value="multifilar">Multifilar Completo</option>
                </Select>
              </div>
            </div>

            {/* Cards dos Modelos */}
            {libraryLoading && !libraryData ? (
              <div role="status" aria-live="polite" className="flex items-center justify-center gap-2 py-8 text-xs text-[var(--ink-muted)]">
                <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-500)]" aria-hidden="true" />
                Carregando biblioteca de modelos...
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 max-h-[400px] overflow-y-auto pr-1">
                {[...(libraryData?.universal_models ?? []), ...(libraryData?.models ?? []).slice(0, 24)].map((mdl) => {
                  const isActive =
                    preview?.diagram_model_id === mdl.model_id ||
                    (mdl.utility_key === utilityRule && mdl.diagram_type === mode);
                  return (
                    <div
                      key={mdl.model_id}
                      className={cn(
                        "flex flex-col justify-between rounded-xl border p-3.5 transition-colors duration-[var(--duration-quick)]",
                        isActive
                          ? "border-[var(--active-border)] bg-[var(--surface-subtle)] ring-2 ring-[var(--amber-500)]/35"
                          : "border-[var(--border)] bg-[var(--surface)] hover:border-[var(--line)]",
                      )}
                    >
                      <div className="space-y-2">
                        <div className="flex items-start justify-between gap-2">
                          <Badge
                            variant={
                              mdl.diagram_type === "multifilar"
                                ? "emerald"
                                : mdl.diagram_type === "complete"
                                  ? "navy"
                                  : "amber"
                            }
                            className="text-[10px]"
                          >
                            {mdl.diagram_type_label}
                          </Badge>
                          <span className="font-mono text-[10px] font-bold text-[var(--ink-muted)]">
                            {mdl.sheet_format} · {mdl.stamp_layout}
                          </span>
                        </div>

                        <div>
                          <h4 className="text-xs font-extrabold text-[var(--ink)] leading-snug">
                            {mdl.title}
                          </h4>
                          <p className="mt-0.5 font-mono text-[10px] text-[var(--ink-muted)]">
                            {mdl.norm_reference}
                          </p>
                        </div>

                        <p className="text-[11px] leading-relaxed text-[var(--ink-muted)]">
                          {mdl.utility_specific_notes}
                        </p>
                      </div>

                      <div className="mt-3 pt-2.5 border-t border-[var(--border)]">
                        <Button
                          type="button"
                          size="sm"
                          variant={isActive ? "navy" : "outline"}
                          className="min-h-11 w-full text-xs sm:min-h-9"
                          onClick={() => handleApplyLibraryModel(mdl)}
                        >
                          <Sparkles className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
                          {isActive ? "Modelo Ativo no CAD" : "Aplicar Modelo no CAD"}
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {libraryData && libraryData.models.length > 24 && (
              <p className="text-[11px] text-[var(--ink-muted)] text-center">
                Exibindo 24 de {libraryData.models.length} modelos — utilize a busca acima para localizar qualquer concessionária.
              </p>
            )}

            {/* Base Normativa ABNT */}
            {libraryData?.abnt_reference_standards && (
              <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
                <p className="text-[10px] font-extrabold uppercase tracking-wider text-[var(--ink-muted)] mb-2">
                  Base Normativa ABNT &amp; ANEEL Integrada
                </p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {libraryData.abnt_reference_standards.map((std) => (
                    <div
                      key={std.code}
                      className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-2"
                    >
                      <p className="font-mono text-[10px] font-extrabold text-[var(--ink)]">
                        {std.code}
                      </p>
                      <p className="mt-0.5 text-[10px] leading-snug text-[var(--ink-muted)]">{std.scope}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
