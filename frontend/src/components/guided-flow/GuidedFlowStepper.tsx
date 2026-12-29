"use client";

import { type ReactNode, useEffect, useRef } from "react";
import { ArrowRight, CheckCircle2, FileText, House, LockKeyhole } from "lucide-react";
import { Button } from "@/components/ui/button";
import { canVisit, completed, journey, normLabel } from "@/lib/journey";
import type { EtapaFluxoId, GuidedFlowResponse } from "@/lib/types";
import { cn } from "@/lib/utils";

type Props = {
  flow: GuidedFlowResponse;
  active: EtapaFluxoId;
  navigate: (id: EtapaFluxoId, sub?: string | null, field?: string | null) => void;
  disabled: boolean;
  saveStatus: ReactNode;
};

export function GuidedFlowStepper({ flow, active, navigate, disabled, saveStatus }: Props) {
  const { steps, next, jump, done } = journey(flow);
  const { grupo, normas } = flow.manifesto.identidade;
  const rail = useRef<HTMLDivElement>(null);
  const home = active === "visao_geral";
  const action = jump?.etapa_destino === next?.id ? jump : null;

  useEffect(() => {
    const nav = rail.current!.closest("nav")!;
    const root = document.documentElement;
    const previous = root.style.scrollPaddingTop;
    function reserveSpace() {
      const top = parseFloat(getComputedStyle(nav).top) || 0;
      root.style.scrollPaddingTop = `${home ? 84 : top + nav.offsetHeight + 12}px`;
    }
    const observer = new ResizeObserver(reserveSpace);
    observer.observe(nav);
    reserveSpace();
    return () => {
      observer.disconnect();
      root.style.scrollPaddingTop = previous;
    };
  }, [home]);

  useEffect(() => {
    const container = rail.current!;
    function center() {
      const current = container.querySelector<HTMLElement>('[aria-current="step"]');
      // Espaço para centralizar inclusive a primeira e a última em telas estreitas.
      const first = container.firstElementChild as HTMLElement;
      const last = container.lastElementChild as HTMLElement;
      const padding = (child: HTMLElement) =>
        current && container.clientWidth < 640
          ? Math.max(8, (container.clientWidth - child.offsetWidth) / 2) + "px"
          : "";
      container.style.paddingLeft = padding(first);
      container.style.paddingRight = padding(last);
      const left = current ? current.offsetLeft + (current.offsetWidth - container.clientWidth) / 2 : 0;
      container.scrollTo({
        left,
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      });
    }
    center();
    const observer = new ResizeObserver(center);
    observer.observe(container);
    return () => observer.disconnect();
  }, [active]);

  return (
    <nav
      aria-label="Jornada de Homologação"
      id="project-journey"
      tabIndex={-1}
      className={cn(
        "surface-sheet overflow-hidden bg-[var(--surface)] shadow-sm",
        !home && "sticky top-14 z-10 lg:top-[76px]",
      )}
    >
      <div
        className={cn("flex flex-wrap items-center gap-x-3 gap-y-1 px-3 sm:px-4", home ? "py-3" : "py-1.5")}
      >
        <div className="min-w-0 flex-1 basis-48">
          {home && <h2 className="text-base font-bold text-[var(--ink)]">Jornada de Homologação</h2>}
          <div className="flex flex-wrap gap-x-2 text-xs text-[var(--ink-muted)]">
            <strong className="text-[var(--ink)]">{grupo}</strong>
            <span
              className={cn("min-w-0", !home && "max-sm:truncate")}
              title={normas.map(normLabel).join(" · ")}
            >
              {normas.slice(0, 2).map(normLabel).join(" · ") || "ABNT"}
            </span>
          </div>
        </div>
        {saveStatus}
        <div className="flex max-w-full flex-wrap items-center gap-1">
          <Button
            type="button"
            size="icon"
            variant={home ? "outline" : "ghost"}
            title="Visão geral"
            aria-label="Visão geral"
            aria-current={home ? "page" : undefined}
            disabled={disabled}
            onClick={() => navigate("visao_geral")}
          >
            <House />
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            title="Proposta Comercial"
            aria-label="Proposta Comercial"
            aria-current={active === "proposta" ? "page" : undefined}
            className="px-2 text-xs"
            disabled={disabled}
            onClick={() => navigate("proposta")}
          >
            <FileText />
            <span className="hidden sm:inline">Proposta Comercial</span>
          </Button>
          {next && (
            <Button
              id="btn-hub-continue-flow"
              type="button"
              size="sm"
              disabled={disabled}
              className="h-auto min-h-9 min-w-0 flex-1 whitespace-normal px-2 text-xs sm:flex-none"
              onClick={() => navigate(next.id, action?.subetapa_destino, action?.campo_destino)}
            >
              Continuar: {next.titulo}
              <ArrowRight />
            </Button>
          )}
        </div>
      </div>
      <div
        ref={rail}
        className="relative flex gap-1 overflow-x-auto overscroll-x-contain border-t px-2 py-1.5 [scrollbar-width:thin]"
        onKeyDown={(e) => {
          if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(e.key)) return;
          const buttons = Array.from(
            e.currentTarget.querySelectorAll("button:enabled"),
          ) as HTMLButtonElement[];
          const index = buttons.indexOf(e.target as HTMLButtonElement);
          if (index < 0) return;
          e.preventDefault();
          const step = e.key === "ArrowRight" ? 1 : -1;
          buttons[
            e.key === "Home"
              ? 0
              : e.key === "End"
                ? buttons.length - 1
                : (index + step + buttons.length) % buttons.length
          ].focus();
        }}
      >
        {steps.map((s) => {
          const locked = !canVisit(flow, s.id);
          const current = s.id === active;
          const complete = completed(s);
          const state = locked
            ? "Bloqueada"
            : current
              ? "Atual"
              : complete
                ? "Concluída"
                : s.estado === "desatualizada"
                  ? "Desatualizada"
                  : "Pendente";
          return (
            <button
              type="button"
              key={s.id}
              disabled={locked || disabled}
              onClick={() => navigate(s.id)}
              aria-current={current ? "step" : undefined}
              aria-label={`${s.numero}. ${s.titulo} · ${state}`}
              title={`${s.titulo} · ${state}`}
              className={cn(
                "app-focus flex min-h-10 shrink-0 grow items-center justify-center gap-1.5 rounded-md px-2 text-xs font-semibold enabled:cursor-pointer",
                current
                  ? "bg-[var(--navy-950)] text-white"
                  : locked
                    ? "text-[var(--ink-subtle)]"
                    : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]",
              )}
            >
              {locked ? (
                <LockKeyhole size={14} />
              ) : complete ? (
                <CheckCircle2 size={16} className={current ? "text-white" : "text-[var(--success-text)]"} />
              ) : (
                <span
                  className={cn(
                    "grid size-5 place-items-center rounded-full border text-[11px]",
                    current && "border-[var(--amber-400)] text-[var(--amber-400)]",
                  )}
                >
                  {s.numero}
                </span>
              )}
              {s.id === "documentos_concessionaria" ? "Documentos" : s.titulo}
            </button>
          );
        })}
      </div>
      <div
        role="progressbar"
        aria-label="Etapas concluídas"
        aria-valuemin={0}
        aria-valuemax={steps.length}
        aria-valuenow={done}
        className="h-1 bg-[var(--surface-subtle)]"
      >
        <div
          className="h-full bg-[var(--amber-500)]"
          style={{ width: `${(100 * done) / (steps.length || 1)}%` }}
        />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-x-3 px-4 py-1 text-xs text-[var(--ink-muted)]">
        <span>
          {done} de {steps.length} concluídas · {flow.honest_status?.rotulo ?? flow.rotulo_estado_fluxo}
        </span>
        {jump &&
          !action &&
          (jump.etapa_destino !== active || jump.subetapa_destino || jump.campo_destino) && (
            <button
              type="button"
              disabled={disabled}
              className="app-focus min-h-7 cursor-pointer text-left font-semibold text-[var(--navy-800)] underline"
              onClick={() => navigate(jump.etapa_destino, jump.subetapa_destino, jump.campo_destino)}
            >
              Ir para: {steps.find((step) => step.id === jump.etapa_destino)?.titulo ?? jump.titulo}
            </button>
          )}
      </div>
    </nav>
  );
}
