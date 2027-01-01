"use client";

import { useRef, useState } from "react";
import {
  ChartNoAxesCombined,
  Check,
  Database,
  ExternalLink,
  Loader2,
  RefreshCw,
  Sun,
  X,
} from "lucide-react";
import { getSolarHistory, updateProject } from "@/lib/api";
import { formatNumberBR as num } from "@/lib/formatters";
import type { Project, SolarHistoryData, SolarSource } from "@/lib/types";

const months = [
  "Jan",
  "Fev",
  "Mar",
  "Abr",
  "Mai",
  "Jun",
  "Jul",
  "Ago",
  "Set",
  "Out",
  "Nov",
  "Dez",
];
const names = { regional: "Estimativa regional", nasa: "NASA POWER" };
const origins = {
  confirmado: "Ponto confirmado",
  cep: "Centro do CEP",
  municipio: "Referência municipal",
  uf: "Referência estadual",
};
const colors = { regional: "var(--navy-950)", nasa: "var(--success)" };
const sources: SolarSource[] = ["regional", "nasa"];

const nasaLabels = {
  fetched: "API oficial",
  cached: "Cache do dia",
  saved: "Série salva no projeto",
  previous: "Última consulta válida",
  error: "",
  no_point: "",
};

function DataSources({
  data,
  onRetry,
  busy,
}: {
  data: SolarHistoryData;
  onRetry: () => void;
  busy: boolean;
}) {
  const date = data.nasa_queried_on?.split("-").reverse().join("/");
  return (
    <section
      aria-labelledby="solar-sources"
      className="rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2.5 text-xs leading-5 sm:px-4"
    >
      <h3
        id="solar-sources"
        className="mb-1 flex items-center gap-1.5 text-sm font-bold"
      >
        <Database size={15} className="text-[var(--ink-muted)]" aria-hidden="true" /> Fontes dos dados
      </h3>
      <div className="grid gap-x-3 gap-y-1.5 text-[var(--ink-muted)] sm:grid-cols-[auto_1fr]">
        <strong className="text-[var(--navy-950)]">AutoSolar</strong>
        <p>
          Média {data.regional_scope} de <strong>{data.regional_area}</strong> (
          {num(data.regional.hsp, 2)} kWh/m²/dia) com perfil mensal do{" "}
          {data.region}.
          <span className="block text-[var(--ink-muted)]">
            A base interna não informa a publicação de origem nem o período da
            média.
          </span>
        </p>
        {data.nasa_url ? (
          <a
            className="inline-flex w-fit items-center gap-1 font-bold text-[var(--success-text)] hover:underline"
            href={data.nasa_url}
            target="_blank"
            rel="noopener noreferrer"
            title="Abrir o JSON oficial da NASA POWER para estas coordenadas (ALLSKY_SFC_SW_DWN)"
          >
            NASA POWER <ExternalLink size={12} aria-hidden="true" />
          </a>
        ) : (
          <strong className="text-[var(--success-text)]">NASA POWER</strong>
        )}
        <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <div className="min-w-0">
            {data.nasa && (
              <p>
                Climatologia mensal
                {data.nasa_period && " de " + data.nasa_period} ·{" "}
                {nasaLabels[data.nasa_status]}
                {date && " · Consulta em " + date}
              </p>
            )}
            {data.nasa_issue && (
              <p className="text-[var(--warning-text)]" role="status">
                {data.nasa_issue}
              </p>
            )}
          </div>
          {(data.nasa_status === "error" ||
            data.nasa_status === "previous") && (
            <button
              type="button"
              disabled={busy}
              onClick={onRetry}
              className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border)] px-2 py-1 font-semibold text-[var(--ink)] hover:bg-[var(--surface-subtle)] disabled:opacity-60"
            >
              <RefreshCw size={13} className={busy ? "animate-spin" : ""} aria-hidden="true" />{" "}
              {busy ? "Consultando…" : "Tentar novamente"}
            </button>
          )}
        </div>
      </div>
    </section>
  );
}

