"use client";

import React from "react";
import {
  AlertOctagon,
  ArrowUpRight,
  CheckCircle2,
  ClipboardCheck,
  ExternalLink,
  Loader2,
  ShieldAlert,
  Upload,
} from "lucide-react";

import { Badge, Stamp } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type {
  CampoResolvido,
  EtapaDestinoId,
  GuidedFlowResponse,
  PendenciaItem,
  UploadStatusItem,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { NeoPortalGdPanel } from "./NeoPortalGdPanel";

const TRACKING_IDS = new Set(["neo_etapa", "neo_protocolo", "neo_devolutiva", "neo_correcao"]);
const METER_ORDER_IDS = new Set([
  "neo_ordem_disposicao",
  "neo_ordem_canal",
  "neo_ordem_referencia",
  "neo_ordem_data",
]);

function formatDateSaoPaulo(iso: string): string {
  try {
    return new Intl.DateTimeFormat("pt-BR", {
      timeZone: "America/Sao_Paulo",
      dateStyle: "short",
      timeStyle: "short",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

interface NeoElektroBlocksProps {
  flow: GuidedFlowResponse;
  moduleFields: Record<string, unknown>;
  fieldErrors: Record<string, string>;
  hasUnsavedChanges: boolean;
  saving: boolean;
  uploadingKind: string | null;
  reviewReason: string | null;
  representationAndRateioSlot: React.ReactNode;
  onFieldChange: (fieldId: string, value: unknown) => void;
  onSave: () => void;
  onUpload: (kind: string, file: File | null) => void;
  onConfirmReview: () => void;
  onNavigateEtapa: (etapa: EtapaDestinoId, field?: string) => void;
}

function DynamicFieldControl({
  campo,
  value,
  error,
  onChange,
}: {
  campo: CampoResolvido;
  value: unknown;
  error?: string;
  onChange: (nextVal: unknown) => void;
}) {
  return (
    <div className="space-y-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)]/70 p-3.5">
      <Label htmlFor={`field-${campo.id}`} className="text-xs font-bold text-[var(--ink)]">
        {campo.rotulo}
        {campo.obrigatorio ? <span className="ml-1 text-[var(--danger-text)]">*</span> : null}
      </Label>
      {campo.tipo === "select" ? (
        <Select
          id={`field-${campo.id}`}
          value={String(value ?? "")}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={error ? `error-${campo.id}` : undefined}
          onChange={(e) => onChange(e.target.value)}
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
        <div className="flex min-h-11 items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)]">
          <input
            id={`field-${campo.id}`}
            type="checkbox"
            checked={Boolean(value)}
            aria-invalid={Boolean(error) || undefined}
            aria-describedby={error ? `error-${campo.id}` : undefined}
            onChange={(e) => onChange(e.target.checked)}
            className="app-focus h-4 w-4 accent-[var(--navy-950)]"
          />
          <span aria-hidden="true">Confirmado</span>
        </div>
      ) : campo.tipo === "textarea" ? (
        <Textarea
          id={`field-${campo.id}`}
          rows={2}
          value={String(value ?? "")}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={error ? `error-${campo.id}` : undefined}
          onChange={(e) => onChange(e.target.value)}
          className="bg-[var(--surface)] text-xs"
        />
      ) : (
        <Input
          id={`field-${campo.id}`}
          value={String(value ?? "")}
          onChange={(e) => onChange(e.target.value)}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={error ? `error-${campo.id}` : undefined}
          className={cn(
            "min-h-11 bg-[var(--surface)] font-mono text-xs",
            error && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
          )}
        />
      )}
      {error && (
        <p id={`error-${campo.id}`} role="alert" className="text-[11px] font-semibold text-[var(--danger-text)]">
          {error}
        </p>
      )}
    </div>
  );
}

function focusFieldElement(id: string) {
  const el =
    document.getElementById(`field-${id}`) ??
    (id === "credit_allocations"
      ? document.getElementById("btn-add-beneficiary") ?? document.getElementById("field-remote_self_consumption")
      : null);
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "center" });
  el?.focus();
}

export function NeoElektroBlocks({
  flow,
  moduleFields,
  fieldErrors,
  hasUnsavedChanges,
  saving,
  uploadingKind,
  reviewReason,
  representationAndRateioSlot,
  onFieldChange,
  onSave,
  onUpload,
  onConfirmReview,
  onNavigateEtapa,
}: NeoElektroBlocksProps) {
  const portalBlock = flow.subetapas_avaliadas.find((s) => s.id === "neo_portal_gd");
  const confBlock = flow.subetapas_avaliadas.find((s) => s.id === "neo_conferencia_docs");
  const trackingFields = (portalBlock?.campos ?? []).filter((c) => TRACKING_IDS.has(c.id));
  const confFields = confBlock?.campos ?? [];
  const meterOrderFields = confFields.filter((c) => METER_ORDER_IDS.has(c.id));
  const otherConfFields = confFields.filter((c) => !METER_ORDER_IDS.has(c.id));
  const uploads: UploadStatusItem[] = confBlock?.uploads ?? [];
  const neoReview = flow.neo_review;
  const mbEvidence = neoReview?.meter_breaker_evidence;

  const activePendencias: PendenciaItem[] = flow.revisao_final.pendencias;

  const trackingSlot = (
    <div className="space-y-3 border-t border-[var(--border)] pt-3" data-testid="neo-tracking-form">
      <p className="text-[11px] font-bold uppercase tracking-wide text-[var(--ink-muted)]">
        Registrar protocolo, devolutiva ou correção
      </p>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {trackingFields.map((campo) => (
          <DynamicFieldControl
            key={campo.id}
            campo={campo}
            value={moduleFields[campo.id] ?? campo.valor ?? ""}
            error={fieldErrors[campo.id]}
            onChange={(val) => onFieldChange(campo.id, val)}
          />
        ))}
      </div>
      {neoReview && neoReview.events.length > 0 && (
        <ol className="space-y-2 border-t border-[var(--border)] pt-2 text-xs">
          {neoReview.events.map((event) => (
            <li key={event.id} className="break-words border-l-2 border-[var(--line)] pl-3">
              <strong>{event.neo_etapa}</strong> · {formatDateSaoPaulo(event.at)}
              {event.neo_protocolo ? ` · Protocolo ${event.neo_protocolo}` : ""}
              {event.neo_etapa === "Devolutiva" && event.neo_devolutiva ? <p>{event.neo_devolutiva}</p> : null}
              {["Correção", "Reenvio"].includes(event.neo_etapa) && event.neo_correcao ? (
                <p>{event.neo_correcao}</p>
              ) : null}
            </li>
          ))}
        </ol>
      )}
    </div>
  );

  return (
    <div className="space-y-5" data-testid="neo-elektro-three-blocks">
      {/* BLOCO 1 — COPIAR PRO PORTAL GD */}
      {flow.neo_portal && (
        <section id="bloco-1-portal-gd" aria-label="Bloco 1: Copiar pro Portal GD">
          <NeoPortalGdPanel
            sheet={flow.neo_portal}
            hasUnsavedChanges={hasUnsavedChanges}
            saving={saving}
            onSaveNow={onSave}
            trackingSlot={trackingSlot}
          />
        </section>
      )}

      {/* BLOCO 2 — CONFERIR DOCUMENTOS */}
      <Card id="bloco-2-conferir-documentos" className="border-[var(--line)] bg-[var(--surface)]" data-testid="neo-block-conferir">
        <CardHeader className="border-b border-[var(--border)] pb-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="space-y-1">
              <CardTitle className="flex items-center gap-2 font-sans text-base">
                <ClipboardCheck className="h-4 w-4 text-[var(--amber-600)]" aria-hidden="true" />
                2. Conferir documentos
              </CardTitle>
              <CardDescription className="text-xs">
                Envie os modelos oficiais baixados do portal, ART/TRT, procuração (quando solicitante ≠ titular),
                INMETRO/datasheets e registre a confirmação escrita medidor × disjuntor.
              </CardDescription>
            </div>
            {neoReview && (
              <Badge variant="outline" className="font-mono text-[10px]">
                {neoReview.installed_kw} kW · {neoReview.band}
              </Badge>
            )}
          </div>
        </CardHeader>

        <CardContent className="space-y-6 p-4 sm:p-5">
          {/* Representação e Rateio único (sem duplicação) */}
          {representationAndRateioSlot}

          {/* Anexos oficiais / complementares */}
          {uploads.length > 0 && (
            <div className="space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                Modelos oficiais e anexos obrigatórios
              </h4>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {uploads.map((up) => {
                  const isApplicable =
                    up.aplicavel ??
                    (up.doc_kind === "procuracao_assinada" ? !flow.applicant_is_holder : true);
                  if (up.doc_kind === "art_assinada") {
                    return (
                      <div
                        key={up.doc_kind}
                        className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5"
                      >
                        <div className="min-w-0">
                          <p className="text-xs font-bold text-[var(--ink)]">{up.rotulo}</p>
                          <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                            {up.enviado ? "ART/TRT anexada — confira na etapa RT." : "Anexe o PDF emitido pelo conselho."}
                          </p>
                        </div>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          className="min-h-10 shrink-0 text-xs"
                          onClick={() => onNavigateEtapa("rt_art")}
                        >
                          {up.enviado ? "Conferir ART/TRT" : "Anexar ART/TRT"}
                        </Button>
                      </div>
                    );
                  }
                  if (!isApplicable) {
                    return (
                      <div
                        key={up.doc_kind}
                        className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)]/70 p-3.5 opacity-85"
                      >
                        <div className="min-w-0">
                          <p className="text-xs font-bold text-[var(--ink)]">{up.rotulo}</p>
                          <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                            {up.motivo_nao_aplicavel || "Não aplicável neste projeto."}
                          </p>
                        </div>
                        <Badge variant="outline" className="shrink-0">
                          Não aplicável
                        </Badge>
                      </div>
                    );
                  }
                  return (
                    <div
                      key={up.doc_kind}
                      className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5"
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-bold text-[var(--ink)]">{up.rotulo}</p>
                        <p className="mt-0.5 truncate text-[11px] text-[var(--ink-muted)]">
                          {up.enviado
                            ? `Anexado: ${up.original_filename}`
                            : up.doc_kind.startsWith("neo_")
                              ? "PDF original, preserve o nome do arquivo."
                              : "PDF, JPG, PNG ou WEBP."}
                        </p>
                      </div>
                      <label
                        htmlFor={`field-${up.doc_kind}`}
                        className="inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--amber-600)] focus-within:outline-[3px] focus-within:outline-offset-2 focus-within:outline-[var(--focus-ring)] sm:min-h-10"
                      >
                        {uploadingKind === up.doc_kind ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                        ) : up.enviado ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
                        ) : (
                          <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                        )}
                        <span>
                          {up.enviado ? "Substituir" : "Anexar"}
                          <span className="sr-only"> {up.rotulo}</span>
                        </span>
                        <input
                          id={`field-${up.doc_kind}`}
                          disabled={saving || Boolean(uploadingKind)}
                          type="file"
                          accept={up.doc_kind.startsWith("neo_") ? ".pdf" : ".pdf,.jpg,.jpeg,.png,.webp"}
                          className="sr-only"
                          onChange={(e) => onUpload(up.doc_kind, e.target.files?.[0] ?? null)}
                        />
                      </label>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Evidência estruturada medidor × disjuntor */}
          {meterOrderFields.length > 0 && (
            <div className="space-y-3 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)]/40 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="text-xs font-bold text-[var(--ink)]">
                    Evidência escrita da ordem medidor × disjuntor geral
                  </h4>
                  <p className="text-[11px] text-[var(--ink-muted)]">
                    Conflito aberto: DIS-NOR-030 §6.12.1.1 vs DIS-NOR-031 §7.8.3. Preencha os 4 campos estruturados para o diagrama refletir a ordem confirmada.
                  </p>
                </div>
                <Badge variant={mbEvidence?.confirmed ? "emerald" : "amber"} className="text-[10px]">
                  {mbEvidence?.confirmed ? "Evidência estruturada ok" : "Pendente"}
                </Badge>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {meterOrderFields.map((campo) => (
                  <DynamicFieldControl
                    key={campo.id}
                    campo={campo}
                    value={moduleFields[campo.id] ?? campo.valor ?? ""}
                    error={fieldErrors[campo.id]}
                    onChange={(val) => onFieldChange(campo.id, val)}
                  />
                ))}
              </div>
            </div>
          )}

          {/* Conferência técnica mínima e documental */}
          {otherConfFields.length > 0 && (
            <div className="space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                Conferência técnica mínima e documental
              </h4>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {otherConfFields.map((campo) => (
                  <DynamicFieldControl
                    key={campo.id}
                    campo={campo}
                    value={moduleFields[campo.id] ?? campo.valor ?? ""}
                    error={fieldErrors[campo.id]}
                    onChange={(val) => onFieldChange(campo.id, val)}
                  />
                ))}
              </div>
            </div>
          )}

          {/* Registro de conferência da versão salva (autor, data, motivo de bloqueio) */}
          {neoReview && (
            <section className="space-y-3 rounded-xl border border-[var(--line)] bg-[var(--surface-subtle)] p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="font-bold text-[var(--ink)]">
                    Registro da conferência humana da versão salva
                  </h4>
                  <p className="text-[11px] text-[var(--ink-muted)]">
                    Versão {neoReview.record ? "conferida" : "aguardando conferência"} · SHA-256{" "}
                    <code className="font-mono">{neoReview.digest.slice(0, 12)}</code>
                  </p>
                </div>
                <Badge variant={neoReview.record ? "emerald" : "amber"} className="text-[10px]">
                  {neoReview.record ? "Conferida" : "Pendente"}
                </Badge>
              </div>
              {neoReview.record ? (
                <p className="text-[var(--ink)]">
                  Conferida por <strong>{neoReview.record.name || neoReview.record.actor}</strong> em{" "}
                  <strong>{formatDateSaoPaulo(neoReview.record.at)}</strong> (America/Sao_Paulo).
                </p>
              ) : (
                <p className="text-[var(--ink-muted)]">
                  A conferência humana não autentica assinaturas, quitação ou registros INMETRO no portal.
                </p>
              )}
              <details className="text-[11px] text-[var(--ink-muted)]">
                <summary className="app-focus inline-flex min-h-11 cursor-pointer items-center rounded py-1 font-semibold sm:min-h-9">Detalhes técnicos · SHA-256 completo e anexos</summary>
                <p className="mt-1 break-all font-mono">{neoReview.digest}</p>
                {Object.entries(neoReview.documents).map(([name, hash]) => (
                  <p className="my-1 break-all font-mono" key={name}>
                    {name} · {hash}
                  </p>
                ))}
              </details>
              <div className="flex flex-wrap items-center gap-3">
                <Button
                  type="button"
                  variant="navy"
                  size="sm"
                  className="min-h-11 text-xs sm:min-h-10"
                  aria-describedby={reviewReason ? "neo-review-reason" : undefined}
                  disabled={Boolean(reviewReason)}
                  onClick={onConfirmReview}
                >
                  Registrar conferência da versão salva
                </Button>
                {reviewReason && (
                  <span id="neo-review-reason" role="status" className="text-[11px] font-semibold text-[var(--warning-text)]">
                    Motivo do bloqueio: {reviewReason}
                  </span>
                )}
              </div>
            </section>
          )}
        </CardContent>
      </Card>

      {/* BLOCO 3 — PENDÊNCIAS DA CONCESSIONÁRIA */}
      <Card id="bloco-3-pendencias" className="border-[var(--line)] bg-[var(--surface)]" data-testid="neo-block-pendencias">
        <CardHeader className="border-b border-[var(--border)] pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 font-sans text-base">
                <ShieldAlert className="h-4 w-4 text-[var(--warning)]" aria-hidden="true" />
                3. Pendências da concessionária
              </CardTitle>
              <CardDescription className="text-xs">
                Somente regras ativas da Neoenergia Elektro, com severidade e ação direta para correção.
              </CardDescription>
            </div>
            <Badge variant={activePendencias.length === 0 ? "emerald" : "amber"} className="font-mono text-[10px]">
              {activePendencias.length} item(ns)
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="p-4 sm:p-5">
          {activePendencias.length === 0 ? (
            <div className="flex items-center gap-2 rounded-lg border border-[var(--success-border)] bg-[var(--success-bg)] px-3.5 py-3 text-xs font-semibold text-[var(--success-text)]">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              Nenhuma pendência ativa da Neoenergia Elektro. Prossiga para Diagramas / Revisão final.
            </div>
          ) : (
            <ul className="space-y-2.5">
              {activePendencias.map((item) => {
                const isSevere = item.severidade === "erro_grave";
                const Icon = isSevere ? AlertOctagon : ShieldAlert;
                return (
                  <li
                    key={`${item.codigo}-${item.o_que_falta.slice(0, 24)}`}
                    className={cn(
                      "flex flex-col gap-3 rounded-[var(--radius-sheet)] border p-3.5 sm:flex-row sm:items-start sm:justify-between",
                      isSevere
                        ? "border-[var(--danger)] border-dashed bg-[var(--danger-bg)]/70"
                        : "border-[var(--warning-border)] bg-[var(--warning-bg)]/45",
                    )}
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Icon
                          className={cn("h-4 w-4 shrink-0", isSevere ? "text-[var(--danger-text)]" : "text-[var(--warning)]")}
                          aria-hidden="true"
                        />
                        <Stamp
                          status={isSevere ? "bloqueado" : "pendencia"}
                          label={isSevere ? "Bloqueia exportação" : "Bloqueia protocolo"}
                        />
                        <p className="text-xs font-bold text-[var(--ink)]">{item.titulo}</p>
                      </div>
                      <p className="text-xs text-[var(--ink)]/90">{item.o_que_falta}</p>
                      <p className="font-mono text-[10.5px] text-[var(--ink-muted)]">{item.norma_ref}</p>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      aria-label={`Corrigir: ${item.titulo}`}
                      className="min-h-11 shrink-0 self-start bg-[var(--surface)] text-xs sm:min-h-9"
                      onClick={() => {
                        if (item.etapa_destino === "documentos_concessionaria") {
                          if (item.campo_destino) {
                            focusFieldElement(item.campo_destino);
                          } else {
                            const target = document.getElementById("bloco-2-conferir-documentos");
                            const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
                            target?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
                            target?.setAttribute("tabindex", "-1");
                            target?.focus({ preventScroll: true });
                          }
                        } else if (item.etapa_destino !== "revisao_final") {
                          onNavigateEtapa(item.etapa_destino, item.campo_destino ?? undefined);
                        }
                      }}
                    >
                      Corrigir
                      {item.etapa_destino === "documentos_concessionaria" ? (
                        <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                    </Button>
                  </li>
                );
              })}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
