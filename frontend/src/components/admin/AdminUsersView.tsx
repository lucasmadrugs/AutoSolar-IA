"use client";

import React from "react";
import { RefreshCw, Search } from "lucide-react";

import { AdminRoleAction } from "./AdminRoleAction";
import { AdminDataTable, type AdminColumn } from "@/components/admin/AdminDataTable";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  formatAdminInteger,
  formatDateTimeSaoPaulo,
  formatPlatformRole,
  formatTenantRole,
} from "@/lib/admin-format";
import type {
  AdminSortDir,
  AdminUserItem,
  AdminUserListResponse,
  AdminUserSortBy,
} from "@/lib/admin-types";

export interface AdminUsersViewProps {
  actorId?: string;
  data: AdminUserListResponse | null;
  loading: boolean;
  error: string | null;
  searchInput: string;
  onSearchInputChange: (value: string) => void;
  platformRoleFilter: string;
  onPlatformRoleFilterChange: (value: string) => void;
  onSearchSubmit: () => void;
  onClearFilters: () => void;
  hasActiveFilters: boolean;
  sortBy: AdminUserSortBy;
  sortDir: AdminSortDir;
  onSortChange: (key: AdminUserSortBy) => void;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
  onRetry?: () => void;
}

const COLUMNS: AdminColumn<AdminUserItem, AdminUserSortBy>[] = [
  {
    key: "nome",
    label: "Usuário",
    render: (row) => (
      <div className="min-w-[200px]">
        <p className="font-semibold text-[var(--ink)]">{row.nome}</p>
        <p className="mt-0.5 text-xs text-[var(--ink-muted)]">{row.email}</p>
      </div>
    ),
  },
  {
    key: "company_name",
    label: "Empresa",
    render: (row) => <span className="font-medium text-[var(--ink)]">{row.company_name}</span>,
  },
  {
    key: "role",
    label: "Papel na empresa",
    sortKey: "role",
    render: (row) => <Badge variant="outline">{formatTenantRole(row.role)}</Badge>,
  },
  {
    key: "platform_role",
    label: "Papel da plataforma",
    sortKey: "platform_role",
    render: (row) =>
      row.platform_role ? (
        <Badge variant={row.platform_role === "platform_admin" ? "amber" : "navy"}>
          {formatPlatformRole(row.platform_role)}
        </Badge>
      ) : (
        <span className="text-xs text-[var(--ink-muted)]">Nenhum</span>
      ),
  },
  {
    key: "ativo",
    label: "Status",
    sortKey: "ativo",
    render: (row) => (
      <Badge variant={row.ativo ? "emerald" : "destructive"}>
        {row.ativo ? "Ativo" : "Inativo"}
      </Badge>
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
    key: "last_session_at",
    label: "Sessão mais recente",
    sortKey: "last_session_at",
    render: (row) => (
      <span className="whitespace-nowrap font-mono text-xs text-[var(--ink-muted)]">
        {formatDateTimeSaoPaulo(row.last_session_at)}
      </span>
    ),
  },
];

export function AdminUsersView({
  actorId,
  data,
  loading,
  error,
  searchInput,
  onSearchInputChange,
  platformRoleFilter,
  onPlatformRoleFilterChange,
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
}: AdminUsersViewProps) {
  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-sans text-2xl font-bold tracking-[-0.02em] text-[var(--ink)]">
            Usuários
          </h1>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Contas cadastradas, empresa vinculada e papéis. A coluna &quot;Sessão mais recente&quot; vem de{" "}
            <span className="font-mono text-[13px]">user_sessions</span> (não existe coluna dedicada de último login). Verificação de e-mail (<span className="font-mono text-[13px]">email_verified</span>) não existe no cadastro atual e foi omitida.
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
        className="surface-sheet grid gap-3 p-4 md:grid-cols-[1fr_220px_auto] md:items-end"
      >
        <div className="space-y-1.5">
          <label htmlFor="admin-users-search" className="text-xs font-semibold text-[var(--ink-muted)]">
            Buscar por nome ou e-mail (e-mail completo usa índice cego)
          </label>
          <Input
            id="admin-users-search"
            type="search"
            value={searchInput}
            onChange={(event) => onSearchInputChange(event.target.value)}
            placeholder="Ex.: nome ou @empresa.com.br"
          />
        </div>
        <div className="space-y-1.5">
          <label htmlFor="admin-users-role" className="text-xs font-semibold text-[var(--ink-muted)]">
            Papel da plataforma
          </label>
          <Select
            id="admin-users-role"
            value={platformRoleFilter}
            onChange={(event) => onPlatformRoleFilterChange(event.target.value)}
          >
            <option value="all">Todos</option>
            <option value="none">Sem papel de plataforma</option>
            <option value="platform_admin">Admin da plataforma</option>
            <option value="platform_editor">Editor global</option>
            <option value="platform_support">Suporte</option>
            <option value="platform_billing">Financeiro</option>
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

      {data?.search_truncated && (
        <StatusAlert
          severity="warning"
          title="Busca parcial (limite de varredura atingido)"
          description={`Para proteger o servidor ao buscar em campos criptografados, apenas os ${formatAdminInteger(data.search_scan_limit)} registros mais recentes (ou o teto de correspondências) foram avaliados. Para localizar uma conta fora dessa janela, informe o e-mail completo exato.`}
        />
      )}

      <AdminDataTable
        caption="Usuários cadastrados na plataforma"
        columns={actorId ? [...COLUMNS, {
          key: "admin-action", label: "Administração",
          render: (row) => <AdminRoleAction actorId={actorId} row={row} onChanged={onRetry} />,
        }] : COLUMNS}
        rows={data?.items ?? []}
        rowKey={(row) => row.id}
        loading={loading}
        error={error}
        onRetry={onRetry}
        emptyTitle="Nenhum usuário encontrado"
        emptyDescription="Nenhuma conta corresponde aos filtros atuais."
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
