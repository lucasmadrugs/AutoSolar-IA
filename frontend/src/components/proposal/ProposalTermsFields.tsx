import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { ProposalTerms, TechnicalProfile } from "@/lib/types";

export function companyTerms(source: Partial<ProposalTerms>) {
  return {
    sales_consultant: source.sales_consultant ?? "",
    included_services: source.included_services ?? "",
    exclusions: source.exclusions ?? "",
    price_adjustment: source.price_adjustment ?? "",
    installation_days: source.installation_days ?? null,
    workmanship_months: source.workmanship_months ?? null,
    offer_cash: source.offer_cash ?? false,
    finance_months: source.finance_months ?? null,
    card_terms: source.card_terms ?? "",
  };
}

export function readTerms(source: Partial<ProposalTerms>): ProposalTerms {
  return {
    ...companyTerms(source),
    contract: source.contract ?? {},
    downside_pct: source.downside_pct ?? null,
  };
}

export function ProposalTermsFields({ terms, profile, change, flush, defaults = false }: {
  terms: ProposalTerms;
  profile: Pick<TechnicalProfile, "phone" | "engineer_name"> | null;
  defaults?: boolean;
  change: (patch: Partial<ProposalTerms>) => void;
  flush: () => void;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{defaults ? "Condições padrão da integradora" : "Condições da proposta"}</CardTitle>
        <CardDescription>
          {defaults && "Valem para propostas ainda não configuradas. As condições já salvas em projetos são preservadas. "}
          O contato da integradora vem do perfil. {profile?.phone || "Cadastre o telefone no Perfil Técnico."}
          {" "}Marque apenas as opções de pagamento oferecidas ao cliente.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="proposal-sales_consultant">Consultor responsável</Label>
            <Input id="proposal-sales_consultant" maxLength={90} value={terms.sales_consultant}
              onChange={e => change({ sales_consultant: e.target.value })} onBlur={flush} />
            {profile?.engineer_name && <button type="button"
              className="app-focus text-xs underline"
              onClick={() => change({ sales_consultant: profile.engineer_name })}>
              Usar o nome do responsável técnico
            </button>}
          </div>
          <div className="space-y-2">
            <Label htmlFor="proposal-adjustment">Condição de reajuste</Label>
            <Input id="proposal-adjustment" maxLength={140} value={terms.price_adjustment}
              onChange={e => change({ price_adjustment: e.target.value })} onBlur={flush} />
          </div>
          {([
            ["included_services", "Serviços e materiais além do kit", 280],
            ["exclusions", "O que não está incluso", 220],
          ] as const).map(([key, label, max]) => (
            <div key={key} className="space-y-2">
              <Label htmlFor={"proposal-" + key}>{label}</Label>
              <Textarea id={"proposal-" + key} maxLength={max} value={terms[key]}
                placeholder="Um item por linha" onChange={e => change({ [key]: e.target.value })} onBlur={flush} />
            </div>
          ))}
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          {([
            ["installation_days", "Instalação estimada (dias)", 730],
            ["workmanship_months", "Garantia da instalação (meses)", 600],
            ["downside_pct", "Redução de geração para cenário conservador (%, opcional)", 50],
          ] as const).filter(([key]) => !defaults || key !== "downside_pct").map(([key, label, max]) => (
            <div key={key} className="flex flex-col justify-between gap-2">
              <Label htmlFor={"proposal-" + key}>{label}</Label>
              <Input id={"proposal-" + key} type="number" min={1} max={max} step={1}
                value={terms[key] ?? ""} onBlur={flush}
                onChange={e => change({ [key]: e.target.value ? Number(e.target.value) : null })} />
            </div>
          ))}
        </div>
        <fieldset className="grid min-w-0 grid-cols-1 items-end gap-4 sm:grid-cols-3">
          <legend className="mb-2 text-sm font-semibold">Pagamento no PDF</legend>
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input type="checkbox" id="proposal-offer-cash" className="size-5"
              checked={terms.offer_cash} onChange={e => change({ offer_cash: e.target.checked })} onBlur={flush} />
            {defaults ? "Oferecer pagamento à vista" : "À vista com o desconto informado"}
          </label>
          <div className="space-y-2">
            <Label htmlFor="proposal-finance-months">Financiamento</Label>
            <select className="app-focus w-full rounded-md border border-[var(--border)] bg-[var(--surface)] p-2 text-sm"
              id="proposal-finance-months" value={terms.finance_months ?? ""} onBlur={flush}
              onChange={e => change({ finance_months: Number(e.target.value) || null })}>
              <option value="">Não oferecer</option>
              {[36, 48, 60, 72].map(months => <option key={months} value={months}>{months} meses</option>)}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="proposal-card">Condições do cartão (opcional)</Label>
            <Input id="proposal-card" maxLength={100} value={terms.card_terms}
              placeholder="Em branco para não oferecer" onChange={e => change({ card_terms: e.target.value })} onBlur={flush} />
          </div>
        </fieldset>
      </CardContent>
    </Card>
  );
}
