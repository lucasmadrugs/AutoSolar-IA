"use client";

import React, { useState } from "react";
import { BarChart3, Wand2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatNumberBR } from "@/lib/formatters";
import type { MonthlyConsumptionItem } from "@/lib/types";
import { cn } from "@/lib/utils";

interface ConsumptionHistoryGridProps {
  history: MonthlyConsumptionItem[];
  onChange: (next: MonthlyConsumptionItem[]) => void;
}

export function ConsumptionHistoryGrid({ history, onChange }: ConsumptionHistoryGridProps) {
  const [quickAverage, setQuickAverage] = useState("");

  const validValues = history.filter((item) => item.kwh > 0).map((item) => item.kwh);
  const averageKwh =
    validValues.length > 0
      ? validValues.reduce((acc, value) => acc + value, 0) / validValues.length
      : 0;
  const maxKwh = Math.max(...history.map((item) => item.kwh), 100);
  const annualTotalKwh = history.reduce((acc, item) => acc + (Number(item.kwh) || 0), 0);

  function handleMonthValueChange(index: number, raw: string) {
    const parsed = raw === "" ? 0 : Math.max(0, Number(raw));
    const next = history.map((item, i) =>
      i === index ? { ...item, origin: item.origin === "estimado" ? "estimado" as const : undefined, kwh: Number.isFinite(parsed) ? parsed : 0 } : item,
    );
    onChange(next);
  }

  function applyQuickAverage() {
    const val = Number(quickAverage.replace(",", "."));
    if (!Number.isFinite(val) || val <= 0) return;
    onChange(history.map((item) => ({ ...item, origin:"estimado", kwh: Math.round(val) })));
    setQuickAverage("");
  }

  return (
    <div className="space-y-4">
      {/* Cabeçalho resumo + preenchimento rápido por média */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-[var(--amber-600)]" aria-hidden="true" />
            <span className="text-xs font-semibold text-[var(--ink-muted)]">Média mensal:</span>
            <span className="font-mono text-sm font-bold tabular-nums text-[var(--ink)]">
              {formatNumberBR(averageKwh, 0)} kWh/mês
            </span>
          </div>
          <div className="hidden items-center gap-1.5 text-xs text-[var(--ink-muted)] sm:flex">
            <span>Total 12m:</span>
            <span className="font-mono font-semibold tabular-nums text-[var(--ink)]">
              {formatNumberBR(annualTotalKwh, 0)} kWh
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Input
            id="quick-avg-kwh"
            aria-label="Média mensal em kWh para aplicar aos 12 meses"
            type="number"
            min={50}
            step={10}
            placeholder="Média kWh"
            value={quickAverage}
            onChange={(e) => setQuickAverage(e.target.value)}
            className="h-10 w-28 font-mono text-xs tabular-nums"
          />
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="min-h-10"
            onClick={applyQuickAverage}
            disabled={!quickAverage}
          >
            <Wand2 className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
            Aplicar nos 12 meses
          </Button>
        </div>
      </div>

      {/* Gráfico de barras limpo (sazonalidade 12 meses) */}
      <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/65 px-4 pb-3 pt-4">
        <div className="relative flex h-32 items-end gap-1.5 sm:gap-2">
          {averageKwh > 0 && (
            <div
              className="pointer-events-none absolute inset-x-0 border-t border-dashed border-[var(--success)]"
              style={{
                bottom: `${Math.min((averageKwh / maxKwh) * 100, 96)}%`,
              }}
            >
              <span className="absolute -top-4 right-0 rounded-[var(--radius-stamp)] border border-[var(--success-border)] bg-[var(--success-bg)] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[var(--success-text)]">
                Média {Math.round(averageKwh)} kWh
              </span>
            </div>
          )}

          {history.map((item, idx) => {
            const pct = maxKwh > 0 ? Math.max((item.kwh / maxKwh) * 100, item.kwh > 0 ? 6 : 2) : 2;
            const isPeak = item.kwh === maxKwh && item.kwh > 0;
            return (
              <div
                key={`${item.month}-${idx}`}
                className="flex h-full flex-1 flex-col items-center justify-end"
              >
                <div
                  title={`${item.month}: ${item.kwh} kWh`}
                  className={cn(
                    "w-full max-w-[34px] rounded-t-[var(--radius-stamp)] transition-[height] duration-[var(--duration-fast)]",
                    isPeak ? "bg-[var(--amber-500)]" : "bg-[var(--navy-950)]",
                    item.kwh <= 0 && "opacity-20",
                  )}
                  style={{ height: `${pct}%` }}
                />
              </div>
            );
          })}
        </div>
        <div className="mt-2 flex gap-1.5 sm:gap-2">
          {history.map((item, idx) => (
            <div
              key={`lbl-${item.month}-${idx}`}
              className="flex-1 truncate text-center text-[10.5px] font-semibold text-[var(--ink-muted)]"
            >
              {item.month.split("/")[0]}
            </div>
          ))}
        </div>
      </div>

      {/* Grade editável dos 12 meses */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 md:grid-cols-4">
        {history.map((item, idx) => (
          <div
            key={`input-${item.month}-${idx}`}
            className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface)] px-2.5 py-2 transition-colors focus-within:border-[var(--ink)]"
          >
            <label
              htmlFor={`month-kwh-${idx}`}
              className="block text-[11px] font-semibold text-[var(--ink-muted)]"
            >
              {item.month}{item.origin === "estimado" && " · estimado"}
            </label>
            <div className="mt-1 flex items-center gap-1">
              <input
                id={`month-kwh-${idx}`}
                type="number"
                min={0}
                step={1}
                value={item.kwh}
                onChange={(e) => handleMonthValueChange(idx, e.target.value)}
                className="w-full bg-transparent font-mono text-sm font-semibold tabular-nums text-[var(--ink)] focus:outline-none"
              />
              <span className="font-mono text-[11px] font-medium text-[var(--ink-subtle)]">kWh</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
