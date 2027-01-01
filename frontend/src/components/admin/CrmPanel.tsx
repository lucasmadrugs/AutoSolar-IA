import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  changeCard,
  createCard,
  loadCard,
  losses,
  sources,
  stages,
  type Card,
  type Change,
  type Fields,
  type HistoryItem,
  type Stage,
} from "@/lib/admin-crm";
import { formatDateTimeSaoPaulo as when } from "@/lib/admin-format";
import { CrmCompany } from "./CrmCompany";

type Props = {
  id: string;
  owners: Record<string, string>;
  currentUser: string;
  close: () => void;
  saved: () => void;
};
type Save = (change: Change) => void;
const labels: Record<keyof Fields, string> = {
  name: "Integradora",
  contact: "Contato principal",
  phone: "Telefone ou WhatsApp",
  email: "E-mail",
  city: "Cidade",
  uf: "UF",
  utilities: "Concessionárias",
  owner_id: "Responsável",
  source: "Origem",
  next_action: "Próxima ação",
  due_on: "Data da ação",
};
const events: Record<HistoryItem["action"], string> = {
  create: "Ficha criada",
  edit: "Dados atualizados",
  move: "Mudança de etapa",
  link: "Empresa vinculada",
  grant: "Concessão registrada",
  exception: "Exceção registrada",
  note: "Nota",
  archive: "Ficha arquivada",
};
const options = (choices: Record<string, string>) =>
  Object.entries(choices).map(([k, v]) => (
    <option key={k} value={k}>
      {v}
    </option>
  ));

export function CrmFields({
  card,
  owners,
  currentUser,
  submit,
}: { card?: Card; submit: (fields: Fields) => void } & Pick<Props, "owners" | "currentUser">) {
  const [action, setAction] = useState(card?.next_action || "");
  const [date, setDate] = useState(card?.due_on || "");
  const input = (key: "name" | "contact" | "phone" | "email" | "city" | "uf", max: number, type = "text") => (
    <label>
      {labels[key]}
      <input
        name={key}
        type={type}
        required={key === "name"}
        maxLength={max}
        defaultValue={card?.[key]}
        pattern={key === "uf" ? "[a-zA-Z]{2}" : undefined}
      />
    </label>
  );
  return (
    <form
      autoComplete="off"
      method="post"
      onSubmit={(e) => {
        e.preventDefault();
        const form = new FormData(e.currentTarget);
        const get = (key: keyof Fields) => String(form.get(key) || "").trim();
        submit({
          name: get("name"),
          contact: get("contact"),
          phone: get("phone"),
          email: get("email"),
          city: get("city"),
          uf: get("uf").toUpperCase(),
          utilities: get("utilities")
            .split(",")
            .map((u) => u.trim())
            .filter(Boolean),
          owner_id: get("owner_id"),
          source: get("source") as Fields["source"],
          next_action: action.trim(),
          due_on: date || null,
        });
      }}
    >
      {input("name", 160)}
      {input("contact", 140)}
      <div className="grid gap-3 sm:grid-cols-2">
        {input("phone", 35, "tel")}
        {input("email", 254, "email")}
      </div>
      <div className="grid grid-cols-[1fr_5rem] gap-3">
        {input("city", 120)}
        {input("uf", 2)}
      </div>
      <label>
        Concessionárias separadas por vírgula
        <input name="utilities" defaultValue={card?.utilities.join(", ")} />
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        <label>
          Origem
          <select name="source" defaultValue={card?.source}>
            {options(sources)}
          </select>
        </label>
        <label>
          Responsável
          <select
            name="owner_id"
            required
            defaultValue={card && !owners[card.owner_id] ? "" : card?.owner_id || currentUser}
          >
            <option value="">Selecione</option>
            {options(owners)}
          </select>
        </label>
      </div>
      <label>
        Próxima ação
        <input
          required={!!date}
          value={action}
          onChange={(e) => setAction(e.target.value)}
          maxLength={180}
          placeholder="Ex. Agendar apresentação"
        />
      </label>
      <label>
        Data da ação
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          required={!!action.trim()}
        />
      </label>
      <Button>{card ? "Salvar alterações" : "Criar ficha"}</Button>
    </form>
  );
}

