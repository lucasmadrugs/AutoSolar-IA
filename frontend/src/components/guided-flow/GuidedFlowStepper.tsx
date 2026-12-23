"use client";

import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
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
  {
    label: string;
    icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  }
> = {
  concluida: { label: "Concluída", icon: CheckCircle2 },
  em_andamento: { label: "Em andamento", icon: Clock },
  incompleta: { label: "Incompleta", icon: Circle },
  desatualizada: { label: "Desatualizada", icon: RefreshCw },
  disponivel: { label: "Disponível", icon: Circle },
  bloqueada: { label: "Bloqueada", icon: Lock },
};

export function GuidedFlowStepper({
  etapas,
  etapaAtual,
  onSelectEtapa,
  disabled = false,
}: GuidedFlowStepperProps) {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const pillRef = useRef<HTMLSpanElement | null>(null);
  const buttonRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const wasVisibleRef = useRef(false);
  const lastActiveIdRef = useRef<EtapaFluxoId | null>(null);
  const [hasOverflow, setHasOverflow] = useState(false);
  const [navSide, setNavSide] = useState<"right" | "left">("right");

  const orderedAll = useMemo(() => {
    const hubStep = etapas.find((e) => e.id === "visao_geral");
    const numberedSteps = etapas.filter((e) => e.numero !== null);
    const propostaStep = etapas.find((e) => e.id === "proposta");
    return [
      ...(hubStep ? [hubStep] : []),
      ...numberedSteps,
      ...(propostaStep ? [propostaStep] : []),
    ];
  }, [etapas]);

  const movePill = useCallback((targetId: EtapaFluxoId, animate: boolean) => {
    const listEl = scrollRef.current;
    const pillEl = pillRef.current;
    if (!listEl || !pillEl) return;

    const activeBtn =
      Array.from(listEl.querySelectorAll<HTMLButtonElement>("button[data-step-id]")).find(
        (el) => el.dataset.stepId === targetId,
      ) ?? null;

    if (!activeBtn) {
      pillEl.style.opacity = "0";
      wasVisibleRef.current = false;
      lastActiveIdRef.current = null;
      return;
    }

    const left = activeBtn.offsetLeft;
    const top = activeBtn.offsetTop;
    const width = activeBtn.offsetWidth;
    const height = activeBtn.offsetHeight;

    if (!animate) {
      const prevTransition = pillEl.style.transition;
      pillEl.style.transition = "none";
      pillEl.style.transform = `translate3d(${left}px, ${top}px, 0)`;
      pillEl.style.width = `${width}px`;
      pillEl.style.height = `${height}px`;
      pillEl.style.opacity = "1";
      void pillEl.offsetWidth;
      pillEl.style.transition = prevTransition;
    } else {
      pillEl.style.transform = `translate3d(${left}px, ${top}px, 0)`;
      pillEl.style.width = `${width}px`;
      pillEl.style.height = `${height}px`;
      pillEl.style.opacity = "1";
    }

    listEl.dataset.sliding = "true";
    wasVisibleRef.current = true;
    lastActiveIdRef.current = targetId;
  }, []);

  const syncScrollState = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    const maxScroll = Math.max(0, el.scrollWidth - el.clientWidth);
    const overflow = maxScroll > 6;
    const atStart = el.scrollLeft <= 6;
    const atEnd = el.scrollLeft >= maxScroll - 6;

    setHasOverflow(overflow);
    if (overflow) {
      if (atEnd && !atStart) {
        setNavSide("left");
      } else if (atStart) {
        setNavSide("right");
      }
    }
  }, []);

  useLayoutEffect(() => {
    const shouldAnimate =
      wasVisibleRef.current &&
      lastActiveIdRef.current !== null &&
      lastActiveIdRef.current !== etapaAtual;
    movePill(etapaAtual, shouldAnimate);
  }, [etapaAtual, orderedAll, movePill]);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;

    const handleResize = () => {
      syncScrollState();
      movePill(lastActiveIdRef.current ?? etapaAtual, false);
    };

    const rafId = window.requestAnimationFrame(syncScrollState);
    el.addEventListener("scroll", syncScrollState, { passive: true });
    window.addEventListener("resize", handleResize);

    const observer =
      typeof ResizeObserver !== "undefined" ? new ResizeObserver(handleResize) : null;
    observer?.observe(el);

    return () => {
      window.cancelAnimationFrame(rafId);
      el.removeEventListener("scroll", syncScrollState);
      window.removeEventListener("resize", handleResize);
      observer?.disconnect();
    };
  }, [syncScrollState, movePill, etapaAtual, orderedAll.length]);

  useEffect(() => {
    const activeIndex = orderedAll.findIndex((item) => item.id === etapaAtual);
    if (activeIndex < 0) return;
    const activeBtn = buttonRefs.current[activeIndex];
    if (!activeBtn) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    activeBtn.scrollIntoView({
      behavior: prefersReduced ? "auto" : "smooth",
      inline: "nearest",
      block: "nearest",
    });

    const rafId = window.requestAnimationFrame(syncScrollState);
    return () => window.cancelAnimationFrame(rafId);
  }, [etapaAtual, orderedAll, syncScrollState]);

  function handleFloatingScroll() {
    const el = scrollRef.current;
    if (!el) return;
    const stepPx = Math.max(260, Math.round(el.clientWidth * 0.65));
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    el.scrollBy({
      left: navSide === "right" ? stepPx : -stepPx,
      behavior: prefersReduced ? "auto" : "smooth",
    });
  }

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
      buttonRefs.current[targetIndex]?.focus();
    }
  }

  return (
    <nav
      aria-label="Fluxo guiado de homologação"
      className="surface-sheet relative overflow-hidden p-2"
    >
      <div
        ref={scrollRef}
        role="tablist"
        aria-orientation="horizontal"
        className="t-stepper-list flex snap-x items-stretch gap-1.5 overflow-x-auto [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden"
      >
        <span ref={pillRef} className="t-stepper-pill" aria-hidden="true" />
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
                  className="mx-1 my-1.5 hidden w-px shrink-0 bg-[var(--line)] sm:block"
                />
              )}
              <button
                ref={(el) => {
                  buttonRefs.current[index] = el;
                }}
                id={`stepper-step-${etapa.id}`}
                data-step-id={etapa.id}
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
                  "t-stepper-tab flex min-h-11 shrink-0 snap-start items-center gap-2.5 rounded-[var(--radius-control)] border px-3 py-2 text-left",
                  isActive ? "app-focus-dark" : "app-focus",
                  isActive
                    ? "border-transparent bg-transparent text-[var(--surface)]"
                    : isLocked
                      ? "cursor-not-allowed border-[var(--border)] bg-[var(--surface-subtle)]/65 text-[var(--ink-subtle)] opacity-75"
                      : etapa.opcional
                        ? "cursor-pointer border-dashed border-[var(--line)] bg-[var(--surface-subtle)]/55 text-[var(--ink-muted)] hover:border-[var(--amber-600)] hover:bg-[var(--amber-bg)] hover:text-[var(--ink)]"
                        : "cursor-pointer border-[var(--border)] bg-transparent text-[var(--ink)] hover:border-[var(--line)] hover:bg-[var(--surface-subtle)]/80",
                )}
              >
                <span
                  className={cn(
                    "flex h-6 w-6 shrink-0 items-center justify-center rounded-[var(--radius-stamp)] font-mono text-[11px] font-bold tabular-nums transition-[color,background-color,border-color] duration-[var(--tabs-dur)] ease-[var(--tabs-ease)]",
                    isActive
                      ? "bg-[var(--amber-500)] text-[var(--navy-950)]"
                      : isLocked
                        ? "border border-[var(--border)] bg-[var(--surface)] text-[var(--ink-subtle)]"
                        : etapa.estado === "concluida"
                          ? "border border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
                          : etapa.estado === "desatualizada"
                            ? "border border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]"
                            : etapa.estado === "em_andamento"
                              ? "border border-[var(--amber-border)] bg-[var(--amber-bg)] text-[var(--amber-700)]"
                              : "border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
                  )}
                >
                  {etapa.numero !== null ? (
                    etapa.estado === "concluida" && !isActive ? (
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden={true} />
                    ) : isLocked ? (
                      <Lock className="h-3 w-3" aria-hidden={true} />
                    ) : (
                      etapa.numero
                    )
                  ) : (
                    <StatusIcon className="h-3.5 w-3.5" aria-hidden={true} />
                  )}
                </span>

                <div className="flex min-w-0 flex-col">
                  <span className="whitespace-nowrap font-sans text-xs font-semibold leading-tight">
                    {etapa.titulo}
                  </span>
                  <span
                    className={cn(
                      "mt-0.5 inline-flex items-center gap-1 whitespace-nowrap text-[10.5px] font-medium leading-none transition-colors duration-[var(--tabs-dur)] ease-[var(--tabs-ease)]",
                      isActive
                        ? "text-[var(--amber-border)]"
                        : isLocked
                          ? "text-[var(--ink-subtle)]"
                          : etapa.estado === "concluida"
                            ? "text-[var(--success-text)]"
                            : etapa.estado === "desatualizada"
                              ? "text-[var(--warning-text)]"
                              : etapa.estado === "em_andamento"
                                ? "text-[var(--amber-700)]"
                                : "text-[var(--ink-muted)]",
                    )}
                  >
                    {etapa.opcional ? (
                      "Opcional"
                    ) : etapa.id === "visao_geral" ? (
                      "Hub"
                    ) : (
                      <>
                        <StatusIcon className="h-2.5 w-2.5 shrink-0" aria-hidden={true} />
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

      {hasOverflow && (
        <>
          <div
            aria-hidden="true"
            className={cn(
              "pointer-events-none absolute inset-y-1 z-10 w-16",
              navSide === "right"
                ? "right-1 bg-gradient-to-l from-[var(--surface)] via-[var(--surface)]/92 to-transparent"
                : "left-1 bg-gradient-to-r from-[var(--surface)] via-[var(--surface)]/92 to-transparent",
            )}
          />
          <button
            id="btn-stepper-scroll-toggle"
            type="button"
            onClick={handleFloatingScroll}
            aria-label={
              navSide === "right"
                ? "Ver próximas etapas do fluxo"
                : "Voltar às etapas anteriores do fluxo"
            }
            title={
              navSide === "right"
                ? "Avançar visualização das etapas"
                : "Voltar visualização das etapas"
            }
            className={cn(
              "surface-liquid-glass app-focus absolute top-1/2 z-20 flex h-11 w-11 -translate-y-1/2 cursor-pointer items-center justify-center rounded-[var(--radius-pill)] text-[var(--ink)] active:scale-95 motion-reduce:active:scale-100",
              navSide === "right" ? "right-2.5" : "left-2.5",
            )}
          >
            {navSide === "right" ? (
              <ChevronRight className="h-4 w-4" aria-hidden={true} />
            ) : (
              <ChevronLeft className="h-4 w-4" aria-hidden={true} />
            )}
          </button>
        </>
      )}
    </nav>
  );
}
