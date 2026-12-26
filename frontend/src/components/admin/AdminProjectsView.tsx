"use client";

import React from "react";
import { RefreshCw, Search } from "lucide-react";

import { AdminDataTable, type AdminColumn } from "@/components/admin/AdminDataTable";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  formatAdminInteger,
  formatDateTimeSaoPaulo,
  formatProjectStatus,
} from "@/lib/admin-format";
import type {
  AdminProjectItem,
  AdminProjectListResponse,
  AdminProjectSortBy,
  AdminSortDir,
} from "@/lib/admin-types";

export interface AdminProjectsViewProps {
  data: AdminProjectListResponse | null;
  loading: boolean;
  error: string | null;
  searchInput: string;
  onSearchInputChange: (value: string) => void;
  utilityFilter: string;
  onUtilityFilterChange: (value: string) => void;
  statusFilter: string;
  onStatusFilterChange: (value: string) => void;
  stageFilter: string;
  onStageFilterChange: (value: string) => void;
  staleOnly: boolean;
  onStaleOnlyChange: (checked: boolean) => void;
  onSearchSubmit: () => void;
  onClearFilters: () => void;
  hasActiveFilters: boolean;
  sortBy: AdminProjectSortBy;
  sortDir: AdminSortDir;
  onSortChange: (key: AdminProjectSortBy) => void;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
  onRetry?: () => void;
}

const COLUMNS: AdminColumn<AdminProjectItem, AdminProjectSortBy>[] = [
  {
    key: "code",
    label: "Código",
    sortKey: "code",
    render: (row) => (
      <span className="whitespace-nowrap font-mono text-[13px] font-semibold text-[var(--navy-800)]">
        {row.code}
      </span>
    ),
  },
  {
    key: "company_name",
    label: "Empresa",
    render: (row) => <span className="font-medium text-[var(--ink)]">{row.company_name}</span>,
  },
  {
    key: "utility_company",
    label: "Concessionária",
    sortKey: "utility_company",
    render: (row) => <span className="text-[var(--ink)]">{row.utility_company}</span>,
  },
  {
    key: "status",
    label: "Status",
    sortKey: "status",
    render: (row) => <Badge variant="outline">{formatProjectStatus(row.status)}</Badge>,
  },
  {
    key: "stage",
    label: "Etapa (CRM)",
    sortKey: "stage",
    render: (row) => <Badge variant="navy">{row.stage}</Badge>,
  },
  {
    key: "created_at",
    label: "Criado em",
    sortKey: "created_at",
    render: (row) => (
      <span className="whitespace-nowrap font-mono text-xs text-[var(--ink-muted)]">
        {formatDateTimeSaoPaulo(row.created_at)}
      </span>
    ),
  },
  {
    key: "updated_at",
    label: "Atualizado em",
    sortKey: "updated_at",
    render: (row) => (
      <div className="flex flex-col gap-1">
        <span className="whitespace-nowrap font-mono text-xs text-[var(--ink-muted)]">
          {formatDateTimeSaoPaulo(row.updated_at)}
        </span>
        {row.is_stale_7d && (
          <Badge variant="amber" className="w-fit text-[11px]">
            Sem atualização (7+ d)
          </Badge>
        )}
      </div>
    ),
  },
  {
    key: "dossier_exported_at",
    label: "Exportação de dossiê",
    sortKey: "dossier_exported_at",
    render: (row) =>
      row.dossier_exported_at ? (
        <div className="flex flex-col gap-0.5">
          <span className="whitespace-nowrap font-mono text-xs text-[var(--ink)]">
            {formatDateTimeSaoPaulo(row.dossier_exported_at)}
          </span>
          <span className="text-[11px] text-[var(--ink-muted)]">
            {formatAdminInteger(row.dossier_exports_count)}{" "}
            {row.dossier_exports_count === 1 ? "exportação" : "exportações"}
          </span>
        </div>
      ) : (
        <span className="text-xs text-[var(--ink-muted)]">Sem registro</span>
      ),
  },
];

