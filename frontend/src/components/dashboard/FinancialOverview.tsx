"use client";

import { useState } from "react";
import { ChartColumnIncreasing } from "lucide-react";

import { Card, CardContent, CardTitle } from "@/components/ui/card";
import { formatCurrencyBRL } from "@/lib/formatters";
import type { MonthlyFinancialSummary } from "@/lib/types";
import { cn } from "@/lib/utils";

const monthNames = [
  "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
  "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
];
const compactAmount = new Intl.NumberFormat("pt-BR", {
  notation: "compact",
  maximumFractionDigits: 2,
});

function monthLabel(month: string) {
  const [year, number] = month.split("-");
  return `${monthNames[Number(number) - 1]} de ${year}`;
}

// Uma escala para as duas séries, com espaço abaixo do zero quando há prejuízo.
function chartScale(months: MonthlyFinancialSummary[]) {
  const max = Math.max(0, ...months.map((m) => m.revenue_brl));
  const min = Math.min(0, ...months.map((m) => m.gross_profit_brl));
  const rawStep = (max - min) / 4 || 1;
  const magnitude = 10 ** Math.floor(Math.log10(rawStep));
  const step = Math.ceil(rawStep / magnitude) * magnitude;
  const bottom = Math.floor(min / step);
  const top = Math.ceil(max / step);
  const ticks = Array.from({ length: top - bottom + 1 }, (_, i) => (bottom + i) * step);
  const percent = (amount: number) => (amount / step - bottom) * 100 / (top - bottom || 1);
  return { ticks, percent };
}

