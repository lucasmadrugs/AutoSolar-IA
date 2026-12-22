import * as React from "react";

import { cn } from "@/lib/utils";

export interface TableProps extends React.TableHTMLAttributes<HTMLTableElement> {
  /** Rótulo acessível da região rolável da tabela. */
  regionLabel?: string;
  wrapperClassName?: string;
}

const Table = React.forwardRef<HTMLTableElement, TableProps>(
  ({ className, regionLabel, wrapperClassName, ...props }, ref) => (
    <div
      role="region"
      aria-label={regionLabel}
      tabIndex={regionLabel ? 0 : undefined}
      className={cn(
        "relative w-full overflow-x-auto rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-[var(--ink)]",
        wrapperClassName,
      )}
    >
      <table
        ref={ref}
        className={cn("w-full caption-bottom border-collapse text-sm text-[var(--ink)]", className)}
        {...props}
      />
    </div>
  ),
);
Table.displayName = "Table";

const TableHeader = React.forwardRef<
  HTMLTableSectionElement,
  React.HTMLAttributes<HTMLTableSectionElement>
>(({ className, ...props }, ref) => (
  <thead
    ref={ref}
    className={cn("bg-[var(--surface-subtle)] border-b border-[var(--line)]", className)}
    {...props}
  />
));
TableHeader.displayName = "TableHeader";

const TableBody = React.forwardRef<
  HTMLTableSectionElement,
  React.HTMLAttributes<HTMLTableSectionElement>
>(({ className, ...props }, ref) => (
  <tbody
    ref={ref}
    className={cn("divide-y divide-[var(--border)] [&_tr:last-child]:border-b-0", className)}
    {...props}
  />
));
TableBody.displayName = "TableBody";

const TableRow = React.forwardRef<HTMLTableRowElement, React.HTMLAttributes<HTMLTableRowElement>>(
  ({ className, ...props }, ref) => (
    <tr
      ref={ref}
      className={cn(
        "transition-colors duration-[var(--duration-quick)] hover:bg-[var(--surface-subtle)]/70 data-[state=selected]:bg-[var(--amber-bg)]/60",
        className,
      )}
      {...props}
    />
  ),
);
TableRow.displayName = "TableRow";

export interface TableHeadProps extends React.ThHTMLAttributes<HTMLTableCellElement> {
  numeric?: boolean;
}

const TableHead = React.forwardRef<HTMLTableCellElement, TableHeadProps>(
  ({ className, numeric = false, scope = "col", ...props }, ref) => (
    <th
      ref={ref}
      scope={scope}
      className={cn(
        "h-11 px-4 text-left align-middle text-xs font-semibold text-[var(--ink-muted)] whitespace-nowrap",
        numeric && "text-right",
        className,
      )}
      {...props}
    />
  ),
);
TableHead.displayName = "TableHead";

export interface TableCellProps extends React.TdHTMLAttributes<HTMLTableCellElement> {
  numeric?: boolean;
  /** Usa JetBrains Mono apenas para códigos, normas, revisões, coordenadas e grandezas técnicas. */
  technical?: boolean;
}

const TableCell = React.forwardRef<HTMLTableCellElement, TableCellProps>(
  ({ className, numeric = false, technical = false, ...props }, ref) => (
    <td
      ref={ref}
      className={cn(
        "px-4 py-3 align-middle text-sm text-[var(--ink)] tabular-nums",
        numeric && "text-right",
        technical && "font-mono text-[13px]",
        className,
      )}
      {...props}
    />
  ),
);
TableCell.displayName = "TableCell";

const TableCaption = React.forwardRef<
  HTMLTableCaptionElement,
  React.HTMLAttributes<HTMLTableCaptionElement>
>(({ className, ...props }, ref) => (
  <caption
    ref={ref}
    className={cn("border-t border-[var(--border)] px-4 py-3 text-left text-xs text-[var(--ink-muted)]", className)}
    {...props}
  />
));
TableCaption.displayName = "TableCaption";

export { Table, TableHeader, TableBody, TableRow, TableHead, TableCell, TableCaption };
