"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  BookOpen,
  Check,
  ChevronDown,
  ClipboardCheck,
  Copy,
  ExternalLink,
  Loader2,
  Mail,
  Printer,
  ShieldCheck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { StatusAlert } from "@/components/ui/status-alert";
import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { getUtilityRequirementsCatalog, getUtilityRequirementsGuide } from "@/lib/api";
import type {
  CategoriaExigencia,
  ExigenciasCatalogResponse,
  FaseExigenciaId,
  GuiaExigenciasConcessionaria,
  ItemExigenciaConcessionaria,
  NivelExigencia,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { PlacaAdvertenciaPreview } from "./PlacaAdvertenciaPreview";

type TabId = FaseExigenciaId | "todas";

interface PhaseMeta {
  id: FaseExigenciaId;
  label: string;
  shortLabel: string;
  description: string;
}

const PHASES: PhaseMeta[] = [
  {
    id: "antes_comprar_instalar",
    label: "Antes de comprar / instalar",
    shortLabel: "Antes de comprar",
    description:
      "Conferências preliminares de equipamentos, certificações, documentos e adequação do padrão antes da obra.",
  },
  {
    id: "instalacao",
    label: "Na instalação",
    shortLabel: "Na instalação",
    description:
      "Cuidados técnicos, proteções, sinalização e montagem exigidos pela norma oficial durante a execução.",
  },
  {
    id: "vistoria",
    label: "Para vistoria",
    shortLabel: "Para vistoria",
    description:
      "Critérios de ensaio, verificação final, prazos e rito de solicitação de vistoria junto à distribuidora.",
  },
];

const LEVEL_META: Record<
  NivelExigencia,
  { label: string; variant: "navy" | "amber" | "outline" }
> = {
  obrigatorio: { label: "Obrigatório", variant: "navy" },
  condicional: { label: "Condicional", variant: "amber" },
  recomendado: { label: "Recomendado", variant: "outline" },
};

const CATEGORY_LABELS: Record<CategoriaExigencia, string> = {
  equipamento: "Equipamento",
  documentacao: "Documentação",
  padrao_entrada: "Padrão de entrada",
  sinalizacao: "Sinalização",
  protecao: "Proteção",
  vistoria: "Vistoria",
  seguranca: "Segurança",
};

function buildPlainTextGuide(guide: GuiaExigenciasConcessionaria): string {
  const lines: string[] = [
    `O que a concessionária exige — ${guide.distribuidora_nome} (${guide.distribuidora_codigo})`,
    `Status: ${guide.status === "validado_norma_oficial" ? "Validado em norma oficial" : "Levantamento pendente"}`,
    `Escopo: ${guide.escopo_validado}`,
  ];
  if (guide.data_validacao) {
    lines.push(`Data da validação: ${guide.data_validacao}`);
  }
  lines.push(`Observação: ${guide.aviso_honesto}`, "");

  if (guide.normas_base.length > 0) {
    lines.push("Normas base:");
    for (const n of guide.normas_base) {
      lines.push(`- ${n.norma} (${n.versao}) — ${n.item} · ${n.pagina}`);
    }
    lines.push("");
  }

  for (const phase of PHASES) {
    const phaseItems = guide.itens.filter((item) => item.fase === phase.id);
    if (phaseItems.length === 0) continue;
    lines.push(`== ${phase.label} ==`);
    for (const item of phaseItems) {
      const level = LEVEL_META[item.obrigatoriedade].label;
      lines.push(`• [${level}] ${item.titulo}`);
      lines.push(`  ${item.resumo}`);
      lines.push(`  Quando se aplica: ${item.quando_aplica}`);
      for (const f of item.fontes) {
        lines.push(`  Fonte: ${f.norma} (${f.versao}), ${f.item}, ${f.pagina}`);
      }
      lines.push("");
    }
    if (phase.id === "instalacao" && guide.placa_advertencia) {
      const p = guide.placa_advertencia;
      lines.push(`• [Sinalização] ${p.titulo}`);
      lines.push(`  Texto: ${p.texto_linhas.join(" / ")}`);
      lines.push(`  Dimensões: ${p.dimensoes}`);
      lines.push(`  Material: ${p.material}`);
      lines.push(`  Quantidade mínima: ${p.quantidade_minima}`);
      lines.push(`  Fixação: ${p.fixacao}`);
      if (p.proibicoes.length > 0) {
        lines.push(`  Proibições: ${p.proibicoes.join("; ")}`);
      }
      if (p.observacao_divergencia) {
        lines.push(`  Divergência interna da norma: ${p.observacao_divergencia}`);
      }
      for (const f of p.fontes) {
        lines.push(`  Fonte: ${f.norma} (${f.versao}), ${f.item}, ${f.pagina}`);
      }
      lines.push("");
    }
  }

  if (guide.pontos_nao_previstos_na_norma.length > 0) {
    lines.push("== Pontos verificados sem previsão na norma oficial ==");
    for (const ponto of guide.pontos_nao_previstos_na_norma) {
      lines.push(`- ${ponto.topico}: ${ponto.constatacao}`);
    }
  }

  return lines.join("\n").trim();
}

function RequirementCard({ item }: { item: ItemExigenciaConcessionaria }) {
  const level = LEVEL_META[item.obrigatoriedade];

  return (
    <article className="min-w-0 rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-4 print:break-inside-avoid">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 space-y-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge variant={level.variant}>{level.label}</Badge>
            <Badge variant="outline" className="text-[var(--ink-muted)]">
              {CATEGORY_LABELS[item.categoria]}
            </Badge>
          </div>
          <h3 className="break-words text-sm font-bold leading-snug text-[var(--ink)] sm:text-base">
            {item.titulo}
          </h3>
        </div>
      </div>

      <p className="mt-2.5 break-words text-sm leading-relaxed text-[var(--ink)]">
        {item.resumo}
      </p>

      <p className="mt-2 break-words text-xs leading-relaxed text-[var(--ink-muted)] sm:text-sm">
        <strong className="font-semibold text-[var(--ink)]">Quando se aplica: </strong>
        {item.quando_aplica}
      </p>

      <details className="group mt-2 text-xs">
        <summary className="app-focus flex min-h-11 cursor-pointer list-none items-center gap-1.5 rounded px-1 py-2.5 font-semibold text-[var(--link)] [&::-webkit-details-marker]:hidden">
          <ChevronDown
            className="h-3.5 w-3.5 shrink-0 -rotate-90 text-[var(--ink-muted)] transition-transform group-open:rotate-0 motion-reduce:transition-none"
            aria-hidden="true"
          />
          <span>
            {item.fontes.length === 1
              ? "Ver fonte oficial (1)"
              : `Ver fontes oficiais (${item.fontes.length})`}
          </span>
        </summary>
        <ul className="mt-1 space-y-2 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
          {item.fontes.map((fonte, idx) => (
            <li
              key={`${fonte.norma}-${fonte.item}-${idx}`}
              className="break-words text-[var(--ink-muted)]"
            >
              <span className="font-semibold text-[var(--ink)]">{fonte.norma}</span> ·{" "}
              {fonte.versao} · {fonte.item} · {fonte.pagina}
              {fonte.url_oficial && (
                <>
                  {" "}
                  <a
                    href={fonte.url_oficial}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="app-focus inline-flex items-center gap-1 rounded font-semibold text-[var(--link)] underline underline-offset-2"
                  >
                    Abrir norma oficial
                    <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                    <span className="sr-only"> (abre em nova aba)</span>
                  </a>
                </>
              )}
            </li>
          ))}
        </ul>
      </details>
    </article>
  );
}

interface UtilityRequirementsGuideProps {
  initialUtility?: string;
}

export function UtilityRequirementsGuide({
  initialUtility = "",
}: UtilityRequirementsGuideProps) {
  const [catalog, setCatalog] = useState<ExigenciasCatalogResponse | null>(null);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogError, setCatalogError] = useState<string | null>(null);

  const [selectedUtility, setSelectedUtility] = useState(initialUtility.trim());
  const [guideState, setGuideState] = useState<{
    key: string;
    data: GuiaExigenciasConcessionaria | null;
    error: string | null;
  } | null>(null);

  const [activeTab, setActiveTab] = useState<TabId>("antes_comprar_instalar");
  const [copyStatus, setCopyStatus] = useState<string>("");
  const [copied, setCopied] = useState(false);

  const requestSeqRef = useRef(0);
  const tabRefs = useRef<Partial<Record<TabId, HTMLButtonElement | null>>>({});

  const trimmedUtility = selectedUtility.trim();
  const matchesSelected = guideState?.key === trimmedUtility;
  const guide = matchesSelected ? guideState.data : null;
  const guideError = matchesSelected ? guideState.error : null;
  const loadingGuide = Boolean(trimmedUtility && !matchesSelected);

  useEffect(() => {
    let mounted = true;
    getUtilityRequirementsCatalog()
      .then((res) => {
        if (!mounted) return;
        setCatalog(res);
        setCatalogError(null);
        setSelectedUtility((current) => {
          if (current.trim().length > 0) return current;
          return res.itens[0]?.utility_key ?? "";
        });
      })
      .catch((err) => {
        if (!mounted) return;
        setCatalogError(
          err instanceof Error
            ? err.message
            : "Não foi possível carregar o catálogo de guias validados.",
        );
      })
      .finally(() => {
        if (mounted) setCatalogLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    const trimmed = selectedUtility.trim();
    if (!trimmed) return;
    let active = true;
    const seq = ++requestSeqRef.current;

    getUtilityRequirementsGuide(trimmed)
      .then((data) => {
        if (!active || requestSeqRef.current !== seq) return;
        setGuideState({ key: trimmed, data, error: null });
        setActiveTab("antes_comprar_instalar");
        setCopied(false);
        setCopyStatus("");
      })
      .catch((err) => {
        if (!active || requestSeqRef.current !== seq) return;
        setGuideState({
          key: trimmed,
          data: null,
          error:
            err instanceof Error
              ? err.message
              : "Não foi possível carregar as exigências desta distribuidora.",
        });
      });

    return () => {
      active = false;
    };
  }, [selectedUtility]);

  const itemsByPhase = useMemo(() => {
    const map: Record<FaseExigenciaId, ItemExigenciaConcessionaria[]> = {
      antes_comprar_instalar: [],
      instalacao: [],
      vistoria: [],
    };
    if (!guide) return map;
    for (const item of guide.itens) {
      map[item.fase].push(item);
    }
    return map;
  }, [guide]);

  const tabs: Array<{ id: TabId; label: string; count: number }> = useMemo(
    () => [
      {
        id: "antes_comprar_instalar",
        label: "Antes de comprar / instalar",
        count: itemsByPhase.antes_comprar_instalar.length,
      },
      {
        id: "instalacao",
        label: "Na instalação",
        count: itemsByPhase.instalacao.length + (guide?.placa_advertencia ? 1 : 0),
      },
      {
        id: "vistoria",
        label: "Para vistoria",
        count: itemsByPhase.vistoria.length,
      },
      {
        id: "todas",
        label: "Todas as fases",
        count: (guide?.itens.length ?? 0) + (guide?.placa_advertencia ? 1 : 0),
      },
    ],
    [guide, itemsByPhase],
  );

  const handleTabSelect = (id: TabId) => {
    setActiveTab(id);
    const btn = tabRefs.current[id];
    btn?.scrollIntoView({ block: "nearest", inline: "nearest" });
  };

  const handleTabKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, index: number) => {
    let nextIndex = index;
    if (event.key === "ArrowRight") {
      nextIndex = (index + 1) % tabs.length;
    } else if (event.key === "ArrowLeft") {
      nextIndex = (index - 1 + tabs.length) % tabs.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = tabs.length - 1;
    } else {
      return;
    }
    event.preventDefault();
    const targetTab = tabs[nextIndex];
    if (!targetTab) return;
    handleTabSelect(targetTab.id);
    tabRefs.current[targetTab.id]?.focus();
  };

  const handleCopyGuide = async () => {
    if (!guide) return;
    const text = buildPlainTextGuide(guide);
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setCopyStatus(`Resumo das exigências de ${guide.distribuidora_nome} copiado.`);
      window.setTimeout(() => setCopied(false), 3000);
    } catch {
      setCopied(false);
      setCopyStatus(
        "Não foi possível acessar a área de transferência automaticamente. Use Imprimir / PDF.",
      );
    }
  };

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="min-w-0 space-y-4">
      {/* Seletor de distribuidora */}
      <section
        aria-label="Selecionar distribuidora"
        className="rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-3.5 sm:p-4 print:hidden"
      >
        <div className="grid gap-3 lg:grid-cols-[minmax(0,320px)_1fr] lg:items-end">
          <div className="min-w-0 space-y-1.5">
            <label
              htmlFor="requirements-utility-search"
              className="block text-xs font-semibold text-[var(--ink)]"
            >
              Distribuidora
            </label>
            <UtilitySearchCombobox
              id="requirements-utility-search"
              value={selectedUtility}
              onChange={(nextKey) => setSelectedUtility(nextKey)}
              placeholder="Buscar distribuidora..."
            />
          </div>

          <div className="min-w-0 space-y-2">
            <p className="text-xs font-semibold text-[var(--ink-muted)]">
              Guias validados em norma oficial
            </p>
            {catalogLoading ? (
              <div className="flex min-h-11 items-center gap-2 text-xs text-[var(--ink-muted)]">
                <Loader2
                  className="h-4 w-4 animate-spin text-[var(--amber-600)] motion-reduce:animate-none"
                  aria-hidden="true"
                />
                Carregando distribuidoras validadas...
              </div>
            ) : catalogError ? (
              <StatusAlert severity="blocking" title={catalogError} />
            ) : catalog && catalog.itens.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {catalog.itens.map((item) => {
                  const isCurrent =
                    guide?.distribuidora_chave === item.utility_key ||
                    selectedUtility === item.utility_key;
                  return (
                    <button
                      key={item.utility_key}
                      type="button"
                      onClick={() => setSelectedUtility(item.utility_key)}
                      aria-pressed={isCurrent}
                      className={cn(
                        "app-focus inline-flex min-h-11 cursor-pointer items-center gap-1.5 rounded-[var(--radius-control)] border px-3 py-2 text-xs font-semibold transition-colors",
                        isCurrent
                          ? "border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                          : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)] hover:border-[var(--line)] hover:bg-[var(--surface)]",
                      )}
                    >
                      <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>{item.display_name}</span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <p className="text-xs text-[var(--ink-muted)]">
                Nenhuma distribuidora validada disponível no momento.
              </p>
            )}
          </div>
        </div>
      </section>

      {/* Carregando ou erro */}
      {loadingGuide && (
        <div
          role="status"
          aria-live="polite"
          className="flex min-h-40 flex-col items-center justify-center gap-2 rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-8 text-sm text-[var(--ink-muted)]"
        >
          <Loader2
            className="h-5 w-5 animate-spin text-[var(--amber-600)] motion-reduce:animate-none"
            aria-hidden="true"
          />
          <span>Consultando módulo normativo exclusivo da distribuidora...</span>
        </div>
      )}

      {!loadingGuide && guideError && (
        <StatusAlert severity="blocking" title={guideError} />
      )}

      {/* Estado pendente honesto */}
      {!loadingGuide && guide && guide.status === "pendente_levantamento" && (
        <section
          aria-labelledby="guide-pending-heading"
          className="space-y-4 rounded-[var(--radius-sheet)] border border-[var(--amber-border)] bg-[var(--surface)] p-5 sm:p-6"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0 space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="amber">Levantamento pendente</Badge>
                <span className="font-mono text-xs text-[var(--ink-muted)]">
                  {guide.distribuidora_codigo}
                </span>
              </div>
              <h2
                id="guide-pending-heading"
                className="break-words text-lg font-bold text-[var(--ink)] sm:text-xl"
              >
                {guide.distribuidora_nome}
              </h2>
            </div>
            <AlertCircle
              className="h-5 w-5 shrink-0 text-[var(--amber-700)]"
              aria-hidden="true"
            />
          </div>

          <p className="break-words text-sm leading-relaxed text-[var(--ink)]">
            {guide.aviso_honesto}
          </p>

          <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5 text-xs text-[var(--ink-muted)] sm:text-sm">
            <p className="font-semibold text-[var(--ink)]">Status do envio por e-mail</p>
            <p className="mt-1">{guide.envio_email.motivo}</p>
          </div>

          <div className="flex flex-wrap gap-2 print:hidden">
            <Button asChild variant="outline" className="min-h-11">
              <Link href="/biblioteca">
                <BookOpen className="h-4 w-4 shrink-0" aria-hidden="true" />
                Consultar Biblioteca de Normas
              </Link>
            </Button>
          </div>
        </section>
      )}

      {/* Guia validado */}
      {!loadingGuide && guide && guide.status === "validado_norma_oficial" && (
        <div className="min-w-0 space-y-4">
          {/* Resumo da distribuidora + barra de ações */}
          <section
            aria-labelledby="guide-utility-heading"
            className="space-y-3 rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-4"
          >
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div className="min-w-0 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <h2
                    id="guide-utility-heading"
                    className="break-words text-lg font-extrabold text-[var(--ink)] sm:text-xl"
                  >
                    {guide.distribuidora_nome}
                  </h2>
                  <Badge variant="emerald">Validado em norma oficial</Badge>
                  <Badge variant="outline" className="font-mono">
                    {guide.distribuidora_codigo}
                  </Badge>
                </div>

                <p className="break-words text-xs font-medium text-[var(--ink-muted)] sm:text-sm">
                  {guide.escopo_validado}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 lg:shrink-0 print:hidden">
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleCopyGuide}
                  className="min-h-11"
                >
                  {copied ? (
                    <Check className="h-4 w-4 shrink-0 text-[var(--success-text)]" aria-hidden="true" />
                  ) : (
                    <Copy className="h-4 w-4 shrink-0" aria-hidden="true" />
                  )}
                  <span>{copied ? "Resumo copiado" : "Copiar guia"}</span>
                </Button>
                <Button
                  type="button"
                  variant="navy"
                  onClick={handlePrint}
                  className="min-h-11"
                >
                  <Printer className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>Imprimir / PDF</span>
                </Button>
              </div>
            </div>

            <div role="status" aria-live="polite" className="sr-only">
              {copyStatus}
            </div>
            {copyStatus && (
              <p className="text-xs font-medium text-[var(--ink-muted)] print:hidden">
                {copyStatus}
              </p>
            )}

            {/* Detalhes normativos, validação e e-mail (recolhidos por padrão) */}
            <details
              data-testid="guide-norms-details"
              className="group border-t border-[var(--border)] pt-1.5"
            >
              <summary className="app-focus flex min-h-11 cursor-pointer list-none items-center gap-2 rounded px-1 py-2 text-xs font-semibold text-[var(--ink-muted)] hover:text-[var(--ink)] sm:text-sm [&::-webkit-details-marker]:hidden">
                <ChevronDown
                  className="h-4 w-4 shrink-0 -rotate-90 text-[var(--ink-muted)] transition-transform group-open:rotate-0 motion-reduce:transition-none"
                  aria-hidden="true"
                />
                <span className="min-w-0 break-words leading-snug">
                  Ver detalhes: normas oficiais ({guide.normas_base.length}), validação e envio por
                  e-mail · {guide.envio_email.disponivel ? "E-mail disponível" : "E-mail pendente"}
                </span>
              </summary>

              <div className="mt-2 space-y-3 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3 text-xs">
                <div className="space-y-1">
                  {guide.data_validacao && (
                    <p className="font-mono text-[11px] text-[var(--ink-muted)]">
                      Verificado em {guide.data_validacao}
                    </p>
                  )}
                  <p className="break-words leading-relaxed text-[var(--ink-muted)]">
                    {guide.aviso_honesto}
                  </p>
                </div>

                {guide.normas_base.length > 0 && (
                  <div className="space-y-2 border-t border-[var(--border)] pt-2.5">
                    <p className="font-semibold text-[var(--ink)]">
                      Normas oficiais de referência deste módulo
                    </p>
                    <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                      {guide.normas_base.map((norma, idx) => (
                        <li
                          key={`${norma.norma}-${idx}`}
                          className="min-w-0 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface)] p-2.5 text-xs"
                        >
                          <p className="break-words font-semibold text-[var(--ink)]">
                            {norma.norma}
                          </p>
                          <p className="mt-0.5 break-words text-[var(--ink-muted)]">
                            {norma.versao} · {norma.pagina}
                          </p>
                          {norma.url_oficial && (
                            <a
                              href={norma.url_oficial}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="app-focus mt-1 inline-flex min-h-8 items-center gap-1 rounded font-semibold text-[var(--link)] underline underline-offset-2"
                            >
                              Acessar fonte oficial
                              <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                              <span className="sr-only"> (abre em nova aba)</span>
                            </a>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="flex flex-col gap-2 border-t border-[var(--border)] pt-2.5 sm:flex-row sm:items-start sm:gap-3 print:hidden">
                  <div className="flex shrink-0 items-center gap-1.5">
                    <Mail className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                    <Badge variant="outline">
                      {guide.envio_email.disponivel ? "E-mail disponível" : "E-mail pendente"}
                    </Badge>
                  </div>
                  <p className="min-w-0 break-words leading-relaxed text-[var(--ink-muted)]">
                    {guide.envio_email.motivo}
                  </p>
                </div>
              </div>
            </details>
          </section>

          {/* Abas acessíveis (rolagem horizontal única em telas estreitas) */}
          <div className="print:hidden">
            <div
              role="tablist"
              aria-label="Fases das exigências da concessionária"
              className="flex flex-nowrap gap-1 overflow-x-auto border-b border-[var(--border)] pb-0.5"
            >
              {tabs.map((tab, index) => {
                const selected = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    ref={(el) => {
                      tabRefs.current[tab.id] = el;
                    }}
                    id={`tab-${tab.id}`}
                    type="button"
                    role="tab"
                    aria-selected={selected}
                    tabIndex={selected ? 0 : -1}
                    onClick={() => handleTabSelect(tab.id)}
                    onKeyDown={(e) => handleTabKeyDown(e, index)}
                    className={cn(
                      "app-focus relative flex min-h-11 flex-none cursor-pointer items-center gap-2 whitespace-nowrap px-3.5 py-2.5 text-xs font-semibold transition-colors sm:text-sm",
                      selected
                        ? "text-[var(--ink)] after:absolute after:inset-x-0 after:bottom-0 after:h-[3px] after:rounded-t after:bg-[var(--ink)]"
                        : "text-[var(--ink-muted)] hover:text-[var(--ink)]",
                    )}
                  >
                    <ClipboardCheck
                      className={cn(
                        "h-3.5 w-3.5 shrink-0",
                        selected ? "text-[var(--amber-700)]" : "text-[var(--ink-subtle)]",
                      )}
                      aria-hidden="true"
                    />
                    <span>{tab.label}</span>
                    <span
                      className={cn(
                        "inline-flex min-w-5 items-center justify-center rounded-full px-1.5 py-0.5 font-mono text-[11px] font-bold",
                        selected
                          ? "bg-[var(--active-bg)] text-[var(--active-fg)]"
                          : "bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
                      )}
                    >
                      {tab.count}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Painéis das fases (impressão sempre exibe todas) */}
          {PHASES.map((phase) => {
            const visible = activeTab === "todas" || activeTab === phase.id;
            const phaseItems = itemsByPhase[phase.id];
            const showPlate = phase.id === "instalacao" && Boolean(guide.placa_advertencia);

            return (
              <div
                key={phase.id}
                role="tabpanel"
                aria-labelledby={`tab-${phase.id}`}
                tabIndex={visible ? 0 : -1}
                className={visible ? "app-focus rounded-[var(--radius-sheet)] block" : "hidden print:block"}
              >
                <div className="space-y-4">
                  <div className="border-b border-[var(--border)] pb-2">
                    <h2 className="text-base font-bold text-[var(--ink)] sm:text-lg">
                      {phase.label}
                    </h2>
                    <p className="mt-0.5 text-xs text-[var(--ink-muted)] sm:text-sm">
                      {phase.description}
                    </p>
                  </div>

                  {showPlate && guide.placa_advertencia && (
                    <PlacaAdvertenciaPreview placa={guide.placa_advertencia} />
                  )}

                  {phaseItems.length > 0 ? (
                    <div className="grid gap-3.5 md:grid-cols-2">
                      {phaseItems.map((item) => (
                        <RequirementCard key={item.id} item={item} />
                      ))}
                    </div>
                  ) : (
                    !showPlate && (
                      <p className="rounded-[var(--radius-control)] border border-dashed border-[var(--line)] bg-[var(--surface)] p-4 text-sm text-[var(--ink-muted)]">
                        Nenhum item registrado com fonte oficial nesta fase.
                      </p>
                    )
                  )}
                </div>
              </div>
            );
          })}

          {/* Pontos verificados sem previsão na norma oficial */}
          {guide.pontos_nao_previstos_na_norma.length > 0 && (
            <details
              data-testid="guide-omitted-details"
              className="group rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-4 print:break-inside-avoid"
            >
              <summary className="app-focus flex min-h-11 cursor-pointer list-none items-center gap-2 rounded px-1 py-2 text-sm font-bold text-[var(--ink)] sm:text-base [&::-webkit-details-marker]:hidden">
                <ChevronDown
                  className="h-4 w-4 shrink-0 -rotate-90 text-[var(--ink-muted)] transition-transform group-open:rotate-0 motion-reduce:transition-none"
                  aria-hidden="true"
                />
                <span className="min-w-0 break-words leading-snug">
                  Pontos verificados sem previsão na norma oficial (
                  {guide.pontos_nao_previstos_na_norma.length})
                </span>
              </summary>
              <p className="mt-1 text-xs text-[var(--ink-muted)] sm:text-sm">
                Os tópicos abaixo foram conferidos nas normas vigentes e intencionalmente não
                foram incluídos como exigência por ausência de base oficial.
              </p>
              <ul className="mt-3 space-y-2.5">
                {guide.pontos_nao_previstos_na_norma.map((ponto, idx) => (
                  <li
                    key={`${ponto.topico}-${idx}`}
                    className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3 text-xs sm:text-sm"
                  >
                    <p className="font-semibold text-[var(--ink)]">{ponto.topico}</p>
                    <p className="mt-1 break-words text-[var(--ink-muted)]">{ponto.constatacao}</p>
                    <p className="mt-1.5 font-mono text-[11px] text-[var(--ink-subtle)]">
                      Normas verificadas: {ponto.normas_verificadas.join(" · ")}
                    </p>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}
    </div>
  );
}
