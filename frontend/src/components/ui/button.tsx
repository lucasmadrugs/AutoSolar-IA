import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-semibold transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F5A114] focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 cursor-pointer [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default:
          "bg-[#F5A114] text-[#11182B] shadow-xs hover:bg-[#DC8D0A] active:scale-[0.99]",
        navy:
          "bg-[#11182B] text-white shadow-xs hover:bg-[#1C2742] active:scale-[0.99]",
        emerald:
          "bg-[#10B981] text-white shadow-xs hover:bg-[#059669] active:scale-[0.99]",
        outline:
          "border border-[#E2E8F0] bg-white text-[#11182B] shadow-xs hover:bg-[#F8FAFC] hover:border-[#CBD5E1]",
        secondary:
          "bg-[#F1F5F9] text-[#11182B] hover:bg-[#E2E8F0]",
        ghost:
          "text-[#475569] hover:bg-[#F1F5F9] hover:text-[#11182B]",
        destructive:
          "bg-red-600 text-white shadow-xs hover:bg-red-700",
      },
      size: {
        default: "h-10 px-4 py-2",
        sm: "h-8 rounded-md px-3 text-xs",
        lg: "h-11 rounded-lg px-6 text-sm",
        icon: "h-9 w-9",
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
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