function ProfileChart({
  regional,
  nasa,
}: {
  regional: number[];
  nasa?: number[];
}) {
  const scale = Math.max(1, Math.ceil(Math.max(...regional, ...(nasa ?? []))));
  const x = (i: number) => 30 + i * 36;
  const y = (value: number) => 168 - (value * 148) / scale;
  const series = { regional, nasa };
  return (
    <svg
      className="w-full"
      viewBox="-8 0 460 200"
      role="img"
      aria-label="Irradiação média diária ao longo do ano. Valores na tabela mensal."
    >
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i}>
          <line
            x1="30"
            x2="426"
            y1={168 - i * 37}
            y2={168 - i * 37}
            stroke="var(--border)"
            strokeDasharray="3 4"
          />
          <text
            x="23"
            y={172 - i * 37}
            textAnchor="end"
            className="text-[15px] sm:text-[11px]"
            fill="var(--ink-muted)"
          >
            {num((scale * i) / 4, 1)}
          </text>
        </g>
      ))}
      {months.map((m, i) => (
        <text
          key={m}
          x={x(i)}
          y="189"
          className="text-[15px] sm:text-[12px]"
          textAnchor="middle"
          fill="var(--ink)"
        >
          {m}
        </text>
      ))}
      {sources.map((source) => {
        const values = series[source];
        return (
          values && (
            <g
              key={source}
              stroke={colors[source]}
              fill="white"
              strokeWidth="2.4"
            >
              <polyline
                fill="none"
                strokeDasharray={source === "nasa" ? "5 4" : undefined}
                points={values.map((v, i) => [x(i), y(v)].join(",")).join(" ")}
              />
              {values.map((v, i) => (
                <circle key={i} cx={x(i)} cy={y(v)} r="3.7">
                  <title>
                    {months[i]} · {names[source]} · {num(v, 2)}
                  </title>
                </circle>
              ))}
            </g>
          )
        );
      })}
    </svg>
  );
}

