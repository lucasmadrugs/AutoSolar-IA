"use client";

import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  FileCode2,
  GitBranch,
  Image as ImageIcon,
  Layers,
  Loader2,
  Maximize2,
  Search,
  ShieldAlert,
  Sparkles,
  ZoomIn,
  ZoomOut,
} from "lucide-react";

import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  downloadUnifilarDxf,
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

interface UnifilarCadTabProps {
  project: Project;
}

export function UnifilarCadTab({ project }: UnifilarCadTabProps) {
  const [mode, setMode] = useState<UnifilarMode>("complete");
  const [sheetFormat, setSheetFormat] = useState<SheetFormat>("A3");
  const [utilityOverride, setUtilityOverride] = useState<UtilityCompany | null>(null);
  const utilityRule: UtilityCompany = utilityOverride ?? project.utility_company;
  const [includeStringBox, setIncludeStringBox] = useState<boolean>(true);
  const [zoomPct, setZoomPct] = useState<number>(100);

  const [preview, setPreview] = useState<UnifilarPreview | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [downloadingDxf, setDownloadingDxf] = useState<boolean>(false);
  const [downloadingSvg, setDownloadingSvg] = useState<boolean>(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  // Biblioteca de Modelos Unifilares e Multifilares (ABNT + Concessionárias)
  const [showLibrary, setShowLibrary] = useState<boolean>(true);
  const [libraryScope, setLibraryScope] = useState<"current" | "all">("current");
  const [libraryTypeFilter, setLibraryTypeFilter] = useState<UnifilarMode | "ALL">("ALL");
  const [librarySearch, setLibrarySearch] = useState<string>("");
  const [libraryData, setLibraryData] = useState<DiagramLibraryResponse | null>(null);
  const [libraryLoading, setLibraryLoading] = useState<boolean>(false);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const data = await previewUnifilarCad(project.id, {
          mode,
          sheet_format: sheetFormat,
          utility_override: utilityRule,
          include_string_box: includeStringBox,
        });
        if (!cancelled) {
          setPreview(data);
        }
      } catch (err) {
        if (!cancelled) {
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
  }, [project.id, mode, sheetFormat, utilityRule, includeStringBox]);

  // Carrega a Biblioteca de Modelos Unifilares/Multifilares da concessionária ou de todo o Brasil
  useEffect(() => {
    if (!showLibrary) return;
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
  }, [showLibrary, libraryScope, libraryTypeFilter, librarySearch, utilityRule]);

  function handleApplyLibraryModel(model: DiagramModelTemplate) {
    setUtilityOverride(model.utility_key);
    setMode(model.diagram_type);
    setSheetFormat(model.sheet_format);
    setFeedback({
      type: "success",
      text: `Modelo "${model.title}" aplicado ao motor CAD (${model.norm_reference}).`,
    });
  }

  async function handleDownloadDxf() {
    setDownloadingDxf(true);
    setFeedback(null);
    try {
      const res = await downloadUnifilarDxf(project.id, project.code, {
        mode,
        sheet_format: sheetFormat,
        utility_override: utilityRule,
        include_string_box: includeStringBox,
      });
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
      const res = await downloadUnifilarSvg(project.id, project.code, {
        mode,
        sheet_format: sheetFormat,
        utility_override: utilityRule,
        include_string_box: includeStringBox,
      });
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

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          id="cad-feedback-banner"
          className={cn(
            "flex items-center gap-2.5 rounded-xl border px-4 py-3 text-sm font-medium",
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

      {/* Barra de Controle Paramétrico CAD (Unifilar & Multifilar) */}
      <Card className="border-[#CBD5E1]">
        <CardHeader className="pb-4">
          <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#11182B] text-[#F5A114]">
                <FileCode2 className="h-5 w-5" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle>Gerador CAD Unifilar &amp; Multifilar (.DXF)</CardTitle>
                  {preview && (
                    <Badge variant="navy" className="font-mono">
                      {preview.norm_code}
                    </Badge>
                  )}
                  {loading && (
                    <Badge variant="amber">
                      <Loader2 className="h-3 w-3 animate-spin" />
                      Desenhando DXF...
                    </Badge>
                  )}
                </div>
                <CardDescription>
                  Desenho vetorial nativo via ezdxf (AutoCAD R2010 / ZWCAD / LibreCAD) conforme ABNT NBR 16690, NBR 5410, IEC 60617 e modelos das 66 concessionárias do Brasil.
                </CardDescription>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                id="btn-download-cad-svg"
                type="button"
                variant="outline"
                disabled={downloadingSvg || loading}
                onClick={handleDownloadSvg}
              >
                {downloadingSvg ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <ImageIcon className="h-4 w-4" />
                )}
                Baixar Prévia SVG
              </Button>
              <Button
                id="btn-download-cad-dxf"
                type="button"
                size="lg"
                disabled={downloadingDxf || loading}
                onClick={handleDownloadDxf}
              >
                {downloadingDxf ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Gerando .DXF...
                  </>
                ) : (
                  <>
                    <Download className="h-4 w-4" />
                    Baixar .DXF (AutoCAD)
                  </>
                )}
              </Button>
            </div>
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          {/* Seletor de 3 Modos: Unifilar Simplificado | Unifilar Completo | Multifilar Completo */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <button
              id="btn-cad-mode-simplified"
              type="button"
              onClick={() => setMode("simplified")}
              className={cn(
                "rounded-xl border p-3.5 text-left transition-all cursor-pointer",
                mode === "simplified"
                  ? "border-[#11182B] bg-[#11182B] text-white shadow-xs"
                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#11182B] hover:border-[#F5A114] hover:bg-white",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-extrabold uppercase tracking-wide">
                  1 · Unifilar Simplificado
                </span>
                {mode === "simplified" && (
                  <span className="rounded bg-[#F5A114] px-1.5 py-0.5 text-[10px] font-extrabold text-[#11182B]">
                    ATIVO
                  </span>
                )}
              </div>
              <p className={cn("mt-1 text-xs", mode === "simplified" ? "text-slate-300" : "text-[#64748B]")}>
                Fluxo rápido para entrada de acesso: Arranjo FV → Inversor → Disjuntor CA → QGBT → Medidor Bidirecional → Rede.
              </p>
            </button>

            <button
              id="btn-cad-mode-complete"
              type="button"
              onClick={() => setMode("complete")}
              className={cn(
                "rounded-xl border p-3.5 text-left transition-all cursor-pointer",
                mode === "complete"
                  ? "border-[#11182B] bg-[#11182B] text-white shadow-xs"
                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#11182B] hover:border-[#F5A114] hover:bg-white",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-extrabold uppercase tracking-wide">
                  2 · Unifilar Completo
                </span>
                {mode === "complete" && (
                  <span className="rounded bg-[#F5A114] px-1.5 py-0.5 text-[10px] font-extrabold text-[#11182B]">
                    ATIVO
                  </span>
                )}
              </div>
              <p className={cn("mt-1 text-xs", mode === "complete" ? "text-slate-300" : "text-[#64748B]")}>
                ABNT NBR 16690: Strings/MPPT, String Box CC (DPS + Secc.), Proteções CA, Eletrodutos e Malha PE.
              </p>
            </button>

            <button
              id="btn-cad-mode-multifilar"
              type="button"
              onClick={() => setMode("multifilar")}
              className={cn(
                "rounded-xl border p-3.5 text-left transition-all cursor-pointer",
                mode === "multifilar"
                  ? "border-[#11182B] bg-[#11182B] text-white shadow-xs"
                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#11182B] hover:border-[#F5A114] hover:bg-white",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1 text-xs font-extrabold uppercase tracking-wide">
                  <GitBranch className="h-3.5 w-3.5 text-[#F5A114]" />
                  3 · Multifilar Completo
                </span>
                {mode === "multifilar" ? (
                  <span className="rounded bg-[#F5A114] px-1.5 py-0.5 text-[10px] font-extrabold text-[#11182B]">
                    ATIVO
                  </span>
                ) : (
                  <span className="rounded bg-[#ECFDF5] px-1.5 py-0.5 text-[9px] font-extrabold text-[#047857]">
                    NBR 5410
                  </span>
                )}
              </div>
              <p className={cn("mt-1 text-xs", mode === "multifilar" ? "text-slate-300" : "text-[#64748B]")}>
                Todos os fios individuais: +CC / -CC / PE, fases L1/L2/L3, Neutro (N), polos dos disjuntores, DPS Y e BEP.
              </p>
            </button>
          </div>

          {/* Parâmetros de Norma (Pesquisável em todas as 66 Concessionárias), Folha e String Box */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="cad-utility-search">Concessionária &amp; Carimbo (Brasil)</Label>
              <UtilitySearchCombobox
                id="cad-utility-search"
                value={utilityRule}
                highlightUtilityKey={project.utility_company}
                onChange={(nextKey) => setUtilityOverride(nextKey)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="cad-sheet-format">Formato da Prancha ABNT</Label>
              <Select
                id="cad-sheet-format"
                value={sheetFormat}
                onChange={(e) => setSheetFormat(e.target.value as SheetFormat)}
              >
                <option value="A3">Folha A3 Paisagem (420 × 297 mm — Padrão)</option>
                <option value="A4">Folha A4 Paisagem (297 × 210 mm)</option>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label>Proteção CC (Completo / Multifilar)</Label>
              <button
                id="btn-cad-toggle-stringbox"
                type="button"
                disabled={mode === "simplified"}
                onClick={() => setIncludeStringBox((v) => !v)}
                className={cn(
                  "h-10 w-full rounded-lg border px-3 text-xs font-semibold text-left flex items-center justify-between transition-colors cursor-pointer disabled:opacity-50",
                  includeStringBox
                    ? "border-[#10B981] bg-[#ECFDF5] text-[#047857]"
                    : "border-[#CBD5E1] bg-white text-[#475569]",
                )}
              >
                <span>String Box CC Externa (DPS + Secc.)</span>
                <span className="font-mono font-bold">{includeStringBox ? "SIM" : "NÃO"}</span>
              </button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Visualizador CAD Interativo de Alta Resolução */}
      <Card className="overflow-hidden border-[#CBD5E1]">
        <div className="flex flex-wrap items-center justify-between gap-2 bg-[#11182B] px-4 py-3 text-white">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-mono font-bold text-[#F5A114]">
              {preview?.dxf_filename || "Diagrama.dxf"}
            </span>
            {preview && (
              <>
                <span className="text-slate-500">·</span>
                <span className="text-slate-300">
                  {preview.dxf_entity_count} entidades vetoriais · {preview.sheet_format} · {preview.dxf_version}
                </span>
              </>
            )}
          </div>

          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setZoomPct((z) => Math.max(70, z - 20))}
              className="rounded-md bg-white/10 p-1.5 text-slate-200 hover:bg-white/20 cursor-pointer"
              title="Diminuir zoom"
            >
              <ZoomOut className="h-3.5 w-3.5" />
            </button>
            <span className="min-w-[46px] text-center font-mono text-xs font-semibold text-slate-200">
              {zoomPct}%
            </span>
            <button
              type="button"
              onClick={() => setZoomPct((z) => Math.min(200, z + 20))}
              className="rounded-md bg-white/10 p-1.5 text-slate-200 hover:bg-white/20 cursor-pointer"
              title="Aumentar zoom"
            >
              <ZoomIn className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => setZoomPct(100)}
              className="ml-1 rounded-md bg-white/10 p-1.5 text-slate-200 hover:bg-white/20 cursor-pointer"
              title="Ajustar à tela"
            >
              <Maximize2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <CardContent className="p-4 bg-[#E2E8F0]/60">
          {!preview ? (
            <div className="flex items-center justify-center py-24 text-sm text-[#475569] gap-2">
              <Loader2 className="h-5 w-5 animate-spin text-[#F5A114]" />
              Renderizando prancha CAD...
            </div>
          ) : (
            <div className="overflow-auto rounded-lg border border-[#CBD5E1] bg-white shadow-sm max-h-[680px]">
              <div
                id="cad-svg-canvas"
                className="mx-auto transition-all duration-150 p-2 [&_svg]:w-full [&_svg]:h-auto [&_svg]:block"
                style={{ width: `${zoomPct}%` }}
                dangerouslySetInnerHTML={{ __html: preview.svg_preview }}
              />
            </div>
          )}
        </CardContent>
      </Card>

      {/* Biblioteca de Modelos Unifilares & Multifilares (ABNT + Todas as Concessionárias) */}
      <Card id="diagram-models-library-card" className="border-[#CBD5E1]">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-start gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#FEF3C7] text-[#B45309]">
                <BookOpen className="h-4 w-4" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle className="text-base">
                    Biblioteca de Modelos Unifilares &amp; Multifilares (ABNT + Concessionárias)
                  </CardTitle>
                  {libraryData && (
                    <Badge variant="amber" className="font-mono text-[10px]">
                      {libraryData.total_utilities} distribuidoras · {libraryData.total_utilities * 3} modelos
                    </Badge>
                  )}
                </div>
                <CardDescription>
                  Catálogo parametrizado com modelos oficiais das concessionárias brasileiras e normas ABNT NBR 16690, NBR 5410, NBR 5444 e IEC 60617.
                </CardDescription>
              </div>
            </div>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setShowLibrary((v) => !v)}
            >
              {showLibrary ? (
                <>
                  Recolher
                  <ChevronUp className="h-3.5 w-3.5" />
                </>
              ) : (
                <>
                  Abrir Biblioteca
                  <ChevronDown className="h-3.5 w-3.5" />
                </>
              )}
            </Button>
          </div>
        </CardHeader>

        {showLibrary && (
          <CardContent className="space-y-4">
            {/* Barra de Filtros da Biblioteca */}
            <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center lg:justify-between">
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setLibraryScope("current")}
                  className={cn(
                    "rounded-lg px-2.5 py-1.5 text-xs font-bold transition-colors cursor-pointer",
                    libraryScope === "current"
                      ? "bg-[#11182B] text-white"
                      : "bg-[#F1F5F9] text-[#475569] hover:text-[#11182B]",
                  )}
                >
                  Modelos de {utilityRule} (3)
                </button>
                <button
                  id="btn-library-scope-all"
                  type="button"
                  onClick={() => setLibraryScope("all")}
                  className={cn(
                    "rounded-lg px-2.5 py-1.5 text-xs font-bold transition-colors cursor-pointer",
                    libraryScope === "all"
                      ? "bg-[#11182B] text-white"
                      : "bg-[#F1F5F9] text-[#475569] hover:text-[#11182B]",
                  )}
                >
                  Todo o Brasil ({libraryData?.total_utilities ?? 66} distribuidoras)
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="relative min-w-[210px] flex-1 sm:flex-initial">
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#64748B]" />
                  <Input
                    id="diagram-library-search-input"
                    value={librarySearch}
                    onChange={(e) => {
                      setLibrarySearch(e.target.value);
                      if (e.target.value.trim() && libraryScope === "current") {
                        setLibraryScope("all");
                      }
                    }}
                    placeholder="Buscar modelo, norma ou distribuidora..."
                    className="h-8 pl-8 text-xs"
                  />
                </div>

                <Select
                  id="diagram-library-type-filter"
                  value={libraryTypeFilter}
                  onChange={(e) => setLibraryTypeFilter(e.target.value as UnifilarMode | "ALL")}
                  className="h-8 w-auto min-w-[150px] text-xs"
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
              <div className="flex items-center justify-center gap-2 py-8 text-xs text-[#64748B]">
                <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" />
                Carregando biblioteca de modelos...
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3 max-h-[380px] overflow-y-auto pr-1">
                {(libraryData?.models || []).slice(0, 24).map((mdl) => {
                  const isActive =
                    preview?.diagram_model_id === mdl.model_id ||
                    (mdl.utility_key === utilityRule && mdl.diagram_type === mode);
                  return (
                    <div
                      key={mdl.model_id}
                      className={cn(
                        "flex flex-col justify-between rounded-xl border p-3.5 transition-all",
                        isActive
                          ? "border-[#11182B] bg-[#F8FAFC] ring-2 ring-[#F5A114]/35"
                          : "border-[#E2E8F0] bg-white hover:border-[#CBD5E1]",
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
                          <span className="font-mono text-[10px] font-bold text-[#64748B]">
                            {mdl.sheet_format} · {mdl.stamp_layout}
                          </span>
                        </div>

                        <div>
                          <h4 className="text-xs font-extrabold text-[#11182B] leading-snug">
                            {mdl.title}
                          </h4>
                          <p className="mt-0.5 font-mono text-[10px] text-[#64748B]">
                            {mdl.norm_reference}
                          </p>
                        </div>

                        <p className="text-[11px] leading-relaxed text-[#475569]">
                          {mdl.utility_specific_notes}
                        </p>

                        <ul className="space-y-0.5 text-[10px] text-[#334155]">
                          {mdl.required_elements.slice(0, 4).map((el, i) => (
                            <li key={i} className="truncate">
                              • {el}
                            </li>
                          ))}
                        </ul>
                      </div>

                      <div className="mt-3 pt-2.5 border-t border-[#E2E8F0]">
                        <Button
                          type="button"
                          size="sm"
                          variant={isActive ? "navy" : "outline"}
                          className="w-full h-8 text-xs"
                          onClick={() => handleApplyLibraryModel(mdl)}
                        >
                          <Sparkles className="h-3.5 w-3.5 text-[#F5A114]" />
                          {isActive ? "Modelo Ativo no CAD" : "Aplicar Modelo no CAD"}
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {libraryData && libraryData.models.length > 24 && (
              <p className="text-[11px] text-[#64748B] text-center">
                Exibindo 24 de {libraryData.models.length} modelos — utilize a busca acima para localizar qualquer concessionária específica.
              </p>
            )}

            {/* Normas ABNT de Referência */}
            {libraryData?.abnt_reference_standards && (
              <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3">
                <p className="text-[10px] font-extrabold uppercase tracking-wider text-[#475569] mb-2">
                  Base Normativa ABNT &amp; ANEEL Integrada aos Modelos
                </p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {libraryData.abnt_reference_standards.map((std) => (
                    <div
                      key={std.code}
                      className="rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-2"
                    >
                      <p className="font-mono text-[10px] font-extrabold text-[#11182B]">
                        {std.code}
                      </p>
                      <p className="mt-0.5 text-[10px] leading-snug text-[#64748B]">
                        {std.scope}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        )}
      </Card>

      {/* Detalhamento Técnico: Layers CAD, Strings & Regras da Concessionária */}
      {preview && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          {/* Layers CAD + Divisão por Strings */}
          <div className="xl:col-span-7 space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Layers className="h-4 w-4 text-[#F5A114]" />
                  Camadas (Layers) do Arquivo .DXF
                </CardTitle>
                <CardDescription>
                  Organização padronizada pronta para edição em AutoCAD, ZWCAD e LibreCAD.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {preview.layers.map((layer) => (
                    <div
                      key={layer.name}
                      className="flex items-start gap-2.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5"
                    >
                      <span
                        className="mt-1 h-3 w-3 shrink-0 rounded-full border border-black/15"
                        style={{ backgroundColor: layer.color_hex }}
                      />
                      <div className="min-w-0">
                        <p className="font-mono text-xs font-bold text-[#11182B]">{layer.name}</p>
                        <p className="text-[11px] text-[#64748B] leading-snug">
                          {layer.description}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            {(mode === "complete" || mode === "multifilar") && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">
                    Divisão de Strings CC por MPPT (NBR 16690)
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse text-xs">
                      <thead>
                        <tr className="border-b border-[#E2E8F0] text-[10px] font-bold uppercase text-[#64748B]">
                          <th className="py-2 pr-2">String / MPPT</th>
                          <th className="py-2 px-2 text-center">Série</th>
                          <th className="py-2 px-2 text-right">Vmpp / Voc</th>
                          <th className="py-2 px-2 text-right">Imp</th>
                          <th className="py-2 pl-2">Cabo CC / Proteção</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#E2E8F0] font-mono tabular-nums">
                        {preview.strings.map((st) => (
                          <tr key={st.string_index}>
                            <td className="py-2 pr-2 font-bold text-[#11182B]">
                              STR {st.string_index} → MPPT {st.mppt_index}
                            </td>
                            <td className="py-2 px-2 text-center">{st.modules_in_series} mód.</td>
                            <td className="py-2 px-2 text-right">
                              {st.estimated_vmpp_v}V / {st.estimated_voc_v}V
                            </td>
                            <td className="py-2 px-2 text-right">{st.estimated_imp_a} A</td>
                            <td className="py-2 pl-2 font-sans text-[#475569]">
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

          {/* Carimbo Autopreenchido + Notas Obrigatórias da Concessionária */}
          <div className="xl:col-span-5 space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <ShieldAlert className="h-4 w-4 text-[#F5A114]" />
                  Regras Aplicadas — {preview.utility_display_name}
                </CardTitle>
                <CardDescription>
                  Norma {preview.norm_code} · Selo {preview.title_block.stamp_layout}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-3 text-[#92400E] font-semibold">
                  {preview.warning_plaque_text}
                </div>
                <ul className="space-y-2 text-[#334155] leading-relaxed">
                  {preview.mandatory_notes.map((note, idx) => (
                    <li key={idx}>{note}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Dados Preenchidos no Carimbo (.DXF)</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1.5 text-xs">
                <div className="flex justify-between gap-2 py-1 border-b border-[#E2E8F0]">
                  <span className="text-[#64748B]">Cliente</span>
                  <span className="font-semibold text-[#11182B] text-right">
                    {preview.title_block.client_name}
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1 border-b border-[#E2E8F0]">
                  <span className="text-[#64748B]">Potência</span>
                  <span className="font-mono font-bold text-[#11182B] text-right">
                    {preview.title_block.system_power_label}
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1 border-b border-[#E2E8F0]">
                  <span className="text-[#64748B]">Concessionária</span>
                  <span className="font-mono font-semibold text-[#11182B] text-right">
                    {preview.title_block.utility_label}
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1 border-b border-[#E2E8F0]">
                  <span className="text-[#64748B]">Empresa</span>
                  <span className="font-semibold text-[#11182B] text-right">
                    {preview.title_block.company_name}
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1 border-b border-[#E2E8F0]">
                  <span className="text-[#64748B]">Responsável Técnico</span>
                  <span className="font-semibold text-[#11182B] text-right">
                    {preview.title_block.engineer_name} ({preview.title_block.registration_number})
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1">
                  <span className="text-[#64748B]">Escala / Data</span>
                  <span className="font-mono text-[#11182B]">
                    {preview.title_block.scale_label} · {preview.title_block.issue_date_br}
                  </span>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
