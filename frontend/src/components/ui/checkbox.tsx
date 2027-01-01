"use client";

import * as React from "react";
import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

export interface CheckboxProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> {
  label?: React.ReactNode;
  description?: React.ReactNode;
}

const Checkbox = React.forwardRef<HTMLInputElement, CheckboxProps>(
  ({ className, id, label, description, disabled, ...props }, ref) => {
    const generatedId = React.useId();
    const inputId = id ?? generatedId;

    const control = (
      <span className="relative inline-flex h-5 w-5 shrink-0 items-center justify-center">
        <input
          ref={ref}
          id={inputId}
          type="checkbox"
          disabled={disabled}
          className={cn(
            "peer absolute inset-0 h-full w-full cursor-pointer opacity-0 disabled:cursor-not-allowed",
            className,
          )}
          {...props}
        />
        <span
          aria-hidden="true"
          className={cn(
            "pointer-events-none flex h-5 w-5 items-center justify-center rounded-[5px] border border-[var(--line)] bg-[var(--surface)] text-[var(--control-checked-fg)] transition-[background-color,border-color] duration-[var(--duration-quick)] ease-[var(--ease-smooth-out)] motion-reduce:transition-none",
            "peer-checked:border-[var(--control-checked-bg)] peer-checked:bg-[var(--control-checked-bg)]",
            "peer-aria-[invalid=true]:border-[var(--danger)] peer-aria-[invalid=true]:bg-[var(--danger-bg)]",
            "peer-focus-visible:outline-[3px] peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[var(--focus-ring)] peer-focus-visible:shadow-[var(--focus-halo)]",
            "peer-disabled:opacity-55",
            "[&_svg]:opacity-0 peer-checked:[&_svg]:opacity-100",
          )}
        >
          <Check className="h-3.5 w-3.5 stroke-[3]" aria-hidden="true" />
        </span>
      </span>
    );

    if (!label && !description) {
      return (
        <label
          htmlFor={inputId}
          className={cn(
            "inline-flex min-h-11 min-w-11 items-center justify-center",
            disabled ? "cursor-not-allowed" : "cursor-pointer",
          )}
        >
          {control}
        </label>
      );
    }

    return (
      <label
        htmlFor={inputId}
        className={cn(
          "flex min-h-11 items-start gap-3 py-2 text-sm text-[var(--ink)] select-none",
          disabled ? "cursor-not-allowed opacity-65" : "cursor-pointer",
        )}
      >
        <span className="mt-0.5 flex shrink-0 items-center">{control}</span>
        <span className="min-w-0 space-y-0.5 leading-snug">
          {label && <span className="block font-medium text-[var(--ink)]">{label}</span>}
          {description && (
            <span className="block text-xs leading-relaxed text-[var(--ink-muted)]">
              {description}
            </span>
          )}
        </span>
      </label>
    );
  },
);
Checkbox.displayName = "Checkbox";

export { Checkbox };
