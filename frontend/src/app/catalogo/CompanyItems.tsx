import { useState } from "react";
import { Plus, Star, Pencil, Archive, RotateCcw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ConfirmDialog } from "@/components/ui/dialog";
import { catalogRequest, filterItems, priceValue, type Actions, type Item } from "@/lib/companyCatalog";
import { ItemForm } from "./ItemForm";

const pageSize = 12;
export function CompanyItems(props: Actions & { global?: boolean; navigate: (n: number) => void }) {
  const { data, busy, run, global, navigate } = props;
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [order, setOrder] = useState("favoritos");
  const [archived, setArchived] = useState(false);
  const [page, setPage] = useState(0);
  const [changes, setChanges] = useState<Record<string, string>>({});
  const [editing, edit] = useState<Item | null>();
  const [deleting, remove] = useState<Item>();
  const dirty = Object.keys(changes).length;
  const list = filterItems(
    data.items.filter((i) => (global ? !i.proprio : (!!i.id || i.proprio) && i.ativo !== archived)),
    search,
    category,
    order,
  );
  const pages = Math.ceil(list.length / pageSize);
  const current = Math.max(0, Math.min(page, pages - 1));
  const rows = list.slice(current * pageSize, (current + 1) * pageSize);
  const price = (item: Item) => changes[item.id ?? ""] ?? String(item.preco_unitario ?? "").replace(".", ",");
  const missing = list.filter((i) => !price(i).trim()).length;
  const canEdit = data.can_edit && !global;
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold">{global ? "Biblioteca global" : "Meus itens e preços"}</h2>
          <p className="text-xs text-[var(--ink-muted)]">
            {global
              ? "Adicione os modelos que usa e defina seu próprio preço."
              : "Deixe em branco se ainda não houver preço. Zero indica um item sem custo."}
          </p>
        </div>
        {canEdit && (
          <Button onClick={() => edit(null)} disabled={busy || !!dirty}>
            <Plus aria-hidden="true" />
            Novo item
          </Button>
        )}
      </div>
      <div className="grid items-center gap-2 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_180px_auto]">
        <Input
          type="search"
          aria-label="Buscar itens"
          placeholder="Modelo, fabricante ou SKU"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(0);
          }}
        />
        <Select
          aria-label="Filtrar por categoria"
          value={category}
          onChange={(e) => {
            setCategory(e.target.value);
            setPage(0);
          }}
        >
          <option value="">Todas as categorias</option>
          {data.categories.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </Select>
        <Select
          aria-label="Ordenar itens"
          value={order}
          onChange={(e) => {
            setOrder(e.target.value);
            setPage(0);
          }}
        >
          <option value="favoritos">Favoritos primeiro</option>
          <option value="nome">Modelo A–Z</option>
          <option value="faltam">Sem preço primeiro</option>
          <option value="preco">Menor preço</option>
        </Select>
        {!global && (
          <Button
            variant={archived ? "navy" : "outline"}
            aria-pressed={archived}
            onClick={() => {
              setArchived(!archived);
              setPage(0);
            }}
          >
            <Archive aria-hidden="true" />
            Arquivados
          </Button>
        )}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p role="status">
          {list.length} {list.length === 1 ? "item" : "itens"} ·{" "}
          <strong className="text-[var(--amber-700)]">{missing} sem preço</strong>
        </p>
        {canEdit && (
          <div className="flex gap-2">
            {!!dirty && (
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => setChanges({})}>
                Descartar
              </Button>
            )}
            <Button
              variant="navy"
              size="sm"
              disabled={!dirty || busy}
              onClick={() =>
                void run(
                  () =>
                    catalogRequest(
                      "catalogo/precos",
                      "PUT",
                      Object.entries(changes).map(([id, t]) => ({ id, preco_unitario: priceValue(t) })),
                    ),
                  "Preços atualizados. Os kits e projetos salvos mantêm seus valores.",
                ).then((ok) => {
                  if (ok) setChanges({});
                })
              }
            >
              Salvar preços {dirty ? `(${dirty})` : ""}
            </Button>
          </div>
        )}
      </div>
      {!rows.length ? (
        <div className="rounded-xl border border-dashed border-[var(--line)] p-8 text-center">
          {category || search || archived ? (
            "Nenhum item para estes filtros."
          ) : global ? (
            "Nenhuma referência global disponível."
          ) : (
            <>
              <p>Adicione um modelo da biblioteca ou cadastre um item próprio.</p>
              <Button className="mt-3" variant="outline" onClick={() => navigate(2)}>
                Ver biblioteca global
              </Button>
            </>
          )}
        </div>
      ) : (
        <ul className="divide-y divide-[var(--border)] rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          {rows.map((i) => (
            <li
              key={i.chave}
              className="grid grid-cols-[1fr_auto] items-center gap-3 p-4 md:grid-cols-[minmax(0,1fr)_150px_auto]"
            >
              <div className="col-span-2 min-w-0 space-y-1 [overflow-wrap:anywhere] md:col-span-1">
                <p className="font-semibold">
                  {i.favorito && (
                    <Star role="img" className="mr-1 inline size-4 fill-[var(--amber-500)]" aria-label="Favorito" />
                  )}
                  {i.fabricante} {i.modelo}
                </p>
                <p className="text-xs text-[var(--ink-muted)]">
                  {i.categoria} · {i.unidade}
                  {i.codigo_sku && " · " + i.codigo_sku}
                </p>
                <span className="inline-block rounded-md bg-[var(--surface-subtle)] px-2 py-1 text-xs">
                  {i.proprio
                    ? "Item próprio"
                    : i.preco_unitario === null
                      ? "Global sem preço próprio"
                      : "Global com preço da empresa"}
                </span>
              </div>
              {global || !i.id ? (
                <div className="col-span-2 flex items-center justify-end md:col-span-2">
                  {i.id ? (
                    <Button variant="ghost" size="sm" onClick={() => navigate(1)}>
                      {i.ativo ? "Na empresa" : "Arquivado"} →
                    </Button>
                  ) : (
                    data.can_edit && (
                      <Button
                        disabled={busy}
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          void run(
                            () => catalogRequest("catalogo/vinculos", "POST", { chave: i.chave }),
                            "Referência adicionada. Defina o valor em Meus itens e preços.",
                          )
                        }
                      >
                        <Plus aria-hidden="true" />
                        Adicionar à empresa
                      </Button>
                    )
                  )}
                </div>
              ) : (
                <>
                  <label className="text-xs">
                    R$ / {i.unidade}
                    <Input
                      inputMode="decimal"
                      aria-label={"Preço de " + i.modelo}
                      value={price(i)}
                      disabled={busy || !canEdit || archived}
                      placeholder="Sem preço"
                      onChange={(e) => setChanges({ ...changes, [i.id!]: e.target.value })}
                    />
                  </label>
                  {canEdit && (
                    <div className="flex flex-wrap justify-end">
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={"Editar " + i.modelo}
                        title="Editar"
                        disabled={busy || !!dirty}
                        onClick={() => edit(i)}
                      >
                        <Pencil aria-hidden="true" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        title={archived ? "Reativar" : "Arquivar"}
                        aria-label={(archived ? "Reativar " : "Arquivar ") + i.modelo}
                        disabled={busy || !!dirty}
                        onClick={() =>
                          void run(
                            () => catalogRequest("catalogo/itens/" + i.id, "PATCH", { ativo: archived }),
                            archived ? "Item reativado." : "Item arquivado.",
                          )
                        }
                      >
                        {archived ? <RotateCcw aria-hidden="true" /> : <Archive aria-hidden="true" />}
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={"Excluir " + i.modelo}
                        title="Excluir"
                        disabled={busy || !!dirty}
                        onClick={() => remove(i)}
                      >
                        <Trash2 aria-hidden="true" />
                      </Button>
                    </div>
                  )}
                </>
              )}
            </li>
          ))}
        </ul>
      )}
      {pages > 1 && (
        <div className="flex items-center justify-center gap-3">
          <Button variant="outline" disabled={!current} onClick={() => setPage(current - 1)}>
            Anterior
          </Button>
          {current + 1} de {pages}
          <Button variant="outline" disabled={current + 1 === pages} onClick={() => setPage(current + 1)}>
            Próxima
          </Button>
        </div>
      )}
      {editing !== undefined && (
        <ItemForm {...props} item={editing ?? undefined} close={() => edit(undefined)} />
      )}
      {deleting && (
        <ConfirmDialog
          open
          destructive
          title="Excluir item?"
          description={`${deleting.modelo} será removido da empresa. Para itens em uso, escolha Arquivar.`}
          onOpenChange={() => remove(undefined)}
          confirmLabel="Excluir"
          loading={busy}
          onConfirm={() => {
            void run(() => catalogRequest("catalogo/itens/" + deleting.id, "DELETE"), "Item excluído.");
            remove(undefined);
          }}
        />
      )}
    </section>
  );
}
