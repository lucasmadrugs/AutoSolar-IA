"use client";

import { InvoiceReadings } from "./InvoiceReadings";

import { useState } from "react";
import { AlertTriangle, CheckCircle2, FileText, ShieldAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { StatusAlert } from "@/components/ui/status-alert";
import type {
  FieldDiffItem,
  InvoiceMergeDecision,
  InvoiceMergePreviewResponse,
} from "@/lib/types";

function formatFieldValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return Number.isFinite(value) ? String(value) : "—";
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return `${value.length} item(ns)`;
  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>)
      .filter(([, v]) => v !== null && v !== undefined && String(v).trim() !== "")
      .map(([, v]) => String(v));
    return entries.length > 0 ? entries.join(", ") : "—";
  }
  return String(value);
}

const ACTION_LABEL: Record<FieldDiffItem["acao_sugerida"], { text: string; variant: "emerald" | "amber" | "outline" | "destructive" }> = {
  preencher_candidato: { text: "Candidato · conferir", variant: "emerald" },
  sugerir_baixa_confianca: { text: "Sugestão · baixa confiança", variant: "amber" },
  manter_atual_confirmado: { text: "Mantido (confirmado)", variant: "outline" },
  exigir_escolha: { text: "Divergência · escolha", variant: "destructive" },
  ignorar_estimativa: { text: "Estimativa ignorada", variant: "outline" },
};

export interface InvoiceMergeDiffPanelProps {
  preview: InvoiceMergePreviewResponse;
  busy?: boolean;
  onApply: (decisions: InvoiceMergeDecision[], confirmWrongBill: boolean) => void;
  onDiscard: () => void;
}

