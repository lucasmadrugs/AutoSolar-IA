import { ApiResponseError, getAuthSession } from "./api";
import type { Field, Material, SolarKit } from "./bom";

export type Item = Material & {
  id: string | null;
  proprio: boolean;
  ativo: boolean;
  favorito: boolean;
  observacao?: string;
  fornecedor?: string;
};
export type Catalog = {
  items: Item[];
  fields: Record<string, Field>;
  parameters: Record<string, string>;
  categories: string[];
  can_edit: boolean;
};
export type Data = Catalog & { kits: SolarKit[] };
export type Actions = {
  data: Data;
  busy: boolean;
  run: (operation: () => Promise<unknown>, success: string) => Promise<boolean>;
  error: string;
};

export async function catalogRequest<T = unknown>(
  path: string,
  method = "GET",
  payload?: object,
): Promise<T> {
  const request = () =>
    fetch(`${process.env.NEXT_PUBLIC_API_URL || ""}/api/v1/bom/${path}`, {
      method,
      credentials: "include",
      cache: "no-store",
      ...(payload instanceof FormData
        ? { body: payload }
        : payload && {
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          }),
    });
  let result = await request();
  if (result.status === 401) {
    await getAuthSession();
    result = await request();
  }
  if (!result.ok) {
    const { detail } = await result.json().catch(() => ({}));
    throw new ApiResponseError(
      result.status,
      typeof detail === "string"
        ? detail
        : result.status === 422
          ? "Confira os campos, quantidades e preços. Use até quatro casas decimais."
          : "Não foi possível acessar o catálogo.",
    );
  }
  return result.status === 204 ? (undefined as T) : result.json();
}

export const functionsByCategory: Record<string, Record<string, string>> = {
  Geração: { module: "Módulo", inverter: "Inversor" },
  Estrutura: { frame: "Kit de estrutura", rails: "Trilho", supports: "Suporte" },
  "Proteção CC/CA": { breaker: "Disjuntor CA", spd_dc: "DPS CC", spd_ac: "DPS CA", gpv: "Fusível gPV" },
  "Cabos & Infra": { cable_dc: "Cabo CC", cable_ac: "Cabo CA", conduit: "Eletroduto" },
  "Aterramento/Segurança": { earth: "Condutor de aterramento", rod: "Haste", bep: "BEP" },
  "Armazenamento/Padrão": { battery: "Bateria", entrance: "Padrão de entrada" },
  "Logística & Serviços": { freight: "Frete", labor: "Mão de obra", design: "Projeto elétrico" },
};

export function filterItems(rows: Item[], search: string, category: string, order: string) {
  const normalize = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();
  const q = normalize(search);
  return rows
    .filter(
      (x) =>
        (!category || category === x.categoria) &&
        normalize([x.fabricante, x.modelo, x.codigo_sku, x.fornecedor, x.categoria].join(" ")).includes(q),
    )
    .sort((a, b) => {
      const byName = a.modelo.localeCompare(b.modelo, "pt-BR");
      if (order === "preco") return (a.preco_unitario ?? Infinity) - (b.preco_unitario ?? Infinity) || byName;
      if (order === "faltam")
        return Number(a.preco_unitario !== null) - Number(b.preco_unitario !== null) || byName;
      if (order === "nome") return byName;
      return Number(b.favorito) - Number(a.favorito) || byName;
    });
}

export function priceValue(text: string) {
  if (!text.trim()) return null;
  if (!/^\d+(?:[.,]\d{1,4})?$/.test(text.trim()) || Number(text.replace(",", ".")) > 1e9)
    throw new Error("Preço inválido. Use de 0 a 1 bilhão de reais com até quatro casas decimais.");
  return text.trim().replace(",", ".");
}
