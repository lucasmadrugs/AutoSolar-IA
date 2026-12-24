import type { ExtractedInvoiceData } from "@/lib/types";

const labels: Record<string, string> = {
  utility_company: "Distribuidora", uc_number: "Unidade consumidora", client_name: "Titular",
  client_document: "CPF ou CNPJ", installation_address: "Instalação", mailing_address: "Correspondência",
  consumer_class: "Classe", subgroup: "Subgrupo", connection_type: "Ligação", nominal_voltage: "Tensão (V)",
  reference_month: "Competência", due_date: "Vencimento", current_consumption_kwh: "Consumo atual (kWh)",
  consumption_history: "Histórico (kWh)", tariff_brl_kwh: "Tarifa (R$/kWh)",
};
const messages: Record<string, string> = {
  ocr_disabled: "Preencha manualmente os dados da imagem. Nenhuma leitura de imagem foi cobrada.",
  pdf_no_text: "Página sem texto digital. Confira os campos manualmente.",
  pdf_weak_text: "Texto digital insuficiente. Confira os campos manualmente.",
  ocr_timeout: "Tempo de leitura esgotado. Confira as páginas pendentes.",
  ocr_unavailable: "Um motor de leitura está indisponível.",
  ocr_empty: "Não encontramos texto legível. Tente outra foto com luz uniforme.",
  invalid_file: "Arquivo inválido. Use PDF, JPG ou PNG.",
  memory_limit: "O arquivo excedeu o limite de memória.",
  ocr_pages: "O OCR processa até três páginas por arquivo. Confira as demais.",
  pdf_pages: "Use um PDF com até 15 páginas.",
  image_too_large: "A imagem excede o tamanho permitido.",
  unrecognized_document: "Não foi possível reconhecer uma fatura.",
};
const states = {
  lido: ["Lido", "text-[var(--success)]"],
  revisar: ["Revisar", "text-[var(--warning-text)]"],
  nao_localizado: ["Não localizado", "text-[var(--ink-muted)]"],
  estimado: ["Estimativa", "text-[var(--ink)] italic"],
};

export function InvoiceReadings({ data, accepted, canAccept, onAccept }: {
  data: ExtractedInvoiceData; accepted?: string[];
  canAccept?: (key:string) => boolean; onAccept?: (key:string) => void;
}) {
  if (!data.fields) return null;
  return (
    <section aria-label="Conferência da fatura" className="space-y-2 text-xs">
      {data.codes?.map(code => <p key={code}>{messages[code] ?? "Confira a leitura manualmente."}</p>)}
      <dl className="divide-y divide-[var(--border)]">
        {Object.entries(data.fields).map(([key, field]) => {
          const [title, color] = states[field.state];
          const value = key === "consumption_history"
            ? data.consumption_history.map(m =>
                m.month + " · " + m.kwh + (m.origin === "estimado" ? " (estimativa)" : "")
              ).join(" / ")
            : data[key as keyof ExtractedInvoiceData];
          return (
            <div key={key} className="grid gap-1 py-2 sm:grid-cols-[10rem_1fr]">
              <dt className="font-semibold">{labels[key]}</dt>
              <dd className="break-words">
                <strong className={color}>{title}</strong>
                {value != null && value !== "" && " · " + String(value)}
                <span className="block text-[var(--ink-muted)]">
                  {field.engine !== "—" && field.engine}

                  {field.reason && " " + field.reason}
                </span>
                {field.alternative != null && <span className="block">Outra leitura · {
                  typeof field.alternative === "object" ? Object.entries(field.alternative).map(([month,v]) => month+" · "+v).join(" / ") : String(field.alternative)
                }</span>}
                {(field.state === "revisar" || field.state === "estimado") && canAccept?.(key) &&
                  <button type="button" className="mt-1 underline font-semibold" disabled={accepted?.includes(key)}
                    onClick={() => onAccept?.(key)}>
                    {accepted?.includes(key) ? "Aceito" : field.state === "estimado" ? "Confirmar uso da estimativa" :
                      ["consumer_class","subgroup"].includes(key) ? "Usar classe e subgrupo" : "Usar este valor"}
                  </button>}
              </dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}
