"use client";

import { type ReactNode, useEffect, useRef } from "react";
import { ArrowRight, CheckCircle2, ChevronDown, FileText, House, LockKeyhole } from "lucide-react";
import { usePlatformContext } from "@/components/layout/PlatformContext";
import { Button } from "@/components/ui/button";
import { canVisit, completed, journey, normLabel } from "@/lib/journey";
import { useAutoHideStickyHeader } from "@/lib/stickyHeaderVisibility";
import type { EtapaFluxoId, GuidedFlowResponse, PendenciaItem } from "@/lib/types";

type EtapaComMotivos = GuidedFlowResponse["etapas"][number] & { motivos?: string[] };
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
  // Bug 7: pendências nomeadas por etapa (já vinham da API sem consumo) +
  // motivos de incompletude sem pendência correspondente.
  const pendenciasDe = (id: EtapaFluxoId): PendenciaItem[] => flow.pendencias_por_etapa?.[id] ?? [];
  const motivosDe = (id: EtapaFluxoId): string[] =>
    (flow.etapas.find((e) => e.id === id) as EtapaComMotivos | undefined)?.motivos ?? [];
  const contagemDe = (id: EtapaFluxoId) => pendenciasDe(id).length + motivosDe(id).length;
  const etapaDetalhe =
    steps.find((s) => s.id === active && contagemDe(s.id) > 0) ??
    steps.find((s) => canVisit(flow, s.id) && !completed(s) && contagemDe(s.id) > 0);
  const detalhePendencias = etapaDetalhe ? pendenciasDe(etapaDetalhe.id) : [];
  const detalheMotivos = etapaDetalhe ? motivosDe(etapaDetalhe.id) : [];
  const { grupo, normas } = flow.manifesto.identidade;
  const navRef = useRef<HTMLElement>(null);
  const home = active === "visao_geral";
  const action = jump?.etapa_destino === next?.id ? jump : null;
  const { projectContext } = usePlatformContext();
  const currentStep = flow.etapas.find((step) => step.id === active);
  const { expanded, toggle, hidden: headerHidden, onFocus: handleHeaderFocus, onBlur: handleHeaderBlur } =
    useAutoHideStickyHeader({
      enabled: !home,
      resetKey: active,
      containerRef: navRef,
    });

  useEffect(() => {
    const nav = navRef.current!;
    const root = document.documentElement;
    const previous = root.style.scrollPaddingTop;
    const previousStickyOffset = root.style.getPropertyValue("--journey-sticky-offset");
    function reserveSpace() {
      const fullOffset = home ? 0 : nav.offsetHeight + 12;
      root.style.scrollPaddingTop = `${fullOffset}px`;
      const visibleOffset = headerHidden ? 12 : fullOffset;
      root.style.setProperty("--journey-sticky-offset", `${visibleOffset}px`);
    }
    const observer = new ResizeObserver(reserveSpace);
    observer.observe(nav);
    reserveSpace();
    return () => {
      observer.disconnect();
      root.style.scrollPaddingTop = previous;
      if (previousStickyOffset) {
        root.style.setProperty("--journey-sticky-offset", previousStickyOffset);
      } else {
        root.style.removeProperty("--journey-sticky-offset");
      }
    };
  }, [home, headerHidden]);

  return (
    <nav
      ref={navRef}
      aria-label="Jornada de Homologação"
      id="project-journey"
      tabIndex={-1}
      data-compact={!expanded}
      data-header-hidden={!home && headerHidden ? "true" : "false"}
      onFocus={handleHeaderFocus}
      onBlur={handleHeaderBlur}
      className={cn(
        "surface-sheet bg-[var(--surface)] shadow-sm",
        !home && [
          "sticky top-0 z-10 max-h-[70dvh] overflow-y-auto",
          "motion-safe:transition-[transform,opacity] motion-safe:duration-200 motion-safe:ease-out motion-reduce:transition-none will-change-transform",
          headerHidden
            ? "-translate-y-[calc(100%+6rem)] opacity-0 pointer-events-none"
            : "translate-y-0 opacity-100 pointer-events-auto",
        ],
      )}
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 sm:px-4">
        {home ? (
          <h2 className="flex-1 basis-48 text-base font-bold text-[var(--ink)]">Jornada de Homologação</h2>
        ) : (
          <button
            type="button"
            className="app-focus flex min-h-11 min-w-0 flex-auto basis-full cursor-pointer items-center gap-2 rounded-md text-left text-sm hover:bg-[var(--surface-subtle)] sm:flex-1 sm:basis-52"
            aria-expanded={expanded}
            aria-controls="journey-details"
            title={expanded ? "Recolher etapas" : "Ver etapas"}
            onClick={toggle}
          >
            <span className="min-w-0 [overflow-wrap:anywhere]">
              <span className="block font-semibold text-[var(--ink)]">
                {currentStep?.numero && `Etapa ${currentStep.numero}/${steps.length} · `}
                {currentStep?.titulo || (active === "proposta" ? "Proposta Comercial" : "Jornada")}
              </span>
              <span className="font-mono text-xs text-[var(--ink-muted)]">{projectContext?.code}</span>
            </span>
            <ChevronDown aria-hidden="true" className={cn("size-4 shrink-0 text-[var(--link)]", expanded && "rotate-180")} />
          </button>
        )}
        {saveStatus}
        {next && (
          <Button
            id="btn-hub-continue-flow"
            type="button"
            size="sm"
            disabled={disabled}
            aria-label={`Continuar: ${next.titulo}`}
            className="ml-auto h-auto min-h-11 max-w-full whitespace-normal px-3 text-xs [overflow-wrap:anywhere]"
            onClick={() => navigate(next.id, action?.subetapa_destino, action?.campo_destino)}
          >
            {expanded ? `Continuar: ${next.titulo}` : "Continuar"}
            <ArrowRight aria-hidden="true" />
          </Button>
        )}
      </div>
      <div id="journey-details" hidden={!expanded}>
        <div className="flex flex-wrap items-center gap-1 border-t px-3 py-1">
          <div className="flex min-w-0 flex-1 basis-48 flex-wrap gap-x-2 text-xs text-[var(--ink-muted)] [overflow-wrap:anywhere]">
            <strong className="text-[var(--ink)]">{grupo}</strong>
            <span>{normas.map(normLabel).join(" · ") || "ABNT"}</span>
          </div>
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
            <House aria-hidden="true" />
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            title="Proposta Comercial"
            aria-label="Proposta Comercial"
            aria-current={active === "proposta" ? "page" : undefined}
            className="min-h-11 px-2 text-xs sm:min-h-9"
            disabled={disabled}
            onClick={() => navigate("proposta")}
          >
            <FileText aria-hidden="true" />
            <span className="hidden sm:inline">Proposta Comercial</span>
          </Button>
        </div>
        <div
          className="flex flex-wrap gap-1 border-t px-2 py-1.5"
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
            const pendentes = locked || complete ? 0 : contagemDe(s.id);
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
                aria-label={`${s.numero}. ${s.titulo} · ${state}${pendentes ? ` · ${pendentes} pendência${pendentes > 1 ? "s" : ""}` : ""}`}
                title={`${s.titulo} · ${state}${pendentes ? ` · ${pendentes} pendência${pendentes > 1 ? "s" : ""}` : ""}`}
                className={cn(
                  "app-focus flex min-h-11 max-w-full grow items-center justify-center gap-1.5 rounded-md px-2 text-xs font-semibold enabled:cursor-pointer sm:min-h-10",
                  current
                    ? "bg-[var(--active-bg)] text-[var(--active-fg)] ring-1 ring-[var(--active-border)]"
                    : locked
                      ? "text-[var(--ink-subtle)]"
                      : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]",
                )}
              >
                {locked ? (
                  <LockKeyhole size={14} aria-hidden="true" />
                ) : complete ? (
                  <CheckCircle2 size={16} aria-hidden="true" className={current ? "text-[var(--active-fg)]" : "text-[var(--success-text)]"} />
                ) : (
                  <span
                    aria-hidden="true"
                    className={cn(
                      "grid size-5 place-items-center rounded-full border text-[11px]",
                      current && "border-[var(--amber-400)] text-[var(--amber-400)]",
                    )}
                  >
                    {s.numero}
                  </span>
                )}
                {s.id === "documentos_concessionaria" ? "Documentos" : s.titulo}
                {pendentes > 0 && (
                  <span
                    aria-hidden="true"
                    className={cn(
                      "grid min-w-5 place-items-center rounded-full px-1 text-[11px] font-bold",
                      current ? "bg-[var(--amber-400)] text-[var(--on-amber)]" : "bg-[var(--amber-bg)] text-[var(--amber-700)]",
                    )}
                  >
                    {pendentes}
                  </span>
                )}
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
          <span role="status" aria-live="polite">
            {done} de {steps.length} concluídas · {flow.honest_status?.rotulo ?? flow.rotulo_estado_fluxo}
          </span>
          {jump &&
            !action &&
            (jump.etapa_destino !== active || jump.subetapa_destino || jump.campo_destino) && (
              <button
                type="button"
                disabled={disabled}
                className="app-focus inline-flex min-h-11 cursor-pointer items-center rounded px-1 text-left font-semibold text-[var(--link)] underline sm:min-h-9"
                onClick={() => navigate(jump.etapa_destino, jump.subetapa_destino, jump.campo_destino)}
              >
                Ir para: {steps.find((step) => step.id === jump.etapa_destino)?.titulo ?? jump.titulo}
              </button>
            )}
        </div>
        {etapaDetalhe && (
          <div className="border-t px-4 py-2 text-xs">
            <p className="font-semibold text-[var(--ink)]">
              {etapaDetalhe.numero}. {etapaDetalhe.titulo} ·{" "}
              {contagemDe(etapaDetalhe.id)} pendência{contagemDe(etapaDetalhe.id) > 1 ? "s" : ""}
            </p>
            <ul className="mt-1 max-h-32 overflow-y-auto space-y-1 pr-1">
              {detalhePendencias.map((pendencia) => (
                <li key={pendencia.codigo + pendencia.o_que_falta}>
                  <button
                    type="button"
                    disabled={disabled}
                    className="app-focus inline-flex min-h-9 cursor-pointer items-center rounded py-0.5 text-left text-[var(--link)] underline disabled:cursor-default sm:min-h-7"
                    onClick={() =>
                      navigate(pendencia.etapa_destino, pendencia.subetapa_destino, pendencia.campo_destino)
                    }
                  >
                    {pendencia.titulo}
                  </button>{" "}
                  <span className="text-[var(--ink-muted)]">— {pendencia.o_que_falta}</span>
                </li>
              ))}
              {detalheMotivos.map((motivo) => (
                <li key={motivo} className="text-[var(--ink-muted)]">
                  {motivo}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </nav>
  );
}
