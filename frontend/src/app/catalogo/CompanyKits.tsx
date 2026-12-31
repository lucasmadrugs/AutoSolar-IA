import { useState } from "react";
import Link from "next/link";
import { ArrowRight, Boxes, Copy, Pencil, Plus, Star, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ConfirmDialog, Dialog, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { KitDetails } from "@/components/library/KitCatalog";
import { matchesSearch } from "@/components/library/KitPicker";
import { kitApi } from "@/lib/api";
import type { SolarKit, ComponentPrice } from "@/lib/bom";
import { catalogRequest, type Actions, type Item } from "@/lib/companyCatalog";
import { formatCurrencyBRL as money } from "@/lib/formatters";

type Edit = { kit?: SolarKit; duplicate?: boolean };
type Part = Omit<ComponentPrice, "quantidade"> & { quantidade: number | string };
const generation = (x: Item) => ["module", "inverter"].includes(x.subcategoria);

// Preço e quantidade em décimos de milésimo. Arredondamento por linha como no BOM.
export function subtotalCents(p: Part) {
  const scaled = (v: number) => BigInt(Math.round(v * 10000));
  return (scaled(Number(p.quantidade)) * scaled(p.preco_unitario ?? 0) + BigInt(500000)) / BigInt(1000000);
}

function KitForm({ kit, duplicate, close, run, busy, error, data }: Actions & Edit & { close: () => void }) {
  const [parts, setParts] = useState<Part[]>(kit?.resumo.composicao ?? []);
  const inventory = data.items.filter((x) => !!x.id);
  const item = (p: Part) => inventory.find((x) => x.id === p.id);
  const main = parts.find((p) => item(p)?.subcategoria === "inverter");
  const available = inventory.filter((x) => x.ativo && !parts.some((p) => p.id === x.id));
  const missing = parts.filter((p) => p.preco_unitario == null).length;
  const cents = parts.reduce((sum, p) => sum + subtotalCents(p), BigInt(0));
  const direct = !kit || !!kit.resumo.composicao;
  function change(index: number, fields: Partial<Part>) {
    setParts(parts.map((p, i) => (i === index ? { ...p, ...fields } : p)));
  }
  function picker(label: string, choices: Item[]) {
    return (
      <label>
        {label}
        <Select
          value=""
          onChange={(e) => {
            const row = choices.find((x) => x.id === e.target.value);
            if (row?.id)
              setParts([...parts, { id: row.id, preco_unitario: row.preco_unitario, quantidade: 1 }]);
          }}
        >
          <option value="" disabled>
            {choices.length ? "Selecionar item" : "Nenhum item disponível"}
          </option>
          {choices.map((x) => (
            <option key={x.chave} value={x.id!}>
              {x.favorito ? "★ " : ""}
              {x.fabricante} {x.modelo} · {x.unidade}
            </option>
          ))}
        </Select>
      </label>
    );
  }
  return (
    <Dialog
      open
      onOpenChange={close}
      ariaLabel="Composição do kit"
      className="w-[min(820px,94vw)] overflow-y-auto"
    >
      <DialogHeader onClose={close}>
        <DialogTitle>{duplicate ? "Duplicar kit" : kit ? "Editar kit" : "Montar kit"}</DialogTitle>
      </DialogHeader>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const fields = {
            nome: String(form.get("nome")),
            descricao: String(form.get("descricao")),
            favorito: form.has("favorito"),
          };
          const composicao = direct
            ? parts.map((p) => ({
                ...p,
                quantidade: Number(p.quantidade),
                modulos: p !== main && item(p)?.subcategoria === "inverter" ? p.modulos : null,
              }))
            : undefined;
          void run(async () => {
            const edit = kit && !duplicate;
            const result = await catalogRequest<SolarKit>(
              edit ? "kits/" + kit.id : "kits",
              edit ? "PATCH" : "POST",
              {
                ...fields,
                composicao,
                versao: edit || (!direct && duplicate) ? kit?.versao : undefined,
                id: !direct && duplicate ? kit?.id : undefined,
              },
            );
            return result;
          }, "Kit salvo. Confira os avisos na lista e valide as condições no projeto.").then((ok) => {
            if (ok) close();
          });
        }}
      >
        <div className="space-y-4 p-5 text-sm">
          <div className="grid gap-3 sm:grid-cols-2">
            <label>
              Nome
              <Input
                required
                maxLength={100}
                name="nome"
                placeholder="Ex. Residencial 5,55 kWp"
                defaultValue={duplicate ? kit?.nome + " (cópia)" : kit?.nome}
              />
            </label>
            <label>
              Descrição
              <Input name="descricao" maxLength={400} defaultValue={kit?.descricao} />
            </label>
          </div>
          <label className="flex items-center gap-2">
            <input type="checkbox" name="favorito" defaultChecked={kit?.favorito} />
            Favorito
          </label>
          <p className="text-xs text-[var(--ink-muted)]">
            Use apenas dados comerciais. A rede, o telhado, as distâncias e as proteções serão verificados no
            projeto.
          </p>
          {direct ? (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                {!parts.some((p) => item(p)?.subcategoria === "module") &&
                  picker(
                    "Módulo",
                    available.filter((x) => x.subcategoria === "module"),
                  )}
                {picker(
                  main ? "Outro inversor" : "Inversor",
                  available.filter((x) => x.subcategoria === "inverter"),
                )}
                {picker(
                  "Complementos",
                  available.filter((x) => !generation(x)),
                )}
              </div>
              {parts.map((part, index) => {
                const x = item(part);
                return (
                  <div
                    key={part.id}
                    className="flex flex-wrap items-end gap-2 rounded-xl bg-[var(--surface-subtle)] p-3 text-xs"
                  >
                    <strong className="min-w-0 basis-full self-center [overflow-wrap:anywhere] sm:flex-1">
                      {x?.modelo ?? "Item indisponível"}
                      {x && !x.ativo && " · Arquivado"}
                      {part === main && " · Principal"}
                    </strong>
                    {x?.subcategoria === "inverter" && part !== main && (
                      <label className="w-24">
                        Módulos
                        <Input
                          type="number"
                          min={1}
                          max={2000}
                          required
                          value={part.modulos ?? ""}
                          onChange={(e) => change(index, { modulos: Number(e.target.value) })}
                        />
                      </label>
                    )}
                    <label className="w-24">
                      Qtd. ({x?.unidade})
                      <Input
                        required
                        type="number"
                        max={1e8}
                        min={0.0001}
                        step="any"
                        value={part.quantidade}
                        onChange={(e) => change(index, { quantidade: e.target.value })}
                      />
                    </label>
                    <label className="w-32">
                      R$ por unidade
                      <Input
                        type="number"
                        min={0}
                        max={1e9}
                        step="0.0001"
                        placeholder="Sem preço"
                        value={part.preco_unitario ?? ""}
                        onChange={(e) =>
                          change(index, {
                            preco_unitario: e.target.value === "" ? null : Number(e.target.value),
                          })
                        }
                      />
                    </label>
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      aria-label={"Remover " + x?.modelo}
                      onClick={() => setParts(parts.filter((p) => part !== p))}
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  </div>
                );
              })}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    setParts(parts.map((p) => ({ ...p, preco_unitario: item(p)?.preco_unitario ?? null })))
                  }
                >
                  Usar preços atuais do catálogo
                </Button>
                <strong aria-live="polite">
                  {missing ? `Parcial · ${missing} sem preço` : "Total"} · {money(Number(cents) / 100)}
                </strong>
              </div>
            </>
          ) : (
            <KitDetails kit={kit} />
          )}
          {error && (
            <p role="alert" className="text-[var(--danger-text)]">
              {error}
            </p>
          )}
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={close}>
            Cancelar
          </Button>
          <Button
            loading={busy}
            disabled={direct && (!main || !parts.some((p) => item(p)?.subcategoria === "module"))}
          >
            Salvar kit
          </Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}

