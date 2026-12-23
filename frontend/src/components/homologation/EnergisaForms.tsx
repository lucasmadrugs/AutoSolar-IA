import type { OfficialForms } from "@/lib/types";

type Props = {
  value: OfficialForms | null;
  onChange: (value: OfficialForms | null) => void;
  declarations: Record<string, string>;
  allocation: boolean;
};

const control =
  "mt-1 block w-full min-w-0 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2 py-2 text-sm font-normal text-[var(--ink)] focus:ring-2 focus:ring-[var(--amber-500)]";
const grid = "grid gap-3 sm:grid-cols-2 lg:grid-cols-3";

export function EnergisaForms({ value, onChange, declarations, allocation }: Props) {
  const form = value ?? {};
  const set = (k: keyof OfficialForms, v: unknown) => onChange({ ...form, [k]: v });
  const field = (key: keyof OfficialForms, label: string, type = "text") => (
    <label key={key}>
      {label}
      <input
        type={type}
        className={control}
        step={type === "number" ? "any" : undefined}
        value={String(form[key] ?? "")}
        onChange={(e) =>
          set(
            key,
            type === "number"
              ? e.target.value === ""
                ? null
                : e.target.valueAsNumber
              : type === "date"
                ? e.target.value || null
                : e.target.value,
          )
        }
      />
    </label>
  );
  const choice = (key: keyof OfficialForms, label: string, options?: Record<string, string>) => (
    <label>
      {label}
      <select
        className={control}
        value={String(form[key] ?? "")}
        onChange={(e) =>
          set(key, options ? e.target.value : e.target.value === "" ? null : e.target.value === "true")
        }
      >
        <option value="">Selecione</option>
        {Object.entries(options ?? { true: "Sim", false: "Não" }).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </select>
    </label>
  );
  const rows = form.loads ?? [];
  const marks = form.declarations ?? [];
  return (
    <section className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 text-xs font-medium text-[var(--ink)]">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-[var(--ink)]">Anexos da Energisa</h3>
          <p className="mt-1 font-normal">Orçamento, relação de carga, memorial, diagrama e compensação.</p>
        </div>
        <label>
          Tipo de exportação
          <select
            className={control}
            value={value ? "oficial" : "estudo"}
            onChange={(e) => onChange(e.target.value === "oficial" ? {} : null)}
          >
            <option value="estudo">Estudo com formulários genéricos</option>
            <option value="oficial">Modelos oficiais para revisão</option>
          </select>
        </label>
      </div>
      {value && (
        <>
          <p className="rounded-lg bg-[var(--warning-bg)] p-3 leading-5 text-[var(--warning-text)]">
            Mantenha as macros desativadas. Confira os dados e as potências antes de assinar. A revisão e a
            assinatura são do responsável técnico. A plataforma não protocola os documentos.
          </p>
          <h4 className="font-bold">Solicitação de orçamento</h4>
          <div className={grid}>
            {field("street", "Logradouro")}
            {field("number", "Número")}
            {field("district", "Bairro")}
            {field("city", "Município do padrão")}
            {field("state", "UF")}
            {field("postal_code", "CEP")}
            {field("email", "E-mail do titular", "email")}
            {field("phone", "Telefone residencial com DDD", "tel")}
            {field("mobile", "Celular com DDD", "tel")}
            {field("applicant", "Cliente ou procurador legal · D26")}
            {field("applicant_phone", "Telefone do solicitante", "tel")}
            {field("applicant_email", "E-mail do solicitante", "email")}
            {choice("service", "Tipo de ramal", { AÉREO: "Aéreo", SUBTERRÂNEO: "Subterrâneo" })}
            {choice("existing_gd", "Há geração anterior à deste projeto?")}
            {choice("exclusive_transformer", "Há transformador exclusivo?")}
          </div>
          <h4 className="font-bold">Relação de carga · {rows.length} de 20 equipamentos</h4>
          {rows.map((r, i) => (
            <div className="grid items-end gap-2 sm:grid-cols-5" key={i}>
              {(["name", "quantity", "watts", "factor"] as const).map((key, j) => (
                <label key={key}>
                  {["Equipamento", "Quantidade", "Potência unitária (W)", "Fator de demanda (0 a 1)"][j]}
                  <input
                    className={control}
                    type={j ? "number" : "text"}
                    step="any"
                    value={r[key] ?? ""}
                    onChange={(e) =>
                      set(
                        "loads",
                        rows.map((v, index) =>
                          index !== i
                            ? v
                            : {
                                ...v,
                                [key]: j
                                  ? e.target.value === ""
                                    ? null
                                    : e.target.valueAsNumber
                                  : e.target.value,
                              },
                        ),
                      )
                    }
                  />
                </label>
              ))}
              <button
                type="button"
                className="p-2 text-[var(--danger-text)]"
                onClick={() =>
                  set(
                    "loads",
                    rows.filter((_, index) => index !== i),
                  )
                }
              >
                Remover carga
              </button>
            </div>
          ))}
          <button
            type="button"
            className="rounded-lg bg-[var(--navy-950)] px-3 py-2 text-[var(--surface)] disabled:opacity-40"
            disabled={rows.length >= 20}
            onClick={() => set("loads", [...rows, {}])}
          >
            Adicionar carga
          </button>
          <h4 className="font-bold">Memorial · levantamento do padrão de entrada</h4>
          <div className={grid}>
            {field("entry_latitude", "Latitude do padrão (WGS 84)", "number")}
            {field("entry_longitude", "Longitude do padrão (WGS 84)", "number")}
            {field("contracted_load_kw", "Demanda contratada da carga, se houver (kW)", "number")}
            {field("contracted_generation_kw", "Demanda contratada da geração, se houver (kW)", "number")}
            {field("power_factor", "Fator de potência", "number")}
            {field("conductors", "Cabos por fase", "number")}
            {field("phase_mm2", "Fase (mm²)", "number")}
            {field("neutral_mm2", "Neutro (mm²)", "number")}
            {field("earth_mm2", "Terra (mm²)", "number")}
            {field("planned_month", "Mês previsto (1 a 12)", "number")}
            {field("planned_year", "Ano previsto", "number")}
            {field("array_area", "Área em m² se faltam dimensões do módulo", "number")}
            {choice("spd_rating", "DPS CA e CC · confirmar com o RT", { In: "In (kA)", Imax: "Imax (kA)" })}
            {choice("modality", "Modalidade", {
              local: "Compensação local",
              remoto: "Autoconsumo remoto",
              compartilhada: "Geração compartilhada",
              multiplas: "Múltiplas unidades",
            })}
          </div>
          {allocation && (
            <div className={grid}>
              {choice("request", "Anexo III · solicitação", {
                Cadastro: "Cadastro",
                Descadastramento: "Descadastramento",
                Alteração: "Alteração",
              })}
              {field("business_phone", "Telefone comercial, se houver", "tel")}
              {field("signing_city", "Cidade de assinatura")}
              {field("signing_date", "Data de assinatura", "date")}
              <label>
                <input
                  type="checkbox"
                  checked={!!form.same_area}
                  onChange={(e) => set("same_area", e.target.checked)}
                />{" "}
                Todas as UCs estão na mesma área de concessão.
              </label>
              {["compartilhada", "multiplas"].includes(form.modality ?? "") && (
                <label>
                  <input
                    type="checkbox"
                    checked={!!form.solidarity}
                    onChange={(e) => set("solidarity", e.target.checked)}
                  />{" "}
                  Tenho o instrumento jurídico de solidariedade.
                </label>
              )}
            </div>
          )}
          <details className="space-y-3 rounded-lg border p-3">
            <summary className="cursor-pointer font-bold">
              Documentos, vistoria e declarações · {marks.length} itens marcados
            </summary>
            <p>
              Marque somente os itens que se aplicam e que você confirma. Confira o número da célula indicado
              nas pendências.
            </p>
            {Object.entries(declarations).map(([key, text]) => (
              <div key={key} className="border-t pt-2 leading-5">
                {key === "29" ? (
                  choice("inspection", "K29 · " + text)
                ) : (
                  <label className="flex items-start gap-2">
                    <input
                      className="mt-1 shrink-0"
                      type="checkbox"
                      checked={marks.includes(+key)}
                      onChange={(e) =>
                        set(
                          "declarations",
                          e.target.checked ? [...marks, +key] : marks.filter((k) => k !== +key),
                        )
                      }
                    />
                    <span>
                      K{key} · {text}
                    </span>
                  </label>
                )}
              </div>
            ))}
          </details>
        </>
      )}
    </section>
  );
}
