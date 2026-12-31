"use client";

import { useEffect, useRef, useState } from "react";
import { KitPicker, matchesSearch } from "./KitPicker";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Boxes,
  CheckCircle2,
  Cpu,
  ExternalLink,
  Grid2x2,
  House,
  Loader2,
  Pencil,
  Plus,
  Search,
  Star,
  Trash2,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/components/auth/AuthProvider";
import { catalogRequest } from "@/lib/companyCatalog";
import { kitApi } from "@/lib/api";
import type { QuickSizingResponse } from "@/lib/types";
import type { Configuration, SolarKit } from "@/lib/bom";
import {
  formatCurrencyBRL as money,
  formatKwpBR,
  formatNumberBR as num,
} from "@/lib/formatters";

type Draft = {
  project_id: string;
  target: number;
  connection: string;
  presets: (close: () => void) => React.ReactNode;
  config?: Configuration;
  current: QuickSizingResponse;
  blocked: boolean;
  pending: boolean;
  dirty: boolean;
  initialKit?: string | null;
  load: (sizing: QuickSizingResponse, name: string) => void;
};
type Action =
  { mode: "create" } | { mode: "edit" | "use" | "delete"; kit: SolarKit };
type Choices = Awaited<ReturnType<typeof kitApi.projects>>;

export function KitDetails({ kit }: { kit: SolarKit }) {
  const s = kit.resumo;
  return (
    <div className="space-y-2 text-xs leading-relaxed text-[var(--ink-muted)]">
      <div className="flex flex-wrap items-center gap-2 font-semibold">
        <span className="rounded-md bg-[var(--navy-950)] px-2 py-1 font-mono text-[var(--surface)]">
          {formatKwpBR(s.kwp)} kWp
        </span>
        <span>
          {num(s.kw, 2)} kW CA{s.tensao ? ` · ${s.tensao} V` : ""}
        </span>
        {s.bateria && (
          <span className="rounded-md bg-[var(--success-bg)] px-2 py-1 text-[var(--success-text)]">
            Com bateria
          </span>
        )}
      </div>
      <div className="flex gap-2">
        <Grid2x2 className="mt-0.5 size-4 shrink-0 text-[var(--amber-700)]" aria-hidden="true" />
        {s.modulos} × {s.modulo}
      </div>
      {s.inversores.map((inv, i) => (
        <div key={i} className="flex gap-2">
          <Cpu className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          {inv.quantidade} × {inv.modelo}
        </div>
      ))}
      <div className="flex gap-2">
        <House className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        {s.estrutura}
      </div>
      <p>
        {s.arranjo} · {s.itens} itens
      </p>
      <div className="flex flex-wrap items-center justify-between gap-1 rounded-lg bg-[var(--surface-subtle)] px-3 py-2">
        <span>Custo salvo</span>
        <strong className="font-sans tabular-nums text-[var(--ink)]">
          {s.sem_preco === s.itens ? "Não precificado" : money(s.custo)}
        </strong>
        {s.sem_preco > 0 && (
          <span className="w-full text-[var(--amber-700)]">
            {s.sem_preco} de {s.itens} itens sem preço
          </span>
        )}
      </div>
    </div>
  );
}