export function InvoiceMergeDiffPanel({
  preview,
  busy = false,
  onApply,
  onDiscard,
}: InvoiceMergeDiffPanelProps) {
  const [choices, setChoices] = useState<Record<string, InvoiceMergeDecision["escolha"]>>(() => {
    const initial: Record<string, InvoiceMergeDecision["escolha"]> = {};
    for (const diff of preview.diffs) {
      if (diff.acao_sugerida === "preencher_candidato") {
        initial[diff.campo] = "confirmar_candidato";
      } else if (diff.acao_sugerida === "exigir_escolha") {
        initial[diff.campo] = "manter_atual";
      }
    }
    const pair = preview.diffs.filter(d => ["consumer_class","subgroup"].includes(d.campo));
    if (pair.some(d => d.acao_sugerida !== "preencher_candidato")) {
      for (const d of pair) initial[d.campo] = "manter_atual";
    }
    return initial;
  });
  const [confirmWrongBill, setConfirmWrongBill] = useState(false);

  const hasWrongBill = preview.wrong_bill_alerts.length > 0;
  const visibleDiffs = preview.diffs.filter((d) => d.acao_sugerida !== "ignorar_estimativa");

  function setChoice(campo: string, escolha: InvoiceMergeDecision["escolha"]) {
    const keys = ["consumer_class","subgroup"].includes(campo)
      ? visibleDiffs.map(d => d.campo).filter(k => ["consumer_class","subgroup"].includes(k)) : [campo];
    setChoices(prev => ({...prev,...Object.fromEntries(keys.map(k => [k,escolha]))}));
  }

  function handleSubmit() {
    const decisions: InvoiceMergeDecision[] = Object.entries(choices).map(([campo, escolha]) => ({
      campo,
      escolha,
    }));
    onApply(decisions, confirmWrongBill);
  }

  return (
    <div className="space-y-4 rounded-[var(--radius-doc)] border border-[var(--line)] bg-[var(--surface)] p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[var(--border)] pb-3">
        <div>
          <h3 className="flex items-center gap-2 font-sans text-sm font-bold text-[var(--ink)]">
            <FileText className="h-4 w-4 text-[var(--amber-700)]" aria-hidden />
            Conferência de leitura da fatura
          </h3>
          <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
            {preview.attachment?.original_filename ?? "Nova fatura"} · Nenhum campo confirmado é sobrescrito sem sua escolha.
          </p>
        </div>
        <Button type="button" variant="outline" size="sm" onClick={onDiscard} disabled={busy}>
          Descartar leitura
        </Button>
      </div>

      {hasWrongBill && (
        <StatusAlert
          severity="blocking"
          title="Possível fatura divergente"
          description={
            <div className="space-y-2">
              <ul className="list-disc space-y-1 pl-4 text-xs">
                {preview.wrong_bill_alerts.map((alert) => (
                  <li key={alert.codigo}>
                    {alert.mensagem}{" "}
                    <span className="font-mono">({alert.valor_atual} → {alert.valor_lido})</span>
                  </li>
                ))}
              </ul>
              <Checkbox
                checked={confirmWrongBill}
                onChange={(e) => setConfirmWrongBill(e.target.checked)}
                label="Confirmo que esta fatura pertence a este projeto e quero aplicar minhas escolhas."
              />
            </div>
          }
        />
      )}

      <InvoiceReadings data={preview.extracted} />
      {preview.extracted.manual_reading_required && (
        <StatusAlert
          severity="warning"
          title="Leitura manual necessária"
          description="Não foi possível ler texto confiável do arquivo enviado. Nenhum campo real foi substituído por estimativa."
        />
      )}

      {visibleDiffs.length === 0 ? (
        <p className="flex items-center gap-2 rounded-[var(--radius-doc)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3 text-xs text-[var(--ink-muted)]">
          <CheckCircle2 className="h-4 w-4 text-[var(--success)]" aria-hidden />
          Nenhuma alteração disponível para aplicar.
        </p>
      ) : (
        <div className="divide-y divide-[var(--border)] rounded-[var(--radius-doc)] border border-[var(--border)]">
          {visibleDiffs.map((diff) => {
            const badge = ACTION_LABEL[diff.acao_sugerida];
            const selected = choices[diff.campo];
            return (
              <div key={diff.campo} className="space-y-2 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {diff.bloqueante ? (
                      <ShieldAlert className="h-4 w-4 text-[var(--danger)]" aria-hidden />
                    ) : diff.acao_sugerida === "sugerir_baixa_confianca" ? (
                      <AlertTriangle className="h-4 w-4 text-[var(--warning)]" aria-hidden />
                    ) : null}
                    <span className="text-xs font-semibold text-[var(--ink)]">{diff.rotulo}</span>
                  </div>
                  <Badge variant={badge.variant}>{badge.text}</Badge>
                </div>

                <div className="grid gap-2 text-xs sm:grid-cols-2">
                  <div className="rounded border border-[var(--border)] bg-[var(--surface-subtle)] px-2.5 py-1.5">
                    <span className="block text-[10px] font-semibold uppercase tracking-wide text-[var(--ink-muted)]">
                      Atual {diff.origem_atual ? `(${diff.origem_atual})` : ""}
                    </span>
                    <span className="font-mono text-[var(--ink)]">{formatFieldValue(diff.valor_atual)}</span>
                  </div>
                  <div className="rounded border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5">
                    <span className="block text-[10px] font-semibold uppercase tracking-wide text-[var(--ink-muted)]">
                      {diff.campo === "tariff_brl_kwh" && preview.extracted.tariff_type !== "lida" ? "Tarifa calculada" : "Valor proposto"}
                    </span>
                    <span className="font-mono text-[var(--ink)]">{formatFieldValue(diff.valor_lido)}</span>
                  </div>
                </div>

                <p className="text-[11px] text-[var(--ink-muted)]">{diff.motivo}</p>

                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    aria-pressed={selected === "usar_lido" || selected === "confirmar_candidato"}
                    variant={selected === "usar_lido" || selected === "confirmar_candidato" ? "default" : "outline"}
                    onClick={() =>
                      setChoice(
                        diff.campo,
                        diff.acao_sugerida === "preencher_candidato" ? "confirmar_candidato" : "usar_lido",
                      )
                    }
                  >
                    {diff.acao_sugerida === "preencher_candidato" ? "Usar e confirmar" : "Usar valor proposto"}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    aria-pressed={selected === "manter_atual"}
                    variant={selected === "manter_atual" ? "secondary" : "outline"}
                    onClick={() => setChoice(diff.campo, "manter_atual")}
                  >
                    Manter atual
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
        <Button type="button" variant="outline" onClick={onDiscard} disabled={busy}>
          Cancelar
        </Button>
        <Button
          type="button"
          onClick={handleSubmit}
          disabled={busy || (hasWrongBill && !confirmWrongBill)}
        >
          {busy ? "Aplicando…" : "Aplicar escolhas da fatura"}
        </Button>
      </div>
    </div>
  );
}
