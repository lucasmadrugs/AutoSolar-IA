"use client";

import { useEffect, useState, type FormEvent } from "react";
import { CalendarDays, Check, ListChecks, Loader2 } from "lucide-react";

import { CrmBadge } from "@/components/project/CrmBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { getProjectCrm, saveProjectCrm } from "@/lib/api";
import { formatDateBR } from "@/lib/formatters";
import type { CrmStage, CrmUpdate, ProjectCrm } from "@/lib/types";
import { cn } from "@/lib/utils";

const milestones = [
  { label: "Contato", date: "data_contato", flag: null },
  { label: "Aceite", date: "data_aceite", flag: "aceite" },
  { label: "Contrato", date: "data_contrato", flag: "contrato" },
  { label: "Pagamento", date: "data_pagamento", flag: "pagamento" },
  { label: "Instalado", date: "data_instalacao", flag: "instalado" },
  { label: "Concluído", date: "data_concluido", flag: "concluido" },
] as const;
type Milestone = (typeof milestones)[number];

// Mantém o texto em DD/MM/AAAA, inclusive durante a digitação em navegadores de outro idioma.
function toForm(crm: ProjectCrm): CrmUpdate {
  const form: CrmUpdate = {
    data_contato: crm.data_contato,
    data_aceite: crm.data_aceite,
    data_contrato: crm.data_contrato,
    data_pagamento: crm.data_pagamento,
    data_instalacao: crm.data_instalacao,
    data_concluido: crm.data_concluido,
    aceite: crm.aceite,
    contrato: crm.contrato,
    pagamento: crm.pagamento,
    instalado: crm.instalado,
    concluido: crm.concluido,
    observacoes: crm.observacoes,
  };
  for (const { date } of milestones) {
    if (form[date]) form[date] = formatDateBR(form[date]);
  }
  return form;
}

function maskDate(value: string) {
  return value.replace(/\D/g, "").slice(0, 8)
    .replace(/^(\d{2})(\d)/, "$1/$2")
    .replace(/^(\d{2}\/\d{2})(\d)/, "$1/$2");
}

function isoDate(value: string | null) {
  if (!value || !/^\d{2}\/\d{2}\/\d{4}$/.test(value)) return null;
  const iso = value.split("/").reverse().join("-");
  const day = new Date(iso);
  return !isNaN(day.getTime()) && day.toISOString().startsWith(iso) ? iso : null;
}

function completed(form: CrmUpdate, step: Milestone) {
  return step.flag ? form[step.flag] : Boolean(isoDate(form.data_contato));
}

function currentStage(form: CrmUpdate): CrmStage {
  let stage: CrmStage = "Dimensionado";
  for (const step of milestones) {
    if (completed(form, step)) stage = step.label;
    else if (step.flag === "instalado" && isoDate(form.data_instalacao)) stage = "Instalação Agendada";
  }
  return stage;
}

