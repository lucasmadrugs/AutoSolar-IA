"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  ClipboardCheck,
  ExternalLink,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { Badge, Stamp } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusAlert } from "@/components/ui/status-alert";
import { EssReview } from "./EssReview";
import {
  type ProjectAutosaveCoordinator,
} from "@/hooks/useProjectAutosave";
import { updateProjectGuidedFlow } from "@/lib/api";
import { isVersionConflictError } from "@/lib/projectAutosave";
import type {
  EstadoProntidao,
  EtapaDestinoId,
  EtapaFluxoId,
  GuidedFlowResponse,
  PendenciaItem,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface FinalReviewStepProps {
  projectId: string;
  flow: GuidedFlowResponse;
  onJumpToIssue: (etapa: EtapaDestinoId, subetapa?: string | null, campo?: string | null) => void;
  onNavigateEtapa: (etapa: EtapaFluxoId) => void;
  onFlowUpdated: (nextFlow: GuidedFlowResponse) => void;
  coordinator?: ProjectAutosaveCoordinator | null;
  onReloadProject?: () => Promise<void>;
}

const READINESS_STYLES: Record<
  EstadoProntidao,
  {
    container: string;
    iconClass: string;
    stampStatus: "bloqueado" | "pendencia" | "em_revisao" | "pronto";
    stampLabel: string;
    icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
    description: string;
  }
> = {
  bloqueado_erro_grave: {
    container:
      "border-[var(--danger)] border-dashed bg-[var(--danger-bg)] text-[var(--danger-text)]",
    iconClass: "text-[var(--danger)]",
    stampStatus: "bloqueado",
    stampLabel: "Bloqueia exportação",
    icon: ShieldAlert,
    description:
      "Há violação objetiva da norma técnica da concessionária. A exportação permanece bloqueada até a correção dos erros graves abaixo.",
  },
  fora_do_escopo: {
    container: "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
    iconClass: "text-[var(--warning)]",
    stampStatus: "pendencia",
    stampLabel: "Fora do escopo",
    icon: AlertTriangle,
    description:
      "Esta configuração está fora do escopo automático declarado pelo módulo da concessionária. Revise as limitações antes de gerar material de estudo.",
  },
  estudo_com_pendencias: {
    container: "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
    iconClass: "text-[var(--warning)]",
    stampStatus: "pendencia",
    stampLabel: "Aviso / estudo",
    icon: ClipboardCheck,
    description:
      "O pacote atual é de estudo/conferência. Resolva as pendências listadas abaixo ou substitua os modelos ausentes antes de protocolar.",
  },
  pendente_revisao: {
    container: "border-[var(--line)] bg-[var(--surface-subtle)] text-[var(--ink)]",
    iconClass: "text-[var(--navy-800)]",
    stampStatus: "em_revisao",
    stampLabel: "Aguarda revisão do RT",
    icon: ClipboardCheck,
    description:
      "Nenhuma pendência aberta na conferência automática. Confirme a revisão técnica do RT para prosseguir ao Dossiê.",
  },
  apto_para_protocolo: {
    container: "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]",
    iconClass: "text-[var(--success)]",
    stampStatus: "pronto",
    stampLabel: "Apto para protocolo",
    icon: ShieldCheck,
    description:
      "Todos os requisitos do escopo declarado foram validados. Confira as assinaturas do RT e do titular antes de protocolar.",
  },
};

export function FinalReviewStep({
  projectId,
  flow,
  onJumpToIssue,
  onNavigateEtapa,
  onFlowUpdated,
  coordinator = null,
  onReloadProject,
}: FinalReviewStepProps) {
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const rev = flow.revisao_final;
  const style = READINESS_STYLES[rev.estado_prontidao] || READINESS_STYLES.estudo_com_pendencias;
  const StatusIcon = style.icon;

  // Separa bloqueios de exportação de avisos/pendências sem bloqueio
  const visiblePendencias = rev.pendencias.filter((item) => {
    if (flow.ess_review?.items.some((i) => item.codigo === i.code)) return false;
    if (flow.ess_review?.allocation_errors.length && item.codigo === "CHK_CREDIT_ALLOCATION") return false;
    return true;
  });
  const blockingPendencias = visiblePendencias.filter((item) => item.severidade === "erro_grave");
  const warningPendencias = visiblePendencias.filter((item) => item.severidade !== "erro_grave");
  const extraBlockers = (rev.bloqueios_exportacao ?? []).filter(
    (msg) => !blockingPendencias.some((p) => p.o_que_falta === msg || p.titulo === msg),
  );
  const warningGrouped = warningPendencias.reduce<Record<string, PendenciaItem[]>>((acc, item) => {
    const key = item.grupo_etapa || "Revisão final";
    if (!acc[key]) acc[key] = [];
    acc[key].push(item);
    return acc;
  }, {});

  async function handleConfirmAndProceed() {
    setConfirming(true);
    setError(null);
    try {
      const updated = await updateProjectGuidedFlow(
        projectId,
        {
          etapa_atual: "revisao_final",
          marcar_revisao_concluida: true,
          avancar: true,
        },
        { versaoBase: coordinator?.getVersao() },
      );
      coordinator?.syncServerVersion(updated.project_versao, {
        section: "revisao_final",
        broadcast: true,
        markSaved: true,
      });
      onFlowUpdated(updated);
    } catch (err) {
      if (isVersionConflictError(err) && coordinator) {
        coordinator.reportConflict({
          sectionId: "revisao_final",
          conflict: err.conflict,
          localSnapshot: {},
          onApplyResolved: async () => {
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
          },
          onReloadSection: async () => {
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
          },
          onApplyToDuplicate: async () => {
            coordinator.clearConflict();
          },
        });
        return;
      }
      setError(err instanceof Error ? err.message : "Erro ao avançar para o Dossiê.");
    } finally {
      setConfirming(false);
    }
  }

  return (
    <div className="space-y-5">
      {error && (
        <StatusAlert
          severity="blocking"
          severityLabel="Erro"
          title="Não foi possível avançar para o Dossiê"
          description={error}
        />
      )}

      {/* Folha de Estado de Prontidão Honesto */}
      <section className={cn("space-y-3 rounded-[var(--radius-sheet)] border p-5", style.container)}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex min-w-0 items-start gap-3">
            <StatusIcon className={cn("mt-0.5 h-6 w-6 shrink-0", style.iconClass)} aria-hidden={true} />
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Stamp status={style.stampStatus} label={style.stampLabel} />
                <span className="text-xs font-medium opacity-85">
                  Revisão final · {flow.utility_company}
                </span>
              </div>
              <h2 className="font-sans text-lg font-bold tracking-[-0.02em] text-[var(--ink)]">
                {flow.honest_status?.rotulo ?? rev.rotulo_prontidao}
              </h2>
              <p className="text-xs leading-relaxed text-[var(--ink)]/85">{style.description}</p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Badge
              variant={rev.total_erros_graves > 0 ? "destructive" : "emerald"}
              className="tabular-nums"
            >
              {rev.total_erros_graves} erro(s) grave(s)
            </Badge>
            <Badge
              variant={rev.total_pendencias > 0 ? "amber" : "emerald"}
              className="tabular-nums"
            >
              {rev.total_pendencias} pendência(s)
            </Badge>
          </div>
        </div>

        <p className="border-t border-current/15 pt-2.5 text-xs text-[var(--ink)]/85">
          <strong>Escopo e promessa do módulo:</strong> {flow.manifesto.identidade.promessa_honesta}
        </p>
      </section>

      {/* Artefatos desatualizados (stale) */}
      {rev.artefatos_desatualizados.length > 0 && (
        <StatusAlert
          severity="warning"
          severityLabel="Desatualizado"
          title="Artefatos desatualizados após alteração em dados-base"
          description={
            <span>
              Regere os documentos antes da exportação final para não misturar dados novos com versões antigas:{" "}
              <strong className="font-mono">{rev.artefatos_desatualizados.join(", ")}</strong>.
            </span>
          }
          action={
            rev.artefatos_desatualizados.includes("diagramas") ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="min-h-11 bg-[var(--surface)]"
                onClick={() => onNavigateEtapa("diagramas")}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Regerar Diagramas
              </Button>
            ) : undefined
          }
        />
      )}

      {flow.ess_review && (
        <EssReview
          key={projectId}
          report={flow.ess_review}
          projectId={projectId}
          deadlines={flow.manifesto.protocolo.prazos_criticos}
          onFlowUpdated={onFlowUpdated}
          coordinator={coordinator}
        />
      )}

      {/* Bloqueios de exportação (separados de avisos) */}
      <section id="final-review-blockers" aria-labelledby="heading-final-review-blockers">
        <Card>
          <CardHeader className="border-b border-[var(--border)] pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle id="heading-final-review-blockers" className="font-sans text-base">
                  Bloqueios de exportação
                </CardTitle>
                <CardDescription className="text-xs">
                  Erros graves ou campos obrigatórios que impedem exportar o pacote até correção.
                </CardDescription>
              </div>
              <Badge
                variant={blockingPendencias.length + extraBlockers.length > 0 ? "destructive" : "emerald"}
                className="tabular-nums"
              >
                {blockingPendencias.length + extraBlockers.length} bloqueio(s)
              </Badge>
            </div>
          </CardHeader>

          <CardContent className="space-y-3 p-5">
            {blockingPendencias.length === 0 && extraBlockers.length === 0 ? (
              <p className="m-0 text-xs font-medium text-[var(--success-text)]">
                Nenhum bloqueio de exportação aberto.
              </p>
            ) : (
              <ul className="space-y-2">
                {blockingPendencias.map((item, idx) => (
                  <li
                    key={`${item.codigo}-blk-${idx}-${item.o_que_falta.slice(0, 24)}`}
                    className="flex flex-col gap-3 rounded-[var(--radius-sheet)] border border-dashed border-[var(--danger)] bg-[var(--danger-bg)] p-3.5 sm:flex-row sm:items-start sm:justify-between"
                  >
                    <div className="min-w-0 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <Stamp status="bloqueado" label="Erro grave · Bloqueia exportação" />
                        <p className="text-xs font-bold text-[var(--ink)]">{item.titulo}</p>
                      </div>
                      <p className="text-xs leading-relaxed text-[var(--ink)]/90">
                        <strong>O que corrigir:</strong> {item.o_que_falta}
                      </p>
                      <p className="text-[11.5px] text-[var(--ink-muted)]">
                        <strong>Regra / norma:</strong> {item.por_que_exigido} ·{" "}
                        <span className="font-mono font-semibold text-[var(--ink)]">
                          {item.norma_ref}
                        </span>
                      </p>
                    </div>
                    {item.etapa_destino !== "revisao_final" && (
                      <Button
                        id={`btn-fix-${item.codigo}-${idx}`}
                        type="button"
                        size="sm"
                        variant="navy"
                        aria-label={`Corrigir: ${item.titulo}`}
                        onClick={() =>
                          onJumpToIssue(
                            item.etapa_destino,
                            item.subetapa_destino,
                            item.campo_destino,
                          )
                        }
                        className="min-h-11 shrink-0 self-start text-xs"
                      >
                        Corrigir
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden={true} />
                      </Button>
                    )}
                  </li>
                ))}
                {extraBlockers.map((msg, idx) => (
                  <li
                    key={`extra-blk-${idx}`}
                    className="rounded-[var(--radius-sheet)] border border-dashed border-[var(--danger)] bg-[var(--danger-bg)] p-3.5 text-xs text-[var(--danger-text)]"
                  >
                    <Stamp status="bloqueado" label="Bloqueia exportação" />{" "}
                    <span className="ml-1 font-medium">{msg}</span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </section>

      {/* Avisos e pendências sem bloqueio (separados de bloqueios) */}
      <section id="final-review-warnings" aria-labelledby="heading-final-review-warnings">
        <Card>
          <CardHeader className="border-b border-[var(--border)] pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle id="heading-final-review-warnings" className="font-sans text-base">
                  Avisos sem bloqueio de exportação
                </CardTitle>
                <CardDescription className="text-xs">
                  Verificações informativas (ex.: INMETRO do módulo) e pendências não bloqueantes.
                </CardDescription>
              </div>
              <Badge
                variant={(rev.avisos_equipamentos?.length ?? 0) + warningPendencias.length > 0 ? "amber" : "emerald"}
                className="tabular-nums"
              >
                {(rev.avisos_equipamentos?.length ?? 0) + warningPendencias.length} aviso(s)
              </Badge>
            </div>
          </CardHeader>

          <CardContent className="space-y-5 p-5">
            {!!rev.avisos_equipamentos?.length && (
              <div
                id="equipment-warnings"
                role="status"
                className="rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4 text-sm text-[var(--ink)]"
              >
                <strong>Aviso sem bloqueio de exportação</strong>
                {rev.avisos_equipamentos.map((warning) => (
                  <p key={warning} className="mt-1 text-xs leading-relaxed">
                    {warning}
                  </p>
                ))}
              </div>
            )}

            {warningPendencias.length === 0 && !rev.avisos_equipamentos?.length ? (
              <StatusAlert
                severity="success"
                severityLabel="Conferido"
                title="Nenhum aviso ou pendência aberta na conferência automática"
                description="Confirme a revisão técnica abaixo para seguir ao Dossiê."
              />
            ) : (
              Object.entries(warningGrouped).map(([groupTitle, items]) => (
                <div key={groupTitle} className="space-y-2.5">
                  <h4 className="flex items-center gap-2 border-b border-[var(--border)] pb-1.5 text-xs font-semibold text-[var(--ink-muted)]">
                    <span>{groupTitle}</span>
                    <span className="rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface-subtle)] px-2 py-0.5 font-mono text-[10.5px] font-semibold tabular-nums text-[var(--ink)]">
                      {items.length}
                    </span>
                  </h4>

                  <ul className="space-y-2">
                    {items.map((item, idx) => (
                      <li
                        key={`${item.codigo}-${idx}-${item.o_que_falta.slice(0, 24)}`}
                        className="flex flex-col gap-3 rounded-[var(--radius-sheet)] border border-[var(--warning-border)] bg-[var(--surface-subtle)]/55 p-3.5 sm:flex-row sm:items-start sm:justify-between"
                      >
                        <div className="min-w-0 space-y-1.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <Stamp status="pendencia" label="Aviso · Sem bloqueio" />
                            <p className="text-xs font-bold text-[var(--ink)]">{item.titulo}</p>
                          </div>

                          <p className="text-xs leading-relaxed text-[var(--ink)]/90">
                            <strong>O que corrigir:</strong> {item.o_que_falta}
                          </p>
                          <p className="text-[11.5px] text-[var(--ink-muted)]">
                            <strong>Regra / norma:</strong> {item.por_que_exigido} ·{" "}
                            <span className="font-mono font-semibold text-[var(--ink)]">
                              {item.norma_ref}
                            </span>
                          </p>
                        </div>

                        {item.etapa_destino !== "revisao_final" && (
                          <Button
                            id={`btn-fix-${item.codigo}-${idx}`}
                            type="button"
                            size="sm"
                            variant="outline"
                            aria-label={`Corrigir: ${item.titulo}`}
                            onClick={() =>
                              onJumpToIssue(
                                item.etapa_destino,
                                item.subetapa_destino,
                                item.campo_destino,
                              )
                            }
                            className="min-h-11 shrink-0 self-start text-xs"
                          >
                            Corrigir
                            <ExternalLink className="h-3.5 w-3.5" aria-hidden={true} />
                          </Button>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </section>

      {/* Navegação da Etapa 6 */}
      <div className="surface-sheet flex flex-wrap items-center justify-between gap-3 p-4">
        <Button
          type="button"
          variant="outline"
          onClick={() => onNavigateEtapa("diagramas")}
          className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden={true} />
          Voltar (Diagramas)
        </Button>

        <Button
          id="btn-step6-confirm-to-dossier"
          type="button"
          variant="navy"
          loading={confirming}
          onClick={handleConfirmAndProceed}
          className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
        >
          {rev.bloqueado_exportacao_estudo
            ? "Ver resumo no Dossiê (exportação bloqueada)"
            : flow.ess_review ? "Ir para o dossiê de estudo" : "Confirmar Revisão e Ir para o Dossiê"}
          <ArrowRight className="h-4 w-4 text-[var(--amber-500)]" aria-hidden={true} />
        </Button>
      </div>
    </div>
  );
}
