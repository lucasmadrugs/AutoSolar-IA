"use client";

import React, { useMemo, useState } from "react";
import { Download, Loader2 } from "lucide-react";

import {
  DocumentMissingFieldsBar,
  type DocumentAutosaveSnapshot,
} from "@/components/documents/DocumentMissingFieldsBar";
import { InlineDocumentField } from "@/components/documents/InlineDocumentField";
import s from "@/components/homologation/abntDocumentPaperStyles";
import { Button } from "@/components/ui/button";
import {
  evaluateProposalMissingFields,
  formatExportBlockMessage,
  type ProposalEditorDraft,
} from "@/lib/documentEditorRules";
import { formatCurrencyBRL, formatNumberBR } from "@/lib/formatters";
import type { Project, ProposalAnalysis } from "@/lib/types";

interface ProposalDocumentEditorProps {
  project: Project;
  analysis: ProposalAnalysis;
  draft: ProposalEditorDraft;
  autosave: DocumentAutosaveSnapshot;
  downloading: boolean;
  disabled?: boolean;
  onProjectFieldChange: (field: "client_name" | "installation_address", value: string) => void;
  onProposalFieldChange: (patch: Partial<ProposalEditorDraft>) => void;
  onFlush: () => Promise<boolean>;
  onDownloadPdf: () => Promise<void> | void;
}

