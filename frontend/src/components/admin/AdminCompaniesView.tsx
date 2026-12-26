"use client";

import React from "react";
import { RefreshCw, Search } from "lucide-react";

import { AdminDataTable, type AdminColumn } from "@/components/admin/AdminDataTable";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  formatAdminInteger,
  formatDateTimeSaoPaulo,
  formatPlanLabel,
} from "@/lib/admin-format";
import type {
  AdminCompanyItem,
  AdminCompanyListResponse,
  AdminCompanySortBy,
  AdminSortDir,
} from "@/lib/admin-types";

export interface AdminCompaniesViewProps {
  data: AdminCompanyListResponse | null;
  loading: boolean;
  error: string | null;
  searchInput: string;
  onSearchInputChange: (value: string) => void;
  onSearchSubmit: () => void;
  onClearFilters: () => void;
  hasActiveFilters: boolean;
  sortBy: AdminCompanySortBy;
  sortDir: AdminSortDir;
  onSortChange: (key: AdminCompanySortBy) => void;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
  onRetry?: () => void;
}

const COLUMNS: AdminColumn<AdminCompanyItem, AdminCompanySortBy>[] = [
  {
    key: "nome_empresa",
    label: "Empresa",
    render: (row) => (
      <div className="min-w-[180px]">
        <p className="font-semibold text-[var(--ink)]">{row.nome_empresa}</p>
        <p className="mt-0.5 font-mono text-[11.5px] text-[var(--ink-muted)]">
          {row.cnpj_masked ?? "CNPJ não informado"}
        </p>
      </div>
    ),
  },
  {
    key: "plano",
    label: "Plano",
    sortKey: "plano",
    render: (row) => <Badge variant="outline">{formatPlanLabel(row.plano)}</Badge>,
  },
  {
    key: "ativo",
    label: "Status",
    sortKey: "ativo",
    render: (row) => (
      <Badge variant={row.ativo ? "emerald" : "destructive"}>
        {row.ativo ? "Ativa" : "Inativa"}
      </Badge>
    ),
  },
  {
    key: "members_count",
    label: "Membros",
    sortKey: "members_count",
    numeric: true,
    render: (row) => (
      <span className="font-mono text-[13px] font-medium">
        {formatAdminInteger(row.members_count)}
      </span>
    ),
  },
  {
    key: "projects_count",
    label: "Projetos",
    sortKey: "projects_count",
    numeric: true,
    render: (row) => (
      <span className="font-mono text-[13px] font-medium">
        {formatAdminInteger(row.projects_count)}
      </span>
    ),
  },
  {
    key: "created_at",
    label: "Cadastro",
    sortKey: "created_at",
    render: (row) => (
      <span className="whitespace-nowrap font-mono text-xs text-[var(--ink-muted)]">
        {formatDateTimeSaoPaulo(row.created_at)}
      </span>
    ),
  },
  {
    key: "last_activity_at",
    label: "Última atividade",
    sortKey: "last_activity_at",
    render: (row) => (
      <span className="whitespace-nowrap font-mono text-xs text-[var(--ink-muted)]">
        {formatDateTimeSaoPaulo(row.last_activity_at)}
      </span>
    ),
  },
];

export function AdminCompaniesView({
  data,
  loading,
  error,
  searchInput,
  onSearchInputChange,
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
}: AdminCompaniesViewProps) {
  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-sans text-2xl font-bold tracking-[-0.02em] text-[var(--ink)]">
            Empresas
          </h1>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Integradoras cadastradas com contagem de membros e projetos. Última atividade agrega projetos, sessões e logs de auditoria. CNPJs exibidos de forma mascarada (LGPD).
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
        className="surface-sheet flex flex-col gap-3 p-4 sm:flex-row sm:items-end"
      >
        <div className="flex-1 space-y-1.5">
          <label htmlFor="admin-companies-search" className="text-xs font-semibold text-[var(--ink-muted)]">
            Buscar empresa por nome
          </label>
          <Input
            id="admin-companies-search"
            type="search"
            value={searchInput}
            onChange={(event) => onSearchInputChange(event.target.value)}
            placeholder="Ex.: Solar Paulista"
          />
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

      {data?.search_truncated && (
        <StatusAlert
          severity="warning"
          title="Busca parcial (limite de varredura atingido)"
          description={`Para proteger o servidor ao buscar em nomes criptografados, apenas os ${formatAdminInteger(data.search_scan_limit)} registros mais recentes (ou o teto de correspondências) foram avaliados. Refine o termo para restringir os resultados.`}
        />
      )}

      <AdminDataTable
        caption="Empresas integradoras cadastradas"
        columns={COLUMNS}
        rows={data?.items ?? []}
        rowKey={(row) => row.id}
        loading={loading}
        error={error}
        onRetry={onRetry}
        emptyTitle="Nenhuma empresa encontrada"
        emptyDescription="Nenhuma integradora corresponde ao filtro atual."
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
