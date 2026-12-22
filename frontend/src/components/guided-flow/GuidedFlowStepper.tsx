"use client";

import React, { useRef } from "react";
import {
  CheckCircle2,
  Circle,
  Clock,
  FileText,
  LayoutDashboard,
  Lock,
  RefreshCw,
} from "lucide-react";

import type { EstadoEtapa, EtapaFluxoId, EtapaResumo } from "@/lib/types";
import { cn } from "@/lib/utils";

interface GuidedFlowStepperProps {
  etapas: EtapaResumo[];
  etapaAtual: EtapaFluxoId;
  onSelectEtapa: (id: EtapaFluxoId) => void;
  disabled?: boolean;
}

const STATUS_META: Record<
  EstadoEtapa,
  { label: string; icon: React.ComponentType<{ className?: string }>; badgeClass: string }
> = {
  concluida: {
    label: "Concluída",
    icon: CheckCircle2,
    badgeClass: "text-[#047857] bg-[#ECFDF5] border-[#A7F3D0]",
  },
  em_andamento: {
    label: "Em andamento",
    icon: Clock,
    badgeClass: "text-[#92400E] bg-[#FEF3C7] border-[#FDE68A]",
  },
  incompleta: {
    label: "Incompleta",
    icon: Circle,
    badgeClass: "text-[#475569] bg-[#F1F5F9] border-[#CBD5E1]",
  },
  desatualizada: {
    label: "Desatualizada",
    icon: RefreshCw,
    badgeClass: "text-[#9A3412] bg-[#FFEDD5] border-[#FDBA74]",
  },
  disponivel: {
    label: "Disponível",
    icon: Circle,
    badgeClass: "text-[#475569] bg-[#F8FAFC] border-[#E2E8F0]",
  },
  bloqueada: {
    label: "Bloqueada",
    icon: Lock,
    badgeClass: "text-[#94A3B8] bg-[#F8FAFC] border-[#E2E8F0]",
  },
};

