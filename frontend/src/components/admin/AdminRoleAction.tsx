"use client";

import { type FormEvent, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { changeAdmin } from "@/lib/account-security";
import type { AdminUserItem } from "@/lib/admin-types";

export function AdminRoleAction({ row, actorId, onChanged }: {
  row: AdminUserItem;
  actorId: string;
  onChanged?: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useId();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const grant = row.platform_role !== "platform_admin";
  const word = grant ? "PROMOVER" : "REVOGAR";
  if (!actorId || actorId === row.id || (grant && !row.ativo)) return null;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    form.reset();
    setError("");
    setBusy(true);
    try {
      await changeAdmin(row.id, grant, String(values.get("confirmation")), {
        current_password: String(values.get("password")), code: String(values.get("code")).trim(),
      });
      dialog.current?.close();
      setDone(true);
      onChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível confirmar a alteração.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-2 whitespace-normal">
      <Button type="button" variant="outline" size="sm"
        onClick={() => { setError(""); setDone(false); dialog.current?.showModal(); }}>
        {grant ? "Promover a admin" : "Revogar acesso admin"}
      </Button>
      {done && <p role="status">Papel atualizado.</p>}
      <dialog ref={dialog} aria-labelledby={title} onCancel={(e) => { if (busy) e.preventDefault(); }}
        onClose={() => dialog.current?.querySelector("form")?.reset()}
        className="m-auto w-[min(92vw,28rem)] rounded-xl bg-[var(--surface)] p-6 text-[var(--ink)] backdrop:bg-black/50">
        <form onSubmit={submit} className="space-y-4 text-left text-sm">
          <h2 id={title} className="text-lg font-semibold">
            {grant ? "Conceder administração da plataforma" : "Remover administração da plataforma"}
          </h2>
          <p className="break-words">{row.nome} · {row.email} · {row.company_name}</p>
          <p>{grant ? "A conta poderá administrar usuários, convites e concessões de todas as empresas."
            : "A conta perderá o acesso ao painel administrativo."} As sessões dessa conta serão encerradas.</p>
          <label className="block">Digite {word} para confirmar
            <Input required name="confirmation" pattern={word} autoComplete="off" />
          </label>
          <label className="block">Sua senha atual
            <Input name="password" required type="password" autoComplete="current-password" />
          </label>
          <label className="block">Seu código do autenticador ou de recuperação, se o 2FA estiver ativo
            <Input name="code" type="password" autoComplete="one-time-code" maxLength={64} />
          </label>
          {error && <p role="alert">{error}</p>}
          <div className="flex flex-wrap gap-3">
            <Button type="button" variant="outline" disabled={busy} onClick={() => dialog.current?.close()}>Cancelar</Button>
            <Button type="submit" loading={busy}>{grant ? "Promover" : "Revogar"}</Button>
          </div>
        </form>
      </dialog>
    </div>
  );
}
