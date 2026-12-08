"use client";

import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileCode2,
  Image as ImageIcon,
  Layers,
  Loader2,
  Maximize2,
  ShieldAlert,
  ZoomIn,
  ZoomOut,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  downloadUnifilarDxf,
  downloadUnifilarSvg,
  previewUnifilarCad,
} from "@/lib/api";
import {
  UTILITY_COMPANIES,
  type Project,
  type SheetFormat,
  type UnifilarMode,
  type UnifilarPreview,
  type UtilityCompany,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface UnifilarCadTabProps {
  project: Project;
}

export function UnifilarCadTab({ project }: UnifilarCadTabProps) {
  const [mode, setMode] = useState<UnifilarMode>("complete");
  const [sheetFormat, setSheetFormat] = useState<SheetFormat>("A3");
  const [utilityRule, setUtilityRule] = useState<UtilityCompany>(project.utility_company);
  const [includeStringBox, setIncludeStringBox] = useState<boolean>(true);
  const [zoomPct, setZoomPct] = useState<number>(100);

  const [preview, setPreview] = useState<UnifilarPreview | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [downloadingDxf, setDownloadingDxf] = useState<boolean>(false);
  const [downloadingSvg, setDownloadingSvg] = useState<boolean>(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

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

      {/* Barra de Controle Paramétrico CAD */}
      <Card className="border-[#CBD5E1]">
        <CardHeader className="pb-4">
          <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#0F172A] text-[#F59E0B]">
                <FileCode2 className="h-5 w-5" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle>Gerador de Diagrama Unifilar AutoCAD (.DXF)</CardTitle>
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
                  Desenho vetorial nativo via ezdxf (AutoCAD R2010 / ZWCAD / LibreCAD) com 7 layers organizados, carimbo autopreenchido e regras da concessionária.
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
          {/* Seletor de Modo (Simplificado vs Completo NBR 16690) */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <button
              id="btn-cad-mode-simplified"
              type="button"
              onClick={() => setMode("simplified")}
              className={cn(
                "rounded-xl border p-3.5 text-left transition-all cursor-pointer",
                mode === "simplified"
                  ? "border-[#0F172A] bg-[#0F172A] text-white shadow-xs"
                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#0F172A] hover:border-[#F59E0B] hover:bg-white",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-extrabold uppercase tracking-wide">
                  Modo 1 · Unifilar Simplificado
                </span>
                {mode === "simplified" && (
                  <span className="rounded bg-[#F59E0B] px-1.5 py-0.5 text-[10px] font-extrabold text-[#0F172A]">
                    ATIVO
                  </span>
                )}
              </div>
              <p className={cn("mt-1 text-xs", mode === "simplified" ? "text-slate-300" : "text-[#64748B]")}>
                Fluxo principal para solicitação de acesso: Arranjo FV → Inversor → Disjuntor CA → QGBT/Padrão → Medidor Bidirecional → Rede.
              </p>
            </button>

            <button
              id="btn-cad-mode-complete"
              type="button"
              onClick={() => setMode("complete")}
              className={cn(
                "rounded-xl border p-3.5 text-left transition-all cursor-pointer",
                mode === "complete"
                  ? "border-[#0F172A] bg-[#0F172A] text-white shadow-xs"
                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#0F172A] hover:border-[#F59E0B] hover:bg-white",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-extrabold uppercase tracking-wide">
                  Modo 2 · Unifilar Completo (ABNT NBR 16690)
                </span>
                {mode === "complete" && (
                  <span className="rounded bg-[#F59E0B] px-1.5 py-0.5 text-[10px] font-extrabold text-[#0F172A]">
                    ATIVO
                  </span>
                )}
              </div>
              <p className={cn("mt-1 text-xs", mode === "complete" ? "text-slate-300" : "text-[#64748B]")}>
                Divisão por Strings/MPPT, String Box CC (DPS + Seccionadora/Fusíveis), Proteções CA, Condutores/Eletroduto e Malha de Aterramento PE.
              </p>
            </button>
          </div>

          {/* Parâmetros de Norma, Folha e String Box */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="cad-utility-select">Norma &amp; Carimbo da Concessionária</Label>
              <Select
                id="cad-utility-select"
                value={utilityRule}
                onChange={(e) => setUtilityRule(e.target.value as UtilityCompany)}
              >
                {UTILITY_COMPANIES.map((u) => (
                  <option key={u} value={u}>
                    {u}
                    {u === project.utility_company ? " (Concessionária do Projeto)" : ""}
                  </option>
                ))}
              </Select>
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
              <Label>Proteção CC (Modo Completo)</Label>
              <button
                id="btn-cad-toggle-stringbox"
                type="button"
                disabled={mode !== "complete"}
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
        <div className="flex flex-wrap items-center justify-between gap-2 bg-[#0F172A] px-4 py-3 text-white">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-mono font-bold text-[#F59E0B]">
              {preview?.dxf_filename || "Unifilar.dxf"}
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
              <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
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

      {/* Detalhamento Técnico: Layers CAD, Strings & Regras da Concessionária */}
      {preview && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          {/* Layers CAD + Divisão por Strings */}
          <div className="xl:col-span-7 space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Layers className="h-4 w-4 text-[#F59E0B]" />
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
                        <p className="font-mono text-xs font-bold text-[#0F172A]">{layer.name}</p>
                        <p className="text-[11px] text-[#64748B] leading-snug">
                          {layer.description}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            {mode === "complete" && (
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
                            <td className="py-2 pr-2 font-bold text-[#0F172A]">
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
                  <ShieldAlert className="h-4 w-4 text-[#F59E0B]" />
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
                  <span className="font-semibold text-[#0F172A] text-right">
                    {preview.title_block.client_name}
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1 border-b border-[#E2E8F0]">
                  <span className="text-[#64748B]">Potência</span>
                  <span className="font-mono font-bold text-[#0F172A] text-right">
                    {preview.title_block.system_power_label}
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1 border-b border-[#E2E8F0]">
                  <span className="text-[#64748B]">Concessionária</span>
                  <span className="font-mono font-semibold text-[#0F172A] text-right">
                    {preview.title_block.utility_label}
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1 border-b border-[#E2E8F0]">
                  <span className="text-[#64748B]">Empresa</span>
                  <span className="font-semibold text-[#0F172A] text-right">
                    {preview.title_block.company_name}
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1 border-b border-[#E2E8F0]">
                  <span className="text-[#64748B]">Responsável Técnico</span>
                  <span className="font-semibold text-[#0F172A] text-right">
                    {preview.title_block.engineer_name} ({preview.title_block.registration_number})
                  </span>
                </div>
                <div className="flex justify-between gap-2 py-1">
                  <span className="text-[#64748B]">Escala / Data</span>
                  <span className="font-mono text-[#0F172A]">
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
