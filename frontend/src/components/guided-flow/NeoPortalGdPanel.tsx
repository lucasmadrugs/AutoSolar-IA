"use client";

import React, { useState } from "react";
import { AlertTriangle, Check, ClipboardCopy, ExternalLink, FileCheck2, Info, Save, ShieldAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { maskCpfOrCnpj } from "@/lib/formatters";
import type { NeoPortalSheet } from "@/lib/types";
import { cn } from "@/lib/utils";

interface NeoPortalGdPanelProps {
  sheet: NeoPortalSheet;
  hasUnsavedChanges?: boolean;
  saving?: boolean;
  onSaveNow?: () => void;
  trackingSlot?: React.ReactNode;
  onGoToTracking?: () => void;
}

export function NeoPortalGdPanel({
  sheet,
  hasUnsavedChanges = false,
  saving = false,
  onSaveNow,
  trackingSlot,
  onGoToTracking,
}: NeoPortalGdPanelProps) {
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const beneficiarias = sheet.beneficiarias ?? [];

  async function handleCopy(id: string, value: string) {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(value);
      setCopiedId(id);
      setTimeout(() => setCopiedId((curr) => (curr === id ? null : curr)), 1800);
    } catch {
      // Fallback silencioso quando navegador bloqueia clipboard sem permissão
    }
  }

  return (
    <Card className="border-[var(--line)] bg-[var(--surface)]" data-testid="neo-portal-gd-panel">
      <CardHeader className="border-b border-[var(--border)] pb-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <CardTitle className="flex items-center gap-2 font-sans text-base">
              1. Copiar pro Portal GD — Neoenergia Elektro
              <Badge variant="outline" className="font-mono text-[10px]">
                {sheet.distribuidora}
              </Badge>
            </CardTitle>
            <CardDescription className="text-xs">{sheet.aviso}</CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {onGoToTracking && !trackingSlot && (
              <Button type="button" size="sm" variant="outline" onClick={onGoToTracking} className="min-h-10 text-xs">
                Registrar protocolo / devolutiva
              </Button>
            )}
            <a
              href={sheet.portal_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-[var(--navy-950)] px-3.5 text-xs font-semibold text-[var(--surface)] hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--amber-600)]"
            >
              Abrir Portal GD Elektro
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-5 p-4 sm:p-5">
        {hasUnsavedChanges && (
          <div
            role="alert"
            data-testid="neo-unsaved-snapshot-warning"
            className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-sheet)] border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3.5 py-2.5 text-xs text-[var(--warning-text)]"
          >
            <div className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                <strong>Salve antes de copiar ou conferir.</strong> Existem alterações locais ainda não salvas — a folha abaixo reflete o último snapshot salvo.
              </span>
            </div>
            {onSaveNow && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={saving}
                onClick={onSaveNow}
                className="min-h-9 shrink-0 bg-[var(--surface)] text-xs"
              >
                <Save className="h-3.5 w-3.5" aria-hidden="true" />
                Salvar agora
              </Button>
            )}
          </div>
        )}

        {/* Seções campo a campo copiáveis da fonte única */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {sheet.sections.map((section) => (
            <div
              key={section.id}
              className="rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5 space-y-2.5"
            >
              <h4 className="text-xs font-bold text-[var(--ink)]">{section.titulo}</h4>
              <dl className="space-y-1.5">
                {section.campos.map((campo) => {
                  const key = `${section.id}:${campo.id}`;
                  const isCopied = copiedId === key;
                  return (
                    <div
                      key={key}
                      className="flex items-center justify-between gap-2 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5"
                    >
                      <div className="min-w-0">
                        <dt className="text-[10.5px] font-medium text-[var(--ink-muted)]">
                          {campo.rotulo}
                        </dt>
                        <dd className="truncate font-mono text-xs font-semibold text-[var(--ink)]">
                          {campo.valor || "Pendente na fonte única"}
                        </dd>
                      </div>
                      <button
                        type="button"
                        disabled={!campo.valor}
                        onClick={() => void handleCopy(key, campo.valor)}
                        aria-label={`Copiar ${campo.rotulo}`}
                        className="inline-flex h-8 shrink-0 items-center gap-1 rounded border border-[var(--border)] px-2 text-[10.5px] font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--amber-600)]"
                      >
                        {isCopied ? (
                          <>
                            <Check className="h-3 w-3 text-[var(--success-text)]" aria-hidden="true" />
                            Copiado
                          </>
                        ) : (
                          <>
                            <ClipboardCopy className="h-3 w-3" aria-hidden="true" />
                            Copiar
                          </>
                        )}
                      </button>
                    </div>
                  );
                })}
              </dl>

              {section.id === "compensacao" && beneficiarias.length > 0 && (
                <div className="space-y-2 border-t border-[var(--border)] pt-2.5" data-testid="neo-portal-beneficiaries">
                  <p className="text-[11px] font-bold text-[var(--ink)]">
                    UCs beneficiárias salvas (copiar campo a campo)
                  </p>
                  {beneficiarias.map((row, idx) => {
                    const pctStr = `${row.percentage.toLocaleString("pt-BR", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}%`;
                    const docMasked = row.document ? maskCpfOrCnpj(row.document) : "";
                    const items = [
                      { id: `uc-${idx}`, label: "UC", value: row.uc_number },
                      { id: `pct-${idx}`, label: "%", value: pctStr },
                      { id: `doc-${idx}`, label: "CPF/CNPJ", value: docMasked },
                    ];
                    return (
                      <div
                        key={`${row.uc_number}-${idx}`}
                        className="space-y-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] p-2.5 text-xs"
                      >
                        <p className="font-semibold text-[var(--ink)]">
                          #{idx + 1} · {row.holder_name || "Titular não informado"}
                        </p>
                        <div className="flex flex-wrap gap-1.5">
                          {items.map((item) => {
                            const key = `ben:${item.id}`;
                            const isCopied = copiedId === key;
                            return (
                              <button
                                key={key}
                                type="button"
                                disabled={!item.value}
                                onClick={() => void handleCopy(key, item.value)}
                                aria-label={`Copiar ${item.label} da beneficiária ${idx + 1}`}
                                className="inline-flex min-h-8 items-center gap-1 rounded border border-[var(--border)] bg-[var(--surface-subtle)] px-2 text-[10.5px] font-mono font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--amber-600)]"
                              >
                                <span className="font-sans text-[var(--ink-muted)]">{item.label}:</span>
                                <span>{item.value || "Pendente"}</span>
                                {isCopied ? (
                                  <Check className="h-3 w-3 text-[var(--success-text)]" aria-hidden="true" />
                                ) : (
                                  <ClipboardCopy className="h-3 w-3" aria-hidden="true" />
                                )}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          ))}
        </div>

        {/* Lembretes exclusivamente preenchidos no Portal GD */}
        <div className="rounded-[var(--radius-sheet)] border border-[var(--warning-border)] bg-[var(--warning-bg)] p-3.5 space-y-2">
          <p className="flex items-center gap-1.5 text-xs font-bold text-[var(--ink)]">
            <Info className="h-3.5 w-3.5 text-[var(--warning)]" aria-hidden="true" />
            Preencher diretamente no Portal GD (sem formulário duplicado aqui)
          </p>
          <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs text-[var(--ink)]">
            {sheet.lembretes_portal.map((item) => (
              <li key={item.id} className="rounded border border-[var(--border)] bg-[var(--surface)] px-2.5 py-2">
                <p className="font-semibold">{item.titulo}</p>
                <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">{item.detalhe}</p>
              </li>
            ))}
          </ul>
        </div>

        {/* Checklist de anexos com nomes internos seguros */}
        <div className="space-y-2">
          <h4 className="flex items-center gap-1.5 text-xs font-bold text-[var(--ink)]">
            <FileCheck2 className="h-3.5 w-3.5 text-[var(--ink-muted)]" aria-hidden="true" />
            Checklist de anexos para reenvio no Portal GD (nomes internos seguros)
          </h4>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {sheet.checklist_anexos.map((anexo) => (
              <div
                key={anexo.doc_kind}
                className={cn(
                  "flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs",
                  anexo.status === "pronto"
                    ? "border-[var(--success-border)] bg-[var(--success-bg)]/50"
                    : anexo.status === "nao_aplicavel"
                      ? "border-[var(--border)] bg-[var(--surface-subtle)] opacity-70"
                      : "border-[var(--warning-border)] bg-[var(--warning-bg)]/40",
                )}
              >
                <div className="min-w-0">
                  <p
                    id={`doc-checklist-neo-${anexo.doc_kind}`}
                    tabIndex={-1}
                    className="scroll-mt-48 rounded font-semibold text-[var(--ink)] focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--amber-500)] lg:scroll-mt-44"
                  >
                    {anexo.rotulo}
                  </p>
                  {anexo.safe_filename && (
                    <p className="truncate text-[10.5px] text-[var(--ink-muted)]">
                      Arquivo conferido
                      {anexo.sha256_short ? (
                        <>
                          {" · "}
                          <span className="font-mono">SHA-256 {anexo.sha256_short}</span>
                        </>
                      ) : null}
                    </p>
                  )}
                </div>
                <Badge
                  variant={
                    anexo.status === "pronto"
                      ? "emerald"
                      : anexo.status === "nao_aplicavel"
                        ? "outline"
                        : "amber"
                  }
                  className="shrink-0 text-[10px]"
                >
                  {anexo.status === "pronto"
                    ? "Pronto"
                    : anexo.status === "nao_aplicavel"
                      ? "N/A"
                      : "Pendente"}
                </Badge>
              </div>
            ))}
          </div>
        </div>

        {/* Resumo interno de acompanhamento + formulário inline opcional */}
        <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5 space-y-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-[var(--ink)]">
              <ShieldAlert className="h-3.5 w-3.5 text-[var(--ink-muted)]" aria-hidden="true" />
              <span>
                Acompanhamento interno:{" "}
                <strong>{sheet.acompanhamento.etapa}</strong>
                {sheet.acompanhamento.protocolo
                  ? ` · Protocolo ${sheet.acompanhamento.protocolo}`
                  : " · Sem protocolo registrado"}
                {` · ${sheet.acompanhamento.eventos.length} evento(s)`}
              </span>
            </div>
            <span className="text-[11px] text-[var(--ink-muted)]">
              Eventos e devolutivas não entram no manifesto pronto compartilhável.
            </span>
          </div>
          {trackingSlot}
        </div>
      </CardContent>
    </Card>
  );
}
