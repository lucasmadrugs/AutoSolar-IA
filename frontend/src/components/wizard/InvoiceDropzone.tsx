"use client";

import React, { useRef, useState } from "react";
import {
  CheckCircle2,
  FileSpreadsheet,
  FileText,
  Loader2,
  Paperclip,
  Sparkles,
  Trash2,
  UploadCloud,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { StatusAlert } from "@/components/ui/status-alert";
import { formatFileSize } from "@/lib/formatters";
import type { InvoiceExtractionResponse, UploadedFileRef } from "@/lib/types";
import { cn } from "@/lib/utils";

interface InvoiceDropzoneProps {
  extracting: boolean;
  extractionResult: InvoiceExtractionResponse | null;
  extractionError: string | null;
  invoiceAttachment: UploadedFileRef | null;
  complementaryAttachments: UploadedFileRef[];
  uploadingComplementary: boolean;
  showQuickSample?: boolean;
  remainingQuickSamples?: number;
  onInvoiceFile: (file: File) => Promise<void>;
  onSampleInvoice: (profile: "cpfl_residencial" | "cemig_comercial") => Promise<void>;
  onComplementaryFiles: (files: File[]) => Promise<void>;
  onRemoveComplementary: (storedFilename: string) => void;
}

const METHOD_LABELS: Record<InvoiceExtractionResponse["extraction_method"], string> = {
  pdf_text: "Leitura PDF Nativa + Parser BR",
  ocr_tesseract: "OCR Inteligente (Tesseract PT-BR)",
  ai_vision: "Extração Assistida por IA",
  manual_fallback: "Fallback para Edição Manual Rápida",
};

export function InvoiceDropzone({
  extracting,
  extractionResult,
  extractionError,
  invoiceAttachment,
  complementaryAttachments,
  uploadingComplementary,
  showQuickSample = false,
  remainingQuickSamples,
  onInvoiceFile,
  onSampleInvoice,
  onComplementaryFiles,
  onRemoveComplementary,
}: InvoiceDropzoneProps) {
  const invoiceInputRef = useRef<HTMLInputElement | null>(null);
  const compInputRef = useRef<HTMLInputElement | null>(null);
  const [dragActive, setDragActive] = useState(false);

  return (
    <div className="space-y-4">
      <p className="text-sm leading-6 text-[var(--ink-muted)]">
        A leitura da fatura e a busca por CEP são feitas no servidor do AutoSolar. Você também pode
        preencher os dados manualmente. As camadas online do mapa consultam a região exibida.{" "}
        <a
          className="app-focus rounded-[var(--radius-stamp)] font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] underline-offset-4 hover:text-[var(--amber-700)]"
          href="/politica-de-dados"
          target="_blank"
          rel="noopener noreferrer"
        >
          Consulte a política de privacidade
        </a>
        .
      </p>

      {/* Zona principal Drag-and-Drop da Fatura */}
      <div
        role="button"
        tabIndex={extracting ? -1 : 0}
        aria-label="Selecionar ou arrastar fatura de energia"
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && !extracting) {
            e.preventDefault();
            invoiceInputRef.current?.click();
          }
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={async (e) => {
          e.preventDefault();
          setDragActive(false);
          const file = e.dataTransfer.files?.[0];
          if (file) await onInvoiceFile(file);
        }}
        onClick={() => !extracting && invoiceInputRef.current?.click()}
        className={cn(
          "app-focus relative flex cursor-pointer flex-col items-center justify-center rounded-[var(--radius-sheet)] border-2 border-dashed p-6 text-center transition-colors duration-[var(--duration-quick)] sm:p-8",
          dragActive
            ? "border-[var(--amber-600)] bg-[var(--amber-bg)]"
            : invoiceAttachment
              ? "border-[var(--success-border)] bg-[var(--success-bg)]/55 hover:bg-[var(--success-bg)]/80"
              : "border-[var(--line)] bg-[var(--surface-subtle)]/60 hover:border-[var(--amber-600)] hover:bg-[var(--surface)]",
          extracting && "pointer-events-none opacity-80",
        )}
      >
        <input
          id="invoice-file-input"
          ref={invoiceInputRef}
          type="file"
          accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
          className="hidden"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (file) await onInvoiceFile(file);
            e.target.value = "";
          }}
        />

        {extracting ? (
          <div className="flex flex-col items-center gap-3 py-2">
            <div className="flex h-12 w-12 items-center justify-center rounded-[var(--radius-control)] border border-[var(--amber-border)] bg-[var(--amber-bg)] text-[var(--amber-700)]">
              <Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" />
            </div>
            <div>
              <p className="text-sm font-bold text-[var(--ink)]">Lendo fatura de energia…</p>
              <p className="mt-1 text-xs text-[var(--ink-muted)]">
                Identificando titular, concessionária, ligação, tarifa e histórico de 12 meses
              </p>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-3">
            <div
              className={cn(
                "flex h-12 w-12 items-center justify-center rounded-[var(--radius-control)] border",
                invoiceAttachment
                  ? "border-[var(--success-border)] bg-[var(--surface)] text-[var(--success)]"
                  : "border-[var(--border)] bg-[var(--surface)] text-[var(--amber-600)]",
              )}
            >
              {invoiceAttachment ? (
                <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
              ) : (
                <UploadCloud className="h-6 w-6" aria-hidden="true" />
              )}
            </div>

            <div className="space-y-1">
              <p className="text-sm font-bold text-[var(--ink)]">
                {invoiceAttachment
                  ? `Fatura anexada: ${invoiceAttachment.original_filename}`
                  : "Arraste a Fatura de Energia do Cliente aqui"}
              </p>
              <p className="text-xs text-[var(--ink-muted)]">
                {invoiceAttachment
                  ? `${formatFileSize(invoiceAttachment.file_size)} · Clique ou arraste outro arquivo para substituir`
                  : "Aceita PDF, JPG ou PNG (até 15 MB) · Preenchimento automático"}
              </p>
            </div>

            {!invoiceAttachment && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="pointer-events-none mt-1 min-h-11"
              >
                <FileText className="h-4 w-4 text-[var(--amber-700)]" aria-hidden="true" />
                Selecionar fatura do computador
              </Button>
            )}
          </div>
        )}
      </div>

      {/* Atalho para teste rápido — ativo apenas nos 3 primeiros usos da plataforma */}
      {showQuickSample && (
        <div
          id="quick-sample-invoice-bar"
          className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/70 px-3.5 py-2.5"
        >
          <div className="flex items-center gap-2 text-xs text-[var(--ink-muted)]">
            <Sparkles className="h-4 w-4 shrink-0 text-[var(--amber-600)]" aria-hidden="true" />
            <span className="font-medium">
              Teste rápido com PDF de exemplo
              {typeof remainingQuickSamples === "number" && (
                <span className="ml-1.5 text-[11px] text-[var(--ink-subtle)]">
                  ({remainingQuickSamples}{" "}
                  {remainingQuickSamples === 1 ? "uso restante" : "usos restantes"})
                </span>
              )}
              :
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              id="btn-sample-cpfl"
              type="button"
              variant="outline"
              size="sm"
              className="min-h-11"
              disabled={extracting}
              onClick={() => onSampleInvoice("cpfl_residencial")}
            >
              Fatura CPFL (Bifásico)
            </Button>
            <Button
              id="btn-sample-cemig"
              type="button"
              variant="outline"
              size="sm"
              className="min-h-11"
              disabled={extracting}
              onClick={() => onSampleInvoice("cemig_comercial")}
            >
              Fatura Cemig (Trifásico)
            </Button>
          </div>
        </div>
      )}

      {/* Feedback da extração inteligente */}
      {extractionError && (
        <StatusAlert
          severity="blocking"
          severityLabel="Erro"
          title="Erro ao processar fatura"
          description={extractionError}
        />
      )}

      {extractionResult && (
        <div
          role="status"
          className={cn(
            "space-y-2 rounded-[var(--radius-control)] border p-3.5",
            extractionResult.extraction_status === "success"
              ? "border-[var(--success-border)] bg-[var(--success-bg)]/80"
              : "border-[var(--warning-border)] bg-[var(--warning-bg)]",
          )}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CheckCircle2
                className={cn(
                  "h-4 w-4 shrink-0",
                  extractionResult.extraction_status === "success"
                    ? "text-[var(--success)]"
                    : "text-[var(--warning)]",
                )}
                aria-hidden="true"
              />
              <span className="text-xs font-bold text-[var(--ink)]">
                {METHOD_LABELS[extractionResult.extraction_method]}
              </span>
            </div>
            <Badge
              variant={extractionResult.extraction_status === "success" ? "emerald" : "amber"}
              className="font-mono tabular-nums"
            >
              Confiança {extractionResult.confidence_score}%
            </Badge>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]">
            {extractionResult.extracted.uc_number ? (
              <Badge variant={extractionResult.extracted.uc_valid === false ? "amber" : "default"} className="font-mono">
                UC {extractionResult.extracted.uc_number}
              </Badge>
            ) : (
              <Badge variant="outline">UC não localizada</Badge>
            )}
            {extractionResult.extracted.consumer_class ? (
              <Badge variant="default">{extractionResult.extracted.consumer_class}</Badge>
            ) : (
              <Badge variant="outline">Classe pendente</Badge>
            )}
            {extractionResult.extracted.nominal_voltage && (
              <Badge variant="default" className="font-mono">
                {extractionResult.extracted.nominal_voltage} V
              </Badge>
            )}
            <Badge variant={extractionResult.extracted.tariff_type === "lida" ? "emerald" : "amber"}>
              Tarifa:{" "}
              {extractionResult.extracted.tariff_type === "lida"
                ? "lida"
                : extractionResult.extracted.tariff_type === "calculada"
                  ? "calculada"
                  : "padrão estimada"}
            </Badge>
            {extractionResult.extracted.consumption_history.length > 0 && (() => {
              const readCount = extractionResult.extracted.consumption_history.filter(
                (m) => m.origin === "lido",
              ).length;
              const estCount = extractionResult.extracted.consumption_history.length - readCount;
              return (
                <Badge variant={estCount === 0 ? "emerald" : "amber"} className="font-mono">
                  Histórico: {readCount} lido(s) · {estCount} est.
                </Badge>
              );
            })()}
          </div>

          {extractionResult.warnings.length > 0 && (
            <ul className="list-disc space-y-1 pl-6 text-xs text-[var(--ink-muted)]">
              {extractionResult.warnings.map((warning, idx) => (
                <li key={idx}>{warning}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Documentos Complementares (compacto quando vazio) */}
      <div className="space-y-2.5 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/55 px-3.5 py-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs text-[var(--ink-muted)]">
            <Paperclip className="h-3.5 w-3.5 text-[var(--ink-subtle)]" aria-hidden="true" />
            <span>
              <strong className="text-[var(--ink)]">Anexos extras</strong>{" "}
              <span>(opcional: CNH/RG, procuração, foto do padrão)</span>
            </span>
          </div>

          <Button
            id="btn-add-complementary"
            type="button"
            variant="outline"
            size="sm"
            loading={uploadingComplementary}
            onClick={() => compInputRef.current?.click()}
            className="min-h-9 text-xs"
          >
            {!uploadingComplementary && <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />}
            Anexar
          </Button>
          <input
            id="complementary-files-input"
            ref={compInputRef}
            type="file"
            multiple
            accept=".pdf,.jpg,.jpeg,.png,.webp,.doc,.docx"
            className="hidden"
            onChange={async (e) => {
              const list = e.target.files ? Array.from(e.target.files) : [];
              if (list.length > 0) await onComplementaryFiles(list);
              e.target.value = "";
            }}
          />
        </div>

        {complementaryAttachments.length > 0 && (
          <div className="space-y-1.5">
            {complementaryAttachments.map((doc) => (
              <div
                key={doc.stored_filename}
                className="flex items-center justify-between rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
              >
                <div className="flex min-w-0 items-center gap-2">
                  <FileSpreadsheet
                    className="h-4 w-4 shrink-0 text-[var(--ink-muted)]"
                    aria-hidden="true"
                  />
                  <span className="truncate font-medium text-[var(--ink)]">
                    {doc.original_filename}
                  </span>
                  <span className="shrink-0 font-mono text-[var(--ink-muted)]">
                    ({formatFileSize(doc.file_size)})
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => onRemoveComplementary(doc.stored_filename)}
                  className="app-focus ml-2 inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-[var(--radius-stamp)] text-[var(--ink-muted)] transition-colors hover:bg-[var(--danger-bg)] hover:text-[var(--danger-text)]"
                  title="Remover anexo"
                  aria-label={`Remover anexo ${doc.original_filename}`}
                >
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
