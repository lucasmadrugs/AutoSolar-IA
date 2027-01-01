"use client";

import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Compass,
  Download,
  ExternalLink,
  FileCheck2,
  Layers,
  Loader2,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import {
  downloadLibraryDiagramTemplateDxf,
  previewLibraryDiagramTemplate,
} from "@/lib/api";
import type {
  OfficialDiagramDocument,
  SheetFormat,
  UnifilarMode,
  UnifilarPreview,
} from "@/lib/types";
import { cn } from "@/lib/utils";

export interface DiagramPreviewTarget {
  utilityKey: string;
  utilityName: string;
  initialMode: UnifilarMode;
  initialSheet?: SheetFormat;
  isUniversal?: boolean;
  officialDocuments?: OfficialDiagramDocument[];
}

interface DiagramTemplatePreviewModalProps {
  target: DiagramPreviewTarget | null;
  onClose: () => void;
}

const MODE_OPTIONS: { id: UnifilarMode; label: string; short: string }[] = [
  { id: "simplified", label: "Unifilar Simplificado", short: "Simplificado" },
  { id: "complete", label: "Unifilar Completo (NBR 16690)", short: "Unifilar Completo" },
  { id: "multifilar", label: "Multifilar Completo (CC + CA + PE)", short: "Multifilar" },
];