export function KitCatalog({
  draft,
  close,
}: {
  draft?: Draft;
  close?: () => void;
}) {
  const router = useRouter();
  const { user } = useAuth();
  const canEdit = user?.role === "owner" || user?.role === "admin";
  const [kits, setKits] = useState<SolarKit[]>();
  const [projects, setProjects] = useState<Choices>([]);
  const [search, setSearch] = useState("");
  const [patterns, setPatterns] = useState(false);
  const [favorites, setFavorites] = useState(false);
  const [action, setAction] = useState<Action>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [retry, setRetry] = useState(0);
  const top = useRef<HTMLDivElement>(null);
  const initialId = draft?.initialKit;
  const inProject = !!draft;
  const target = draft?.target;
  const connection = draft?.connection;
  useEffect(() => {
    let active = true;
    Promise.all([
      kitApi.list(target, connection),
      inProject ? Promise.resolve([]) : kitApi.projects(),
    ])
      .then(([items, choices]) => {
        if (!active) return;
        setKits(items);
        setProjects(choices);
        if (initialId && retry === 0) {
          const kit = items.find((item) => item.id === initialId);
          if (kit) setAction({ mode: "use", kit });
          else setError("O kit selecionado não está mais disponível.");
        }
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [inProject, initialId, retry, target, connection]);
  function select(next?: Action) {
    setAction(next);
    setError("");
    setNotice("");
    top.current?.scrollIntoView({ block: "start" });
  }
  async function run(fn: () => Promise<string>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const message = await fn();
      if (message) {
        setAction(undefined);
        setNotice(message);
        setKits(await kitApi.list(target, connection));
        top.current?.scrollIntoView({ block: "start" });
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Não foi possível acessar o catálogo.",
      );
    } finally {
      setBusy(false);
    }
  }
  const kit = action && "kit" in action ? action.kit : undefined;
  const using = action?.mode === "use";
  const deleting = action?.mode === "delete";
  const creating = action?.mode === "create";
  const matches = (kits ?? []).filter(
    (k) => (!favorites || k.favorito) && matchesSearch(k, search),
  );

  return (
    <div className="min-w-0 space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 text-[var(--ink)] [overflow-wrap:anywhere] sm:p-5">
      <div
        ref={top}
        className="flex flex-wrap items-start justify-between gap-3 scroll-mt-20"
      >
        <div className="min-w-0 flex-1">
          <h2 className="flex items-center gap-2 text-base font-bold">
            <Boxes className="size-5 shrink-0 text-[var(--amber-700)]" aria-hidden="true" />
            {draft ? "Configurações salvas" : "Catálogo de kits"}
          </h2>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            {draft
              ? "Carregue uma prévia e revise o resultado antes de aplicar."
              : "Equipamentos e dimensionamentos salvos pela sua empresa."}
          </p>
        </div>
        {close && (
          <Button
            aria-label="Fechar configurações"
            variant="ghost"
            size="icon"
            disabled={busy}
            onClick={close}
          >
            <X aria-hidden="true" />
          </Button>
        )}
        {canEdit && !action && !draft && (
          <Button
            size="sm"
            className="order-last h-9 w-full sm:order-none sm:w-auto"
            disabled={!kits || busy}
            onClick={() => select({ mode: "create" })}
          >
            <Plus aria-hidden="true" />
            Novo kit
          </Button>
        )}
      </div>
      {draft && !action && (
        <div className="grid grid-cols-2 gap-1 rounded-xl bg-[var(--surface-subtle)] p-1">
          {["Kits", "Padrões da empresa"].map((label, i) => (
            <button
              key={label}
              type="button"
              aria-pressed={patterns === !!i}
              className="cursor-pointer rounded-lg px-2 py-2.5 text-xs font-semibold text-[var(--ink-muted)] aria-pressed:bg-[var(--navy-950)] aria-pressed:text-[var(--surface)]"
              onClick={() => setPatterns(!!i)}
            >
              {label}
            </button>
          ))}
        </div>
      )}
      {draft && patterns && close ? (
        draft.presets(close)
      ) : (
        <>
          {error && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[var(--danger-bg)] p-3 text-sm text-[var(--danger-text)]"
            >
              {error}
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  select();
                  setRetry((r) => r + 1);
                }}
              >
                Atualizar lista
              </Button>
            </div>
          )}
          {notice && (
            <p
              role="status"
              className="flex items-center gap-2 rounded-lg bg-[var(--success-bg)] p-3 text-sm text-[var(--success-text)]"
            >
              <CheckCircle2 className="size-4" aria-hidden="true" />
              {notice}
            </p>
          )}
          {!kits && !error && (
            <Loader2 role="img"
              aria-label="Carregando kits"
              className="mx-auto my-8 size-6 animate-spin text-[var(--amber-700)]"
            />
          )}
          {kits &&
            (action ? (
              <form
                className="mx-auto max-w-xl space-y-4 text-sm"
                onSubmit={(e) => {
                  e.preventDefault();
                  const data = new FormData(e.currentTarget);
                  const project_id =
                    draft?.project_id ?? String(data.get("project_id") || "");
                  const origin = { project_id, config: draft?.config };
                  void run(async () => {
                    if (kit && deleting) {
                      await kitApi.remove(kit);
                      return "Kit excluído. Os projetos que o utilizaram foram preservados.";
                    }
                    if (kit && using) {
                      if (!draft) {
                        router.push(
                          `/projetos/${project_id}?tab=dimensionamento&kit=${kit.id}`,
                        );
                        return "";
                      }
                      const result = await catalogRequest<QuickSizingResponse>(
                        `kits/${kit.id}/simular`, "POST", {
                          project_id, versao: kit.versao, precos: data.get("precos"),
                          local: draft.dirty ? draft.config : undefined,
                        },
                      );
                      if (!result.bom) throw new Error("Prévia indisponível.");
                      const previous = draft.current;
                      if ((draft.dirty || previous.selected_module_doc_id !== result.selected_module_doc_id ||
                           previous.selected_inverter_doc_id !== result.selected_inverter_doc_id ||
                           previous.inverter_model !== result.inverter_model || previous.module_count !== result.module_count) &&
                          !window.confirm(
                            `Substituir a seleção na prévia?\nAtual · ${previous.module_count} × ${previous.module_model} e ${previous.inverter_model}\nKit · ${result.module_count} × ${result.module_model} e ${result.inverter_model}\nO projeto só muda ao aplicar.`,
                          )) return "";
                      draft.load(result, kit.nome);
                      close?.();
                      return "";
                    }
                    const fields = {
                      nome: String(data.get("nome")).trim(),
                      descricao: String(data.get("descricao")).trim(),
                      favorito: data.has("favorito"),
                    };
                    if (!fields.nome)
                      throw new Error("Informe um nome para o kit.");
                    if (kit)
                      await kitApi.edit(kit, {
                        ...fields,
                        origem: project_id ? origin : undefined,
                      });
                    else await kitApi.create({ ...fields, ...origin });
                    setFavorites(false);
                    setSearch("");
                    return kit
                      ? "Kit atualizado."
                      : "Kit salvo no catálogo da empresa.";
                  });
                }}
              >
                <h3 className="font-bold">
                  {creating
                    ? "Salvar novo kit"
                    : deleting
                      ? "Excluir kit"
                      : using
                        ? "Reutilizar kit"
                        : "Editar kit"}
                  {kit && ` · ${kit.nome}`}
                </h3>
                {kit && using && <KitDetails kit={kit} />}
                {kit && using && kit.alerta_ligacao && (
                  <p className="text-xs text-[var(--amber-700)]">{kit.alerta_ligacao}</p>
                )}
                {deleting ? (
                  <p className="rounded-lg bg-[var(--danger-bg)] p-3 text-[var(--danger-text)]">
                    A exclusão é permanente. Os projetos já dimensionados mantêm
                    seus equipamentos e valores.
                  </p>
                ) : using && draft ? (
                  <>
                    <label className="block space-y-1 font-semibold">
                      <span>Preços para a prévia</span>
                      {kit?.precos_divergentes && <span className="block text-[var(--warning-text)]">Preços diferentes do catálogo atual.</span>}
                      <Select name="precos" required defaultValue="">
                        <option value="" disabled>Escolha a fonte de preços</option>
                        <option value="kit">Manter os preços do kit</option>
                        <option value="catalogo">
                          Usar a tabela atual da empresa
                        </option>
                      </Select>
                    </label>
                    <p className="text-xs leading-relaxed text-[var(--ink-muted)]">
                      Na tabela atual, itens sem preço ficam pendentes. Confira
                      as distâncias, a instalação e os alertas antes de aplicar
                      no projeto.
                    </p>
                    {draft.dirty && (
                      <p className="rounded-lg bg-[var(--amber-bg)] p-3 text-[var(--warning-text)]">
                        A prévia substituirá as alterações não aplicadas nesta
                        aba.
                      </p>
                    )}
                  </>
                ) : (
                  !using && (
                    <>
                      <label className="block space-y-1 font-semibold">
                        <span>Nome do kit</span>
                        <Input
                          required
                          name="nome"
                          maxLength={100}
                          defaultValue={kit?.nome}
                          placeholder="Ex. Residencial cerâmico"
                        />
                      </label>
                      <label className="block space-y-1 font-semibold">
                        <span>Descrição opcional</span>
                        <Input
                          name="descricao"
                          maxLength={400}
                          defaultValue={kit?.descricao}
                          placeholder="Aplicação, montagem e observações"
                        />
                      </label>
                      <label className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          name="favorito"
                          defaultChecked={kit?.favorito}
                          className="size-4 accent-[var(--amber-600)]"
                        />
                        Marcar como favorito
                      </label>
                      {kit && !draft && projects.length > 0 && (
                        <label className="block space-y-1 text-xs font-semibold">
                          <span>Dimensionamento e preços</span>
                          <Select name="project_id" defaultValue="">
                            <option value="">Manter a composição do kit</option>
                            {projects.map((p) => (
                              <option key={p.id} value={p.id}>
                                Substituir por {p.code} · {p.client_name}
                              </option>
                            ))}
                          </Select>
                        </label>
                      )}
                      {creating && (
                        <p className="text-xs leading-relaxed text-[var(--ink-muted)]">
                          O kit guarda os equipamentos, as quantidades e os
                          preços. Evite dados pessoais no nome ou na descrição.
                        </p>
                      )}
                    </>
                  )
                )}
                {!draft && (creating || using) && (
                  <label className="block space-y-1 font-semibold">
                    <span>
                      {using ? "Projeto de destino" : "Projeto de origem"}
                    </span>
                    <Select required name="project_id" defaultValue="">
                      <option value="" disabled>
                        Selecione um projeto
                      </option>
                      {projects.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.code} · {p.client_name}
                        </option>
                      ))}
                    </Select>
                  </label>
                )}
                {!draft && using && kit && (
                  <Link
                    href={`/projetos/novo?kit=${kit.id}`}
                    className="block text-sm font-semibold text-[var(--success-text)] hover:underline"
                  >
                    Criar projeto com este kit →
                  </Link>
                )}
                <div className="flex flex-wrap justify-end gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => select()}
                    disabled={busy}
                  >
                    Cancelar
                  </Button>
                  <Button
                    type="submit"
                    disabled={
                      busy ||
                      (!draft && (creating || using) && !projects.length)
                    }
                    variant={deleting ? "destructive" : "default"}
                  >
                    {busy && <Loader2 className="animate-spin" aria-hidden="true" />}
                    {deleting
                      ? "Excluir definitivamente"
                      : using
                        ? draft
                          ? "Carregar na prévia"
                          : "Abrir projeto"
                        : creating
                          ? "Salvar kit"
                          : "Salvar alterações"}
                  </Button>
                </div>
              </form>
            ) : draft ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="max-w-sm text-xs text-[var(--ink-muted)]">
                    O kit guarda modelos, quantidades e preços. As condições são as da obra atual.
                  </p>
                  <Button
                    size="sm"
                    disabled={!canEdit || busy || draft.blocked}
                    onClick={() => select({ mode: "create" })}
                  >
                    <Plus aria-hidden="true" />
                    Salvar como kit
                  </Button>
                </div>
                {draft.blocked && (
                  <p className="text-xs text-[var(--amber-700)]">
                    Resolva os erros de dimensionamento para salvar a seleção.
                  </p>
                )}
                <KitPicker
                  kits={kits}
                  target={target}
                  connection={draft.connection}
                  inProject
                  onSelect={(kit) => select({ mode: "use", kit })}
                />
                <Link
                  href="/catalogo"
                  target="_blank"
                  rel="noopener"
                  className="inline-block text-xs font-semibold text-[var(--ink)] underline underline-offset-4"
                >
                  Gerenciar no Catálogo da Empresa{" "}
                  <ExternalLink aria-hidden className="ml-1 inline size-3.5" />
                </Link>
              </>
            ) : (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <div className="relative min-w-0 flex-1 basis-52">
                    <Search className="absolute left-3 top-3 size-4 text-[var(--ink-muted)]" aria-hidden="true" />
                    <Input
                      aria-label="Buscar kits"
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      placeholder="Kit, modelo ou kWp"
                      className="pl-9 text-xs"
                    />
                  </div>
                  <Button
                    variant={favorites ? "navy" : "outline"}
                    aria-pressed={favorites}
                    onClick={() => setFavorites(!favorites)}
                    size="sm"
                    className="h-10"
                  >
                    <Star
                      className={
                        favorites ? "fill-[var(--amber-500)] text-[var(--amber-500)]" : ""
                      }
                    aria-hidden="true" />
                    Favoritos
                  </Button>
                </div>
                {!matches.length ? (
                  <div className="rounded-xl border border-dashed border-[var(--line)] p-6 text-center">
                    <Boxes className="mx-auto mb-2 size-7 text-[var(--ink-muted)]" aria-hidden="true" />
                    <h3 className="font-semibold">
                      {kits.length
                        ? "Nenhum kit encontrado"
                        : "Seu catálogo está vazio"}
                    </h3>
                    <p className="mt-1 text-sm text-[var(--ink-muted)]">
                      {kits.length
                        ? "Revise a busca ou o filtro de favoritos."
                        : "Crie um kit a partir de um projeto ou salve a seleção na aba Equipamentos."}
                    </p>
                    {!draft && !projects.length && (
                      <Link
                        href="/projetos/novo"
                        className="mt-3 inline-block font-semibold"
                      >
                        Criar projeto →
                      </Link>
                    )}
                  </div>
                ) : (
                  <div className="grid gap-3 sm:grid-cols-2">
                    {matches.map((item) => (
                      <article
                        key={item.id}
                        className="flex min-w-0 flex-col gap-3 rounded-xl border border-[var(--border)] p-4"
                      >
                        <div className="flex items-start justify-between gap-1">
                          <div className="min-w-0">
                            <h3 className="font-bold">{item.nome}</h3>
                            {item.descricao && (
                              <p className="mt-1 text-xs leading-relaxed text-[var(--ink-muted)]">
                                {item.descricao}
                              </p>
                            )}
                          </div>
                          <Button
                            size="icon"
                            variant="ghost"
                            className="shrink-0"
                            aria-label={`Favorito · ${item.nome}`}
                            aria-pressed={item.favorito}
                            disabled={!canEdit || busy}
                            onClick={() =>
                              void run(async () => {
                                await kitApi.edit(item, {
                                  favorito: !item.favorito,
                                });
                                return item.favorito
                                  ? "Kit removido dos favoritos."
                                  : "Kit adicionado aos favoritos.";
                              })
                            }
                          >
                            <Star
                              className={
                                item.favorito
                                  ? "fill-[var(--amber-500)] text-[var(--amber-600)]"
                                  : ""
                              }
                            aria-hidden="true" />
                          </Button>
                        </div>
                        <KitDetails kit={item} />
                        <p className="text-xs text-[var(--ink-muted)]">
                          {item.projetos || 0}{" "}
                          {item.projetos === 1 ? "projeto" : "projetos"}
                        </p>
                        <div className="mt-auto flex flex-wrap items-center gap-1 border-t border-[var(--border)] pt-3">
                          <Button
                            variant="ghost"
                            size="icon"
                            disabled={!canEdit || busy}
                            onClick={() => select({ mode: "edit", kit: item })}
                            aria-label={`Editar · ${item.nome}`}
                            title="Editar kit"
                          >
                            <Pencil aria-hidden="true" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            disabled={!canEdit || busy}
                            onClick={() =>
                              select({ mode: "delete", kit: item })
                            }
                            aria-label={`Excluir · ${item.nome}`}
                            title="Excluir kit"
                          >
                            <Trash2 aria-hidden="true" />
                          </Button>
                          <Button
                            variant="navy"
                            className="ml-auto h-9"
                            size="sm"
                            disabled={busy}
                            onClick={() => select({ mode: "use", kit: item })}
                          >
                            Usar kit <ArrowRight className="text-[var(--amber-500)]" aria-hidden="true" />
                          </Button>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </>
            ))}
        </>
      )}
    </div>
  );
}

export function SavedConfigurations(props: Draft) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(!!props.initialKit);
  useEffect(() => {
    const node = dialog.current;
    if (!open || !node) return;
    node.showModal();
    return () => node.close();
  }, [open]);
  function close() {
    setOpen(false);
    if (props.initialKit) {
      const url = new URL(window.location.href);
      url.searchParams.delete("kit");
      window.history.replaceState(null, "", url);
    }
  }
  return (
    <>
      <Button
        variant="outline"
        size="sm"
        type="button"
        disabled={props.pending}
        onClick={() => setOpen(true)}
      >
        <Boxes aria-hidden="true" />
        Kits e configurações salvas
      </Button>
      {open && (
        <dialog
          ref={dialog}
          onCancel={close}
          aria-label="Configurações salvas"
          className="t-dialog surface-glass-dialog w-[min(95vw,48rem)] max-h-[90dvh] max-w-none overflow-y-auto"
        >
          <KitCatalog draft={props} close={close} />
        </dialog>
      )}
    </>
  );
}