export function ProposalDocumentEditor({
  project,
  analysis,
  draft,
  autosave,
  downloading,
  disabled = false,
  onProjectFieldChange,
  onProposalFieldChange,
  onFlush,
  onDownloadPdf,
}: ProposalDocumentEditorProps) {
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [showValidation, setShowValidation] = useState(false);
  const [exportBlockError, setExportBlockError] = useState<string | null>(null);
  const [liveAnnouncement, setLiveAnnouncement] = useState("");

  const missingFields = useMemo(
    () => evaluateProposalMissingFields(draft, analysis),
    [draft, analysis],
  );
  const missingById = useMemo(
    () => new Map(missingFields.map((item) => [item.id, item])),
    [missingFields],
  );
  const warnings = analysis.export_warnings ?? [];

  function getFieldError(id: string): string | null {
    const item = missingById.get(id);
    if (item && (touched[id] || showValidation)) {
      return item.reason;
    }
    return null;
  }

  function handleBlur(id: string, label: string) {
    setTouched((prev) => ({ ...prev, [id]: true }));
    const item = missingById.get(id);
    if (item) {
      setLiveAnnouncement(`${label}: ${item.reason}`);
    }
    void onFlush();
  }

  function updateExportError(nextDraft: ProposalEditorDraft) {
    if (!exportBlockError) return;
    const remaining = evaluateProposalMissingFields(nextDraft, analysis);
    setExportBlockError(remaining.length > 0 ? formatExportBlockMessage(remaining) : null);
  }

  function focusField(inputId: string) {
    const target = document.getElementById(inputId);
    if (!target) return;
    target.scrollIntoView({ block: "center", behavior: "smooth" });
    target.focus();
    const id = inputId.replace("proposal-doc-field-", "");
    const item = missingById.get(id);
    if (item) {
      setLiveAnnouncement(`${item.label}. ${item.reason}`);
    }
  }

  async function handleDownload() {
    const latestMissing = evaluateProposalMissingFields(draft, analysis);
    if (latestMissing.length > 0) {
      setShowValidation(true);
      const message = formatExportBlockMessage(latestMissing);
      setExportBlockError(message);
      setLiveAnnouncement(message);
      const firstNavigable = latestMissing.find((item) => Boolean(item.inputId));
      if (firstNavigable) {
        document.getElementById(firstNavigable.inputId)?.focus();
      }
      return;
    }
    setExportBlockError(null);
    await onFlush();
    await onDownloadPdf();
  }

  const paymentSummary = [
    analysis.offer_cash ? `À vista (${formatCurrencyBRL(analysis.cash_price_brl)})` : null,
    analysis.finance_months ? `Financiamento em ${analysis.finance_months} meses` : null,
    analysis.card_terms.trim() ? `Cartão: ${analysis.card_terms.trim()}` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <div className="overflow-hidden rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)]">
      <DocumentMissingFieldsBar
        missing={missingFields}
        exportBlockError={exportBlockError}
        autosave={autosave}
        autosaveStatusId="proposal-editor-autosave-status"
        onFocusField={focusField}
        liveAnnouncement={liveAnnouncement}
      />

      <div className={s.desk}>
        <article
          data-document-paper="true"
          data-abnt-doc="proposta"
          data-official-locked="false"
          aria-label="Editor A4 da Proposta Comercial"
          className={`document-paper ${s.sheet}`}
        >
          <header className={s.runningHeader}>
            <span>Proposta Comercial · {project.code}</span>
            <span className={s.runningPage}>Editor A4</span>
          </header>

          {warnings.length > 0 && (
            <div
              id="proposal-editor-warnings"
              role="status"
              className="mb-3 border border-[#92400e]! border-l-[3px] bg-[#fffbeb]! px-3 py-2 text-[11.5px] leading-snug text-[#78350f]!"
            >
              <strong className="text-[#111111]!">Aviso sem bloqueio de exportação:</strong>{" "}
              {warnings.join(" ")}
            </div>
          )}

          <header className={s.docHeader}>
            <div className={s.docHeaderMain}>
              <p className={s.kicker}>Proposta Comercial · Documento gerado pela integradora</p>
              <div className="mt-1">
                <InlineDocumentField
                  id="proposal-doc-field-proposal_title"
                  name="proposal_title"
                  label="Título da proposta"
                  value={draft.proposal_title}
                  maxLength={140}
                  placeholder="Ex.: Sistema Solar Fotovoltaico"
                  onChange={(val) => {
                    const next = { ...draft, proposal_title: val };
                    onProposalFieldChange({ proposal_title: val });
                    updateExportError(next);
                  }}
                  onBlur={() => handleBlur("proposal_title", "Título da proposta")}
                  onEnterFlush={() => void onFlush()}
                />
              </div>
            </div>
            <div className={s.headerAside}>
              <div className={s.mono}>
                <strong>{project.code}</strong>
              </div>
              <div>{project.utility_company}</div>
            </div>
          </header>

          <h4 className={s.sectionHeading}>1 Identificação do cliente e responsável</h4>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <InlineDocumentField
              id="proposal-doc-field-client_name"
              name="client_name"
              label="Nome do cliente"
              required
              mappedSlot="client_name"
              value={draft.client_name}
              missing={missingById.has("client_name")}
              error={getFieldError("client_name")}
              hint="Sincronizado com a fonte única do projeto."
              placeholder="Nome completo ou razão social"
              onChange={(val) => {
                const next = { ...draft, client_name: val };
                onProjectFieldChange("client_name", val);
                updateExportError(next);
              }}
              onBlur={() => handleBlur("client_name", "Nome do cliente")}
              onEnterFlush={() => void onFlush()}
            />
            <InlineDocumentField
              id="proposal-doc-field-sales_consultant"
              name="sales_consultant"
              label="Consultor responsável"
              required
              maxLength={90}
              value={draft.sales_consultant}
              missing={missingById.has("sales_consultant")}
              error={getFieldError("sales_consultant")}
              placeholder="Nome do consultor"
              onChange={(val) => {
                const next = { ...draft, sales_consultant: val };
                onProposalFieldChange({ sales_consultant: val });
                updateExportError(next);
              }}
              onBlur={() => handleBlur("sales_consultant", "Consultor responsável")}
              onEnterFlush={() => void onFlush()}
            />
            <div className="sm:col-span-2">
              <InlineDocumentField
                id="proposal-doc-field-installation_address"
                name="installation_address"
                label="Endereço da instalação"
                required
                mappedSlot="installation_address"
                value={draft.installation_address}
                missing={missingById.has("installation_address")}
                error={getFieldError("installation_address")}
                hint="Sincronizado com a fonte única do projeto."
                placeholder="Logradouro, número, bairro, cidade/UF"
                onChange={(val) => {
                  const next = { ...draft, installation_address: val };
                  onProjectFieldChange("installation_address", val);
                  updateExportError(next);
                }}
                onBlur={() => handleBlur("installation_address", "Endereço da instalação")}
                onEnterFlush={() => void onFlush()}
              />
            </div>
          </div>

          <h4 className={s.sectionHeading}>2 Resumo técnico e investimento</h4>
          <div
            tabIndex={0}
            role="region"
            aria-label="Resumo técnico e financeiro da proposta"
            className={s.tableRegion}
          >
            <table className={s.table}>
              <caption>Valores calculados pela engenharia e precificação</caption>
              <tbody>
                <tr>
                  <th scope="row">Potência do sistema</th>
                  <td className={`${s.kvValue} ${s.mono}`}>
                    {formatNumberBR(project.system_power_kwp, 2)} kWp (CC) /{" "}
                    {formatNumberBR(project.inverter_power_kw, 2)} kW (CA)
                  </td>
                </tr>
                <tr>
                  <th scope="row">Geração estimada (Ano 1)</th>
                  <td className={`${s.kvValue} ${s.mono}`}>
                    {formatNumberBR(analysis.annual_generation_year1_kwh, 0)} kWh/ano
                  </td>
                </tr>
                <tr>
                  <th scope="row">Investimento total</th>
                  <td className={`${s.kvValue} ${s.mono}`}>
                    {formatCurrencyBRL(analysis.final_price_brl)}
                  </td>
                </tr>
                <tr>
                  <th scope="row">Payback estimado</th>
                  <td className={s.kvValue}>{analysis.simple_payback_label}</td>
                </tr>
                <tr>
                  <th scope="row">Modalidades de pagamento</th>
                  <td className={s.kvValue}>{paymentSummary || "Nenhuma modalidade marcada"}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <h4 className={s.sectionHeading}>3 Escopo, exclusões e condições comerciais</h4>
          <div className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <InlineDocumentField
                id="proposal-doc-field-included_services"
                name="included_services"
                label="Serviços e materiais inclusos"
                required
                multiline
                rows={3}
                maxLength={280}
                value={draft.included_services}
                missing={missingById.has("included_services")}
                error={getFieldError("included_services")}
                placeholder="Um item por linha"
                onChange={(val) => {
                  const next = { ...draft, included_services: val };
                  onProposalFieldChange({ included_services: val });
                  updateExportError(next);
                }}
                onBlur={() => handleBlur("included_services", "Serviços e materiais inclusos")}
              />
              <InlineDocumentField
                id="proposal-doc-field-exclusions"
                name="exclusions"
                label="O que não está incluso"
                required
                multiline
                rows={3}
                maxLength={220}
                value={draft.exclusions}
                missing={missingById.has("exclusions")}
                error={getFieldError("exclusions")}
                placeholder="Um item por linha"
                onChange={(val) => {
                  const next = { ...draft, exclusions: val };
                  onProposalFieldChange({ exclusions: val });
                  updateExportError(next);
                }}
                onBlur={() => handleBlur("exclusions", "O que não está incluso")}
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <InlineDocumentField
                  id="proposal-doc-field-price_adjustment"
                  name="price_adjustment"
                  label="Condição de reajuste"
                  required
                  maxLength={140}
                  value={draft.price_adjustment}
                  missing={missingById.has("price_adjustment")}
                  error={getFieldError("price_adjustment")}
                  placeholder="Ex.: Preço válido durante o prazo da proposta"
                  onChange={(val) => {
                    const next = { ...draft, price_adjustment: val };
                    onProposalFieldChange({ price_adjustment: val });
                    updateExportError(next);
                  }}
                  onBlur={() => handleBlur("price_adjustment", "Condição de reajuste")}
                  onEnterFlush={() => void onFlush()}
                />
              </div>
              <InlineDocumentField
                id="proposal-doc-field-validity_days"
                name="validity_days"
                label="Validade (dias)"
                type="number"
                min={1}
                max={90}
                step={1}
                mono
                value={draft.validity_days ? String(draft.validity_days) : ""}
                onChange={(val) => {
                  const num = val ? Number(val) : null;
                  onProposalFieldChange({ validity_days: num });
                }}
                onBlur={() => handleBlur("validity_days", "Validade (dias)")}
                onEnterFlush={() => void onFlush()}
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <InlineDocumentField
                id="proposal-doc-field-installation_days"
                name="installation_days"
                label="Prazo estimado de instalação (dias)"
                required
                type="number"
                min={1}
                max={730}
                step={1}
                mono
                value={draft.installation_days ? String(draft.installation_days) : ""}
                missing={missingById.has("installation_days")}
                error={getFieldError("installation_days")}
                onChange={(val) => {
                  const num = val ? Number(val) : null;
                  const next = { ...draft, installation_days: num };
                  onProposalFieldChange({ installation_days: num });
                  updateExportError(next);
                }}
                onBlur={() => handleBlur("installation_days", "Prazo estimado de instalação (dias)")}
                onEnterFlush={() => void onFlush()}
              />
              <InlineDocumentField
                id="proposal-doc-field-workmanship_months"
                name="workmanship_months"
                label="Garantia da instalação (meses)"
                required
                type="number"
                min={1}
                max={600}
                step={1}
                mono
                value={draft.workmanship_months ? String(draft.workmanship_months) : ""}
                missing={missingById.has("workmanship_months")}
                error={getFieldError("workmanship_months")}
                onChange={(val) => {
                  const num = val ? Number(val) : null;
                  const next = { ...draft, workmanship_months: num };
                  onProposalFieldChange({ workmanship_months: num });
                  updateExportError(next);
                }}
                onBlur={() => handleBlur("workmanship_months", "Garantia da instalação (meses)")}
                onEnterFlush={() => void onFlush()}
              />
            </div>

            <InlineDocumentField
              id="proposal-doc-field-commercial_notes"
              name="commercial_notes"
              label="Observações comerciais"
              multiline
              rows={3}
              value={draft.commercial_notes}
              missing={missingById.has("commercial_notes")}
              error={getFieldError("commercial_notes")}
              hint={`${draft.commercial_notes.length}/240 caracteres permitidos no PDF.`}
              placeholder="Condições adicionais sem promessas de retorno financeiro garantido"
              onChange={(val) => {
                const next = { ...draft, commercial_notes: val };
                onProposalFieldChange({ commercial_notes: val });
                updateExportError(next);
              }}
              onBlur={() => handleBlur("commercial_notes", "Observações comerciais")}
            />
          </div>

          <footer className={s.runningFooter}>
            <span>Proposta comercial editável na plataforma</span>
            <span>Papel A4 claro · Fonte única do projeto</span>
          </footer>
        </article>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] bg-[var(--surface)] px-4 py-3 sm:px-6">
        <p className="m-0 text-xs text-[var(--ink-muted)]">
          Contrato: ainda sem modelo jurídico gerável na plataforma; esta mesma estrutura de editor
          será reaproveitada quando o template revisado entrar no backend.
        </p>
        <Button
          id="btn-proposal-editor-download"
          type="button"
          size="sm"
          disabled={disabled || downloading}
          onClick={() => void handleDownload()}
          className="min-h-11 font-bold sm:min-h-9"
        >
          {downloading ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              Gerando PDF...
            </>
          ) : (
            <>
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Baixar PDF da Proposta
            </>
          )}
        </Button>
      </div>
    </div>
  );
}
