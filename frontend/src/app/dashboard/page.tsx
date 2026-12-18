"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  BadgeCheck,
  FolderKanban,
  Grid2x2,
  Loader2,
  PlusCircle,
  TrendingUp,
  Zap,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { FinancialOverview } from "@/components/dashboard/FinancialOverview";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getDashboardSummary } from "@/lib/api";
import { formatCurrencyBRL, formatDateBR, formatNumberBR } from "@/lib/formatters";
import type { DashboardSummary } from "@/lib/types";

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    getDashboardSummary()
      .then((data) => {
        if (mounted) setSummary(data);
      })
      .catch((err) => {
        if (mounted) setError(err instanceof Error ? err.message : "Erro ao carregar dashboard.");
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      {/* Cabeçalho principal */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[#11182B]">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Projetos fotovoltaicos, economia dos clientes e resultados financeiros.
          </p>
        </div>

        <Button id="cta-dashboard-novo-projeto" asChild size="lg">
          <Link href="/projetos/novo">
            <PlusCircle className="h-4 w-4" />
            Novo Projeto
          </Link>
        </Button>
      </div>

      {/* Aviso inteligente se Perfil Técnico ainda não foi preenchido */}
      {!loading && summary && !summary.profile_complete && (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3.5">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#D97706]" />
            <div>
              <p className="text-sm font-bold text-[#0F172A]">
                Complete seu Perfil Técnico uma única vez
              </p>
              <p className="text-xs text-[#64748B]">
                Cadastre sua integradora, CREA/CFT, RNP e assinatura PNG transparente para vincular automaticamente aos seus projetos.
              </p>
            </div>
          </div>
          <Button asChild variant="navy" size="sm" className="shrink-0">
            <Link href="/perfil">
              Configurar Perfil Técnico
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </Button>
        </div>
      )}

      {!loading && summary && summary.profile_complete && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white px-4 py-3">
          <div className="flex items-center gap-2.5 text-sm">
            <BadgeCheck className="h-5 w-5 text-[#10B981]" />
            <span className="font-semibold text-[#0F172A]">
              {summary.profile_company_name}
            </span>
            <span className="text-[#94A3B8]">•</span>
            <span className="text-[#475569]">RT: {summary.profile_engineer_name}</span>
          </div>
          <Link
            href="/perfil"
            className="text-xs font-semibold text-[#475569] hover:text-[#0F172A] transition-colors"
          >
            Editar perfil técnico →
          </Link>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* KPIs */}
      {loading ? (
        <div className="flex items-center justify-center py-16 text-sm text-[#64748B] gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
          Carregando indicadores...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card>
              <CardContent className="p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-[#64748B]">
                    Projetos Dimensionados
                  </span>
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F1F5F9] text-[#0F172A]">
                    <FolderKanban className="h-4 w-4" />
                  </div>
                </div>
                <p
                  id="kpi-total-projects"
                  className="mt-3 font-mono text-3xl font-extrabold text-[#0F172A] tabular-nums"
                >
                  {summary?.total_projects ?? 0}
                </p>
                <p className="mt-1 text-xs text-[#64748B]">
                  Média de {formatNumberBR(summary?.average_system_kwp ?? 0, 2)} kWp por projeto
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-[#64748B]">
                    Potência Total Projetada
                  </span>
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#FEF3C7] text-[#D97706]">
                    <Zap className="h-4 w-4" />
                  </div>
                </div>
                <p
                  id="kpi-total-power"
                  className="mt-3 font-mono text-3xl font-extrabold text-[#0F172A] tabular-nums"
                >
                  {formatNumberBR(summary?.total_power_kwp ?? 0, 2)}{" "}
                  <span className="text-base font-bold text-[#64748B]">kWp</span>
                </p>
                <p className="mt-1 text-xs text-[#64748B] flex items-center gap-1">
                  <Grid2x2 className="h-3.5 w-3.5" />
                  {summary?.total_modules ?? 0} módulos fotovoltaicos especificados
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-[#047857]">
                    Economia Mensal Clientes
                  </span>
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#ECFDF5] text-[#10B981]">
                    <TrendingUp className="h-4 w-4" />
                  </div>
                </div>
                <p
                  id="kpi-monthly-savings"
                  className="mt-3 font-mono text-xl xl:text-2xl font-extrabold tracking-tight text-[#10B981] tabular-nums whitespace-nowrap"
                >
                  {formatCurrencyBRL(summary?.total_monthly_savings_brl ?? 0)}
                </p>
                <p className="mt-1 text-xs text-[#64748B]">
                  Economia recorrente estimada/mês
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-[#047857]">
                    Economia Anual Acumulada
                  </span>
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#ECFDF5] text-[#10B981]">
                    <TrendingUp className="h-4 w-4" />
                  </div>
                </div>
                <p
                  id="kpi-annual-savings"
                  className="mt-3 font-mono text-xl xl:text-2xl font-extrabold tracking-tight text-[#047857] tabular-nums whitespace-nowrap"
                >
                  {formatCurrencyBRL(summary?.total_annual_savings_brl ?? 0)}
                </p>
                <p className="mt-1 text-xs text-[#64748B]">
                  Projeção consolidada em 12 meses
                </p>
              </CardContent>
            </Card>
          </div>

          {summary?.monthly_financials?.length ? (
            <FinancialOverview months={summary.monthly_financials} />
          ) : null}

          {/* Projetos Recentes */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Projetos Recentes</CardTitle>
                <CardDescription>
                  Últimos dimensionamentos salvos a partir das faturas dos clientes.
                </CardDescription>
              </div>
              {summary && summary.total_projects > 0 && (
                <Button asChild variant="outline" size="sm">
                  <Link href="/projetos">
                    Ver todos
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </Button>
              )}
            </CardHeader>

            <CardContent>
              {!summary || summary.recent_projects.length === 0 ? (
                <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] py-12 px-6 text-center">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FEF3C7] text-[#D97706]">
                    <PlusCircle className="h-6 w-6" />
                  </div>
                  <h3 className="mt-4 font-display text-base font-bold text-[#0F172A]">
                    Nenhum projeto fotovoltaico criado ainda
                  </h3>
                  <p className="mt-1 max-w-md text-sm text-[#64748B]">
                    Anexe a fatura de energia do cliente no Wizard para extrair o consumo de 12 meses e gerar o dimensionamento elétrico em segundos.
                  </p>
                  <Button asChild className="mt-5">
                    <Link href="/projetos/novo">Iniciar Primeiro Projeto</Link>
                  </Button>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-[#E2E8F0] text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                        <th className="py-3 pr-4">Código / Cliente</th>
                        <th className="py-3 px-3">Concessionária</th>
                        <th className="py-3 px-3">Sistema</th>
                        <th className="py-3 px-3">Inversor & Proteção</th>
                        <th className="py-3 px-3 text-right">Economia/Mês</th>
                        <th className="py-3 pl-3 text-right">Criado em</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E2E8F0] text-sm">
                      {summary.recent_projects.map((proj) => (
                        <tr
                          key={proj.id}
                          className="group hover:bg-[#F8FAFC] transition-colors"
                        >
                          <td className="py-3.5 pr-4">
                            <Link
                              href={`/projetos/${proj.id}`}
                              className="block focus:outline-none"
                            >
                              <span className="font-mono text-xs font-semibold text-[#64748B]">
                                {proj.code}
                              </span>
                              <p className="font-semibold text-[#0F172A] group-hover:text-[#D97706] transition-colors">
                                {proj.client_name}
                              </p>
                            </Link>
                          </td>
                          <td className="py-3.5 px-3">
                            <div className="flex flex-col gap-1">
                              <Badge variant="outline" className="w-fit">
                                {proj.utility_company}
                              </Badge>
                              <span className="text-xs text-[#64748B]">
                                {proj.connection_type}
                              </span>
                            </div>
                          </td>
                          <td className="py-3.5 px-3 font-mono tabular-nums">
                            <p className="font-bold text-[#0F172A]">
                              {formatNumberBR(proj.system_power_kwp, 2)} kWp
                            </p>
                            <p className="text-xs text-[#64748B]">
                              {proj.module_count} × {proj.module_power_wp} Wp
                            </p>
                          </td>
                          <td className="py-3.5 px-3">
                            <p className="text-xs font-semibold text-[#0F172A]">
                              {proj.inverter_model}
                            </p>
                            <p className="text-xs text-[#64748B] font-mono">
                              Disj. {proj.breaker_rating_a}A · Cabo {proj.ac_cable_section_mm2} mm²
                            </p>
                          </td>
                          <td className="py-3.5 px-3 text-right font-mono font-bold text-[#10B981] tabular-nums">
                            {formatCurrencyBRL(proj.estimated_monthly_savings_brl)}
                          </td>
                          <td className="py-3.5 pl-3 text-right text-xs text-[#64748B]">
                            {formatDateBR(proj.created_at)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
