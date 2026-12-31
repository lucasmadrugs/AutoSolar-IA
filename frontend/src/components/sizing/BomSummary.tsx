import { AlertTriangle, ChevronDown, CircleCheck, Wallet } from "lucide-react";
import {
  formatCurrencyBRL as money,
  formatNumberBR as number,
} from "@/lib/formatters";
import type { QuickSizingResponse } from "@/lib/types";

export function BomSummary({ s }: { s: QuickSizingResponse }) {
  const bom = s.bom;
  if (!bom) return null;
  const { values: v, alerts, totals: t } = bom;
  const critical = alerts.filter((a) => a.level === "error");
  const warnings = alerts.filter((a) => a.level === "warning");
  const noPrices =
    t.unpriced > 0 &&
    t.unpriced === bom.items.filter((i) => i.incluir_na_proposta).length;
  const stats = [
    [
      "FDI / Oversizing",
      number(s.fdi_percent, 1) + "%",
      `${number(s.system_power_kwp, 3)} kWp / ${number(s.inverter_power_kw, 2)} kW`,
      s.fdi_status,
    ],
    [
      "Voc máx. / Limite CC",
      `${number(s.voc_max_corrected_v || 0, 1)} V / ${s.dc_voltage_limit_v} V`,
      `Corrigida a ${v.min_temp} °C`,
      s.voc_within_limit ? "" : "error",
    ],
    [
      "Strings / MPPTs",
      s.string_configuration,
      `Máx. ${v.max_parallel} em paralelo`,
      "",
    ],
    [
      "Proteção CC",
      String(v.topology),
      v.topology === "Sem string box"
        ? "Microinversor"
        : `${v.fuse === "Sem fusível" ? "Sem gPV" : "gPV " + v.fuse_a + " A"} · DPS ${v.dc_class} · Chave ${v.switch_a} A`,
      "",
    ],
    [
      "Proteção CA",
      `${v.breaker} A · Curva ${v.curve} · ${v.dr}`,
      `DPS ${v.ac_class} · ${v.ac_section} mm² · ΔV ${number(s.voltage_drop_percent, 2)}%`,
      "",
    ],
    [
      "Cabo CC & queda",
      `${v.dc_section} mm² · ${number(s.dc_voltage_drop_percent || 0, 2)}%`,
      `${v.dc_distance} m ida e volta · limite 3%`,
      (s.dc_voltage_drop_percent || 0) > 3 ? "error" : "",
    ],
    [
      "NBR 17193",
      String(v.fire),
      `AFCI ${v.afci} · FDR ${v.rsd}`,
      v.fire === "Alerta" ? "warning" : v.fire === "OK" ? "ok" : "",
    ],
    [
      "Custo total BOM",
      noPrices ? "Não precificado" : money(t.cost),
      noPrices
        ? "R$/Wp a definir"
        : `${number(t.per_wp, 4)} R$/Wp${t.unpriced ? " · parcial" : ""}`,
      "",
    ],
  ];
  return (
    <div className="space-y-3" aria-live="polite">
      <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
        {stats.map(([title, value, hint, status]) => (
          <div
            key={title}
            className={`min-w-0 rounded-lg border px-3 py-2.5 ${status === "error" ? "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]" : status === "warning" ? "border-[var(--warning-border)] bg-[var(--warning-bg)]/60 text-[var(--warning-text)]" : status === "ok" ? "border-[var(--success-border)] bg-[var(--success-bg)]/70 text-[var(--success-text)]" : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)]"}`}
          >
            <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
              {title}
            </p>
            <p className="mt-1 text-[13px] font-bold leading-snug">{value}</p>
            <p className="mt-1 text-[11px] leading-snug text-[var(--ink-muted)]">
              {hint}
            </p>
          </div>
        ))}
      </div>
      <details className="group rounded-xl border border-[var(--border)]">
        <summary className="flex cursor-pointer items-center gap-2 p-3 text-xs font-bold">
          <Wallet className="size-4 shrink-0 text-[var(--amber-600)]" aria-hidden="true" />
          <div className="flex flex-1 flex-wrap items-center gap-x-4 gap-y-1">
            Impacto no custo
            <span className="font-medium text-[var(--ink-muted)]">
              {t.delta === null
                ? "Sem BOM anterior"
                : `Variação ${t.delta > 0 ? "+" : ""}${money(t.delta)}`}
            </span>
            {t.unpriced > 0 && (
              <span className="text-[var(--warning-text)]">{t.unpriced} sem preço</span>
            )}
            <span className="sm:ml-auto">
              {t.unpriced ? "Proposta parcial" : "Valor final"} ·{" "}
              {!noPrices ? money(t.final) : "Não precificado"}
            </span>
          </div>
          <ChevronDown className="size-4 shrink-0 group-open:rotate-180" aria-hidden="true" />
        </summary>
        <div className="grid gap-x-8 gap-y-2 border-t border-[var(--border)] p-3 text-xs sm:grid-cols-2">
          {Object.entries(t.categories).map(([name, value]) => {
            const lines = bom.items.filter(
              (i) => i.categoria === name && i.incluir_na_proposta,
            );
            return (
              <div key={name} className="flex justify-between gap-2">
                <span className="text-[var(--ink-muted)]">{name}</span>
                <b className="text-right">
                  {!lines.length
                    ? "—"
                    : lines.every((x) => x.preco_unitario === null)
                      ? "Não precificado"
                      : money(value)}
                </b>
              </div>
            );
          })}
          <p className="text-[var(--ink-muted)]">
            BDI {v.bdi}% · Margem {v.margin}% · Impostos {v.taxes}% · Desconto{" "}
            {v.discount}%
          </p>
        </div>
      </details>
      <details
        key={critical.length}
        open={critical.length > 0}
        className={`group rounded-lg p-3 text-xs ${critical.length ? "bg-[var(--danger-bg)] text-[var(--danger-text)]" : warnings.length ? "bg-[var(--warning-bg)] text-[var(--warning-text)]" : "bg-[var(--success-bg)] text-[var(--success-text)]"}`}
      >
        <summary className="flex cursor-pointer items-center gap-2 font-semibold">
          {alerts.length ? (
            <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
          ) : (
            <CircleCheck className="size-4" aria-hidden="true" />
          )}
          {critical.length}{" "}
          {critical.length === 1 ? "erro crítico" : "erros críticos"} ·{" "}
          {warnings.length} avisos normativos
          <ChevronDown className="ml-auto size-4 shrink-0 group-open:rotate-180" aria-hidden="true" />
        </summary>
        {[...critical, ...warnings].map((a) => (
          <p
            key={a.code}
            className={`mt-2 leading-relaxed ${a.level === "error" ? "font-semibold text-[var(--danger-text)]" : "text-[var(--warning-text)]"}`}
          >
            {a.message}
          </p>
        ))}
      </details>
    </div>
  );
}
