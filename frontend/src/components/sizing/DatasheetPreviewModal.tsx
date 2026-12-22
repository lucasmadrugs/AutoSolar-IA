"use client";

import { inmetroLabel, isRegistryQuery } from "@/lib/inmetro";

import React, { useEffect, useState } from "react";
import {
  Award,
  CheckCircle2,
  Download,
  ExternalLink,
  FileCheck2,
  FileText,
  ShieldCheck,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { resolveAssetUrl } from "@/lib/api";
import { formatNumberBR } from "@/lib/formatters";
import type { EquipmentDocument, EquipmentSpecs } from "@/lib/types";
import { cn } from "@/lib/utils";

export interface DatasheetPreviewTarget {
  title: string;
  brand?: string;
  powerLabel?: string;
  category?: "module" | "inverter";
  inmetroRegistry?: string;
  datasheetUrl?: string | null;
  inmetroUrl?: string | null;
  sourceType?: string;
  suppliers?: string[];
  specs?: EquipmentSpecs;
}

interface DatasheetPreviewModalProps {
  target: DatasheetPreviewTarget | null;
  initialDoc?: "datasheet" | "inmetro";
  onClose: () => void;
}

export function equipmentDocToPreviewTarget(doc: EquipmentDocument): DatasheetPreviewTarget {
  return {
    title: doc.model_name,
    brand: doc.brand,
    powerLabel: doc.power_label,
    category: doc.category,
    inmetroRegistry: doc.inmetro_registry,
    datasheetUrl: doc.datasheet_url,
    inmetroUrl: doc.inmetro_url,
    sourceType: doc.datasheet_source_type,
    suppliers: doc.suppliers_json || [],
    specs: doc.specs_json || {},
  };
}

// Os PDFs do servidor também recebem X-Frame-Options: DENY. Assim como na
// biblioteca de normas, a prévia usa um blob local e preserva o link original.
function DatasheetFrame({ href, title }: { href: string; title: string }) {
  const local = ["/equipment-assets/", "/api/v1/storage/asset?"].some((path) => {
    const prefix = resolveAssetUrl(path);
    return prefix && href.startsWith(prefix);
  });
  const [src, setSrc] = useState<string | null>(local ? "" : href);

  useEffect(() => {
    if (!local) return;
    const controller = new AbortController();
    let url = "";
    fetch(href, { credentials: "include", signal: controller.signal })
      .then(async (response) => {
        const mime = response.headers.get("content-type")?.split(";")[0];
        if (!response.ok || mime !== "application/pdf") throw new Error("PDF inválido");
        const pdf = await response.blob();
        if (controller.signal.aborted) return;
        url = URL.createObjectURL(pdf);
        setSrc(url);
      })
      .catch(() => {
        if (!controller.signal.aborted) setSrc(null);
      });
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [href, local]);

  if (!src) {
    return <p role="status" className="p-4 text-sm">{src === null ? "Não foi possível exibir o PDF." : "Carregando PDF…"}</p>;
  }
  return (
    <iframe
      id="datasheet-pdf-iframe"
      title={`Prévia PDF - ${title}`}
      src={src}
      className="h-[60vh] min-h-[380px] w-full border-0 bg-white"
    />
  );
}

export function DatasheetPreviewModal({
  target,
  initialDoc = "datasheet",
  onClose,
}: DatasheetPreviewModalProps) {
  const targetKey = target
    ? `${target.title}|${target.datasheetUrl || ""}|${target.inmetroUrl || ""}|${initialDoc}`
    : "";
  const [tabOverride, setTabOverride] = useState<{
    key: string;
    doc: "datasheet" | "inmetro";
  } | null>(null);

  const activeDoc: "datasheet" | "inmetro" =
    tabOverride && tabOverride.key === targetKey ? tabOverride.doc : initialDoc;

  const setActiveDoc = (doc: "datasheet" | "inmetro") => {
    setTabOverride({ key: targetKey, doc });
  };

  useEffect(() => {
    if (!target) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [target, onClose]);

  if (!target) return null;

  const datasheetHref = resolveAssetUrl(target.datasheetUrl);
  const inmetroHref = resolveAssetUrl(target.inmetroUrl);
  const currentHref =
    activeDoc === "inmetro" ? inmetroHref || datasheetHref : datasheetHref || inmetroHref;

  const sourceLabel =
    target.sourceType === "official_pdf"
      ? "Datasheet Oficial do Fabricante"
      : target.sourceType === "custom_upload"
        ? "Datasheet da Integradora"
        : "Ficha Técnica Padronizada";

  const specs = target.specs || {};
  const isModule = target.category === "module";

  return (
    <div
      id="datasheet-preview-modal"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-3 sm:p-5 backdrop-blur-xs"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[#CBD5E1] bg-white shadow-2xl">
        {/* Cabeçalho */}
        <div className="flex flex-wrap items-start justify-between gap-3 bg-[#0F172A] px-5 py-4 text-white">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge
                variant={target.sourceType === "official_pdf" ? "emerald" : "amber"}
                className="text-[11px] whitespace-nowrap"
              >
                <FileCheck2 className="h-3 w-3" />
                {activeDoc === "inmetro" ? inmetroLabel(target.inmetroUrl) : sourceLabel}
              </Badge>
              {target.powerLabel && (
                <Badge variant="outline" className="border-white/20 bg-white/10 text-white font-mono">
                  {target.powerLabel}
                </Badge>
              )}
              {target.inmetroRegistry && (
                <span className="font-mono text-[11px] text-slate-300">
                  {target.inmetroRegistry}
                </span>
              )}
            </div>
            <h3 className="font-display text-lg font-extrabold tracking-tight text-white truncate">
              {target.title}
            </h3>
            {target.suppliers && target.suppliers.length > 0 && (
              <p className="text-[11px] text-slate-300">
                Fornecedores no Brasil:{" "}
                <span className="font-semibold text-[#F59E0B]">
                  {target.suppliers.join(" · ")}
                </span>
              </p>
            )}
          </div>

          <button
            id="btn-close-datasheet-modal"
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/10 text-slate-200 hover:bg-white/20 hover:text-white transition-colors cursor-pointer"
            aria-label="Fechar prévia do datasheet"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {activeDoc === "inmetro" && isRegistryQuery(target.inmetroUrl) && (
          <p className="bg-sky-50 px-5 py-2 text-xs text-sky-900">Consulta oficial do registro na data da conferência. Este PDF não é um certificado.</p>
        )}
        {activeDoc === "inmetro" && target.inmetroUrl?.startsWith("/equipment-assets/") && !isRegistryQuery(target.inmetroUrl) && (
          <p className="bg-amber-50 px-5 py-2 text-xs text-amber-900">Referência do catálogo. Verifique o registro no INMETRO e anexe o documento oficial aplicável.</p>
        )}
        {/* Faixa de especificações técnicas + seletor Datasheet / INMETRO */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2E8F0] bg-[#F8FAFC] px-5 py-2.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              id="btn-modal-tab-datasheet"
              type="button"
              disabled={!datasheetHref}
              onClick={() => setActiveDoc("datasheet")}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition-all cursor-pointer",
                activeDoc === "datasheet"
                  ? "bg-[#0F172A] text-white shadow-xs"
                  : "bg-white text-[#475569] border border-[#CBD5E1] hover:text-[#0F172A]",
                !datasheetHref && "opacity-50 cursor-not-allowed",
              )}
            >
              <FileText className="h-3.5 w-3.5 text-[#F59E0B]" />
              Datasheet Técnico (PDF)
            </button>
            <button
              id="btn-modal-tab-inmetro"
              type="button"
              disabled={!inmetroHref}
              onClick={() => setActiveDoc("inmetro")}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition-all cursor-pointer",
                activeDoc === "inmetro"
                  ? "bg-[#047857] text-white shadow-xs"
                  : "bg-white text-[#475569] border border-[#CBD5E1] hover:text-[#0F172A]",
                !inmetroHref && "opacity-50 cursor-not-allowed",
              )}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {inmetroLabel(target.inmetroUrl)}
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono text-[#334155]">
            {isModule && (specs.voc_v ?? specs.voc) ? (
              <>
                <span className="rounded bg-white border border-[#E2E8F0] px-2 py-0.5">
                  Voc: <strong>{formatNumberBR(Number(specs.voc_v ?? specs.voc), 2)} V</strong>
                </span>
                {(specs.vmpp_v ?? specs.vmpp) && (
                  <span className="rounded bg-white border border-[#E2E8F0] px-2 py-0.5">
                    Vmpp: <strong>{formatNumberBR(Number(specs.vmpp_v ?? specs.vmpp), 2)} V</strong>
                  </span>
                )}
                {(specs.isc_a ?? specs.isc) && (
                  <span className="rounded bg-white border border-[#E2E8F0] px-2 py-0.5">
                    Isc: <strong>{formatNumberBR(Number(specs.isc_a ?? specs.isc), 2)} A</strong>
                  </span>
                )}
                {specs.efficiency_pct && (
                  <span className="rounded bg-white border border-[#E2E8F0] px-2 py-0.5">
                    Ef.: <strong>{formatNumberBR(Number(specs.efficiency_pct), 1)}%</strong>
                  </span>
                )}
              </>
            ) : null}

            {!isModule && specs.power_kw ? (
              <>
                <span className="rounded bg-white border border-[#E2E8F0] px-2 py-0.5">
                  Saída: <strong>{formatNumberBR(specs.power_kw, 1)} kW</strong>
                </span>
                {specs.phase && (
                  <span className="rounded bg-white border border-[#E2E8F0] px-2 py-0.5">
                    {specs.phase}
                  </span>
                )}
                {specs.mppt_count && (
                  <span className="rounded bg-white border border-[#E2E8F0] px-2 py-0.5">
                    <strong>{specs.mppt_count} MPPT</strong>
                  </span>
                )}
                {specs.max_dc_voltage_v && (
                  <span className="rounded bg-white border border-[#E2E8F0] px-2 py-0.5">
                    Máx CC: <strong>{specs.max_dc_voltage_v} V</strong>
                  </span>
                )}
              </>
            ) : null}
          </div>
        </div>

        {/* Visualizador PDF */}
        <div className="flex-1 overflow-hidden bg-slate-100">
          {currentHref ? (
            <DatasheetFrame key={currentHref} href={currentHref} title={target.title} />
          ) : (
            <div className="flex h-80 flex-col items-center justify-center gap-2 p-6 text-center text-sm text-[#64748B]">
              <Award className="h-8 w-8 text-[#94A3B8]" />
              <p>PDF não disponível para visualização direta.</p>
            </div>
          )}
        </div>

        {/* Rodapé */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E8F0] bg-white px-5 py-3">
          <div className="flex items-center gap-2 text-xs text-[#047857] font-medium">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[#10B981]" />
            <span>
              Incluído automaticamente no Dossiê de Homologação (
              <code className="font-mono text-[11px]">05_Datasheets_e_Inmetro.pdf</code>) ao
              selecionar este equipamento.
            </span>
          </div>

          <div className="flex items-center gap-2">
            {currentHref && (
              <>
                <Button asChild variant="outline" size="sm">
                  <a href={currentHref} download>
                    <Download className="h-3.5 w-3.5" />
                    Baixar PDF
                  </a>
                </Button>
                <Button asChild variant="navy" size="sm">
                  <a href={currentHref} target="_blank" rel="noopener noreferrer">
                    <ExternalLink className="h-3.5 w-3.5" />
                    Abrir em Nova Aba
                  </a>
                </Button>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
