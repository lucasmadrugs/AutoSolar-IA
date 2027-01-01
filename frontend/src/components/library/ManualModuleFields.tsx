import { Input } from "@/components/ui/input";

const fields = {
  voc: "Voc (V)",
  vmpp: "Vmp (V)",
  isc: "Isc (A)",
  imp: "Imp (A)",
  beta_voc: "Coef. Voc (%/°C)",
  alpha_isc: "Coef. Isc (%/°C)",
  gamma_pmax: "Coef. Pmax (%/°C)",
  beta_vmp: "Coef. Vmp (%/°C, opcional)",
  length_mm: "Comprimento (mm)",
  width_mm: "Largura (mm)",
  thickness_mm: "Espessura (mm)",
  weight_kg: "Peso (kg)",
  warranty_product_years: "Garantia do fabricante (anos)",
};

export function ManualModuleFields() {
  return (
    <>
      <p className="col-span-full text-sm text-[var(--ink)]">
        Transcreva a ficha do modelo exato em condições padrão (STC). A potência deve
        coincidir com Vmp × Imp, com tolerância de 2%. A área e a eficiência são calculadas.
        A conferência é numérica. Confira se o PDF corresponde a este módulo.
      </p>
      {Object.entries(fields).map(([name, label]) => (
        <label className="space-y-1 text-xs text-[var(--ink)]" key={name}>
          {label} {name !== "beta_vmp" && "*"}
          <Input name={name} required={name !== "beta_vmp"} inputMode="decimal" />
        </label>
      ))}
      <label className="space-y-1 text-xs text-[var(--ink)]">
        Tecnologia da célula *
        <Input name="technology" required maxLength={100} placeholder="Ex. N-Type TOPCon" />
      </label>
    </>
  );
}

export function moduleSpecs(form: HTMLFormElement, power: number) {
  const data = new FormData(form);
  const specs: Record<string, number | string> = {
    power_wp: power,
    technology: String(data.get("technology") ?? "").trim(),
  };
  for (const [key, label] of Object.entries(fields)) {
    const value = String(data.get(key) ?? "").trim().replace(",", ".");
    if (!value && key === "beta_vmp") continue;
    if (!/^[+-]?(?:\d+|\d*\.\d+)$/.test(value)) throw new Error(`Confira o campo ${label}.`);
    specs[key] = Number(value);
  }
  return specs;
}
