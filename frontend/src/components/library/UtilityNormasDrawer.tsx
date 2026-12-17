"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BookOpen,
  Download,
  ExternalLink,
  Globe,
  Loader2,
  ShieldCheck,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { getNormaArquivoUrl, listNormasConcessionarias } from "@/lib/api";
import type { ConcessionariaNormasSummary, NormaDocumento } from "@/lib/types";
import { cn } from "@/lib/utils";
import { NORMA_CATEGORIA_MAP, NORMA_STATUS_META } from "./normasConstants";

interface UtilityNormasDrawerProps {
  open: boolean;
  utilityKey: string;
  onClose: () => void;
}

export function UtilityNormasDrawer({ open, utilityKey, onClose }: UtilityNormasDrawerProps) {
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
        return listNormasConcessionarias({ concessionaria_id: utilityKey });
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
  }, [open, utilityKey]);

  if (!open) return null;

  const r = conc?.regras_projeto;

  return (
    <div
      id="drawer-utility-normas"
      className="fixed inset-0 z-50 flex justify-end bg-[#0F172A]/50 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <aside
        className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl border-l border-[#E2E8F0]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabeçalho */}
        <div className="flex items-start justify-between gap-3 border-b border-[#E2E8F0] bg-[#11182B] px-5 py-4 text-white">
          <div className="min-w-0 space-y-1">
            <p className="text-[10px] font-bold uppercase tracking-widest text-[#F5A114]">
              Exigências &amp; Modelos da Concessionária
            </p>
            <h2 className="font-display text-base sm:text-lg font-extrabold truncate">
              {conc ? `${conc.sigla} — ${conc.ufs.join("/")}` : utilityKey}
            </h2>
            {conc && (
              <p className="truncate text-xs text-slate-300">
                {conc.nome_oficial} · {conc.grupo_economico}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar painel de exigências"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/10 text-slate-200 hover:bg-white/20 cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Corpo */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {loading ? (
            <div className="flex flex-col items-center justify-center gap-2 py-16 text-xs text-[#64748B]">
              <Loader2 className="h-5 w-5 animate-spin text-[#F5A114]" />
              Carregando normas, modelos e pegadinhas de {utilityKey}...
            </div>
          ) : errorMsg ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
              {errorMsg}
            </div>
          ) : !conc ? (
            <div className="rounded-xl border border-dashed border-[#CBD5E1] p-6 text-center text-xs text-[#64748B]">
              Concessionária não localizada no acervo de normas.
            </div>
          ) : (
            <>
              {/* Resumo rápido + Portal Oficial */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <Badge variant="outline" className="bg-white font-mono text-[11px]">
                    {conc.categorias_cobertas}/{conc.total_categorias} categorias
                  </Badge>
                  <span className="text-[#475569]">
                    <strong className="text-[#11182B]">{conc.verificados_count}</strong> verificados ·{" "}
                    <strong className="text-[#11182B]">{conc.links_oficiais_count}</strong> links oficiais
                  </span>
                </div>
                {conc.url_portal_gd && (
                  <Button asChild variant="navy" size="sm" className="h-7 text-[11px]">
                    <a href={conc.url_portal_gd} target="_blank" rel="noopener noreferrer">
                      <Globe className="h-3 w-3 text-[#F5A114]" />
                      Portal GD
                    </a>
                  </Button>
                )}
              </div>

              {/* Checklist & Pegadinhas */}
              {r && (
                <div className="rounded-xl border border-amber-200/90 bg-[#FFFDF7] p-4 space-y-3">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-[#D97706]" />
                    <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#11182B]">
                      Requisitos de Projeto &amp; Protocolo
                    </h3>
                  </div>

                  <div className="flex flex-wrap gap-1.5 text-[11px]">
                    <span className="rounded-md border border-[#E2E8F0] bg-white px-2 py-0.5 font-semibold text-[#1E293B]">
                      Formatos: <span className="font-mono">{(r.formatos_aceitos || ["PDF"]).join(" / ")}</span>
                    </span>
                    {r.assinatura_aceita && (
                      <span className="rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-900">
                        {r.assinatura_aceita}
                      </span>
                    )}
                    {r.exige_modelo_procuracao_proprio && (
                      <span className="rounded-md border border-pink-200 bg-pink-50 px-2 py-0.5 font-semibold text-pink-900">
                        Procuração modelo próprio
                      </span>
                    )}
                    {r.exige_modelo_memorial_proprio && (
                      <span className="rounded-md border border-violet-200 bg-violet-50 px-2 py-0.5 font-semibold text-violet-900">
                        Memorial modelo próprio
                      </span>
                    )}
                    {r.exige_dwg_dxf && (
                      <span className="rounded-md border border-indigo-200 bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-900">
                        Exige DWG/DXF
                      </span>
                    )}
                    {r.exige_dsv_ca && (
                      <span className="rounded-md border border-rose-200 bg-rose-50 px-2 py-0.5 font-semibold text-rose-900">
                        Exige DSV CA
                      </span>
                    )}
                    {r.atencao_inversao_fluxo && (
                      <span className="inline-flex items-center gap-1 rounded-md border border-amber-300 bg-amber-100/80 px-2 py-0.5 font-bold text-amber-950">
                        <AlertTriangle className="h-3 w-3 text-amber-700" />
                        Inversão de Fluxo
                      </span>
                    )}
                  </div>

                  {r.obs_padrao_entrada && (
                    <p className="text-xs text-[#334155]">
                      <strong className="text-[#11182B]">Padrão de Entrada:</strong> {r.obs_padrao_entrada}
                    </p>
                  )}

                  {r.pegadinhas_reprovacao && r.pegadinhas_reprovacao.length > 0 && (
                    <div className="rounded-lg border border-amber-200 bg-white p-3">
                      <p className="text-[10px] font-bold uppercase tracking-wider text-amber-800">
                        Pegadinhas frequentes de reprovação
                      </p>
                      <ul className="mt-1 space-y-1 text-xs text-[#334155] list-disc pl-4">
                        {r.pegadinhas_reprovacao.map((p, idx) => (
                          <li key={idx}>{p}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {r.notas_personalizadas && (
                    <p className="rounded-lg border border-violet-200 bg-violet-50/70 px-3 py-2 text-xs text-violet-950">
                      <strong>Nota do seu escritório:</strong> {r.notas_personalizadas}
                    </p>
                  )}
                </div>
              )}

              {/* Lista de Documentos & Modelos */}
              <div className="space-y-2.5">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64748B]">
                  Normas, Memorial, Procuração &amp; Formulários ({conc.documentos.length})
                </h3>
                <div className="space-y-2.5">
                  {conc.documentos.map((doc) => {
                    const catMeta = NORMA_CATEGORIA_MAP[doc.categoria];
                    const stMeta = NORMA_STATUS_META[doc.status_verificacao];
                    return (
                      <div
                        key={doc.id}
                        className="rounded-xl border border-[#E2E8F0] bg-white p-3.5 space-y-2"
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
                            <span className="rounded bg-[#F1F5F9] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[#11182B]">
                              {doc.formato}
                            </span>
                            {doc.codigo_norma && (
                              <span className="font-mono text-[11px] font-bold text-[#11182B]">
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

                        <p className="text-xs font-bold text-[#0F172A]">{doc.titulo}</p>
                        {doc.resumo_exigencias && (
                          <p className="text-[11px] leading-relaxed text-[#475569]">
                            {doc.resumo_exigencias}
                          </p>
                        )}

                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          {doc.has_uploaded_file && (
                            <Button asChild variant="navy" size="sm" className="h-7 text-[11px]">
                              <a href={getNormaArquivoUrl(doc.id, true)} download>
                                <Download className="h-3 w-3 text-[#F5A114]" />
                                Baixar PDF
                              </a>
                            </Button>
                          )}
                          {doc.url_oficial && (
                            <Button asChild variant="outline" size="sm" className="h-7 text-[11px]">
                              <a href={doc.url_oficial} target="_blank" rel="noopener noreferrer">
                                <ExternalLink className="h-3 w-3" />
                                Abrir Fonte Oficial
                              </a>
                            </Button>
                          )}
                          {!doc.has_uploaded_file && !doc.url_oficial && doc.observacao_verificacao && (
                            <span className="text-[11px] text-amber-800">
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
                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-2">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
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
                          className="inline-flex items-center gap-1 rounded-md border border-[#E2E8F0] bg-white px-2 py-1 text-[11px] font-semibold text-[#11182B] hover:border-[#F5A114]"
                        >
                          {nd.codigo_norma || nd.titulo}
                          <ExternalLink className="h-2.5 w-2.5 text-[#64748B]" />
                        </a>
                      ) : (
                        <span
                          key={nd.id}
                          className="inline-flex items-center rounded-md border border-[#E2E8F0] bg-white px-2 py-1 text-[11px] font-semibold text-[#475569]"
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
        <div className="flex items-center justify-between gap-2 border-t border-[#E2E8F0] bg-[#F8FAFC] px-5 py-3">
          <Button asChild variant="outline" size="sm" className="text-xs">
            <Link href="/biblioteca?tab=normas">
              <BookOpen className="h-3.5 w-3.5 text-[#D97706]" />
              Abrir na Biblioteca Completa
            </Link>
          </Button>
          <Button type="button" variant="navy" size="sm" className="text-xs" onClick={onClose}>
            Fechar
          </Button>
        </div>
      </aside>
    </div>
  );
}
