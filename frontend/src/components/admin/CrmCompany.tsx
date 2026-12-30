import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { listAdminCompanies } from "@/lib/admin-api";
import type { AdminCompanyListResponse } from "@/lib/admin-types";
import type { Card, Change, Usage } from "@/lib/admin-crm";
import { formatDateTimeSaoPaulo as when } from "@/lib/admin-format";

type Save = (change: Change) => void;

export function CrmUsage({ company: c, archived, save }: { company: Usage; archived: boolean; save: Save }) {
  const exception = !!(c.consumed_at || c.same_cnpj_consumed_at || c.granted_at);
  return (
    <div className="space-y-4">
      <section className="rounded-xl border border-[var(--line)] p-4">
        <h3>{c.name}</h3>
        <p>{c.cnpj_masked || "CNPJ a conferir"}</p>
        <dl className="mt-4 grid grid-cols-2 gap-3">
          {[
            ["Cadastro", when(c.created_at)],
            ["Última atividade", when(c.last_activity_at)],
            ["Perfil técnico", c.profile_complete ? "Completo" : "Incompleto"],
            ["Projetos atuais", c.projects],
            ["Dossiês exportados", c.exports],
          ].map(([k, v]) => (
            <div key={k}>
              <dt className="text-xs text-[var(--ink-muted)]">{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-3 text-xs text-[var(--ink-muted)]">
          Cada download do ZIP ou PDF unificado conta como uma exportação.
        </p>
      </section>
      {c.entitlement && (
        <section className="space-y-2 rounded-xl border border-[var(--line)] p-4 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold">Livro de concessões</h3>
            <Link
              href={`/admin/concessoes?company=${encodeURIComponent(c.id)}`}
              className="app-focus rounded text-xs font-semibold text-[var(--amber-700)] underline"
            >
              Gerenciar em Concessões
            </Link>
          </div>
          <p className="text-xs text-[var(--ink-muted)]">
            Projeto grátis: <strong>{c.entitlement.free_slots_used}</strong> /{" "}
            <strong>{c.entitlement.free_slots_total}</strong> usado(s) (
            {c.entitlement.free_slots_remaining} disponível(is))
            {c.entitlement.has_active_access_window && " · período liberado ativo"}
            {c.entitlement.suspension_scope && ` · suspensa (${c.entitlement.suspension_scope})`}
          </p>
        </section>
      )}
      {c.fraud_alerts && c.fraud_alerts.length > 0 && (
        <section
          role="alert"
          className="space-y-2 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4 text-[var(--warning-text)]"
        >
          <h3 className="text-sm font-semibold">Sinais antifraude (revisão humana)</h3>
          <p className="text-xs">
            Estes sinais não bloqueiam automaticamente: avalie no painel de Concessões antes de
            decidir.
          </p>
          <ul className="space-y-2 text-xs">
            {c.fraud_alerts.map((alert) => (
              <li key={alert.signal_type} className="space-y-1">
                <div>
                  <strong>{alert.signal_label}</strong> — compartilhado entre{" "}
                  <strong>{alert.distinct_cnpjs_count}</strong> CNPJs que consumiram projeto grátis.
                </div>
                {alert.other_companies && alert.other_companies.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {alert.other_companies.map((other, idx) =>
                      other.company_id ? (
                        <Link
                          key={`${other.company_id}-${idx}`}
                          href={`/admin/concessoes?company=${encodeURIComponent(other.company_id)}`}
                          className="underline"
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
        </section>
      )}
      <section className="space-y-2">
        <h3>Primeiro projeto grátis</h3>
        <p>
          {c.consumed_at
            ? "Consumido em " + when(c.consumed_at)
            : "Sem criação de projeto registrada nesta empresa."}
        </p>
        {c.granted_at && <p>Primeira concessão manual para o CNPJ em {when(c.granted_at)}.</p>}
        {c.same_cnpj_consumed_at && (
          <p role="alert">Outra empresa com este CNPJ já criou projeto em {when(c.same_cnpj_consumed_at)}.</p>
        )}
        {!c.cnpj_verified ? (
          <p role="alert">CNPJ ausente ou divergente. Confira o cadastro e o perfil antes de conceder.</p>
        ) : (
          !archived && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const note = String(new FormData(e.currentTarget).get("note")).trim();
                if (
                  exception &&
                  !window.confirm(
                    "O CNPJ já teve uso ou concessão. Confirmar uma exceção com esta justificativa?",
                  )
                )
                  return;
                save({ action: "grant", note, exception });
              }}
            >
              {exception && (
                <p className="rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] p-3 text-[var(--warning-text)]" role="alert">
                  Já houve uso ou concessão para este CNPJ. Uma nova concessão exige exceção justificada.
                </p>
              )}
              <label>
                Justificativa da {exception ? "exceção" : "concessão"}
                <textarea required name="note" maxLength={2000} />
              </label>
              <Button variant="outline">{exception ? "Registrar exceção" : "Registrar concessão"}</Button>
            </form>
          )
        )}
        <p className="text-xs text-[var(--ink-muted)]">
          Registro interno. O uso é contado na criação do primeiro projeto. A concessão não altera acesso nem
          cobrança.
        </p>
      </section>
    </div>
  );
}

export function CrmCompany({ card, save }: { card: Card; save: Save }) {
  const [result, setResult] = useState<AdminCompanyListResponse>();
  const [term, setTerm] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function search(page: number) {
    setBusy(true);
    setError("");
    setResult(undefined);
    try {
      setResult(await listAdminCompanies({ search: term, page, pageSize: 8 }));
    } catch {
      setError("Não foi possível consultar empresas. Tente de novo.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space-y-6">
      {card.company ? (
        <CrmUsage company={card.company} archived={card.archived} save={save} />
      ) : (
        <p>Sem empresa vinculada. Quando ela se cadastrar, procure pelo nome e confira o CNPJ.</p>
      )}
      {!card.archived && (
        <section className="space-y-3 border-t border-[var(--line)] pt-4">
          <h3>{card.company ? "Trocar empresa vinculada" : "Vincular empresa"}</h3>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void search(1);
            }}
          >
            <label>
              Nome da empresa cadastrada
              <input
                maxLength={120}
                type="search"
                value={term}
                onChange={(e) => {
                  setTerm(e.target.value);
                  setResult(undefined);
                }}
                disabled={busy}
              />
            </label>
            <Button loading={busy} variant="navy">
              Buscar empresas
            </Button>
          </form>
          {error && <p role="alert">{error}</p>}
          {result && (
            <>
              {result.search_truncated && <p>Busca limitada. Refine o nome.</p>}
              {!result.total && <p role="status">Nenhuma empresa encontrada.</p>}
              {result.items.map((c) => (
                <div
                  key={c.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--line)] p-3"
                >
                  <p>
                    {c.nome_empresa}
                    <br />
                    {c.cnpj_masked || "CNPJ não informado"} · {when(c.created_at)}
                  </p>
                  <Button
                    variant="outline"
                    disabled={c.id === card.company?.id}
                    onClick={() => {
                      if (
                        window.confirm(
                          "Vincular a ficha de " +
                            card.name +
                            " a " +
                            c.nome_empresa +
                            " (" +
                            (c.cnpj_masked || "sem CNPJ") +
                            ")? " +
                            (card.company
                              ? "Isso substitui o vínculo atual."
                              : "Confira se é a empresa correta."),
                        )
                      )
                        save({ action: "link", company_id: c.id, confirmed: true });
                    }}
                  >
                    {c.id === card.company?.id ? "Vinculada" : "Vincular"}
                  </Button>
                </div>
              ))}
              {result.total_pages > 1 && (
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    disabled={result.page <= 1}
                    onClick={() => search(result.page - 1)}
                  >
                    Anterior
                  </Button>
                  <Button
                    variant="outline"
                    disabled={result.page >= result.total_pages}
                    onClick={() => search(result.page + 1)}
                  >
                    Próxima
                  </Button>
                </div>
              )}
            </>
          )}
        </section>
      )}
    </div>
  );
}
