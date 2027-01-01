"use client";

import { useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { generateContractPdf } from "@/lib/api";
import { formatCurrencyBRL } from "@/lib/formatters";
import type {
  ContractKind, ContractTerms, Project, ProposalAnalysis, ProposalTerms, TechnicalProfile,
} from "@/lib/types";

const titles = {
  contract: "Contrato de sistema fotovoltaico",
  mandate: "Procuração para homologação",
  delivery: "Termo de entrega e aceite",
  amendment: "Termo aditivo",
};
const selectStyle = "app-focus min-h-11 w-full min-w-0 rounded-md border border-[var(--line)] bg-[var(--surface)] px-2 text-sm";
const group = "grid min-w-0 gap-4 sm:grid-cols-2";
const legend = "mb-3 font-semibold text-[var(--ink)]";

type Copy = { url: string; kind: ContractKind; version: number; removed: boolean };

interface Props {
  project: Project;
  profile: TechnicalProfile | null;
  analysis: ProposalAnalysis;
  terms: ProposalTerms;
  change: (next: ContractTerms) => void;
  saveBeforeExport: () => Promise<ProposalAnalysis>;
  disabled: boolean;
}

export function ContractPanel({ project, profile, analysis, terms, change, saveBeforeExport, disabled }: Props) {
  const [kind, setKind] = useState<ContractKind>("contract");
  const [removeWarning, setRemoveWarning] = useState(false);
  const [copy, setCopy] = useState<Copy | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const t = terms.contract;
  const corporate = project.client_document?.replace(/\D/g, "").length === 14;
  const bom = project.sizing_details.bom;
  const hybrid = bom?.values?.battery === "Sim";
  const backup = hybrid && bom?.values.backup !== "Sem EPS";
  const price = t.mode === "services" ? t.service_price_brl
    : !t.mode || analysis.partial_budget || (!bom && !analysis.price_entered) ? null
    : t.mode === "cash" ? analysis.cash_price_brl : analysis.final_price_brl;

  useEffect(() => {
    if (copy) return () => URL.revokeObjectURL(copy.url);
  }, [copy]);

  function update(patch: ContractTerms) {
    setError("");
    setRemoveWarning(false);
    change({ ...t, ...patch });
  }

  async function generate() {
    setBusy(true);
    setError("");
    setRemoveWarning(false);
    try {
      const saved = await saveBeforeExport();
      if (!saved.project_versao) throw new Error("Recarregue a proposta para conferir a versão salva.");
      const pdf = await generateContractPdf(project.id, kind, saved.project_versao, removeWarning);
      setCopy({ url: URL.createObjectURL(pdf), kind, version: saved.project_versao, removed: removeWarning });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível gerar a minuta.");
    } finally {
      setBusy(false);
    }
  }

  function field(key: keyof ContractTerms, label: string, max: number, type = "text", min = 1) {
    const numeric = type === "number" || type === "money";
    return (
      <div className="min-w-0 space-y-2">
        <Label htmlFor={"contract-" + key}>{label}</Label>
        <Input id={"contract-" + key} type={numeric ? "number" : type} value={t[key] ?? ""}
          min={numeric ? min : undefined} max={numeric ? max : undefined} maxLength={numeric ? undefined : max}
          step={type === "money" ? "0.01" : undefined}
          onChange={e => update({ [key]: numeric ? (e.target.value ? Number(e.target.value) : null) : e.target.value })} />
      </div>
    );
  }

  return (
    <Card className="min-w-0 p-4 sm:p-6">
      <details id="contract-panel" className="min-w-0 text-sm">
        <summary className="app-focus cursor-pointer py-2 text-base font-semibold">Contrato e anexos</summary>
        <p className="my-2 text-[var(--ink-muted)]">
          As minutas usam o cadastro, o kit e as condições desta proposta. O PDF segue um padrão visual inspirado na ABNT.
        </p>
        <fieldset disabled={busy} className="mt-5 min-w-0 space-y-6">
          <legend className="sr-only">Preparar minuta</legend>
          <div className={group}>
            <div className="min-w-0 space-y-2">
              <Label htmlFor="contract-kind">Documento</Label>
              <select id="contract-kind" className={selectStyle} value={kind} onChange={e => {
                setKind(e.target.value as ContractKind);
                setError("");
                setRemoveWarning(false);
              }}>
                {Object.entries(titles).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            </div>
            <div className="min-w-0 space-y-2">
              <Label htmlFor="contract-mode">Modalidade escolhida na proposta</Label>
              <select id="contract-mode" className={selectStyle} value={t.mode ?? ""}
                onChange={e => update({ mode: (e.target.value || null) as ContractTerms["mode"] })}>
                <option value="">Selecione a modalidade</option>
                <option value="cash">Fornecimento e instalação à vista</option>
                <option value="direct">Parcelamento direto</option>
                <option value="bank">Financiamento bancário</option>
                <option value="services">Somente serviços · kit faturado direto</option>
              </select>
            </div>
          </div>
          <div className="space-y-1 rounded-lg bg-[var(--surface-subtle)] p-4 wrap-anywhere">
            <p className="font-semibold">CT-{project.code} · {project.client_name}</p>
            <p>{profile?.company_name || "Complete o perfil da integradora"} · {project.installation_address}</p>
            {t.mode && <p>{price ? formatCurrencyBRL(price) : "Valor a confirmar na proposta"}</p>}
            {t.mode === "cash" && !terms.offer_cash && <p>Habilite o pagamento à vista nas condições acima.</p>}
            {t.mode === "bank" && !terms.finance_months && <p>Escolha o prazo de financiamento nas condições acima.</p>}
            {hybrid && <p>O projeto inclui bateria. Confira os dados de armazenamento abaixo.</p>}
          </div>
          <fieldset className={group}>
            <legend className={legend}>Representação e dados pessoais</legend>
            {field("representative", "Representante da integradora", 100)}
            {field("authority", "Cargo e identificação na integradora", 120)}
            {corporate && field("client_representative", "Representante do cliente PJ", 100)}
            {corporate && field("client_authority", "Cargo e identificação no cliente PJ", 120)}
            {field("suppliers", "Fornecedores que receberão dados ou “nenhum”", 180)}
            {field("venue", "Foro proposto (cidade e UF)", 100)}
          </fieldset>
          <fieldset className={group}>
            <legend className={legend}>Pagamento à integradora</legend>
            {t.mode === "bank" && field("bank", "Banco financiador", 100)}
            {t.mode === "direct" && field("installments", "Parcelas mensais sem acréscimo (2 a 120)", 120, "number", 2)}
            {t.mode === "services" && field("service_price_brl", "Valor só dos serviços, sem o kit (R$)", 50000000, "money", 0.01)}
            {field("first_due", t.mode === "bank" ? "Data prevista do repasse" : "Primeiro vencimento", 10, "date")}
            {field("payment_method", "Meio de pagamento da integradora", 120)}
          </fieldset>
          {hybrid && <fieldset className={group}>
            <legend className={legend}>Sistema híbrido · confira a ficha do fabricante</legend>
            {field("battery_warranty_months", "Garantia da bateria (meses)", 600, "number")}
            {field("battery_limits", "Limites de descarga, ciclos e cobertura", 160)}
            {backup && field("priority_loads", "Cargas prioritárias", 160)}
            {backup && field("excluded_loads", "Cargas excluídas do backup", 160)}
            {field("battery_location", "Ambiente da bateria", 140)}
            {!backup && <p>O projeto não prevê quadro EPS. A minuta não oferece backup.</p>}
          </fieldset>}
          {kind === "mandate" && field("mandate_days", "Prazo da procuração (1 a 365 dias após a assinatura)", 365, "number")}
          {kind === "delivery" && <p>Os itens de vistoria e aceite ficam desmarcados para conferência em campo.</p>}
          {kind === "amendment" && <fieldset className={group}>
            <legend className={legend}>Alteração acordada</legend>
            {field("original_revision", "Revisão impressa no contrato original", project.versao, "number")}
            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="contract-change">O que muda, incluindo modelos e nova forma de pagamento, se aplicável</Label>
              <Textarea id="contract-change" maxLength={480} value={t.change ?? ""}
                onChange={e => update({ change: e.target.value })} />
            </div>
            {field("new_price_brl", "Novo total (R$), se mudar", 50000000, "money", 0.01)}
            {field("new_days", "Novo prazo (dias), se mudar", 730, "number")}
          </fieldset>}
          <details>
            <summary className="app-focus cursor-pointer py-2 font-semibold">Duas testemunhas (opcional)</summary>
            <div className={group}>
              {field("witness_one", "Nome e identificação da primeira testemunha", 120)}
              {field("witness_two", "Nome e identificação da segunda testemunha", 120)}
            </div>
          </details>
          <div className="space-y-4 border-t border-[var(--border)] pt-4">
            <p className="font-medium">Revise a minuta com seu advogado antes de assinar.</p>
            <label className="flex min-h-11 items-start gap-3">
              <input className="size-5 shrink-0" type="checkbox" checked={removeWarning}
                onChange={e => setRemoveWarning(e.target.checked)} />
              Solicito retirar o aviso desta via. A ação será registrada e a indicação PENDENTE_ADVOGADO permanecerá no PDF.
            </label>
            {error && <p role="alert" className="text-[var(--danger)]">{error}</p>}
            <Button type="button" id="generate-contract" loading={busy} disabled={disabled} onClick={generate}>
              <FileText aria-hidden="true" /> {busy ? "Gerando minuta…" : "Salvar e gerar PDF"}
            </Button>
          </div>
        </fieldset>
      </details>
      <Dialog open={!!copy} onOpenChange={open => { if (!open) setCopy(null); }}
        labelledBy="contract-title" className="w-[min(1060px,96vw)]">
        {copy && <>
          <DialogHeader onClose={() => setCopy(null)}>
            <DialogTitle id="contract-title">{titles[copy.kind]}</DialogTitle>
            <p className="text-sm text-[var(--ink-muted)]">CT-{project.code} · Revisão {copy.version} · Revisão jurídica pendente</p>
          </DialogHeader>
          <iframe className="document-paper block h-[62dvh] w-full border-0 sm:h-[70dvh]" data-document-paper="true"
            title={"Prévia de " + titles[copy.kind]} src={copy.url + "#toolbar=0&view=Fit"} />
          <div className="flex flex-wrap items-center justify-between gap-3 px-6 py-3 text-sm">
            <p>{copy.removed ? "Retirada do aviso registrada para esta via." : "Revise com seu advogado antes de assinar."}</p>
            <Button asChild><a href={copy.url} download={titles[copy.kind] + " CT-" + project.code + ".pdf"}>
              <Download aria-hidden="true" /> Baixar PDF
            </a></Button>
          </div>
        </>}
      </Dialog>
    </Card>
  );
}
