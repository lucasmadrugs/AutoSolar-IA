"use client";

import React, { useId } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight, Inbox } from "lucide-react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { StatusAlert } from "@/components/ui/status-alert";
import { TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatAdminInteger } from "@/lib/admin-format";
import type { AdminSortDir } from "@/lib/admin-types";
import { cn } from "@/lib/utils";

export interface AdminColumn<T, S extends string> {
  key: string;
  label: string;
  sortKey?: S;
  numeric?: boolean;
  className?: string;
  render: (row: T) => React.ReactNode;
}

export interface AdminDataTableProps<T, S extends string> {
  caption: string;
  columns: AdminColumn<T, S>[];
  rows: T[];
  rowKey: (row: T) => string;
  loading: boolean;
  error: string | null;
  onRetry?: () => void;
  emptyTitle: string;
  emptyDescription: string;
  hasActiveFilters?: boolean;
  onClearFilters?: () => void;
  sortBy: S;
  sortDir: AdminSortDir;
  onSortChange: (key: S) => void;
  page: number;
  pageSize: number;
  total: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
}

export function AdminDataTable<T, S extends string>({
  caption,
  columns,
  rows,
  rowKey,
  loading,
  error,
  onRetry,
  emptyTitle,
  emptyDescription,
  hasActiveFilters = false,
  onClearFilters,
  sortBy,
  sortDir,
  onSortChange,
  page,
  pageSize,
  total,
  totalPages,
  onPageChange,
  onPageSizeChange,
}: AdminDataTableProps<T, S>) {
  const captionId = useId();
  const pageSizeId = useId();
  const sortableHintId = useId();

  const startItem = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const endItem = Math.min(total, page * pageSize);

  const activeColumnLabel =
    columns.find((col) => col.sortKey === sortBy)?.label ?? sortBy;
  const statusText = loading
    ? "Carregando registros…"
    : error
      ? `Erro ao carregar registros: ${error}`
      : total === 0
        ? "Nenhum registro encontrado."
        : `Mostrando ${startItem} a ${endItem} de ${total} registros. Ordenado por ${activeColumnLabel}, ${sortDir === "asc" ? "crescente" : "decrescente"}.`;

  return (
    <div className="space-y-3">
      <div role="status" aria-live="polite" className="sr-only">
        {statusText}
      </div>
      <span id={sortableHintId} className="sr-only">
        Ordenável
      </span>

      {error ? (
        <StatusAlert
          severity="blocking"
          title="Não foi possível carregar os dados"
          description={error}
          action={
            onRetry ? (
              <Button type="button" variant="outline" size="sm" onClick={onRetry}>
                Tentar novamente
              </Button>
            ) : undefined
          }
        />
      ) : loading ? (
        <div className="surface-sheet p-5">
          <SkeletonGroup label={`Carregando ${caption.toLowerCase()}…`} className="space-y-3">
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-11 w-full" />
            <Skeleton className="h-11 w-full" />
            <Skeleton className="h-11 w-full" />
            <Skeleton className="h-11 w-full" />
          </SkeletonGroup>
        </div>
      ) : rows.length === 0 ? (
        <EmptyState
          icon={Inbox}
          title={emptyTitle}
          description={emptyDescription}
          action={
            hasActiveFilters && onClearFilters ? (
              <Button type="button" variant="outline" size="sm" onClick={onClearFilters}>
                Limpar filtros
              </Button>
            ) : undefined
          }
        />
      ) : (
        <>
          <div
            role="region"
            aria-labelledby={captionId}
            tabIndex={0}
            className="relative w-full overflow-x-auto rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-[var(--ink)]"
          >
            <table className="w-full min-w-[720px] border-separate border-spacing-0 text-sm text-[var(--ink)]">
              <caption id={captionId} className="sr-only">
                {caption}
              </caption>
              <TableHeader className="sticky top-0 z-10">
                <TableRow className="hover:bg-transparent">
                  {columns.map((col) => {
                    const isSorted = col.sortKey !== undefined && col.sortKey === sortBy;
                    const ariaSort = isSorted
                      ? sortDir === "asc"
                        ? "ascending"
                        : "descending"
                      : undefined;
                    const SortIcon = isSorted
                      ? sortDir === "asc"
                        ? ArrowUp
                        : ArrowDown
                      : ArrowUpDown;

                    return (
                      <TableHead
                        key={col.key}
                        scope="col"
                        numeric={col.numeric}
                        aria-sort={ariaSort}
                        className={cn(
                          "border-b border-[var(--line)] bg-[var(--surface-subtle)]",
                          col.sortKey && "p-0",
                          col.className,
                        )}
                      >
                        {col.sortKey ? (
                          <button
                            type="button"
                            aria-describedby={sortableHintId}
                            onClick={() => onSortChange(col.sortKey!)}
                            className={cn(
                              "flex min-h-11 w-full cursor-pointer items-center gap-1.5 px-4 text-xs font-semibold text-[var(--ink-muted)] transition-colors hover:bg-[var(--surface-hover)] hover:text-[var(--ink)] focus-visible:outline-[3px] focus-visible:-outline-offset-2 focus-visible:outline-[var(--ink)]",
                              col.numeric && "justify-end",
                              isSorted && "text-[var(--ink)]",
                            )}
                          >
                            <span>{col.label}</span>
                            <SortIcon
                              aria-hidden="true"
                              className={cn(
                                "h-3.5 w-3.5 shrink-0",
                                isSorted ? "text-[var(--amber-700)]" : "text-[var(--ink-subtle)]",
                              )}
                            />
                          </button>
                        ) : (
                          col.label
                        )}
                      </TableHead>
                    );
                  })}
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((row) => (
                  <TableRow key={rowKey(row)}>
                    {columns.map((col) => (
                      <TableCell
                        key={col.key}
                        numeric={col.numeric}
                        className={col.className}
                      >
                        {col.render(row)}
                      </TableCell>
                    ))}
                  </TableRow>
                ))}
              </TableBody>
            </table>
          </div>

          <div className="flex flex-col gap-3 pt-1 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-[var(--ink-muted)] tabular-nums">
              Mostrando <span className="font-semibold text-[var(--ink)]">{formatAdminInteger(startItem)}</span>
              –<span className="font-semibold text-[var(--ink)]">{formatAdminInteger(endItem)}</span> de{" "}
              <span className="font-semibold text-[var(--ink)]">{formatAdminInteger(total)}</span> registros
            </p>

            <div className="flex flex-wrap items-center gap-3">
              <div className="flex items-center gap-2">
                <label htmlFor={pageSizeId} className="whitespace-nowrap text-xs font-medium text-[var(--ink-muted)]">
                  Por página
                </label>
                <div className="w-24">
                  <Select
                    id={pageSizeId}
                    value={String(pageSize)}
                    onChange={(event) => onPageSizeChange(Number(event.target.value))}
                    className="min-h-9 py-1.5 text-xs"
                  >
                    <option value="20">20</option>
                    <option value="50">50</option>
                    <option value="100">100</option>
                  </Select>
                </div>
              </div>

              <div className="flex items-center gap-1.5">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => onPageChange(page - 1)}
                >
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                  Anterior
                </Button>
                <span className="px-2 text-xs font-medium text-[var(--ink-muted)] tabular-nums">
                  Página {formatAdminInteger(page)} de {formatAdminInteger(Math.max(1, totalPages))}
                </span>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={totalPages <= 1 || page >= totalPages}
                  onClick={() => onPageChange(page + 1)}
                >
                  Próxima
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
