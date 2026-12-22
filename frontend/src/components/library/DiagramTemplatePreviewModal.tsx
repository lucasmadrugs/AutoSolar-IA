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
  const [downloadMsg, setDownloadMsg] = useState<string | null>(null);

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

  useEffect(() => {
    if (!target) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [target, onClose]);

  if (!target) return null;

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
    setDownloading(true);
    setDownloadMsg(null);
    try {
      const res = await downloadLibraryDiagramTemplateDxf({
        utility: target.utilityKey,
        mode: activeMode,
        sheetFormat: activeSheet,
        includeStringBox: true,
      });
      setDownloadMsg(`Arquivo ${res.filename} baixado com sucesso.`);
    } catch (err) {
      setDownloadMsg(err instanceof Error ? err.message : "Falha ao baixar arquivo .DXF.");
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div
      id="diagram-template-preview-modal"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-3 sm:p-5 backdrop-blur-xs"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="flex max-h-[92vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border border-[#CBD5E1] bg-white shadow-2xl">
        {/* Cabeçalho */}
        <div className="flex flex-wrap items-start justify-between gap-3 bg-[#11182B] px-5 py-4 text-white">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge
                variant={target.isUniversal ? "amber" : "emerald"}
                className="text-[11px] whitespace-nowrap"
              >
                <Compass className="h-3 w-3" />
                {target.isUniversal ? "Padrão Nacional Universal ABNT" : "Modelo Oficial Concessionária"}
              </Badge>
              {preview?.norm_code && (
                <span className="font-mono text-[11px] text-slate-300">
                  {preview.norm_code}
                </span>
              )}
              {preview?.requires_visible_ac_disconnect && (
                <Badge variant="amber" className="text-[10px]">
                  Exige Seccionadora Visível CA
                </Badge>
              )}
            </div>
            <h3 className="font-display text-lg font-extrabold tracking-tight text-white truncate">
              {preview?.diagram_model_title || `${target.utilityName} — Prancha Técnica CAD`}
            </h3>
          </div>

          <button
            id="btn-close-diagram-modal"
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/10 text-slate-200 hover:bg-white/20 hover:text-white transition-colors cursor-pointer"
            aria-label="Fechar prévia do diagrama"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Barra de controles: Tipo de diagrama, folha A3/A4 e zoom */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2E8F0] bg-[#F8FAFC] px-5 py-2.5">
          <div className="flex flex-wrap items-center gap-1.5">
            {MODE_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                id={`btn-modal-diagram-mode-${opt.id}`}
                type="button"
                onClick={() => updateControls({ mode: opt.id })}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs font-bold transition-all cursor-pointer",
                  activeMode === opt.id
                    ? "bg-[#11182B] text-white shadow-xs"
                    : "bg-white text-[#475569] border border-[#CBD5E1] hover:text-[#11182B]",
                )}
              >
                {opt.short}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Seletor A3 / A4 */}
            <div className="inline-flex rounded-lg border border-[#CBD5E1] bg-white p-0.5 text-xs font-semibold">
              {(["A1", "A3", "A4"] as SheetFormat[]).map((fmt) => (
                <button
                  key={fmt}
                  type="button"
                  onClick={() => updateControls({ sheet: fmt })}
                  className={cn(
                    "rounded-md px-2.5 py-1 transition-colors cursor-pointer",
                    activeSheet === fmt
                      ? "bg-[#F5A114] text-[#11182B] font-bold"
                      : "text-[#475569] hover:text-[#11182B]",
                  )}
                >
                  Folha {fmt}
                </button>
              ))}
            </div>

            {/* Controles de zoom */}
            <div className="inline-flex items-center gap-1 rounded-lg border border-[#CBD5E1] bg-white px-2 py-1 text-xs font-mono text-[#334155]">
              <button
                type="button"
                aria-label="Diminuir zoom"
                onClick={() => updateControls({ zoom: Math.max(70, zoom - 20) })}
                className="p-0.5 text-[#475569] hover:text-[#11182B] cursor-pointer"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="w-10 text-center font-bold">{zoom}%</span>
              <button
                type="button"
                aria-label="Aumentar zoom"
                onClick={() => updateControls({ zoom: Math.min(200, zoom + 20) })}
                className="p-0.5 text-[#475569] hover:text-[#11182B] cursor-pointer"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>

        {/* Canvas vetorial SVG */}
        <div className="flex-1 overflow-auto bg-[#EEF2F6] p-4">
          {loading ? (
            <div className="flex min-h-[380px] flex-col items-center justify-center gap-3 text-sm text-[#475569]">
              <Loader2 className="h-6 w-6 animate-spin text-[#F5A114]" />
              <span>Gerando prancha vetorial ABNT ({activeSheet})...</span>
            </div>
          ) : error ? (
            <div className="flex min-h-[320px] flex-col items-center justify-center gap-2 text-center text-sm text-rose-700">
              <AlertCircle className="h-6 w-6" />
              <p className="font-semibold">{error}</p>
            </div>
          ) : preview ? (
            <div className="space-y-4">
              <div className="overflow-auto rounded-xl border border-[#CBD5E1] bg-white p-3 shadow-xs">
                <div
                  id="library-diagram-svg-canvas"
                  className="mx-auto transition-all duration-150"
                  style={{ width: `${zoom}%`, minWidth: "640px" }}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(preview.svg_preview)}`}
                    alt={`Prévia do modelo ${preview.diagram_model_title}`}
                    className="block h-auto w-full select-none"
                    draggable={false}
                  />
                </div>
              </div>

              {/* Faixa compacta de layers CAD e notas normativas */}
              <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                <div className="rounded-xl border border-[#E2E8F0] bg-white p-3.5">
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#11182B]">
                    <Layers className="h-3.5 w-3.5 text-[#F5A114]" />
                    7 Layers CAD Normativos ({preview.dxf_entity_count} entidades vetoriais)
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {preview.layers.map((layer) => (
                      <span
                        key={layer.name}
                        className="inline-flex items-center gap-1.5 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-0.5 text-[11px] font-mono text-[#334155]"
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

                <div className="rounded-xl border border-[#E2E8F0] bg-white p-3.5">
                  <p className="mb-1.5 text-xs font-bold uppercase tracking-wider text-[#11182B]">
                    Carimbo e Notas Obrigatórias ({preview.title_block.stamp_layout})
                  </p>
                  <ul className="space-y-1 text-[11px] leading-relaxed text-[#475569]">
                    {preview.mandatory_notes.slice(0, 3).map((note, idx) => (
                      <li key={idx} className="truncate" title={note}>
                        {note}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {target.officialDocuments && target.officialDocuments.length > 0 && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3.5">
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-emerald-900">
                    <FileCheck2 className="h-3.5 w-3.5 text-emerald-700" />
                    Modelos e Normas Oficiais Disponibilizados pela {target.utilityName} ({target.officialDocuments.length})
                  </p>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {target.officialDocuments.map((doc) => (
                      <a
                        key={doc.doc_id}
                        href={doc.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-start justify-between gap-2 rounded-lg border border-emerald-200/80 bg-white px-3 py-2 text-left transition-colors hover:border-emerald-400 hover:bg-emerald-50/40"
                      >
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="rounded bg-emerald-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-emerald-800">
                              {doc.file_format}
                            </span>
                            <span className="text-[10px] font-semibold text-[#64748B]">
                              {doc.doc_type_label}
                            </span>
                          </div>
                          <p className="mt-0.5 line-clamp-1 text-xs font-bold text-[#11182B]">
                            {doc.title}
                          </p>
                          <p className="line-clamp-1 text-[11px] text-[#64748B]">
                            {doc.includes_drawings}
                          </p>
                        </div>
                        <ExternalLink className="mt-1 h-3.5 w-3.5 shrink-0 text-emerald-700" />
                      </a>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : null}
        </div>

        {/* Rodapé */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E8F0] bg-white px-5 py-3">
          <div className="text-xs text-[#64748B]">
            {downloadMsg ? (
              <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" />
                {downloadMsg}
              </span>
            ) : (
              <span>
                Prancha de referência (5,85 kWp · 10×585W) já personalizada com seu Perfil Técnico.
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
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Download className="h-3.5 w-3.5" />
              )}
              Baixar .DXF ({activeSheet})
            </Button>
            <Button variant="outline" size="sm" onClick={onClose}>
              Fechar
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
