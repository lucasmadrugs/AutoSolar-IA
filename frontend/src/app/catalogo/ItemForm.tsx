import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  catalogRequest,
  functionsByCategory,
  priceValue,
  type Actions,
  type Item,
} from "@/lib/companyCatalog";

const units: Record<string, string> = {
  module: "un",
  inverter: "un",
  frame: "kit",
  cable_dc: "m",
  cable_ac: "m",
  conduit: "m",
  earth: "m",
  freight: "vb",
  design: "vb",
  labor: "vb",
  entrance: "vb",
  bep: "kit",
};

export function ItemForm({
  item,
  close,
  data,
  busy,
  run,
  error,
}: Actions & { item?: Item; close: () => void }) {
  const [category, setCategory] = useState(item?.categoria ?? data.categories[0]);
  const [role, setRole] = useState(item?.subcategoria ?? "module");
  const own = !item || item.proprio;
  const generation = ["module", "inverter"].includes(role);
  const params = own ? (data.parameters[role]?.split(" ") ?? []) : [];
  const options: Record<string, string> = { ...functionsByCategory[category], extra: "Complemento" };
  const [created, setCreated] = useState<{ id: string; chave: string }>();
  return (
    <Dialog
      open
      onOpenChange={close}
      ariaLabel="Cadastro de item"
      className="w-[min(720px,94vw)] overflow-y-auto"
    >
      <DialogHeader onClose={close}>
        <DialogTitle>{item ? "Editar item" : "Novo item"}</DialogTitle>
      </DialogHeader>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const read = (name: string) => String(form.get(name) || "").trim();
          void run(async () => {
            const specifics = Object.fromEntries(
              params
                .filter((k) => read(k))
                .map((k) => {
                  const field = data.fields[k],
                    value = read(k);
                  return [
                    k,
                    field.kind === "number" || typeof field.options?.[0] === "number" ? Number(value) : value,
                  ];
                }),
            );
            const id = item?.id || created?.id;
            const saved = await catalogRequest<{ id: string; chave: string }>(
              id ? "catalogo/itens/" + id : "catalogo/itens",
              id ? "PUT" : "POST",
              {
                categoria: category,
                subcategoria: role,
                modelo: read("modelo"),
                fabricante: read("fabricante"),
                unidade: item?.unidade || read("unidade") || units[role] || "un",
                codigo_sku: read("sku") || null,
                especificacoes_json: specifics,
                preco_unitario: priceValue(read("preco")),
                favorito: form.has("favorito"),
                observacao: read("observacao") || null,
                fornecedor: read("fornecedor") || null,
              },
            );
            setCreated(saved);
            const pdf = form.get("pdf");
            if (pdf instanceof File && pdf.size) {
              const body = new FormData();
              body.set("file", pdf);
              try {
                await catalogRequest("catalogo/" + saved.chave + "/pdf", "POST", body);
              } catch {
                throw new Error("Item salvo. Confira o PDF e salve novamente para concluir o anexo.");
              }
            }
          }, "Item salvo.").then((ok) => {
            if (ok) close();
          });
        }}
      >
        <div className="grid gap-4 p-5 text-sm sm:grid-cols-2">
          <label>
            Categoria
            <Select
              disabled={!!item || !!created}
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setRole(e.target.value === data.categories[0] ? "module" : "extra");
              }}
            >
              {data.categories.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </Select>
          </label>
          <label>
            Função
            <Select disabled={!!item || !!created} value={role} onChange={(e) => setRole(e.target.value)}>
              {!options[role] && <option value={role}>{role}</option>}
              {Object.entries(options).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </Select>
          </label>
          <label>
            Fabricante
            <Input
              name="fabricante"
              readOnly={!own}
              defaultValue={item?.fabricante}
              maxLength={generation ? 100 : 120}
            />
          </label>
          <label>
            Modelo ou descrição
            <Input
              required
              name="modelo"
              readOnly={!own}
              defaultValue={item?.modelo}
              maxLength={generation ? 180 : 260}
            />
          </label>
          <label>
            SKU
            <Input name="sku" defaultValue={item?.codigo_sku ?? ""} maxLength={120} />
          </label>
          <label>
            Unidade
            <Select
              key={role}
              name="unidade"
              disabled={!!item || role !== "extra"}
              defaultValue={item?.unidade || units[role] || "un"}
            >
              {["un", "m", "kit", "vb", "kg", "h", "Wp", "kWp"].map((u) => (
                <option key={u}>{u}</option>
              ))}
            </Select>
          </label>
          <label>
            Preço unitário (R$)
            <Input
              name="preco"
              inputMode="decimal"
              defaultValue={item?.preco_unitario ?? ""}
              placeholder="Sem preço"
            />
          </label>
          <label>
            Fornecedor
            <Input name="fornecedor" defaultValue={item?.fornecedor ?? ""} maxLength={120} />
          </label>
          <label className="sm:col-span-2">
            Observação
            <Input name="observacao" defaultValue={item?.observacao ?? ""} maxLength={400} />
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" name="favorito" defaultChecked={item?.favorito} />
            Favorito
          </label>
          {own ? (
            <label>
              Datasheet em PDF
              <Input name="pdf" type="file" accept="application/pdf" />
            </label>
          ) : (
            <p className="text-xs text-[var(--ink-muted)]">
              A ficha acompanha a biblioteca global. Seus preços e notas são privados.
            </p>
          )}
          {generation && own && (
            <p className="text-xs text-[var(--warning-text)] sm:col-span-2">
              O cadastro comercial não comprova registro. Confira datasheet e INMETRO antes do protocolo.
              Informe a potência para montar kits.
            </p>
          )}
          {params.map((k) => {
            const f = data.fields[k];
            const raw = item?.especificacoes_json?.[k === "voltage" ? "voltage_v" : k];
            const value = k === "phase" ? String(raw ?? "").replace(/ \d+V$/, "") : String(raw ?? "");
            return (
              <label key={role + k}>
                {f.label}
                {f.options ? (
                  <Select name={k} defaultValue={value}>
                    <option value="">A conferir</option>
                    {f.options.map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </Select>
                ) : (
                  <Input
                    name={k}
                    type="number"
                    defaultValue={value}
                    min={f.low}
                    max={f.high}
                    step={f.integer ? 1 : "any"}
                  />
                )}
              </label>
            );
          })}
        </div>
        {error && (
          <p role="alert" className="px-5 pb-3 text-[var(--danger-text)]">
            {error}
          </p>
        )}
        <DialogFooter>
          <Button type="button" variant="outline" onClick={close}>
            Cancelar
          </Button>
          <Button loading={busy}>Salvar item</Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}
