"use client";

import Link from "next/link";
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
  Wrench,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  CNPJ_STATUS_LABELS,
  GRANT_LABELS,
  GRANT_STATUS_LABELS,
  SUSPENSION_LABELS,
  correctEntitlementCompanyCnpj,
  correctEntitlementProjectSnapshot,
  createEntitlementGrant,
  getEntitlementByCnpjHash,
  getEntitlementByRawCnpj,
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
      publicReason: string | null;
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
      publicReason: string | null;
    }
  | {
      kind: "reactivate_user";
      title: string;
      description: string;
      userId: string;
      reason: string;
    }
  | {
      kind: "correct_cnpj";
      title: string;
      description: string;
      newCnpj: string;
      reason: string;
    }
  | {
      kind: "correct_snapshot";
      title: string;
      description: string;
      projectId: string;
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

          <div className="space-y-1.5 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3 text-xs text-[var(--ink)]">
            <p>
              <span className="font-semibold text-[var(--ink-muted)]">Motivo interno (Admin): </span>
              {pending.reason}
            </p>
            {(pending.kind === "suspend_company" || pending.kind === "suspend_user") && (
              <p>
                <span className="font-semibold text-[var(--ink-muted)]">Exibido ao usuário: </span>
                {pending.publicReason || "Mensagem padrão genérica (motivo interno permanece restrito)."}
              </p>
            )}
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
  const selectedCompanyId = searchParams.get("company");
  const selectedCnpjHash = searchParams.get("cnpj_hash");
  const detailKey = selectedCompanyId
    ? `company:${selectedCompanyId}`
    : selectedCnpjHash
      ? `hash:${selectedCnpjHash}`
      : null;

  const [term, setTerm] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [cnpjLookup, setCnpjLookup] = useState("");
  const [cnpjLookupBusy, setCnpjLookupBusy] = useState(false);

  const listKey = `${search}::${page}`;
  const [listState, setListState] = useState<{
    key: string;
    data: EntitlementCompanyListResponse | null;
    error: string;
  } | null>(null);
  const listing = listState?.key === listKey ? listState.data : null;
  const listError = listState?.key === listKey ? listState.error : "";
  const listLoading = !detailKey && listState?.key !== listKey;

  const [detailState, setDetailState] = useState<{
    key: string;
    data: EntitlementCompanyDetail | null;
    error: string;
  } | null>(null);
  const detail = detailKey && detailState?.key === detailKey ? detailState.data : null;
  const detailError = detailKey && detailState?.key === detailKey ? detailState.error : "";
  const detailLoading = Boolean(detailKey) && detailState?.key !== detailKey;

  const applyDetail = (data: EntitlementCompanyDetail) => {
    const nextKey = data.company_id ? `company:${data.company_id}` : `hash:${data.cnpj_hash ?? ""}`;
    setDetailState({ key: detailKey || nextKey, data, error: "" });
  };

  const [feedback, setFeedback] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const [grantType, setGrantType] = useState<GrantEventType>("grant_extra_free_project");
  const [grantExpires, setGrantExpires] = useState("");
  const [grantReason, setGrantReason] = useState("");

  const [revokeReasonById, setRevokeReasonById] = useState<Record<string, string>>({});
  const [companyScope, setCompanyScope] = useState<SuspensionScope>("extraction");
  const [companyReason, setCompanyReason] = useState("");
  const [companyPublicReason, setCompanyPublicReason] = useState("");
  const [userScopeById, setUserScopeById] = useState<Record<string, SuspensionScope>>({});
  const [userReasonById, setUserReasonById] = useState<Record<string, string>>({});
  const [userPublicReasonById, setUserPublicReasonById] = useState<Record<string, string>>({});

  const [fixCnpjValue, setFixCnpjValue] = useState("");
  const [fixCnpjReason, setFixCnpjReason] = useState("");
  const [fixSnapProjectId, setFixSnapProjectId] = useState("");
  const [fixSnapReason, setFixSnapReason] = useState("");

  const [pending, setPending] = useState<PendingConfirm | null>(null);
  const [mutating, setMutating] = useState(false);

  useEffect(() => {
    if (detailKey) return;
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
  }, [detailKey, search, page, listKey]);

  useEffect(() => {
    if (!detailKey) return;
    let active = true;
    const req = selectedCompanyId
      ? getEntitlementCompanyDetail(selectedCompanyId)
      : getEntitlementByCnpjHash(selectedCnpjHash!);
    req
      .then((data) => {
        if (active) setDetailState({ key: detailKey, data, error: "" });
      })
      .catch((err) => {
        if (active) {
          setDetailState({
            key: detailKey,
            data: null,
            error: err instanceof Error ? err.message : "Erro ao carregar histórico.",
          });
        }
      });
    return () => {
      active = false;
    };
  }, [detailKey, selectedCompanyId, selectedCnpjHash]);

  async function handleLookupByCnpj(e: React.FormEvent) {
    e.preventDefault();
    const value = cnpjLookup.trim();
    if (!value) return;
    setCnpjLookupBusy(true);
    setFeedback(null);
    try {
      const data = await getEntitlementByRawCnpj(value);
      setCnpjLookup("");
      if (data.company_id) {
        const key = `company:${data.company_id}`;
        setDetailState({ key, data, error: "" });
        router.push(`/admin/concessoes?company=${encodeURIComponent(data.company_id)}`);
      } else if (data.cnpj_hash) {
        const key = `hash:${data.cnpj_hash}`;
        setDetailState({ key, data, error: "" });
        router.push(`/admin/concessoes?cnpj_hash=${encodeURIComponent(data.cnpj_hash)}`);
      }
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Não foi possível consultar o histórico por CNPJ.",
      });
    } finally {
      setCnpjLookupBusy(false);
    }
  }

  async function executePending() {
    if (!pending || !detail) return;
    setMutating(true);
    setFeedback(null);
    try {
      if (pending.kind === "grant" && detail.company_id) {
        const res = await createEntitlementGrant(detail.company_id, {
          event_type: pending.eventType,
          reason: pending.reason,
          expires_at: pending.expiresAtIso,
        });
        applyDetail(res.detail);
        setGrantReason("");
        setGrantExpires("");
        setFeedback({ kind: "success", text: `Concessão registrada (${GRANT_LABELS[pending.eventType]}).` });
      } else if (pending.kind === "revoke") {
        const res = await revokeEntitlementGrant(pending.eventId, pending.reason);
        applyDetail(res.detail);
        setRevokeReasonById((prev) => ({ ...prev, [pending.eventId]: "" }));
        setFeedback({ kind: "success", text: "Concessão revogada no livro imutável." });
      } else if (pending.kind === "suspend_company" && detail.company_id) {
        const res = await suspendEntitlementCompany(detail.company_id, {
          scope: pending.scope,
          reason: pending.reason,
          public_reason: pending.publicReason,
        });
        applyDetail(res.detail);
        setCompanyReason("");
        setCompanyPublicReason("");
        setFeedback({ kind: "success", text: "Empresa suspensa com motivo interno separado da mensagem pública." });
      } else if (pending.kind === "reactivate_company" && detail.company_id) {
        const res = await reactivateEntitlementCompany(detail.company_id, pending.reason);
        applyDetail(res.detail);
        setCompanyReason("");
        setFeedback({ kind: "success", text: "Empresa reativada com sucesso." });
      } else if (pending.kind === "suspend_user") {
        const res = await suspendEntitlementUser(pending.userId, {
          scope: pending.scope,
          reason: pending.reason,
          public_reason: pending.publicReason,
        });
        applyDetail(res.detail);
        setUserReasonById((prev) => ({ ...prev, [pending.userId]: "" }));
        setUserPublicReasonById((prev) => ({ ...prev, [pending.userId]: "" }));
        setFeedback({ kind: "success", text: "Usuário suspenso com motivo registrado." });
      } else if (pending.kind === "reactivate_user") {
        const res = await reactivateEntitlementUser(pending.userId, pending.reason);
        applyDetail(res.detail);
        setUserReasonById((prev) => ({ ...prev, [pending.userId]: "" }));
        setFeedback({ kind: "success", text: "Usuário reativado com sucesso." });
      } else if (pending.kind === "correct_cnpj" && detail.company_id) {
        const res = await correctEntitlementCompanyCnpj(detail.company_id, {
          new_cnpj: pending.newCnpj,
          reason: pending.reason,
        });
        applyDetail(res.detail);
        setFixCnpjValue("");
        setFixCnpjReason("");
        setFeedback({ kind: "success", text: "CNPJ corrigido com evento no livro imutável." });
      } else if (pending.kind === "correct_snapshot") {
        const res = await correctEntitlementProjectSnapshot(pending.projectId, pending.reason);
        applyDetail(res.detail);
        setFixSnapProjectId("");
        setFixSnapReason("");
        setFeedback({ kind: "success", text: "Nova foto de identidade registrada no livro (append-only)." });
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

  if (detailKey) {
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
              Livro imutável por CNPJ · ações reversíveis · zero exclusão de dados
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
            {detail.company_deleted && (
              <StatusAlert
                severity="warning"
                severityLabel="Histórico"
                title="Registro mantido após remoção da empresa"
                description="O cadastro da integradora não existe mais, mas o livro de concessões, suspensões e extrações permanece preservado por CNPJ."
              />
            )}

            <Card>
              <CardHeader className="pb-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-base">Resumo do direito por CNPJ</CardTitle>
                  <div className="flex flex-wrap gap-2">
                    <Badge variant={detail.cnpj_verified ? "default" : "outline"}>
                      CNPJ: {CNPJ_STATUS_LABELS[detail.cnpj_status]}
                    </Badge>
                    {detail.cnpj_locked && <Badge variant="outline">CNPJ congelado</Badge>}
                    {detail.has_active_access_window && (
                      <Badge variant="outline">
                        Acesso liberado até{" "}
                        {detail.active_access_window_expires_at
                          ? formatDateTimeSaoPaulo(detail.active_access_window_expires_at)
                          : "sem data"}
                      </Badge>
                    )}
                    {detail.has_active_dxf_grant && (
                      <Badge variant="outline">
                        Editáveis liberados{" "}
                        {detail.active_dxf_grant_expires_at
                          ? `até ${formatDateTimeSaoPaulo(detail.active_dxf_grant_expires_at)}`
                          : "(sem validade)"}
                      </Badge>
                    )}
                    {detail.suspension_scope && (
                      <Badge variant="destructive">Suspensa ({detail.suspension_scope})</Badge>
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
              <Card className="border-[var(--warning-border)] bg-[var(--warning-bg)]">
                <CardHeader className="pb-2">
                  <CardTitle className="flex items-center gap-2 text-base text-[var(--warning-text)]">
                    <AlertTriangle className="h-4 w-4 text-[var(--warning-icon)]" aria-hidden="true" />
                    Sinais antifraude para revisão humana ({detail.fraud_alerts.length})
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2 text-sm text-[var(--warning-text)]">
                  <p className="text-xs">
                    Sinais nunca bloqueiam automaticamente. Empresas legítimas podem compartilhar o mesmo RT.
                  </p>
                  <ul className="space-y-2">
                    {detail.fraud_alerts.map((alert) => (
                      <li
                        key={alert.signal_type}
                        className="space-y-1.5 rounded-lg border border-[var(--warning-border)]/70 bg-[var(--surface)] px-3 py-2 text-xs text-[var(--ink)]"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold">{alert.signal_label}</span>
                          <span>
                            Compartilhado entre <strong>{alert.distinct_cnpjs_count}</strong> CNPJs que consumiram
                            {alert.last_seen_at ? ` · visto em ${formatDateTimeSaoPaulo(alert.last_seen_at)}` : ""}
                          </span>
                        </div>
                        {alert.other_companies && alert.other_companies.length > 0 && (
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-[var(--ink-muted)]">Outra(s) empresa(s):</span>
                            {alert.other_companies.map((other, idx) =>
                              other.company_id ? (
                                <Link
                                  key={`${other.company_id}-${idx}`}
                                  href={`/admin/concessoes?company=${encodeURIComponent(other.company_id)}`}
                                  className="font-semibold text-[var(--link)] underline"
                                >
                                  {other.company_name} ({other.cnpj_masked || `hash ${other.cnpj_hash_short}`})
                                </Link>
                              ) : (
                                <span key={`del-${other.cnpj_hash_short}-${idx}`}>
                                  {other.company_name} (hash {other.cnpj_hash_short})
                                </span>
                              ),
                            )}
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            )}

            {detail.company_id && (
              <div className="grid gap-5 lg:grid-cols-2">
                <Card>
                  <CardHeader className="pb-3">
                    <CardTitle className="flex items-center gap-2 text-base">
                      <KeyRound className="h-4 w-4 text-[var(--amber-700)]" aria-hidden="true" />
                      Ceder direito
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    {!detail.cnpj_verified && (
                      <p className="rounded-[var(--radius-control)] border border-[var(--warning-border)] bg-[var(--warning-bg)] p-2.5 text-xs text-[var(--warning-text)]">
                        Para evitar concessões órfãs, cadastre/corrija um CNPJ válido (com dígitos verificadores) antes de conceder.
                      </p>
                    )}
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
                          <option value="grant_dxf_access">Acesso a editáveis (DXF/Excel/Word, opcional com data fim)</option>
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
                        <span>Motivo interno obrigatório</span>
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
                      <Button type="submit" variant="navy" disabled={mutating || !detail.cnpj_verified}>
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
                                <Badge variant={grant.status === "active" ? "default" : "outline"}>
                                  {GRANT_STATUS_LABELS[grant.status]}
                                </Badge>
                              </div>
                              <p className="text-[var(--ink-muted)]">
                                Por {grant.actor_nome || "admin"} em {formatDateTimeSaoPaulo(grant.created_at)}
                                {grant.expires_at ? ` · validade ${formatDateTimeSaoPaulo(grant.expires_at)}` : ""}
                                {grant.consumed_project_id
                                  ? ` · usado no projeto ${grant.consumed_project_id.slice(0, 8)}`
                                  : ""}
                              </p>
                              <p>{grant.reason}</p>
                              {grant.status === "active" && (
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
                      Suspensão reversível da empresa (por CNPJ)
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <p className="text-xs text-[var(--ink-muted)]">
                      A suspensão fica vinculada ao CNPJ no livro imutável: recadastrar o mesmo CNPJ não contorna o bloqueio.
                    </p>
                    {detail.suspension_scope && (
                      <div className="rounded-[var(--radius-control)] border border-[var(--danger-border)] bg-[var(--danger-bg)] p-3 text-xs text-[var(--danger-text)]">
                        <strong>Suspensão ativa:</strong> {detail.suspension_scope}
                        {detail.suspended_at ? ` · desde ${formatDateTimeSaoPaulo(detail.suspended_at)}` : ""}
                        {detail.suspension_reason_public ? ` · Mensagem pública: ${detail.suspension_reason_public}` : ""}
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
                      <span>Motivo interno (restrito ao Admin)</span>
                      <textarea
                        rows={2}
                        maxLength={500}
                        value={companyReason}
                        onChange={(e) => setCompanyReason(e.target.value)}
                        placeholder="Registro interno de auditoria (nunca exibido ao usuário)"
                        className="w-full rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] p-2.5 text-sm font-normal text-[var(--ink)]"
                      />
                    </label>
                    <label className="block space-y-1 text-xs font-semibold text-[var(--ink-muted)]">
                      <span>Mensagem pública ao usuário (opcional)</span>
                      <Input
                        maxLength={300}
                        value={companyPublicReason}
                        onChange={(e) => setCompanyPublicReason(e.target.value)}
                        placeholder="Se vazio, exibe mensagem padrão genérica"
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
                            setFeedback({ kind: "error", text: "Informe o motivo interno (mínimo 3 caracteres)." });
                            return;
                          }
                          setPending({
                            kind: "suspend_company",
                            title: "Suspender empresa?",
                            description: `Empresa: ${detail.company_name} · Escopo: ${SUSPENSION_LABELS[companyScope]}.`,
                            scope: companyScope,
                            reason,
                            publicReason: companyPublicReason.trim() || null,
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
                              setFeedback({ kind: "error", text: "Informe o motivo interno (mínimo 3 caracteres)." });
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
            )}

            {detail.company_id && (
              <div className="grid gap-5 lg:grid-cols-2">
                <Card>
                  <CardHeader className="pb-3">
                    <CardTitle className="flex items-center gap-2 text-base">
                      <Wrench className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                      Corrigir CNPJ congelado
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    <p className="text-[var(--ink-muted)]">
                      Use apenas para corrigir erro de digitação comprovado. O consumo já realizado permanece vinculado à empresa.
                    </p>
                    <Input
                      aria-label="Novo CNPJ válido"
                      placeholder="00.000.000/0001-00"
                      value={fixCnpjValue}
                      onChange={(e) => setFixCnpjValue(e.target.value)}
                    />
                    <Input
                      aria-label="Motivo da correção do CNPJ"
                      placeholder="Motivo interno obrigatório…"
                      value={fixCnpjReason}
                      onChange={(e) => setFixCnpjReason(e.target.value)}
                    />
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={mutating}
                      onClick={() => {
                        if (!fixCnpjValue.trim() || fixCnpjReason.trim().length < 3) {
                          setFeedback({
                            kind: "error",
                            text: "Informe o novo CNPJ válido e o motivo interno (mínimo 3 caracteres).",
                          });
                          return;
                        }
                        setPending({
                          kind: "correct_cnpj",
                          title: "Corrigir CNPJ da integradora?",
                          description: `Empresa: ${detail.company_name}. Novo CNPJ será gravado com evento no livro.`,
                          newCnpj: fixCnpjValue.trim(),
                          reason: fixCnpjReason.trim(),
                        });
                      }}
                    >
                      Corrigir CNPJ
                    </Button>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-3">
                    <CardTitle className="flex items-center gap-2 text-base">
                      <Wrench className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                      Corrigir foto de identidade do projeto
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    <p className="text-[var(--ink-muted)]">
                      Cria uma nova revisão append-only da foto a partir dos dados atuais do projeto (exige UC e titular preenchidos).
                    </p>
                    <Input
                      aria-label="ID do projeto para corrigir foto"
                      placeholder="UUID do projeto"
                      value={fixSnapProjectId}
                      onChange={(e) => setFixSnapProjectId(e.target.value)}
                    />
                    <Input
                      aria-label="Motivo da correção da foto"
                      placeholder="Motivo interno obrigatório…"
                      value={fixSnapReason}
                      onChange={(e) => setFixSnapReason(e.target.value)}
                    />
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={mutating}
                      onClick={() => {
                        if (!fixSnapProjectId.trim() || fixSnapReason.trim().length < 3) {
                          setFeedback({
                            kind: "error",
                            text: "Informe o UUID do projeto e o motivo interno (mínimo 3 caracteres).",
                          });
                          return;
                        }
                        setPending({
                          kind: "correct_snapshot",
                          title: "Atualizar foto de identidade?",
                          description: `Projeto: ${fixSnapProjectId.trim()}. A foto anterior continua preservada no livro.`,
                          projectId: fixSnapProjectId.trim(),
                          reason: fixSnapReason.trim(),
                        });
                      }}
                    >
                      Corrigir foto do projeto
                    </Button>
                  </CardContent>
                </Card>
              </div>
            )}

            {detail.users.length > 0 && (
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-base">Usuários da empresa ({detail.users.length})</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  {detail.users.map((u) => {
                    const isPlatformAdmin = u.platform_role === "platform_admin";
                    const uScope = userScopeById[u.id] ?? "extraction";
                    const uReason = userReasonById[u.id] ?? "";
                    const uPub = userPublicReasonById[u.id] ?? "";
                    return (
                      <div
                        key={u.id}
                        className="flex flex-col gap-3 rounded-[var(--radius-control)] border border-[var(--border)] p-3"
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
                              aria-label={`Motivo interno para ${u.nome}`}
                              placeholder="Motivo interno…"
                              className="h-9 w-44 text-xs"
                              value={uReason}
                              onChange={(e) =>
                                setUserReasonById((prev) => ({ ...prev, [u.id]: e.target.value }))
                              }
                            />
                            <Input
                              aria-label={`Mensagem pública para ${u.nome}`}
                              placeholder="Mensagem pública (opcional)"
                              className="h-9 w-48 text-xs"
                              value={uPub}
                              onChange={(e) =>
                                setUserPublicReasonById((prev) => ({ ...prev, [u.id]: e.target.value }))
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
                                    text: "Informe um motivo interno com pelo menos 3 caracteres.",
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
                                  publicReason: uPub.trim() || null,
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
                                      text: "Informe um motivo interno com pelo menos 3 caracteres.",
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
            )}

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
                        {item.reason && <p className="mt-1 text-[var(--ink)]">Interno: {item.reason}</p>}
                        {item.public_reason && (
                          <p className="mt-0.5 text-[var(--ink-muted)]">Público: {item.public_reason}</p>
                        )}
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

      {feedback && (
        <StatusAlert
          severity={feedback.kind === "success" ? "success" : "blocking"}
          severityLabel={feedback.kind === "success" ? "Registrado" : "Atenção"}
          title={feedback.kind === "success" ? "Concluído" : "Consulta não realizada"}
          description={feedback.text}
        />
      )}

      <div className="grid gap-3 md:grid-cols-2">
        <form
          className="surface-sheet flex flex-wrap items-center gap-3 p-3"
          onSubmit={(e) => {
            e.preventDefault();
            setPage(1);
            setSearch(term.trim());
          }}
        >
          <div className="flex min-w-0 flex-1 items-center gap-2">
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

        <form className="surface-sheet flex items-center gap-2 p-3" onSubmit={(e) => void handleLookupByCnpj(e)}>
          <Input
            aria-label="Consultar histórico por CNPJ"
            placeholder="Consultar histórico por CNPJ (sem URL)"
            maxLength={24}
            value={cnpjLookup}
            onChange={(e) => setCnpjLookup(e.target.value)}
          />
          <Button type="submit" size="sm" variant="outline" loading={cnpjLookupBusy}>
            Abrir CNPJ
          </Button>
        </form>
      </div>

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
                        <span className="inline-flex items-center gap-1 rounded-[var(--radius-stamp)] border border-[var(--warning-border)] bg-[var(--warning-bg)] px-2 py-0.5 text-[11px] font-semibold text-[var(--warning-text)]">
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
