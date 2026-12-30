"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { AlertTriangle, Check, CheckCircle2, Copy, Download, ExternalLink, Info, ShieldAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cleanChecklistLabel } from "@/lib/documentDisplayNames";
import type { CpflPortalSheet, HomologationDocumentKey } from "@/lib/types";
import { cn } from "@/lib/utils";

interface CpflGuidedBlocksProps {
  portal: CpflPortalSheet;
  downloadingDoc: string | null;
  onDownload: (docKey: HomologationDocumentKey) => void;
}

const STATUS_BADGE: Record<"pronto" | "pendente" | "nao_aplicavel", { label: string; variant: "emerald" | "amber" | "outline" }> = {
  pronto: { label: "Pronto", variant: "emerald" },
  pendente: { label: "Pendente", variant: "amber" },
  nao_aplicavel: { label: "Não aplicável", variant: "outline" },
};

function CopyFieldButton({ label, value }: { label: string; value: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const [statusText, setStatusText] = useState("");
  const lastMsgRef = useRef("");
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => () => {
    if (timerRef.current) clearTimeout(timerRef.current);
  }, []);

  async function handleCopy() {
    if (!value) return;
    let ok = false;
    try {
      await navigator.clipboard.writeText(value);
      ok = true;
    } catch {
      try {
        const previousFocus = document.activeElement as HTMLElement | null;
        const field = document.createElement("textarea");
        field.value = value;
        field.setAttribute("readonly", "");
        field.style.cssText = "position:fixed;inset-block-start:0;opacity:0";
        document.body.append(field);
        field.select();
        ok = document.execCommand("copy");
        field.remove();
        previousFocus?.focus({ preventScroll: true });
      } catch {
        ok = false;
      }
    }
    if (timerRef.current) clearTimeout(timerRef.current);
    let message = ok ? "Copiado" : "Falha ao copiar";
    if (message === lastMsgRef.current) message += "\u00A0";
    lastMsgRef.current = message;
    setState(ok ? "copied" : "failed");
    setStatusText("");
    requestAnimationFrame(() => setStatusText(message));
    timerRef.current = setTimeout(() => {
      setState("idle");
      setStatusText("");
    }, 2000);
  }

  return (
    <span className="relative inline-flex items-center gap-1.5">
      <button
        type="button"
        onClick={handleCopy}
        aria-label={`Copiar ${label}`}
        data-copied={state === "copied" ? "" : undefined}
        data-failed={state === "failed" ? "" : undefined}
        className={cn(
          "inline-flex min-h-8 min-w-8 items-center justify-center rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-[11px] font-semibold text-[var(--ink)] transition-opacity hover:bg-[var(--surface-subtle)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--navy-950)] motion-reduce:transition-none",
          state === "copied" && "border-[var(--emerald)] text-[var(--emerald-text)]",
          state === "failed" && "border-[var(--danger)] text-[var(--danger-text)]",
        )}
      >
        {state === "copied" ? (
          <Check className="h-3.5 w-3.5" aria-hidden="true" />
        ) : (
          <Copy className="h-3.5 w-3.5" aria-hidden="true" />
        )}
      </button>
      <span
        role="status"
        className={cn(
          "pointer-events-none text-[10px] font-semibold text-[var(--ink-muted)] transition-opacity duration-150 motion-reduce:transition-none",
          statusText ? "opacity-100" : "opacity-0",
        )}
      >
        {statusText}
      </span>
    </span>
  );
}

