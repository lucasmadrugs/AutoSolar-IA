"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Download,
  ExternalLink,
  FileCheck2,
  FileText,
  Info,
  Loader2,
  Plus,
  Save,
  Trash2,
  Upload,
} from "lucide-react";

import { maskCpfOrCnpj, validateCpfCnpjInline } from "@/lib/formatters";
import { neoReviewReason, validateNeoRateio } from "@/lib/neoReview";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { EnergisaGuidedFormsPanel } from "./EnergisaGuidedFormsPanel";
import { NeoPortalGdPanel } from "./NeoPortalGdPanel";
import {
  downloadHomologationDocument,
  downloadModuleConferencePdf,
  getProjectHomologation,
  saveProjectHomologationConfig,
  updateProjectGuidedFlow,
  uploadGuidedFlowDocument,
} from "@/lib/api";
import type {
  CampoResolvido,
  CreditAllocationItem,
  EtapaDestinoId,
  GuidedFlowResponse,
  GuidedUploadKind,
  HomologationDossier,
  OfficialForms,
  Project,
  SiteSurvey,
} from "@/lib/types";
import { documentFieldText } from "@/lib/utilityFields";
import { cn } from "@/lib/utils";

interface UtilityDocumentsStepProps {
  project: Project;
  flow: GuidedFlowResponse;
  focusSubetapa?: string | null;
  focusField?: string | null;
  onNavigateEtapa: (etapa: EtapaDestinoId, field?: string) => void;
  onFlowUpdated: (nextFlow: GuidedFlowResponse) => void;
  onProjectUpdated?: () => void;
}

const ORIGIN_LABELS: Record<string, string> = {
  fatura: "Fatura / UC",
  equipamento: "Equipamentos",
  calculo: "Cálculo automático",
  perfil_rt: "Responsável Técnico",
  coordenada: "SIRGAS 2000",
  manual: "Entrada manual",
  upload: "Anexo",
};

const MODULE_STATUS_BADGE: Record<string, { label: string; variant: "navy" | "amber" | "outline" | "emerald" }> = {
  referencia: { label: "Módulo de referência", variant: "navy" },
  ativo_sp: { label: "Módulo declarativo SP", variant: "emerald" },
  estacionado: { label: "Módulo estacionado", variant: "amber" },
  generico: { label: "Modo genérico ABNT", variant: "outline" },
};

function focusDocumentControl(id: string) {
  let target = document.getElementById(`field-${id}`);
  if (id === "credit_allocations" && !target) {
    target = document.getElementById("btn-add-beneficiary") ?? document.getElementById("field-remote_self_consumption");
  }
  target?.scrollIntoView({ behavior: "smooth", block: "center" });
  target?.focus();
}

function validateExtraFieldInline(campo: CampoResolvido, rawValue: unknown): string | null {
  if (rawValue === null || rawValue === undefined || String(rawValue).trim() === "") {
    return null; // Falta não gera warning inline durante o preenchimento
  }
  const strVal = String(rawValue).trim();
  if (campo.validacao_formato === "percentual_0_100") {
    const n = Number(strVal.replace(",", "."));
    if (!Number.isFinite(n) || n < 0 || n > 100) {
      return "Informe um percentual entre 0 e 100%.";
    }
  } else if (campo.validacao_formato === "inteiro_positivo") {
    const n = Number(strVal);
    if (!Number.isInteger(n) || n <= 0) {
      return "Informe um número inteiro positivo.";
    }
  } else if (campo.validacao_formato === "numero_positivo") {
    const n = Number(strVal.replace(",", "."));
    if (!Number.isFinite(n) || n <= 0) {
      return "Informe um valor numérico positivo.";
    }
  } else if (campo.validacao_formato === "cnae") {
    const digits = strVal.replace(/\D/g, "");
    if (digits.length < 4 || digits.length > 7) {
      return "Formato de CNAE inválido (ex.: 4711-3/02 ou 4 dígitos).";
    }
  }
  return null;
}

