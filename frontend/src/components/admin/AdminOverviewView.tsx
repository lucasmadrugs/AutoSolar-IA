"use client";

import React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Building2,
  FileDown,
  FolderKanban,
  FolderX,
  RefreshCw,
  Users,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  formatAdminInteger,
  formatDateTimeSaoPaulo,
  formatProjectStatus,
} from "@/lib/admin-format";
import type { AdminBreakdownItem, AdminOverviewResponse } from "@/lib/admin-types";

export interface AdminOverviewViewProps {
  data: AdminOverviewResponse | null;
  loading: boolean;
  error: string | null;
  onRetry?: () => void;
}

function BreakdownCard({
  title,
  caption,
  items,
  formatLabel,
}: {
  title: string;
  caption: string;
  items: AdminBreakdownItem[];
  formatLabel?: (label: string) => string;
}) {
  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="py-4 text-sm text-[var(--ink-muted)]">Sem registros até o momento.</p>
        ) : (
          <div className="overflow-x-auto rounded-[var(--radius-control)] border border-[var(--border)]">
            <table className="w-full border-collapse text-sm">
              <caption className="sr-only">{caption}</caption>
              <thead className="bg-[var(--surface-subtle)]">
                <tr>
                  <th
                    scope="col"
                    className="border-b border-[var(--border)] px-3.5 py-2.5 text-left text-xs font-semibold text-[var(--ink-muted)]"
                  >
                    Grupo
                  </th>
                  <th
                    scope="col"
                    className="border-b border-[var(--border)] px-3.5 py-2.5 text-right text-xs font-semibold text-[var(--ink-muted)]"
                  >
                    Projetos
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {items.map((item) => (
                  <tr key={item.label}>
                    <td className="px-3.5 py-2.5 text-[var(--ink)]">
                      {formatLabel ? formatLabel(item.label) : item.label}
                    </td>
                    <td className="px-3.5 py-2.5 text-right font-mono text-[13px] font-semibold text-[var(--ink)] tabular-nums">
                      {formatAdminInteger(item.count)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function AdminOverviewView({
  data,
  loading,
  error,
  onRetry,
}: AdminOverviewViewProps) {
  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-sans text-2xl font-bold tracking-[-0.02em] text-[var(--ink)]">
            Visão geral do beta
          </h1>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Acompanhamento interno somente leitura de cadastros, empresas, projetos e auditoria global.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {data && (
            <p className="text-xs text-[var(--ink-muted)]">
              Atualizado em{" "}
              <span className="font-mono font-medium text-[var(--ink)]">
                {formatDateTimeSaoPaulo(data.generated_at)}
              </span>
            </p>
          )}
          {onRetry && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={loading}
              onClick={onRetry}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Atualizar
            </Button>
          )}
        </div>
      </div>

      {error ? (
        <StatusAlert
          severity="blocking"
          title="Não foi possível carregar a visão geral"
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
        <SkeletonGroup label="Carregando métricas do beta…" className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 6 }).map((_, index) => (
              <Skeleton key={index} className="h-28 w-full" />
            ))}
          </div>
          <Skeleton className="h-36 w-full" />
          <div className="grid gap-4 lg:grid-cols-3">
            <Skeleton className="h-52 w-full" />
            <Skeleton className="h-52 w-full" />
            <Skeleton className="h-52 w-full" />
          </div>
        </SkeletonGroup>
      ) : !data ? (
        <EmptyState
          icon={FolderKanban}
          title="Sem dados disponíveis"
          description="Ainda não há registros retornados pela API administrativa."
        />
      ) : (
        <>
          <section aria-label="Totais principais" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <Card>
              <CardContent className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-[var(--ink-muted)]">Empresas</p>
                    <p className="mt-2 font-mono text-3xl font-bold text-[var(--ink)] tabular-nums">
                      {formatAdminInteger(data.totals.companies)}
                    </p>
                    <p className="mt-1 text-xs text-[var(--ink-muted)]">
                      {formatAdminInteger(data.totals.active_companies)} ativas
                    </p>
                  </div>
                  <Building2 className="h-5 w-5 text-[var(--navy-800)]" aria-hidden="true" />
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-[var(--ink-muted)]">Usuários</p>
                    <p className="mt-2 font-mono text-3xl font-bold text-[var(--ink)] tabular-nums">
                      {formatAdminInteger(data.totals.users)}
                    </p>
                    <p className="mt-1 text-xs text-[var(--ink-muted)]">
                      {formatAdminInteger(data.totals.active_users)} ativos
                    </p>
                  </div>
                  <Users className="h-5 w-5 text-[var(--navy-800)]" aria-hidden="true" />
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-[var(--ink-muted)]">Projetos</p>
                    <p className="mt-2 font-mono text-3xl font-bold text-[var(--ink)] tabular-nums">
                      {formatAdminInteger(data.totals.projects)}
                    </p>
                    <p className="mt-1 text-xs text-[var(--ink-muted)]">
                      {formatAdminInteger(data.signups.projects_30d)} nos últimos 30 dias
                    </p>
                  </div>
                  <FolderKanban className="h-5 w-5 text-[var(--navy-800)]" aria-hidden="true" />
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-[var(--ink-muted)]">
                      Empresas sem projeto
                    </p>
                    <p className="mt-2 font-mono text-3xl font-bold text-[var(--ink)] tabular-nums">
                      {formatAdminInteger(data.totals.companies_without_projects)}
                    </p>
                    <p className="mt-1 text-xs text-[var(--ink-muted)]">
                      Sem nenhum projeto cadastrado
                    </p>
                  </div>
                  <FolderX className="h-5 w-5 text-[var(--amber-700)]" aria-hidden="true" />
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-[var(--ink-muted)]">
                      Sem atualização (7+ dias)
                    </p>
                    <p className="mt-2 font-mono text-3xl font-bold text-[var(--ink)] tabular-nums">
                      {formatAdminInteger(data.totals.stale_projects_7d)}
                    </p>
                    <p className="mt-1 text-xs text-[var(--ink-muted)]">
                      Não concluídos (sem inferir motivo) ·{" "}
                      <Link
                        href="/admin/projetos?stale=1"
                        className="app-focus rounded-[var(--radius-stamp)] font-semibold text-[var(--amber-700)] underline underline-offset-2 hover:text-[var(--ink)]"
                      >
                        Ver lista
                      </Link>
                    </p>
                  </div>
                  <AlertTriangle className="h-5 w-5 text-[var(--warning)]" aria-hidden="true" />
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-[var(--ink-muted)]">
                      Dossiês exportados
                    </p>
                    <p className="mt-2 font-mono text-3xl font-bold text-[var(--ink)] tabular-nums">
                      {formatAdminInteger(data.totals.dossier_exports_total)}
                    </p>
                    <p className="mt-1 text-xs text-[var(--ink-muted)]">
                      Downloads ZIP/PDF registrados em audit_logs ({formatAdminInteger(data.totals.projects_with_dossier_export)} projetos)
                    </p>
                  </div>
                  <FileDown className="h-5 w-5 text-[var(--success)]" aria-hidden="true" />
                </div>
              </CardContent>
            </Card>
          </section>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Cadastros recentes</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid gap-4 sm:grid-cols-3">
                <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-4">
                  <p className="text-xs font-semibold text-[var(--ink-muted)]">Novas empresas</p>
                  <p className="mt-2 font-mono text-sm text-[var(--ink)] tabular-nums">
                    <strong>{formatAdminInteger(data.signups.companies_7d)}</strong> em 7 dias ·{" "}
                    <strong>{formatAdminInteger(data.signups.companies_30d)}</strong> em 30 dias
                  </p>
                </div>
                <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-4">
                  <p className="text-xs font-semibold text-[var(--ink-muted)]">Novos usuários</p>
                  <p className="mt-2 font-mono text-sm text-[var(--ink)] tabular-nums">
                    <strong>{formatAdminInteger(data.signups.users_7d)}</strong> em 7 dias ·{" "}
                    <strong>{formatAdminInteger(data.signups.users_30d)}</strong> em 30 dias
                  </p>
                </div>
                <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-4">
                  <p className="text-xs font-semibold text-[var(--ink-muted)]">Novos projetos</p>
                  <p className="mt-2 font-mono text-sm text-[var(--ink)] tabular-nums">
                    <strong>{formatAdminInteger(data.signups.projects_7d)}</strong> em 7 dias ·{" "}
                    <strong>{formatAdminInteger(data.signups.projects_30d)}</strong> em 30 dias
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>

          <section aria-label="Distribuição de projetos" className="grid gap-4 lg:grid-cols-3">
            <BreakdownCard
              title="Por concessionária"
              caption="Total de projetos agrupados por concessionária"
              items={data.projects_by_utility}
            />
            <BreakdownCard
              title="Por etapa (CRM)"
              caption="Total de projetos agrupados por etapa do acompanhamento"
              items={data.projects_by_stage}
            />
            <BreakdownCard
              title="Por status do projeto"
              caption="Total de projetos agrupados por status"
              items={data.projects_by_status}
              formatLabel={formatProjectStatus}
            />
          </section>
        </>
      )}
    </div>
  );
}
