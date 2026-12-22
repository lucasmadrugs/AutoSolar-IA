"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  ExternalLink,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { updateProjectGuidedFlow } from "@/lib/api";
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
}

const READINESS_STYLES: Record<
  EstadoProntidao,
  {
    bg: string;
    border: string;
    text: string;
    icon: React.ComponentType<{ className?: string }>;
    description: string;
  }
> = {
  bloqueado_erro_grave: {
    bg: "bg-red-50",
    border: "border-red-300",
    text: "text-red-900",
    icon: ShieldAlert,
    description:
      "Há violação objetiva da norma técnica da concessionária. A exportação permanece bloqueada até a correção dos erros graves abaixo.",
  },
  fora_do_escopo: {
    bg: "bg-amber-50",
    border: "border-amber-300",
    text: "text-amber-950",
    icon: AlertTriangle,
    description:
      "Esta configuração está fora do escopo automático declarado pelo módulo da concessionária. Revise as limitações antes de gerar material de estudo.",
  },
  estudo_com_pendencias: {
    bg: "bg-amber-50",
    border: "border-amber-300",
    text: "text-amber-950",
    icon: ClipboardCheck,
    description:
      "O pacote atual é de estudo/conferência. Resolva as pendências listadas abaixo ou substitua os modelos ausentes antes de protocolar.",
  },
  pendente_revisao: {
    bg: "bg-[#F8FAFC]",
    border: "border-[#CBD5E1]",
    text: "text-[#11182B]",
    icon: ClipboardCheck,
    description:
      "Nenhuma pendência aberta na conferência automática. Confirme a revisão técnica do RT para prosseguir ao Dossiê.",
  },
  apto_para_protocolo: {
    bg: "bg-[#ECFDF5]",
    border: "border-[#A7F3D0]",
    text: "text-[#047857]",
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
}: FinalReviewStepProps) {
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const rev = flow.revisao_final;
  const style = READINESS_STYLES[rev.estado_prontidao] || READINESS_STYLES.estudo_com_pendencias;
  const StatusIcon = style.icon;

  // Agrupa pendências por etapa/documento na ordem do fluxo
  const grouped = rev.pendencias.reduce<Record<string, PendenciaItem[]>>((acc, item) => {
    const key = item.grupo_etapa || "Revisão final";
    if (!acc[key]) acc[key] = [];
    acc[key].push(item);
    return acc;
  }, {});

  async function handleConfirmAndProceed() {
    setConfirming(true);
    setError(null);
    try {
      const updated = await updateProjectGuidedFlow(projectId, {
        etapa_atual: "revisao_final",
        marcar_revisao_concluida: true,
        avancar: true,
      });
      onFlowUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao avançar para o Dossiê.");
    } finally {
      setConfirming(false);
    }
  }

  return (
    <div className="space-y-5">
      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-700">
          {error}
        </div>
      )}

      {/* Estado de Prontidão Honesto */}
      <div className={cn("rounded-xl border p-5 space-y-3", style.bg, style.border, style.text)}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <StatusIcon className="h-6 w-6 shrink-0 mt-0.5" />
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider opacity-80">
                Revisão final — Estado real do projeto ({flow.utility_company})
              </p>
              <h2 className="font-display text-lg font-extrabold tracking-tight mt-0.5">
                {rev.rotulo_prontidao}
              </h2>
              <p className="mt-1 text-xs leading-relaxed opacity-90">{style.description}</p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Badge variant={rev.total_erros_graves > 0 ? "outline" : "emerald"} className={cn(rev.total_erros_graves > 0 && "border-red-400 bg-red-100 text-red-900")}>
              {rev.total_erros_graves} erro(s) grave(s)
            </Badge>
            <Badge variant={rev.total_pendencias > 0 ? "amber" : "emerald"}>
              {rev.total_pendencias} pendência(s)
            </Badge>
          </div>
        </div>

        <p className="text-[11px] border-t border-current/15 pt-2.5 opacity-90">
          <strong>Escopo e promessa do módulo:</strong> {flow.manifesto.identidade.promessa_honesta}
        </p>
      </div>

      {/* Artefatos desatualizados (stale) */}
      {rev.artefatos_desatualizados.length > 0 && (
        <Card className="border-orange-300 bg-orange-50/70 shadow-xs">
          <CardContent className="p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-start gap-2.5 text-xs text-orange-950">
              <RefreshCw className="h-4 w-4 shrink-0 mt-0.5 text-orange-700" />
              <div>
                <p className="font-bold">
                  Artefatos desatualizados após alteração em dados-base:{" "}
                  <span className="font-mono">{rev.artefatos_desatualizados.join(", ")}</span>
                </p>
                <p className="mt-0.5">
                  Regere os diagramas/dossiê antes da exportação final para não misturar dados novos com documentos antigos.
                </p>
              </div>
            </div>
            {rev.artefatos_desatualizados.includes("diagramas") && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="min-h-10 bg-white text-xs"
                onClick={() => onNavigateEtapa("diagramas")}
              >
                Regerar Diagramas →
              </Button>
            )}
          </CardContent>
        </Card>
      )}

      {/* Lista Única de Pendências e Erros Graves Agrupados por Etapa */}
      <Card className="border-[#E2E8F0] shadow-xs">
        <CardHeader className="border-b border-[#F1F5F9] pb-3">
          <CardTitle className="text-base">
            Lista completa de pendências e verificações normativas
          </CardTitle>
          <CardDescription className="text-xs">
            Este é o único ponto do fluxo onde pendências de preenchimento e erros graves são listados. Use os links diretos para corrigir cada campo.
          </CardDescription>
        </CardHeader>

        <CardContent className="p-5 space-y-5">
          {rev.pendencias.length === 0 ? (
            <div className="flex items-center gap-2.5 rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] p-4 text-sm font-semibold text-[#047857]">
              <CheckCircle2 className="h-5 w-5 shrink-0 text-[#10B981]" />
              Nenhuma pendência encontrada na conferência automática!
            </div>
          ) : (
            Object.entries(grouped).map(([groupTitle, items]) => (
              <div key={groupTitle} className="space-y-2.5">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64748B] flex items-center gap-2">
                  <span>{groupTitle}</span>
                  <span className="rounded-full bg-[#F1F5F9] px-2 py-0.5 font-mono text-[10px] text-[#334155]">
                    {items.length}
                  </span>
                </h3>

                <div className="space-y-2">
                  {items.map((item) => {
                    const isSevere = item.severidade === "erro_grave";
                    return (
                      <div
                        key={`${item.codigo}-${item.o_que_falta.slice(0, 24)}`}
                        className={cn(
                          "rounded-xl border p-3.5 flex flex-col gap-2.5 sm:flex-row sm:items-start sm:justify-between",
                          isSevere
                            ? "border-red-200 bg-red-50/50"
                            : "border-[#E2E8F0] bg-[#F8FAFC]",
                        )}
                      >
                        <div className="space-y-1 min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span
                              className={cn(
                                "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-extrabold uppercase",
                                isSevere
                                  ? "bg-red-100 text-red-800 border border-red-300"
                                  : "bg-amber-100 text-amber-900 border border-amber-300",
                              )}
                            >
                              {isSevere ? (
                                <>
                                  <ShieldAlert className="h-3 w-3" /> Erro grave
                                </>
                              ) : (
                                <>
                                  <AlertTriangle className="h-3 w-3" /> Pendência
                                </>
                              )}
                            </span>
                            <p className="text-xs font-bold text-[#11182B]">{item.titulo}</p>
                          </div>

                          <p className="text-xs text-[#334155] leading-relaxed">
                            <strong>O que falta / corrigir:</strong> {item.o_que_falta}
                          </p>
                          <p className="text-[11px] text-[#64748B]">
                            <strong>Por que é exigido:</strong> {item.por_que_exigido} ·{" "}
                            <span className="font-mono font-semibold text-[#334155]">
                              {item.norma_ref}
                            </span>
                          </p>
                        </div>

                        {item.etapa_destino !== "revisao_final" && (
                          <Button
                            id={`btn-fix-${item.codigo}`}
                            type="button"
                            size="sm"
                            variant={isSevere ? "navy" : "outline"}
                            onClick={() =>
                              onJumpToIssue(
                                item.etapa_destino,
                                item.subetapa_destino,
                                item.campo_destino,
                              )
                            }
                            className="min-h-11 shrink-0 text-xs self-start"
                          >
                            Corrigir
                            <ExternalLink className="h-3.5 w-3.5" />
                          </Button>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Navegação da Etapa 6 */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white p-4 shadow-xs">
        <Button
          type="button"
          variant="outline"
          onClick={() => onNavigateEtapa("diagramas")}
          className="min-h-11"
        >
          <ArrowLeft className="h-4 w-4" />
          Voltar (Diagramas)
        </Button>

        <Button
          id="btn-step6-confirm-to-dossier"
          type="button"
          variant="navy"
          disabled={confirming}
          onClick={handleConfirmAndProceed}
          className="min-h-11"
        >
          {confirming ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          {rev.bloqueado_exportacao_estudo
            ? "Ver resumo no Dossiê (exportação bloqueada)"
            : "Confirmar Revisão e Ir para o Dossiê"}
          <ArrowRight className="h-4 w-4 text-[#F5A114]" />
        </Button>
      </div>
    </div>
  );
}
