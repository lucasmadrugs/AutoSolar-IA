import * as React from "react";

import { cn } from "@/lib/utils";

const Textarea = React.forwardRef<HTMLTextAreaElement, React.ComponentProps<"textarea">>(
  ({ className, ...props }, ref) => {
    return (
      <textarea
        className={cn(
          "flex min-h-[96px] w-full rounded-[var(--radius-control)] border border-[var(--control-border)] bg-[var(--surface)] px-3.5 py-2.5 text-sm leading-relaxed text-[var(--ink)] shadow-[var(--shadow-sheet)] transition-[border-color,background-color] duration-[var(--duration-quick)] ease-[var(--ease-smooth-out)] placeholder:text-[var(--ink-subtle)] focus-visible:border-[var(--ink)] focus-visible:outline-[3px] focus-visible:outline-offset-1 focus-visible:outline-[var(--ink)] aria-[invalid=true]:border-[var(--danger-icon)] aria-[invalid=true]:bg-[var(--danger-bg)] disabled:cursor-not-allowed disabled:bg-[var(--surface-subtle)] disabled:opacity-65 motion-reduce:transition-none",
          className,
        )}
        ref={ref}
        {...props}
      />
    );
  },
);
Textarea.displayName = "Textarea";

export { Textarea };
