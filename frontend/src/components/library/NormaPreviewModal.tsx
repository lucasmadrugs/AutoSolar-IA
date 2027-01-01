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
import { Dialog } from "@/components/ui/dialog";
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
      <div role="alert" className="space-y-2 rounded-[var(--radius-sheet)] border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4 text-sm text-[var(--warning-text)]">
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
  if (!url) return <p role="status" className="p-4 text-sm text-[var(--ink-muted)]">Carregando arquivo…</p>;
  return (
    <div className="overflow-hidden rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface-subtle)] p-2">
      {pdf ? (
        <iframe
          title={doc.titulo}
          src={url}
          data-document-paper="true"
          className="document-paper h-[520px] w-full rounded-[var(--radius-control)] border-0"
        />
      ) : (
        <div
          data-document-paper="true"
          className="document-paper mx-auto flex w-fit max-w-full justify-center rounded-[var(--radius-control)] p-3"
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={url} alt={doc.titulo} className="max-h-[540px] w-auto" />
        </div>
      )}
    </div>
  );
}

export function NormaPreviewModal({ doc, onClose, onAttachFile }: NormaPreviewModalProps) {
  const catMeta = doc ? NORMA_CATEGORIA_MAP[doc.categoria] : undefined;
  const stMeta = doc ? NORMA_STATUS_META[doc.status_verificacao] : undefined;
  const isUploadedPdf = Boolean(
    doc &&
      doc.has_uploaded_file &&
      (doc.formato.toUpperCase() === "PDF" ||
        (doc.original_filename || "").toLowerCase().endsWith(".pdf")),
  );
  const isUploadedImage = Boolean(
    doc &&
      doc.has_uploaded_file &&
      (doc.formato.toUpperCase() === "PNG" ||
        /\.(png|jpe?g|webp)$/i.test(doc.original_filename || "")),
  );

  return (
    <Dialog
      open={Boolean(doc)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      labelledBy="norma-preview-modal-title"
      className="w-[min(960px,95vw)] max-h-[92dvh] p-0"
    >
      {doc && stMeta && (
        <div
          id="modal-norma-preview"
          className="flex min-h-0 flex-1 flex-col overflow-hidden bg-[var(--surface)]"
        >
          {/* Header */}
          <div className="flex items-start justify-between gap-3 border-b border-[var(--border)] bg-[var(--chrome-dark)] px-5 py-4 text-[var(--on-dark)]">
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-1.5">
                <span
                  className={cn(
                    "inline-flex items-center rounded-[var(--radius-stamp)] border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide",
                    catMeta?.badgeClass || "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)]",
                  )}
                >
                  {catMeta?.shortBadge || doc.categoria_label}
                </span>
                <span className="rounded-[var(--radius-stamp)] bg-[var(--on-dark)]/15 px-2 py-0.5 font-mono text-[10px] font-bold text-[var(--on-dark)]">
                  {doc.formato}
                </span>
                {doc.codigo_norma && (
                  <span className="font-mono text-[11px] font-semibold text-[var(--amber-400)]">
                    {doc.codigo_norma}
                  </span>
                )}
                <span className="text-[11px] text-[var(--on-dark)]/75">
                  · {doc.concessionaria_sigla || "Base Nacional"}
                </span>
              </div>
              <h2
                id="norma-preview-modal-title"
                className="font-sans text-base font-extrabold leading-snug sm:text-lg"
              >
                {doc.titulo}
              </h2>
            </div>

            <button
              type="button"
              onClick={onClose}
              aria-label="Fechar visualização"
              className="app-focus-dark -mr-1.5 -mt-1 flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-[var(--radius-pill)] bg-[var(--on-dark)]/10 text-[var(--on-dark)]/85 transition-colors hover:bg-[var(--on-dark)]/20 hover:text-[var(--on-dark)]"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          {/* Body */}
          <div className="flex-1 overflow-y-auto p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] px-4 py-3 text-xs">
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
              <span className="text-[var(--ink-muted)]">
                Revisão:{" "}
                <strong className="text-[var(--ink)]">
                  {doc.revisao || "Revisão não informada"}
                </strong>
              </span>
              {doc.data_publicacao && (
                <span className="text-[var(--ink-muted)]">
                  Publicação: <strong className="text-[var(--ink)]">{doc.data_publicacao}</strong>
                </span>
              )}
              <span className="text-[var(--ink-muted)]">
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
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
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
                <Upload className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                Anexar / Atualizar PDF
              </Button>
            </div>
          </div>

          {doc.resumo_exigencias && (
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
              <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                Resumo Técnico &amp; Impacto no Projeto
              </p>
              <p className="mt-1.5 text-sm leading-relaxed text-[var(--ink)]">
                {doc.resumo_exigencias}
              </p>
            </div>
          )}

          {doc.notas_praticas && (
            <div className="rounded-xl border border-[var(--line)] bg-[var(--surface-subtle)] p-4">
              <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--navy-800)]">
                Notas Práticas do Escritório
              </p>
              <p className="mt-1 text-xs leading-relaxed text-[var(--ink)]">{doc.notas_praticas}</p>
            </div>
          )}

          {doc.observacao_verificacao && (
            <div
              className={cn(
                "flex items-start gap-2.5 rounded-xl border p-3.5 text-xs",
                doc.status_verificacao === "pendente_upload_manual" ||
                  doc.status_verificacao === "revisao_antiga"
                  ? "border-[var(--amber-border)] bg-[var(--amber-bg)]/70 text-[var(--warning-text)]"
                  : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
              )}
            >
              {doc.status_verificacao === "pendente_upload_manual" ||
              doc.status_verificacao === "revisao_antiga" ? (
                <AlertTriangle className="h-4 w-4 shrink-0 text-[var(--amber-700)] mt-0.5" aria-hidden="true" />
              ) : (
                <Info className="h-4 w-4 shrink-0 text-[var(--ink-muted)] mt-0.5" aria-hidden="true" />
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
            <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-8 text-center">
              <FileText className="h-10 w-10 text-[var(--ink)]" aria-hidden="true" />
              <div>
                <p className="text-sm font-bold text-[var(--ink)]">
                  {doc.original_filename || doc.titulo}
                </p>
                <p className="text-xs text-[var(--ink-muted)]">
                  Formato {doc.formato} · {formatFileSize(doc.file_size)}
                </p>
              </div>
              <NormaDownloadButton doc={doc} variant="navy">Baixar Arquivo Original</NormaDownloadButton>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-[var(--line)] bg-[var(--surface-subtle)] p-8 text-center">
              <FileText className="h-9 w-9 text-[var(--ink-muted)]" aria-hidden="true" />
              <div className="max-w-lg space-y-1">
                <p className="text-sm font-bold text-[var(--ink)]">
                  {doc.url_oficial
                    ? "Documento hospedado no portal oficial da concessionária"
                    : "Nenhum PDF local anexado ainda"}
                </p>
                <p className="text-xs text-[var(--ink-muted)]">
                  {doc.url_oficial
                    ? "Use o botão abaixo para abrir a fonte oficial em nova aba ou anexe uma cópia em PDF no cofre do AutoSolar IA para consulta interna offline."
                    : "Baixe o arquivo atualizado no portal da distribuidora e clique em 'Anexar / Atualizar PDF' para deixá-lo pronto para toda a equipe."}
                </p>
              </div>
              <div className="flex flex-wrap items-center justify-center gap-2">
                {doc.url_oficial && (
                  <Button asChild variant="navy" size="sm">
                    <a href={doc.url_oficial} target="_blank" rel="noopener noreferrer">
                      <ExternalLink className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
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
                  <Upload className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                  Anexar Cópia Local
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>
      )}
    </Dialog>
  );
}
