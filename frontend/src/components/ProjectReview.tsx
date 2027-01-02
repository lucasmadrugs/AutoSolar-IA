"use client";

import { useId, useState } from "react";
import { CheckCheck, CircleCheck, FileText, MessageSquare, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogBody, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import type { ProjectAutosaveCoordinator } from "@/hooks/useProjectAutosave";
import { ApiResponseError, getProjectReview, recordProjectReview } from "@/lib/api";
import type { ProjectReviewEvent, ProjectReviewTimeline } from "@/lib/types";

const labels = {
  comment: "Comentário",
  approval: "Aprovação interna",
  CREATE_PROJECT: "Projeto criado",
  DUPLICATE_PROJECT: "Projeto criado por duplicação",
  UPDATE_PROJECT: "Projeto atualizado",
  UPDATE_PROJECT_CRM: "Acompanhamento atualizado",
  DOWNLOAD_PROPOSAL_PDF: "Proposta baixada em PDF",
} satisfies Record<ProjectReviewEvent["kind"], string>;

function When({ at }: { at: string }) {
  return <time dateTime={at}>{new Date(at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</time>;
}

function Timeline({ events }: { events: ProjectReviewEvent[] }) {
  if (!events.length) return <p className="text-[var(--ink-muted)]">Nenhum evento registrado.</p>;
  return (
    <ol className="space-y-0">
      {events.map((event) => {
        const Icon = event.kind === "approval" ? CircleCheck : event.kind === "comment" ? MessageSquare : FileText;
        return (
          <li key={event.id} className="group relative flex gap-3 pb-5 last:pb-0">
            <span aria-hidden="true" className="absolute top-8 bottom-0 left-4 border-l border-[var(--border)] group-last:hidden" />
            <span className="grid size-8 shrink-0 place-items-center rounded-full bg-[var(--surface-subtle)]">
              <Icon className="size-4" aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1 [overflow-wrap:anywhere]">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                <strong>{labels[event.kind]}{event.version != null && ` · v${event.version}`}</strong>
                <span className="text-xs text-[var(--ink-muted)]"><When at={event.created_at} /></span>
              </div>
              <p className="text-xs text-[var(--ink-muted)]">{event.author}</p>
              {event.body && <p className="mt-2 whitespace-pre-wrap leading-relaxed">{event.body}</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

type Props = {
  code: string;
  coordinator: Pick<ProjectAutosaveCoordinator, "projectId" | "versao" | "getVersao" | "flushAll" | "enqueueWrite" | "isBlockedByConflictOrTab">;
};

export function ProjectReview({ code, coordinator }: Props) {
  const id = useId();
  const { projectId, versao } = coordinator;
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<ProjectReviewTimeline | null>(null);
  const [draft, setDraft] = useState("");
  const [confirm, setConfirm] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const approved = data?.latest_approval;
  const stale = data && data.version !== versao;

  async function load(before?: string) {
    setBusy(true);
    setError("");
    setConfirm(null);
    try {
      const next = await getProjectReview(projectId, before);
      setData((prev) => before && prev && prev.version === next.version
        ? { ...next, events: [...prev.events, ...next.events] } : next);
    } catch (e) {
      setData(null);
      setError(e instanceof ApiResponseError ? e.message : "Não foi possível carregar a revisão.");
    } finally {
      setBusy(false);
    }
  }

  async function submit(kind: "comment" | "approval") {
    if (busy || !data || stale || (kind === "approval" && confirm !== data.version)) return;
    setBusy(true);
    setNotice("");
    setError("");
    setConfirm(null);
    try {
      if (!(await coordinator.flushAll())) {
        setError("Resolva as alterações pendentes no projeto e tente novamente.");
        return;
      }
      const version = data.version;
      // Nunca sincronizar o editor pela leitura da revisão, que não inclui o conteúdo do projeto.
      await coordinator.enqueueWrite(async () => {
        if (coordinator.isBlockedByConflictOrTab() || coordinator.getVersao() !== version) {
          throw new ApiResponseError(409, "A versão mudou. Confira o projeto e atualize a revisão.");
        }
        await recordProjectReview(projectId, kind === "comment" ? { kind, version, body: draft.trim() } : { kind, version });
      });
      if (kind === "comment") setDraft("");
      setNotice(kind === "comment" ? "Comentário registrado." : `Versão ${version} aprovada internamente.`);
      await load();
    } catch (e) {
      setError(e instanceof ApiResponseError ? e.message : "Não foi possível confirmar o registro. Atualize a revisão antes de tentar de novo.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button type="button" variant="outline" size="sm" className="min-h-11" disabled={busy && !open} aria-haspopup="dialog"
        onClick={() => { setOpen(true); setData(null); setNotice(""); void load(); }}>
        <CheckCheck aria-hidden="true" /> Revisão interna
      </Button>
      <Dialog open={open} onOpenChange={setOpen} labelledBy={id} className="w-[min(640px,94vw)]">
        <DialogHeader onClose={() => setOpen(false)}>
          <DialogTitle id={id}>Revisão interna · {code}</DialogTitle>
          <DialogDescription>Somente a equipe desta conta vê a revisão. A aprovação não substitui o aceite do cliente nem a homologação.</DialogDescription>
        </DialogHeader>
        <DialogBody className="space-y-5 px-4 text-sm text-[var(--ink)] sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p role="status">{busy ? "Atualizando revisão…" : notice}</p>
            <Button type="button" variant="ghost" size="sm" disabled={busy} onClick={() => { setNotice(""); void load(); }}>
              <RefreshCw aria-hidden="true" /> Atualizar
            </Button>
          </div>
          {error && <p role="alert">{error}</p>}
          {data && (
            <>
              <section className="space-y-2 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-4">
                <h3 className="font-bold">
                  Versão {data.version} · {approved?.version === data.version ? "Aprovada internamente" : "Aguardando aprovação"}
                </h3>
                {approved && (
                  <p className="text-[var(--ink-muted)] [overflow-wrap:anywhere]">
                    {approved.version !== data.version && `Aprovação anterior da versão ${approved.version} · `}
                    {approved.author} · <When at={approved.created_at} />
                  </p>
                )}
                {stale ? (
                  <p role="alert">A versão aberta é diferente. Atualize a revisão ou recarregue o projeto para conferir as alterações.</p>
                ) : approved?.version !== data.version && (
                  confirm === data.version ? (
                    <>
                      <p>Você revisou a versão salva? Uma nova versão exigirá outra aprovação.</p>
                      <div className="flex flex-wrap gap-2">
                        <Button type="button" variant="navy" onClick={() => void submit("approval")}>Confirmar aprovação</Button>
                        <Button type="button" variant="outline" onClick={() => setConfirm(null)}>Cancelar</Button>
                      </div>
                    </>
                  ) : (
                    <Button type="button" variant="navy" disabled={busy} onClick={() => setConfirm(data.version)}>
                      Aprovar versão {data.version}
                    </Button>
                  )
                )}
              </section>
              <div className="space-y-2">
                <label className="font-semibold" htmlFor={`${id}-comment`}>Comentário interno</label>
                <Textarea id={`${id}-comment`} maxLength={2000} value={draft} readOnly={busy}
                  onChange={(e) => setDraft(e.target.value)} placeholder="O que a equipe precisa conferir?" />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs text-[var(--ink-muted)]">{draft.length} / 2000</span>
                  <Button type="button" variant="outline" disabled={busy || !!stale || !draft.trim()} onClick={() => void submit("comment")}>
                    Comentar
                  </Button>
                </div>
              </div>
              <section aria-label="Linha do tempo" className="space-y-4 border-t border-[var(--border)] pt-4">
                <h3 className="font-bold">Linha do tempo</h3>
                <Timeline events={data.events} />
                {data.next_cursor && (
                  <Button type="button" variant="secondary" disabled={busy} onClick={() => void load(data.next_cursor ?? undefined)}>
                    Ver eventos anteriores
                  </Button>
                )}
              </section>
            </>
          )}
        </DialogBody>
      </Dialog>
    </>
  );
}
