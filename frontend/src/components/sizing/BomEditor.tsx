import { useState } from "react";
import {
  BatteryCharging,
  Cable,
  Cpu,
  Grid2x2,
  House,
  RotateCcw,
  ShieldCheck,
  Sliders,
  Zap,
  Trash2,
} from "lucide-react";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { saveBomPreset, saveMaterials, resolveAssetUrl } from "@/lib/api";
import type {
  Bom,
  Configuration,
  Edit,
  Field,
  Library,
  Material,
  Value,
} from "@/lib/bom";
import type { EquipmentDocument, QuickSizingResponse } from "@/lib/types";
import {
  formatCurrencyBRL as money,
  formatNumberBR as num,
} from "@/lib/formatters";

const sections = [
  "Módulos",
  "Inversores",
  "Estrutura & Fixação",
  "Proteção CC & CA",
  "Cabos & Infra",
  "Aterramento & Segurança",
  "Armazenamento & Padrão",
  "Ajustes, Logística & Serviços",
];
const icons = [
  Grid2x2,
  Cpu,
  House,
  ShieldCheck,
  Cable,
  Zap,
  BatteryCharging,
  Sliders,
];
const input = "h-9 min-w-0 bg-[var(--surface)] text-xs";
const label =
  "flex min-w-0 flex-col justify-end gap-1.5 text-xs font-medium text-[var(--ink-muted)]";
const grid = "grid grid-cols-1 items-end gap-3 sm:grid-cols-2 xl:grid-cols-3";

export function BomNav({
  section,
  onChange,
}: {
  section: number;
  onChange: (section: number) => void;
}) {
  return (
    <nav
      aria-label="Etapas de equipamentos"
      className="flex max-w-full scroll-mt-16 gap-1 overflow-x-auto rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-1 [scrollbar-width:thin] lg:grid lg:grid-cols-4"
    >
      {sections.map((title, i) => {
        const Icon = icons[i];
        return (
          <button
            key={title}
            type="button"
            aria-pressed={section === i + 1}
            onClick={(e) => {
              onChange(i + 1);
              e.currentTarget.scrollIntoView({
                block: "nearest",
                inline: "center",
              });
            }}
            className={`flex min-h-9 scroll-mt-16 shrink-0 cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-left text-xs font-semibold leading-snug ${section === i + 1 ? "bg-[var(--navy-950)] text-[var(--surface)] shadow-sm" : "text-[var(--ink-muted)] hover:bg-[var(--surface)]"}`}
          >
            <Icon
              className={`size-4 shrink-0 ${section === i + 1 ? "text-[var(--amber-600)]" : ""}`}
            aria-hidden="true" />
            {i + 1}. {title}
          </button>
        );
      })}
    </nav>
  );
}

type Props = {
  section: number;
  library: Library;
  bom: Bom;
  config: Configuration;
  pending: boolean;
  update: (next: Configuration) => void;
  reload: () => Promise<void>;
  notify: (text: string, error?: boolean) => void;
};

