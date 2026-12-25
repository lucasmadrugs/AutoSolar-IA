import type { HomologationDossier, SiteSurvey } from "@/lib/types";

const measurements = [
  ["height", "Topo do poste acima do piso (mm)"],
  ["attachment", "Altura da ancoragem (mm)"],
  ["diameter", "Diâmetro do poste (mm)"],
  ["meter_top", "Topo da caixa acima do piso (mm)"],
  ["meter_width", "Largura da caixa (mm)"],
  ["meter_height", "Altura da caixa (mm)"],
  ["sign_base", "Base da placa acima do piso (mm)"],
  ["earth_mm2", "Condutor de terra (mm²)"],
  ["rods", "Número de hastes"],
  ["resistance", "Resistência medida (Ω)"],
] as const;

const input =
  "mt-1 block w-full rounded-md border border-[var(--line)] bg-[var(--surface)] p-2 text-sm text-[var(--ink)] focus:border-[var(--ink)]";

export function EnergisaSurvey({
  value,
  onChange,
  dossier,
  uc,
}: {
  value: SiteSurvey | null;
  onChange: (v: SiteSurvey | null) => void;
  dossier: HomologationDossier;
  uc: string;
}) {
  const { utm, generation_centroid } = dossier;
  const { latitude, longitude } = generation_centroid ?? { latitude: "", longitude: "" };
  const required = dossier.calculations.inverter_power_kw > 10;
  const linked =
    value?.uc === uc.trim() &&
    !!uc.trim() &&
    !!utm &&
    value?.latitude === latitude &&
    value?.longitude === longitude;
  const update = (patch: SiteSurvey) => onChange({ ...value, ...patch });
  return (
    <section className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 text-sm text-[var(--ink)] shadow-xs">
      <h3 className="font-semibold text-[var(--ink)]">
        Planta e vista frontal em A1 ·{" "}
        {required ? "exigidas acima de 10 kW" : "levantamento opcional"}
      </h3>
      <p className="mt-2">
        A NDU 013 aceita unifilar ou trifilar. Para a prancha 03B, levante o
        padrão real, o ramal e as divisas. A assinatura ICP-Brasil e a revisão
        são do responsável técnico.
      </p>
      <p className="my-3 rounded-md bg-[var(--warning-bg)] p-3 text-[var(--warning-text)]">
        O desenho cobre medição no poste auxiliar metálico com entrada e saída
        aéreas, ramal reto e entrega na divisa. Para muro, subterrâneo ou outra
        configuração, solicite ao RT uma prancha própria.
      </p>
      <label className="flex items-center gap-2 font-medium">
        <input
          type="checkbox"
          checked={!!value}
          onChange={(e) => onChange(e.target.checked ? {} : null)}
        />{" "}
        Incluir levantamento da entrada
      </label>
      {value && (
        <div className="mt-4 space-y-4">
          {utm && generation_centroid && utm.hemisferio === "Sul" ? (
            <div className="rounded-lg bg-[var(--surface-subtle)] p-3">
              <p>
                Centroide da geração · SIRGAS 2000 · {utm.fuso}S · E{" "}
                {utm.easting.toFixed(6)} m · N {utm.northing.toFixed(6)} m
              </p>
              <button
                type="button"
                className="mt-2 rounded bg-[var(--navy-950)] px-3 py-2 text-[var(--surface)] disabled:opacity-60"
                disabled={!uc.trim() || linked}
                onClick={() => update({ uc: uc.trim(), latitude, longitude })}
              >
                {linked
                  ? "Vinculado à UC e ao centroide"
                  : "Conferi o levantamento para esta UC e este centroide"}
              </button>
            </div>
          ) : (
            <p className="font-medium text-[var(--warning-text)]">
              Informe a UC e salve o centroide medido em Cliente e UC. Volte aqui
              para vincular os dados.
            </p>
          )}
          <p>
            Use deslocamentos em metros a partir do centroide da geração.
            Escreva primeiro leste, depois norte, separados por espaço. Oeste e
            sul usam valores negativos. Use a mesma referência UTM para todos os
            pontos.
          </p>
          <label className="block">
            Divisas do lote em sequência, de 3 a 8 linhas. Em cada linha informe
            ΔE, ΔN e a rua ou o confrontante até o próximo vértice. O último
            trecho fecha o lote.
            <textarea
              className={input + " font-mono"}
              rows={5}
              maxLength={1200}
              value={value.boundaries ?? ""}
              onChange={(e) => update({ boundaries: e.target.value })}
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            {(
              [
                ["derivation", "Derivação da rede · ΔE ΔN"],
                ["delivery", "Entrega na divisa · ΔE ΔN"],
                ["pole", "Identificação da derivação ou do poste"],
                [
                  "conduit",
                  "Eletrodutos de entrada e saída · material e diâmetro",
                ],
              ] as const
            ).map(([k, name]) => (
              <label key={k}>
                {name}
                <input
                  className={input}
                  value={value[k] ?? ""}
                  maxLength={60}
                  onChange={(e) => update({ [k]: e.target.value })}
                />
              </label>
            ))}
          </div>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={!!value.overhead}
              onChange={(e) => update({ overhead: e.target.checked })}
            />{" "}
            Confirmei em campo o padrão aéreo em poste auxiliar metálico do
            desenho 18 da NDU 001.
          </label>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {measurements.map(([key, name]) => (
              <label key={key}>
                {name}
                <input
                  className={input}
                  type="number"
                  min="0"
                  step={key === "rods" ? 1 : "any"}
                  value={value[key] ?? ""}
                  onChange={(e) =>
                    update({
                      [key]:
                        e.target.value === "" ? null : e.target.valueAsNumber,
                    })
                  }
                />
              </label>
            ))}
          </div>
          <p className="text-xs">
            A placa fica junto à medição. Neste desenho, 25 × 18 cm é
            apenas uma referência. Confira as cotas no PDF A1, a proteção, o condutor de terra
            e a quantidade de hastes com o RT.
          </p>
        </div>
      )}
    </section>
  );
}
