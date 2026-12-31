"use client";

import { useState } from "react";
import { Upload } from "lucide-react";
import { EnergisaLoadListEditor } from "./EnergisaLoadListEditor";
import { EnergisaSurvey } from "@/components/homologation/EnergisaSurvey";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { StatusAlert } from "@/components/ui/status-alert";
import { extractBeneficiaryFromInvoice } from "@/lib/api";
import type {
  CreditAllocationItem,
  HomologationDossier,
  OfficialForms,
  SiteSurvey,
} from "@/lib/types";

export interface EnergisaGuidedFormsPanelProps {
  projectId: string;
  dossier: HomologationDossier;
  officialForms: OfficialForms | null;
  onOfficialFormsChange: (next: OfficialForms | null) => void;
  siteSurvey: SiteSurvey | null;
  onSiteSurveyChange: (next: SiteSurvey | null) => void;
  acSpdSide: "rede" | "inversor" | null;
  onAcSpdSideChange: (next: "rede" | "inversor" | null) => void;
  includeTrifilar: boolean;
  onIncludeTrifilarChange: (next: boolean) => void;
  onBeneficiaryImported: (candidate: CreditAllocationItem) => void;
  official: boolean;
  onModeChange: (official: boolean) => void;
}

export function EnergisaGuidedFormsPanel({
  projectId,
  dossier,
  officialForms,
  onOfficialFormsChange,
  siteSurvey,
  onSiteSurveyChange,
  acSpdSide,
  onAcSpdSideChange,
  includeTrifilar,
  onIncludeTrifilarChange,
  onBeneficiaryImported,
  official,
  onModeChange,
}: EnergisaGuidedFormsPanelProps) {
  const [importAccepted, setImportAccepted] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importMsg, setImportMsg] = useState<string | null>(null);
  const [importErr, setImportErr] = useState<string | null>(null);

  const formOptions = dossier.form_options;
  if (!formOptions) return null;

  const form = officialForms ?? {};
  const marks = form.declarations ?? [];
  const update = (patch: Partial<OfficialForms>) => onOfficialFormsChange({ ...form, ...patch });

  async function handleBeneficiaryFile(file: File) {
    setImporting(true);
    setImportErr(null);
    setImportMsg(null);
    try {
      const cand = await extractBeneficiaryFromInvoice(projectId, importAccepted, file);
      if (!cand.uc_number && !cand.holder_name) {
        setImportErr("Não foi possível ler UC ou titular da fatura. Preencha manualmente.");
        return;
      }
      onBeneficiaryImported({
        uc_number: cand.uc_number || "",
        holder_name: cand.holder_name || "",
        document: cand.document || "",
        address: cand.address || "",
        percentage: 0,
      });
      setImportMsg(
        `Beneficiária ${cand.uc_number || cand.holder_name} adicionada com percentual 0% — informe o percentual desejado.`,
      );
    } catch (e) {
      setImportErr(e instanceof Error ? e.message : "Erro ao importar beneficiária da fatura.");
    } finally {
      setImporting(false);
    }
  }

  return (
    <div className="space-y-4 rounded-[var(--radius-doc)] border border-[var(--line)] bg-[var(--surface)] p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
        <div>
          <h4 className="font-sans text-sm font-bold text-[var(--ink)]">
            Anexos oficiais Energisa (sem repetir dados da fatura)
          </h4>
          <p className="text-xs text-[var(--ink-muted)]">
            Titular, CPF/CNPJ, UC, classe, tensão e endereço estruturado vêm da fonte canônica. Preencha apenas o que a fatura não comprova.
          </p>
        </div>
        <Select
          aria-label="Modo de preenchimento dos anexos Energisa"
          className="min-h-10 w-auto"
          value={official ? "oficial" : "estudo"}
          onChange={(e) => onModeChange(e.target.value === "oficial")}
        >
          <option value="estudo">Estudo com formulários genéricos</option>
          <option value="oficial">Modelos oficiais para revisão</option>
        </Select>
      </div>

      {/* Controles de prancha aplicáveis ao fluxo guiado */}
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <Label htmlFor="ess-1" className="text-xs font-semibold">Posição do DPS CA (013.01 × 013.04)</Label>
          <Select
                id="ess-1"
            className="mt-1 min-h-10"
            value={acSpdSide ?? ""}
            onChange={(e) =>
              onAcSpdSideChange(
                e.target.value === "rede" || e.target.value === "inversor" ? e.target.value : null,
              )
            }
          >
            <option value="">Pendente de confirmação do RT</option>
            <option value="rede">Lado da rede (antes do disjuntor FV · 013.01)</option>
            <option value="inversor">Lado do inversor (após o disjuntor FV · 013.04)</option>
          </Select>
        </div>
        <div className="flex items-end">
          <Checkbox
            checked={includeTrifilar}
            onChange={(e) => onIncludeTrifilarChange(e.target.checked)}
            label="Incluir diagrama trifilar de estudo (013.04)"
          />
        </div>
      </div>

      {/* Importação opcional de beneficiária a partir de fatura */}
        <div className="space-y-2 rounded-[var(--radius-doc)] border border-[var(--border)] bg-[var(--surface-subtle)]/50 p-3">
          <p className="text-xs font-semibold text-[var(--ink)]">Importar UC beneficiária de fatura</p>
          <Checkbox
            checked={importAccepted}
            onChange={(e) => setImportAccepted(e.target.checked)}
            label="Autorizo a leitura local da fatura da beneficiária (percentual será definido manualmente)."
          />
          <div className="flex flex-wrap items-center gap-2">
            <Input
              type="file"
              accept="application/pdf,image/jpeg,image/png"
              disabled={!importAccepted || importing}
              aria-describedby={importErr ? "beneficiary-error" : undefined}
              aria-label="Fatura da UC beneficiária"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void handleBeneficiaryFile(file);
                e.target.value = "";
              }}
              className="max-w-sm"
            />
            {importing && <span role="status" className="text-xs text-[var(--ink-muted)]">Lendo fatura…</span>}
            {!importing && (
              <span className="inline-flex items-center gap-1 text-[11px] text-[var(--ink-muted)]">
                <Upload className="h-3.5 w-3.5" aria-hidden="true" /> PDF, JPG ou PNG
              </span>
            )}
          </div>
          <div aria-live="polite">
          {importMsg && <StatusAlert severity="success" title={importMsg} />}
          {importErr && <div id="beneficiary-error"><StatusAlert severity="blocking" title={importErr} /></div>}
          </div>
        </div>

      {official && (
        <div className="space-y-4">
          <StatusAlert
            severity="warning"
            title="Macros desabilitadas · revisão humana obrigatória"
            description="A planilha oficial .xlsm é preenchida sem executar macros no servidor. Emita a ART/TRT no conselho. A assinatura ICP-Brasil do projeto e a procuração continuam externas."
          />

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <Label htmlFor="ess-2" className="text-xs">Celular do titular (DDD)</Label>
              <Input
                id="ess-2"
                className="mt-1 min-h-10 font-mono"
                value={form.mobile ?? ""}
                onChange={(e) => update({ mobile: e.target.value })}
              />
            </div>
            <div>
              <Label htmlFor="ess-3" className="text-xs">Telefone comercial (opcional)</Label>
              <Input
                id="ess-3"
                className="mt-1 min-h-10 font-mono"
                value={form.business_phone ?? ""}
                onChange={(e) => update({ business_phone: e.target.value })}
              />
            </div>
            <div>
              <Label htmlFor="ess-4" className="text-xs">Tipo de ramal (D17)</Label>
              <Select
                id="ess-4"
                className="mt-1 min-h-10"
                value={form.service ?? ""}
                onChange={(e) => update({ service: e.target.value })}
              >
                <option value="">Selecione</option>
                <option value="AÉREO">Aéreo</option>
                <option value="SUBTERRÂNEO">Subterrâneo</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="ess-5" className="text-xs">Já existia OUTRA GD anterior na UC?</Label>
              <Select
                id="ess-5"
                className="mt-1 min-h-10"
                value={form.existing_gd === undefined ? "" : String(form.existing_gd)}
                onChange={(e) =>
                  update({ existing_gd: e.target.value === "" ? undefined : e.target.value === "true" })
                }
              >
                <option value="">Selecione</option>
                <option value="false">Não (sem GD anterior)</option>
                <option value="true">Sim (ampliação — fora do escopo)</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="ess-6" className="text-xs">Há transformador exclusivo?</Label>
              <Select
                id="ess-6"
                className="mt-1 min-h-10"
                value={form.exclusive_transformer === undefined ? "" : String(form.exclusive_transformer)}
                onChange={(e) =>
                  update({
                    exclusive_transformer: e.target.value === "" ? undefined : e.target.value === "true",
                  })
                }
              >
                <option value="">Selecione</option>
                <option value="false">Não</option>
                <option value="true">Sim (caso especial)</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="ess-7" className="text-xs">Vistoria após aprovação (K29)</Label>
              <Select
                id="ess-7"
                className="mt-1 min-h-10"
                value={form.inspection === undefined ? "" : String(form.inspection)}
                onChange={(e) =>
                  update({ inspection: e.target.value === "" ? undefined : e.target.value === "true" })
                }
              >
                <option value="">Selecione</option>
                <option value="true">Sim, solicitar vistoria</option>
                <option value="false">Não solicitar automaticamente</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="ess-8" className="text-xs">Cidade da assinatura</Label>
              <Input
                id="ess-8"
                className="mt-1 min-h-10"
                value={form.signing_city ?? ""}
                onChange={(e) => update({ signing_city: e.target.value })}
              />
            </div>
            <div>
              <Label htmlFor="ess-9" className="text-xs">Data da assinatura</Label>
              <Input
                id="ess-9"
                type="date"
                className="mt-1 min-h-10 font-mono"
                value={form.signing_date ?? ""}
                onChange={(e) => update({ signing_date: e.target.value || undefined })}
              />
            </div>
            <div>
              <Label htmlFor="ess-10" className="text-xs">Referência de corrente do DPS</Label>
              <Select
                id="ess-10"
                className="mt-1 min-h-10"
                value={form.spd_rating ?? ""}
                onChange={(e) => update({ spd_rating: e.target.value })}
              >
                <option value="">Confirmar com o RT</option>
                <option value="In">In (corrente nominal)</option>
                <option value="Imax">Imax (corrente máxima)</option>
              </Select>
            </div>
          </div>

          <EnergisaLoadListEditor
            loads={form.loads ?? []}
            onChange={(loads) => update({ loads })}
          />

          <div className="space-y-2 rounded-[var(--radius-doc)] border border-[var(--border)] bg-[var(--surface-subtle)]/35 p-3.5">
            <h5 className="text-xs font-bold text-[var(--ink)]">
              Declarações oficiais (confirmação humana explícita — K6–K32)
            </h5>
            <div className="grid gap-1 sm:grid-cols-2">
              {Object.entries(formOptions.declarations).map(([numStr, desc]) => {
                const num = Number(numStr);
                if (num === 29) return null;
                const checked = marks.includes(num);
                return (
                  <Checkbox
                    key={num}
                    checked={checked}
                    onChange={(e) =>
                      update({
                        declarations: e.target.checked
                          ? [...marks, num].sort((a, b) => a - b)
                          : marks.filter((m) => m !== num),
                      })
                    }
                    label={<span className="text-[11px]"><strong className="font-mono">K{num}</strong> · {desc}</span>}
                  />
                );
              })}
            </div>
          </div>
        </div>
      )}

      <EnergisaSurvey
        value={siteSurvey}
        onChange={onSiteSurveyChange}
        dossier={dossier}
        uc={dossier.uc_number || ""}
      />
    </div>
  );
}
