"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  History,
  KeyRound,
  Loader2,
  Search,
  ShieldAlert,
  ShieldCheck,
  UserX,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  CNPJ_STATUS_LABELS,
  GRANT_LABELS,
  SUSPENSION_LABELS,
  createEntitlementGrant,
  getEntitlementCompanyDetail,
  listEntitlementCompanies,
  reactivateEntitlementCompany,
  reactivateEntitlementUser,
  revokeEntitlementGrant,
  suspendEntitlementCompany,
  suspendEntitlementUser,
  type EntitlementCompanyDetail,
  type EntitlementCompanyListResponse,
  type GrantEventType,
  type SuspensionScope,
} from "@/lib/admin-entitlements";
import { formatDateTimeSaoPaulo } from "@/lib/admin-format";

type PendingConfirm =
  | {
      kind: "grant";
      title: string;
      description: string;
      eventType: GrantEventType;
      expiresAtIso: string | null;
      reason: string;
    }
  | {
      kind: "revoke";
      title: string;
      description: string;
      eventId: string;
      reason: string;
    }
  | {
      kind: "suspend_company";
      title: string;
      description: string;
      scope: SuspensionScope;
      reason: string;
    }
  | {
      kind: "reactivate_company";
      title: string;
      description: string;
      reason: string;
    }
  | {
      kind: "suspend_user";
      title: string;
      description: string;
      userId: string;
      scope: SuspensionScope;
      reason: string;
    }
  | {
      kind: "reactivate_user";
      title: string;
      description: string;
      userId: string;
      reason: string;
    };

const selectClass =
  "min-h-10 w-full rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] px-3 text-sm text-[var(--ink)]";

function ConfirmActionDialog({
  pending,
  busy,
  onCancel,
  onConfirm,
}: {
  pending: PendingConfirm | null;
  busy: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (pending && !dialog.open) {
      dialog.showModal();
    } else if (!pending && dialog.open) {
      dialog.close();
    }
  }, [pending]);

  return (
    <dialog
      ref={ref}
      aria-labelledby="entitlement-confirm-title"
      aria-describedby="entitlement-confirm-desc"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onCancel();
      }}
      className="surface-glass-dialog m-auto w-[min(92vw,30rem)] rounded-[var(--radius-chrome-md)] p-0 text-[var(--ink)]"
    >
      {pending && (
        <div className="space-y-4 p-6">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-[var(--amber-500)]/30 bg-[var(--amber-bg)] text-[var(--amber-700)]">
              <ShieldAlert className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <h2 id="entitlement-confirm-title" className="text-base font-bold leading-snug">
                {pending.title}
              </h2>
              <p id="entitlement-confirm-desc" className="text-sm text-[var(--ink-muted)]">
                {pending.description}
              </p>
            </div>
          </div>

          <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3 text-xs text-[var(--ink)]">
            <span className="font-semibold text-[var(--ink-muted)]">Motivo registrado: </span>
            {pending.reason}
          </div>

          <p className="text-xs text-[var(--ink-muted)]">
            Esta ação é registrada no livro imutável de concessões com seu usuário e data/hora. Nenhum dado do cliente é apagado.
          </p>

          <div className="flex flex-col-reverse gap-2 pt-1 sm:flex-row sm:justify-end">
            <Button type="button" variant="outline" autoFocus disabled={busy} onClick={onCancel}>
              Cancelar
            </Button>
            <Button type="button" variant="navy" loading={busy} onClick={onConfirm}>
              Confirmar ação
            </Button>
          </div>
        </div>
      )}
    </dialog>
  );
}