function StageForm({ card, save }: { card: Card; save: Save }) {
  const [next, setNext] = useState<Stage>(card.stage);
  const [reason, setReason] = useState("");
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const note = String(new FormData(e.currentTarget).get("note") || "").trim() || undefined;
        save({ action: "move", stage: next, ...(next === "perdida" ? { reason, note } : {}) });
      }}
    >
      <label>
        Etapa do funil
        <select value={next} onChange={(e) => setNext(e.target.value as Stage)}>
          {options(stages)}
        </select>
      </label>
      {next === "perdida" && next !== card.stage && (
        <>
          <label>
            Motivo da perda
            <select value={reason} onChange={(e) => setReason(e.target.value)} required>
              <option value="">Selecione</option>
              {options(losses)}
            </select>
          </label>
          <label>
            Detalhes {reason === "outro" ? "(obrigatório)" : ""}
            <textarea name="note" maxLength={2000} required={reason === "outro"} />
          </label>
        </>
      )}
      {next !== card.stage && <Button variant="navy">Salvar etapa</Button>}
    </form>
  );
}

export function CrmHistory({ items }: { items: HistoryItem[] }) {
  return (
    <section>
      <h3>Histórico</h3>
      <ol className="mt-3 space-y-4 border-l border-[var(--line)] pl-4">
        {items.map((h) => (
          <li key={h.version}>
            <p className="text-xs text-[var(--ink-muted)]">
              {h.author} · {when(h.at)}
            </p>
            <p className="mt-0.5 font-semibold">
              {events[h.action]}
              {h.company_name && " · " + h.company_name}
            </p>
            {h.stage && (
              <p>
                {h.previous && stages[h.previous] + " → "}
                {stages[h.stage]}
                {h.reason && " · " + losses[h.reason]}
              </p>
            )}
            {h.action === "edit" && <p>{h.fields?.map((key) => labels[key as keyof Fields]).join(", ")}</p>}
            {h.due_on && (
              <p>
                {h.due_on.split("-").reverse().join("/")} · {h.next_action}
              </p>
            )}
            {h.note && <p className="whitespace-pre-line">{h.note}</p>}
          </li>
        ))}
      </ol>
    </section>
  );
}

function Overview({ card, owners, save }: { card: Card; owners: Props["owners"]; save: Save }) {
  return (
    <div className="space-y-5">
      <div className="space-y-1 rounded-xl bg-[var(--surface-subtle)] p-4">
        <p className="font-semibold">
          {stages[card.stage]}
          {card.reason && " · " + losses[card.reason]}
        </p>
        <p>
          {sources[card.source]} · {owners[card.owner_id] || "Reatribuir responsável"}
        </p>
        <p>
          {[card.city, card.uf].filter(Boolean).join(" / ")} {card.utilities.join(", ")}
        </p>
        <p>{[card.contact, card.phone, card.email].filter(Boolean).join(" · ") || "Contato pendente"}</p>
        <p className="mt-2 border-t border-[var(--line)] pt-2 font-semibold">
          {card.due_on
            ? card.due_on.split("-").reverse().join("/") + " · " + card.next_action
            : "Sem próxima ação"}
        </p>
      </div>
      {!card.archived && (
        <>
          <StageForm card={card} save={save} />
          <form
            onSubmit={(e) => {
              e.preventDefault();
              save({ action: "note", note: String(new FormData(e.currentTarget).get("note")).trim() });
            }}
          >
            <label>
              Nova nota
              <textarea name="note" required maxLength={2000} />
            </label>
            <Button variant="outline">Adicionar nota</Button>
          </form>
        </>
      )}
      <CrmHistory items={card.history} />
      {!card.archived && (
        <Button
          variant="ghost"
          onClick={() => {
            if (window.confirm("Arquivar a ficha? Ela ficará disponível apenas para consulta em Arquivadas."))
              save({ action: "archive" });
          }}
        >
          Arquivar ficha
        </Button>
      )}
    </div>
  );
}

