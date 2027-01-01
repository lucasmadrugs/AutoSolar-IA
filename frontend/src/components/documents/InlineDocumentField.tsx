"use client";

import React from "react";
import type { MappedSlotId } from "@/lib/documentEditorRules";
import { cn } from "@/lib/utils";

export interface InlineDocumentFieldProps {
  id: string;
  name: string;
  label: string;
  value: string;
  onChange: (nextValue: string) => void;
  onBlur?: () => void;
  onEnterFlush?: () => void;
  required?: boolean;
  missing?: boolean;
  error?: string | null;
  hint?: string;
  placeholder?: string;
  multiline?: boolean;
  rows?: number;
  type?: "text" | "number";
  inputMode?: React.HTMLAttributes<HTMLInputElement>["inputMode"];
  maxLength?: number;
  min?: number;
  max?: number;
  step?: number;
  options?: string[];
  mono?: boolean;
  mappedSlot?: MappedSlotId;
  readOnly?: boolean;
  hideVisibleLabel?: boolean;
  className?: string;
}

export function InlineDocumentField({
  id,
  name,
  label,
  value,
  onChange,
  onBlur,
  onEnterFlush,
  required = false,
  missing = false,
  error = null,
  hint,
  placeholder,
  multiline = false,
  rows = 3,
  type = "text",
  inputMode,
  maxLength,
  min,
  max,
  step,
  options,
  mono = false,
  mappedSlot,
  readOnly = false,
  hideVisibleLabel = false,
  className,
}: InlineDocumentFieldProps) {
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;

  const visualState = error
    ? "bg-[#fef2f2]! text-[#111111]! border-[1.5px] border-[#991b1b]!"
    : missing
      ? "bg-[#fffbeb]! text-[#111111]! border border-dashed border-[#92400e]!"
      : "bg-[#ffffff]! text-[#111111]! border border-[#767676]!";

  const baseControlClass = cn(
    "w-full min-w-0 rounded-none px-2 py-1.5 text-base leading-snug transition-colors sm:text-[13px]",
    multiline ? "min-h-16 resize-y" : "min-h-11 sm:min-h-8",
    mono && "[font-family:Liberation_Mono,DejaVu_Sans_Mono,ui-monospace,monospace] tabular-nums",
    "placeholder:text-[#595959]! focus-visible:outline-[3px] focus-visible:outline-solid focus-visible:outline-[#111111]! focus-visible:outline-offset-2",
    readOnly && "bg-[#f5f5f5]! text-[#333333]! border-[#bdbdbd]! cursor-default",
    visualState,
    className,
  );

  const sharedDataAttrs = {
    "data-mapped-slot": mappedSlot,
    "data-field-missing": missing ? "true" : "false",
  };

  const handleSingleLineKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" && !event.nativeEvent.isComposing) {
      onEnterFlush?.();
    }
  };

  return (
    <div className="min-w-0 space-y-1">
      {!hideVisibleLabel && (
        <div className="flex flex-wrap items-center justify-between gap-1.5">
          <label
            htmlFor={id}
            className="text-[11px] font-bold uppercase tracking-[0.02em] text-[#333333]!"
          >
            {label}
            {required && (
              <span aria-hidden="true" className="ml-0.5 text-[#991b1b]!">
                *
              </span>
            )}
          </label>
          {missing && !error && (
            <span className="inline-block border border-[#92400e]! bg-[#fffbeb]! px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-[0.02em] text-[#78350f]!">
              Pendente
            </span>
          )}
        </div>
      )}

      {hideVisibleLabel && missing && !error && (
        <span className="inline-block border border-[#92400e]! bg-[#fffbeb]! px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-[0.02em] text-[#78350f]!">
          Pendente
        </span>
      )}

      {options ? (
        <select
          id={id}
          name={name}
          value={value}
          required={required}
          disabled={readOnly}
          aria-invalid={error ? "true" : "false"}
          aria-describedby={describedBy}
          onChange={(e) => onChange(e.target.value)}
          onBlur={onBlur}
          className={baseControlClass}
          {...sharedDataAttrs}
        >
          <option value="">{placeholder || "Selecionar…"}</option>
          {options.map((opt) => (
            <option key={opt} value={opt}>
              {opt}
            </option>
          ))}
        </select>
      ) : multiline ? (
        <textarea
          id={id}
          name={name}
          rows={rows}
          value={value}
          required={required}
          readOnly={readOnly}
          maxLength={maxLength}
          placeholder={placeholder}
          aria-invalid={error ? "true" : "false"}
          aria-describedby={describedBy}
          onChange={(e) => onChange(e.target.value)}
          onBlur={onBlur}
          className={baseControlClass}
          {...sharedDataAttrs}
        />
      ) : (
        <input
          id={id}
          name={name}
          type={type}
          inputMode={inputMode}
          value={value}
          required={required}
          readOnly={readOnly}
          maxLength={maxLength}
          min={min}
          max={max}
          step={step}
          placeholder={placeholder}
          aria-invalid={error ? "true" : "false"}
          aria-describedby={describedBy}
          onChange={(e) => onChange(e.target.value)}
          onBlur={onBlur}
          onKeyDown={handleSingleLineKeyDown}
          className={baseControlClass}
          {...sharedDataAttrs}
        />
      )}

      {hint && (
        <p id={hintId} className="m-0 text-[11px] leading-snug text-[#444444]!">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="m-0 text-[11px] font-semibold leading-snug text-[#991b1b]!">
          Erro: {error}
        </p>
      )}
    </div>
  );
}
