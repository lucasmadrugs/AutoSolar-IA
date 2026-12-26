"use client";

import React from "react";
import { RefreshCw, Search } from "lucide-react";

import { AdminDataTable, type AdminColumn } from "@/components/admin/AdminDataTable";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  formatAuditAction,
  formatAuditMetadata,
  formatDateTimeSaoPaulo,
} from "@/lib/admin-format";
import type {
  AdminAuditItem,
  AdminAuditListResponse,
  AdminAuditSortBy,
  AdminSortDir,
} from "@/lib/admin-types";

export interface AdminAuditViewProps {
  data: AdminAuditListResponse | null;
  loading: boolean;
  error: string | null;
  searchInput: string;
  onSearchInputChange: (value: string) => void;
  actionFilter: string;
  onActionFilterChange: (value: string) => void;
  onSearchSubmit: () => void;
  onClearFilters: () => void;
  hasActiveFilters: boolean;
  sortBy: AdminAuditSortBy;
  sortDir: AdminSortDir;
  onSortChange: (key: AdminAuditSortBy) => void;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
  onRetry?: () => void;
}

const COLUMNS: AdminColumn<AdminAuditItem, AdminAuditSortBy>[] = [
  {
    key: "timestamp",
    label: "Data/hora",
    sortKey: "timestamp",
    render: (row) => (
      <span className="whitespace-nowrap font-mono text-xs text-[var(--ink-muted)]">
        {formatDateTimeSaoPaulo(row.timestamp)}
      </span>
    ),
  },
  {
    key: "actor",
    label: "Ator",
    render: (row) => (
      <div className="min-w-[170px]">
        <p className="font-medium text-[var(--ink)]">{row.actor_name ?? "Sistema"}</p>
        {row.actor_user_id && (
          <p className="mt-0.5 font-mono text-[11px] text-[var(--ink-muted)]">
            ID: {row.actor_user_id.slice(0, 8)}
          </p>
        )}
      </div>
    ),
  },
  {
    key: "acao",
    label: "Ação",
    sortKey: "acao",
    render: (row) => (
      <div className="min-w-[180px]">
        <p className="font-semibold text-[var(--ink)]">{formatAuditAction(row.acao)}</p>
        <p className="mt-0.5 font-mono text-[11px] text-[var(--ink-muted)]">{row.acao}</p>
      </div>
    ),
  },
  {
    key: "entidade",
    label: "Alvo",
    sortKey: "entidade",
    render: (row) => (
      <div className="min-w-[150px]">
        <p className="font-mono text-xs font-medium text-[var(--ink)]">{row.entidade}</p>
        <p className="mt-0.5 font-mono text-[11px] text-[var(--ink-muted)]">
          {row.entidade_id ?? "—"}
        </p>
      </div>
    ),
  },
  {
    key: "resultado",
    label: "Resultado",
    render: () => <Badge variant="outline">Registrado</Badge>,
  },
  {
    key: "metadata",
    label: "Metadados",
    render: (row) => (
      <span className="block max-w-[260px] break-words font-mono text-[11.5px] text-[var(--ink-muted)]">
        {formatAuditMetadata(row.metadata)}
      </span>
    ),
  },
];

export function AdminAuditView({
  data,
  loading,
  error,
  searchInput,
  onSearchInputChange,
  actionFilter,
  onActionFilterChange,
  onSearchSubmit,
  onClearFilters,
  hasActiveFilters,
  sortBy,
  sortDir,
  onSortChange,
  page,
  pageSize,
  onPageChange,
  onPageSizeChange,
  onRetry,
}: AdminAuditViewProps) {
  const actions = data?.available_actions ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-sans text-2xl font-bold tracking-[-0.02em] text-[var(--ink)]">
            Auditoria global
          </h1>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Eventos gravados em normas globais, catálogo global e papéis da plataforma. A tabela{" "}
            <span className="font-mono text-[13px]">audit_logs</span> não possui coluna de resultado nem registra tentativas que falharam; o selo &quot;Registrado&quot; indica apenas que a linha foi gravada. O nome do ator é mantido no beta fechado para distinguir os 2 sócios operadores (e-mail omitido).
          </p>
        </div>
        {onRetry && (
          <Button type="button" variant="outline" size="sm" disabled={loading} onClick={onRetry}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Atualizar
          </Button>
        )}
      </div>

      <form
        onSubmit={(event) => {
          event.preventDefault();
          onSearchSubmit();
        }}
        className="surface-sheet grid gap-3 p-4 md:grid-cols-[1fr_260px_auto] md:items-end"
      >
        <div className="space-y-1.5">
          <label htmlFor="admin-audit-search" className="text-xs font-semibold text-[var(--ink-muted)]">
            Buscar por ação, entidade ou ID do alvo
          </label>
          <Input
            id="admin-audit-search"
            type="search"
            value={searchInput}
            onChange={(event) => onSearchInputChange(event.target.value)}
            placeholder="Ex.: GLOBAL_CATALOG_SYNC"
          />
        </div>
        <div className="space-y-1.5">
          <label htmlFor="admin-audit-action" className="text-xs font-semibold text-[var(--ink-muted)]">
            Filtrar por ação global
          </label>
          <Select
            id="admin-audit-action"
            value={actionFilter}
            onChange={(event) => onActionFilterChange(event.target.value)}
          >
            <option value="ALL">Todas as ações globais</option>
            {actions.map((action) => (
              <option key={action} value={action}>
                {formatAuditAction(action)}
              </option>
            ))}
          </Select>
        </div>
        <div className="flex gap-2">
          <Button type="submit" variant="navy">
            <Search className="h-4 w-4" aria-hidden="true" />
            Buscar
          </Button>
          {hasActiveFilters && (
            <Button type="button" variant="outline" onClick={onClearFilters}>
              Limpar
            </Button>
          )}
        </div>
      </form>

      <AdminDataTable
        caption="Trilha de auditoria de ações globais da plataforma"
        columns={COLUMNS}
        rows={data?.items ?? []}
        rowKey={(row) => row.id}
        loading={loading}
        error={error}
        onRetry={onRetry}
        emptyTitle="Nenhum evento global encontrado"
        emptyDescription="Nenhuma ação global corresponde aos filtros atuais."
        hasActiveFilters={hasActiveFilters}
        onClearFilters={onClearFilters}
        sortBy={sortBy}
        sortDir={sortDir}
        onSortChange={onSortChange}
        page={data?.page ?? page}
        pageSize={data?.page_size ?? pageSize}
        total={data?.total ?? 0}
        totalPages={data?.total_pages ?? 0}
        onPageChange={onPageChange}
        onPageSizeChange={onPageSizeChange}
      />
    </div>
  );
}
