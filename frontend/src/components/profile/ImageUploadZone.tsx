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
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wide text-[#334155]">{label}</span>
        {resolvedUrl && (
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            className="text-xs font-semibold text-[#D97706] hover:text-[#B45309] transition-colors cursor-pointer"
          >
            Substituir imagem
          </button>
        )}
      </div>

      <div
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
          "relative flex min-h-[144px] cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-4 text-center transition-all",
          dragActive
            ? "border-[#F59E0B] bg-[#FEF3C7]/40"
            : "border-[#CBD5E1] bg-[#F8FAFC] hover:border-[#94A3B8] hover:bg-white",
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
          <div className="flex flex-col items-center gap-2 text-[#475569]">
            <Loader2 className="h-6 w-6 animate-spin text-[#F59E0B]" />
            <span className="text-xs font-medium">Enviando e validando imagem...</span>
          </div>
        ) : resolvedUrl ? (
          <div className="w-full space-y-2">
            <div
              className={cn(
                "mx-auto flex h-24 w-full max-w-[260px] items-center justify-center rounded-lg border border-[#E2E8F0] p-2 overflow-hidden",
                checkerboard ? "transparency-checkerboard" : "bg-white",
              )}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={resolvedUrl}
                alt={label}
                className="max-h-20 max-w-full object-contain"
              />
            </div>
            <p className="text-xs text-[#64748B] flex items-center justify-center gap-1.5">
              <Upload className="h-3.5 w-3.5" />
              Clique ou arraste outro arquivo para atualizar
            </p>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white border border-[#E2E8F0] text-[#475569] shadow-xs">
              <ImagePlus className="h-5 w-5" />
            </div>
            <div className="space-y-0.5">
              <p className="text-sm font-semibold text-[#0F172A]">
                Arraste o arquivo ou <span className="text-[#D97706]">clique para selecionar</span>
              </p>
              <p className="text-xs text-[#64748B]">{helperText}</p>
            </div>
          </div>
        )}
      </div>

      {statusMessage && (
        <div
          className={cn(
            "flex items-start gap-2 rounded-lg border px-3 py-2 text-xs leading-relaxed",
            statusMessage.type === "success" && "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]",
            statusMessage.type === "warning" && "border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]",
            statusMessage.type === "error" && "border-red-200 bg-red-50 text-red-700",
          )}
        >
          {statusMessage.type === "success" ? (
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          ) : (
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          )}
          <span>{statusMessage.text}</span>
        </div>
      )}
    </div>
  );
}
