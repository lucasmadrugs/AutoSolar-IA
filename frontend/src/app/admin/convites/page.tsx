"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";
import { Copy, TicketCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { adminRequest } from "@/lib/admin-api";
import { loadCard, type Card } from "@/lib/admin-crm";
import { formatDateTimeSaoPaulo as date } from "@/lib/admin-format";

const root = "/api/admin/invites";
type Invitation = {
  id: string;
  creator: string;
  email: string;
  created_at: string;
  expires_at: string;
  used_at: string | null;
  company_id: string | null;
  status: "pendente" | "usado" | "expirado" | "revogado";
  prospect: string | null;
  consented_at: string | null;
  bound: boolean;
};
type Listing = { items: Invitation[]; more: boolean; default_days: number };
type Issued = { code: string; expires_at: string };

function OneTimeCode({ issued, close }: { issued: Issued; close: () => void }) {
  const [notice, setNotice] = useState("");
  const url = window.location.origin + "/cadastro#convite=" + encodeURIComponent(issued.code);
  async function copy(value: string) {
    try {
      await navigator.clipboard.writeText(value);
      setNotice("Copiado. Compartilhe apenas com a pessoa convidada.");
    } catch {
      setNotice("Selecione e copie o texto manualmente.");
    }
  }
  return (
    <section className="surface-sheet space-y-3 p-5">
      <h2 className="flex items-center gap-2 font-bold">
        <TicketCheck aria-hidden="true" /> Convite gerado
      </h2>
      <p>
        Copie agora. O código só aparece nesta tela e vale até {date(issued.expires_at)}. Nenhuma mensagem foi
        enviada.
      </p>
      {[
        ["Link", url],
        ["Código", issued.code],
      ].map(([label, value]) => (
        <div key={label} className="flex flex-wrap items-center gap-2">
          <Input
            readOnly
            aria-label={label}
            value={value}
            onFocus={(e) => e.target.select()}
            className="min-w-0 flex-1 basis-56 font-mono text-xs"
          />
          <Button type="button" variant="outline" onClick={() => copy(value)}>
            <Copy aria-hidden="true" />
            Copiar {label.toLowerCase()}
          </Button>
        </div>
      ))}
      <p role="status">{notice}</p>
      <Button onClick={close}>Concluir e ocultar código</Button>
    </section>
  );
}

function Invitations({ cardId }: { cardId: string | null }) {
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [listing, setListing] = useState<Listing>();
  const [card, setCard] = useState<Card>();
  const [issued, setIssued] = useState<Issued>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    Promise.all([
      adminRequest<Listing>(root + "?page=" + page),
      cardId ? loadCard(encodeURIComponent(cardId)) : undefined,
    ])
      .then(([data, prospect]) => {
        if (live) {
          setListing(data);
          setCard(prospect);
        }
      })
      .catch((e) => {
        if (live) setError(e.message);
      });
    return () => {
      live = false;
    };
  }, [page, revision, cardId]);
  function reload(next: number) {
    setListing(undefined);
    setPage(next);
    setError("");
    setRevision((v) => v + 1);
  }
  async function issue(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      const result = await adminRequest<Issued>(root, undefined, {
        method: "POST",
        body: {
          card_id: cardId,
          email: form.get("email"),
          cnpj: form.get("cnpj"),
          days: Number(form.get("days")),
        },
      });
      setIssued(result);
      reload(1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao gerar convite.");
    } finally {
      setBusy(false);
    }
  }
  async function revoke(item: Invitation) {
    if (!window.confirm("Revogar o convite para " + item.email + "?")) return;
    setBusy(true);
    setError("");
    try {
      await adminRequest(root + "/" + item.id + "/revoke", undefined, { method: "POST", body: {} });
      reload(page);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao revogar convite.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="min-w-0 space-y-5 text-sm">
      <Link href="/admin" className="underline">
        Voltar à visão geral
      </Link>
      <h1 className="text-2xl font-bold">Convites do beta</h1>
      <p>
        Os pedidos da lista de espera entram no{" "}
        <Link className="font-semibold underline" href="/admin/crm">
          CRM de integradoras
        </Link>
        . Abra a ficha para gerar um convite vinculado.
      </p>
      {error && (
        <div role="alert" className="text-[var(--danger-text)]">
          {error}{" "}
          <button className="app-focus underline" onClick={() => reload(page)}>
            Atualizar
          </button>
        </div>
      )}
      {issued ? (
        <OneTimeCode issued={issued} close={() => setIssued(undefined)} />
      ) : (
        listing && (
          <form onSubmit={issue} className="surface-sheet space-y-4 p-5">
            <h2 className="font-bold">{card ? "Convite para " + card.name : "Novo convite"}</h2>
            <div className="grid gap-4 lg:grid-cols-[2fr_1.4fr_1fr]">
              <div className="space-y-2">
                <Label htmlFor="invite-email">E-mail convidado</Label>
                <Input
                  id="invite-email"
                  name="email"
                  type="email"
                  defaultValue={card?.email}
                  maxLength={200}
                  required
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="invite-cnpj">CNPJ esperado (opcional)</Label>
                <Input
                  id="invite-cnpj"
                  name="cnpj"
                  maxLength={18}
                  inputMode="numeric"
                  placeholder="00.000.000/0000-00"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="days">Validade em dias</Label>
                <Input
                  id="days"
                  name="days"
                  type="number"
                  required
                  min={1}
                  max={365}
                  defaultValue={listing.default_days}
                />
              </div>
            </div>
            <Button type="submit" loading={busy}>
              Gerar convite de uso único
            </Button>
          </form>
        )
      )}
      <h2 className="text-lg font-semibold">Histórico de convites</h2>
      {!listing && !error && <p role="status">Carregando convites…</p>}
      {listing && (
        <>
          {!listing.items.length && <p>Nenhum convite emitido.</p>}
          <ul className="surface-sheet divide-y divide-[var(--line)]">
            {listing.items.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div className="min-w-0 space-y-1 [overflow-wrap:anywhere]">
                  <p className="font-semibold">
                    {item.email} · <span className="capitalize">{item.status}</span>
                  </p>
                  <p>
                    Gerado por {item.creator} em {date(item.created_at)} · Vencimento em{" "}
                    {date(item.expires_at)}
                  </p>
                  {item.bound && <p>Restrito ao CNPJ informado</p>}
                  {item.prospect && (
                    <p>
                      CRM · {item.prospect}
                      {item.consented_at && " · Contato autorizado em " + date(item.consented_at)}
                    </p>
                  )}
                  {item.used_at && (
                    <p>
                      Usado em {date(item.used_at)} · Empresa {item.company_id}
                    </p>
                  )}
                </div>
                {item.status === "pendente" && (
                  <Button variant="outline" disabled={busy || !!issued} onClick={() => revoke(item)}>
                    Revogar
                  </Button>
                )}
              </li>
            ))}
          </ul>
          <div className="flex items-center justify-between gap-2">
            <Button variant="outline" disabled={busy || page === 1} onClick={() => reload(page - 1)}>
              Anterior
            </Button>
            <span>Página {page}</span>
            <Button variant="outline" disabled={busy || !listing.more} onClick={() => reload(page + 1)}>
              Próxima
            </Button>
          </div>
        </>
      )}
    </div>
  );
}

function InvitePage() {
  const cardId = useSearchParams().get("ficha");
  return <Invitations key={cardId} cardId={cardId} />;
}
export default function Page() {
  return (
    <Suspense fallback={<p role="status">Carregando…</p>}>
      <InvitePage />
    </Suspense>
  );
}
