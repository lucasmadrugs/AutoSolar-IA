"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  FolderKanban,
  Loader2,
  Paperclip,
  PlusCircle,
  Search,
  Trash2,
} from "lucide-react";

import { UtilitySearchCombobox } from "@/components/utilities/UtilitySearchCombobox";
import { CrmBadge } from "@/components/project/CrmBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { deleteProject, listProjects } from "@/lib/api";
import { formatCurrencyBRL, formatDateBR, formatNumberBR } from "@/lib/formatters";
import { CRM_STAGES, type Project } from "@/lib/types";

export default function MyProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [search, setSearch] = useState("");
  const [utilityFilter, setUtilityFilter] = useState<string>("ALL");
  const [stageFilter, setStageFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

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
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Erro ao carregar projetos.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 120);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [search, utilityFilter, stageFilter]);

  async function handleDelete(project: Project) {
    if (!window.confirm(`Deseja excluir o projeto ${project.code} (${project.client_name})?`)) {
      return;
    }
    setDeletingId(project.id);
    try {
      await deleteProject(project.id);
      setProjects((prev) => prev.filter((item) => item.id !== project.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao excluir projeto.");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="space-y-6">
      {/* Cabeçalho */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#11182B]">
            Meus Projetos
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Consulte, filtre e abra os dimensionamentos fotovoltaicos salvos pela sua equipe.
          </p>
        </div>

        <Button asChild size="lg">
          <Link href="/projetos/novo">
            <PlusCircle className="h-4 w-4" />
            Novo Projeto
          </Link>
        </Button>
      </div>

      {/* Barra de busca + filtro pesquisável de concessionárias do Brasil */}
      <Card>
        <CardContent className="p-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_13rem] xl:grid-cols-[1.4fr_1fr_13rem]">
            <div className="relative sm:col-span-2 xl:col-span-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#94A3B8]" />
              <Input
                id="projects-search-input"
                placeholder="Buscar por cliente, código (ex: AS-2026-0001), CPF/CNPJ ou endereço..."
                className="pl-9"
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
            <Select
              id="projects-stage-filter"
              aria-label="Filtrar por etapa"
              value={stageFilter}
              onChange={(event) => setStageFilter(event.target.value)}
              className="border-[#E2E8F0] font-semibold"
            >
              <option value="">Todas as etapas</option>
              {CRM_STAGES.map((stage) => <option key={stage}>{stage}</option>)}
            </Select>
          </div>
        </CardContent>
      </Card>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-16 text-sm text-[#64748B] gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
          Carregando projetos...
        </div>
      ) : projects.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-14 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F1F5F9] text-[#64748B]">
              <FolderKanban className="h-6 w-6" />
            </div>
            <h2 className="mt-4 font-display text-base font-bold text-[#0F172A]">
              Nenhum projeto encontrado
            </h2>
            <p className="mt-1 max-w-sm text-sm text-[#64748B]">
              {search || utilityFilter !== "ALL" || stageFilter
                ? "Tente limpar a busca ou os filtros de concessionária e etapa."
                : "Crie seu primeiro projeto anexando uma fatura de energia no Wizard."}
            </p>
            <Button asChild className="mt-5">
              <Link href="/projetos/novo">Criar Novo Projeto</Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {projects.map((project) => (
            <Card
              key={project.id}
              className="transition-all hover:border-[#CBD5E1] hover:shadow-sm"
            >
              <CardContent className="p-3 min-[360px]:p-5 space-y-4">
                {/* Linha superior: Identificação + Ações */}
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1.5 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-[#64748B] whitespace-nowrap">
                        {project.code}
                      </span>
                      <Badge variant="outline">{project.utility_company}</Badge>
                      <Badge variant="default">{project.connection_type}</Badge>
                      <CrmBadge stage={project.crm_etapa} />
                    </div>
                    <h2 className="font-display text-lg font-bold text-[#0F172A] leading-snug">
                      {project.client_name}
                    </h2>
                    {project.data_instalacao && project.crm_etapa !== "Concluído" && (
                      <p className="text-xs font-medium text-[#475569]">
                        Instalação: {formatDateBR(project.data_instalacao)}
                      </p>
                    )}
                    <p className="text-xs text-[#64748B] truncate">
                      {project.installation_address}
                      {project.client_document ? ` · ${project.client_document}` : ""}
                    </p>
                  </div>

                  {/* Ações */}
                  <div className="flex items-center gap-2 shrink-0">
                    {project.attachments.length > 0 && (
                      <span
                        title={`${project.attachments.length} anexo(s)`}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-2 text-xs font-semibold text-[#475569]"
                      >
                        <Paperclip className="h-3.5 w-3.5" />
                        {project.attachments.length}
                      </span>
                    )}
                    <Button asChild variant="navy" size="sm">
                      <Link href={`/projetos/${project.id}`}>
                        Detalhes
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      disabled={deletingId === project.id}
                      onClick={() => handleDelete(project)}
                      aria-label={`Excluir projeto ${project.code}`}
                    >
                      {deletingId === project.id ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Trash2 className="h-4 w-4 text-[#64748B] hover:text-red-600" />
                      )}
                    </Button>
                  </div>
                </div>

                {/* Linha inferior: 4 indicadores técnicos e financeiros em largura total */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1 max-[360px]:[&>div]:px-2">
                  <div className="rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] px-3.5 py-2.5">
                    <span className="text-[10px] font-bold uppercase tracking-wide text-[#64748B]">
                      Sistema
                    </span>
                    <p className="mt-0.5 font-mono text-sm font-extrabold text-[#0F172A] tabular-nums">
                      {formatNumberBR(project.system_power_kwp, 2)} kWp
                    </p>
                    <p className="text-[11px] text-[#64748B]">
                      {project.module_count} mód. × {project.module_power_wp} Wp
                    </p>
                  </div>

                  <div className="rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] px-3.5 py-2.5">
                    <span className="text-[10px] font-bold uppercase tracking-wide text-[#64748B]">
                      Inversor
                    </span>
                    <p className="mt-0.5 font-mono text-sm font-bold text-[#0F172A]">
                      {formatNumberBR(project.inverter_power_kw, 1)} kW
                    </p>
                    <p className="text-[11px] text-[#64748B] truncate">
                      {project.inverter_model}
                    </p>
                  </div>

                  <div className="rounded-lg bg-[#ECFDF5] border border-[#A7F3D0] px-3.5 py-2.5">
                    <span className="text-[10px] font-bold uppercase tracking-wide text-[#047857]">
                      Economia / Mês
                    </span>
                    <p className="mt-0.5 font-mono text-xs sm:text-sm font-extrabold text-[#047857] tabular-nums wrap-anywhere">
                      {formatCurrencyBRL(project.estimated_monthly_savings_brl)}
                    </p>
                    <p className="text-[11px] text-[#059669] font-mono">
                      Criado em {formatDateBR(project.created_at)}
                    </p>
                  </div>

                  <div className="rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] px-3.5 py-2.5">
                    <span className="text-[10px] font-bold uppercase tracking-wide text-[#64748B]">
                      Valor do Projeto
                    </span>
                    <p className="mt-0.5 font-mono text-xs sm:text-sm font-extrabold text-[#0F172A] tabular-nums wrap-anywhere">
                      {project.project_price_brl == null ? "—" : formatCurrencyBRL(project.project_price_brl)}
                    </p>
                    {project.project_price_is_estimate && (
                      <p className="text-[11px] text-[#64748B]">Estimativa</p>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
