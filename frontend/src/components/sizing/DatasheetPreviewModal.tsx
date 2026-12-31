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
import { Dialog } from "@/components/ui/dialog";
import { StatusAlert } from "@/components/ui/status-alert";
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
    return (
      <p role={src === null ? "alert" : "status"} className="p-5 text-sm text-[var(--ink-muted)]">
        {src === null ? "Não foi possível exibir o PDF." : "Carregando PDF…"}
      </p>
    );
  }
  return (
    <iframe
      id="datasheet-pdf-iframe"
      title={`Prévia PDF - ${title}`}
      src={src}
      data-document-paper="true"
      className="document-paper h-[60vh] min-h-[220px] w-full border-0 sm:min-h-[380px]"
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

  const datasheetHref = target ? resolveAssetUrl(target.datasheetUrl) : null;
  const inmetroHref = target ? resolveAssetUrl(target.inmetroUrl) : null;
  const currentHref =
    activeDoc === "inmetro" ? inmetroHref || datasheetHref : datasheetHref || inmetroHref;

  const sourceLabel =
    target?.sourceType === "official_pdf"
      ? "Datasheet Oficial do Fabricante"
      : target?.sourceType === "custom_upload"
        ? "Datasheet da Integradora"
        : "Ficha Técnica Padronizada";

  const specs = target?.specs || {};
  const isModule = target?.category === "module";

  return (
    <Dialog
      open={Boolean(target)}
      onOpenChange={(nextOpen) => {
        if (!nextOpen) onClose();
      }}
      labelledBy="datasheet-preview-modal-title"
      className="w-[min(1024px,95vw)] overflow-y-auto p-0"
    >
      {target && (
      <div id="datasheet-preview-modal" className="flex max-h-[92dvh] flex-col overflow-y-auto">
        {/* Cabeçalho */}
        <div className="flex shrink-0 flex-wrap items-start justify-between gap-3 border-b border-[var(--amber-500)] bg-[var(--chrome-dark)] px-5 py-4 text-[var(--on-dark)]">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge
                variant={target.sourceType === "official_pdf" ? "emerald" : "amber"}
                className="whitespace-nowrap text-[11px]"
              >
                <FileCheck2 className="h-3 w-3" aria-hidden="true" />
                {activeDoc === "inmetro" ? inmetroLabel(target.inmetroUrl) : sourceLabel}
              </Badge>
              {target.powerLabel && (
                <Badge
                  variant="outline"
                  className="border-[var(--on-dark)]/25 bg-transparent font-mono text-[var(--on-dark)]"
                >
                  {target.powerLabel}
                </Badge>
              )}
              {target.inmetroRegistry && (
                <span className="font-mono text-[11.5px] text-[var(--on-dark)]/75">
                  {target.inmetroRegistry}
                </span>
              )}
            </div>
            <h2
              id="datasheet-preview-modal-title"
              className="break-words font-sans text-lg font-bold tracking-[-0.02em] text-[var(--on-dark)]"
            >
              {target.title}
            </h2>
            {target.suppliers && target.suppliers.length > 0 && (
              <p className="text-xs text-[var(--on-dark)]/75">
                Fornecedores no Brasil:{" "}
                <span className="font-semibold text-[var(--amber-400)]">
                  {target.suppliers.join(" · ")}
                </span>
              </p>
            )}
          </div>

          <button
            id="btn-close-datasheet-modal"
            type="button"
            onClick={onClose}
            className="app-focus-dark flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-[var(--radius-pill)] text-[var(--on-dark)]/80 transition-colors hover:bg-[var(--chrome-dark-elevated)] hover:text-[var(--on-dark)]"
            aria-label="Fechar prévia do datasheet"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {activeDoc === "inmetro" && isRegistryQuery(target.inmetroUrl) && (
          <div className="shrink-0 px-5 pt-3">
            <StatusAlert
              severity="info"
              severityLabel="Consulta oficial"
              title="Consulta oficial do registro na data da conferência. Este PDF não é um certificado."
            />
          </div>
        )}
        {activeDoc === "inmetro" && target.inmetroUrl?.startsWith("/equipment-assets/") && !isRegistryQuery(target.inmetroUrl) && (
          <div className="shrink-0 px-5 pt-3">
            <StatusAlert
              severity="warning"
              severityLabel="Referência"
              title="Referência do catálogo. Verifique o registro no INMETRO e anexe o documento oficial aplicável."
            />
          </div>
        )}

        {/* Faixa de especificações técnicas + seletor Datasheet / INMETRO */}
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface-subtle)] px-5 py-2.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              id="btn-modal-tab-datasheet"
              type="button"
              aria-pressed={activeDoc === "datasheet"}
              disabled={!datasheetHref}
              onClick={() => setActiveDoc("datasheet")}
              className={cn(
                "app-focus inline-flex min-h-11 cursor-pointer items-center gap-1.5 rounded-[var(--radius-control)] border px-3 text-xs font-semibold transition-colors",
                activeDoc === "datasheet"
                  ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                  : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-muted)] hover:text-[var(--ink)]",
                !datasheetHref && "cursor-not-allowed opacity-50",
              )}
            >
              <FileText className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
              Datasheet Técnico (PDF)
            </button>
            <button
              id="btn-modal-tab-inmetro"
              type="button"
              aria-pressed={activeDoc === "inmetro"}
              disabled={!inmetroHref}
              onClick={() => setActiveDoc("inmetro")}
              className={cn(
                "app-focus inline-flex min-h-11 cursor-pointer items-center gap-1.5 rounded-[var(--radius-control)] border px-3 text-xs font-semibold transition-colors",
                activeDoc === "inmetro"
                  ? "border-[var(--success)] bg-[var(--success)] text-[var(--surface)]"
                  : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-muted)] hover:text-[var(--ink)]",
                !inmetroHref && "cursor-not-allowed opacity-50",
              )}
            >
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              {inmetroLabel(target.inmetroUrl)}
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-[var(--ink-muted)]">
            {isModule && (specs.voc_v ?? specs.voc) ? (
              <>
                <span className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5">
                  Voc:{" "}
                  <strong className="text-[var(--ink)]">
                    {formatNumberBR(Number(specs.voc_v ?? specs.voc), 2)} V
                  </strong>
                </span>
                {(specs.vmpp_v ?? specs.vmpp) && (
                  <span className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5">
                    Vmpp:{" "}
                    <strong className="text-[var(--ink)]">
                      {formatNumberBR(Number(specs.vmpp_v ?? specs.vmpp), 2)} V
                    </strong>
                  </span>
                )}
                {(specs.isc_a ?? specs.isc) && (
                  <span className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5">
                    Isc:{" "}
                    <strong className="text-[var(--ink)]">
                      {formatNumberBR(Number(specs.isc_a ?? specs.isc), 2)} A
                    </strong>
                  </span>
                )}
                {specs.efficiency_pct && (
                  <span className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5">
                    Ef.:{" "}
                    <strong className="text-[var(--ink)]">
                      {formatNumberBR(Number(specs.efficiency_pct), 1)}%
                    </strong>
                  </span>
                )}
              </>
            ) : null}

            {!isModule && specs.power_kw ? (
              <>
                <span className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5">
                  Saída:{" "}
                  <strong className="text-[var(--ink)]">
                    {formatNumberBR(specs.power_kw, 1)} kW
                  </strong>
                </span>
                {specs.phase && (
                  <span className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5">
                    {specs.phase}
                  </span>
                )}
                {specs.mppt_count && (
                  <span className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5">
                    <strong className="text-[var(--ink)]">{specs.mppt_count} MPPT</strong>
                  </span>
                )}
                {specs.max_dc_voltage_v && (
                  <span className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5">
                    Máx CC:{" "}
                    <strong className="text-[var(--ink)]">{specs.max_dc_voltage_v} V</strong>
                  </span>
                )}
              </>
            ) : null}
          </div>
        </div>

        {/* Visualizador PDF */}
        <div className="min-h-0 flex-1 overflow-auto bg-[var(--surface-subtle)]">
          {currentHref ? (
            <DatasheetFrame key={currentHref} href={currentHref} title={target.title} />
          ) : (
            <div className="flex h-80 flex-col items-center justify-center gap-2 p-6 text-center text-sm text-[var(--ink-muted)]">
              <Award className="h-8 w-8 text-[var(--ink-subtle)]" aria-hidden="true" />
              <p>PDF não disponível para visualização direta.</p>
            </div>
          )}
        </div>

        {/* Rodapé */}
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] bg-[var(--surface)] px-5 py-3">
          <div className="flex items-center gap-2 text-xs font-medium text-[var(--success-text)]">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--success)]" aria-hidden="true" />
            <span>
              Incluído automaticamente no Dossiê de Homologação (
              <code className="font-mono text-[11px]">05_Datasheets_e_Inmetro.pdf</code>) ao
              selecionar este equipamento.
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {currentHref && (
              <>
                <Button asChild variant="outline" size="sm" className="min-h-11">
                  <a href={currentHref} download>
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    Baixar PDF
                  </a>
                </Button>
                <Button asChild variant="navy" size="sm" className="min-h-11">
                  <a href={currentHref} target="_blank" rel="noopener noreferrer">
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    Abrir em Nova Aba
                    <span className="sr-only"> (abre em nova aba)</span>
                  </a>
                </Button>
              </>
            )}
          </div>
        </div>
      </div>
      )}
    </Dialog>
  );
}