export function CpflGuidedBlocks({ portal, downloadingDoc, onDownload }: CpflGuidedBlocksProps) {
  const benefTitleId = useId();
  const checkTitleId = useId();
  const precision = portal.is_alteration ? 4 : 2;
  const hasBenef = portal.beneficiarias.length > 0;

  return (
    <div className="space-y-4" data-testid="cpfl-guided-blocks">
      <Card className="border-[var(--amber)]/50 bg-[var(--amber-bg)]/40">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-sm text-[var(--ink)]">
                <ShieldAlert className="h-4 w-4 text-[var(--amber-text)]" aria-hidden="true" />
                Pacote de estudo/revisão CPFL — {portal.distribuidora_nome} (Serviço 60 BT)
              </CardTitle>
              <CardDescription className="mt-1 text-xs text-[var(--ink-secondary)]">
                {portal.aviso}
              </CardDescription>
            </div>
            <a
              href={portal.portal_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-[var(--navy-950)] px-3.5 text-xs font-semibold text-white hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--navy-950)]"
            >
              Abrir Portal Projetos Particulares
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          </div>
        </CardHeader>
        <CardContent className="space-y-3 pt-0">
          {portal.g2_vigencia_alerta && (
            <div className="flex items-start gap-2 rounded-lg border border-[var(--amber)] bg-[var(--surface)] p-3 text-xs text-[var(--ink)]">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--amber-text)]" aria-hidden="true" />
              <span>{portal.g2_vigencia_alerta}</span>
            </div>
          )}

          <div className="flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 text-xs text-[var(--ink-secondary)]">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--ink-muted)]" aria-hidden="true" />
            <span>
              No projeto grátis, as saídas saem somente em PDF (<span className="font-mono">Espelho Serviço 60 (.pdf)</span> e diagramas/documentos em PDF). Os Anexos oficiais E (<span className="font-mono">.docx</span>), F (<span className="font-mono">.xlsx</span>) e G.1/G.2 (<span className="font-mono">.xlsx/.docx</span>) só existem em formato editável nesta versão (sem equivalente PDF oficial) e exigem projeto pago ou concessão do suporte — o pacote grátis CPFL não inclui esses anexos para protocolo completo.
            </span>
          </div>

          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={downloadingDoc === "cpfl_anexo_e"}
              onClick={() => onDownload("cpfl_anexo_e")}
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Anexo E oficial (.docx)
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={downloadingDoc === "cpfl_anexo_f"}
              onClick={() => onDownload("cpfl_anexo_f")}
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Anexo F oficial (.xlsx)
            </Button>
            {hasBenef && !portal.is_alteration && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={downloadingDoc === "cpfl_anexo_g1"}
                onClick={() => onDownload("cpfl_anexo_g1")}
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                Anexo G.1 oficial (.xlsx)
              </Button>
            )}
            {hasBenef && portal.is_alteration && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={downloadingDoc === "cpfl_anexo_g2"}
                onClick={() => onDownload("cpfl_anexo_g2")}
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                Anexo G.2 (.docx · alerta v1.9)
              </Button>
            )}
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={downloadingDoc === "cpfl_portal_mirror"}
              onClick={() => onDownload("cpfl_portal_mirror")}
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Espelho Serviço 60 (.pdf)
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Espelho assistido — copiar campo a campo (Serviço 60 BT)</CardTitle>
          <CardDescription className="text-xs">
            Somente dados canônicos nascidos no AutoSolar. Nenhum campo exclusivo do portal é duplicado aqui.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {portal.sections.map((section) => (
            <div key={section.id} className="space-y-2">
              <h4 className="text-xs font-bold uppercase tracking-wide text-[var(--ink-muted)]">
                {section.titulo}
              </h4>
              <div className="divide-y divide-[var(--border)] rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)]/40">
                {section.campos.map((campo) => (
                  <div
                    key={campo.id}
                    className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs"
                  >
                    <span className="font-semibold text-[var(--ink-secondary)]">{campo.rotulo}</span>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[var(--ink)]">{campo.valor || "—"}</span>
                      {campo.valor ? <CopyFieldButton label={campo.rotulo} value={campo.valor} /> : null}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}

          {hasBenef && (
            <div className="space-y-2">
              <h4 id={benefTitleId} className="text-xs font-bold uppercase tracking-wide text-[var(--ink-muted)]">
                Beneficiárias SCEE (Anexo {portal.is_alteration ? "G.2" : "G.1"} — soma 100%, máx. {precision} casas)
              </h4>
              <div
                tabIndex={0}
                role="region"
                aria-labelledby={benefTitleId}
                className="overflow-auto rounded-lg border border-[var(--border)]"
              >
                <table className="w-full border-collapse text-left text-xs">
                  <thead className="bg-[var(--surface-subtle)]">
                    <tr>
                      <th scope="col" className="px-3 py-2 font-bold text-[var(--ink-secondary)]">UC Beneficiária</th>
                      <th scope="col" className="px-3 py-2 font-bold text-[var(--ink-secondary)]">Titular</th>
                      <th scope="col" className="px-3 py-2 text-right font-bold text-[var(--ink-secondary)]">%</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {portal.beneficiarias.map((row, idx) => (
                      <tr key={`${row.uc_number}-${idx}`}>
                        <th scope="row" className="px-3 py-2 font-mono font-semibold text-[var(--ink)]">
                          {row.uc_number}
                        </th>
                        <td className="px-3 py-2 text-[var(--ink-secondary)]">{row.holder_name || "—"}</td>
                        <td className="px-3 py-2 text-right font-mono text-[var(--ink)]">
                          {row.percentage.toFixed(precision).replace(".", ",")}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle id={checkTitleId} className="flex items-center gap-2 text-sm">
            <CheckCircle2 className="h-4 w-4 text-[var(--navy-950)]" aria-hidden="true" />
            Checklist documental CPFL (PF/PJ, ART/Certidão, AFCI/NBR)
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div
            tabIndex={0}
            role="region"
            aria-labelledby={checkTitleId}
            className="overflow-auto rounded-lg border border-[var(--border)]"
          >
            <table className="w-full border-collapse text-left text-xs">
              <thead className="bg-[var(--surface-subtle)]">
                <tr>
                  <th scope="col" className="px-3 py-2 font-bold text-[var(--ink-secondary)]">Documento</th>
                  <th scope="col" className="px-3 py-2 font-bold text-[var(--ink-secondary)]">Status</th>
                  <th scope="col" className="px-3 py-2 font-bold text-[var(--ink-secondary)]">Nota</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {portal.checklist_anexos.map((item) => {
                  const st = STATUS_BADGE[item.status];
                  return (
                    <tr key={item.doc_kind}>
                      <th
                        id={`doc-checklist-cpfl-${item.doc_kind}`}
                        scope="row"
                        tabIndex={-1}
                        className="scroll-mt-48 rounded px-3 py-2 font-semibold text-[var(--ink)] focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--amber-500)] lg:scroll-mt-44"
                      >
                        {cleanChecklistLabel(item.rotulo, item.doc_kind)}
                      </th>
                      <td className="px-3 py-2">
                        <Badge variant={st.variant}>{item.doc_kind.startsWith("cpfl_anexo_") && item.status === "pronto" ? "Para revisão" : st.label}</Badge>
                      </td>
                      <td className="px-3 py-2 text-[var(--ink-muted)]">{item.nota || "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)]/60 p-3">
            <p className="flex items-center gap-1.5 text-xs font-bold text-[var(--ink)]">
              <Info className="h-3.5 w-3.5 text-[var(--ink-muted)]" aria-hidden="true" />
              Pendências externas do Serviço 60 (sem prints autenticados neste despacho)
            </p>
            <ul className="mt-1.5 list-disc space-y-1 pl-5 text-xs text-[var(--ink-secondary)]">
              {portal.pendencias_externas_servico60.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
