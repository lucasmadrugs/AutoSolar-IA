import * as React from "react";
import { ChevronDown } from "lucide-react";

import { cn } from "@/lib/utils";

export type SelectProps = React.SelectHTMLAttributes<HTMLSelectElement>;

const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  ({ className, children, ...props }, ref) => {
    return (
      <div className="relative">
        <select
          ref={ref}
          className={cn(
            "flex min-h-11 w-full appearance-none rounded-[var(--radius-control)] border border-[var(--control-border)] bg-[var(--surface)] px-3.5 pr-10 py-2.5 text-sm text-[var(--ink)] shadow-[var(--shadow-sheet)] transition-[border-color,background-color] duration-[var(--duration-quick)] ease-[var(--ease-smooth-out)] focus-visible:border-[var(--ink)] focus-visible:outline-[3px] focus-visible:outline-offset-1 focus-visible:outline-[var(--ink)] aria-[invalid=true]:border-[var(--danger-icon)] aria-[invalid=true]:bg-[var(--danger-bg)] disabled:cursor-not-allowed disabled:bg-[var(--surface-subtle)] disabled:opacity-65 motion-reduce:transition-none",
            className,
          )}
          {...props}
        >
          {children}
        </select>
        <ChevronDown
          aria-hidden="true"
          className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-muted)]"
        />
      </div>
    );
  },
);
Select.displayName = "Select";

export { Select };