export function ProjectCrmCard({ projectId }: { projectId: string }) {
  const [form, setForm] = useState<CrmUpdate | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getProjectCrm(projectId)
      .then((data) => { if (active) setForm(toForm(data)); })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Erro ao carregar acompanhamento.");
      });
    return () => { active = false; };
  }, [projectId]);

  function edit(changes: Partial<CrmUpdate>) {
    if (!form) return;
    setSaved(false);
    setError("");
    setForm({ ...form, ...changes });
  }

  function toggle({ flag, date }: Milestone, checked: boolean) {
    if (!form) return;
    const changes: Partial<CrmUpdate> = {};
    if (flag) changes[flag] = checked;
    if (checked && !form[date]) changes[date] = new Date().toLocaleDateString("pt-BR");
    if (!checked && flag !== "instalado") changes[date] = null;
    edit(changes);
  }

  function changeDate({ flag, date }: Milestone, value: string) {
    const changes: Partial<CrmUpdate> = { [date]: value || null };
    if (flag && flag !== "instalado") changes[flag] = Boolean(isoDate(value));
    edit(changes);
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!form || saving) return;
    const payload = { ...form, observacoes: form.observacoes?.trim() || null };
    for (const { date, label } of milestones) {
      payload[date] = isoDate(form[date]);
      if (form[date] && !payload[date]) {
        setError(`Confira a data de ${label} (DD/MM/AAAA).`);
        return;
      }
    }
    setSaving(true);
    setError("");
    try {
      setForm(toForm(await saveProjectCrm(projectId, payload)));
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao salvar acompanhamento.");
    } finally {
      setSaving(false);
    }
  }

  const stage = form && currentStage(form);
  return (
    <Card className="@container">
      <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 space-y-0">
        <CardTitle className="flex items-center gap-2 text-[#0F172A]">
          <ListChecks className="h-5 w-5 text-[#F59E0B]" />
          Acompanhamento do Cliente
        </CardTitle>
        {stage && <CrmBadge stage={stage} />}
      </CardHeader>
      <CardContent>
        {!form ? (
          <p role="status" className={error ? "text-sm text-red-700" : "text-sm text-[#64748B]"}>
            {error || "Carregando acompanhamento..."}
          </p>
        ) : (
          <form onSubmit={save} className="space-y-4">
            <ol aria-label="Etapas do projeto" className="grid grid-cols-6 gap-1.5">
              {milestones.map((step) => {
                const done = completed(form, step);
                const current = stage === step.label || (step.flag === "instalado" && stage === "Instalação Agendada");
                return (
                  <li key={step.date} aria-current={current ? "step" : undefined} aria-label={step.label}>
                    <div className={cn("h-1.5 rounded-full", current ? "bg-[#F59E0B]" : done ? "bg-[#10B981]" : "bg-slate-200")} />
                    <span className={cn(
                      "mt-1.5 hidden items-center justify-center gap-1 text-[11px] font-semibold @[500px]:flex",
                      current ? "text-[#0F172A]" : done ? "text-[#047857]" : "text-[#64748B]",
                    )}>
                      {done && <Check className="h-3 w-3 text-[#059669]" />}
                      {step.flag === "instalado" ? "Instalação" : step.label}
                    </span>
                  </li>
                );
              })}
            </ol>
            <fieldset disabled={saving} className="grid min-w-0 gap-3 @[320px]:grid-cols-2 @[540px]:grid-cols-3">
              {milestones.map((step) => {
                const name = step.flag === "instalado" ? "instalação" : step.label.toLowerCase();
                const value = form[step.date];
                return (
                  <div key={step.date} className="min-w-0 space-y-1.5">
                    <label className="flex w-fit cursor-pointer items-center gap-2 text-xs font-semibold text-[#334155]">
                      <input
                        type="checkbox"
                        checked={completed(form, step)}
                        onChange={(event) => toggle(step, event.target.checked)}
                        className="h-4 w-4 cursor-pointer accent-[#047857]"
                      />
                      {step.label}
                    </label>
                    <div className="relative">
                      <Input
                        aria-label={`Data de ${name}`}
                        name={step.date}
                        placeholder="DD/MM/AAAA"
                        inputMode="numeric"
                        value={value ?? ""}
                        onChange={(event) => changeDate(step, maskDate(event.target.value))}
                        className="h-9 pl-2.5 pr-8 text-[13px] tabular-nums"
                      />
                      <label className="absolute inset-y-0 right-0 grid w-9 place-items-center rounded-lg text-[#64748B] focus-within:ring-2 focus-within:ring-amber-400">
                        <CalendarDays className="h-4 w-4" />
                        <input
                          type="date"
                          aria-label={`Calendário de ${name}`}
                          value={isoDate(value) ?? ""}
                          onClick={(event) => event.currentTarget.showPicker?.()}
                          onChange={(event) => changeDate(step, event.target.value ? formatDateBR(event.target.value) : "")}
                          className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
                        />
                      </label>
                    </div>
                  </div>
                );
              })}
            </fieldset>
            <div>
              <label htmlFor="crm-notes" className="text-xs font-semibold text-[#334155]">Observações</label>
              <Textarea
                id="crm-notes"
                rows={2}
                maxLength={500}
                placeholder="Anotação opcional"
                disabled={saving}
                className="mt-1.5 min-h-16 resize-y"
                value={form.observacoes ?? ""}
                onChange={(event) => edit({ observacoes: event.target.value })}
              />
            </div>
            <div className="flex flex-wrap items-center justify-end gap-3">
              {error && <p role="alert" className="text-xs text-red-700">{error}</p>}
              {saved && <p role="status" className="text-xs text-[#047857]">Acompanhamento salvo.</p>}
              <Button type="submit" variant="navy" disabled={saving} className="bg-[#0F172A]">
                {saving && <Loader2 className="animate-spin" />}
                Salvar acompanhamento
              </Button>
            </div>
          </form>
        )}
      </CardContent>
    </Card>
  );
}