export function FinancialOverview({ months }: { months: MonthlyFinancialSummary[] }) {
  const [period, setPeriod] = useState(12);
  const [selected, setSelected] = useState<string | null>(null);
  const visible = months.slice(-period);
  const current = months[months.length - 1];
  const active = visible.find((m) => m.month === selected) ?? current;
  const { ticks, percent } = chartScale(visible);
  const zero = percent(0);
  const hasPayments = visible.some((m) => m.paid_projects > 0);
  const hasEstimates = visible.some((m) => m.estimated_projects > 0);

  return (
    <Card className="@container" aria-labelledby="finance-title">
      <CardContent className="p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <CardTitle id="finance-title" className="flex items-center gap-2">
            <ChartColumnIncreasing className="h-5 w-5 text-[#D97706]" />
            Acompanhamento financeiro
          </CardTitle>
          <div role="group" aria-label="Período do gráfico" className="flex rounded-lg bg-[#F1F5F9] p-1">
            {[6, 12].map((n) => (
              <button
                type="button"
                key={n}
                aria-pressed={period === n}
                onClick={() => { setPeriod(n); setSelected(null); }}
                className={cn(
                  "cursor-pointer rounded-md px-3 py-1.5 text-xs font-semibold transition-colors",
                  period === n ? "bg-[#0F172A] text-white" : "text-[#475569] hover:bg-white",
                )}
              >
                {n} meses
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 grid gap-6 @[760px]:grid-cols-[minmax(240px,26%)_1fr]">
          <div className="space-y-4 @[760px]:border-r @[760px]:pr-5" aria-live="polite">
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-sm font-bold text-[#0F172A]">{monthLabel(active.month)}</p>
              {active !== current && (
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="cursor-pointer text-xs font-semibold text-amber-800 underline underline-offset-2"
                >
                  Mês atual
                </button>
              )}
            </div>
            <dl className="grid gap-4 @[490px]:grid-cols-2 @[760px]:grid-cols-1">
              <div>
                <dt className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[#475569]">
                  <span className="h-2.5 w-2.5 rounded-sm bg-[#0F172A]" />
                  Total faturado no mês
                </dt>
                <dd id="kpi-month-revenue" className="mt-1 font-mono text-xl font-extrabold tracking-tight text-[#0F172A] tabular-nums wrap-anywhere @[1050px]:text-2xl">
                  {formatCurrencyBRL(active.revenue_brl)}
                </dd>
              </div>
              <div>
                <dt className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[#475569]">
                  <span className="h-2.5 w-2.5 rounded-sm bg-[#10B981]" />
                  Lucro bruto no mês
                </dt>
                <dd id="kpi-month-profit" className={cn(
                  "mt-1 font-mono text-xl font-extrabold tracking-tight tabular-nums wrap-anywhere @[1050px]:text-2xl",
                  active.gross_profit_brl < 0 ? "text-red-700" : "text-[#047857]",
                )}>
                  {formatCurrencyBRL(active.gross_profit_brl)}
                </dd>
              </div>
            </dl>
            <p className="text-xs text-[#64748B]">
              {active.paid_projects === 1 ? "1 projeto pago" : `${active.paid_projects} projetos pagos`}
              {active.estimated_projects > 0 && " · Inclui estimativas"}
            </p>
          </div>

          {hasPayments ? (
            <div role="group" aria-label="Faturamento e lucro bruto em reais. Selecione um mês para consultar os valores." className="min-w-0 pt-3 pb-7 pl-14">
              <div className="relative h-full min-h-40">
                {ticks.map((amount) => (
                  <div
                    key={amount}
                    aria-hidden="true"
                    className={cn("absolute inset-x-0 border-t", amount === 0 ? "border-slate-300" : "border-dashed border-slate-200")}
                    style={{ bottom: `${percent(amount)}%` }}
                  >
                    <span className="absolute right-full mr-2 -translate-y-1/2 whitespace-nowrap text-[11px] tabular-nums text-[#64748B]">
                      {compactAmount.format(amount)}
                    </span>
                  </div>
                ))}
                <div className="absolute inset-0 flex">
                  {visible.map((m) => {
                    const label = monthLabel(m.month);
                    const isActive = active === m;
                    return (
                      <button
                        type="button"
                        key={m.month}
                        aria-pressed={isActive}
                        aria-label={`${label}, faturamento ${formatCurrencyBRL(m.revenue_brl)}, lucro bruto ${formatCurrencyBRL(m.gross_profit_brl)}${m.estimated_projects ? ", inclui estimativas" : ""}`}
                        onClick={() => setSelected(m.month)}
                        className={cn(
                          "relative flex min-w-0 flex-1 cursor-pointer justify-center rounded-t-md focus-visible:outline-amber-500",
                          isActive ? "bg-amber-100/50" : "hover:bg-slate-100/70",
                        )}
                      >
                        <span className="relative flex h-full w-[70%] max-w-11 justify-between">
                          {[m.revenue_brl, m.gross_profit_brl].map((amount, i) => (
                            <span
                              key={i}
                              className={cn(
                                "relative w-[46%]",
                                i === 0 ? "bg-[#0F172A]" : "bg-[#10B981]",
                                amount < 0 ? "rounded-b-sm" : "rounded-t-sm",
                              )}
                              style={{
                                top: `${100 - Math.max(zero, percent(amount))}%`,
                                height: `${Math.abs(percent(amount) - zero)}%`,
                              }}
                            />
                          ))}
                        </span>
                        <span className={cn(
                          "absolute top-full mt-2 text-[11px] font-medium @[530px]:text-xs",
                          isActive ? "font-bold text-[#92400E]" : "text-[#64748B]",
                        )}>
                          <span className={period === 12 ? "hidden @[440px]:inline" : ""}>{label.slice(0, 3)}</span>
                          {period === 12 && <span className="@[440px]:hidden">{label[0]}</span>}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed bg-[#F8FAFC] p-5 text-center">
              <p className="text-sm font-semibold">Nenhum pagamento no período</p>
              <p className="mt-1 text-xs text-[#64748B]">
                Marque Pagamento nos detalhes do projeto para atualizar o gráfico.
              </p>
            </div>
          )}
        </div>
        <p className="mt-4 border-t pt-3 text-xs leading-relaxed text-[#64748B]">
          Os projetos entram no mês do pagamento registrado no CRM. O lucro bruto é o valor do projeto menos o custo base.
          {hasEstimates && " Projetos sem proposta salva usam valores estimados."}
        </p>
      </CardContent>
    </Card>
  );
}
