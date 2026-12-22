import * as React from "react";

import { cn } from "@/lib/utils";

export function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div aria-hidden="true" className={cn("t-skeleton", className)} {...props} />;
}

export function SkeletonGroup({
  label = "Carregando informações…",
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { label?: string }) {
  return (
    <div role="status" aria-busy="true" aria-label={label} className={className} {...props}>
      <span className="sr-only">{label}</span>
      {children}
    </div>
  );
}