export function DiagramTemplatePreviewModal({
  target,
  onClose,
}: DiagramTemplatePreviewModalProps) {
  const targetId = target ? `${target.utilityKey}::${target.initialMode}` : "";

  const [overrideState, setOverrideState] = useState<{
    targetId: string;
    mode: UnifilarMode;
    sheet: SheetFormat;
    zoom: number;
  } | null>(null);

  const activeMode: UnifilarMode =
    overrideState && overrideState.targetId === targetId
      ? overrideState.mode
      : (target?.initialMode ?? "complete");

  const activeSheet: SheetFormat =
    overrideState && overrideState.targetId === targetId
      ? overrideState.sheet
      : (target?.initialSheet ?? "A3");

  const zoom: number =
    overrideState && overrideState.targetId === targetId ? overrideState.zoom : 100;

  const requestKey = target ? `${target.utilityKey}|${activeMode}|${activeSheet}` : "";

  const [previewState, setPreviewState] = useState<{
    key: string;
    data: UnifilarPreview | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  const [downloading, setDownloading] = useState(false);
  const [downloadMsg, setDownloadMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    if (!target || !requestKey) return;
    let active = true;
    previewLibraryDiagramTemplate({
      utility: target.utilityKey,
      mode: activeMode,
      sheetFormat: activeSheet,
      includeStringBox: true,
    })
      .then((res) => {
        if (active) {
          setPreviewState({ key: requestKey, data: res, error: null });
        }
      })
      .catch((err) => {
        if (active) {
          setPreviewState({
            key: requestKey,
            data: null,
            error: err instanceof Error ? err.message : "Erro ao renderizar prévia do diagrama.",
          });
        }
      });
    return () => {
      active = false;
    };
  }, [target, requestKey, activeMode, activeSheet]);

  const loading = previewState.key !== requestKey;
  const preview = previewState.key === requestKey ? previewState.data : null;
  const error = previewState.key === requestKey ? previewState.error : null;

  const updateControls = (patch: Partial<{ mode: UnifilarMode; sheet: SheetFormat; zoom: number }>) => {
    setDownloadMsg(null);
    setOverrideState({
      targetId,
      mode: patch.mode ?? activeMode,
      sheet: patch.sheet ?? activeSheet,
      zoom: patch.zoom ?? zoom,
    });
  };

  const handleDownloadDxf = async () => {
    if (!target) return;
    setDownloading(true);
    setDownloadMsg(null);
    try {
      const res = await downloadLibraryDiagramTemplateDxf({
        utility: target.utilityKey,
        mode: activeMode,
        sheetFormat: activeSheet,
        includeStringBox: true,
      });
      setDownloadMsg({
        type: "success",
        text: `Arquivo ${res.filename} baixado com sucesso.`,
      });
    } catch (err) {
      setDownloadMsg({
        type: "error",
        text: err instanceof Error ? err.message : "Falha ao baixar arquivo .DXF.",
      });
    } finally {
      setDownloading(false);
    }
  };

  return (
    <Dialog
      open={Boolean(target)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      labelledBy="diagram-modal-title"
      className="w-[min(1152px,95vw)] max-h-[92dvh] p-0"
    >
      {target && (
        <div
          id="diagram-template-preview-modal"
          className="flex min-h-0 flex-1 flex-col overflow-hidden bg-[var(--surface)]"
        >
          {/* Cabeçalho */}
          <div className="flex flex-wrap items-start justify-between gap-3 bg-[var(--chrome-dark)] px-5 py-4 text-[var(--on-dark)]">
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge
                  variant={target.isUniversal ? "amber" : "emerald"}
                  className="whitespace-nowrap text-[11px]"
                >
                  <Compass className="h-3 w-3" aria-hidden="true" />
                  {target.isUniversal ? "Padrão Nacional Universal ABNT" : "Modelo Oficial Concessionária"}
                </Badge>
                {preview?.norm_code && (
                  <span className="font-mono text-[11px] text-[var(--on-dark)]/75">
                    {preview.norm_code}
                  </span>
                )}
                {preview?.requires_visible_ac_disconnect && (
                  <Badge variant="amber" className="text-[10px]">
                    Exige Seccionadora Visível CA
                  </Badge>
                )}
              </div>
              <h3
                id="diagram-modal-title"
                className="truncate font-sans text-lg font-extrabold tracking-tight text-[var(--on-dark)]"
              >
                {preview?.diagram_model_title || `${target.utilityName} — Prancha Técnica CAD`}
              </h3>
            </div>

            <button
              id="btn-close-diagram-modal"
              type="button"
              onClick={onClose}
              className="app-focus-dark -mr-1.5 -mt-1 flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-[var(--radius-pill)] bg-[var(--on-dark)]/10 text-[var(--on-dark)]/85 transition-colors hover:bg-[var(--on-dark)]/20 hover:text-[var(--on-dark)]"
              aria-label="Fechar prévia do diagrama"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

        {/* Barra de controles: Tipo de diagrama, folha A3/A4 e zoom */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface-subtle)] px-5 py-2.5">
          <div className="flex flex-wrap items-center gap-1.5">
            {MODE_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                id={`btn-modal-diagram-mode-${opt.id}`}
                type="button"
                onClick={() => updateControls({ mode: opt.id })}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                  activeMode === opt.id
                    ? "border border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                    : "bg-[var(--surface)] text-[var(--ink-muted)] border border-[var(--line)] hover:text-[var(--ink)]",
                )}
              >
                {opt.short}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Seletor A3 / A4 */}
            <div className="inline-flex rounded-lg border border-[var(--line)] bg-[var(--surface)] p-0.5 text-xs font-semibold">
              {(["A1", "A3", "A4"] as SheetFormat[]).map((fmt) => (
                <button
                  key={fmt}
                  type="button"
                  onClick={() => updateControls({ sheet: fmt })}
                  className={cn(
                    "rounded-md px-2.5 py-1 transition-colors cursor-pointer",
                    activeSheet === fmt
                      ? "bg-[var(--amber-500)] text-[var(--on-amber)] font-bold"
                      : "text-[var(--ink-muted)] hover:text-[var(--ink)]",
                  )}
                >
                  Folha {fmt}
                </button>
              ))}
            </div>

            {/* Controles de zoom */}
            <div className="inline-flex items-center gap-1 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2 py-1 text-xs font-mono text-[var(--ink)]">
              <button
                type="button"
                aria-label="Diminuir zoom"
                onClick={() => updateControls({ zoom: Math.max(70, zoom - 20) })}
                className="p-0.5 text-[var(--ink-muted)] hover:text-[var(--ink)] cursor-pointer"
              >
                <ZoomOut className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
              <span className="w-10 text-center font-bold">{zoom}%</span>
              <button
                type="button"
                aria-label="Aumentar zoom"
                onClick={() => updateControls({ zoom: Math.min(200, zoom + 20) })}
                className="p-0.5 text-[var(--ink-muted)] hover:text-[var(--ink)] cursor-pointer"
              >
                <ZoomIn className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>

        {/* Canvas vetorial SVG */}
        <div className="flex-1 overflow-auto bg-[var(--surface-subtle)] p-4">
          {loading ? (
            <div className="flex min-h-[380px] flex-col items-center justify-center gap-3 text-sm text-[var(--ink-muted)]">
              <Loader2 className="h-6 w-6 animate-spin text-[var(--amber-500)]" aria-hidden="true" />
              <span>Gerando prancha vetorial ABNT ({activeSheet})...</span>
            </div>
          ) : error ? (
            <div className="flex min-h-[320px] flex-col items-center justify-center gap-2 text-center text-sm text-[var(--danger-text)]">
              <AlertCircle className="h-6 w-6" aria-hidden="true" />
              <p className="font-semibold">{error}</p>
            </div>
          ) : preview ? (
            <div className="space-y-4">
              {preview.preview_watermark_applied && (
                <div
                  role="status"
                  className="inline-flex items-center gap-1.5 rounded-[var(--radius-stamp)] border border-[var(--amber-500)]/40 bg-[var(--amber-bg)] px-2.5 py-1 text-[11px] font-semibold text-[var(--amber-700)]"
                >
                  Prévia rasterizada com marca d&apos;água — arquivo .DXF editável disponível em projetos pagos ou com concessão DXF.
                </div>
              )}
              <div className="overflow-auto rounded-xl border border-[var(--line)] bg-[var(--surface)] p-3">
                <div
                  id="library-diagram-svg-canvas"
                  data-document-paper="true"
                  className="document-paper mx-auto transition-[width] duration-[var(--duration-quick)] ease-[var(--ease-smooth-out)] motion-reduce:transition-none [&_img]:h-auto [&_img]:w-full"
                  style={{ width: `${zoom}%`, minWidth: "640px" }}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={
                      preview.svg_preview.startsWith("data:image/")
                        ? preview.svg_preview
                        : `data:image/svg+xml;charset=utf-8,${encodeURIComponent(preview.svg_preview)}`
                    }
                    alt={`Prévia do modelo ${preview.diagram_model_title}`}
                    className="block h-auto w-full select-none"
                    draggable={false}
                  />
                </div>
              </div>

              {/* Faixa compacta de layers CAD e notas normativas */}
              <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5">
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[var(--ink)]">
                    <Layers className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
                    7 Layers CAD Normativos ({preview.dxf_entity_count} entidades vetoriais)
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {preview.layers.map((layer) => (
                      <span
                        key={layer.name}
                        className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] px-2 py-0.5 text-[11px] font-mono text-[var(--ink)]"
                        title={layer.description}
                      >
                        <span
                          className="h-2 w-2 rounded-full shrink-0"
                          style={{ backgroundColor: layer.color_hex }}
                        />
                        {layer.name}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5">
                  <p className="mb-1.5 text-xs font-bold uppercase tracking-wider text-[var(--ink)]">
                    Carimbo e Notas Obrigatórias ({preview.title_block.stamp_layout})
                  </p>
                  <ul className="space-y-1 text-[11px] leading-relaxed text-[var(--ink-muted)]">
                    {preview.mandatory_notes.slice(0, 3).map((note, idx) => (
                      <li key={idx} className="truncate" title={note}>
                        {note}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {target.officialDocuments && target.officialDocuments.length > 0 && (
                <div className="rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)]/50 p-3.5">
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[var(--success-text)]">
                    <FileCheck2 className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
                    Modelos e Normas Oficiais Disponibilizados pela {target.utilityName} ({target.officialDocuments.length})
                  </p>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {target.officialDocuments.map((doc) => (
                      <a
                        key={doc.doc_id}
                        href={doc.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-start justify-between gap-2 rounded-lg border border-[var(--success-border)] bg-[var(--surface)] px-3 py-2 text-left transition-colors hover:border-[var(--success)] hover:bg-[var(--success-bg)]/40"
                      >
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="rounded bg-[var(--success-bg)] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[var(--success-text)]">
                              {doc.file_format}
                            </span>
                            <span className="text-[10px] font-semibold text-[var(--ink-muted)]">
                              {doc.doc_type_label}
                            </span>
                          </div>
                          <p className="mt-0.5 line-clamp-1 text-xs font-bold text-[var(--ink)]">
                            {doc.title}
                          </p>
                          <p className="line-clamp-1 text-[11px] text-[var(--ink-muted)]">
                            {doc.includes_drawings}
                          </p>
                        </div>
                        <ExternalLink className="mt-1 h-3.5 w-3.5 shrink-0 text-[var(--success-text)]" aria-hidden="true" />
                      </a>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : null}
        </div>

        {/* Rodapé */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] bg-[var(--surface)] px-5 py-3">
          <div className="text-xs text-[var(--ink-muted)]">
            {downloadMsg ? (
              <span
                role={downloadMsg.type === "error" ? "alert" : "status"}
                className={cn(
                  "inline-flex items-center gap-1.5 font-semibold",
                  downloadMsg.type === "success"
                    ? "text-[var(--success-text)]"
                    : "text-[var(--danger-text)]",
                )}
              >
                {downloadMsg.type === "success" ? (
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                ) : (
                  <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                )}
                {downloadMsg.text}
              </span>
            ) : (
              <span>
                Prancha de referência (5,85 kWp · 10×585W). Download .DXF editável disponível em projetos pagos ou com concessão DXF.
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Button
              id="btn-modal-download-dxf"
              variant="default"
              size="sm"
              onClick={handleDownloadDxf}
              disabled={downloading || loading}
            >
              {downloading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              Baixar .DXF ({activeSheet})
            </Button>
            <Button variant="outline" size="sm" onClick={onClose}>
              Fechar
            </Button>
          </div>
        </div>
      </div>
      )}
    </Dialog>
  );
}
