import type { ExtractedInvoiceData, InvoiceExtractionResponse } from "./types";

type Bill = Pick<InvoiceExtractionResponse, "extracted" | "field_provenance">;
const pair: string[] = ["consumer_class", "subgroup"];
const formKeys = ["uc_number", "consumer_class", "subgroup", "nominal_voltage", "utility_company", "client_name",
  "client_document", "installation_address", "mailing_address", "connection_type", "tariff_brl_kwh",
  "consumption_history", "reference_month"] as const;
export type InvoiceForm = Omit<Required<Pick<ExtractedInvoiceData, typeof formKeys[number]>>,
  "tariff_brl_kwh" | "connection_type"> & {
    tariff_brl_kwh: string;
    connection_type: NonNullable<ExtractedInvoiceData["connection_type"]> | "";
  };

function candidates(bill: Bill, key: string, explicit: boolean): Partial<InvoiceForm> {
  const data = bill.extracted;
  const patch: Partial<InvoiceForm> = {};
  for (const name of pair.includes(key) ? pair : [key]) {
    if (!formKeys.some(k => k === name)) return {};
    const state = data.fields?.[name]?.state;
    const provenance = bill.field_provenance?.[name]?.estado;
    if (provenance === "bloqueado") return {};
    if (!state || state === "nao_localizado") continue;
    if (data.manual_reading_required && state === "estimado") return {};
    if (!explicit && (state !== "lido" || provenance === "divergente" || provenance === "estimado")) return {};
    const value = data[name as keyof ExtractedInvoiceData];
    if (value != null && value !== "") Object.assign(patch, {[name]: name === "tariff_brl_kwh" ? String(value) : value});
  }
  return patch;
}

export function acceptCandidate(bill: Bill, key: string) {
  return candidates(bill, key, true);
}

const equal = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

// Um único resultado por anexo. Alterações manuais posteriores sobrevivem à troca.
export function replaceInvoice(current: InvoiceForm, previous: Partial<InvoiceForm>, bill: Bill, empty: InvoiceForm) {
  const values = {...current};
  const derived: Partial<InvoiceForm> = {};
  for (const name of Object.keys(previous) as (keyof InvoiceForm)[]) {
    if (equal(previous[name], current[name])) Object.assign(values, {[name]:empty[name]});
  }
  if (previous.consumption_history && values.consumption_history !== empty.consumption_history) {
    values.consumption_history = current.consumption_history.map((item,i) =>
      equal(item,previous.consumption_history?.[i]) ? empty.consumption_history[i] : item);
  }
  for (const name of formKeys) {
    const patch = candidates(bill, name, false);
    const keys = (pair.includes(name) ? pair : [name]) as (keyof InvoiceForm)[];
    if (keys.every(k => equal(values[k],empty[k]))) {
      Object.assign(values, patch);
      Object.assign(derived, patch);
    }
  }
  if (derived.reference_month && equal(values.consumption_history,empty.consumption_history) &&
      bill.extracted.consumption_history?.length) {
    values.consumption_history = bill.extracted.consumption_history.map(({month}) => ({month,kwh:0,origin:"ausente"}));
    derived.consumption_history = values.consumption_history;
  }
  return {values,derived};
}
