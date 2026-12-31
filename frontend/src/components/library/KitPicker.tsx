"use client";

import { useState } from "react";
import {
  ArrowRight,
  Boxes,
  Search,
  SlidersHorizontal,
  Star,
} from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import type { SolarKit } from "@/lib/bom";
import { formatKwpBR, formatCurrencyBRL as money } from "@/lib/formatters";

function normalize(text: string) {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim()
    .toLowerCase();
}

export function matchesSearch(item: SolarKit, search: string) {
  const s = item.resumo;
  return normalize(
    [
      item.nome,
      item.descricao,
      s.modulo,
      s.estrutura,
      s.fase,
      s.tensao,
      ...s.inversores.map((i) => i.modelo),
      s.kwp,
    ].join(" "),
  ).includes(normalize(search).replace(",", "."));
}

export function KitPicker({
  kits,
  target,
  connection,
  onSelect,
  inProject = false,
}: {
  kits: SolarKit[];
  target?: number;
  connection: string;
  onSelect: (kit: SolarKit) => void;
  inProject?: boolean;
}) {
  const [search, setSearch] = useState("");
  const [order, setOrder] = useState("all");
  const [roof, setRoof] = useState("");
  const [voltage, setVoltage] = useState("");
  const [filters, setFilters] = useState(false);

  if (!kits.length)
    return (
      <div className="rounded-xl border border-dashed border-[var(--line)] px-4 py-6 text-center">
        <Boxes className="mx-auto mb-2 size-6 text-[var(--ink-muted)]" aria-hidden="true" />
        <p className="text-sm font-bold">Sua empresa ainda não tem kits</p>
        <p className="mx-auto mt-1 max-w-sm text-xs leading-relaxed text-[var(--ink-muted)]">
          {inProject
            ? "Salve a seleção atual para usá-la em outras obras."
            : "Monte seu primeiro kit no Catálogo da Empresa ou comece no modo automático."}
        </p>
      </div>
    );

  const matches = kits.filter(
    (k) =>
      (order !== "stars" || k.favorito) &&
      (!roof || k.resumo.estrutura === roof) &&
      (!voltage || String(k.resumo.tensao) === voltage) &&
      matchesSearch(k, search),
  );
  const proximity = (k: SolarKit) => k.distancia_kwp ?? Infinity;
  matches.sort((a, b) => {
    if (order === "popular") return (b.projetos ?? 0) - (a.projetos ?? 0);
    return (
      Number(!!a.alerta_ligacao) - Number(!!b.alerta_ligacao) ||
      proximity(a) - proximity(b) ||
      Number(b.favorito) - Number(a.favorito) ||
      (b.projetos ?? 0) - (a.projetos ?? 0)
    );
  });
  const closest = matches.find(
    (item) => !item.alerta_ligacao && item.distancia_kwp != null,
  );
  return (
    <div className="min-w-0 space-y-3 text-xs text-[var(--ink-muted)] [overflow-wrap:anywhere]">
      <div className="flex flex-wrap items-center justify-between gap-1">
        <span>
          {inProject ? "Projeto" : "Estimativa pelo consumo"} ·{" "}
          <strong className="text-[var(--ink)]">
            {target ? formatKwpBR(target) + " kWp · " : ""}
            {connection}
          </strong>
        </span>
        <span>
          {matches.length} {matches.length === 1 ? "kit" : "kits"}
        </span>
      </div>
      <div className="flex items-center gap-2">
        <div className="relative min-w-0 flex-1">
          <Search className="absolute left-3 top-3 size-4 text-[var(--ink-muted)]" aria-hidden="true" />
          <Input
            type="search"
            aria-label="Buscar kits"
            className="pl-9 text-xs"
            placeholder="Kit, modelo ou kWp"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Button
          type="button"
          variant={filters || roof || voltage ? "navy" : "outline"}
          aria-expanded={filters}
          onClick={() => setFilters(!filters)}
          className="h-10 px-3 text-xs"
        >
          <SlidersHorizontal className="size-4" aria-hidden="true" />
          Filtros
        </Button>
      </div>
      {filters && (
        <div className="grid gap-2 sm:grid-cols-2">
          <Select
            aria-label="Tensão do inversor"
            className="text-xs"
            value={voltage}
            onChange={(e) => setVoltage(e.target.value)}
          >
            <option value="">Todas as tensões</option>
            {[...new Set(kits.map((k) => k.resumo.tensao).filter((v) => v !== null))].map((v) => (
              <option key={v} value={v}>
                {v} V
              </option>
            ))}
          </Select>
          <Select
            aria-label="Estrutura de instalação"
            className="text-xs"
            value={roof}
            onChange={(e) => setRoof(e.target.value)}
          >
            <option value="">Todas as estruturas</option>
            {[...new Set(kits.map((k) => k.resumo.estrutura))]
              .sort()
              .map((v) => (
                <option key={v}>{v}</option>
              ))}
          </Select>
        </div>
      )}
      {!filters && (roof || voltage) && (
        <button
          type="button"
          onClick={() => {
            setRoof("");
            setVoltage("");
          }}
          className="text-left font-medium text-[var(--amber-700)]"
        >
          {[roof, voltage && voltage + " V"].filter(Boolean).join(" · ")} ·
          Limpar ×
        </button>
      )}
      <div className="flex flex-wrap gap-1">
        {[
          ["all", "Todos"],
          ["stars", "Favoritos"],
          ["popular", "Mais usados"],
        ].map(([key, title]) => (
          <button
            key={key}
            type="button"
            aria-pressed={key === order}
            onClick={() => setOrder(key)}
            className="inline-flex cursor-pointer items-center gap-1 rounded-lg px-2.5 py-2 font-semibold hover:bg-[var(--surface-subtle)] aria-pressed:bg-[var(--navy-950)] aria-pressed:text-[var(--surface)]"
          >
            {key === "stars" && <Star className="size-3.5 text-[var(--amber-600)]" aria-hidden="true" />}
            {title}
          </button>
        ))}
      </div>
      {!matches.length && (
        <p className="rounded-lg bg-[var(--surface-subtle)] p-4">
          Nenhum kit encontrado.{" "}
          <button
            type="button"
            className="font-semibold underline"
            onClick={() => {
              setSearch("");
              setVoltage("");
              setRoof("");
              setOrder("all");
            }}
          >
            Limpar filtros
          </button>
        </p>
      )}
      <div className="max-h-[min(48dvh,28rem)] space-y-2 overflow-y-auto p-0.5">
        {matches.map((item) => {
          const s = item.resumo;
          return (
            <button
              type="button"
              key={item.id}
              onClick={() => onSelect(item)}
              aria-label={`Revisar kit · ${item.nome}`}
              className="block w-full cursor-pointer space-y-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3 text-left transition hover:border-[var(--amber-500)] hover:bg-[var(--amber-bg)]/30 focus-visible:outline-[var(--amber-500)]"
            >
              <span className="flex items-center gap-2">
                <strong className="rounded-md bg-[var(--navy-950)] px-2 py-1 font-mono text-[var(--surface)]">
                  {formatKwpBR(s.kwp)} kWp
                </strong>
                {item.favorito && (
                  <Star role="img"
                    aria-label="Favorito"
                    className="size-4 shrink-0 fill-[var(--amber-500)] text-[var(--amber-600)]"
                  />
                )}
                {item === closest && order !== "popular" && (
                  <span className="rounded-md bg-[var(--success-bg)] px-2 py-1 text-[11px] font-semibold text-[var(--success-text)]">
                    Potência mais próxima
                  </span>
                )}
                <ArrowRight className="ml-auto size-4 shrink-0 text-[var(--ink-muted)]" aria-hidden="true" />
              </span>
              <strong className="block text-sm text-[var(--ink)]">
                {item.nome}
              </strong>
              <span className="block">
                {s.estrutura}{s.tensao ? ` · ${s.tensao} V` : ""}{s.bateria && " · Bateria"}
              </span>
              <span className="block leading-relaxed">
                {s.modulos} × {s.modulo} ·{" "}
                {s.inversores
                  .map((i) => i.quantidade + " × " + i.modelo)
                  .join(" + ")}
              </span>
              {s.sem_preco > 0 && (
                <span className="inline-block rounded-md bg-[var(--amber-bg)] px-2 py-1 text-[var(--amber-700)]">
                  {s.sem_preco} sem preço
                </span>
              )}
              {item.alerta_ligacao && (
                <span className="block font-semibold text-[var(--amber-700)]">
                  {item.alerta_ligacao}
                </span>
              )}
              <span className="flex flex-wrap justify-between gap-1 border-t border-[var(--border)] pt-1.5 text-[11px]">
                <span className="font-sans tabular-nums">
                  {s.sem_preco === s.itens
                    ? "Não precificado"
                    : (s.sem_preco ? "Custo parcial " : "Custo ") +
                      money(s.custo)}
                </span>
                <span>
                  {item.projetos || 0}{" "}
                  {item.projetos === 1 ? "projeto" : "projetos"}
                </span>
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
