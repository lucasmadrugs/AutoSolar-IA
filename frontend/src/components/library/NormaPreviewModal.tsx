"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  ExternalLink,
  FileText,
  Info,
  Upload,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { fetchNormaArquivo } from "@/lib/api";
import { NormaDownloadButton } from "./NormaDownloadButton";
import { formatFileSize } from "@/lib/formatters";
import type { NormaDocumento } from "@/lib/types";
import { cn } from "@/lib/utils";
import { formatShortDateBR, NORMA_CATEGORIA_MAP, NORMA_STATUS_META } from "./normasConstants";

interface NormaPreviewModalProps {
  doc: NormaDocumento | null;
  onClose: () => void;
  onAttachFile: (doc: NormaDocumento) => void;
}

function NormaPreview({ doc, pdf }: { doc: NormaDocumento; pdf: boolean }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl = "";
    fetchNormaArquivo(doc.id, false, controller.signal)
      .then((blob) => {
        if (controller.signal.aborted) return;
        const type = blob.type.split(";")[0];
        if (pdf ? type !== "application/pdf" : !["image/png", "image/jpeg", "image/webp"].includes(type)) {
          throw new Error("O formato recebido não permite a pré-visualização.");
        }
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error && !(err instanceof TypeError)
          ? err.message : "Falha na conexão com a Biblioteca.");
      });
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [doc.id, pdf, attempt]);

  if (error) {
    return (
      <div role="alert" className="space-y-2 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
        <p className="font-semibold">Não foi possível abrir o anexo</p>
        <p>{error}</p>
        <Button type="button" variant="outline" size="sm" onClick={() => {
          setError("");
          setAttempt((n) => n + 1);
        }}>
          Tentar novamente
        </Button>
      </div>
    );
  }
  if (!url) return <p role="status" className="p-4 text-sm">Carregando arquivo…</p>;
  return (
    <div className="overflow-hidden rounded-xl border border-[#E2E8F0] bg-[#F8FAFC]">
      {pdf ? (
        <iframe title={doc.titulo} src={url} className="h-[520px] w-full bg-white" />
      ) : (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={url} alt={doc.titulo} className="mx-auto max-h-[540px] w-auto rounded-lg p-3" />
      )}
    </div>
  );
}

