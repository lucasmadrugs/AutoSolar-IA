"use client";

import React, { useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, ImagePlus, Loader2, Upload } from "lucide-react";

import { resolveAssetUrl } from "@/lib/api";
import { cn } from "@/lib/utils";

interface ImageUploadZoneProps {
  id: string;
  label: string;
  helperText: string;
  accept: string;
  imageUrl: string | null;
  checkerboard?: boolean;
  uploading?: boolean;
  statusMessage?: { type: "success" | "warning" | "error"; text: string } | null;
  onFileSelected: (file: File) => Promise<void>;
}

export function ImageUploadZone({
  id,
  label,
  helperText,
  accept,
  imageUrl,
  checkerboard = false,
  uploading = false,
  statusMessage = null,
  onFileSelected,
}: ImageUploadZoneProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragActive, setDragActive] = useState(false);

  const resolvedUrl = resolveAssetUrl(imageUrl);

  async function handleFiles(files: FileList | null) {
    const file = files?.[0];
    if (!file) return;
    await onFileSelected(file);
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-semibold text-[var(--ink)]">{label}</span>
        {resolvedUrl && (
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            className="app-focus inline-flex min-h-9 cursor-pointer items-center rounded-[var(--radius-stamp)] px-2 text-xs font-semibold text-[var(--amber-700)] transition-colors hover:bg-[var(--amber-bg)] hover:text-[var(--ink)]"
          >
            Substituir imagem
          </button>
        )}
      </div>

      <div
        role="button"
        tabIndex={uploading ? -1 : 0}
        aria-label={`Selecionar arquivo para ${label}`}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && !uploading) {
            e.preventDefault();
            inputRef.current?.click();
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
          await handleFiles(e.dataTransfer.files);
        }}
        onClick={() => !uploading && inputRef.current?.click()}
        className={cn(
          "app-focus relative flex min-h-[144px] cursor-pointer flex-col items-center justify-center rounded-[var(--radius-sheet)] border-2 border-dashed p-4 text-center transition-colors duration-[var(--duration-quick)]",
          dragActive
            ? "border-[var(--amber-600)] bg-[var(--amber-bg)]"
            : "border-[var(--line)] bg-[var(--surface-subtle)]/60 hover:border-[var(--ink-muted)] hover:bg-[var(--surface)]",
          uploading && "pointer-events-none opacity-75",
        )}
      >
        <input
          id={id}
          ref={inputRef}
          type="file"
          accept={accept}
          className="hidden"
          onChange={async (e) => {
            await handleFiles(e.target.files);
            e.target.value = "";
          }}
        />

        {uploading ? (
          <div className="flex flex-col items-center gap-2 text-[var(--ink-muted)]">
            <Loader2 className="h-6 w-6 animate-spin text-[var(--amber-600)]" aria-hidden="true" />
            <span className="text-xs font-medium">Enviando e validando imagem…</span>
          </div>
        ) : resolvedUrl ? (
          <div className="w-full space-y-2">
            <div
              data-document-paper={checkerboard ? undefined : "true"}
              className={cn(
                "mx-auto flex h-24 w-full max-w-[260px] items-center justify-center overflow-hidden rounded-[var(--radius-control)] border border-[var(--border)] p-2",
                checkerboard ? "transparency-checkerboard" : "document-paper",
              )}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={resolvedUrl}
                alt={label}
                className="max-h-20 max-w-full object-contain"
              />
            </div>
            <p className="flex items-center justify-center gap-1.5 text-xs text-[var(--ink-muted)]">
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              Clique ou arraste outro arquivo para atualizar
            </p>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2">
            <div className="flex h-10 w-10 items-center justify-center rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)]">
              <ImagePlus className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="space-y-0.5">
              <p className="text-sm font-semibold text-[var(--ink)]">
                Arraste o arquivo ou{" "}
                <span className="text-[var(--amber-700)] underline decoration-[var(--amber-600)] underline-offset-4">
                  clique para selecionar
                </span>
              </p>
              <p className="text-xs text-[var(--ink-muted)]">{helperText}</p>
            </div>
          </div>
        )}
      </div>

      {statusMessage && (
        <div
          role={statusMessage.type === "error" ? "alert" : "status"}
          className={cn(
            "flex items-start gap-2 rounded-[var(--radius-control)] border px-3 py-2 text-xs leading-relaxed",
            statusMessage.type === "success" &&
              "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]",
            statusMessage.type === "warning" &&
              "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
            statusMessage.type === "error" &&
              "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
          )}
        >
          {statusMessage.type === "success" ? (
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          ) : (
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          )}
          <span>{statusMessage.text}</span>
        </div>
      )}
    </div>
  );
}
