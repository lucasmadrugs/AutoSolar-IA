"use client";

import React, { useMemo, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  Building2,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Eye,
  FileCheck2,
  FileWarning,
  Globe,
  Landmark,
  Lock,
  Pencil,
  Plus,
  Search,
  ShieldCheck,
  Upload,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NormaDownloadButton } from "./NormaDownloadButton";
import { formatFileSize } from "@/lib/formatters";
import type {
  ConcessionariaNormasSummary,
  NormaCategoria,
  NormaDocumento,
  NormasConcessionariasListResponse,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { NormaFormModal, type NormaModalInitialState } from "./NormaFormModal";
import { NormaPreviewModal } from "./NormaPreviewModal";
import { RegrasChecklistModal } from "./RegrasChecklistModal";
import {
  formatShortDateBR,
  NORMA_CATEGORIA_MAP,
  NORMA_CATEGORIAS,
  NORMA_STATUS_META,
} from "./normasConstants";

interface NormasConcessionariasTabProps {
  data: NormasConcessionariasListResponse | null;
  onRefresh: () => Promise<void>;
}

const GROUP_MATCHERS: Record<string, (groupName: string) => boolean> = {
  CPFL: (g) => g.toLowerCase().includes("cpfl"),
  Energisa: (g) => g.toLowerCase().includes("energisa"),
  Neoenergia: (g) => g.toLowerCase().includes("neoenergia"),
  Equatorial: (g) => g.toLowerCase().includes("equatorial"),
  Enel: (g) => g.toLowerCase().includes("enel"),
  Cemig: (g) => g.toLowerCase().includes("cemig"),
  Copel: (g) => g.toLowerCase().includes("copel"),
  Celesc: (g) => g.toLowerCase().includes("celesc"),
  Light: (g) => g.toLowerCase().includes("light"),
  EDP: (g) => g.toLowerCase().includes("edp"),
  "Outras / Regionais": (g) => {
    const low = g.toLowerCase();
    return (
      low.includes("regionais") ||
      low.includes("cooperativas") ||
      low.includes("independentes")
    );
  },
};

function normalizeText(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

export function NormasConcessionariasTab({ data, onRefresh }: NormasConcessionariasTabProps) {
  const [search, setSearch] = useState("");
  const [selectedGroup, setSelectedGroup] = useState<string>("ALL");
  const [selectedCategory, setSelectedCategory] = useState<"ALL" | NormaCategoria>("ALL");
  const [onlyPending, setOnlyPending] = useState(false);
  const [onlyInVault, setOnlyInVault] = useState(false);
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({});
  const [expandAllOverride, setExpandAllOverride] = useState<boolean | null>(null);
  const [showAllUtilities, setShowAllUtilities] = useState(false);
  const [nationalExpanded, setNationalExpanded] = useState(true);

  // Modais & feedback
  const [normaModal, setNormaModal] = useState<NormaModalInitialState | null>(null);
  const [regrasModalConc, setRegrasModalConc] = useState<ConcessionariaNormasSummary | null>(null);
  const [previewDoc, setPreviewDoc] = useState<NormaDocumento | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const concessionarias = useMemo(() => data?.concessionarias ?? [], [data]);
  const baseNacional = useMemo(() => data?.base_nacional ?? [], [data]);
  const groupChips = useMemo(
    () =>
      data?.grupos ?? [
        "CPFL",
        "Energisa",
        "Neoenergia",
        "Equatorial",
        "Enel",
        "Cemig",
        "Copel",
        "Celesc",
        "Light",
        "EDP",
        "Outras / Regionais",
      ],
    [data],
  );

  // Contadores nos chips de grupo
  const groupCounts = useMemo(() => {
    const map = new Map<string, number>();
    for (const chip of groupChips) {
      const matcher = GROUP_MATCHERS[chip];
      const count = matcher
        ? concessionarias.filter((c) => matcher(c.grupo_economico)).length
        : concessionarias.filter((c) => c.grupo_economico === chip).length;
      map.set(chip, count);
    }
    return map;
  }, [concessionarias, groupChips]);

  // Filtro instantâneo client-side (busca + grupo + categoria + pendentes + no cofre)
  const filteredConcessionarias = useMemo(() => {
    const term = normalizeText(search);
    const matcher = selectedGroup !== "ALL" ? GROUP_MATCHERS[selectedGroup] : null;

    return concessionarias
      .map((conc) => {
        if (selectedGroup !== "ALL") {
          const ok = matcher ? matcher(conc.grupo_economico) : conc.grupo_economico === selectedGroup;
          if (!ok) return null;
        }

        if (onlyPending && conc.pendentes_count === 0) return null;
        if (onlyInVault && (conc.arquivos_locais_count ?? 0) === 0) return null;

        const r = conc.regras_projeto;
        const concMetaHay = normalizeText(
          `${conc.sigla} ${conc.utility_key} ${conc.nome_oficial} ${conc.grupo_economico} ${conc.ufs.join(" ")} ${conc.canal_tecnico} ${r.assinatura_aceita} ${r.regras_inversao_fluxo} ${r.obs_padrao_entrada} ${r.notas_personalizadas} ${r.pegadinhas_reprovacao.join(" ")}`,
        );
        const metaMatches = !term || concMetaHay.includes(term);

        const matchingDocs = conc.documentos.filter((doc) => {
          if (selectedCategory !== "ALL" && doc.categoria !== selectedCategory) return false;
          if (
            onlyPending &&
            doc.status_verificacao !== "pendente_upload_manual" &&
            doc.status_verificacao !== "revisao_antiga"
          ) {
            return false;
          }
          if (onlyInVault && !doc.has_uploaded_file) return false;
          if (term && !metaMatches) {
            const docHay = normalizeText(
              `${doc.titulo} ${doc.codigo_norma} ${doc.revisao} ${doc.categoria_label} ${doc.resumo_exigencias} ${doc.notas_praticas} ${doc.observacao_verificacao} ${doc.formato}`,
            );
            if (!docHay.includes(term)) return false;
          }
          return true;
        });

        if ((term || selectedCategory !== "ALL" || onlyPending || onlyInVault) && matchingDocs.length === 0) {
          return null;
        }

        return {
          ...conc,
          documentos: matchingDocs,
        };
      })
      .filter((item): item is ConcessionariaNormasSummary => item !== null);
  }, [concessionarias, search, selectedGroup, selectedCategory, onlyPending, onlyInVault]);

  const filteredNational = useMemo(() => {
    const term = normalizeText(search);
    return baseNacional.filter((doc) => {
      if (selectedCategory !== "ALL" && doc.categoria !== selectedCategory) return false;
      if (
        onlyPending &&
        doc.status_verificacao !== "pendente_upload_manual" &&
        doc.status_verificacao !== "revisao_antiga"
      ) {
        return false;
      }
      if (onlyInVault && !doc.has_uploaded_file) return false;
      if (term) {
        const hay = normalizeText(
          `${doc.titulo} ${doc.codigo_norma} ${doc.revisao} ${doc.resumo_exigencias} ${doc.observacao_verificacao}`,
        );
        if (!hay.includes(term)) return false;
      }
      return true;
    });
  }, [baseNacional, search, selectedCategory, onlyPending, onlyInVault]);

  const isAnyFilterActive =
    search.trim().length > 0 ||
    selectedGroup !== "ALL" ||
    selectedCategory !== "ALL" ||
    onlyPending ||
    onlyInVault;

  const visibleConcessionarias =
    showAllUtilities || isAnyFilterActive || expandAllOverride === true
      ? filteredConcessionarias
      : filteredConcessionarias.slice(0, 12);

  const isAccordionOpen = (concId: string, index: number): boolean => {
    if (concId in expandedIds) return expandedIds[concId];
    if (expandAllOverride !== null) return expandAllOverride;
    if (isAnyFilterActive) return index < 5;
    return index < 2;
  };

  const toggleAccordion = (concId: string, currentOpen: boolean) => {
    setExpandedIds((prev) => ({ ...prev, [concId]: !currentOpen }));
  };

  const handleToggleExpandAll = () => {
    const next = expandAllOverride === true ? false : true;
    setExpandAllOverride(next);
    setExpandedIds({});
    if (next) setShowAllUtilities(true);
  };

  const handleRefreshWithToast = async (msg: string) => {
    await onRefresh();
    setFeedback(msg);
  };

  const renderDocumentCard = (doc: NormaDocumento) => {
    const catMeta = NORMA_CATEGORIA_MAP[doc.categoria];
    const stMeta = NORMA_STATUS_META[doc.status_verificacao];
    const isPendingOrOld =
      doc.status_verificacao === "pendente_upload_manual" ||
      doc.status_verificacao === "revisao_antiga";

    return (
      <div
        key={doc.id}
        className={cn(
          "flex flex-col justify-between rounded-xl border bg-[var(--surface)] p-4 transition-colors",
          isPendingOrOld
            ? "border-[var(--amber-border)] hover:border-[var(--amber-500)]"
            : "border-[var(--border)] hover:border-[var(--line)]",
        )}
      >
        <div className="space-y-2.5">
          {/* Topo: Badge Categoria + Formato + Escopo */}
          <div className="flex flex-wrap items-center justify-between gap-1.5">
            <div className="flex flex-wrap items-center gap-1.5">
              <span
                className={cn(
                  "inline-flex items-center rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide",
                  catMeta?.badgeClass || "bg-[var(--surface-subtle)] text-[var(--ink)] border-[var(--border)]",
                )}
              >
                {catMeta?.shortBadge || doc.categoria_label}
              </span>
              <span className="rounded-md bg-[var(--surface-subtle)] px-2 py-0.5 font-mono text-[10px] font-bold text-[var(--ink)]">
                {doc.formato || "PDF"}
              </span>
            </div>

            {doc.escopo === "privado" && (
              <span className="inline-flex items-center gap-1 rounded-md bg-[var(--surface-subtle)] border border-[var(--line)] px-1.5 py-0.5 text-[10px] font-bold text-[var(--navy-800)]">
                <Lock className="h-2.5 w-2.5" aria-hidden="true" />
                Meu Acervo
              </span>
            )}
          </div>

          {/* Código & Revisão */}
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            {doc.codigo_norma && (
              <span className="font-mono font-bold text-[var(--ink)]">{doc.codigo_norma}</span>
            )}
            {doc.codigo_norma && <span className="text-[var(--line)]">·</span>}
            <span className="text-[var(--ink-muted)]">
              {doc.revisao ? doc.revisao : "Revisão não informada"}
            </span>
          </div>

          {/* Título + Resumo prático */}
          <div>
            <h3 className="line-clamp-2 text-sm font-bold leading-snug text-[var(--ink)]">
              {doc.titulo}
            </h3>
            {doc.resumo_exigencias && (
              <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-[var(--ink-muted)]">
                {doc.resumo_exigencias}
              </p>
            )}
          </div>

          {/* Nota de pendência ou nota do integrador */}
          {doc.notas_praticas ? (
            <p className="line-clamp-2 rounded-lg border border-[var(--line)] bg-[var(--surface-subtle)] px-2.5 py-1.5 text-[11px] text-[var(--ink)]">
              <strong>Nota:</strong> {doc.notas_praticas}
            </p>
          ) : isPendingOrOld && doc.observacao_verificacao ? (
            <p className="line-clamp-2 rounded-lg border border-[var(--amber-border)] bg-[var(--amber-bg)]/70 px-2.5 py-1.5 text-[11px] text-[var(--warning-text)]">
              {doc.observacao_verificacao}
            </p>
          ) : null}
        </div>

        {/* Rodapé: Selo de status + Ações */}
        <div className="mt-4 space-y-2.5 border-t border-[var(--border)] pt-3">
          <div className="flex items-center justify-between gap-2">
            <span
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-bold",
                stMeta.pillClass,
              )}
            >
              <span className={cn("h-1.5 w-1.5 rounded-full", stMeta.dotClass)} />
              {stMeta.label}
            </span>
            {doc.has_uploaded_file && (
              <span
                className="inline-flex items-center gap-1 rounded-md border border-[var(--success-border)] bg-[var(--success-bg)] px-1.5 py-0.5 text-[10px] font-mono font-bold text-[var(--success-text)]"
                title={doc.original_filename || "Anexo cadastrado"}
              >
                <FileCheck2 className="h-2.5 w-2.5 shrink-0" aria-hidden="true" />
                Anexo cadastrado{doc.file_size > 0 ? ` · ${formatFileSize(doc.file_size)}` : ""}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <Button
              type="button"
              variant={doc.has_uploaded_file ? "navy" : "outline"}
              size="sm"
              className="h-7 flex-1 px-2 text-[11px]"
              onClick={() => setPreviewDoc(doc)}
            >
              <Eye className={cn("h-3 w-3", doc.has_uploaded_file ? "text-[var(--amber-500)]" : "text-[var(--ink)]")} aria-hidden="true" />
              Visualizar
            </Button>

            {doc.has_uploaded_file ? (
              <NormaDownloadButton doc={doc} variant="outline" className="h-7 flex-1 px-2 text-[11px]">
                Baixar
              </NormaDownloadButton>
            ) : doc.url_oficial ? (
              <Button asChild variant="outline" size="sm" className="h-7 flex-1 px-2 text-[11px]">
                <a href={doc.url_oficial} target="_blank" rel="noopener noreferrer">
                  <ExternalLink className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                  Abrir Fonte
                </a>
              </Button>
            ) : null}

            {doc.has_uploaded_file && doc.url_oficial && (
              <Button
                asChild
                variant="ghost"
                size="sm"
                className="h-7 w-7 p-0 border border-[var(--border)] text-[var(--ink-muted)] hover:text-[var(--amber-700)]"
                title="Abrir fonte oficial original"
              >
                <a href={doc.url_oficial} target="_blank" rel="noopener noreferrer" aria-label="Abrir fonte oficial">
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
              </Button>
            )}

            <Button
              type="button"
              variant={isPendingOrOld && !doc.has_uploaded_file ? "default" : "ghost"}
              size="sm"
              className={cn(
                "h-7 px-2 text-[11px]",
                !(isPendingOrOld && !doc.has_uploaded_file) &&
                  "border border-[var(--border)] text-[var(--ink-muted)] hover:text-[var(--ink)]",
              )}
              title="Anexar ou atualizar arquivo PDF / modelo editável"
              onClick={() =>
                setNormaModal({
                  mode: "edit",
                  doc,
                  defaultConcessionariaId: doc.concessionaria_id ?? null,
                  defaultCategoria: doc.categoria,
                })
              }
            >
              <Upload className="h-3 w-3" aria-hidden="true" />
              {isPendingOrOld && !doc.has_uploaded_file ? "Anexar PDF" : "Atualizar"}
            </Button>
          </div>
        </div>
      </div>
    );
  };

  if (!data) {
    return (
      <div className="rounded-2xl border border-dashed border-[var(--line)] bg-[var(--surface)] px-6 py-12 text-center">
        <AlertCircle className="mx-auto h-8 w-8 text-[var(--ink-muted)]" aria-hidden="true" />
        <p className="mt-2 text-sm font-bold text-[var(--ink)]">
          Não foi possível carregar o acervo de Normas &amp; Concessionárias.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Feedback de curadoria */}
      {feedback && (
        <div className="flex items-center justify-between gap-2 rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)] px-4 py-3 text-xs sm:text-sm font-medium text-[var(--success-text)]">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--success)]" aria-hidden="true" />
            {feedback}
          </span>
          <button
            type="button"
            onClick={() => setFeedback(null)}
            className="text-xs font-bold text-[var(--success-text)] hover:underline cursor-pointer"
          >
            Fechar
          </button>
        </div>
      )}

      {/* 1. Card de Destaque no Topo — Base Regulatória Nacional */}
      <section
        id="card-base-regulatoria-nacional"
        className="overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)]"
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--navy-950)] px-4 py-3.5 sm:px-5 text-[var(--surface)]">
          <button
            type="button"
            onClick={() => setNationalExpanded((v) => !v)}
            className="flex min-w-0 flex-1 items-center gap-3 text-left cursor-pointer"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--amber-500)]/15 border border-[var(--amber-500)]/40 text-[var(--amber-500)]">
              <Landmark className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-sans text-sm sm:text-base font-extrabold text-[var(--surface)]">
                  Base Regulatória Nacional (Obrigatória para todas as {data?.kpis.total_concessionarias ?? 66} concessionárias)
                </h2>
                <span className="rounded-md bg-[var(--surface)]/15 px-2 py-0.5 font-mono text-[10px] font-bold text-[var(--amber-500)]">
                  {filteredNational.length} normas federais &amp; ABNT
                </span>
              </div>
              <p className="truncate text-xs text-[var(--surface)]/75">
                Lei 14.300 · ANEEL REN 1.000/1.059 · PRODIST Módulo 3 · ABNT NBR 16690 &amp; NBR 5410 · Portaria INMETRO nº 140/2022
              </p>
            </div>
          </button>

          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 border-[var(--surface)]/20 bg-[var(--surface)]/10 text-xs text-[var(--surface)] hover:bg-[var(--surface)]/20 hover:text-[var(--surface)]"
              onClick={() =>
                setNormaModal({
                  mode: "create",
                  defaultConcessionariaId: null,
                  defaultCategoria: "norma_mmgd",
                })
              }
            >
              <Plus className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
              Add Nacional
            </Button>
            <button
              type="button"
              onClick={() => setNationalExpanded((v) => !v)}
              aria-label={nationalExpanded ? "Recolher base nacional" : "Expandir base nacional"}
              className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--surface)]/10 text-[var(--surface)]/85 hover:bg-[var(--surface)]/20 cursor-pointer"
            >
              {nationalExpanded ? <ChevronUp className="h-4 w-4" aria-hidden="true" /> : <ChevronDown className="h-4 w-4" aria-hidden="true" />}
            </button>
          </div>
        </div>

        {nationalExpanded && (
          <div className="grid grid-cols-1 gap-3.5 p-4 sm:p-5 md:grid-cols-2 xl:grid-cols-3 bg-[var(--surface-subtle)]/50">
            {filteredNational.length === 0 ? (
              <p className="col-span-full text-center text-xs text-[var(--ink-muted)] py-4">
                Nenhuma norma nacional corresponde aos filtros aplicados.
              </p>
            ) : (
              filteredNational.map(renderDocumentCard)
            )}
          </div>
        )}
      </section>

      {/* 2. Barra de Busca, Controles Rápidos e Chips de Filtro */}
      <Card className="border-[var(--border)]">
        <CardContent className="space-y-4 p-4 sm:p-5">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="relative flex-1 max-w-xl">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-muted)]" aria-hidden="true" />
              <Input
                id="input-lib-normas-search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Buscar concessionária, UF, norma (GED 15303, ND 5.30), procuração, memorial, inversão de fluxo..."
                className="pl-9"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                id="btn-normas-only-vault"
                type="button"
                onClick={() => {
                  setOnlyInVault((v) => {
                    const next = !v;
                    if (next) setOnlyPending(false);
                    return next;
                  });
                }}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                  onlyInVault
                    ? "border-[var(--success)] bg-[var(--success-bg)] text-[var(--success-text)]"
                    : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)] hover:border-[var(--success)] hover:text-[var(--success-text)]",
                )}
              >
                <FileCheck2 className="h-3.5 w-3.5 text-[var(--success)]" aria-hidden="true" />
                Anexos cadastrados
                <span className="rounded bg-black/5 px-1 font-mono text-[10px]">
                  {data.kpis.arquivos_no_cofre ?? 0}
                </span>
              </button>

              <button
                id="btn-normas-only-pending"
                type="button"
                onClick={() => {
                  setOnlyPending((v) => {
                    const next = !v;
                    if (next) setOnlyInVault(false);
                    return next;
                  });
                }}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                  onlyPending
                    ? "border-[var(--amber-500)] bg-[var(--amber-bg)] text-[var(--amber-700)]"
                    : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)] hover:border-[var(--line)]",
                )}
              >
                <FileWarning className="h-3.5 w-3.5" aria-hidden="true" />
                Somente c/ pendências
                <span className="rounded bg-black/5 px-1 font-mono text-[10px]">
                  {data.kpis.pendentes_pdf}
                </span>
              </button>

              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={handleToggleExpandAll}
                className="text-xs text-[var(--ink-muted)]"
              >
                {expandAllOverride === true ? "Recolher todos" : "Expandir todos"}
              </Button>

              <Button
                id="btn-add-norma-global"
                type="button"
                variant="navy"
                size="sm"
                onClick={() =>
                  setNormaModal({
                    mode: "create",
                    defaultConcessionariaId: null,
                    defaultCategoria: "norma_mmgd",
                  })
                }
                className="text-xs font-bold"
              >
                <Plus className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />
                Adicionar Norma / Modelo
              </Button>
            </div>
          </div>

          {/* Chips por Grupo Econômico / Região */}
          <div className="border-t border-[var(--border)] pt-3">
            <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
              Filtrar por Grupo Econômico / Região
            </p>
            <div className="flex flex-wrap gap-1.5">
              <button
                id="pill-normas-group-ALL"
                type="button"
                onClick={() => setSelectedGroup("ALL")}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                  selectedGroup === "ALL"
                    ? "bg-[var(--navy-950)] text-[var(--surface)]"
                    : "border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:border-[var(--line)] hover:text-[var(--ink)]",
                )}
              >
                <span>Todas</span>
                <span className={cn("font-mono text-[10px]", selectedGroup === "ALL" ? "text-[var(--amber-500)]" : "opacity-80")}>
                  {concessionarias.length}
                </span>
              </button>

              {groupChips.map((chip) => {
                const active = selectedGroup === chip;
                const count = groupCounts.get(chip) ?? 0;
                return (
                  <button
                    key={chip}
                    id={`pill-normas-group-${chip.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`}
                    type="button"
                    onClick={() => setSelectedGroup(chip)}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                      active
                        ? "bg-[var(--navy-950)] text-[var(--surface)]"
                        : "border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--line)] hover:bg-[var(--surface-subtle)]",
                    )}
                  >
                    <span>{chip}</span>
                    <span className={cn("font-mono text-[10px]", active ? "text-[var(--amber-500)]" : "text-[var(--ink-muted)]")}>
                      {count}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Chips por Categoria de Documento */}
          <div className="border-t border-[var(--border)] pt-3">
            <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
              Filtrar por Categoria de Documento
            </p>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => setSelectedCategory("ALL")}
                className={cn(
                  "rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                  selectedCategory === "ALL"
                    ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                    : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)] hover:border-[var(--line)]",
                )}
              >
                Todos
              </button>
              {NORMA_CATEGORIAS.map((cat) => {
                const active = selectedCategory === cat.id;
                return (
                  <button
                    key={cat.id}
                    type="button"
                    onClick={() => setSelectedCategory(cat.id)}
                    className={cn(
                      "rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                      active
                        ? "border-[var(--amber-500)] bg-[var(--amber-bg)] text-[var(--amber-700)] font-bold"
                        : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)] hover:border-[var(--line)] hover:text-[var(--ink)]",
                    )}
                  >
                    {cat.label}
                  </button>
                );
              })}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 3. Lista de Acordeões das Concessionárias */}
      <div className="flex items-center justify-between text-xs text-[var(--ink-muted)] px-1">
        <span>
          Exibindo <strong className="text-[var(--ink)]">{visibleConcessionarias.length}</strong> de{" "}
          <strong className="text-[var(--ink)]">{filteredConcessionarias.length}</strong> concessionárias encontradas
        </span>
        {isAnyFilterActive && (
          <button
            type="button"
            onClick={() => {
              setSearch("");
              setSelectedGroup("ALL");
              setSelectedCategory("ALL");
              setOnlyPending(false);
              setOnlyInVault(false);
            }}
            className="font-bold text-[var(--amber-700)] hover:underline cursor-pointer"
          >
            Limpar filtros
          </button>
        )}
      </div>

      {filteredConcessionarias.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[var(--line)] bg-[var(--surface)] px-6 py-12 text-center">
          <BookOpen className="mx-auto h-8 w-8 text-[var(--ink-muted)]" aria-hidden="true" />
          <p className="mt-2 text-sm font-bold text-[var(--ink)]">
            Nenhuma concessionária encontrada com os filtros selecionados.
          </p>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            Tente limpar a busca ou ajustar os filtros rápidos de cofre e pendências.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {visibleConcessionarias.map((conc, idx) => {
            const isOpen = isAccordionOpen(conc.id, idx);
            const r = conc.regras_projeto;
            const completudeFull = conc.categorias_cobertas >= conc.total_categorias;
            const localFilesCount = conc.arquivos_locais_count ?? 0;

            return (
              <section
                key={conc.id}
                id={`accordion-conc-${conc.id}`}
                className="overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface)]"
              >
                {/* Cabeçalho estilo Aldo Solar */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface-subtle)] px-4 py-3.5 sm:px-5">
                  <button
                    type="button"
                    onClick={() => toggleAccordion(conc.id, isOpen)}
                    className="flex min-w-0 flex-1 items-center gap-3 text-left cursor-pointer"
                  >
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)]">
                      <Building2 className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <h2 className="font-sans text-sm sm:text-base font-extrabold text-[var(--ink)]">
                          {conc.sigla}
                        </h2>
                        <Badge variant="outline" className="bg-[var(--surface)] font-mono text-[10px]">
                          {conc.ufs.join(" · ")}
                        </Badge>
                        <span className="rounded-md bg-[var(--surface-subtle)] px-2 py-0.5 text-[10px] font-semibold text-[var(--ink-muted)]">
                          {conc.grupo_economico}
                        </span>
                        <span
                          className={cn(
                            "rounded-md border px-2 py-0.5 font-mono text-[10px] font-bold",
                            completudeFull
                              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
                              : conc.categorias_cobertas >= 5
                                ? "border-[var(--line)] bg-[var(--surface-subtle)] text-[var(--navy-800)]"
                                : "border-[var(--amber-border)] bg-[var(--amber-bg)] text-[var(--amber-700)]",
                          )}
                        >
                          {conc.categorias_cobertas}/{conc.total_categorias} categorias cobertas
                        </span>
                        {localFilesCount > 0 && (
                          <span
                            className="inline-flex items-center gap-1 rounded-md border border-[var(--success-border)] bg-[var(--success-bg)] px-2 py-0.5 font-mono text-[10px] font-bold text-[var(--success-text)]"
                            title="Registros com anexo cadastrado. O acesso é verificado ao abrir o arquivo."
                          >
                            <FileCheck2 className="h-3 w-3 text-[var(--success)]" aria-hidden="true" />
                            {localFilesCount} com anexo
                          </span>
                        )}
                      </div>
                      <p className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-[var(--ink-muted)]">
                        <span className="truncate max-w-[340px]">{conc.nome_oficial}</span>
                        <span>·</span>
                        <span className="font-semibold text-[var(--ink)]">
                          {conc.total_docs} docs · {conc.verificados_count} verificados
                          {conc.pendentes_count > 0 ? ` · ${conc.pendentes_count} pend.` : ""}
                        </span>
                        <span className="hidden md:inline">
                          · Verif. {formatShortDateBR(conc.ultima_verificacao_em)}
                        </span>
                      </p>
                    </div>
                  </button>

                  <div className="flex flex-wrap items-center gap-2">
                    {conc.url_portal_gd && (
                      <a
                        href={conc.url_portal_gd}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-[11px] font-semibold text-[var(--ink)] hover:bg-[var(--surface-subtle)] transition-colors"
                      >
                        <Globe className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                        Portal Oficial
                      </a>
                    )}
                    <button
                      type="button"
                      onClick={() =>
                        setNormaModal({
                          mode: "create",
                          defaultConcessionariaId: conc.id,
                          defaultCategoria: "norma_mmgd",
                        })
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-[11px] font-semibold text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-subtle)] transition-colors cursor-pointer"
                    >
                      <Plus className="h-3 w-3" aria-hidden="true" />
                      Norma
                    </button>
                    <button
                      type="button"
                      onClick={() => toggleAccordion(conc.id, isOpen)}
                      aria-label={isOpen ? "Recolher concessionária" : "Expandir concessionária"}
                      className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)] hover:text-[var(--ink)] cursor-pointer"
                    >
                      {isOpen ? <ChevronUp className="h-4 w-4" aria-hidden="true" /> : <ChevronDown className="h-4 w-4" aria-hidden="true" />}
                    </button>
                  </div>
                </div>

                {/* Conteúdo expandido: Faixa de Exigências Rápidas + Grid 3 colunas */}
                {isOpen && (
                  <div className="divide-y divide-[var(--border)]">
                    {/* Faixa compacta: Checklist & Exigências Rápidas de Projeto */}
                    <div className="bg-[var(--surface)] px-4 py-3.5 sm:px-5 space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <ShieldCheck className="h-4 w-4 text-[var(--amber-700)]" aria-hidden="true" />
                          <p className="text-xs font-extrabold uppercase tracking-wider text-[var(--ink)]">
                            Checklist &amp; Exigências Rápidas de Projeto
                          </p>
                          {conc.has_regras_personalizadas && (
                            <span className="rounded-md bg-[var(--surface-subtle)] px-1.5 py-0.5 text-[10px] font-bold text-[var(--navy-800)]">
                              Personalizado
                            </span>
                          )}
                        </div>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          className="h-7 px-2.5 text-[11px] bg-[var(--surface)]"
                          onClick={() => setRegrasModalConc(conc)}
                        >
                          <Pencil className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                          Editar checklist / notas
                        </Button>
                      </div>

                      {/* Badges objetivos */}
                      <div className="flex flex-wrap gap-1.5 text-[11px]">
                        <span className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5 font-semibold text-[var(--ink)]">
                          Formatos: <span className="font-mono">{(r.formatos_aceitos || ["PDF"]).join(" / ")}</span>
                        </span>
                        {r.assinatura_aceita && (
                          <span className="rounded-md border border-[var(--success-border)] bg-[var(--success-bg)] px-2 py-0.5 font-semibold text-[var(--success-text)]">
                            Assinatura: {r.assinatura_aceita}
                          </span>
                        )}
                        {r.exige_modelo_procuracao_proprio && (
                          <span className="rounded-md border border-[var(--line)] bg-[var(--surface)] px-2 py-0.5 font-semibold text-[var(--ink)]">
                            Modelo próprio de Procuração
                          </span>
                        )}
                        {r.exige_modelo_memorial_proprio && (
                          <span className="rounded-md border border-[var(--line)] bg-[var(--surface-subtle)] px-2 py-0.5 font-semibold text-[var(--ink)]">
                            Memorial padrão próprio
                          </span>
                        )}
                        {r.exige_dwg_dxf && (
                          <span className="rounded-md border border-[var(--navy-950)]/25 bg-[var(--surface-subtle)] px-2 py-0.5 font-semibold text-[var(--navy-950)]">
                            Exige DWG / DXF
                          </span>
                        )}
                        {r.exige_dsv_ca && (
                          <span className="rounded-md border border-[var(--danger-border)] bg-[var(--danger-bg)] px-2 py-0.5 font-semibold text-[var(--danger-text)]">
                            Exige DSV (Seccionamento Visível CA)
                          </span>
                        )}
                        {r.atencao_inversao_fluxo && (
                          <span className="inline-flex items-center gap-1 rounded-md border border-[var(--amber-border)] bg-[var(--amber-bg)] px-2 py-0.5 font-bold text-[var(--warning-text)]">
                            <AlertTriangle className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                            Atenção: Inversão de Fluxo
                          </span>
                        )}
                      </div>

                      {/* Pegadinhas + Padrão de entrada + Canal técnico */}
                      <div className="grid grid-cols-1 gap-2.5 lg:grid-cols-2 text-xs">
                        {r.pegadinhas_reprovacao && r.pegadinhas_reprovacao.length > 0 && (
                          <div className="rounded-lg border border-[var(--amber-border)] bg-[var(--surface)] px-3 py-2">
                            <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--amber-700)]">
                              Principais motivos de reprovação (&ldquo;Pegadinhas&rdquo;)
                            </p>
                            <ul className="mt-1 space-y-0.5 text-[11px] text-[var(--ink)] list-disc pl-4">
                              {r.pegadinhas_reprovacao.slice(0, 4).map((p, i) => (
                                <li key={i}>{p}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 space-y-1 text-[11px] text-[var(--ink)]">
                          {r.obs_padrao_entrada && (
                            <p>
                              <strong className="text-[var(--ink)]">Padrão / Proteções:</strong>{" "}
                              {r.obs_padrao_entrada}
                            </p>
                          )}
                          {conc.canal_tecnico && (
                            <p>
                              <strong className="text-[var(--ink)]">Canal Técnico:</strong>{" "}
                              {conc.canal_tecnico}
                            </p>
                          )}
                          {r.notas_personalizadas && (
                            <p className="text-[var(--ink)]">
                              <strong>Nota do Escritório:</strong> {r.notas_personalizadas}
                            </p>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* Grid de 3 colunas com Cards de Documentos */}
                    <div className="grid grid-cols-1 gap-3.5 p-4 sm:p-5 md:grid-cols-2 xl:grid-cols-3">
                      {conc.documentos.map(renderDocumentCard)}
                    </div>
                  </div>
                )}
              </section>
            );
          })}

          {!isAnyFilterActive && !showAllUtilities && filteredConcessionarias.length > 12 && (
            <div className="flex justify-center pt-2">
              <Button
                id="btn-normas-show-all-66"
                type="button"
                variant="outline"
                onClick={() => setShowAllUtilities(true)}
                className="font-bold text-xs"
              >
                Carregar todas as {filteredConcessionarias.length} concessionárias ({filteredConcessionarias.length - 12} restantes)
              </Button>
            </div>
          )}
        </div>
      )}

      {/* Modais de Curadoria, Checklist e Visualização */}
      <NormaFormModal
        initial={normaModal}
        concessionarias={concessionarias}
        onClose={() => setNormaModal(null)}
        onSaved={handleRefreshWithToast}
      />

      <RegrasChecklistModal
        concessionaria={regrasModalConc}
        onClose={() => setRegrasModalConc(null)}
        onSaved={async (updated) => {
          await handleRefreshWithToast(
            `Checklist e notas de ${updated.sigla} atualizados com sucesso.`,
          );
        }}
      />

      <NormaPreviewModal
        doc={previewDoc}
        onClose={() => setPreviewDoc(null)}
        onAttachFile={(doc) =>
          setNormaModal({
            mode: "edit",
            doc,
            defaultConcessionariaId: doc.concessionaria_id ?? null,
            defaultCategoria: doc.categoria,
          })
        }
      />
    </div>
  );
}
