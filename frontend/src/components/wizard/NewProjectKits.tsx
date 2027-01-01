"use client";

import { useEffect, useMemo, useState } from "react";
import { ArrowLeftRight, Loader2 } from "lucide-react";

import { KitPicker } from "@/components/library/KitPicker";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { StatusAlert } from "@/components/ui/status-alert";
import { kitApi } from "@/lib/api";
import type { KitSelection, SolarKit } from "@/lib/bom";
import { formatKwpBR } from "@/lib/formatters";
import type { KitSite } from "@/lib/types";

type Query = { connection: string; target?: number };
type Request = { selection: KitSelection; site: KitSite };
type Result<Key, Data> = { key: Key; data?: Data; error?: string };

// A prévia só habilita a criação enquanto corresponde ao local, à versão e aos preços escolhidos.
export function useNewProjectKits(
  active: boolean,
  site: KitSite,
  initialKit: string | null,
  target?: number,
) {
  const [id, setId] = useState(initialKit);
  const [prices, setPrices] = useState<KitSelection["precos"] | "">("");
  const [retry, setRetry] = useState(0);
  const [list, setList] = useState<Result<Query, SolarKit[]>>();
  const [preview, setPreview] =
    useState<Result<Request, Awaited<ReturnType<typeof kitApi.preview>>>>();
  const query = useMemo(
    () => (active ? { connection: site.connection_type, target, retry } : null),
    [active, site.connection_type, target, retry],
  );
  useEffect(() => {
    if (!query) return;
    let current = true;
    kitApi
      .list(query.target, query.connection)
      .then((data) => {
        if (current) setList({ key: query, data });
      })
      .catch((e) => {
        if (current) setList({ key: query, error: e.message });
      });
    return () => {
      current = false;
    };
  }, [query]);
  const result = list?.key === query ? list : undefined;
  const kit = result?.data?.find((k) => k.id === id);
  const request = useMemo(
    () =>
      kit && prices
        ? {
            selection: { id: kit.id, versao: kit.versao, precos: prices },
            site,
          }
        : null,
    [kit, site, prices],
  );
  useEffect(() => {
    if (!request || request.site.installation_address.length < 5) return;
    let current = true;
    kitApi
      .preview(request.site, request.selection)
      .then((data) => {
        if (!data.bom || !data.revisao)
          throw new Error("Não foi possível calcular os materiais do kit.");
        if (current) setPreview({ key: request, data });
      })
      .catch((e) => {
        if (current) setPreview({ key: request, error: e.message });
      });
    return () => {
      current = false;
    };
  }, [request]);
  const response = preview?.key === request ? preview : undefined;
  const missingSite = !!request && site.installation_address.length < 5;
  const error =
    result?.error ||
    response?.error ||
    (id && result?.data && !kit
      ? "Este kit não está mais disponível. Escolha outro kit."
      : "");
  return {
    kit,
    kits: result?.data,
    prices,
    setPrices,
    target,
    connection: site.connection_type,
    error,
    reload: () => setRetry((n) => n + 1),
    choose: (item?: SolarKit) => {
      setId(item?.id ?? null);
      setPrices("");
    },
    missingSite,
    loading: active && (!result || (!!request && !response && !missingSite)),
    sizing: response?.data ?? null,
    selection:
      response?.data && request
        ? { ...request.selection, revisao: response.data.revisao }
        : undefined,
  };
}

export function NewProjectKits({
  state,
  editSite,
}: {
  state: ReturnType<typeof useNewProjectKits>;
  editSite: () => void;
}) {
  const { kit, kits, prices, setPrices, choose, error, target, connection } = state;
  return (
    <div className="space-y-3 text-xs [overflow-wrap:anywhere]">
      {error && (
        <StatusAlert
          severity="blocking"
          severityLabel="Erro"
          title="Não foi possível carregar os kits"
          description={error}
          action={
            <Button type="button" variant="outline" size="sm" className="min-h-10" onClick={state.reload}>
              Atualizar lista
            </Button>
          }
        />
      )}
      {!kits && !error && (
        <Loader2 role="img"
          aria-label="Carregando kits"
          className="mx-auto my-6 size-6 animate-spin text-[var(--amber-600)]"
        />
      )}
      {kit ? (
        <>
          <div className="space-y-2 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/65 p-4 text-[var(--ink-muted)]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <strong className="text-sm text-[var(--ink)]">{kit.nome}</strong>
              <Button variant="outline" type="button" size="sm" className="min-h-10" onClick={() => choose()}>
                <ArrowLeftRight aria-hidden="true" />
                Trocar kit
              </Button>
            </div>
            {kit.descricao && <p>{kit.descricao}</p>}
            <p className="font-semibold text-[var(--ink)]">
              <span className="font-mono">{formatKwpBR(kit.resumo.kwp)} kWp</span> ·{" "}
              {kit.resumo.tensao ? `${kit.resumo.tensao} V · ` : ""}{kit.resumo.estrutura}
              {kit.resumo.bateria && " · Bateria"}
            </p>
            {target && (
              <p>
                Estimativa pelo consumo · <span className="font-mono">{formatKwpBR(target)} kWp</span> ·{" "}
                {connection}
              </p>
            )}
            {kit.precos_divergentes && <p>Os preços deste kit diferem do catálogo atual.</p>}
            {kit.resumo.alertas?.map((message) => <p key={message} className="text-[var(--warning-text)]">{message}</p>)}
            {kit.alerta_ligacao && (
              <p className="font-medium text-[var(--warning-text)]">{kit.alerta_ligacao}</p>
            )}
          </div>
          <label className="block space-y-2 font-semibold text-[var(--ink)]">
            <span>Preços do projeto</span>
            <Select
              className="text-xs"
              value={prices}
              onChange={(e) => setPrices(e.target.value === "catalogo" ? "catalogo" : "kit")}
            >
              <option value="" disabled>Escolha a fonte de preços</option>
              <option value="kit">Manter os preços do kit</option>
              <option value="catalogo">Usar a tabela atual da empresa</option>
            </Select>
          </label>
          {state.missingSite && (
            <button
              type="button"
              onClick={editSite}
              className="app-focus rounded-[var(--radius-stamp)] font-semibold text-[var(--amber-700)] underline underline-offset-4"
            >
              Informe o endereço na etapa 1 para calcular a prévia.
            </button>
          )}
          <p className="leading-relaxed text-[var(--ink-muted)]">
            Revise a geração e os alertas. Ao criar o projeto, você poderá ajustar as distâncias, a
            estrutura e os materiais em Equipamentos.
          </p>
          <a
            className="app-focus block rounded-[var(--radius-stamp)] text-center font-semibold text-[var(--ink)] underline underline-offset-4 lg:hidden"
            href="#card-system-summary"
          >
            Ver resumo do sistema ↓
          </a>
        </>
      ) : (
        kits && (
          <KitPicker kits={kits} target={target} connection={connection} onSelect={choose} />
        )
      )}
    </div>
  );
}
