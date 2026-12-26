"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { confirmEssItem } from "@/lib/api";
import type { EssReviewReport, GuidedFlowResponse } from "@/lib/types";

type Props = {
  projectId: string;
  report: EssReviewReport;
  deadlines: string[];
  onFlowUpdated: (flow: GuidedFlowResponse) => void;
};

export function EssReview({ projectId, report, deadlines, onFlowUpdated }: Props) {
  const [reference, setReference] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState("");
  const pending = report.items.filter((i) => !i.confirmed).length;

  async function record(item: EssReviewReport["items"][number], choice: string) {
    if (
      !window.confirm(
        [item.text, item.choices[choice], "Registrar esta declaração com sua conta e a data de hoje?"].join(
          "\n\n",
        ),
      )
    )
      return;
    setBusy(true);
    setError("");
    try {
      const next = await confirmEssItem(projectId, {
        fingerprint: report.fingerprint,
        item: item.id,
        choice,
        reference: choice === "gov_br_aceite" ? reference.trim() : undefined,
      });
      setReference("");
      setEditing("");
      onFlowUpdated(next);
    } catch {
      setError(
        "Não foi possível confirmar o registro. Reabra a revisão e confira os dados antes de tentar de novo.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Conferência da Energisa Sul-Sudeste</CardTitle>
        <CardDescription>
          {report.sources.norm} · Confirme cada item aplicável com o RT. O registro vale para os dados atuais
          e não substitui a análise da distribuidora.
        </CardDescription>
        <p aria-live="polite" className="text-sm font-semibold">
          {pending} de {report.items.length} por conferir
        </p>
        {report.revision_changed && (
          <p role="alert">
            A norma ou modelo mudou ou a versão anterior não foi registrada. Confira as pendências e gere
            novamente os documentos afetados.
          </p>
        )}
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <ul className="list-disc space-y-1 pl-5">
          {report.notices.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
        <details>
          <summary className="cursor-pointer font-semibold">Prazos de acompanhamento</summary>
          {deadlines.map((d) => (
            <p key={d}>{d}</p>
          ))}
        </details>
        {report.items.map((item) => (
          <section key={item.id} className="space-y-2 border-t border-[var(--line)] pt-3">
            <h3 className="font-semibold">
              {item.title} {item.stale && "· Refazer conferência"}
            </h3>
            <p className="text-xs text-[var(--ink-muted)]">{item.level}</p>
            <p>{item.text}</p>
            {item.confirmed && item.choice && item.at && (
              <p className="font-semibold text-[var(--success-text)]">
                {item.choices[item.choice]} · Registro de {new Date(item.at).toLocaleString("pt-BR")}
              </p>
            )}
            {item.confirmed && editing !== item.id ? (
              <Button variant="ghost" type="button" disabled={busy} onClick={() => setEditing(item.id)}>
                Rever declaração
              </Button>
            ) : (
              Object.entries(item.choices).map(([choice, label]) => (
                <div key={choice} className="space-y-2">
                  {choice === "gov_br_aceite" && (
                    <label className="block">
                      Referência do aceite expresso para gov.br (protocolo, sem dados pessoais)
                      <input
                        className="mt-1 block w-full rounded border p-2"
                        value={reference}
                        maxLength={100}
                        onChange={(e) => setReference(e.target.value)}
                      />
                    </label>
                  )}
                  <Button
                    type="button"
                    variant="outline"
                    className="h-auto whitespace-normal py-2"
                    disabled={busy || (choice === "gov_br_aceite" && reference.trim().length < 3)}
                    onClick={() => record(item, choice)}
                  >
                    {label}
                  </Button>
                </div>
              ))
            )}
          </section>
        ))}
        {error && <p role="alert">{error}</p>}
      </CardContent>
    </Card>
  );
}
