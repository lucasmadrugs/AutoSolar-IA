import * as React from "react";

import { cn } from "@/lib/utils";

const Input = React.forwardRef<HTMLInputElement, React.ComponentProps<"input">>(
  ({ className, type, ...props }, ref) => {
    return (
      <input
        type={type}
        className={cn(
          "flex h-10 w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#11182B] shadow-xs transition-colors placeholder:text-[#94A3B8] focus-visible:outline-none focus-visible:border-[#F5A114] focus-visible:ring-2 focus-visible:ring-[#F5A114]/25 disabled:cursor-not-allowed disabled:bg-[#F8FAFC] disabled:opacity-60",
          className,
        )}
        ref={ref}
        {...props}
      />
    );
  },
);
Input.displayName = "Input";

export { Input };
