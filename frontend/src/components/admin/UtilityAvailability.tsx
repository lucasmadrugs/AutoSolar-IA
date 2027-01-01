"use client";

import { useState } from "react";
import { adminRequest } from "@/lib/admin-api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

type Flag = { key: string; enabled: boolean };
const path = "/api/admin/utility-flags";

export function UtilityAvailability() {
  const [rows, setRows] = useState<Flag[]>([]);
  const [filter, setFilter] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function refresh(change?: Flag) {
    if (busy) return;
    if (change && !window.confirm(
      `${change.enabled ? "Desligar" : "Religar"} ${change.key} para todas as empresas? A alteração será registrada.`
    )) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (change) {
        const saved = await adminRequest<Flag>(`${path}/${encodeURIComponent(change.key)}`, undefined, {
          method: "PATCH", body: { enabled: !change.enabled },
        });
        setNotice(`${saved.key} foi ${saved.enabled ? "religada" : "desligada"}.`);
      }
      setRows(await adminRequest<Flag[]>(path));
    } catch (err) {
      setRows([]);
      setError(err instanceof Error ? err.message : "Atualize para conferir o estado das concessionárias.");
    } finally {
      setBusy(false);
    }
  }

  const visible = rows.filter(row => row.key.toLowerCase().includes(filter.trim().toLowerCase()));
  return (
    <details className="surface-sheet p-4" onToggle={event => {
      if (event.currentTarget.open) void refresh();
    }}>
      <summary className="app-focus cursor-pointer font-semibold">Disponibilidade das concessionárias</summary>
      <p className="my-3 text-sm">Desligar pausa novos projetos, acesso à jornada e geração de documentos para todas as empresas. Os dados são preservados. Religar mantém as regras e restrições anteriores.</p>
      <div className="flex flex-wrap gap-2">
        <Input className="min-w-0 flex-1" type="search" value={filter} aria-label="Filtrar concessionárias"
          placeholder="Buscar concessionária" onChange={e => setFilter(e.target.value)} />
        <Button type="button" variant="outline" disabled={busy} onClick={() => void refresh()}>Atualizar</Button>
      </div>
      <p role="status" className="my-2 text-sm">
        {busy ? "Atualizando…" : notice} {rows.length > 0 && `Desligadas no total — ${rows.filter(r => !r.enabled).length} de ${rows.length}`}
      </p>
      {error && <p role="alert">{error}</p>}
      {!busy && !error && !visible.length && <p>Nenhuma concessionária encontrada.</p>}
      <ul className="max-h-96 overflow-y-auto px-1" aria-busy={busy}>
        {visible.map(row => (
          <li className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] py-2" key={row.key}>
            <span>{row.key} · <strong>{row.enabled ? "Ligada" : "Desligada"}</strong></span>
            <Button type="button" variant="outline" disabled={busy} onClick={() => void refresh(row)}
              aria-label={`${row.enabled ? "Desligar" : "Religar"} ${row.key}`}>
              {row.enabled ? "Desligar" : "Religar"}
            </Button>
          </li>
        ))}
      </ul>
    </details>
  );
}
