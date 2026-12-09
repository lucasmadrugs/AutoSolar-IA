import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-md border px-2.5 py-0.5 text-xs font-semibold transition-colors",
  {
    variants: {
      variant: {
        default: "border-[#E2E8F0] bg-[#F1F5F9] text-[#11182B]",
        navy: "border-[#11182B] bg-[#11182B] text-white",
        amber: "border-[#FDE68A] bg-[#FEF3C7] text-[#92400E]",
        emerald: "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]",
        outline: "border-[#CBD5E1] bg-white text-[#475569]",
        destructive: "border-red-200 bg-red-50 text-red-700",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