export function CrmPanel({ id, owners, currentUser, close, saved }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [card, setCard] = useState<Card>();
  const [tab, setTab] = useState(id === "new" ? "Dados e ação" : "Resumo");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => {
    let open = true;
    const el = dialog.current!;
    el.showModal();
    if (id !== "new")
      loadCard(id)
        .then((c) => {
          if (open) setCard(c);
        })
        .catch((e) => {
          if (open) setError(e.message);
        });
    return () => {
      open = false;
      el.close();
    };
  }, [id]);
  async function run(request: Promise<Card>, next: string) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const updated = await request;
      setCard(updated);
      setTab(next);
      setMessage("Ficha salva.");
      saved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Confira a ficha e tente novamente.");
    } finally {
      setBusy(false);
      dialog.current?.scrollTo(0, 0);
    }
  }
  const save: Save = (change) => {
    if (card) void run(changeCard(card, change), tab);
  };
  return (
    <dialog
      ref={dialog}
      aria-labelledby="crm-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
      className="fixed inset-y-0 right-0 left-auto m-0 h-dvh max-h-dvh w-full max-w-xl overflow-y-auto overscroll-contain bg-[var(--surface)] text-sm text-[var(--ink)] shadow-2xl backdrop:bg-black/55 [overflow-wrap:anywhere]"
    >
      <header className="sticky top-0 z-10 border-b border-[var(--line)] bg-[var(--surface)] p-4">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-xl font-semibold" id="crm-title">
            {card?.name || (id === "new" ? "Nova integradora" : "Ficha da integradora")}
            {card?.archived && " · Arquivada"}
          </h2>
          <Button size="icon" variant="ghost" disabled={busy} aria-label="Fechar ficha" onClick={close}>
            <X aria-hidden="true" />
          </Button>
        </div>
        {card && (
          <div className="flex flex-wrap gap-1">
            {(card.archived ? ["Resumo", "Empresa"] : ["Resumo", "Dados e ação", "Empresa"]).map((t) => (
              <Button
                key={t}
                disabled={busy}
                size="sm"
                variant={t === tab ? "navy" : "ghost"}
                aria-pressed={t === tab}
                onClick={() => {
                  setTab(t);
                  setError("");
                  setMessage("");
                  dialog.current?.scrollTo(0, 0);
                }}
              >
                {t}
              </Button>
            ))}
          </div>
        )}
      </header>
      <div className="px-5">
        {error && (
          <p role="alert" className="mt-3 rounded-lg border border-[var(--danger-border)] bg-[var(--danger-bg)] p-3 text-[var(--danger-text)]">
            {error}
          </p>
        )}
        <p role="status" className="mt-2 text-[var(--ink-muted)]">
          {busy ? "Salvando…" : !error && !card && id !== "new" ? "Carregando…" : message}
        </p>
      </div>
      <fieldset
        disabled={busy}
        key={card?.version}
        className="min-w-0 p-5 [&_form]:space-y-3 [&_h3]:text-base [&_h3]:font-semibold [&_label]:block [&_label]:min-w-0 [&_label]:font-medium [&_:is(input,textarea,select)]:mt-1 [&_:is(input,textarea,select)]:block [&_:is(input,textarea,select)]:min-h-11 [&_:is(input,textarea,select)]:w-full [&_:is(input,textarea,select)]:rounded-lg [&_:is(input,textarea,select)]:border [&_:is(input,textarea,select)]:border-[var(--line)] [&_:is(input,textarea,select)]:bg-[var(--surface)] [&_:is(input,textarea,select)]:px-3 [&_textarea]:py-2"
      >
        {tab === "Dados e ação" && (
          <CrmFields
            card={card}
            currentUser={currentUser}
            owners={owners}
            submit={(fields) =>
              void run(card ? changeCard(card, { action: "edit", fields }) : createCard(fields), "Resumo")
            }
          />
        )}
        {card && tab === "Empresa" && <CrmCompany card={card} save={save} />}
        {card && tab === "Resumo" && !card.archived && !card.linked && (
          <a href={`/admin/convites?ficha=${card.id}`} className="app-focus mb-3 inline-flex min-h-11 items-center rounded-lg border px-3 font-semibold hover:underline">
            Gerar convite do beta
          </a>
        )}
        {card && tab === "Resumo" && <Overview card={card} owners={owners} save={save} />}
      </fieldset>
    </dialog>
  );
}