export function GuidedFlowStepper({
  etapas,
  etapaAtual,
  onSelectEtapa,
  disabled = false,
}: GuidedFlowStepperProps) {
  const buttonRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const hubStep = etapas.find((e) => e.id === "visao_geral");
  const numberedSteps = etapas.filter((e) => e.numero !== null);
  const propostaStep = etapas.find((e) => e.id === "proposta");
  const orderedAll = [
    ...(hubStep ? [hubStep] : []),
    ...numberedSteps,
    ...(propostaStep ? [propostaStep] : []),
  ];

  function handleKeyDown(e: React.KeyboardEvent<HTMLButtonElement>, currentIndex: number) {
    const unlockedIndices = orderedAll
      .map((item, idx) => (item.desbloqueada ? idx : -1))
      .filter((idx) => idx >= 0);
    if (unlockedIndices.length === 0) return;

    const pos = unlockedIndices.indexOf(currentIndex);
    let targetIndex: number | null = null;

    if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      e.preventDefault();
      targetIndex = unlockedIndices[(pos + 1) % unlockedIndices.length];
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      e.preventDefault();
      targetIndex = unlockedIndices[(pos - 1 + unlockedIndices.length) % unlockedIndices.length];
    } else if (e.key === "Home") {
      e.preventDefault();
      targetIndex = unlockedIndices[0];
    } else if (e.key === "End") {
      e.preventDefault();
      targetIndex = unlockedIndices[unlockedIndices.length - 1];
    }

    if (targetIndex !== null) {
      const btn = buttonRefs.current[targetIndex];
      if (btn) {
        btn.focus();
      }
    }
  }

  return (
    <nav
      aria-label="Fluxo guiado de homologação"
      className="rounded-xl border border-[#E2E8F0] bg-white p-2.5 shadow-xs"
    >
      <div
        role="tablist"
        aria-orientation="horizontal"
        className="flex items-stretch gap-1.5 overflow-x-auto pb-1 sm:pb-0 snap-x"
      >
        {orderedAll.map((etapa, index) => {
          const isActive = etapaAtual === etapa.id;
          const isLocked = !etapa.desbloqueada;
          const meta = STATUS_META[etapa.estado] || STATUS_META.disponivel;
          const StatusIcon =
            etapa.id === "visao_geral"
              ? LayoutDashboard
              : etapa.id === "proposta"
                ? FileText
                : meta.icon;

          return (
            <React.Fragment key={etapa.id}>
              {etapa.id === "proposta" && (
                <div
                  aria-hidden="true"
                  className="mx-1 my-1.5 hidden w-px shrink-0 bg-[#E2E8F0] sm:block"
                />
              )}
              <button
                ref={(el) => {
                  buttonRefs.current[index] = el;
                }}
                id={`stepper-step-${etapa.id}`}
                role="tab"
                type="button"
                aria-selected={isActive}
                aria-disabled={isLocked || disabled}
                disabled={isLocked || disabled}
                tabIndex={isActive ? 0 : isLocked ? -1 : 0}
                onKeyDown={(e) => handleKeyDown(e, index)}
                onClick={() => {
                  if (!isLocked && !disabled) {
                    onSelectEtapa(etapa.id);
                  }
                }}
                title={
                  isLocked
                    ? `Bloqueada — conclua a etapa anterior usando Continuar para acessar ${etapa.titulo}`
                    : `${etapa.titulo} (${meta.label})`
                }
                className={cn(
                  "snap-start flex min-h-11 shrink-0 items-center gap-2 rounded-lg border px-3 py-2 text-left transition-all",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F5A114] focus-visible:ring-offset-2",
                  isActive
                    ? "border-[#11182B] bg-[#11182B] text-white shadow-xs"
                    : isLocked
                      ? "cursor-not-allowed border-[#E2E8F0] bg-[#F8FAFC] text-[#94A3B8] opacity-75"
                      : etapa.opcional
                        ? "cursor-pointer border-dashed border-[#CBD5E1] bg-[#F8FAFC] text-[#334155] hover:border-[#F5A114] hover:bg-[#FFFBEB]"
                        : "cursor-pointer border-[#E2E8F0] bg-white text-[#11182B] hover:border-[#CBD5E1] hover:bg-[#F8FAFC]",
                )}
              >
                <span
                  className={cn(
                    "flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-mono text-[11px] font-extrabold",
                    isActive
                      ? "bg-[#F5A114] text-[#11182B]"
                      : isLocked
                        ? "bg-[#E2E8F0] text-[#94A3B8]"
                        : etapa.estado === "concluida"
                          ? "bg-[#ECFDF5] text-[#047857] border border-[#A7F3D0]"
                          : etapa.estado === "desatualizada"
                            ? "bg-[#FFEDD5] text-[#9A3412] border border-[#FDBA74]"
                            : "bg-[#F1F5F9] text-[#334155]",
                  )}
                >
                  {etapa.numero !== null ? (
                    etapa.estado === "concluida" && !isActive ? (
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : isLocked ? (
                      <Lock className="h-3 w-3" aria-hidden="true" />
                    ) : (
                      etapa.numero
                    )
                  ) : (
                    <StatusIcon className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                </span>

                <div className="flex flex-col min-w-0">
                  <span className="text-xs font-bold leading-tight whitespace-nowrap">
                    {etapa.titulo}
                  </span>
                  <span
                    className={cn(
                      "mt-0.5 inline-flex items-center gap-1 text-[10px] font-semibold leading-none whitespace-nowrap",
                      isActive
                        ? "text-[#FDE68A]"
                        : isLocked
                          ? "text-[#94A3B8]"
                          : etapa.estado === "concluida"
                            ? "text-[#047857]"
                            : etapa.estado === "desatualizada"
                              ? "text-[#9A3412]"
                              : "text-[#64748B]",
                    )}
                  >
                    {etapa.opcional ? (
                      "Opcional"
                    ) : etapa.id === "visao_geral" ? (
                      "Hub"
                    ) : (
                      <>
                        <StatusIcon className="h-2.5 w-2.5 shrink-0" aria-hidden="true" />
                        <span>{meta.label}</span>
                      </>
                    )}
                  </span>
                </div>
              </button>
            </React.Fragment>
          );
        })}
      </div>
    </nav>
  );
}
