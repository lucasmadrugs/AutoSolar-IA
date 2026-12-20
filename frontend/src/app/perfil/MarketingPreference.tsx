"use client";

import { useEffect, useState } from "react";
import { marketingPreference } from "@/lib/api";

export function MarketingPreference() {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    marketingPreference().then(value => {
      if (active) setEnabled(value);
    }).catch(() => {
      if (active) setMessage("Não foi possível consultar sua preferência. Recarregue a página.");
    });
    return () => { active = false; };
  }, []);

  async function update(value: boolean) {
    setSaving(true);
    setMessage("");
    try {
      setEnabled(await marketingPreference(value));
      setMessage(value ? "Autorização registrada." : "Autorização revogada.");
    } catch {
      setMessage("Não foi possível confirmar a alteração. Recarregue a página e tente novamente.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-700">
      <h2 className="font-semibold text-slate-900">Comunicações por e-mail</h2>
      <label className="flex min-h-11 items-center gap-3">
        <input type="checkbox" checked={enabled === true} disabled={enabled === null || saving}
          onChange={e => update(e.target.checked)} className="size-4 shrink-0 accent-slate-900" />
        Quero receber novidades e ofertas por e-mail (opcional).
      </label>
      <p role="status">{saving ? "Salvando…" : message || "Desmarque para cancelar a qualquer momento. A alteração é salva automaticamente."}</p>
    </section>
  );
}
