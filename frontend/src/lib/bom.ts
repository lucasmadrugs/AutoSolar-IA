export type Value = string | number | boolean;
export interface Field {
  label: string;
  group: string;
  section: number;
  quick: boolean;
  kind: "text" | "number" | "check" | "select";
  options: (string | number)[] | null;
  low: number;
  high: number;
  integer: boolean;
  when: [string, Value] | null;
}
export type Edit = {
  preco_unitario?: number | null;
  incluir_na_proposta?: boolean;
  quantidade?: number;
  catalogo?: string;
};
export interface Configuration {
  kit_id?: string | null;
  module_doc_id?: string | null;
  inverter_doc_id?: string | null;
  values?: Record<string, Value>;
  lines?: Record<string, Edit>;
  extras?: string[];
  inverters?: { doc_id: string; units: number; modules: number }[];
}
export interface Material {
  chave: string;
  categoria: string;
  subcategoria: string;
  fabricante: string;
  modelo: string;
  codigo_sku?: string | null;
  unidade: string;
  preco_unitario: number | null;
  especificacoes_json?: Record<string, unknown>;
  certificacao_ref?: string | null;
  datasheet_url?: string | null;
}
export interface Library {
  archived?: string[];
  can_edit?: boolean;
  fields: Record<string, Field>;
  categories: string[];
  catalog: Material[];
  presets: { nome: string; config: Configuration; preferencias: Configuration }[];
}
export interface Line extends Material {
  section: number;
  descricao: string;
  quantidade: number;
  incluir_na_proposta: boolean;
  subtotal: number | null;
}
export interface Bom {
  config: Configuration;
  items: Line[];
  values: Record<string, Value | null>;
  alerts: { level: "error" | "warning"; code: string; message: string }[];
  totals: {
    cost: number;
    final: number;
    unpriced: number;
    per_wp: number;
    delta: number | null;
    categories: Record<string, number>;
  };
}

export type KitSelection = {
  id: string;
  versao: number;
  precos: "kit" | "catalogo";
};

export type ComponentPrice = {
  id: string;
  quantidade: number;
  preco_unitario: number | null;
  modulos?: number | null;
};

export interface SolarKit {
  precos_divergentes?: boolean;
  projetos?: number;
  distancia_kwp?: number;
  alerta_ligacao?: string;
  id: string;
  nome: string;
  descricao: string;
  favorito: boolean;
  atualizado_em: string;
  versao: number;
  resumo: {
    composicao?: ComponentPrice[];
    alertas?: string[];
    kwp: number;
    kw: number;
    modulo: string;
    modulos: number;
    inversores: { modelo: string; quantidade: number }[];
    estrutura: string;
    bateria: boolean;
    arranjo: string;
    fase?: string;
    tensao: number | null;
    itens: number;
    sem_preco: number;
    custo: number;
    valor: number;
  };
}
