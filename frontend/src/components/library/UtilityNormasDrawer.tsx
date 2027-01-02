"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BookOpen,
  ClipboardCheck,
  ExternalLink,
  Globe,
  Loader2,
  ShieldCheck,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { StatusAlert } from "@/components/ui/status-alert";
import { listNormasConcessionarias } from "@/lib/api";
import { NormaDownloadButton } from "./NormaDownloadButton";
import type { ConcessionariaNormasSummary, NormaDocumento } from "@/lib/types";
import { cn } from "@/lib/utils";
import { NORMA_CATEGORIA_MAP, NORMA_STATUS_META } from "./normasConstants";

interface UtilityNormasDrawerProps {
  open: boolean;
  utilityKey: string;
  nivelTensao?: string;
  potenciaKw?: number;
  onClose: () => void;
}

export function UtilityNormasDrawer({
  open,
  utilityKey,
  nivelTensao,
  potenciaKw,
  onClose,
}: UtilityNormasDrawerProps) {
  const [conc, setConc] = useState<ConcessionariaNormasSummary | null>(null);
  const [baseNacional, setBaseNacional] = useState<NormaDocumento[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !utilityKey) return;
    let active = true;
    Promise.resolve()
      .then(() => {
        if (active) {
          setLoading(true);
          setErrorMsg(null);
        }
        return listNormasConcessionarias({
          concessionaria_id: utilityKey,
          nivel_tensao: nivelTensao,
          potencia_kw: potenciaKw,
        });
      })
      .then((res) => {
        if (!active) return;
        setConc(res.concessionarias[0] ?? null);
        setBaseNacional(res.base_nacional ?? []);
      })
      .catch((err) => {
        if (!active) return;
        setErrorMsg(
          err instanceof Error ? err.message : "Não foi possível carregar as normas da concessionária.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [open, utilityKey, nivelTensao, potenciaKw]);

  const r = conc?.regras_projeto;

  return (
    <Dialog
      open={open}
      onOpenChange={(nextOpen) => {
        if (!nextOpen) onClose();
      }}
      labelledBy="utility-normas-drawer-title"
      className="ml-auto mr-0 my-0 h-dvh max-h-dvh w-[min(576px,100vw)] rounded-none border-l border-[var(--border)] p-0"
    >
      <div
        id="drawer-utility-normas"
        className="flex min-h-0 flex-1 flex-col bg-[var(--surface)]"
      >
        {/* Cabeçalho */}
        <div className="flex items-start justify-between gap-3 border-b border-[var(--border)] bg-[var(--navy-950)] px-5 py-4 text-[var(--surface)]">
          <div className="min-w-0 space-y-1">
            <p className="font-mono text-[10px] font-bold uppercase tracking-widest text-[var(--amber-500)]">
              Exigências &amp; Modelos da Concessionária
            </p>
            <h2
              id="utility-normas-drawer-title"
              className="break-words font-sans text-base font-extrabold sm:text-lg"
            >
              {conc ? `${conc.sigla} — ${conc.ufs.join("/")}` : utilityKey}
            </h2>
            {conc && (
              <p className="break-words text-xs text-[var(--surface)]/75">
                {conc.nome_oficial} · {conc.grupo_economico}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar painel de exigências"
            className="app-focus-dark -mr-1.5 -mt-1 flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-[var(--radius-pill)] bg-[var(--surface)]/10 text-[var(--surface)]/85 transition-colors hover:bg-[var(--surface)]/20 hover:text-[var(--surface)]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Corpo */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {loading ? (
            <div role="status" aria-live="polite" className="flex flex-col items-center justify-center gap-2 py-16 text-xs text-[var(--ink-muted)]">
              <Loader2 className="h-5 w-5 animate-spin text-[var(--amber-600)] motion-reduce:animate-none" aria-hidden="true" />
              Carregando normas, modelos e pegadinhas de {utilityKey}...
            </div>
          ) : errorMsg ? (
            <StatusAlert severity="blocking" title={errorMsg} />
          ) : !conc ? (
            <div className="rounded-[var(--radius-sheet)] border border-dashed border-[var(--line)] p-6 text-center text-xs text-[var(--ink-muted)]">
              Concessionária não localizada no acervo de normas.
            </div>
          ) : (
            <>
              {/* Resumo rápido + Portal Oficial */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <Badge variant="outline" className="bg-[var(--surface)] font-mono text-[11px]">
                    {conc.categorias_cobertas}/{conc.total_categorias} categorias
                  </Badge>
                  <span className="text-[var(--ink-muted)]">
                    <strong className="text-[var(--ink)]">{conc.verificados_count}</strong> verificados ·{" "}
                    <strong className="text-[var(--ink)]">{conc.links_oficiais_count}</strong> links oficiais
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Button asChild variant="outline" size="sm" className="min-h-11 text-[11px] sm:min-h-9">
                    <Link
                      href={`/exigencias?concessionaria=${encodeURIComponent(utilityKey)}`}
                    >
                      <ClipboardCheck className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                      Guia de campo
                    </Link>
                  </Button>
                  {conc.url_portal_gd && (
                    <Button asChild variant="navy" size="sm" className="min-h-11 text-[11px] sm:min-h-9">
                      <a href={conc.url_portal_gd} target="_blank" rel="noopener noreferrer">
                        <Globe className="h-3 w-3 text-[var(--amber-500)]" aria-hidden="true" />
                        Portal GD
                        <span className="sr-only"> (abre em nova aba)</span>
                      </a>
                    </Button>
                  )}
                </div>
              </div>

              {/* Checklist & Pegadinhas */}
              {r && (
                <div className="rounded-xl border border-[var(--amber-border)] bg-[var(--surface)] p-4 space-y-3">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-[var(--amber-700)]" aria-hidden="true" />
                    <h3 className="text-xs font-extrabold uppercase tracking-wider text-[var(--ink)]">
                      Requisitos de Projeto &amp; Protocolo
                    </h3>
                  </div>

                  <div className="flex flex-wrap gap-1.5 text-[11px]">
                    <span className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5 font-semibold text-[var(--ink)]">
                      Formatos: <span className="font-mono">{(r.formatos_aceitos || ["PDF"]).join(" / ")}</span>
                    </span>
                    {r.assinatura_aceita && (
                      <span className="rounded-md border border-[var(--success-border)] bg-[var(--success-bg)] px-2 py-0.5 font-semibold text-[var(--success-text)]">
                        {r.assinatura_aceita}
                      </span>
                    )}
                    {r.exige_modelo_procuracao_proprio && (
                      <span className="rounded-md border border-[var(--line)] bg-[var(--surface)] px-2 py-0.5 font-semibold text-[var(--ink)]">
                        Procuração modelo próprio
                      </span>
                    )}
                    {r.exige_modelo_memorial_proprio && (
                      <span className="rounded-md border border-[var(--line)] bg-[var(--surface-subtle)] px-2 py-0.5 font-semibold text-[var(--ink)]">
                        Memorial modelo próprio
                      </span>
                    )}
                    {r.exige_dwg_dxf && (
                      <span className="rounded-md border border-[var(--navy-950)]/25 bg-[var(--surface-subtle)] px-2 py-0.5 font-semibold text-[var(--navy-950)]">
                        Exige DWG/DXF
                      </span>
                    )}
                    {r.exige_dsv_ca && (
                      <span className="rounded-md border border-[var(--danger-border)] bg-[var(--danger-bg)] px-2 py-0.5 font-semibold text-[var(--danger-text)]">
                        Exige DSV CA
                      </span>
                    )}
                    {r.atencao_inversao_fluxo && (
                      <span className="inline-flex items-center gap-1 rounded-md border border-[var(--amber-border)] bg-[var(--amber-bg)] px-2 py-0.5 font-bold text-[var(--warning-text)]">
                        <AlertTriangle className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                        Inversão de Fluxo
                      </span>
                    )}
                  </div>

                  {r.obs_padrao_entrada && (
                    <p className="text-xs text-[var(--ink)]">
                      <strong className="text-[var(--ink)]">Padrão de Entrada:</strong> {r.obs_padrao_entrada}
                    </p>
                  )}

                  {r.pegadinhas_reprovacao && r.pegadinhas_reprovacao.length > 0 && (
                    <div className="rounded-lg border border-[var(--amber-border)] bg-[var(--surface)] p-3">
                      <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--amber-700)]">
                        Pegadinhas frequentes de reprovação
                      </p>
                      <ul className="mt-1 space-y-1 text-xs text-[var(--ink)] list-disc pl-4">
                        {r.pegadinhas_reprovacao.map((p, idx) => (
                          <li key={idx}>{p}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {r.notas_personalizadas && (
                    <p className="rounded-lg border border-[var(--line)] bg-[var(--surface-subtle)] px-3 py-2 text-xs text-[var(--ink)]">
                      <strong>Nota do seu escritório:</strong> {r.notas_personalizadas}
                    </p>
                  )}
                </div>
              )}

              {/* Lista de Documentos & Modelos */}
              <div className="space-y-2.5">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-[var(--ink-muted)]">
                  Normas, Memorial, Procuração &amp; Formulários ({conc.documentos.length})
                </h3>
                <div className="space-y-2.5">
                  {conc.documentos.map((doc) => {
                    const catMeta = NORMA_CATEGORIA_MAP[doc.categoria];
                    const stMeta = NORMA_STATUS_META[doc.status_verificacao];
                    return (
                      <div
                        key={doc.id}
                        className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5 space-y-2"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span
                              className={cn(
                                "rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase",
                                catMeta?.badgeClass,
                              )}
                            >
                              {catMeta?.shortBadge || doc.categoria_label}
                            </span>
                            <span className="rounded bg-[var(--surface-subtle)] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[var(--ink)]">
                              {doc.formato}
                            </span>
                            {doc.codigo_norma && (
                              <span className="font-mono text-[11px] font-bold text-[var(--ink)]">
                                {doc.codigo_norma}
                              </span>
                            )}
                          </div>
                          <span
                            className={cn(
                              "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-bold",
                              stMeta.pillClass,
                            )}
                          >
                            <span className={cn("h-1.5 w-1.5 rounded-full", stMeta.dotClass)} />
                            {stMeta.label}
                          </span>
                        </div>

                        <p className="text-xs font-bold text-[var(--ink)]">{doc.titulo}</p>
                        {doc.resumo_exigencias && (
                          <p className="text-[11px] leading-relaxed text-[var(--ink-muted)]">
                            {doc.resumo_exigencias}
                          </p>
                        )}

                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          {doc.has_uploaded_file && (
                            <NormaDownloadButton doc={doc} variant="navy" className="min-h-11 text-[11px] sm:min-h-9">
                              Baixar {doc.formato}
                            </NormaDownloadButton>
                          )}
                          {doc.url_oficial && (
                            <Button asChild variant="outline" size="sm" className="min-h-11 text-[11px] sm:min-h-9">
                              <a href={doc.url_oficial} target="_blank" rel="noopener noreferrer">
                                <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                Abrir Fonte Oficial
                                <span className="sr-only"> (abre em nova aba)</span>
                              </a>
                            </Button>
                          )}
                          {!doc.has_uploaded_file && !doc.url_oficial && doc.observacao_verificacao && (
                            <span className="text-[11px] text-[var(--amber-700)]">
                              {doc.observacao_verificacao}
                            </span>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Base Nacional compacta */}
              {baseNacional.length > 0 && (
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5 space-y-2">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                    Base Regulatória Nacional Aplicável
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {baseNacional.map((nd) =>
                      nd.url_oficial ? (
                        <a
                          key={nd.id}
                          href={nd.url_oficial}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="app-focus inline-flex min-h-11 items-center gap-1 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink)] hover:border-[var(--amber-500)] sm:min-h-9"
                        >
                          {nd.codigo_norma || nd.titulo}
                          <span className="sr-only"> (abre em nova aba)</span>
                          <ExternalLink className="h-2.5 w-2.5 text-[var(--ink-muted)]" aria-hidden="true" />
                        </a>
                      ) : (
                        <span
                          key={nd.id}
                          className="inline-flex min-h-9 items-center rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink-muted)]"
                        >
                          {nd.codigo_norma || nd.titulo}
                        </span>
                      ),
                    )}
                  </div>
                </div>
              )}
            </>
          )}
        </div>

        {/* Rodapé */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] bg-[var(--surface-subtle)] px-5 py-3">
          <Button asChild variant="outline" size="sm" className="min-h-11 text-xs sm:min-h-9">
            <Link href="/biblioteca?tab=normas">
              <BookOpen className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
              Abrir na Biblioteca Completa
            </Link>
          </Button>
          <Button type="button" variant="navy" size="sm" className="min-h-11 text-xs sm:min-h-9" onClick={onClose}>
            Fechar
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