export function Presets({
  library,
  bom,
  config,
  update,
  reload,
  notify,
  close,
  pending,
}: Props & { close: () => void }) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState("");
  const preset = library.presets.find((p) => p.nome === selected);
  const replacing = library.presets.some((p) => p.nome === name.trim());
  function load() {
    if (!preset) return;
    const prefs = preset.preferencias;
    const lines = { ...config.lines };
    for (const [key, line] of Object.entries(prefs.lines ?? {}))
      lines[key] = { ...lines[key], ...line };
    update({
      ...config,
      values: { ...config.values, ...prefs.values },
      lines,
      extras: [...new Set([...(config.extras ?? []), ...(prefs.extras ?? [])])],
    });
    notify(
      `Padrão “${preset.nome}” carregado na prévia. Revise antes de aplicar.`,
    );
    close();
  }
  return (
    <div className="space-y-4 text-sm">
      <p className="text-xs leading-relaxed text-[var(--ink-muted)]">
        Reutilize preferências de estrutura, proteções, materiais e serviços. Os
        módulos, inversores e dados do local continuam os deste projeto.
      </p>
      {editing ? (
        <form
          className="space-y-3"
          onSubmit={async (e) => {
            e.preventDefault();
            setBusy(true);
            setError("");
            try {
              await saveBomPreset(name.trim(), {
                ...config,
                values: { ...config.values, roof: String(bom.values.roof) },
              });
              await reload();
              notify("Padrão salvo para a empresa.");
              close();
            } catch (err) {
              setError(
                err instanceof Error ? err.message : "Erro ao salvar o padrão.",
              );
            } finally {
              setBusy(false);
            }
          }}
        >
          <Input
            required
            maxLength={100}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Nome do padrão"
            aria-label="Nome do padrão"
          />
          {replacing && (
            <p className="text-xs text-[var(--warning-text)]">
              Já existe um padrão com este nome. Ao salvar, ele será
              substituído.
            </p>
          )}
          {error && (
            <p role="alert" className="text-xs text-[var(--danger-text)]">
              {error}
            </p>
          )}
          <div className="flex flex-wrap justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => setEditing(false)}
            >
              Cancelar
            </Button>
            <Button size="sm" disabled={pending || busy || !name.trim()}>
              {replacing ? "Substituir padrão" : "Salvar padrão"}
            </Button>
          </div>
        </form>
      ) : (
        <>
          {library.presets.length ? (
            <div className="space-y-3 rounded-xl border border-[var(--border)] p-3">
              <Select
                aria-label="Aplicar padrão da empresa"
                value={selected}
                onChange={(e) => setSelected(e.target.value)}
              >
                <option value="">Selecione um padrão</option>
                {library.presets.map((p) => (
                  <option key={p.nome}>{p.nome}</option>
                ))}
              </Select>
              {preset && (
                <p className="text-xs text-[var(--ink-muted)]">
                  {String(
                    preset.preferencias.values?.roof ?? "Estrutura do projeto",
                  )}{" "}
                  · {Object.keys(preset.preferencias.values ?? {}).length}{" "}
                  ajustes ·{" "}
                  {Object.keys(preset.preferencias.lines ?? {}).length} itens
                  personalizados
                </p>
              )}
              <Button
                type="button"
                variant="navy"
                size="sm"
                disabled={!preset}
                onClick={load}
              >
                Carregar na prévia
              </Button>
            </div>
          ) : (
            <p className="rounded-lg bg-[var(--surface-subtle)] p-4 text-xs text-[var(--ink-muted)]">
              Nenhum padrão salvo. Guarde os ajustes atuais para reutilizá-los
              em outras obras.
            </p>
          )}
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={pending || library.can_edit === false}
            className="h-auto whitespace-normal py-2 text-xs"
            onClick={() => setEditing(true)}
          >
            Salvar como Padrão da Empresa
          </Button>
        </>
      )}
    </div>
  );
}

function Parameter({
  name,
  field,
  config,
  value,
  set,
}: {
  name: string;
  field: Field;
  config: Configuration;
  value: Value | null;
  set: (val?: Value) => void;
}) {
  const manual = config.values?.[name];
  const id = "bom-" + name;
  if (field.kind === "check")
    return (
      <label className="flex min-h-9 items-center gap-2 text-xs font-medium text-[var(--ink)]">
        <input
          id={id}
          type="checkbox"
          className="size-4 shrink-0 accent-[var(--navy-950)]"
          checked={!!(manual ?? value)}
          onChange={(e) => set(e.target.checked)}
        />
        {field.label}
      </label>
    );
  return (
    <div className={label}>
      <label htmlFor={id}>{field.label}</label>
      {field.kind === "select" ? (
        <Select
          id={id}
          className={input}
          value={String(manual ?? "")}
          onChange={(e) =>
            set(
              field.options?.find(
                (option) => String(option) === e.target.value,
              ),
            )
          }
        >
          <option value="">
            {manual !== undefined
              ? "Restaurar automático"
              : value !== null && value !== ""
                ? String(value)
                : "Automático"}
          </option>
          {field.options?.map((opt) => (
            <option key={opt} value={opt}>
              {opt}
            </option>
          ))}
        </Select>
      ) : (
        <Input
          className={input + " placeholder:text-[var(--ink-muted)]"}
          id={id}
          type={field.kind}
          min={field.low}
          max={field.high}
          step={field.integer ? 1 : "any"}
          value={String(manual ?? "")}
          maxLength={160}
          placeholder={
            value == null || value === "" ? "A informar" : String(value)
          }
          onChange={(e) =>
            set(
              e.target.value === ""
                ? undefined
                : field.kind === "number"
                  ? e.target.valueAsNumber
                  : e.target.value,
            )
          }
        />
      )}
    </div>
  );
}