export function UtilityDocumentsStep({
  project,
  flow,
  focusSubetapa,
  focusField,
  onNavigateEtapa,
  onFlowUpdated,
  onProjectUpdated,
}: UtilityDocumentsStepProps) {
  const applicableSubsteps = flow.subetapas_avaliadas.filter((s) => s.aplicavel);
  const nonApplicableSubsteps = flow.subetapas_avaliadas.filter((s) => !s.aplicavel);

  const [activeSubId, setActiveSubId] = useState<string>(
    focusSubetapa || flow.subetapa_atual || applicableSubsteps[0]?.id || "",
  );
  const [moduleFields, setModuleFields] = useState<Record<string, unknown>>({
    ...(flow.module_fields || {}),
  });
  const [applicantIsHolder, setApplicantIsHolder] = useState<boolean>(flow.applicant_is_holder);
  const [creditChangeRequested, setCreditChangeRequested] = useState<boolean>(
    flow.credit_change_requested,
  );

  // Rateio / Beneficiárias (canônico em homologation_config)
  const [dossier, setDossier] = useState<HomologationDossier | null>(null);
  const [remoteSelfConsumption, setRemoteSelfConsumption] = useState<boolean>(false);
  const [creditAllocations, setCreditAllocations] = useState<CreditAllocationItem[]>([]);
  const [official, setOfficial] = useState(false);
  const [officialForms, setOfficialForms] = useState<OfficialForms | null>(null);
  const [siteSurvey, setSiteSurvey] = useState<SiteSurvey | null>(null);
  const [acSpdSide, setAcSpdSide] = useState<"rede" | "inversor" | null>(null);
  const [includeTrifilar, setIncludeTrifilar] = useState<boolean>(false);

  const [uploadingKind, setUploadingKind] = useState<string | null>(null);
  const [downloadingDoc, setDownloadingDoc] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  const savedDraft = JSON.stringify(project.homologation_config?.official_forms_draft ?? null);
  useEffect(() => {
    let mounted = true;
    getProjectHomologation(project.id).then((d) => {
      if (!mounted) return;
      setDossier(d);
      setRemoteSelfConsumption(d.remote_self_consumption);
      setCreditAllocations(d.credit_allocations || []);
      setOfficial(Boolean(d.official_forms));
      const draft = JSON.parse(savedDraft) as OfficialForms | null;
      const saved = d.official_forms ?? d.official_forms_draft ?? draft ?? {};
      setOfficialForms({ ...saved, mobile: saved.mobile || project.client_phone || "",
        signing_city: saved.signing_city || saved.city || "" });
      setSiteSurvey(d.site_survey ?? null);
      setAcSpdSide(d.ac_spd_side ?? null);
      setIncludeTrifilar(Boolean(d.include_trifilar));
    }).catch(() => {
      if (mounted) setFeedback({ type: "error", text: "Falha ao carregar os dados do projeto. Recarregue a página." });
    });
    return () => {
      mounted = false;
    };
  }, [project.id, project.utility_company, project.client_phone, savedDraft]);

  const activeSub =
    (focusSubetapa && applicableSubsteps.find((s) => s.id === focusSubetapa)) ||
    applicableSubsteps.find((s) => s.id === activeSubId) ||
    applicableSubsteps[0] ||
    null;

  useEffect(() => {
    if (!focusField) return;
    const timer = setTimeout(() => focusDocumentControl(focusField), 100);
    return () => clearTimeout(timer);
  }, [focusField, activeSub?.id]);

  // Validação inline do rateio (erro de inconsistência imediato quando % fora de 0..100 ou regra Neoenergia)
  const allocationSum = creditAllocations.reduce(
    (acc, item) => acc + (Number.isFinite(item.percentage) ? item.percentage : 0),
    0,
  );
  const neoRateioValidation = flow.neo_review && remoteSelfConsumption
    ? validateNeoRateio(creditAllocations, project.client_document, dossier?.uc_number)
    : null;
  const hasInvalidRowPct = creditAllocations.some(
    (item) => !Number.isFinite(item.percentage) || item.percentage < 0 || item.percentage > 100,
  );
  const allocationInlineError = neoRateioValidation
    ? (neoRateioValidation.errors[0] ?? null)
    : hasInvalidRowPct
      ? "Cada UC beneficiária deve ter percentual entre 0% e 100%."
      : allocationSum > 100.01
        ? `A soma das beneficiárias (${allocationSum.toFixed(1)}%) ultrapassa 100%. Ajuste os percentuais.`
        : null;

  // Validação inline dos campos extras preenchidos na subetapa ativa
  const fieldErrors: Record<string, string> = {};
  for (const sub of applicableSubsteps) {
    for (const campo of sub.campos) {
      if (!campo.canonico) {
        const err = validateExtraFieldInline(campo, moduleFields[campo.id]);
        if (err) fieldErrors[campo.id] = err;
      }
    }
  }
  const documentErrors = flow.neo_review && remoteSelfConsumption
    ? creditAllocations.map(row => row.document ? validateCpfCnpjInline(row.document) : "Informe o CPF ou CNPJ.")
    : [];
  const hasAnyInlineError = Boolean(allocationInlineError) || documentErrors.some(Boolean) || Object.keys(fieldErrors).length > 0;
  const reviewReason = flow.neo_review ? neoReviewReason({
    flow, dossier, moduleFields, applicantIsHolder, creditChangeRequested, remoteSelfConsumption,
    creditAllocations, saving, uploadingKind, hasAnyInlineError,
  }) : null;

  async function persistAll(advance: boolean, nextSubId?: string) {
    if (flow.neo_review && (!dossier || uploadingKind || saving)) {
      setFeedback({ type: "error", text: reviewReason ?? "Aguarde o carregamento dos dados do projeto." });
      return;
    }
    if (hasAnyInlineError) {
      setFeedback({
        type: "error",
        text: neoRateioValidation && !neoRateioValidation.valid
          ? neoRateioValidation.errors[0]
          : "Corrija o erro de formato ou soma acima de 100% antes de salvar.",
      });
      return;
    }
    setSaving(true);
    setFeedback(null);
    try {
      let savedDossier = null;
      if (dossier) {
        const isEnergisa = Boolean(dossier.form_options);
        savedDossier = await saveProjectHomologationConfig(project.id, {
          remote_self_consumption: remoteSelfConsumption,
          credit_allocations: remoteSelfConsumption ? creditAllocations : [],
          entrance_photo_url: dossier.entrance_photo_url,
          breaker_photo_url: dossier.breaker_photo_url,
          module_doc_id: dossier.linked_module_doc?.id ?? null,
          inverter_doc_id: dossier.linked_inverter_doc?.id ?? null,
          ...(isEnergisa
            ? {
                official_forms: official ? officialForms : null,
                official_forms_draft: official ? null : officialForms,
                site_survey: siteSurvey,
                ac_spd_side: acSpdSide,
                include_trifilar: includeTrifilar,
              }
            : {}),
        });
      }

      const updatedFlow = await updateProjectGuidedFlow(project.id, {
        etapa_atual: "documentos_concessionaria",
        subetapa_atual: nextSubId ?? activeSubId,
        avancar: advance,
        applicant_is_holder: applicantIsHolder,
        ...(flow.neo_review ? {} : { credit_change_requested: creditChangeRequested }),
        module_fields: moduleFields,
      });
      if (savedDossier) {
        setDossier(savedDossier);
        onProjectUpdated?.();
      }
      onFlowUpdated(updatedFlow);
      if (!advance) {
        setFeedback({ type: "success", text: "Dados da subetapa salvos." });
      }
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar subetapa de documentos.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function confirmNeoReview() {
    if (!flow.neo_review || reviewReason) return;
    setSaving(true);
    try {
      const updated = await updateProjectGuidedFlow(project.id, {
        neo_confirm_hash: flow.neo_review.digest,
      });
      onFlowUpdated(updated);
      setFeedback({ type: "success", text: "Conferência da versão salva registrada. Consulte as pendências na revisão final." });
    } catch (err) {
      setFeedback({ type: "error", text: err instanceof Error ? err.message : "Revise os dados salvos." });
    } finally {
      setSaving(false);
    }
  }

  async function handleUpload(kind: string, file: File | null) {
    if (!file) return;
    setUploadingKind(kind);
    setFeedback(null);
    try {
      const previous = Object.entries(flow.neo_review?.documents ?? {})
        .find(([path]) => path.startsWith(`Anexos/${kind}/`))?.[1];
      const res = await uploadGuidedFlowDocument(project.id, kind as GuidedUploadKind, file, previous);
      const refreshed = await updateProjectGuidedFlow(project.id, {
        etapa_atual: "documentos_concessionaria",
        subetapa_atual: activeSubId,
      });
      onFlowUpdated(refreshed);
      setFeedback({ type: "success", text: `Arquivo enviado: ${res.original_filename}.` });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao enviar documento.",
      });
    } finally {
      setUploadingKind(null);
    }
  }

  async function handleDownloadDocPreview(docId: string, adapter: string) {
    setDownloadingDoc(docId);
    setFeedback(null);
    try {
      if (adapter === "access_form") {
        await downloadHomologationDocument(project.id, project.code, "access_form");
      } else if (adapter === "memorial") {
        await downloadHomologationDocument(project.id, project.code, "memorial");
      } else if (adapter === "procuracao") {
        await downloadHomologationDocument(project.id, project.code, "procuracao");
      } else if (adapter === "datasheets") {
        await downloadHomologationDocument(project.id, project.code, "datasheets");
      } else {
        await downloadModuleConferencePdf(project.id, project.code, docId);
      }
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Não foi possível gerar a prévia deste documento.",
      });
    } finally {
      setDownloadingDoc(null);
    }
  }

  const modStatus =
    MODULE_STATUS_BADGE[flow.manifesto.identidade.status_modulo] || MODULE_STATUS_BADGE.generico;

  return (
    <div className="space-y-5">
      {feedback && (
        <div
          aria-live="polite" role={feedback.type === "error" ? "alert" : "status"}
          className={cn(
            "rounded-xl border px-4 py-3 text-xs font-semibold",
            feedback.type === "success"
              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
              : "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
          )}
        >
          {feedback.text}
        </div>
      )}

      {/* Cabeçalho declarativo do módulo da concessionária (100% vindo do manifesto) */}
      <Card className="border-[var(--border)] shadow-xs">
        <CardHeader className="pb-3 border-b border-[var(--border)]">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="flex items-center gap-2 text-base">
                  <FileCheck2 className="h-4 w-4 text-[var(--amber-500)]" />
                  Documentos da Concessionária — {flow.manifesto.identidade.grupo}
                </CardTitle>
                <Badge variant={modStatus.variant}>{modStatus.label}</Badge>
              </div>
              <CardDescription className="mt-1 text-xs">
                {flow.manifesto.identidade.normas
                  .map((n) => `${n.codigo} (${n.revisao})`)
                  .join(" · ")}
              </CardDescription>
            </div>
            <div className="text-right text-[11px] text-[var(--ink-muted)]">
              <p className="font-semibold text-[var(--ink)]">
                Escopo: {flow.manifesto.escopo.ligacoes_suportadas.join(", ")} · até{" "}
                {flow.manifesto.escopo.potencia_max_kw} kW
              </p>
              <p>{flow.manifesto.protocolo.canal_portal}</p>
            </div>
          </div>
        </CardHeader>

        <CardContent className="p-4 space-y-4">
          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] px-3.5 py-2.5 text-xs text-[var(--ink)] flex items-start gap-2">
            <Info className="h-4 w-4 shrink-0 text-[var(--ink)] mt-0.5" />
            <span>{flow.manifesto.identidade.promessa_honesta}</span>
          </div>

          {/* Condições de aplicabilidade das subetapas */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <label className="flex min-h-11 items-center gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs font-semibold text-[var(--ink)] cursor-pointer">
              <input
                id="field-applicant_is_holder"
                type="checkbox"
                checked={!applicantIsHolder}
                onChange={(e) => setApplicantIsHolder(!e.target.checked)}
                className="h-4 w-4 accent-[var(--navy-950)]"
              />
              <span>Solicitante diferente do titular (exige procuração)</span>
            </label>

            <label className="flex min-h-11 items-center gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs font-semibold text-[var(--ink)] cursor-pointer">
              <input
                id="field-remote_self_consumption"
                type="checkbox"
                checked={remoteSelfConsumption}
                onChange={(e) => setRemoteSelfConsumption(e.target.checked)}
                className="h-4 w-4 accent-[var(--navy-950)]"
              />
              <span>Possui UCs beneficiárias / rateio de créditos</span>
            </label>

            {!flow.neo_review && (
              <label className="flex min-h-11 items-center gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs font-semibold text-[var(--ink)] cursor-pointer">
                <input
                  id="field-credit_change_requested"
                  type="checkbox"
                  checked={creditChangeRequested}
                  onChange={(e) => setCreditChangeRequested(e.target.checked)}
                  className="h-4 w-4 accent-[var(--navy-950)]"
                />
                <span>Alteração / descadastramento de compensação</span>
              </label>
            )}
          </div>

          {/* Tabela de Beneficiárias (quando aplicável) com validação inline */}
          {remoteSelfConsumption && (
            <div className="rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-xs font-bold text-[var(--ink)]">
                    Unidades Consumidoras Beneficiárias (Rateio de Créditos)
                  </p>
                  {flow.neo_review ? (
                    <p className="text-[11px] text-[var(--ink-muted)]">
                      Portal GD · {1 + creditAllocations.length} UC(s) incluindo a geradora. Informe somente as beneficiárias abaixo: todas devem ter o <strong>mesmo CPF/CNPJ</strong> do titular e somar <strong>exatamente 100%</strong> (não há resíduo na geradora). Soma atual:{" "}
                      <strong className="font-mono text-[var(--ink)]">
                        {allocationSum.toFixed(1)}%
                      </strong>
                    </p>
                  ) : (
                    <p className="text-[11px] text-[var(--ink-muted)]">
                      Soma atual:{" "}
                      <strong className="font-mono text-[var(--ink)]">
                        {allocationSum.toFixed(1)}%
                      </strong>{" "}
                      · Resíduo na geradora:{" "}
                      <strong className="font-mono text-[var(--success-text)]">
                        {Math.max(0, 100 - allocationSum).toFixed(1)}%
                      </strong>
                    </p>
                  )}
                </div>
                <Button
                  id="btn-add-beneficiary"
                  type="button"
                  size="sm"
                  variant="outline"
                  className="min-h-10 text-xs"
                  onClick={() =>
                    setCreditAllocations((prev) => {
                      const currentSum = prev.reduce(
                        (acc, row) => acc + (Number.isFinite(row.percentage) ? row.percentage : 0),
                        0,
                      );
                      const remaining = Math.round((100 - currentSum) * 100) / 100;
                      return [
                        ...prev,
                        {
                          uc_number: "",
                          holder_name: flow.neo_review ? project.client_name : "",
                          address: "",
                          ...(flow.neo_review && project.client_document
                            ? { document: maskCpfOrCnpj(project.client_document) }
                            : {}),
                          percentage: flow.neo_review ? Math.max(1, remaining) : Math.max(0, remaining),
                        },
                      ];
                    })
                  }
                >
                  <Plus className="h-3.5 w-3.5" />
                  Adicionar beneficiária
                </Button>
              </div>

              {allocationInlineError && (
                <p role="alert" className="text-xs font-semibold text-[var(--danger-text)]">
                  {allocationInlineError}
                </p>
              )}

              {creditAllocations.length > 0 && (
                <div className="space-y-2">
                  {creditAllocations.map((row, idx) => (
                    <div
                      key={idx}
                      className="grid grid-cols-1 gap-2 sm:grid-cols-12 items-center rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-2.5"
                    >
                      {flow.neo_review && (
                        <div className="sm:col-span-12">
                          <Input
                            inputMode="numeric"
                            aria-invalid={Boolean(documentErrors[idx])}
                            aria-describedby={documentErrors[idx] ? `beneficiary-error-${idx}` : undefined}
                            aria-label={`CPF ou CNPJ da beneficiária ${idx + 1}`}
                            placeholder="CPF ou CNPJ da beneficiária"
                            value={maskCpfOrCnpj(row.document ?? "")}
                            onChange={(e) => {
                              const next = [...creditAllocations];
                              next[idx] = { ...next[idx], document: maskCpfOrCnpj(e.target.value) };
                              setCreditAllocations(next);
                            }}
                            className="min-h-10 text-xs bg-[var(--surface)] aria-invalid:border-red-600"
                          />
                          {documentErrors[idx] && (
                            <p id={`beneficiary-error-${idx}`} className="mt-1 text-xs text-red-700" role="alert">
                              {documentErrors[idx]}
                            </p>
                          )}
                        </div>
                      )}
                      <Input
                        placeholder="Nº UC beneficiária"
                        value={row.uc_number}
                        onChange={(e) => {
                          const next = [...creditAllocations];
                          next[idx] = { ...next[idx], uc_number: e.target.value };
                          setCreditAllocations(next);
                        }}
                        className="sm:col-span-3 min-h-10 font-mono text-xs bg-[var(--surface)]"
                      />
                      <Input
                        placeholder="Titular"
                        value={row.holder_name}
                        onChange={(e) => {
                          const next = [...creditAllocations];
                          next[idx] = { ...next[idx], holder_name: e.target.value };
                          setCreditAllocations(next);
                        }}
                        className="sm:col-span-3 min-h-10 text-xs bg-[var(--surface)]"
                      />
                      <Input
                        placeholder="Endereço"
                        value={row.address}
                        onChange={(e) => {
                          const next = [...creditAllocations];
                          next[idx] = { ...next[idx], address: e.target.value };
                          setCreditAllocations(next);
                        }}
                        className="sm:col-span-3 min-h-10 text-xs bg-[var(--surface)]"
                      />
                      <Input
                        id={idx === 0 ? "field-credit_allocations" : undefined}
                        type="number"
                        step="0.1"
                        min={0}
                        max={100}
                        placeholder="%"
                        value={row.percentage}
                        onChange={(e) => {
                          const next = [...creditAllocations];
                          next[idx] = { ...next[idx], percentage: Number(e.target.value) };
                          setCreditAllocations(next);
                        }}
                        className="sm:col-span-2 min-h-10 font-mono text-xs bg-[var(--surface)]"
                      />
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        aria-label={`Remover beneficiária ${idx + 1}`}
                        onClick={() =>
                          setCreditAllocations((prev) => prev.filter((_, i) => i !== idx))
                        }
                        className="sm:col-span-1 min-h-10 px-2 text-[var(--danger)] hover:text-[var(--danger-text)]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  ))}
                </div>
              )}

              <div className="flex justify-end">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={saving || Boolean(allocationInlineError)}
                  onClick={() => persistAll(false)}
                  className="min-h-10 text-xs"
                >
                  Aplicar condições e atualizar subetapas
                </Button>
              </div>
            </div>
          )}

          {dossier?.form_options && (
            <EnergisaGuidedFormsPanel
              projectId={project.id}
              dossier={dossier}
              officialForms={officialForms}
              onOfficialFormsChange={setOfficialForms}
              siteSurvey={siteSurvey}
              onSiteSurveyChange={setSiteSurvey}
              acSpdSide={acSpdSide}
              onAcSpdSideChange={setAcSpdSide}
              includeTrifilar={includeTrifilar}
              onIncludeTrifilarChange={setIncludeTrifilar}
              official={official}
              onModeChange={setOfficial}
              onBeneficiaryImported={(candidate) => {
                setRemoteSelfConsumption(true);
                setCreditAllocations((prev) => [...prev, candidate]);
              }}
            />
          )}

          {flow.neo_portal && (
            <NeoPortalGdPanel
              sheet={flow.neo_portal}
              onGoToTracking={() => setActiveSubId("neo_andamento")}
            />
          )}

          {/* Seletor de Subetapas aplicáveis vindas do Manifesto */}
          <div className="flex flex-wrap gap-2 pt-1" role="tablist" aria-label="Subetapas de documentos">
            {applicableSubsteps.map((sub) => {
              const selected = activeSub?.id === sub.id;
              return (
                <button
                  key={sub.id}
                  id={`substep-tab-${sub.id}`}
                  role="tab"
                  type="button"
                  aria-selected={selected}
                  onClick={() => setActiveSubId(sub.id)}
                  className={cn(
                    "min-h-11 rounded-lg border px-3.5 py-2 text-left text-xs font-bold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--amber-500)]",
                    selected
                      ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                      : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--amber-600)]",
                  )}
                >
                  <span className="font-mono text-[10px] opacity-80 mr-1.5">{sub.codigo}</span>
                  {sub.titulo}
                </button>
              );
            })}
          </div>

          {nonApplicableSubsteps.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--ink-muted)]">
              <span className="font-semibold">Não aplicáveis neste projeto:</span>
              {nonApplicableSubsteps.map((sub) => (
                <span
                  key={sub.id}
                  className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface-subtle)] px-2.5 py-0.5"
                >
                  <span className="font-mono">{sub.codigo}</span> {sub.titulo}
                  {sub.motivo_nao_aplicavel ? ` (${sub.motivo_nao_aplicavel})` : ""}
                </span>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Conteúdo da Subetapa Ativa */}
      {activeSub && (
        <Card className="border-[var(--border)] shadow-xs">
          <CardHeader className="border-b border-[var(--border)] pb-3">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <CardTitle className="text-base">
                  <span className="font-mono text-[var(--amber-700)] mr-2">{activeSub.codigo}</span>
                  {activeSub.titulo}
                </CardTitle>
                <CardDescription className="mt-1 text-xs">{activeSub.descricao}</CardDescription>
              </div>
              <Badge variant="outline" className="bg-[var(--surface-subtle)] text-[11px]">
                Aplicável: {activeSub.quando_se_aplica}
              </Badge>
            </div>
          </CardHeader>

          <CardContent className="p-5 space-y-5">
            {/* Campos da subetapa (pré-preenchidos + extras do manifesto) */}
            {activeSub.campos.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                  Dados desta subetapa
                </h4>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  {activeSub.campos.map((campo) => {
                    const currentVal = moduleFields[campo.id] ?? campo.valor ?? "";
                    const readOnly = campo.canonico || !campo.editavel;
                    const fieldId = readOnly ? `summary-${campo.id}` : `field-${campo.id}`;
                    const err = !campo.canonico ? fieldErrors[campo.id] : undefined;

                    return (
                      <div
                        key={campo.id}
                        className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)]/70 p-3.5 space-y-1.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <Label htmlFor={fieldId} className="text-xs font-bold text-[var(--ink)]">
                            {campo.rotulo}
                          </Label>
                          <div className="flex items-center gap-1">
                            <span className="rounded bg-[var(--surface)] border border-[var(--border)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--ink-muted)]">
                              {ORIGIN_LABELS[campo.origem] || campo.origem}
                            </span>
                            {readOnly && (
                              <button
                                type="button"
                                aria-label={`Editar na origem: ${campo.rotulo}`}
                                onClick={() => {
                                  if (campo.etapa_origem === "documentos_concessionaria") {
                                    focusDocumentControl(campo.id);
                                  } else {
                                    onNavigateEtapa(campo.etapa_origem, campo.id);
                                  }
                                }}
                                className="text-[10px] font-bold text-[var(--amber-700)] hover:underline cursor-pointer"
                              >
                                Editar na origem →
                              </button>
                            )}
                          </div>
                        </div>

                        {readOnly ? (
                          <output
                            id={fieldId}
                            className={cn(
                              "block min-h-10 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs",
                              campo.preenchido ? "text-[var(--ink)]" : "font-semibold text-[var(--amber-700)]",
                            )}
                          >
                            {documentFieldText(campo)}
                          </output>
                        ) : campo.tipo === "select" ? (
                          <Select
                            id={`field-${campo.id}`}
                            value={String(currentVal ?? "")}
                            onChange={(e) =>
                              setModuleFields((prev) => ({ ...prev, [campo.id]: e.target.value }))
                            }
                            className="min-h-11 bg-[var(--surface)] text-xs"
                          >
                            <option value="">Selecione...</option>
                            {campo.opcoes.map((opt) => (
                              <option key={opt.valor} value={opt.valor}>
                                {opt.rotulo}
                              </option>
                            ))}
                          </Select>
                        ) : campo.tipo === "boolean" ? (
                          <label className="flex min-h-11 items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] cursor-pointer">
                            <input
                              id={`field-${campo.id}`}
                              type="checkbox"
                              checked={Boolean(currentVal)}
                              onChange={(e) =>
                                setModuleFields((prev) => ({
                                  ...prev,
                                  [campo.id]: e.target.checked,
                                }))
                              }
                              className="h-4 w-4 accent-[var(--navy-950)]"
                            />
                            <span>Confirmado</span>
                          </label>
                        ) : campo.tipo === "textarea" ? (
                          <Textarea
                            id={`field-${campo.id}`}
                            rows={2}
                            value={String(currentVal ?? "")}
                            onChange={(e) =>
                              setModuleFields((prev) => ({ ...prev, [campo.id]: e.target.value }))
                            }
                            className="bg-[var(--surface)] text-xs"
                          />
                        ) : (
                          <Input
                            id={`field-${campo.id}`}
                            value={String(currentVal ?? "")}
                            onChange={(e) =>
                              setModuleFields((prev) => ({ ...prev, [campo.id]: e.target.value }))
                            }
                            aria-invalid={Boolean(err)} aria-describedby={err ? `error-${campo.id}` : undefined}
                            className={cn(
                              "min-h-11 bg-[var(--surface)] text-xs font-mono",
                              err && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
                            )}
                          />
                        )}

                        {err && (
                          <p id={`error-${campo.id}`} role="alert" className="text-[11px] font-semibold text-[var(--danger-text)]">
                            {err}
                          </p>
                        )}
                        <p className="text-[10.5px] text-[var(--ink-muted)]">
                          {campo.dica ? `${campo.dica} · ` : ""}
                          <span className="font-mono">{campo.norma_ref}</span>
                        </p>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Documentos desta subetapa + declaração honesta de template oficial/ausência */}
            {activeSub.documentos.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                  Documentos gerados / esperados nesta subetapa
                </h4>
                <div className="space-y-3">
                  {activeSub.documentos.map(({ documento, aplicavel, motivo_nao_aplicavel, pode_gerar_previa }) => (
                    <div
                      key={documento.id}
                      className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2.5"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="space-y-1 min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <FileText className="h-4 w-4 text-[var(--ink)]" />
                            <p className="text-sm font-bold text-[var(--ink)]">{documento.nome_oficial}</p>
                            <Badge
                              variant={
                                documento.status_template === "oficial_preenchido"
                                  ? "emerald"
                                  : documento.status_template === "portal_externo"
                                    ? "navy"
                                    : "amber"
                              }
                            >
                              {documento.status_template === "oficial_preenchido"
                                ? "Modelo oficial"
                                : documento.status_template === "portal_externo"
                                  ? "Preenchimento no Portal"
                                  : "Conferência / Estudo"}
                            </Badge>
                          </div>
                          <p className="text-xs text-[var(--ink-muted)]">
                            Saída esperada:{" "}
                            <strong className="font-mono text-[var(--ink)]">
                              {documento.nome_arquivo_saida}
                            </strong>{" "}
                            · {documento.norma_ref}
                          </p>
                          <p className="text-[11px] text-[var(--ink-muted)]">
                            <strong>Assinatura:</strong> {documento.assinatura_exigida}
                          </p>
                          {documento.nao_substitui.length > 0 && (
                            <p className="text-[11px] text-[var(--ink-muted)]">
                              Não substitui: {documento.nao_substitui.join(", ")}.
                            </p>
                          )}
                        </div>

                        {aplicavel && pode_gerar_previa && (
                          <Button
                            id={`btn-preview-doc-${documento.id}`}
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={downloadingDoc === documento.id}
                            onClick={() =>
                              handleDownloadDocPreview(documento.id, documento.adapter_gerador || "")
                            }
                            className="min-h-11 shrink-0 text-xs"
                          >
                            {downloadingDoc === documento.id ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Download className="h-3.5 w-3.5 text-[var(--amber-700)]" />
                            )}
                            {documento.status_template === "oficial_preenchido"
                              ? "Baixar prévia"
                              : "Baixar folha de conferência"}
                          </Button>
                        )}
                      </div>

                      {documento.declaracao_ausencia && (
                        <div className="rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)]/70 px-3 py-2 text-[11px] text-[var(--warning-text)]">
                          {documento.declaracao_ausencia}
                        </div>
                      )}

                      {!aplicavel && motivo_nao_aplicavel && (
                        <p className="text-[11px] text-[var(--ink-muted)]">
                          Não aplicável neste projeto: {motivo_nao_aplicavel}.
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Uploads exigidos na subetapa */}
            {activeSub.id === "neo_oficiais" && flow.neo_review && (
              <section className="space-y-3 rounded-xl border border-[var(--border)] p-4 text-sm">
                <h4 className="font-bold">Conferência interna · {flow.neo_review.installed_kw} kW · {flow.neo_review.band}</h4>
                <p>Confira os dados salvos, os anexos e a ordem do medidor. A conferência humana não autentica assinaturas, quitação ou registros INMETRO.</p>
                <p>Versão {flow.neo_review.record ? "conferida" : "salva"} · <code>{flow.neo_review.digest.slice(0, 12)}</code></p>
                {flow.neo_review.record && (
                  <p>Conferida por {flow.neo_review.record.name || flow.neo_review.record.actor} em {new Date(flow.neo_review.record.at).toLocaleString("pt-BR")}.</p>
                )}
                <details>
                  <summary className="cursor-pointer">Detalhes avançados · SHA-256 da versão e dos anexos</summary>
                  <code className="break-all">{flow.neo_review.digest}</code>
                  {Object.entries(flow.neo_review.documents).map(([name, hash]) => (
                    <p className="my-2 break-all" key={name}>{name} · <code>{hash}</code></p>
                  ))}
                </details>
                <button type="button" className="rounded-lg bg-slate-900 px-3 py-2 text-white disabled:opacity-60"
                  aria-describedby={reviewReason ? "neo-review-reason" : undefined}
                  disabled={Boolean(reviewReason)}
                  onClick={confirmNeoReview}>Registrar conferência da versão salva</button>
                <p id="neo-review-reason" role="status">{reviewReason}</p>
              </section>
            )}
            {activeSub.id === "neo_andamento" && flow.neo_review && (
              <ol className="space-y-2 text-sm">
                {flow.neo_review.events.map((event) => (
                  <li key={event.id} className="break-words border-l-2 pl-3">
                    <strong>{event.neo_etapa}</strong> · {new Date(event.at).toLocaleString("pt-BR")} · {event.neo_protocolo}
                    {event.neo_etapa === "Devolutiva" && <p>{event.neo_devolutiva}</p>}
                    {["Correção", "Reenvio"].includes(event.neo_etapa) && <p>{event.neo_correcao}</p>}
                  </li>
                ))}
              </ol>
            )}
            {activeSub.uploads.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                  Anexos assinados / complementares desta subetapa
                </h4>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {activeSub.uploads.map((up) => up.doc_kind === "art_assinada" ? (
                    <Button key={up.doc_kind} variant="outline" type="button" onClick={() => onNavigateEtapa("rt_art")}>
                      {up.enviado ? "Conferir ART/TRT" : "Anexar ART/TRT do conselho"}
                    </Button>
                  ) : (
                    <div
                      key={up.doc_kind}
                      className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5"
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-bold text-[var(--ink)]">{up.rotulo}</p>
                        <p className="mt-0.5 truncate text-[11px] text-[var(--ink-muted)]">
                          {up.enviado
                            ? `Anexado: ${up.original_filename}`
                            : up.doc_kind.startsWith("neo_") ? "PDF original, preserve o nome do arquivo." : "PDF, JPG, PNG ou WEBP."}
                        </p>
                      </div>
                      <label
                        htmlFor={`field-${up.doc_kind}`}
                        className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] cursor-pointer"
                      >
                        {uploadingKind === up.doc_kind ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : up.enviado ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success-text)]" />
                        ) : (
                          <Upload className="h-3.5 w-3.5" />
                        )}
                        {up.enviado ? "Substituir" : "Anexar"}
                        <input
                          id={`field-${up.doc_kind}`}
                          disabled={Boolean(flow.neo_review && (saving || uploadingKind))}
                          type="file"
                          accept={up.doc_kind.startsWith("neo_") ? ".pdf" : ".pdf,.jpg,.jpeg,.png,.webp"}
                          className="sr-only"
                          onChange={(e) => handleUpload(up.doc_kind, e.target.files?.[0] ?? null)}
                        />
                      </label>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Notas técnicas da norma */}
            {activeSub.observacoes_norma.length > 0 && (
              <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5 space-y-1">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                  Observações da norma ({flow.manifesto.identidade.grupo})
                </p>
                <ul className="list-disc pl-4 space-y-1 text-xs text-[var(--ink)]">
                  {activeSub.observacoes_norma.map((obs, idx) => (
                    <li key={idx}>{obs}</li>
                  ))}
                </ul>
                {flow.manifesto.protocolo.portal_url && (
                  <a
                    href={flow.manifesto.protocolo.portal_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 pt-1 text-xs font-bold text-[var(--ink)] hover:text-[var(--amber-700)]"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Abrir portal da distribuidora
                  </a>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Barra de navegação da Etapa 4 */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 shadow-xs">
        <Button
          type="button"
          variant="outline"
          onClick={() => onNavigateEtapa("rt_art")}
          className="min-h-11"
        >
          <ArrowLeft className="h-4 w-4" />
          Voltar (RT e ART/TRT)
        </Button>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            id="btn-step4-save-draft"
            type="button"
            variant="outline"
            disabled={saving}
            onClick={() => persistAll(false)}
            className="min-h-11"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Salvar rascunho
          </Button>
          <Button
            id="btn-step4-continue"
            type="button"
            variant="navy"
            disabled={saving}
            onClick={() => persistAll(true)}
            className="min-h-11"
          >
            Salvar e Continuar para Diagramas
            <ArrowRight className="h-4 w-4 text-[var(--amber-500)]" />
          </Button>
        </div>
      </div>
    </div>
  );
}