export function CompanyKits(props: Actions & { navigate: (n: number) => void }) {
  const { data, busy, run, navigate } = props;
  const [search, setSearch] = useState("");
  const [editing, edit] = useState<Edit>();
  const [deleting, remove] = useState<SolarKit>();
  const matches = data.kits.filter((k) => matchesSearch(k, search));
  const ready = ["module", "inverter"].every((role) =>
    data.items.some((i) => i.ativo && i.id && i.subcategoria === role),
  );
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="mr-auto text-lg font-bold">Meus kits</h2>
        <Input
          className="sm:max-w-xs"
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label="Buscar kits"
          placeholder="Buscar por nome, modelo ou kWp"
        />
        {data.can_edit && (
          <Button disabled={busy || !ready} onClick={() => edit({})}>
            <Plus aria-hidden="true" />
            Montar kit
          </Button>
        )}
      </div>
      {(!data.kits.length || !ready) && (
        <div className="rounded-2xl border border-dashed border-[var(--line)] bg-[var(--surface)] px-5 py-10 text-center">
          <Boxes className="mx-auto mb-4 size-10 text-[var(--amber-700)]" aria-hidden="true" />
          <h3 className="font-bold">
            {ready ? "Monte seu primeiro kit" : "Comece pelo módulo e pelo inversor"}
          </h3>
          <p className="mx-auto mt-2 max-w-lg text-[var(--ink-muted)]">
            Adicione os modelos que usa, preencha os preços em lote e combine os materiais em um kit.
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            <Button variant="navy" onClick={() => navigate(2)}>
              Ver biblioteca global
            </Button>
            <Button variant="outline" onClick={() => navigate(1)}>
              Meus itens e preços
            </Button>
          </div>
        </div>
      )}
      {data.kits.length > 0 && !matches.length && <p>Nenhum kit encontrado.</p>}
      <div className="grid gap-4 lg:grid-cols-2">
        {matches.map((k) => (
          <article
            key={k.id}
            className="flex min-w-0 flex-col gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 [overflow-wrap:anywhere]"
          >
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-base font-bold">{k.nome}</h3>
              <Button
                variant="ghost"
                size="icon"
                aria-label={"Favorito · " + k.nome}
                aria-pressed={k.favorito}
                disabled={!data.can_edit || busy}
                onClick={() =>
                  void run(() => kitApi.edit(k, { favorito: !k.favorito }), "Favoritos atualizados.")
                }
              >
                <Star className={k.favorito ? "fill-[var(--amber-500)]" : ""} aria-hidden="true" />
              </Button>
            </div>
            {k.descricao && <p>{k.descricao}</p>}
            <KitDetails kit={k} />
            {k.precos_divergentes && (
              <strong className="text-xs text-[var(--amber-700)]">Preços diferentes do catálogo atual</strong>
            )}
            {k.resumo.alertas?.map((text) => (
              <p key={text} className="text-xs text-[var(--warning-text)]">
                {text}
              </p>
            ))}
            <span className="text-xs text-[var(--ink-muted)]">
              Usado em {k.projetos ?? 0} {k.projetos === 1 ? "projeto" : "projetos"}
            </span>
            <div className="mt-auto flex flex-wrap items-center gap-1 border-t border-[var(--border)] pt-3">
              {data.can_edit && (
                <>
                  <Button variant="ghost" size="sm" disabled={busy} onClick={() => edit({ kit: k })}>
                    <Pencil aria-hidden="true" />
                    Editar
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={busy}
                    onClick={() => edit({ kit: k, duplicate: true })}
                  >
                    <Copy aria-hidden="true" />
                    Duplicar
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={"Excluir " + k.nome}
                    disabled={busy}
                    onClick={() => remove(k)}
                  >
                    <Trash2 aria-hidden="true" />
                  </Button>
                </>
              )}
              <Button asChild variant="navy" size="sm" className="ml-auto">
                <Link href={"/projetos/novo?kit=" + k.id}>
                  Novo projeto
                  <ArrowRight aria-hidden="true" />
                </Link>
              </Button>
            </div>
          </article>
        ))}
      </div>
      {editing && (
        <KitForm
          {...props}
          {...editing}
          close={() => {
            edit(undefined);
            setSearch("");
          }}
        />
      )}
      {deleting && (
        <ConfirmDialog
          open
          destructive
          title="Excluir kit?"
          description={`O kit “${deleting.nome}” será removido. Os projetos salvos serão mantidos.`}
          onOpenChange={() => remove(undefined)}
          confirmLabel="Excluir"
          loading={busy}
          onConfirm={() => {
            void run(() => kitApi.remove(deleting), "Kit excluído.");
            remove(undefined);
          }}
        />
      )}
    </section>
  );
}
