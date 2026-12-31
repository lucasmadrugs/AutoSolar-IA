"use client";

import { Plus, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { OfficialForms } from "@/lib/types";

type LoadItem = NonNullable<OfficialForms["loads"]>[number];

export interface EnergisaLoadListEditorProps {
  loads: LoadItem[];
  onChange: (next: LoadItem[]) => void;
}

export function EnergisaLoadListEditor({ loads, onChange }: EnergisaLoadListEditorProps) {
  const totalKw = loads.reduce((acc, row) => {
    const qty = Number(row.quantity ?? 0);
    const watts = Number(row.watts ?? 0);
    if (!Number.isFinite(qty) || !Number.isFinite(watts) || qty <= 0 || watts <= 0) return acc;
    return acc + (qty * watts) / 1000;
  }, 0);

  const demandKw = loads.reduce((acc, row) => {
    const qty = Number(row.quantity ?? 0);
    const watts = Number(row.watts ?? 0);
    const factor = Number(row.factor ?? 0);
    if (!Number.isFinite(qty) || !Number.isFinite(watts) || !Number.isFinite(factor)) return acc;
    return acc + (qty * watts * factor) / 1000;
  }, 0);

  function updateRow(idx: number, patch: Partial<LoadItem>) {
    onChange(loads.map((item, i) => (i === idx ? { ...item, ...patch } : item)));
  }

  return (
    <div className="space-y-3 rounded-[var(--radius-doc)] border border-[var(--border)] bg-[var(--surface-subtle)]/40 p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h5 className="text-xs font-bold text-[var(--ink)]">
            Relação de carga declarada ({loads.length}/20 itens)
          </h5>
          <p className="text-[11px] text-[var(--ink-muted)]">
            Preencha apenas com levantamento real da instalação — nunca inferimos cargas a partir da fatura.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5" role="status" aria-live="polite">
          <Badge variant="default" className="font-mono">
            Instalada: {totalKw.toFixed(2)} kW
          </Badge>
          <Badge variant="outline" className="font-mono">
            Demandada: {demandKw.toFixed(2)} kW
          </Badge>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          size="sm"
          variant="outline"
          disabled={loads.length >= 20}
          onClick={() => onChange([...loads, {}])}
        >
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          Adicionar carga
        </Button>
      </div>

      {loads.length === 0 ? (
        <p className="rounded border border-dashed border-[var(--line)] bg-[var(--surface)] px-3 py-2 text-xs text-[var(--ink-muted)]">
          Nenhuma carga adicionada ainda. Adicione os equipamentos levantados.
        </p>
      ) : (
        <div className="space-y-2">
          {loads.map((row, idx) => {
            const invalidFactor =
              row.factor !== undefined && row.factor !== null && (Number(row.factor) < 0 || Number(row.factor) > 1);
            return (
              <div
                key={idx}
                className="grid items-end gap-2 rounded border border-[var(--border)] bg-[var(--surface)] p-2.5 md:grid-cols-[2fr_0.7fr_1fr_0.9fr_auto]"
              >
                <div>
                  <Label htmlFor={`load-${idx}-1`} className="text-[11px]">Equipamento</Label>
                  <Input
                    id={`load-${idx}-1`}
                    value={row.name ?? ""}
                    placeholder="Ex.: Chuveiro elétrico"
                    onChange={(e) => updateRow(idx, { name: e.target.value })}
                    className="mt-1 min-h-10"
                  />
                </div>
                <div>
                  <Label htmlFor={`load-${idx}-2`} className="text-[11px]">Qtd.</Label>
                  <Input
                    id={`load-${idx}-2`}
                    type="number"
                    min={1}
                    max={9999}
                    value={row.quantity ?? ""}
                    onChange={(e) =>
                      updateRow(idx, { quantity: e.target.value === "" ? undefined : e.target.valueAsNumber })
                    }
                    className="mt-1 min-h-10 font-mono"
                  />
                </div>
                <div>
                  <Label htmlFor={`load-${idx}-3`} className="text-[11px]">Potência unit. (W)</Label>
                  <Input
                    id={`load-${idx}-3`}
                    type="number"
                    step="any"
                    min={0.01}
                    value={row.watts ?? ""}
                    onChange={(e) =>
                      updateRow(idx, { watts: e.target.value === "" ? undefined : e.target.valueAsNumber })
                    }
                    className="mt-1 min-h-10 font-mono"
                  />
                </div>
                <div>
                  <Label htmlFor={`load-${idx}-4`} className="text-[11px]">Fator (0–1)</Label>
                  <Input
                    id={`load-${idx}-4`}
                    type="number"
                    step="0.05"
                    min={0}
                    max={1}
                    aria-invalid={invalidFactor || undefined}
                    aria-describedby={invalidFactor ? `load-${idx}-4-error` : undefined}
                    value={row.factor ?? ""}
                    onChange={(e) =>
                      updateRow(idx, { factor: e.target.value === "" ? undefined : e.target.valueAsNumber })
                    }
                    className="mt-1 min-h-10 font-mono"
                  />
                  {invalidFactor && (
                    <p id={`load-${idx}-4-error`} role="alert" className="mt-1 text-[11px] font-medium text-[var(--danger-text)]">
                      Informe um valor entre 0 e 1.
                    </p>
                  )}
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  aria-label={`Remover equipamento ${idx + 1}`}
                  onClick={() => onChange(loads.filter((_, i) => i !== idx))}
                  className="min-h-10 text-[var(--danger-text)]"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