export function AdminProjectsView({
  data,
  loading,
  error,
  searchInput,
  onSearchInputChange,
  utilityFilter,
  onUtilityFilterChange,
  statusFilter,
  onStatusFilterChange,
  stageFilter,
  onStageFilterChange,
  staleOnly,
  onStaleOnlyChange,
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
}: AdminProjectsViewProps) {
  const utilities = data?.filters.utilities ?? [];
  const statuses = data?.filters.statuses ?? [];
  const stages = data?.filters.stages ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-sans text-2xl font-bold tracking-[-0.02em] text-[var(--ink)]">
            Projetos
          </h1>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Visão operacional agregada por código, empresa, concessionária, etapa e exportação de dossiê. Nenhum dado do cliente final é exibido (LGPD).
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
        className="surface-sheet space-y-4 p-4"
      >
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[1.5fr_1fr_1fr_1fr]">
          <div className="space-y-1.5">
            <label htmlFor="admin-projects-search" className="text-xs font-semibold text-[var(--ink-muted)]">
              Buscar por código, concessionária ou empresa
            </label>
            <Input
              id="admin-projects-search"
              type="search"
              value={searchInput}
              onChange={(event) => onSearchInputChange(event.target.value)}
              placeholder="Ex.: AS-2026 ou CPFL"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="admin-projects-utility" className="text-xs font-semibold text-[var(--ink-muted)]">
              Concessionária
            </label>
            <Select
              id="admin-projects-utility"
              value={utilityFilter}
              onChange={(event) => onUtilityFilterChange(event.target.value)}
            >
              <option value="ALL">Todas</option>
              {utilities.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="admin-projects-status" className="text-xs font-semibold text-[var(--ink-muted)]">
              Status
            </label>
            <Select
              id="admin-projects-status"
              value={statusFilter}
              onChange={(event) => onStatusFilterChange(event.target.value)}
            >
              <option value="ALL">Todos</option>
              {statuses.map((item) => (
                <option key={item} value={item}>
                  {formatProjectStatus(item)}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="admin-projects-stage" className="text-xs font-semibold text-[var(--ink-muted)]">
              Etapa (CRM)
            </label>
            <Select
              id="admin-projects-stage"
              value={stageFilter}
              onChange={(event) => onStageFilterChange(event.target.value)}
            >
              <option value="ALL">Todas</option>
              {stages.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </Select>
          </div>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <label className="inline-flex cursor-pointer items-center gap-2.5 text-sm text-[var(--ink)]">
            <input
              type="checkbox"
              checked={staleOnly}
              onChange={(event) => onStaleOnlyChange(event.target.checked)}
              className="h-4 w-4 rounded border-[var(--line)] accent-[var(--amber-500)] focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-[var(--ink)]"
            />
            <span>Somente sem atualização há 7+ dias (não concluídos)</span>
          </label>

          <div className="flex gap-2">
            <Button type="submit" variant="navy">
              <Search className="h-4 w-4" aria-hidden="true" />
              Buscar
            </Button>
            {hasActiveFilters && (
              <Button type="button" variant="outline" onClick={onClearFilters}>
                Limpar filtros
              </Button>
            )}
          </div>
        </div>
      </form>

      {data?.search_truncated && (
        <StatusAlert
          severity="warning"
          title="Busca por empresa parcial (limite de varredura atingido)"
          description={`A busca no nome das empresas avaliou os ${formatAdminInteger(data.search_scan_limit)} registros mais recentes (ou o teto de correspondências). Para localizar um projeto específico fora dessa janela, busque pelo código ou filtre por concessionária/etapa.`}
        />
      )}

      <AdminDataTable
        caption="Projetos cadastrados (sem dados do cliente final)"
        columns={COLUMNS}
        rows={data?.items ?? []}
        rowKey={(row) => row.id}
        loading={loading}
        error={error}
        onRetry={onRetry}
        emptyTitle="Nenhum projeto encontrado"
        emptyDescription="Nenhum projeto corresponde aos filtros selecionados."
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
