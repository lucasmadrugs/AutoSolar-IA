"use client";

import { HelpCenter } from "@/components/HelpCenter";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, BadgeCheck, PlusCircle } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { BetaChecklist, BetaWelcome } from "@/components/dashboard/BetaOnboarding";
import { FinancialOverview } from "@/components/dashboard/FinancialOverview";
import { CrmBadge } from "@/components/project/CrmBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { getDashboardSummary } from "@/lib/api";
import { formatCurrencyBRL, formatDateBR, formatNumberBR } from "@/lib/formatters";
import type { DashboardSummary } from "@/lib/types";

export default function DashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let mounted = true;
    getDashboardSummary()
      .then((data) => {
        if (mounted) setSummary(data);
      })
      .catch(() => {
        // Mensagem fixa em PT: detalhe interno do erro não vai para a tela.
        if (mounted)
          setError(
            "Não foi possível carregar os indicadores agora. Verifique sua conexão e tente novamente.",
          );
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [reloadKey]);

  return (
    <div className="space-y-6">
      {/* Cabeçalho principal */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-sans text-2xl font-bold tracking-[-0.03em] text-[var(--ink)] sm:text-3xl">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Projetos fotovoltaicos, economia dos clientes e acompanhamento financeiro.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <HelpCenter screen="Dashboard" />
          <Button id="cta-dashboard-novo-projeto" asChild size="lg">
            <Link href="/projetos/novo">
              <PlusCircle className="h-4 w-4" aria-hidden="true" />
              Novo Projeto
            </Link>
          </Button>
        </div>
      </div>

      {user?.plano === "beta_convite" && summary?.profile_complete && (
        <React.Fragment key={user.usuario_id}>
          {summary.total_projects === 0 && <BetaWelcome user={user} ready />}
          <BetaChecklist user={user} summary={summary} />
        </React.Fragment>
      )}

      {/* Aviso se Perfil Técnico ainda estiver pendente */}
      {!loading && summary && !summary.profile_complete && (
        <StatusAlert
          severity="warning"
          severityLabel="Configuração pendente"
          title="Complete seu Perfil Técnico uma única vez"
          description="Cadastre sua integradora, CREA/CFT, RNP e assinatura PNG transparente para vincular automaticamente aos seus projetos."
          action={
            <Button asChild variant="navy" size="default">
              <Link href="/perfil">
                Configurar Perfil Técnico
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
          }
        />
      )}

      {!loading && summary && summary.profile_complete && (
        <div className="surface-sheet flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2.5">
          <div className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1 text-sm">
            <BadgeCheck className="h-4 w-4 shrink-0 text-[var(--success)]" aria-hidden="true" />
            <span className="font-semibold text-[var(--ink)]">
              {summary.profile_company_name}
            </span>
            <span className="text-[var(--line)]" aria-hidden="true">
              /
            </span>
            <span className="text-[var(--ink-muted)]">RT: {summary.profile_engineer_name}</span>
          </div>
          <Link
            href="/perfil"
            className="app-focus inline-flex min-h-11 items-center gap-1 rounded-[var(--radius-stamp)] px-1 text-xs font-semibold text-[var(--ink-muted)] underline decoration-[var(--line)] underline-offset-4 transition-colors hover:text-[var(--ink)] hover:decoration-[var(--ink)]"
          >
            Editar perfil técnico
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      )}

      {error && (
        <StatusAlert
          severity="blocking"
          severityLabel="Erro ao carregar"
          title="Não foi possível carregar os indicadores"
          description={error}
          action={
            <Button type="button" variant="outline" onClick={() => {
                setLoading(true);
                setError(null);
                setReloadKey((k) => k + 1);
              }}>
              Tentar novamente
            </Button>
          }
        />
      )}

      {loading ? (
        <SkeletonGroup label="Carregando indicadores do dashboard…" className="space-y-6">
          <div className="surface-sheet grid grid-cols-1 divide-y divide-[var(--border)] sm:grid-cols-2 sm:divide-y-0 xl:grid-cols-4 xl:divide-x">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="space-y-3 p-5">
                <Skeleton className="h-3.5 w-32" />
                <Skeleton className="h-8 w-24" />
                <Skeleton className="h-3 w-40" />
              </div>
            ))}
          </div>
          <div className="surface-sheet space-y-4 p-5">
            <Skeleton className="h-5 w-48" />
            <Skeleton className="h-40 w-full" />
          </div>
          <div className="surface-sheet space-y-3 p-5">
            <Skeleton className="h-5 w-40" />
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
        </SkeletonGroup>
      ) : error ? null : (
        <>
          {/* Faixa de indicadores como prancha com linha de régua */}
          <Card aria-label="Resumo operacional">
            <div className="grid grid-cols-1 divide-y divide-[var(--border)] sm:grid-cols-2 sm:divide-y-0 xl:grid-cols-4 xl:divide-x">
              <div className="p-5 sm:border-b sm:border-[var(--border)] sm:odd:border-r xl:border-b-0 xl:border-r-0">
                <p className="text-xs font-semibold text-[var(--ink-muted)]">
                  Projetos dimensionados
                </p>
                <p
                  id="kpi-total-projects"
                  className="mt-2.5 text-3xl font-bold leading-none tracking-[-0.03em] text-[var(--ink)] tabular-nums"
                >
                  {summary?.total_projects ?? 0}
                </p>
                <p className="mt-2 text-xs text-[var(--ink-muted)] tabular-nums">
                  Média de{" "}
                  <span className="font-mono font-medium text-[var(--ink)]">
                    {formatNumberBR(summary?.average_system_kwp ?? 0, 2)} kWp
                  </span>{" "}
                  por projeto
                </p>
              </div>

              <div className="p-5 sm:border-b sm:border-[var(--border)] xl:border-b-0">
                <p className="text-xs font-semibold text-[var(--ink-muted)]">
                  Potência total projetada
                </p>
                <p
                  id="kpi-total-power"
                  className="mt-2.5 font-mono text-2xl font-bold leading-tight tracking-[-0.025em] text-[var(--ink)] tabular-nums sm:text-[26px]"
                >
                  {formatNumberBR(summary?.total_power_kwp ?? 0, 2)}{" "}
                  <span className="text-sm font-semibold text-[var(--ink-muted)]">kWp</span>
                </p>
                <p className="mt-2 text-xs text-[var(--ink-muted)] tabular-nums">
                  {summary?.total_modules ?? 0} módulos especificados
                </p>
              </div>

              <div className="p-5 sm:odd:border-r xl:border-r-0">
                <p className="text-xs font-semibold text-[var(--success-text)]">
                  Economia mensal dos clientes
                </p>
                <p
                  id="kpi-monthly-savings"
                  className="mt-2.5 text-2xl font-bold leading-tight tracking-[-0.025em] text-[var(--success-text)] tabular-nums whitespace-nowrap"
                >
                  {formatCurrencyBRL(summary?.total_monthly_savings_brl ?? 0)}
                </p>
                <p className="mt-2 text-xs text-[var(--ink-muted)]">
                  Estimativa recorrente por mês
                </p>
              </div>

              <div className="p-5">
                <p className="text-xs font-semibold text-[var(--success-text)]">
                  Economia anual acumulada
                </p>
                <p
                  id="kpi-annual-savings"
                  className="mt-2.5 text-2xl font-bold leading-tight tracking-[-0.025em] text-[var(--success-text)] tabular-nums whitespace-nowrap"
                >
                  {formatCurrencyBRL(summary?.total_annual_savings_brl ?? 0)}
                </p>
                <p className="mt-2 text-xs text-[var(--ink-muted)]">
                  Projeção consolidada em 12 meses
                </p>
              </div>
            </div>
          </Card>

          {summary?.monthly_financials?.length ? (
            <FinancialOverview months={summary.monthly_financials} />
          ) : null}

          {/* Projetos Recentes */}
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3 space-y-0">
              <div>
                <CardTitle>Projetos Recentes</CardTitle>
                <CardDescription>
                  Últimos dimensionamentos salvos a partir das faturas dos clientes.
                </CardDescription>
              </div>
              {summary && summary.total_projects > 0 && (
                <Button asChild variant="outline" size="default">
                  <Link href="/projetos">
                    Ver todos
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </Button>
              )}
            </CardHeader>

            <CardContent>
              {!summary || summary.recent_projects.length === 0 ? (
                <EmptyState
                  icon={PlusCircle}
                  title="Nenhum projeto fotovoltaico criado ainda"
                  description="Anexe a fatura de energia do cliente no assistente para extrair o histórico de 12 meses e calcular o dimensionamento elétrico."
                  className="border-dashed border-[var(--line)] bg-[var(--surface-subtle)] shadow-none"
                  action={
                    <Button asChild>
                      <Link href="/projetos/novo">Iniciar Primeiro Projeto</Link>
                    </Button>
                  }
                />
              ) : (
                <>
                  {/* Desktop: tabela técnica com linhas de régua */}
                  <div className="hidden md:block">
                    <Table regionLabel="Lista de projetos recentes">
                      <TableHeader>
                        <TableRow className="hover:bg-transparent">
                          <TableHead>Código / Cliente</TableHead>
                          <TableHead>Concessionária</TableHead>
                          <TableHead>Etapa</TableHead>
                          <TableHead>Sistema</TableHead>
                          <TableHead>Inversor e proteção</TableHead>
                          <TableHead numeric>Economia/mês</TableHead>
                          <TableHead numeric>Criado em</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {summary.recent_projects.map((proj) => (
                          <TableRow key={proj.id} className="group">
                            <TableCell>
                              <Link
                                href={`/projetos/${proj.id}`}
                                className="app-focus block rounded-[var(--radius-stamp)] py-0.5"
                              >
                                <span className="font-mono text-xs font-semibold text-[var(--ink-muted)]">
                                  {proj.code}
                                </span>
                                <span className="block font-semibold text-[var(--ink)] transition-colors group-hover:text-[var(--amber-700)]">
                                  {proj.client_name}
                                </span>
                              </Link>
                            </TableCell>
                            <TableCell>
                              <div className="flex flex-col gap-1">
                                <Badge variant="outline" className="w-fit font-mono text-[11.5px]">
                                  {proj.utility_company}
                                </Badge>
                                <span className="text-xs text-[var(--ink-muted)]">
                                  {proj.connection_type}
                                </span>
                              </div>
                            </TableCell>
                            <TableCell>
                              <CrmBadge stage={proj.crm_etapa} />
                            </TableCell>
                            <TableCell technical>
                              <span className="block font-semibold text-[var(--ink)]">
                                {formatNumberBR(proj.system_power_kwp, 2)} kWp
                              </span>
                              <span className="block text-xs text-[var(--ink-muted)]">
                                {proj.module_count} × {proj.module_power_wp} Wp
                              </span>
                            </TableCell>
                            <TableCell>
                              <span className="block text-xs font-semibold text-[var(--ink)]">
                                {proj.inverter_model}
                              </span>
                              <span className="block font-mono text-xs text-[var(--ink-muted)]">
                                Disj. {proj.breaker_rating_a} A · {proj.ac_cable_section_mm2} mm²
                              </span>
                            </TableCell>
                            <TableCell
                              numeric
                              className="font-semibold text-[var(--success-text)] whitespace-nowrap"
                            >
                              {formatCurrencyBRL(proj.estimated_monthly_savings_brl)}
                            </TableCell>
                            <TableCell
                              numeric
                              className="text-xs text-[var(--ink-muted)] whitespace-nowrap"
                            >
                              {formatDateBR(proj.created_at)}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>

                  {/* Mobile: lista empilhada com divisórias de régua (sem scroll horizontal) */}
                  <ul
                    aria-label="Projetos recentes"
                    className="divide-y divide-[var(--border)] rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] md:hidden"
                  >
                    {summary.recent_projects.map((proj) => (
                      <li key={proj.id}>
                        <Link
                          href={`/projetos/${proj.id}`}
                          className="app-focus block space-y-2.5 p-4 transition-colors hover:bg-[var(--surface-subtle)]/70"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-mono text-xs font-semibold text-[var(--ink-muted)]">
                              {proj.code}
                            </span>
                            <CrmBadge stage={proj.crm_etapa} />
                          </div>
                          <div>
                            <p className="font-semibold text-[var(--ink)]">{proj.client_name}</p>
                            <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
                              {proj.utility_company} · {proj.connection_type}
                            </p>
                          </div>
                          <div className="grid grid-cols-2 gap-3 border-t border-[var(--border)] pt-2.5 text-xs">
                            <div>
                              <span className="block text-[var(--ink-muted)]">Sistema</span>
                              <span className="font-mono font-semibold text-[var(--ink)] tabular-nums">
                                {formatNumberBR(proj.system_power_kwp, 2)} kWp
                              </span>
                            </div>
                            <div className="text-right">
                              <span className="block text-[var(--ink-muted)]">Economia/mês</span>
                              <span className="font-semibold text-[var(--success-text)] tabular-nums">
                                {formatCurrencyBRL(proj.estimated_monthly_savings_brl)}
                              </span>
                            </div>
                          </div>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