export function SolarHistory({
  project,
  onChange,
  versaoBase,
  onVersionUpdated,
}: {
  project: Project;
  onChange: (p: Project) => void;
  versaoBase?: number;
  onVersionUpdated?: (versao?: number | null) => void;
}) {
  const modal = useRef<HTMLDialogElement>(null);
  const [data, setData] = useState<SolarHistoryData>();
  const [source, setSource] = useState<SolarSource>("regional");
  const [inclined, setInclined] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const sizing = project.sizing_details;
  const current =
    data?.active && sizing?.irradiation_source === names[data.active]
      ? data.active
      : null;
  async function loadHistory(retry = false) {
    if (busy || saving) return;
    if (!retry) {
      modal.current?.showModal();
      setData(undefined);
    }
    setBusy(true);
    setError("");
    try {
      const history = await getSolarHistory(project.id);
      setData(history);
      if (!retry || !history[source]) setSource(history.active);
      if (!retry) setInclined(Boolean(history.tilt));
    } catch {
      setError(
        "Não foi possível consultar o histórico. Feche e tente novamente.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function apply() {
    const selected = data?.[source];
    if (!selected || saving || busy) return;
    if (source === current) {
      modal.current?.close();
      return;
    }
    setSaving(true);
    setError("");
    try {
      const p = await updateProject(
        project.id,
        { irradiation: { source, revision: selected.revision } },
        { versaoBase: versaoBase ?? project.versao },
      );
      onVersionUpdated?.(p.versao);
      onChange(p);
      modal.current?.close();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Não foi possível aplicar a série solar.",
      );
    } finally {
      setSaving(false);
    }
  }
  const plane = inclined ? "inclined" : "monthly";
  const mean = inclined ? "inclined_hsp" : "hsp";
  const values = data?.[source]?.[plane] ?? [];
  const peak = values.indexOf(Math.max(...values));
  const low = values.indexOf(Math.min(...values));
  return (
    <>
      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 shadow-xs">
        <span className="rounded-xl bg-[var(--warning-bg)] p-2 text-[var(--amber-700)]">
          <Sun size={20} aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1 basis-44">
          <p className="text-sm font-bold text-[var(--ink)]">
            Irradiação solar{" "}
            {sizing?.hsp_kwh_m2_day
              ? "· " + num(sizing.hsp_kwh_m2_day, 2) + " kWh/m²/dia"
              : ""}
          </p>
          <p className="text-xs text-[var(--ink-muted)]">
            {sizing?.irradiation_detail ??
              (sizing?.irradiation_source === names.regional
                ? "AutoSolar · estimativa regional"
                : (sizing?.irradiation_source ?? "Referência do projeto"))}{" "}
            · Plano horizontal
          </p>
        </div>
        <button
          type="button"
          onClick={() => loadHistory()}
          disabled={busy}
          className="flex items-center gap-2 rounded-lg border border-[var(--border)] px-3 py-2 text-sm font-semibold text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
        >
          <ChartNoAxesCombined size={16} aria-hidden="true" /> Histórico solar
        </button>
      </div>
      <dialog
        ref={modal}
        aria-labelledby="solar-title"
        onCancel={(e) => {
          if (saving) e.preventDefault();
        }}
        className="t-dialog surface-glass-dialog max-h-[92dvh] w-[min(970px,95vw)] max-w-none overflow-y-auto p-0 text-[var(--ink)]"
      >
        <header className="flex items-center gap-3 bg-[var(--navy-950)] px-5 py-4 text-[var(--surface)]">
          <Sun className="shrink-0 text-[var(--amber-400)]" aria-hidden="true" />
          <div className="flex-1">
            <h2 id="solar-title" className="font-bold">
              Histórico solar {data && "· " + data.city + "/" + data.state}
            </h2>
            <p className="text-xs leading-5 text-[var(--surface)]/75">
              {data && origins[data.origin]}
              {data?.cep && " " + data.cep}
              {data?.lat != null && data.lon != null && (
                <span className="block sm:inline">
                  <span className="hidden sm:inline"> · </span>
                  {num(data.lat, 3)}°, {num(data.lon, 3)}°
                </span>
              )}
            </p>
          </div>
          <button
            type="button"
            disabled={saving}
            aria-label="Fechar histórico"
            className="app-focus-dark flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-[var(--radius-pill)] bg-[var(--surface)]/10 text-[var(--surface)]/85 transition-colors hover:bg-[var(--surface)]/20 hover:text-[var(--surface)]"
            onClick={() => modal.current?.close()}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </header>
        {busy && !data && (
          <p
            className="flex items-center justify-center gap-2 p-12 text-sm"
            role="status"
          >
            <Loader2 className="animate-spin" size={17} aria-hidden="true" /> Consultando a série
            solar…
          </p>
        )}
        {error && (
          <p
            role="alert"
            className="m-4 rounded-lg bg-[var(--danger-bg)] p-3 text-sm text-[var(--danger-text)]"
          >
            {error}
          </p>
        )}
        {data && (
          <>
            <div className="space-y-3 p-3 sm:p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong className="text-sm">
                  Irradiação diária · kWh/m²/dia
                </strong>
                <div className="flex rounded-lg border border-[var(--border)] bg-[var(--surface)] p-1 text-xs font-semibold">
                  {["Horizontal", "Inclinado · " + num(data.tilt, 0) + "°"].map(
                    (label, i) => (
                      <button
                        key={label}
                        type="button"
                        onClick={() => setInclined(Boolean(i))}
                        aria-pressed={inclined === Boolean(i)}
                        className="rounded-md px-3 py-2 text-[var(--ink-muted)] aria-pressed:bg-[var(--navy-950)] aria-pressed:text-[var(--surface)]"
                      >
                        {label}
                      </button>
                    ),
                  )}
                </div>
              </div>
              {!current && (
                <p className="text-xs text-[var(--ink-muted)]">
                  O projeto usa uma referência anterior. Selecione uma base para
                  atualizar a geração e a economia.
                </p>
              )}
              {data.warnings
                .filter((w) => w !== data.nasa_issue)
                .map((w) => (
                  <p
                    key={w}
                    className="rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3 py-2 text-xs text-[var(--warning-text)]"
                  >
                    {w}
                  </p>
                ))}
              <div
                className={
                  "grid grid-cols-2 gap-2 sm:gap-3 " +
                  (data.nasa ? "sm:grid-cols-4" : "sm:grid-cols-3")
                }
              >
                {sources.map(
                  (key) =>
                    data[key] && (
                      <button
                        key={key}
                        type="button"
                        disabled={busy || saving}
                        onClick={() => setSource(key)}
                        aria-pressed={source === key}
                        className={
                          "rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2.5 text-left aria-pressed:border-[var(--amber-500)] aria-pressed:ring-1 aria-pressed:ring-[var(--amber-500)] " +
                          (data.nasa ? "" : "col-span-2 sm:col-span-1")
                        }
                      >
                        <span
                          className="flex items-center justify-between gap-1 text-xs font-bold"
                          style={{ color: colors[key] }}
                        >
                          {key === "regional"
                            ? "AutoSolar · " + data.regional_scope
                            : names[key]}
                          {source === key && <Check size={15} aria-hidden="true" />}
                        </span>
                        <strong className="mt-1 block text-xl tabular-nums">
                          {num(data[key][mean], 2)}
                        </strong>
                        <span className="text-xs text-[var(--ink-muted)]">
                          {current === key
                            ? "Em uso no projeto"
                            : source === key
                              ? "Selecionada"
                              : "Usar esta base"}
                        </span>
                      </button>
                    ),
                )}
                {[peak, low].map((idx, i) => (
                  <div
                    key={i}
                    className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3"
                  >
                    <span className="text-xs font-bold text-[var(--ink-muted)]">
                      {i ? "Menor irradiação" : "Maior irradiação"}
                    </span>
                    <strong
                      className={
                        i
                          ? "mt-1 block text-xl text-[var(--amber-700)]"
                          : "mt-1 block text-xl text-[var(--success-text)]"
                      }
                    >
                      {num(values[idx], 2)}
                    </strong>
                    <span className="text-xs text-[var(--ink-muted)]">
                      {months[idx]}
                    </span>
                  </div>
                ))}
              </div>
              <DataSources
                data={data}
                busy={busy || saving}
                onRetry={() => loadHistory(true)}
              />
              {data.nasa?.temperatures && (
                <div className="flex flex-wrap justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs text-[var(--ink-muted)]">
                  <strong>Temperatura média mensal · NASA POWER</strong>
                  <span>
                    Mais quente ·{" "}
                    {
                      months[
                        data.nasa.temperatures.indexOf(
                          Math.max(...data.nasa.temperatures),
                        )
                      ]
                    }{" "}
                    {num(Math.max(...data.nasa.temperatures), 1)} °C
                  </span>
                  <span>
                    Mais ameno ·{" "}
                    {
                      months[
                        data.nasa.temperatures.indexOf(
                          Math.min(...data.nasa.temperatures),
                        )
                      ]
                    }{" "}
                    {num(Math.min(...data.nasa.temperatures), 1)} °C
                  </span>
                </div>
              )}
              <div className="grid items-start gap-3 md:grid-cols-[1.3fr_1fr]">
                <section className="min-w-0 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3 sm:p-4">
                  <h3 className="mb-3 text-sm font-bold">
                    Irradiação ao longo do ano
                  </h3>
                  <ProfileChart
                    regional={data.regional[plane]}
                    nasa={data.nasa?.[plane]}
                  />
                  <div className="flex flex-wrap justify-center gap-4 text-xs font-semibold">
                    {sources.map(
                      (k) =>
                        data[k] && (
                          <span key={k} style={{ color: colors[k] }}>
                            {k === "regional" ? "━ " : "┄ "}
                            {k === "regional" ? "AutoSolar" : names[k]}
                          </span>
                        ),
                    )}
                  </div>
                  <p className="mt-4 text-xs leading-5 text-[var(--ink-muted)]">
                    {inclined
                      ? `Projeção geométrica do AutoSolar a partir da irradiação horizontal. Inclinação de ${num(data.tilt, 0)}° e azimute de ${num(data.azimuth, 0)}°.`
                      : "Os valores mostram a média diária de cada mês no plano horizontal. A média anual considera a duração de cada mês."}
                  </p>
                </section>
                <section className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3">
                  <table className="w-full text-right text-xs tabular-nums">
                    <caption className="pb-3 text-left text-sm font-bold">
                      Índices mensais
                    </caption>
                    <thead>
                      <tr className="text-[var(--ink-muted)]">
                        <th className="text-left">Mês</th>
                        <th className="text-[var(--navy-950)]">AutoSolar</th>
                        {data.nasa && (
                          <>
                            <th className="text-[var(--success-text)]">NASA</th>
                            <th>Dif.</th>
                          </>
                        )}
                        {data.nasa?.temperatures && <th>°C</th>}
                      </tr>
                    </thead>
                    <tbody>
                      {months.map((m, i) => {
                        const regional = data.regional[plane][i],
                          nasa = data.nasa?.[plane][i],
                          temp = data.nasa?.temperatures?.[i];
                        return (
                          <tr
                            key={m}
                            className={
                              "border-t border-[var(--border)] " +
                              (peak === i
                                ? "bg-[var(--success-bg)] text-[var(--success-text)]"
                                : low === i
                                  ? "bg-[var(--warning-bg)] text-[var(--warning-text)]"
                                  : "")
                            }
                          >
                            <th className="py-1 pl-1 text-left sm:py-[3px]">
                              {m}
                            </th>
                            <td>{num(regional, 2)}</td>
                            {nasa != null && (
                              <>
                                <td>{num(nasa, 2)}</td>
                                <td>
                                  {regional > 0
                                    ? num((nasa / regional - 1) * 100, 1) + "%"
                                    : "—"}
                                </td>
                              </>
                            )}
                            {temp != null && (
                              <td className="pr-1">{num(temp, 1)}</td>
                            )}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </section>
              </div>
            </div>
            <footer className="sticky bottom-0 flex items-center justify-between gap-2 border-t border-[var(--border)] bg-[var(--surface)] px-3 py-2.5 sm:px-5">
              <p className="text-xs text-[var(--ink-muted)]">
                <span className="block sm:inline">
                  Fonte selecionada<span className="hidden sm:inline"> · </span>
                </span>
                <strong>
                  {source === "regional" ? "AutoSolar" : names[source]}
                </strong>
                <span className="hidden sm:block">
                  O cálculo segue a orientação da estrutura.
                </span>
              </p>
              <button
                type="button"
                onClick={apply}
                disabled={saving || busy}
                className="shrink-0 rounded-lg bg-[var(--navy-950)] px-3 py-2 text-sm font-semibold text-[var(--surface)] sm:px-4"
              >
                {saving
                  ? "Aplicando…"
                  : source === current
                    ? "Concluir"
                    : "Aplicar ao projeto"}
              </button>
            </footer>
          </>
        )}
      </dialog>
    </>
  );
}