export function EntitlementsPanel() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const selectedId = searchParams.get("company");

  const [term, setTerm] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const listKey = `${search}::${page}`;
  const [listState, setListState] = useState<{
    key: string;
    data: EntitlementCompanyListResponse | null;
    error: string;
  } | null>(null);
  const listing = listState?.key === listKey ? listState.data : null;
  const listError = listState?.key === listKey ? listState.error : "";
  const listLoading = !selectedId && listState?.key !== listKey;

  const [detailState, setDetailState] = useState<{
    id: string;
    data: EntitlementCompanyDetail | null;
    error: string;
  } | null>(null);
  const detail = selectedId && detailState?.id === selectedId ? detailState.data : null;
  const detailError = selectedId && detailState?.id === selectedId ? detailState.error : "";
  const detailLoading = Boolean(selectedId) && detailState?.id !== selectedId;
  const setDetail = (data: EntitlementCompanyDetail) =>
    setDetailState({ id: data.company_id, data, error: "" });

  const [feedback, setFeedback] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const [grantType, setGrantType] = useState<GrantEventType>("grant_extra_free_project");
  const [grantExpires, setGrantExpires] = useState("");
  const [grantReason, setGrantReason] = useState("");

  const [revokeReasonById, setRevokeReasonById] = useState<Record<string, string>>({});
  const [companyScope, setCompanyScope] = useState<SuspensionScope>("extraction");
  const [companyReason, setCompanyReason] = useState("");
  const [userScopeById, setUserScopeById] = useState<Record<string, SuspensionScope>>({});
  const [userReasonById, setUserReasonById] = useState<Record<string, string>>({});

  const [pending, setPending] = useState<PendingConfirm | null>(null);
  const [mutating, setMutating] = useState(false);

  useEffect(() => {
    if (selectedId) return;
    let active = true;
    listEntitlementCompanies({ search, page, pageSize: 20 })
      .then((data) => {
        if (active) setListState({ key: listKey, data, error: "" });
      })
      .catch((err) => {
        if (active) {
          setListState({
            key: listKey,
            data: null,
            error: err instanceof Error ? err.message : "Erro ao carregar empresas.",
          });
        }
      });
    return () => {
      active = false;
    };
  }, [selectedId, search, page, listKey]);

  useEffect(() => {
    if (!selectedId) return;
    let active = true;
    getEntitlementCompanyDetail(selectedId)
      .then((data) => {
        if (active) setDetailState({ id: selectedId, data, error: "" });
      })
      .catch((err) => {
        if (active) {
          setDetailState({
            id: selectedId,
            data: null,
            error: err instanceof Error ? err.message : "Erro ao carregar empresa.",
          });
        }
      });
    return () => {
      active = false;
    };
  }, [selectedId]);

  async function executePending() {
    if (!pending || !detail) return;
    setMutating(true);
    setFeedback(null);
    try {
      if (pending.kind === "grant") {
        const res = await createEntitlementGrant(detail.company_id, {
          event_type: pending.eventType,
          reason: pending.reason,
          expires_at: pending.expiresAtIso,
        });
        setDetail(res.detail);
        setGrantReason("");
        setGrantExpires("");
        setFeedback({ kind: "success", text: `Concessão registrada (${GRANT_LABELS[pending.eventType]}).` });
      } else if (pending.kind === "revoke") {
        const res = await revokeEntitlementGrant(pending.eventId, pending.reason);
        setDetail(res.detail);
        setRevokeReasonById((prev) => ({ ...prev, [pending.eventId]: "" }));
        setFeedback({ kind: "success", text: "Concessão revogada no livro imutável." });
      } else if (pending.kind === "suspend_company") {
        const res = await suspendEntitlementCompany(detail.company_id, {
          scope: pending.scope,
          reason: pending.reason,
        });
        setDetail(res.detail);
        setCompanyReason("");
        setFeedback({ kind: "success", text: "Empresa suspensa com motivo registrado." });
      } else if (pending.kind === "reactivate_company") {
        const res = await reactivateEntitlementCompany(detail.company_id, pending.reason);
        setDetail(res.detail);
        setCompanyReason("");
        setFeedback({ kind: "success", text: "Empresa reativada com sucesso." });
      } else if (pending.kind === "suspend_user") {
        const res = await suspendEntitlementUser(pending.userId, {
          scope: pending.scope,
          reason: pending.reason,
        });
        setDetail(res.detail);
        setUserReasonById((prev) => ({ ...prev, [pending.userId]: "" }));
        setFeedback({ kind: "success", text: "Usuário suspenso com motivo registrado." });
      } else if (pending.kind === "reactivate_user") {
        const res = await reactivateEntitlementUser(pending.userId, pending.reason);
        setDetail(res.detail);
        setUserReasonById((prev) => ({ ...prev, [pending.userId]: "" }));
        setFeedback({ kind: "success", text: "Usuário reativado com sucesso." });
      }
      setPending(null);
    } catch (err) {
      setPending(null);
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Não foi possível registrar a ação.",
      });
    } finally {
      setMutating(false);
    }
  }

  if (selectedId) {
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-center gap-3">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => router.push("/admin/concessoes")}
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Voltar à lista
          </Button>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-[var(--ink)]">
              {detail?.company_name || "Concessões da empresa"}
            </h1>
            <p className="text-xs text-[var(--ink-muted)]">
              Livro imutável por CNPJ · ações reversíveis · zero cobrança ou exclusão de dados
            </p>
          </div>
        </div>

        {feedback && (
          <StatusAlert
            severity={feedback.kind === "success" ? "success" : "blocking"}
            severityLabel={feedback.kind === "success" ? "Registrado" : "Bloqueado"}
            title={feedback.kind === "success" ? "Ação concluída" : "Atenção"}
            description={feedback.text}
          />
        )}

        {detailLoading && (
          <div role="status" className="flex items-center gap-2 py-12 text-sm text-[var(--ink-muted)]">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            Carregando livro da empresa…
          </div>
        )}

        {detailError && (
          <StatusAlert
            severity="blocking"
            severityLabel="Erro"
            title="Não foi possível carregar"
            description={detailError}
          />
        )}

        {detail && !detailLoading && (
          <div className="space-y-5">
            <Card>
              <CardHeader className="pb-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-base">Resumo do direito por CNPJ</CardTitle>
                  <div className="flex flex-wrap gap-2">
                    <Badge variant={detail.cnpj_verified ? "default" : "outline"}>
                      CNPJ: {CNPJ_STATUS_LABELS[detail.cnpj_status]}
                    </Badge>
                    {detail.has_beta_invite && (
                      <Badge variant="outline">Convite beta ativo</Badge>
                    )}
                    {detail.has_active_access_window && (
                      <Badge variant="outline">
                        Acesso liberado até{" "}
                        {detail.active_access_window_expires_at
                          ? formatDateTimeSaoPaulo(detail.active_access_window_expires_at)
                          : "sem data"}
                      </Badge>
                    )}
                    {detail.suspension_scope && (
                      <Badge variant="destructive">
                        Suspensa ({detail.suspension_scope})
                      </Badge>
                    )}
                  </div>
                </div>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <p className="text-xs text-[var(--ink-muted)]">CNPJ mascarado</p>
                  <p className="font-mono text-sm font-semibold">{detail.cnpj_masked || "Não informado"}</p>
                </div>
                <div>
                  <p className="text-xs text-[var(--ink-muted)]">Projetos grátis (usados / total)</p>
                  <p className="text-sm font-semibold tabular-nums">
                    {detail.free_slots_used} / {detail.free_slots_total} ({detail.free_slots_remaining} livre(s))
                  </p>
                </div>
                <div>
                  <p className="text-xs text-[var(--ink-muted)]">Extrações registradas</p>
                  <p className="text-sm font-semibold tabular-nums">{detail.extractions_summary.total}</p>
                </div>
                <div>
                  <p className="text-xs text-[var(--ink-muted)]">Projetos atuais</p>
                  <p className="text-sm font-semibold tabular-nums">{detail.projects_count}</p>
                </div>
              </CardContent>
            </Card>

            {detail.fraud_alerts.length > 0 && (
              <Card className="border-amber-300 bg-amber-50/70">
                <CardHeader className="pb-2">
                  <CardTitle className="flex items-center gap-2 text-base text-amber-950">
                    <AlertTriangle className="h-4 w-4 text-amber-700" aria-hidden="true" />
                    Sinais antifraude para revisão humana ({detail.fraud_alerts.length})
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2 text-sm text-amber-950">
                  <p className="text-xs">
                    Sinais nunca bloqueiam automaticamente. Empresas legítimas podem compartilhar o mesmo RT.
                  </p>
                  <ul className="space-y-1.5">
                    {detail.fraud_alerts.map((alert) => (
                      <li
                        key={alert.signal_type}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-white/70 px-3 py-2 text-xs"
                      >
                        <span className="font-semibold">{alert.signal_label}</span>
                        <span>
                          Compartilhado entre <strong>{alert.distinct_cnpjs_count}</strong> CNPJs que
                          consumiram projeto grátis
                          {alert.last_seen_at ? ` · visto em ${formatDateTimeSaoPaulo(alert.last_seen_at)}` : ""}
                        </span>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            )}

            <div className="grid gap-5 lg:grid-cols-2">
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <KeyRound className="h-4 w-4 text-[var(--amber-700)]" aria-hidden="true" />
                    Ceder direito ou convite
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <form
                    className="space-y-3"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const reason = grantReason.trim();
                      if (reason.length < 3) {
                        setFeedback({ kind: "error", text: "Informe um motivo com pelo menos 3 caracteres." });
                        return;
                      }
                      let expiresAtIso: string | null = null;
                      if (grantType === "grant_access_window") {
                        if (!grantExpires) {
                          setFeedback({
                            kind: "error",
                            text: "Informe a data de fim para o período de uso liberado.",
                          });
                          return;
                        }
                        const parsed = new Date(grantExpires);
                        if (Number.isNaN(parsed.getTime())) {
                          setFeedback({ kind: "error", text: "Data de validade inválida." });
                          return;
                        }
                        expiresAtIso = parsed.toISOString();
                      } else if (grantExpires) {
                        const parsed = new Date(grantExpires);
                        if (!Number.isNaN(parsed.getTime())) expiresAtIso = parsed.toISOString();
                      }
                      setPending({
                        kind: "grant",
                        title: `Confirmar ${GRANT_LABELS[grantType]}`,
                        description: `Empresa: ${detail.company_name}${expiresAtIso ? ` · válido até ${formatDateTimeSaoPaulo(expiresAtIso)}` : ""}.`,
                        eventType: grantType,
                        expiresAtIso,
                        reason,
                      });
                    }}
                  >
                    <label className="block space-y-1 text-xs font-semibold text-[var(--ink-muted)]">
                      <span>Tipo de concessão</span>
                      <select
                        className={selectClass}
                        value={grantType}
                        onChange={(e) => setGrantType(e.target.value as GrantEventType)}
                      >
                        <option value="grant_extra_free_project">Projeto grátis extra</option>
                        <option value="grant_access_window">Período de uso liberado (com data fim)</option>
                        <option value="grant_beta_invite">Convite beta</option>
                      </select>
                    </label>
                    <label className="block space-y-1 text-xs font-semibold text-[var(--ink-muted)]">
                      <span>
                        Validade {grantType === "grant_access_window" ? "(obrigatória)" : "(opcional)"}
                      </span>
                      <Input
                        type="datetime-local"
                        value={grantExpires}
                        required={grantType === "grant_access_window"}
                        onChange={(e) => setGrantExpires(e.target.value)}
                      />
                    </label>
                    <label className="block space-y-1 text-xs font-semibold text-[var(--ink-muted)]">
                      <span>Motivo obrigatório</span>
                      <textarea
                        rows={2}
                        minLength={3}
                        maxLength={500}
                        required
                        value={grantReason}
                        onChange={(e) => setGrantReason(e.target.value)}
                        placeholder="Ex.: Parceria beta fechada ou correção excepcional"
                        className="w-full rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] p-2.5 text-sm font-normal text-[var(--ink)]"
                      />
                    </label>
                    <Button type="submit" variant="navy" disabled={mutating}>
                      Registrar concessão
                    </Button>
                  </form>

                  {detail.grants.length > 0 && (
                    <div className="space-y-2 border-t border-[var(--border)] pt-3">
                      <p className="text-xs font-semibold text-[var(--ink-muted)]">Concessões registradas</p>
                      <ul className="space-y-2">
                        {detail.grants.map((grant) => (
                          <li
                            key={grant.id}
                            className="space-y-2 rounded-[var(--radius-control)] border border-[var(--border)] p-3 text-xs"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold">{GRANT_LABELS[grant.event_type]}</span>
                              <Badge variant={grant.revoked ? "outline" : "default"}>
                                {grant.revoked ? "Revogada" : "Ativa"}
                              </Badge>
                            </div>
                            <p className="text-[var(--ink-muted)]">
                              Por {grant.actor_nome || "admin"} em {formatDateTimeSaoPaulo(grant.created_at)}
                              {grant.expires_at ? ` · até ${formatDateTimeSaoPaulo(grant.expires_at)}` : ""}
                            </p>
                            <p>{grant.reason}</p>
                            {!grant.revoked && (
                              <div className="flex flex-col gap-2 sm:flex-row">
                                <Input
                                  aria-label={`Motivo para revogar ${GRANT_LABELS[grant.event_type]}`}
                                  placeholder="Motivo para revogar…"
                                  maxLength={500}
                                  value={revokeReasonById[grant.id] ?? ""}
                                  onChange={(e) =>
                                    setRevokeReasonById((prev) => ({
                                      ...prev,
                                      [grant.id]: e.target.value,
                                    }))
                                  }
                                />
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  onClick={() => {
                                    const reason = (revokeReasonById[grant.id] ?? "").trim();
                                    if (reason.length < 3) {
                                      setFeedback({
                                        kind: "error",
                                        text: "Informe um motivo com pelo menos 3 caracteres para revogar.",
                                      });
                                      return;
                                    }
                                    setPending({
                                      kind: "revoke",
                                      title: "Revogar concessão?",
                                      description: `Concessão "${GRANT_LABELS[grant.event_type]}" para ${detail.company_name}.`,
                                      eventId: grant.id,
                                      reason,
                                    });
                                  }}
                                >
                                  Revogar
                                </Button>
                              </div>
                            )}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <UserX className="h-4 w-4 text-[var(--danger)]" aria-hidden="true" />
                    Suspensão reversível da empresa
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="text-xs text-[var(--ink-muted)]">
                    Suspender bloqueia login ou extração conforme o escopo escolhido. Nenhum dado ou projeto é apagado e tudo pode ser reativado.
                  </p>
                  {detail.suspension_scope && (
                    <div className="rounded-[var(--radius-control)] border border-[var(--danger-border)] bg-[var(--danger-bg)] p-3 text-xs text-[var(--danger-text)]">
                      <strong>Suspensão ativa:</strong> {detail.suspension_scope}
                      {detail.suspended_at ? ` · desde ${formatDateTimeSaoPaulo(detail.suspended_at)}` : ""}
                      {detail.suspension_reason_public ? ` · ${detail.suspension_reason_public}` : ""}
                    </div>
                  )}
                  <label className="block space-y-1 text-xs font-semibold text-[var(--ink-muted)]">
                    <span>Escopo da suspensão</span>
                    <select
                      className={selectClass}
                      value={companyScope}
                      onChange={(e) => setCompanyScope(e.target.value as SuspensionScope)}
                    >
                      <option value="extraction">{SUSPENSION_LABELS.extraction}</option>
                      <option value="login">{SUSPENSION_LABELS.login}</option>
                    </select>
                  </label>
                  <label className="block space-y-1 text-xs font-semibold text-[var(--ink-muted)]">
                    <span>Motivo (exibido ao usuário suspenso)</span>
                    <textarea
                      rows={2}
                      maxLength={500}
                      value={companyReason}
                      onChange={(e) => setCompanyReason(e.target.value)}
                      placeholder="Explique de forma clara o motivo da suspensão ou reativação"
                      className="w-full rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] p-2.5 text-sm font-normal text-[var(--ink)]"
                    />
                  </label>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      disabled={mutating}
                      onClick={() => {
                        const reason = companyReason.trim();
                        if (reason.length < 3) {
                          setFeedback({ kind: "error", text: "Informe um motivo com pelo menos 3 caracteres." });
                          return;
                        }
                        setPending({
                          kind: "suspend_company",
                          title: "Suspender empresa?",
                          description: `Empresa: ${detail.company_name} · Escopo: ${SUSPENSION_LABELS[companyScope]}.`,
                          scope: companyScope,
                          reason,
                        });
                      }}
                    >
                      Suspender empresa
                    </Button>
                    {detail.suspension_scope && (
                      <Button
                        type="button"
                        variant="navy"
                        disabled={mutating}
                        onClick={() => {
                          const reason = companyReason.trim();
                          if (reason.length < 3) {
                            setFeedback({ kind: "error", text: "Informe um motivo com pelo menos 3 caracteres." });
                            return;
                          }
                          setPending({
                            kind: "reactivate_company",
                            title: "Reativar empresa?",
                            description: `Restaurar o acesso normal de ${detail.company_name}.`,
                            reason,
                          });
                        }}
                      >
                        <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                        Reativar empresa
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            </div>

            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Usuários da empresa ({detail.users.length})</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {detail.users.map((u) => {
                  const isPlatformAdmin = u.platform_role === "platform_admin";
                  const uScope = userScopeById[u.id] ?? "extraction";
                  const uReason = userReasonById[u.id] ?? "";
                  return (
                    <div
                      key={u.id}
                      className="flex flex-col gap-3 rounded-[var(--radius-control)] border border-[var(--border)] p-3 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0 space-y-0.5 text-xs">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold text-[var(--ink)]">{u.nome}</span>
                          <Badge variant="outline">{u.role}</Badge>
                          {u.platform_role && <Badge variant="outline">{u.platform_role}</Badge>}
                          {u.suspension_scope && (
                            <Badge variant="destructive">Suspenso ({u.suspension_scope})</Badge>
                          )}
                        </div>
                        <p className="truncate text-[var(--ink-muted)]">{u.email}</p>
                      </div>
                      {!isPlatformAdmin && (
                        <div className="flex flex-wrap items-center gap-2">
                          <select
                            aria-label={`Escopo de suspensão para ${u.nome}`}
                            className="min-h-9 rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] px-2 text-xs"
                            value={uScope}
                            onChange={(e) =>
                              setUserScopeById((prev) => ({
                                ...prev,
                                [u.id]: e.target.value as SuspensionScope,
                              }))
                            }
                          >
                            <option value="extraction">Extração</option>
                            <option value="login">Login</option>
                          </select>
                          <Input
                            aria-label={`Motivo para ${u.nome}`}
                            placeholder="Motivo…"
                            className="h-9 w-44 text-xs"
                            value={uReason}
                            onChange={(e) =>
                              setUserReasonById((prev) => ({ ...prev, [u.id]: e.target.value }))
                            }
                          />
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => {
                              const reason = uReason.trim();
                              if (reason.length < 3) {
                                setFeedback({
                                  kind: "error",
                                  text: "Informe um motivo com pelo menos 3 caracteres.",
                                });
                                return;
                              }
                              setPending({
                                kind: "suspend_user",
                                title: `Suspender ${u.nome}?`,
                                description: `Escopo: ${SUSPENSION_LABELS[uScope]}.`,
                                userId: u.id,
                                scope: uScope,
                                reason,
                              });
                            }}
                          >
                            Suspender
                          </Button>
                          {u.suspension_scope && (
                            <Button
                              type="button"
                              size="sm"
                              variant="navy"
                              onClick={() => {
                                const reason = uReason.trim();
                                if (reason.length < 3) {
                                  setFeedback({
                                    kind: "error",
                                    text: "Informe um motivo com pelo menos 3 caracteres.",
                                  });
                                  return;
                                }
                                setPending({
                                  kind: "reactivate_user",
                                  title: `Reativar ${u.nome}?`,
                                  description: "Restaurar o acesso normal deste usuário.",
                                  userId: u.id,
                                  reason,
                                });
                              }}
                            >
                              Reativar
                            </Button>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="flex items-center gap-2 text-base">
                  <History className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                  Histórico cronológico ({detail.timeline.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {Object.keys(detail.extractions_summary.by_type).length > 0 && (
                  <div className="flex flex-wrap gap-2 pb-1">
                    {Object.entries(detail.extractions_summary.by_type).map(([kind, count]) => (
                      <span
                        key={kind}
                        className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface-subtle)] px-2 py-1 font-mono text-[11px] text-[var(--ink-muted)]"
                      >
                        {kind}: {count}
                      </span>
                    ))}
                  </div>
                )}
                {detail.timeline.length === 0 ? (
                  <p className="text-sm text-[var(--ink-muted)]">
                    Nenhum evento registrado no livro para este CNPJ ainda.
                  </p>
                ) : (
                  <ol className="space-y-2">
                    {detail.timeline.map((item) => (
                      <li
                        key={`${item.kind}-${item.id}`}
                        className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/50 px-3 py-2.5 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-[var(--ink)]">{item.label}</span>
                          <span className="font-mono text-[11px] text-[var(--ink-muted)]">
                            {formatDateTimeSaoPaulo(item.occurred_at)}
                          </span>
                        </div>
                        <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[var(--ink-muted)]">
                          {item.actor_nome && <span>Autor: {item.actor_nome}</span>}
                          {item.project_id && (
                            <span className="font-mono">Projeto: {item.project_id.slice(0, 8)}</span>
                          )}
                          {item.scope && <span>Escopo: {item.scope}</span>}
                          {item.file_sha256_short && (
                            <span className="font-mono">SHA: {item.file_sha256_short}</span>
                          )}
                          {item.drift_fields.length > 0 && (
                            <span>Campos alterados: {item.drift_fields.join(", ")}</span>
                          )}
                          {item.distinct_cnpjs_count && (
                            <span>CNPJs distintos: {item.distinct_cnpjs_count}</span>
                          )}
                        </div>
                        {item.reason && <p className="mt-1 text-[var(--ink)]">{item.reason}</p>}
                      </li>
                    ))}
                  </ol>
                )}
              </CardContent>
            </Card>
          </div>
        )}

        <ConfirmActionDialog
          pending={pending}
          busy={mutating}
          onCancel={() => setPending(null)}
          onConfirm={() => void executePending()}
        />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold tracking-tight text-[var(--ink)]">
          Concessões e acesso
        </h1>
        <p className="text-sm text-[var(--ink-muted)]">
          Gerencie o primeiro projeto grátis por CNPJ, concessões manuais, alertas antifraude e suspensões reversíveis.
        </p>
      </header>

      <form
        className="surface-sheet flex flex-wrap items-center gap-3 p-3"
        onSubmit={(e) => {
          e.preventDefault();
          setPage(1);
          setSearch(term.trim());
        }}
      >
        <div className="flex min-w-0 flex-1 basis-60 items-center gap-2">
          <Input
            aria-label="Buscar empresa por nome"
            type="search"
            placeholder="Buscar empresa por nome"
            maxLength={120}
            value={term}
            onChange={(e) => setTerm(e.target.value)}
          />
          <Button type="submit" size="icon" variant="navy" aria-label="Buscar">
            <Search className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
        {search && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              setTerm("");
              setSearch("");
              setPage(1);
            }}
          >
            Limpar
          </Button>
        )}
      </form>

      {listError && (
        <StatusAlert
          severity="blocking"
          severityLabel="Erro"
          title="Falha ao listar empresas"
          description={listError}
        />
      )}

      {listing?.search_truncated && (
        <StatusAlert
          severity="warning"
          severityLabel="Limite"
          title="Busca truncada"
          description="Exibindo apenas os registros mais recentes. Refine o nome da empresa."
        />
      )}

      <div
        tabIndex={0}
        role="region"
        aria-labelledby="entitlements-table-caption"
        className="overflow-x-auto rounded-[var(--radius-chrome-md)] border border-[var(--border)] bg-[var(--surface)]"
      >
        <table className="w-full min-w-[760px] border-collapse text-left text-sm">
          <caption id="entitlements-table-caption" className="sr-only">
            Situação do direito de extração, alertas antifraude e suspensões por empresa
          </caption>
          <thead className="sticky top-0 bg-[var(--surface-subtle)] text-xs font-semibold text-[var(--ink-muted)]">
            <tr>
              <th scope="col" className="px-4 py-3">Empresa</th>
              <th scope="col" className="px-4 py-3">CNPJ</th>
              <th scope="col" className="px-4 py-3">Projeto grátis</th>
              <th scope="col" className="px-4 py-3">Extrações</th>
              <th scope="col" className="px-4 py-3">Status</th>
              <th scope="col" className="px-4 py-3 text-right">Ação</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {listLoading && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-sm text-[var(--ink-muted)]">
                  <Loader2 className="mr-2 inline h-4 w-4 animate-spin" aria-hidden="true" />
                  Carregando empresas…
                </td>
              </tr>
            )}
            {!listLoading && listing && listing.items.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-sm text-[var(--ink-muted)]">
                  Nenhuma empresa encontrada.
                </td>
              </tr>
            )}
            {!listLoading &&
              listing?.items.map((item) => (
                <tr key={item.company_id} className="hover:bg-[var(--surface-subtle)]/60">
                  <td className="px-4 py-3 font-semibold text-[var(--ink)]">{item.company_name}</td>
                  <td className="px-4 py-3 font-mono text-xs text-[var(--ink-muted)]">
                    {item.cnpj_masked || CNPJ_STATUS_LABELS[item.cnpj_status]}
                  </td>
                  <td className="px-4 py-3 text-xs tabular-nums">
                    {item.free_slots_used} / {item.free_slots_total}
                    {item.has_active_access_window && (
                      <span className="ml-1.5 rounded bg-[var(--success-bg)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--success-text)]">
                        Janela ativa
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs tabular-nums">{item.extractions_count}</td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1.5">
                      {item.suspension_scope && (
                        <Badge variant="destructive">Suspensa ({item.suspension_scope})</Badge>
                      )}
                      {item.fraud_alerts_count > 0 && (
                        <span className="inline-flex items-center gap-1 rounded-[var(--radius-stamp)] border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-900">
                          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                          {item.fraud_alerts_count} alerta(s)
                        </span>
                      )}
                      {!item.suspension_scope && item.fraud_alerts_count === 0 && (
                        <span className="inline-flex items-center gap-1 text-xs text-[var(--ink-muted)]">
                          <ShieldCheck className="h-3.5 w-3.5 text-[var(--success)]" aria-hidden="true" />
                          Regular
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        router.push(`/admin/concessoes?company=${encodeURIComponent(item.company_id)}`)
                      }
                    >
                      Gerenciar
                    </Button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      {listing && listing.total > listing.page_size && (
        <div className="flex items-center justify-center gap-4 text-sm">
          <Button
            type="button"
            variant="outline"
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
          >
            Anterior
          </Button>
          <span className="tabular-nums text-[var(--ink-muted)]">
            Página {page} de {Math.ceil(listing.total / listing.page_size)}
          </span>
          <Button
            type="button"
            variant="outline"
            disabled={page * listing.page_size >= listing.total}
            onClick={() => setPage((p) => p + 1)}
          >
            Próxima
          </Button>
        </div>
      )}
    </div>
  );
}
