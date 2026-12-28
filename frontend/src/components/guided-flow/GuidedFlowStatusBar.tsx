"use client";

import { ArrowRight, CheckCircle2, Clock, FileWarning, ShieldAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { EstadoFluxo, EtapaFluxoId, GuidedFlowResponse } from "@/lib/types";

const STATE_STYLE: Record<
  EstadoFluxo,
  { variant: "outline" | "amber" | "emerald" | "navy" | "destructive"; Icon: typeof Clock }
> = {
  rascunho: { variant: "outline", Icon: Clock },
  estudo_com_pendencias: { variant: "amber", Icon: FileWarning },
  pronto_para_conferencia: { variant: "navy", Icon: Clock },
  conferido_escopo_validado: { variant: "emerald", Icon: CheckCircle2 },
  exportado_assinatura_protocolo: { variant: "emerald", Icon: CheckCircle2 },
};

export interface GuidedFlowStatusBarProps {
  flow: GuidedFlowResponse;
  activeEtapa: EtapaFluxoId;
  onJumpTo: (etapa: EtapaFluxoId, subetapa?: string | null, campo?: string | null) => void;
}

export function GuidedFlowStatusBar({ flow, activeEtapa, onJumpTo }: GuidedFlowStatusBarProps) {
  const state: EstadoFluxo = flow.estado_fluxo ?? "estudo_com_pendencias";
  const cfg = STATE_STYLE[state];
  const Icon = flow.revisao_final.total_erros_graves > 0 ? ShieldAlert : cfg.Icon;
  const activeCount = flow.pendencias_por_etapa?.[activeEtapa]?.length ?? 0;

  return (
    <div className="surface-sheet flex flex-wrap items-center justify-between gap-3 px-4 py-3">
      <div className="min-w-0 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={flow.revisao_final.total_erros_graves > 0 ? "destructive" : cfg.variant}>
            <Icon className="h-3.5 w-3.5" aria-hidden />
            {flow.honest_status?.rotulo ?? flow.rotulo_estado_fluxo ?? "Estudo exportável — não pronto para protocolo"}
          </Badge>
          {flow.revisao_final.total_erros_graves > 0 && (
            <Badge variant="destructive" className="font-mono">
              {flow.revisao_final.total_erros_graves} bloqueio(s)
            </Badge>
          )}
          {flow.revisao_final.total_pendencias > 0 && (
            <Badge variant="amber" className="font-mono">
              {flow.revisao_final.total_pendencias} pendência(s)
            </Badge>
          )}
          {activeCount > 0 && (
            <span className="text-[11px] font-medium text-[var(--ink-muted)]">
              ({activeCount} nesta etapa)
            </span>
          )}
        </div>
        {flow.consequencia_estado && (
          <p className="text-xs text-[var(--ink-muted)]">{flow.consequencia_estado}</p>
        )}
      </div>

      {flow.proxima_acao && (
        <Button
          type="button"
          size="sm"
          variant="outline"
          className="min-h-10 shrink-0"
          onClick={() =>
            onJumpTo(
              flow.proxima_acao!.etapa_destino,
              flow.proxima_acao!.subetapa_destino ?? null,
              flow.proxima_acao!.campo_destino ?? null,
            )
          }
        >
          <span className="truncate max-w-[16rem]">Ir para: {flow.proxima_acao.titulo}</span>
          <ArrowRight className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden />
        </Button>
      )}
    </div>
  );
}
