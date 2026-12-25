import type { CampoResolvido } from "./types";

export const consumerClasses = [
  "B1 — Residencial",
  "B2 — Rural",
  "B3 — Comercial / Serviços",
  "B3 — Industrial BT",
  "B4 — Poder Público",
];

export const tariffGroups = ["Grupo B — Baixa Tensão", "Grupo A — Média Tensão"];

// Um valor legado continua selecionável, sem inventar uma equivalência.
export function withSavedValue(options: string[], current: string): string[] {
  return current && !options.includes(current) ? [current, ...options] : options;
}

export function documentFieldText(field: CampoResolvido): string {
  const value = field.valor;
  if (!field.preenchido) {
    return field.etapa_origem === "cliente_uc" ? "Preencher em Cliente/UC" : "Preencher na origem";
  }
  if (typeof value === "boolean") return value ? "Sim" : "Não";
  if (Array.isArray(value)) return `${value.length} item(ns)`;
  return field.opcoes.find((option) => option.valor === value)?.rotulo ?? String(value);
}
