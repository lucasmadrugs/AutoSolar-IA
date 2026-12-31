"use client";

import { useEffect, useState } from "react";
import { Columns3, List, Plus, Search, Link2, CalendarDays } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/components/auth/AuthProvider";
import { CrmPanel } from "@/components/admin/CrmPanel";
import { dueLabel, loadCards, stages, type Listing, type Stage, type Summary } from "@/lib/admin-crm";

const select =
  "min-h-11 rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] px-3 text-sm";
const keys = Object.keys(stages) as Stage[];

export default function CrmPage() {
  const { user } = useAuth();
  const [term, setTerm] = useState("");
  const [query, setQuery] = useState({
    search: "",
    stage: "" as Stage | "",
    archived: false,
    direction: "asc" as "asc" | "desc",
    page: 1,
    tick: 0,
  });
  const [mode, setMode] = useState<"board" | "list">("board");
  const [result, setResult] = useState<{ q: typeof query; data?: Listing; error?: string }>();
  const [selected, setSelected] = useState<string>();
  const data = result?.data;
  const loading = result?.q !== query;
  const update = (patch: Partial<typeof query>) => setQuery((q) => ({ ...q, page: 1, ...patch }));

  useEffect(() => {
    let active = true;
    loadCards(query.search, query.stage, query.archived, query.direction, query.page)
      .then((data) => {
        if (active) setResult({ q: query, data });
      })
      .catch((error) => {
        if (active) setResult({ q: query, error: error.message });
      });
    return () => {
      active = false;
    };
  }, [query]);

  function row(c: Summary) {
    const overdue = !!c.due_on && c.due_on < data!.today;
    const list = mode === "list";
    return (
      <button
        key={c.id}
        type="button"
        onClick={() => setSelected(c.id)}
        className={
          "app-focus w-full min-w-0 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4 text-left text-sm shadow-sm transition hover:border-[var(--ink-muted)] hover:shadow-md [overflow-wrap:anywhere] " +
          (list ? "grid items-center gap-2 md:grid-cols-[1.25fr_1fr_1.5fr_1fr]" : "space-y-3")
        }
      >
        <div>
          <div className="flex flex-wrap items-center gap-2 font-semibold">
            {c.name}
            {c.linked && (
              <Link2 role="img" className="size-4 shrink-0 text-[var(--success-text)]" aria-label="Empresa vinculada" />
            )}
            {(c.fraud_alerts_count ?? 0) > 0 && (
              <span className="inline-flex items-center rounded-[var(--radius-stamp)] border border-[var(--warning-border)] bg-[var(--warning-bg)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--warning-text)]">
                {c.fraud_alerts_count} alerta(s) antifraude
              </span>
            )}
          </div>
          <span className="text-xs text-[var(--ink-muted)]">
            {[c.city, c.uf].filter(Boolean).join(" · ") || "Local não informado"}
          </span>
        </div>
        {list && <span>{stages[c.stage]}</span>}
        <div>
          <p
            className={
              "flex items-center gap-1.5 text-xs font-semibold " +
              (overdue
                ? "text-[var(--danger-text)]"
                : c.due_on === data!.today
                  ? "text-[var(--warning-text)]"
                  : "text-[var(--ink-muted)]")
            }
          >
            <CalendarDays className="size-3.5" aria-hidden="true" />
            {dueLabel(c.due_on, data!.today)}
          </p>
          <p className="mt-1">{c.next_action || "Sem próxima ação"}</p>
        </div>
        <div className="text-xs text-[var(--ink-muted)]">
          {data!.owners[c.owner_id] || "Reatribuir responsável"}
        </div>
      </button>
    );
  }
  return (
    <div className="min-w-0 space-y-5 text-[var(--ink)]">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">CRM de integradoras</h1>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Acompanhe contatos, reuniões e o próximo passo de cada empresa.
          </p>
        </div>
        <Button disabled={!data || loading} onClick={() => setSelected("new")}>
          <Plus className="size-4" aria-hidden="true" />
          Nova integradora
        </Button>
      </header>
      <form
        className="surface-sheet flex flex-wrap items-center gap-3 p-3"
        onSubmit={(e) => {
          e.preventDefault();
          update({ search: term.trim() });
        }}
      >
        <div className="flex min-w-0 flex-1 basis-60 items-center gap-2">
          <Input
            aria-label="Nome ou cidade"
            type="search"
            placeholder="Buscar por nome ou cidade"
            maxLength={120}
            value={term}
            onChange={(e) => setTerm(e.target.value)}
          />
          <Button aria-label="Buscar" size="icon" variant="navy">
            <Search className="size-4" aria-hidden="true" />
          </Button>
        </div>
        <select
          aria-label="Etapa"
          className={select}
          value={query.stage}
          onChange={(e) => update({ stage: e.target.value as Stage | "" })}
        >
          <option value="">Todas as etapas</option>
          {keys.map((k) => (
            <option key={k} value={k}>
              {stages[k]}
            </option>
          ))}
        </select>
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={query.archived}
            onChange={(e) => update({ archived: e.target.checked })}
          />
          Só arquivadas
        </label>
        {(query.search || query.stage || query.archived) && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              setTerm("");
              update({ search: "", stage: "", archived: false });
            }}
          >
            Limpar filtros
          </Button>
        )}
      </form>
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex gap-1 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-1">
          <Button
            size="sm"
            variant={mode === "board" ? "navy" : "ghost"}
            aria-pressed={mode === "board"}
            onClick={() => setMode("board")}
          >
            <Columns3 className="size-4" aria-hidden="true" />
            Funil
          </Button>
          <Button
            size="sm"
            variant={mode === "list" ? "navy" : "ghost"}
            aria-pressed={mode === "list"}
            onClick={() => setMode("list")}
          >
            <List className="size-4" aria-hidden="true" />
            Próximas ações
          </Button>
        </div>
        <span role="status" className="text-sm text-[var(--ink-muted)]">
          {loading ? "Atualizando…" : data && data.total + " ficha(s)"}
        </span>
        <select
          aria-label="Ordenar por próxima ação"
          className={select + " ml-auto"}
          value={query.direction}
          onChange={(e) => update({ direction: e.target.value as "asc" | "desc" })}
        >
          <option value="asc">Mais antigas primeiro</option>
          <option value="desc">Mais recentes primeiro</option>
        </select>
      </div>
      {result?.error && (
        <p role="alert">
          {result.error}{" "}
          <Button variant="outline" onClick={() => update({})}>
            Tentar novamente
          </Button>
        </p>
      )}
      {data?.search_truncated && (
        <p role="alert">Busca limitada às fichas recentes. Refine o nome ou a cidade.</p>
      )}
      {data &&
        !loading &&
        (mode === "board" ? (
          <div
            className="flex max-w-full snap-x gap-3 overflow-x-auto pb-4"
            aria-label="Funil por etapa"
            tabIndex={0}
          >
            {keys
              .filter((k) => !query.stage || query.stage === k)
              .map((k, i) => {
                const cards = data.items.filter((c) => c.stage === k);
                return (
                  <section
                    key={k}
                    className="w-[min(82vw,17rem)] shrink-0 snap-start rounded-2xl border border-[var(--line)] bg-[var(--surface-subtle)] p-2.5"
                  >
                    <h2 className="flex items-center gap-2 px-1 py-2 text-sm font-semibold">
                      <span
                        className={
                          "size-2.5 rounded-full " +
                          [
                            "bg-slate-400",
                            "bg-sky-500",
                            "bg-indigo-500",
                            "bg-purple-500",
                            "bg-amber-500",
                            "bg-teal-600",
                            "bg-emerald-600",
                            "bg-rose-500",
                          ][query.stage ? keys.indexOf(k) : i]
                        }
                      />
                      {stages[k]}
                      <span className="ml-auto text-xs tabular-nums">{data.counts[k] || 0}</span>
                    </h2>
                    <div className="space-y-2">
                      {cards.map(row)}
                      {!cards.length &&
                        (data.counts[k] ? (
                          <Button size="sm" variant="ghost" onClick={() => update({ stage: k })}>
                            Ver fichas desta etapa
                          </Button>
                        ) : (
                          <p className="rounded-xl border border-dashed border-[var(--line)] py-8 text-center text-xs text-[var(--ink-muted)]">
                            Nenhuma ficha
                          </p>
                        ))}
                    </div>
                  </section>
                );
              })}
          </div>
        ) : (
          <div className="space-y-2">
            {data.items.map(row)}
            {data.total === 0 && <p>Nenhuma integradora encontrada.</p>}
          </div>
        ))}
      {data && data.total > 50 && (
        <div className="flex items-center justify-center gap-4 text-sm">
          <Button
            variant="outline"
            disabled={query.page <= 1}
            onClick={() => update({ page: query.page - 1 })}
          >
            Anterior
          </Button>
          Página {query.page} de {Math.ceil(data.total / 50)}
          <Button
            variant="outline"
            disabled={query.page * 50 >= data.total}
            onClick={() => update({ page: query.page + 1 })}
          >
            Próxima
          </Button>
        </div>
      )}
      {selected && (
        <CrmPanel
          id={selected}
          owners={data?.owners || {}}
          currentUser={user?.usuario_id || ""}
          close={() => setSelected(undefined)}
          saved={() => setQuery((q) => ({ ...q, tick: q.tick + 1 }))}
        />
      )}
    </div>
  );
}
