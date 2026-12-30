"use client";

import { useState, type FormEvent } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import { Button } from "@/components/ui/button";
import { confirmLegalDocuments } from "@/lib/api";
import type { AuthUserInfo, LegalConfirmation } from "@/lib/types";
import { DocumentLink, names, type DocumentName } from "./Documents";
import documents from "./documents.json";

const actions = {
  terms: "Aceito os",
  privacy: "Li e estou ciente da",
  beta: "Aceito, como pessoa física, o",
};

export function DocumentChoices({ pending = names }: { pending?: DocumentName[] }) {
  return (
    <fieldset className="space-y-1">
      <legend className="text-sm font-semibold">Confirmações obrigatórias</legend>
      {pending.map((name) => (
        <Checkbox key={name} name={name} required autoComplete="off" label={
          <span>
            {actions[name]} <DocumentLink name={name} /> (versão {documents[name].version}).
          </span>
        } />
      ))}
    </fieldset>
  );
}

export async function confirmations(form: FormData, pending = names): Promise<LegalConfirmation[]> {
  if (!crypto.subtle) throw new Error("Use uma conexão HTTPS para confirmar os documentos.");
  return Promise.all(pending.map(async (document) => {
    if (!form.has(document)) throw new Error("Confirme cada documento obrigatório.");
    const { version, title, sections } = documents[document];
    const content = [title, ...sections.flat()].join("\n\n");
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(content));
    const sha256 = Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
    return { document, version, sha256, accepted: true };
  }));
}

export function PendingDocuments({ user, onConfirmed }: { user: AuthUserInfo; onConfirmed: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = user.pending_legal;
  if (!pending || pending.some((name) => !names.includes(name))) {
    return <p role="status" className="p-4">Não foi possível consultar os aceites. Atualize a página mais tarde.</p>;
  }
  if (!pending.length) return null;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !pending) return;
    setBusy(true);
    setError("");
    try {
      const items = await confirmations(new FormData(event.currentTarget), pending);
      await confirmLegalDocuments(user.usuario_id, items);
      onConfirmed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao registrar. Tente novamente.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="legal-title" className="border-b border-[var(--border)] bg-[var(--surface)] p-4 text-[var(--ink)]">
      <form onSubmit={submit} className="mx-auto max-w-3xl space-y-3">
        <h2 id="legal-title" className="text-lg font-bold">Revise os documentos do beta</h2>
        <p className="text-sm">
          Há versões pendentes para {user.email}. Você pode consultar seus projetos antes de decidir.
          Entrar na conta não registra aceite.
        </p>
        <DocumentChoices pending={pending} />
        {error && <p role="alert" className="text-sm text-[var(--danger-text)]">{error}</p>}
        <Button type="submit" loading={busy}>Registrar confirmações</Button>
      </form>
    </section>
  );
}