export function NormaPreviewModal({ doc, onClose, onAttachFile }: NormaPreviewModalProps) {
  if (!doc) return null;

  const catMeta = NORMA_CATEGORIA_MAP[doc.categoria];
  const stMeta = NORMA_STATUS_META[doc.status_verificacao];
  const isUploadedPdf =
    doc.has_uploaded_file &&
    (doc.formato.toUpperCase() === "PDF" ||
      (doc.original_filename || "").toLowerCase().endsWith(".pdf"));
  const isUploadedImage =
    doc.has_uploaded_file &&
    (doc.formato.toUpperCase() === "PNG" ||
      /\.(png|jpe?g|webp)$/i.test(doc.original_filename || ""));

  return (
    <div
      id="modal-norma-preview"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F172A]/65 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-[#E2E8F0] bg-[#11182B] px-5 py-4 text-white">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <span
                className={cn(
                  "inline-flex items-center rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide",
                  catMeta?.badgeClass || "bg-slate-100 text-slate-700 border-slate-200",
                )}
              >
                {catMeta?.shortBadge || doc.categoria_label}
              </span>
              <span className="rounded-md bg-white/15 px-2 py-0.5 font-mono text-[10px] font-bold text-white">
                {doc.formato}
              </span>
              {doc.codigo_norma && (
                <span className="font-mono text-[11px] font-semibold text-[#F5A114]">
                  {doc.codigo_norma}
                </span>
              )}
              <span className="text-[11px] text-slate-300">
                · {doc.concessionaria_sigla || "Base Nacional"}
              </span>
            </div>
            <h2 className="font-display text-base sm:text-lg font-extrabold leading-snug">
              {doc.titulo}
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar visualização"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/10 text-slate-200 hover:bg-white/20 cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3 text-xs">
            <div className="flex flex-wrap items-center gap-2.5">
              <span
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-bold",
                  stMeta.pillClass,
                )}
              >
                <span className={cn("h-1.5 w-1.5 rounded-full", stMeta.dotClass)} />
                {stMeta.label}
              </span>
              <span className="text-[#475569]">
                Revisão:{" "}
                <strong className="text-[#11182B]">
                  {doc.revisao || "Revisão não informada"}
                </strong>
              </span>
              {doc.data_publicacao && (
                <span className="text-[#475569]">
                  Publicação: <strong className="text-[#11182B]">{doc.data_publicacao}</strong>
                </span>
              )}
              <span className="text-[#64748B]">
                Verificado em {formatShortDateBR(doc.ultima_verificacao_em)}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {doc.has_uploaded_file && (
                <NormaDownloadButton doc={doc} variant="navy">Baixar Arquivo</NormaDownloadButton>
              )}
              {doc.url_oficial && (
                <Button asChild variant="outline" size="sm" className="h-8 text-xs">
                  <a href={doc.url_oficial} target="_blank" rel="noopener noreferrer">
                    <ExternalLink className="h-3.5 w-3.5" />
                    Abrir Fonte Oficial
                  </a>
                </Button>
              )}
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-8 text-xs"
                onClick={() => {
                  onClose();
                  onAttachFile(doc);
                }}
              >
                <Upload className="h-3.5 w-3.5 text-[#D97706]" />
                Anexar / Atualizar PDF
              </Button>
            </div>
          </div>

          {doc.resumo_exigencias && (
            <div className="rounded-xl border border-[#E2E8F0] bg-white p-4">
              <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                Resumo Técnico &amp; Impacto no Projeto
              </p>
              <p className="mt-1.5 text-sm leading-relaxed text-[#1E293B]">
                {doc.resumo_exigencias}
              </p>
            </div>
          )}

          {doc.notas_praticas && (
            <div className="rounded-xl border border-violet-200 bg-violet-50/60 p-4">
              <p className="text-[11px] font-bold uppercase tracking-wider text-violet-800">
                Notas Práticas do Escritório
              </p>
              <p className="mt-1 text-xs leading-relaxed text-violet-950">{doc.notas_praticas}</p>
            </div>
          )}

          {doc.observacao_verificacao && (
            <div
              className={cn(
                "flex items-start gap-2.5 rounded-xl border p-3.5 text-xs",
                doc.status_verificacao === "pendente_upload_manual" ||
                  doc.status_verificacao === "revisao_antiga"
                  ? "border-amber-200 bg-amber-50/70 text-amber-950"
                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]",
              )}
            >
              {doc.status_verificacao === "pendente_upload_manual" ||
              doc.status_verificacao === "revisao_antiga" ? (
                <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600 mt-0.5" />
              ) : (
                <Info className="h-4 w-4 shrink-0 text-[#64748B] mt-0.5" />
              )}
              <div>
                <p className="font-bold">Nota de Verificação</p>
                <p className="mt-0.5 leading-relaxed">{doc.observacao_verificacao}</p>
              </div>
            </div>
          )}

          {isUploadedPdf || isUploadedImage ? (
            <NormaPreview key={doc.id} doc={doc} pdf={isUploadedPdf} />
          ) : doc.has_uploaded_file ? (
            <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-8 text-center">
              <FileText className="h-10 w-10 text-[#11182B]" />
              <div>
                <p className="text-sm font-bold text-[#11182B]">
                  {doc.original_filename || doc.titulo}
                </p>
                <p className="text-xs text-[#64748B]">
                  Formato {doc.formato} · {formatFileSize(doc.file_size)}
                </p>
              </div>
              <NormaDownloadButton doc={doc} variant="navy">Baixar Arquivo Original</NormaDownloadButton>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] p-8 text-center">
              <FileText className="h-9 w-9 text-[#94A3B8]" />
              <div className="max-w-lg space-y-1">
                <p className="text-sm font-bold text-[#11182B]">
                  {doc.url_oficial
                    ? "Documento hospedado no portal oficial da concessionária"
                    : "Nenhum PDF local anexado ainda"}
                </p>
                <p className="text-xs text-[#64748B]">
                  {doc.url_oficial
                    ? "Use o botão abaixo para abrir a fonte oficial em nova aba ou anexe uma cópia em PDF no cofre do AutoSolar IA para consulta interna offline."
                    : "Baixe o arquivo atualizado no portal da distribuidora e clique em 'Anexar / Atualizar PDF' para deixá-lo pronto para toda a equipe."}
                </p>
              </div>
              <div className="flex flex-wrap items-center justify-center gap-2">
                {doc.url_oficial && (
                  <Button asChild variant="navy" size="sm">
                    <a href={doc.url_oficial} target="_blank" rel="noopener noreferrer">
                      <ExternalLink className="h-3.5 w-3.5 text-[#F5A114]" />
                      Abrir Fonte Oficial
                    </a>
                  </Button>
                )}
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    onClose();
                    onAttachFile(doc);
                  }}
                >
                  <Upload className="h-3.5 w-3.5 text-[#D97706]" />
                  Anexar Cópia Local
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
