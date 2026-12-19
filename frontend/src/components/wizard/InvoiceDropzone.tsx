"use client";

import React, { useRef, useState } from "react";
import {
  AlertCircle,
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
      <p className="text-sm leading-6 text-slate-600">
        Ao enviar a fatura, você inicia a leitura automática. Se a IA estiver ativa, até 5.000 caracteres, incluindo possíveis
        dados pessoais, poderão ser enviados à OpenAI. Para preencher sem IA, pule o envio e informe o consumo abaixo.{" "}
        <a className="font-semibold underline" href="/politica-de-dados" target="_blank" rel="noopener noreferrer">
          Consulte a política de privacidade
        </a>.
      </p>

      {/* Zona principal Drag-and-Drop da Fatura */}
      <div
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
          "relative flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-6 sm:p-8 text-center transition-all cursor-pointer",
          dragActive
            ? "border-[#F59E0B] bg-[#FEF3C7]/45"
            : invoiceAttachment
              ? "border-[#10B981]/50 bg-[#ECFDF5]/40 hover:bg-[#ECFDF5]/70"
              : "border-[#CBD5E1] bg-[#F8FAFC] hover:border-[#F59E0B] hover:bg-white",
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
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FEF3C7] text-[#D97706]">
              <Loader2 className="h-6 w-6 animate-spin" />
            </div>
            <div>
              <p className="text-sm font-bold text-[#0F172A]">
                Analisando fatura de energia (OCR / IA)...
              </p>
              <p className="mt-1 text-xs text-[#64748B]">
                Identificando titular, concessionária, ligação, tarifa e histórico de 12 meses
              </p>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-3">
            <div
              className={cn(
                "flex h-12 w-12 items-center justify-center rounded-2xl border shadow-xs",
                invoiceAttachment
                  ? "border-[#A7F3D0] bg-white text-[#10B981]"
                  : "border-[#E2E8F0] bg-white text-[#F59E0B]",
              )}
            >
              {invoiceAttachment ? (
                <CheckCircle2 className="h-6 w-6" />
              ) : (
                <UploadCloud className="h-6 w-6" />
              )}
            </div>

            <div className="space-y-1">
              <p className="text-sm font-bold text-[#0F172A]">
                {invoiceAttachment
                  ? `Fatura anexada: ${invoiceAttachment.original_filename}`
                  : "Arraste a Fatura de Energia do Cliente aqui"}
              </p>
              <p className="text-xs text-[#64748B]">
                {invoiceAttachment
                  ? `${formatFileSize(invoiceAttachment.file_size)} • Clique ou arraste outro arquivo para substituir`
                  : "Aceita PDF, JPG ou PNG (até 15 MB) • Preenchimento automático instantâneo"}
              </p>
            </div>

            {!invoiceAttachment && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="mt-1 pointer-events-none"
              >
                <FileText className="h-4 w-4 text-[#F59E0B]" />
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
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5"
        >
          <div className="flex items-center gap-2 text-xs text-[#475569]">
            <Sparkles className="h-4 w-4 text-[#F59E0B] shrink-0" />
            <span className="font-medium">
              Teste rápido com PDF de exemplo
              {typeof remainingQuickSamples === "number" && (
                <span className="ml-1.5 text-[11px] text-[#94A3B8]">
                  ({remainingQuickSamples} {remainingQuickSamples === 1 ? "uso restante" : "usos restantes"})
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
        <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">Erro ao processar fatura</p>
            <p className="mt-0.5">{extractionError}</p>
          </div>
        </div>
      )}

      {extractionResult && (
        <div
          className={cn(
            "rounded-xl border p-3.5 space-y-2",
            extractionResult.extraction_status === "success"
              ? "border-[#A7F3D0] bg-[#ECFDF5]/80"
              : "border-[#FDE68A] bg-[#FFFBEB]",
          )}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CheckCircle2
                className={cn(
                  "h-4 w-4 shrink-0",
                  extractionResult.extraction_status === "success"
                    ? "text-[#10B981]"
                    : "text-[#D97706]",
                )}
              />
              <span className="text-xs font-bold text-[#0F172A]">
                {METHOD_LABELS[extractionResult.extraction_method]}
              </span>
            </div>
            <Badge
              variant={extractionResult.extraction_status === "success" ? "emerald" : "amber"}
            >
              Confiança {extractionResult.confidence_score}%
            </Badge>
          </div>

          {extractionResult.warnings.length > 0 && (
            <ul className="space-y-1 pl-6 text-xs text-[#475569] list-disc">
              {extractionResult.warnings.map((warning, idx) => (
                <li key={idx}>{warning}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Documentos Complementares (compacto quando vazio) */}
      <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC]/70 px-3.5 py-2.5 space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs text-[#475569]">
            <Paperclip className="h-3.5 w-3.5 text-[#64748B]" />
            <span>
              <strong className="text-[#0F172A]">Anexos extras</strong>{" "}
              <span className="text-[#64748B]">(opcional: CNH/RG, procuração, foto do padrão)</span>
            </span>
          </div>

          <Button
            id="btn-add-complementary"
            type="button"
            variant="outline"
            size="sm"
            disabled={uploadingComplementary}
            onClick={() => compInputRef.current?.click()}
            className="h-8 text-xs bg-white"
          >
            {uploadingComplementary ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Paperclip className="h-3.5 w-3.5" />
            )}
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
                className="flex items-center justify-between rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs"
              >
                <div className="flex items-center gap-2 min-w-0">
                  <FileSpreadsheet className="h-4 w-4 shrink-0 text-[#475569]" />
                  <span className="truncate font-medium text-[#0F172A]">
                    {doc.original_filename}
                  </span>
                  <span className="shrink-0 text-[#64748B]">({formatFileSize(doc.file_size)})</span>
                </div>
                <button
                  type="button"
                  onClick={() => onRemoveComplementary(doc.stored_filename)}
                  className="ml-2 rounded-md p-1 text-[#64748B] hover:bg-red-50 hover:text-red-600 transition-colors cursor-pointer"
                  title="Remover anexo"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
