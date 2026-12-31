"use client";

import { type ReactNode, useEffect, useRef } from "react";
import { ArrowRight, CheckCircle2, FileText, House, LockKeyhole } from "lucide-react";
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
  const rail = useRef<HTMLDivElement>(null);
  const home = active === "visao_geral";
  const action = jump?.etapa_destino === next?.id ? jump : null;
  const { hidden: headerHidden, onFocus: handleHeaderFocus, onBlur: handleHeaderBlur } =
    useAutoHideStickyHeader({
      enabled: !home,
      resetKey: active,
      containerRef: navRef,
    });

  useEffect(() => {
    const nav = navRef.current ?? rail.current!.closest("nav")!;
    const root = document.documentElement;
    const previous = root.style.scrollPaddingTop;
    const previousStickyOffset = root.style.getPropertyValue("--journey-sticky-offset");
    function reserveSpace() {
      const top = parseFloat(getComputedStyle(nav).top) || 0;
      const fullOffset = home ? 84 : top + nav.offsetHeight + 12;
      root.style.scrollPaddingTop = `${fullOffset}px`;
      const visibleOffset = home ? 84 : headerHidden ? Math.max(top, 76) + 12 : fullOffset;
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
      ref={navRef}
      aria-label="Jornada de Homologação"
      id="project-journey"
      tabIndex={-1}
      data-header-hidden={!home && headerHidden ? "true" : "false"}
      onFocus={handleHeaderFocus}
      onBlur={handleHeaderBlur}
      className={cn(
        "surface-sheet bg-[var(--surface)] shadow-sm",
        !home && [
          "sticky top-14 z-10 lg:top-[76px]",
          "motion-safe:transition-[transform,opacity] motion-safe:duration-200 motion-safe:ease-out motion-reduce:transition-none will-change-transform",
          headerHidden
            ? "-translate-y-[calc(100%+6rem)] opacity-0 pointer-events-none"
            : "translate-y-0 opacity-100 pointer-events-auto",
        ],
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
          {next && (
            <Button
              id="btn-hub-continue-flow"
              type="button"
              size="sm"
              disabled={disabled}
              className="h-auto min-h-11 min-w-0 flex-1 whitespace-normal px-2 text-xs sm:min-h-9 sm:flex-none"
              onClick={() => navigate(next.id, action?.subetapa_destino, action?.campo_destino)}
            >
              Continuar: {next.titulo}
              <ArrowRight aria-hidden="true" />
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
                "app-focus flex min-h-11 shrink-0 grow items-center justify-center gap-1.5 rounded-md px-2 text-xs font-semibold enabled:cursor-pointer sm:min-h-10",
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
    </nav>
  );
}
