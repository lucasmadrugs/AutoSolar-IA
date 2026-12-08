"use client";

import React, { useState } from "react";
import { BarChart3, Wand2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatNumberBR } from "@/lib/formatters";
import type { MonthlyConsumptionItem } from "@/lib/types";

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
      i === index ? { ...item, kwh: Number.isFinite(parsed) ? parsed : 0 } : item,
    );
    onChange(next);
  }

  function applyQuickAverage() {
    const val = Number(quickAverage.replace(",", "."));
    if (!Number.isFinite(val) || val <= 0) return;
    onChange(history.map((item) => ({ ...item, kwh: Math.round(val) })));
    setQuickAverage("");
  }

  return (
    <div className="space-y-4">
      {/* Cabeçalho resumo + preenchimento rápido por média */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-[#F59E0B]" />
            <span className="text-xs font-semibold uppercase tracking-wide text-[#475569]">
              Média Mensal:
            </span>
            <span className="font-mono text-sm font-bold text-[#0F172A] tabular-nums">
              {formatNumberBR(averageKwh, 0)} kWh/mês
            </span>
          </div>
          <div className="hidden sm:flex items-center gap-1.5 text-xs text-[#64748B]">
            <span>Total 12m:</span>
            <span className="font-mono font-semibold text-[#334155] tabular-nums">
              {formatNumberBR(annualTotalKwh, 0)} kWh
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Input
            id="quick-avg-kwh"
            type="number"
            min={50}
            step={10}
            placeholder="Média kWh"
            value={quickAverage}
            onChange={(e) => setQuickAverage(e.target.value)}
            className="h-8 w-28 text-xs font-mono"
          />
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={applyQuickAverage}
            disabled={!quickAverage}
          >
            <Wand2 className="h-3.5 w-3.5 text-[#F59E0B]" />
            Aplicar nos 12 meses
          </Button>
        </div>
      </div>

      {/* Gráfico de barras limpo em SVG (sazonalidade 12 meses) */}
      <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 pt-4 pb-3">
        <div className="relative h-32 flex items-end gap-1.5 sm:gap-2">
          {/* Linha tracejada de média */}
          {averageKwh > 0 && (
            <div
              className="pointer-events-none absolute inset-x-0 border-t border-dashed border-[#10B981]"
              style={{
                bottom: `${Math.min((averageKwh / maxKwh) * 100, 96)}%`,
              }}
            >
              <span className="absolute -top-4 right-0 rounded bg-[#ECFDF5] px-1.5 py-0.5 text-[10px] font-semibold text-[#047857] font-mono">
                Média {Math.round(averageKwh)} kWh
              </span>
            </div>
          )}

          {history.map((item, idx) => {
            const pct = maxKwh > 0 ? Math.max((item.kwh / maxKwh) * 100, item.kwh > 0 ? 6 : 2) : 2;
            const isPeak = item.kwh === maxKwh && item.kwh > 0;
            return (
              <div key={`${item.month}-${idx}`} className="flex-1 flex flex-col items-center h-full justify-end">
                <div
                  title={`${item.month}: ${item.kwh} kWh`}
                  className="w-full max-w-[34px] rounded-t-md transition-all duration-200"
                  style={{
                    height: `${pct}%`,
                    backgroundColor: isPeak ? "#F59E0B" : "#0F172A",
                    opacity: item.kwh > 0 ? 1 : 0.2,
                  }}
                />
              </div>
            );
          })}
        </div>
        <div className="mt-2 flex gap-1.5 sm:gap-2">
          {history.map((item, idx) => (
            <div
              key={`lbl-${item.month}-${idx}`}
              className="flex-1 text-center text-[10px] font-semibold text-[#64748B] truncate"
            >
              {item.month.split("/")[0]}
            </div>
          ))}
        </div>
      </div>

      {/* Grade editável dos 12 meses */}
      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2.5">
        {history.map((item, idx) => (
          <div
            key={`input-${item.month}-${idx}`}
            className="rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-2 transition-colors focus-within:border-[#F59E0B]"
          >
            <label
              htmlFor={`month-kwh-${idx}`}
              className="block text-[11px] font-semibold text-[#64748B]"
            >
              {item.month}
            </label>
            <div className="mt-1 flex items-center gap-1">
              <input
                id={`month-kwh-${idx}`}
                type="number"
                min={0}
                step={1}
                value={item.kwh}
                onChange={(e) => handleMonthValueChange(idx, e.target.value)}
                className="w-full bg-transparent font-mono text-sm font-semibold text-[#0F172A] tabular-nums focus:outline-none"
              />
              <span className="text-[11px] font-medium text-[#94A3B8]">kWh</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
