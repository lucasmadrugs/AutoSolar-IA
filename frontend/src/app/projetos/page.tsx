"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  FolderKanban,
  Paperclip,
  PlusCircle,
  Search,
  Trash2,
  X,
} from "lucide-react";

import { DuplicateDialog, StageBoard } from "./ProjectActions";
import { CrmBadge } from "@/components/project/CrmBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { StatusAlert } from "@/components/ui/status-alert";
import { useToast } from "@/components/ui/toast";
import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { deleteProject, listProjects } from "@/lib/api";
import { formatCurrencyBRL, formatDateBR, formatNumberBR } from "@/lib/formatters";
import { CRM_STAGES, type ProjectListItem } from "@/lib/types";

export default function MyProjectsPage() {
  const { toast } = useToast();
  const [board, setBoard] = useState(false);
  const [source, setSource] = useState<ProjectListItem | null>(null);
  const [projects, setProjects] = useState<ProjectListItem[]>([]);
  const [search, setSearch] = useState("");
  const [utilityFilter, setUtilityFilter] = useState<string>("ALL");
  const [stageFilter, setStageFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [projectToDelete, setProjectToDelete] = useState<ProjectListItem | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const hasFilters = Boolean(search.trim() || utilityFilter !== "ALL" || stageFilter);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const data = await listProjects({
          search: search.trim() || undefined,
          utility: utilityFilter,
          etapa: stageFilter,
        });
        if (!cancelled) {
          setProjects(data);
          setError(null);
        }
      } catch {
        if (!cancelled) {
          // Mensagem fixa em PT: detalhe interno do erro não vai para a tela.
          setError(
            "Não foi possível carregar os projetos agora. Verifique sua conexão e tente novamente.",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 120);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [search, utilityFilter, stageFilter, reloadKey]);

  function clearFilters() {
    setSearch("");
    setUtilityFilter("ALL");
    setStageFilter("");
  }

  async function confirmDeleteProject() {
    if (!projectToDelete) return;
    const target = projectToDelete;
    setDeletingId(target.id);
    try {
      await deleteProject(target.id);
      setProjects((prev) => prev.filter((item) => item.id !== target.id));
      setProjectToDelete(null);
      toast({
        tone: "success",
        title: `Projeto ${target.code} excluído`,
        description: `O registro de ${target.client_name} foi removido da sua lista.`,
      });
    } catch {
      setProjectToDelete(null);
      const message =
        "Não foi possível excluir o projeto agora. Verifique sua conexão e tente novamente.";
      setError(message);
      toast({
        tone: "danger",
        title: "Não foi possível excluir o projeto",
        description: message,
      });
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="space-y-6">
      {/* Cabeçalho */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-sans text-2xl font-bold tracking-[-0.03em] text-[var(--ink)] sm:text-3xl">
            Meus Projetos
          </h1>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Consulte, filtre e abra os dimensionamentos fotovoltaicos salvos pela sua equipe.
          </p>
        </div>

        <Button asChild size="lg">
          <Link href="/projetos/novo">
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            Novo Projeto
          </Link>
        </Button>
      </div>

      <div role="group" aria-label="Visualização dos projetos" className="flex gap-2">
        <Button variant={board ? "outline" : "navy"} aria-pressed={!board} onClick={() => setBoard(false)}>Lista</Button>
        <Button variant={board ? "navy" : "outline"} aria-pressed={board} onClick={() => setBoard(true)}>Quadro por etapa</Button>
      </div>

      {/* Barra de busca e filtros */}
      <Card>
        <CardContent className="p-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_13rem] xl:grid-cols-[1.4fr_1fr_13rem]">
            <div className="relative sm:col-span-2 xl:col-span-1">
              <label htmlFor="projects-search-input" className="sr-only">
                Buscar projeto por cliente, código, CPF/CNPJ ou endereço
              </label>
              <Search
                className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-subtle)]"
                aria-hidden="true"
              />
              <Input
                id="projects-search-input"
                placeholder="Buscar por cliente, código, CPF/CNPJ ou endereço"
                className="pl-10"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>

            <div className="min-w-0">
              <UtilitySearchCombobox
                id="projects-utility-filter"
                value={utilityFilter}
                allowAllOption
                allOptionLabel="Todas as concessionárias do Brasil"
                onChange={(nextKey) => setUtilityFilter(nextKey)}
              />
            </div>

            <div>
              <label htmlFor="projects-stage-filter" className="sr-only">
                Filtrar por etapa do acompanhamento
              </label>
              <Select
                id="projects-stage-filter"
                value={stageFilter}
                onChange={(event) => setStageFilter(event.target.value)}
                className="font-medium"
              >
                <option value="">Todas as etapas</option>
                {CRM_STAGES.map((stage) => (
                  <option key={stage} value={stage}>
                    {stage}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {hasFilters && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-3 text-xs text-[var(--ink-muted)]">
              <span>
                {loading
                  ? "Atualizando lista…"
                  : `${projects.length} ${projects.length === 1 ? "projeto encontrado" : "projetos encontrados"}`}
              </span>
              <Button type="button" variant="ghost" size="sm" className="min-h-11" onClick={clearFilters}>
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                Limpar filtros
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      {error && (
        <StatusAlert
          severity="blocking"
          severityLabel="Erro"
          title="Não foi possível carregar ou atualizar os projetos"
          description={error}
          action={
            <Button type="button" variant="outline" onClick={() => setReloadKey((k) => k + 1)}>
              Tentar novamente
            </Button>
          }
        />
      )}

      {loading ? (
        <SkeletonGroup label="Carregando projetos…" className="grid grid-cols-1 gap-4">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="surface-sheet space-y-4 p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-2">
                  <div className="flex gap-2">
                    <Skeleton className="h-5 w-24" />
                    <Skeleton className="h-5 w-28" />
                  </div>
                  <Skeleton className="h-6 w-56" />
                  <Skeleton className="h-4 w-72 max-w-full" />
                </div>
                <Skeleton className="h-11 w-28" />
              </div>
              <div className="grid grid-cols-2 gap-4 border-t border-[var(--border)] pt-4 sm:grid-cols-4">
                {Array.from({ length: 4 }).map((__, j) => (
                  <div key={j} className="space-y-1.5">
                    <Skeleton className="h-3 w-16" />
                    <Skeleton className="h-5 w-24" />
                  </div>
                ))}
              </div>
            </div>
          ))}
        </SkeletonGroup>
      ) : projects.length === 0 && error ? null : projects.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title={hasFilters ? "Nenhum projeto corresponde aos filtros" : "Nenhum projeto cadastrado ainda"}
          description={
            hasFilters
              ? "Tente ajustar o termo de busca ou remover os filtros de concessionária e etapa."
              : "Crie seu primeiro projeto enviando a fatura de energia do cliente para extrair o consumo e gerar o dimensionamento."
          }
          action={
            hasFilters ? (
              <Button type="button" variant="outline" onClick={clearFilters}>
                Limpar filtros
              </Button>
            ) : (
              <Button asChild>
                <Link href="/projetos/novo">Criar Novo Projeto</Link>
              </Button>
            )
          }
        />
      ) : board ? (
        <StageBoard projects={projects} stage={stageFilter} onDuplicate={setSource} />
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {projects.map((project) => (
            <Card
              key={project.id}
              className="transition-colors duration-[var(--duration-quick)] hover:border-[var(--line)]"
            >
              <CardContent className="p-0">
                {/* Cabeçalho da ficha técnica */}
                <div className="flex flex-col gap-4 p-4 sm:flex-row sm:items-start sm:justify-between sm:p-5">
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-[var(--navy-800)] whitespace-nowrap">
                        {project.code}
                      </span>
                      <Badge variant="outline" className="font-mono text-[11.5px]">
                        {project.utility_company}
                      </Badge>
                      <Badge variant="default">{project.connection_type}</Badge>
                      <CrmBadge stage={project.crm_etapa} />
                      {project.status === "rascunho" && <Badge variant="outline">Rascunho</Badge>}
                    </div>
                    <h2 className="font-sans text-lg font-bold leading-snug tracking-[-0.02em] text-[var(--ink)]">
                      {project.client_name || "Cliente a preencher"}
                    </h2>
                    {project.data_instalacao && project.crm_etapa !== "Concluído" && (
                      <p className="text-xs font-medium text-[var(--ink-muted)]">
                        Instalação prevista: {formatDateBR(project.data_instalacao)}
                      </p>
                    )}
                    <p className="truncate text-xs text-[var(--ink-muted)]">
                      {project.installation_address}
                      {project.client_document ? ` · ${project.client_document}` : ""}
                    </p>
                  </div>

                  {/* Ações */}
                  <div className="flex flex-wrap items-center gap-2">
                    {project.attachment_count > 0 && (
                      <span
                        title={`${project.attachment_count} anexo(s)`}
                        className="inline-flex min-h-11 items-center gap-1.5 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] px-3 text-xs font-semibold text-[var(--ink-muted)] tabular-nums"
                      >
                        <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
                        {project.attachment_count}
                      </span>
                    )}
                    <Button variant="outline" aria-label={`Duplicar projeto ou cliente de ${project.code}`} onClick={() => setSource(project)}>
                      Duplicar
                    </Button>
                    <Button asChild variant="navy" size="default">
                      <Link href={`/projetos/${project.id}`}>
                        Detalhes
                        <ArrowRight className="h-4 w-4" aria-hidden="true" />
                      </Link>
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      disabled={deletingId === project.id}
                      onClick={() => setProjectToDelete(project)}
                      aria-label={`Excluir projeto ${project.code}`}
                      className="text-[var(--ink-muted)] hover:bg-[var(--danger-bg)] hover:text-[var(--danger-text)]"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </div>
                </div>

                {/* Faixa inferior dividida por linhas de régua (sem caixas aninhadas) */}
                <dl className="grid grid-cols-2 divide-y divide-[var(--border)] border-t border-[var(--border)] sm:grid-cols-4 sm:divide-x sm:divide-y-0">
                  <div className="border-r border-[var(--border)] px-4 py-3 sm:border-r-0 sm:px-5">
                    <dt className="text-xs font-medium text-[var(--ink-muted)]">Sistema</dt>
                    <dd className="mt-0.5 font-mono text-sm font-semibold text-[var(--ink)] tabular-nums">
                      {formatNumberBR(project.system_power_kwp, 2)} kWp
                    </dd>
                    <p className="text-xs text-[var(--ink-muted)] tabular-nums">
                      {project.module_count} mód. × {project.module_power_wp} Wp
                    </p>
                  </div>

                  <div className="px-4 py-3 sm:px-5">
                    <dt className="text-xs font-medium text-[var(--ink-muted)]">Inversor</dt>
                    <dd className="mt-0.5 font-mono text-sm font-semibold text-[var(--ink)] tabular-nums">
                      {formatNumberBR(project.inverter_power_kw, 1)} kW
                    </dd>
                    <p className="truncate text-xs text-[var(--ink-muted)]">
                      {project.inverter_model}
                    </p>
                  </div>

                  <div className="border-r border-[var(--border)] bg-[var(--success-bg)]/45 px-4 py-3 sm:border-r-0 sm:px-5">
                    <dt className="text-xs font-medium text-[var(--success-text)]">Economia/mês</dt>
                    <dd className="mt-0.5 text-sm font-bold text-[var(--success-text)] tabular-nums wrap-anywhere">
                      {formatCurrencyBRL(project.estimated_monthly_savings_brl)}
                    </dd>
                    <p className="text-xs text-[var(--ink-muted)] tabular-nums">
                      Criado em {formatDateBR(project.created_at)}
                    </p>
                  </div>

                  <div className="px-4 py-3 sm:px-5">
                    <dt className="text-xs font-medium text-[var(--ink-muted)]">Valor do projeto</dt>
                    <dd className="mt-0.5 text-sm font-bold text-[var(--ink)] tabular-nums wrap-anywhere">
                      {project.project_price_brl == null
                        ? "—"
                        : formatCurrencyBRL(project.project_price_brl)}
                    </dd>
                    {project.project_price_is_estimate && (
                      <p className="text-xs text-[var(--ink-muted)]">Estimativa</p>
                    )}
                  </div>
                </dl>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {source && <DuplicateDialog source={source} onClose={() => setSource(null)} />}

      <ConfirmDialog
        open={Boolean(projectToDelete)}
        onOpenChange={(open) => {
          if (!open && !deletingId) setProjectToDelete(null);
        }}
        title={projectToDelete ? `Excluir projeto ${projectToDelete.code}?` : "Excluir projeto"}
        description={
          projectToDelete ? (
            <>
              O dimensionamento e os dados vinculados a{" "}
              <strong className="text-[var(--ink)]">{projectToDelete.client_name}</strong> serão
              removidos permanentemente.
            </>
          ) : null
        }
        confirmLabel="Excluir projeto"
        cancelLabel="Cancelar"
        destructive
        loading={Boolean(projectToDelete && deletingId === projectToDelete.id)}
        onConfirm={confirmDeleteProject}
      />
    </div>
  );
}
