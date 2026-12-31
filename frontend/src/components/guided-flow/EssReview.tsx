"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ProjectAutosaveCoordinator } from "@/hooks/useProjectAutosave";
import { ApiResponseError, confirmEssItem, getProjectGuidedFlow, uploadGuidedFlowDocument } from "@/lib/api";
import type { EssReviewReport, GuidedFlowResponse } from "@/lib/types";

type Props = {
  projectId: string;
  report: EssReviewReport;
  deadlines: string[];
  onFlowUpdated: (flow: GuidedFlowResponse) => void;
  coordinator?: ProjectAutosaveCoordinator | null;
};
type Item = EssReviewReport["items"][number];
const actionStyle = "h-auto min-h-11 max-w-full whitespace-normal py-2 [overflow-wrap:anywhere]";

export function EssReview({ projectId, report, deadlines, onFlowUpdated, coordinator = null }: Props) {
  const [reference, setReference] = useState("");
  const [busy, setBusy] = useState("");
  const [editing, setEditing] = useState("");
  const [error, setError] = useState<{ id: string; reload: boolean; message: string } | null>(null);
  const [focusTarget, setFocusTarget] = useState<{ id: string; selector?: string } | null>(null);
  const panel = useRef<HTMLDivElement>(null);
  const pending = report.items.filter((i) => !i.confirmed).length;

  // O próximo frame pode anteceder a montagem do botão de recuperação do 409.
  useLayoutEffect(() => {
    if (!focusTarget) return;
    const root = panel.current;
    const row = root?.querySelector(`[data-ess="${focusTarget.id}"]`);
    (row?.querySelector<HTMLElement>(focusTarget.selector ?? "h3") ?? root)?.focus();
  }, [focusTarget]);

  function edit(id: string) {
    setEditing(id);
    setReference("");
    setError(null);
  }

  async function submit(item: Item, work: () => Promise<GuidedFlowResponse>, refresh = false) {
    if (busy) return;
    setBusy(item.id);
    setError(null);
    try {
      const next = await work();
      edit("");
      coordinator?.syncServerVersion(next.project_versao, {
        section: "revisao_final",
        broadcast: true,
        markSaved: true,
      });
      onFlowUpdated(next);
      setFocusTarget({ id: item.id });
    } catch (err) {
      const status = err instanceof ApiResponseError ? err.status : 0;
      const reload = refresh || status === 409 || status === 503;
      const message = status === 503
        ? "O serviço está indisponível ou a limpeza do anexo ficou pendente. Recarregue e confira qual PDF está salvo antes de enviar novamente."
        : reload
        ? "A revisão pode estar desatualizada. Recarregue antes de prosseguir."
        : status === 403
          ? "Somente o administrador da integradora pode registrar a conferência."
          : status === 422 || status === 400
            ? "Confira o documento, o formato do PDF e os dados deste item."
            : "Não foi possível salvar. Confira a conexão e tente novamente.";
      setError({ id: item.id, reload, message });
      setFocusTarget({ id: item.id, selector: reload ? "[data-reload]" : "[role=alert]" });
    } finally {
      setBusy("");
    }
  }

  function confirm(item: Item, choice: string) {
    if (
      !window.confirm(
        [item.text, item.choices[choice], "Registrar esta declaração com sua conta e a data de hoje?"].join(
          "\n\n",
        ),
      )
    )
      return;
    void submit(item, () =>
      confirmEssItem(
        projectId,
        {
          fingerprint: report.fingerprint,
          item: item.id,
          choice,
          reference: choice === "gov_br_aceite" ? reference.trim() : undefined,
        },
        { versaoBase: coordinator?.getVersao() },
      ),
    );
  }

  function upload(item: Item, file: File) {
    const evidence = item.evidence;
    if (!evidence) return;
    if (
      !window.confirm(
        evidence.present
          ? "Substituir o PDF anterior e refazer as conferências do projeto?"
          : "Anexar o PDF? A alteração exigirá nova conferência dos itens já revisados.",
      )
    )
      return;
    void submit(item, async () => {
      const up = await uploadGuidedFlowDocument(
        projectId,
        evidence.kind,
        file,
        evidence.stored_sha256,
        { versaoBase: coordinator?.getVersao() },
      );
      const nextVer = up.project_versao ? Number(up.project_versao) : undefined;
      if (nextVer && Number.isInteger(nextVer)) {
        coordinator?.syncServerVersion(nextVer, {
          section: "revisao_final",
          broadcast: true,
          markSaved: true,
        });
      }
      return getProjectGuidedFlow(projectId);
    });
  }

  return (
    <Card ref={panel} tabIndex={-1} className="min-w-0 [overflow-wrap:anywhere]">
      <CardHeader>
        <CardTitle className="text-base">Conferência da Energisa Sul-Sudeste</CardTitle>
        <p className="text-sm font-semibold">{report.notice}</p>
        {report.scope_notice && <p role="alert">{report.scope_notice}</p>}
        <CardDescription>
          {report.sources.vigencia ?? report.sources.norm}{" "}
          {!report.sources.vigencia_confirmada && "Vigência ainda não confirmada."}
        </CardDescription>
        <p className="text-sm">
          Anexe os documentos aplicáveis antes de confirmar. A conferência é humana. O sistema verifica o
          arquivo e registra a declaração, sem autenticar o certificado ou a assinatura.
        </p>
        <p aria-live="polite" className="text-sm font-semibold">
          {pending} de {report.items.length} por conferir
        </p>
        {report.revision_changed && (
          <p role="alert">
            A norma ou modelo mudou ou a versão anterior não foi registrada. Confira as pendências e gere
            novamente os documentos afetados.
          </p>
        )}
        {!!report.allocation_errors?.length && (
          <div role="alert" className="text-sm text-[var(--danger-text)]">
            <strong>Corrija o rateio no Anexo III</strong>
            <ul>
              {report.allocation_errors.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          </div>
        )}
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <ul className="list-disc space-y-1 pl-5">
          {report.notices.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
        <details>
          <summary className="app-focus inline-flex min-h-11 cursor-pointer items-center py-1 font-semibold sm:min-h-9">Prazos de acompanhamento</summary>
          {deadlines.map((d) => (
            <p key={d}>{d}</p>
          ))}
        </details>
        {report.items.map((item) => {
          const issue = error?.id === item.id ? error : null;
          const evidence = item.evidence;
          return (
            <section
              key={item.id}
              data-ess={item.id}
              aria-busy={busy === item.id}
              className="min-w-0 space-y-2 border-t border-[var(--line)] pt-3"
            >
              <h3 tabIndex={-1} className="rounded font-semibold focus:outline-[3px] focus:outline-offset-2 focus:outline-[var(--focus-ring)]">
                {item.title} {item.stale && "· Refazer conferência"}
              </h3>
              <p className="text-xs text-[var(--ink-muted)]">{item.level}</p>
              <p>{item.text}</p>
              {evidence && (
                <label className="block text-xs">
                  {evidence.sha256
                    ? `PDF vinculado · SHA-256 ${evidence.sha256.slice(0, 12)}… · Substituir`
                    : evidence.present
                      ? "PDF indisponível ou alterado. Substitua o arquivo."
                      : "Anexe um PDF de até 15 páginas para confirmar."}
                  <input
                    type="file"
                    accept="application/pdf"
                    className="app-focus mt-1 block min-h-11 w-full max-w-full rounded file:min-h-11"
                    disabled={!!busy || !!issue?.reload}
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      event.target.value = "";
                      if (file) upload(item, file);
                    }}
                  />
                </label>
              )}
              {item.confirmed && item.choice && item.at && (
                <p className="font-semibold text-[var(--success-text)]">
                  {item.choices[item.choice]} · Registro de {new Date(item.at).toLocaleString("pt-BR")}{" "}
                  {item.by && <>por {item.actor_name || item.by} (administrador da integradora)</>}
                  {item.reference && <> · Referência {item.reference}</>}
                </p>
              )}
              {item.confirmed && editing !== item.id ? (
                <Button
                  type="button"
                  variant="ghost"
                  className={actionStyle}
                  disabled={!!busy}
                  onClick={() => edit(item.id)}
                >
                  Rever declaração
                </Button>
              ) : (
                <>
                  {Object.entries(item.choices).map(([choice, label]) => (
                    <div key={choice} className="space-y-2">
                      {choice === "gov_br_aceite" && (
                        <label className="block">
                          Referência do aceite expresso para gov.br (protocolo, sem dados pessoais)
                          <input
                            className="app-focus mt-1 block min-h-11 w-full rounded border border-[var(--border)] bg-[var(--surface)] p-2"
                            disabled={!!busy}
                            value={reference}
                            maxLength={100}
                            aria-describedby={`ess-govbr-help-${item.id}`}
                            aria-invalid={reference.length > 0 && reference.trim().length < 3 ? true : undefined}
                            onChange={(e) => setReference(e.target.value)}
                          />
                          <span id={`ess-govbr-help-${item.id}`} className="mt-1 block text-xs text-[var(--ink-muted)]">
                            Informe ao menos 3 caracteres para habilitar a confirmação.
                          </span>
                        </label>
                      )}
                      <Button
                        type="button"
                        variant="outline"
                        className={actionStyle}
                        disabled={
                          !!busy ||
                          !!issue?.reload ||
                          !!(evidence && !evidence.sha256) ||
                          (item.id === "compensacao" && !!report.allocation_errors?.length) ||
                          (choice === "gov_br_aceite" && reference.trim().length < 3)
                        }
                        onClick={() => confirm(item, choice)}
                      >
                        {label}
                      </Button>
                    </div>
                  ))}
                  {editing === item.id && (
                    <Button
                      type="button"
                      variant="ghost"
                      disabled={!!busy}
                      className={actionStyle}
                      onClick={() => {
                        edit("");
                        setFocusTarget({ id: item.id });
                      }}
                    >
                      Cancelar
                    </Button>
                  )}
                </>
              )}
              {busy === item.id && <p role="status">Atualizando conferência…</p>}
              {issue && (
                <div tabIndex={-1} role="alert" className="rounded text-[var(--danger-text)] focus:outline-[3px] focus:outline-offset-2 focus:outline-[var(--focus-ring)]">
                  {issue.message}
                  {issue.reload && (
                    <Button
                      type="button"
                      data-reload
                      className={actionStyle}
                      disabled={!!busy}
                      onClick={() => submit(item, () => getProjectGuidedFlow(projectId), true)}
                    >
                      Recarregar revisão
                    </Button>
                  )}
                </div>
              )}
            </section>
          );
        })}
      </CardContent>
    </Card>
  );
}