export function BomEditor(
  props: Props & { s: QuickSizingResponse; inverters: EquipmentDocument[] },
) {
  const { section, library, bom, config, update, s, inverters } = props;
  const [full, setFull] = useState(false);
  const v = bom.values;
  const groups = new Map<string, [string, Field][]>();
  const fields = Object.entries(library.fields).filter(
    ([, f]) => f.section === section,
  );
  for (const pair of fields) {
    const [, f] = pair;
    if ((!full && !f.quick) || (f.when && v[f.when[0]] !== f.when[1])) continue;
    if (!groups.has(f.group)) groups.set(f.group, []);
    groups.get(f.group)!.push(pair);
  }
  const lines = bom.items.filter((item) => item.section === section);
  function reset() {
    const values = { ...config.values },
      edits = { ...config.lines };
    for (const [name] of fields) delete values[name];
    for (const line of lines) {
      const edit = edits[line.chave];
      if (edit && !edit.catalogo && "preco_unitario" in edit)
        edits[line.chave] = { preco_unitario: edit.preco_unitario };
      else delete edits[line.chave];
    }
    update({
      ...config,
      values,
      lines: edits,

      ...(section === 2 ? { inverters: [] } : {}),
    });
  }
  const fleet = config.inverters || [];
  const Icon = icons[section - 1];
  const manual = fields.some(([k]) => config.values?.[k] !== undefined);
  return (
    <div className="space-y-4" id="bom-section">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Icon className="size-4 shrink-0 text-[var(--amber-600)]" aria-hidden="true" />
          <h3 className="text-sm font-bold text-[var(--ink)]">
            {sections[section - 1]}
          </h3>
        </div>
        <div className="inline-flex rounded-lg bg-[var(--surface-subtle)] p-1">
          {["Modo rápido", "Modo completo"].map((mode, i) => (
            <button
              key={mode}
              aria-pressed={full === !!i}
              type="button"
              onClick={() => setFull(!!i)}
              className={`cursor-pointer rounded-md px-2.5 py-1.5 text-xs font-semibold ${full === !!i ? "bg-[var(--surface)] text-[var(--ink)] shadow-sm" : "text-[var(--ink-muted)]"}`}
            >
              {mode}
            </button>
          ))}
        </div>
      </div>
      {section === 4 && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <button
            type="button"
            className={`cursor-pointer rounded-lg border px-3 py-2 ${!manual ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]" : "border-[var(--border)]"}`}
            onClick={reset}
          >
            Recomendado automaticamente
          </button>
          <button
            type="button"
            className={`cursor-pointer rounded-lg border px-3 py-2 ${manual ? "border-[var(--warning-border)] bg-[var(--warning-bg)]" : "border-[var(--border)]"}`}
            onClick={() => {
              setFull(true);
              update({
                ...config,
                values: { ...config.values, breaker: Number(v.breaker) },
              });
            }}
          >
            Seleção manual
          </button>
        </div>
      )}
      {[...groups.entries()].map(([title, pairs]) => (
        <fieldset
          key={title}
          className="min-w-0 space-y-3 border-t border-[var(--border)] pt-2"
        >
          <legend className="pr-3 text-xs font-bold text-[var(--ink)]">
            {title}
          </legend>
          <div className={grid}>
            {pairs.map(([name, field]) => (
              <Parameter
                key={name}
                name={name}
                field={field}
                config={config}
                value={v[name]}
                set={(val) => {
                  const values = { ...config.values };
                  if (val === undefined) delete values[name];
                  else values[name] = val;
                  update({ ...config, values });
                }}
              />
            ))}
          </div>
        </fieldset>
      ))}
      {section === 2 && (
        <div className="space-y-2">
          <Select
            aria-label="Adicionar inversor diferente"
            className={input}
            value=""
            onChange={(e) =>
              update({
                ...config,
                inverters: [
                  ...fleet,
                  { doc_id: e.target.value, modules: 1, units: 1 },
                ],
              })
            }
          >
            <option value="">Adicionar outro modelo ao arranjo</option>
            {inverters
              .filter(
                (d) =>
                  !library.archived?.includes(`inverter:${d.id}`) &&
                  d.id !== s.selected_inverter_doc_id &&
                  !fleet.some((f) => f.doc_id === d.id),
              )
              .map((d) => (
                <option key={d.id} value={d.id}>
                  {d.model_name}
                </option>
              ))}
          </Select>
          {fleet.map((f, i) => (
            <div
              key={f.doc_id}
              className="flex flex-wrap items-end gap-2 rounded-lg bg-[var(--surface-subtle)] p-3 text-xs"
            >
              <strong className="w-full">
                {inverters.find((x) => x.id === f.doc_id)?.model_name}
              </strong>
              {(["units", "modules"] as const).map((k) => (
                <label key={k} className={label}>
                  {k === "units" ? "Inversores" : "Módulos alocados"}
                  <Input
                    type="number"
                    min="1"
                    className="h-9 w-24"
                    value={f[k]}
                    onChange={(e) =>
                      update({
                        ...config,
                        inverters: fleet.map((x, j) =>
                          i === j ? { ...x, [k]: Number(e.target.value) } : x,
                        ),
                      })
                    }
                  />
                </label>
              ))}
              <Button
                size="sm"
                variant="outline"
                onClick={() =>
                  update({
                    ...config,
                    inverters: fleet.filter((_, j) => j !== i),
                  })
                }
              >
                Remover
              </Button>
            </div>
          ))}
        </div>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[var(--surface-subtle)] p-3 text-xs leading-relaxed text-[var(--ink-muted)]">
        <div className="min-w-0 flex-1 basis-56">
          {section === 1 && (
            <>
              Área {num(s.estimated_roof_area_m2, 2)} m² ·{" "}
              {v.weight
                ? String(v.weight) + " kg por módulo"
                : "Peso a informar"}
            </>
          )}
          {section === 2 && (
            <>
              Portarias INMETRO 140/2022 e 515/2023 · {v.inmetro} ·{" "}
              {s.string_configuration}
            </>
          )}
          {section === 3 && (
            <>
              Área {num(s.estimated_roof_area_m2, 2)} m² · Carga dos módulos{" "}
              {v.load ? num(Number(v.load), 2) : "—"} kg/m² ·{" "}
              {num(s.estimated_monthly_generation_kwh, 1)} kWh/mês
              <br />
              Estimativa geométrica de incidência direta. Confira vãos e
              fixações no projeto estrutural.
            </>
          )}
          {section === 4 && (
            <>
              Corrente CA {s.nominal_ac_current_a} A · Projeto{" "}
              {s.design_ac_current_a} A · Iz {v.ac_corrected} A ·{" "}
              {v.max_parallel} string(s) em paralelo por MPPT ·{" "}
              {s.breaker_specification}
            </>
          )}
          {section === 5 && (
            <>
              Queda CC {s.dc_voltage_drop_percent}% · Iz {v.dc_corrected} A
              <br />
              CA até QGBT {v.drop_ac}% + padrão {v.drop_feed}% · Total{" "}
              {s.voltage_drop_percent}% · Iz {v.ac_corrected} A
            </>
          )}
          {section === 6 && (
            <>
              NBR 17193 · {v.fire} · Verifique a ficha, o projeto de incêndio e
              as instruções locais.
            </>
          )}
          {section === 7 && (
            <>
              {v.energy ? String(v.energy) + " kWh · " : ""}
              {v.zero ? "Grid Zero inclui Smart Meter e TCs. " : ""}
              {v.link ? s.utility_company : "Regras desvinculadas"}{" "}
              {v.utility_note}
            </>
          )}
          {section === 8 && (
            <>
              BDI e margem sucessivos sobre custo, impostos sobre venda e
              desconto. A condição à vista é separada na proposta.
            </>
          )}
        </div>
        <button
          type="button"
          className="flex cursor-pointer items-center gap-1.5 text-left font-semibold text-[var(--ink)] hover:underline"
          onClick={reset}
        >
          <RotateCcw className="size-3.5 shrink-0" aria-hidden="true" />
          Restaurar recomendação normativa
        </button>
      </div>
      <Materials {...props} />
    </div>
  );
}

function Materials({
  section,
  library,
  bom,
  config,
  update,
  reload,
  notify,
  pending,
}: Props) {
  const lines = bom.items.filter((item) => item.section === section);
  const [busy, setBusy] = useState(false);
  const extras = library.catalog.filter(
    (i) =>
      i.subcategoria === "extra" &&
      i.categoria === library.categories[Math.max(0, section - 2)] &&
      !config.extras?.includes(i.chave),
  );
  function edit(key: string, change: Edit) {
    update({
      ...config,
      lines: { ...config.lines, [key]: { ...config.lines?.[key], ...change } },
    });
  }
  async function publish() {
    setBusy(true);
    try {
      const existing = new Map(library.catalog.map((row) => [row.chave, row]));
      const rows = lines.map((line) => {
        const key = config.lines?.[line.chave]?.catalogo || line.chave;
        const l = existing.get(key) ?? line;
        return {
          chave: key,
          categoria: l.categoria,
          subcategoria: l.subcategoria,
          modelo: l.modelo,
          fabricante: l.fabricante,
          unidade: l.unidade,
          preco_unitario: line.preco_unitario,
          codigo_sku: l.codigo_sku,
          especificacoes_json: line.section <= 2 ? {} : l.especificacoes_json,
        };
      });
      await saveMaterials(rows);
      await reload();
      notify("Preços da seção salvos no catálogo da empresa.");
    } catch (err) {
      notify(String(err), true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-sm font-bold">
          Materiais e preços{" "}
          <span className="font-normal text-[var(--ink-muted)]">({lines.length})</span>
        </h4>
        <Button
          variant="outline"
          size="sm"
          disabled={library.can_edit === false || !lines.length || busy || pending}
          className="text-xs"
          onClick={publish}
        >
          Salvar preços da seção na empresa
        </Button>
      </div>
      <p className="text-xs text-[var(--ink-muted)]">
        Preço de referência editável. Itens desmarcados ficam fora do valor da
        proposta.
      </p>
      <div className="divide-y divide-[var(--border)] rounded-xl border border-[var(--border)]">
        {lines.map((l) => {
          const e = config.lines?.[l.chave] || {};
          const choices = library.catalog.filter(
            (c) =>
              c.chave !== l.chave &&
              c.subcategoria === l.subcategoria &&
              c.unidade === l.unidade &&
              c.categoria === l.categoria,
          );
          return (
            <div
              key={l.chave}
              className="grid min-w-0 grid-cols-2 items-center gap-2 p-3 text-xs lg:grid-cols-[1fr_100px_155px_105px]"
            >
              <div className="col-span-2 min-w-0 lg:col-span-1">
                <label className="flex items-center gap-2 font-semibold">
                  <input
                    type="checkbox"
                    checked={e.incluir_na_proposta ?? l.incluir_na_proposta}
                    onChange={(ev) =>
                      edit(l.chave, { incluir_na_proposta: ev.target.checked })
                    }
                    className="size-4 shrink-0 accent-[var(--success)]"
                  />
                  {l.descricao}
                </label>
                {l.fabricante && (
                  <p className="ml-6 text-[11px] text-[var(--ink-muted)]">
                    {l.fabricante} {l.modelo !== l.descricao ? l.modelo : ""}
                  </p>
                )}
                {l.datasheet_url && (
                  <a
                    target="_blank"
                    rel="noreferrer"
                    className="ml-6 text-[var(--success-text)] underline"
                    href={resolveAssetUrl(l.datasheet_url) || undefined}
                  >
                    Datasheet PDF
                  </a>
                )}
                {l.subcategoria === "extra" || config.extras?.includes(l.chave) ? (
                  <button
                    className="ml-2 text-[var(--danger-text)]"
                    aria-label="Remover material"
                    onClick={() =>
                      update({
                        ...config,
                        extras: config.extras?.filter((k) => k !== l.chave),
                      })
                    }
                  >
                    <Trash2 className="size-4" aria-hidden="true" />
                  </button>
                ) : (
                  section > 2 &&
                  choices.length > 0 && (
                    <Select
                      className={input + " mt-1"}
                      value={e.catalogo || ""}
                      aria-label={"Modelo " + l.descricao}
                      onChange={(evt) =>
                        edit(l.chave, {
                          catalogo: evt.target.value || undefined,
                          preco_unitario: undefined,
                        })
                      }
                    >
                      <option value="">Especificação do projeto</option>
                      {choices.map((c) => (
                        <option key={c.chave} value={c.chave}>
                          {c.fabricante} {c.modelo}
                        </option>
                      ))}
                    </Select>
                  )
                )}
              </div>
              <label className={label}>
                Qtd. ({l.unidade})
                <Input
                  type="number"
                  min="0"
                  disabled={section < 3 && l.subcategoria !== "extra"}
                  className={input + " placeholder:text-[var(--ink-muted)]"}
                  value={e.quantidade ?? ""}
                  placeholder={String(l.quantidade)}
                  onChange={(ev) =>
                    edit(l.chave, {
                      quantidade: ev.target.value
                        ? Number(ev.target.value)
                        : undefined,
                    })
                  }
                />
              </label>
              <label className={label}>
                Unitário (R$)
                <Input
                  type="number"
                  step="0.0001"
                  min="0"
                  aria-label={"Preço " + l.descricao}
                  className={input + " px-2 text-[11px] sm:text-xs"}
                  placeholder="Não precificado"
                  value={
                    (e.preco_unitario !== undefined
                      ? e.preco_unitario
                      : l.preco_unitario) ?? ""
                  }
                  onChange={(ev) =>
                    edit(l.chave, {
                      preco_unitario: ev.target.value
                        ? Number(ev.target.value)
                        : null,
                    })
                  }
                />
              </label>
              <b className="col-span-2 text-right lg:col-span-1">
                {!l.incluir_na_proposta
                  ? "Excluído"
                  : l.subtotal == null
                    ? "—"
                    : money(l.subtotal)}
              </b>
            </div>
          );
        })}
      </div>
      {extras.length > 0 && (
        <Select
          className={input}
          aria-label="Adicionar do catálogo"
          value=""
          onChange={(e) =>
            update({
              ...config,
              extras: [...(config.extras || []), e.target.value],
            })
          }
        >
          <option value="">Adicionar do catálogo da empresa</option>
          {extras.map((i) => (
            <option key={i.chave} value={i.chave}>
              {i.categoria} · {i.modelo}
            </option>
          ))}
        </Select>
      )}
    </div>
  );
}

export function NewMaterial({
  section,
  library,
  bom,
  config,
  update,
  reload,
  notify,
  close,
}: Props & { close: () => void }) {
  const [target, setTarget] = useState("");
  const [busy, setBusy] = useState(false);
  const lines = bom.items.filter(
    (l) => l.section === section && section > 2 && l.subcategoria !== "extra",
  );
  const line = lines.find((l) => l.chave === target);
  return (
    <form
      className="space-y-3 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)]/45 p-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const get = (name: string) => String(data.get(name) || "").trim();
        const pdf = data.get("pdf") as File;
        const item: Material = {
          chave: "item:" + crypto.randomUUID(),
          categoria:
            line?.categoria || library.categories[Math.max(0, section - 2)],
          subcategoria: line?.subcategoria || "extra",
          modelo: get("modelo"),
          fabricante: get("fabricante"),
          unidade: line?.unidade || get("unidade"),
          codigo_sku: get("sku") || null,
          preco_unitario: get("preco") ? Number(get("preco")) : null,
          especificacoes_json: line?.especificacoes_json,
        };
        setBusy(true);
        try {
          await saveMaterials([item], pdf.size ? pdf : undefined);
          await reload();
          if (line)
            update({
              ...config,
              lines: {
                ...config.lines,
                [line.chave]: { catalogo: item.chave },
              },
            });
          else
            update({
              ...config,
              extras: [...(config.extras || []), item.chave],
            });
          close();
          notify("Componente cadastrado no catálogo da empresa.");
        } catch (err) {
          notify(String(err), true);
        } finally {
          setBusy(false);
        }
      }}
    >
      <h4 className="text-sm font-bold">
        Novo componente · {library.categories[Math.max(0, section - 2)]}
      </h4>
      <div className={grid}>
        <label className={label}>
          Aplicar como
          <Select
            value={target}
            className={input}
            onChange={(e) => setTarget(e.target.value)}
          >
            <option value="">Item adicional</option>
            {lines.map((l) => (
              <option value={l.chave} key={l.chave}>
                {l.descricao}
              </option>
            ))}
          </Select>
        </label>
        <label className={label}>
          Fabricante
          <Input className={input} name="fabricante" />
        </label>
        <label className={label}>
          Modelo ou descrição
          <Input required className={input} name="modelo" />
        </label>
        <label className={label}>
          Unidade
          <Select
            key={target}
            className={input}
            name="unidade"
            disabled={!!line}
            defaultValue={line?.unidade}
          >
            {["un", "m", "kit", "vb", "kg", "h", "Wp", "kWp"].map((u) => (
              <option key={u}>{u}</option>
            ))}
          </Select>
        </label>
        <label className={label}>
          Valor unitário (R$)
          <Input
            className={input}
            name="preco"
            type="number"
            min="0"
            step="0.0001"
            placeholder="Não precificado"
          />
        </label>
        <label className={label}>
          SKU opcional
          <Input className={input} name="sku" />
        </label>
        <label className={label}>
          Datasheet PDF
          <input
            type="file"
            accept="application/pdf"
            name="pdf"
            className="w-full"
          />
        </label>
      </div>
      {line && (
        <p className="text-xs">
          O cadastro usará as especificações técnicas selecionadas nesta seção.
          Confira a ficha antes de salvar.
        </p>
      )}
      <Button size="sm" disabled={busy}>
        Salvar e selecionar
      </Button>
    </form>
  );
}
