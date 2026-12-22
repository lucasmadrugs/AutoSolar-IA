import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";

import { cn } from "@/lib/utils";

const buttonVariants = cva(
  [
    "inline-flex items-center justify-center gap-2 whitespace-nowrap text-sm font-semibold",
    "transition-[color,background-color,border-color,box-shadow,transform]",
    "duration-[var(--duration-quick)] ease-[var(--ease-smooth-out)]",
    "focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-[var(--ink)] focus-visible:shadow-[var(--focus-halo)]",
    "active:translate-y-px disabled:pointer-events-none disabled:opacity-55 cursor-pointer",
    "[&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
    "motion-reduce:transition-none motion-reduce:active:translate-y-0",
  ].join(" "),
  {
    variants: {
      variant: {
        default:
          "bg-[linear-gradient(180deg,var(--amber-400),var(--amber-500))] text-[var(--ink)] shadow-[inset_0_1px_0_rgb(255_255_255/0.55)] hover:bg-[linear-gradient(180deg,var(--amber-500),var(--amber-600))]",
        navy:
          "bg-[var(--navy-950)] text-[var(--surface)] shadow-[var(--shadow-sheet)] hover:bg-[var(--navy-800)] focus-visible:outline-[var(--amber-500)]",
        emerald:
          "bg-[var(--success)] text-[var(--surface)] shadow-[var(--shadow-sheet)] hover:bg-[var(--success-text)]",
        outline:
          "border border-[var(--line)] bg-[var(--surface)] text-[var(--ink)] shadow-[var(--shadow-sheet)] hover:border-[var(--ink-muted)] hover:bg-[var(--surface-subtle)]",
        secondary:
          "border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)] hover:border-[var(--line)] hover:bg-[#ede7d9]",
        ghost:
          "text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]",
        destructive:
          "bg-[var(--danger)] text-[var(--surface)] shadow-[var(--shadow-sheet)] hover:bg-[var(--danger-text)]",
      },
      size: {
        default: "min-h-11 rounded-[var(--radius-control)] px-4 py-2.5",
        sm: "min-h-9 rounded-[var(--radius-stamp)] px-3 py-1.5 text-xs",
        lg: "min-h-12 rounded-[var(--radius-pill)] px-6 py-3 text-[15px]",
        icon: "min-h-11 min-w-11 rounded-[var(--radius-control)] p-0",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
  loading?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, loading = false, disabled, children, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    const isDisabled = disabled || loading;

    if (asChild) {
      return (
        <Comp
          className={cn(buttonVariants({ variant, size, className }))}
          ref={ref}
          aria-busy={loading || undefined}
          {...props}
        >
          {children}
        </Comp>
      );
    }

    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        disabled={isDisabled}
        aria-busy={loading || undefined}
        {...props}
      >
        {loading && (
          <Loader2
            className="h-4 w-4 animate-spin motion-reduce:animate-none"
            aria-hidden="true"
          />
        )}
        {children}
      </Comp>
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
