"use client";

import Image from "next/image";
import { useEffect, useId, useMemo, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { Maximize2, Minimize2, Minus, Plus } from "lucide-react";
import type { SheetZone } from "@/lib/types";
import { limitZoom, overview, sheetRect, validZones, type View } from "@/lib/diagramView";
import { cn } from "@/lib/utils";

const preference = "autosolar.diagramas.zoomAutomatico";
function autoZoom() {
  try {
    return localStorage.getItem(preference) !== "false";
  } catch {
    return true;
  }
}
function subscribe(listener: () => void) {
  window.addEventListener(preference, listener);
  window.addEventListener("storage", listener);
  return () => {
    window.removeEventListener(preference, listener);
    window.removeEventListener("storage", listener);
  };
}

type Props = {
  svg: string;
  alt: string;
  ratio: number;
  zones: SheetZone[];
  selected?: string;
  onSelect?: (id: string) => void;
  children?: ReactNode;
};

export function DiagramViewport({ svg, alt, ratio, zones, selected, onSelect, children }: Props) {
  const hintId = useId();
  const card = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLDivElement>(null);
  const exitingByButton = useRef(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const drag = useRef<{ x: number; y: number; view: View; moved: boolean } | null>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const [full, setFull] = useState<"native" | "expanded" | null>(null);
  const [manual, setManual] = useState(overview);
  const [focus, setFocus] = useState("");
  const [highlight, setHighlight] = useState("");
  const [moving, setMoving] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const preferenceValue = useSyncExternalStore(subscribe, autoZoom, () => true);
  const [localChoice, setLocalChoice] = useState<boolean>();
  const automatic = localChoice ?? preferenceValue;
  const active = selected ?? highlight;
  const regions = useMemo(() => validZones(zones), [zones]);
  const source = useMemo(
    () => (svg.startsWith("data:image/") ? svg : "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg)),
    [svg],
  );
  const box = focus && focus === active ? regions.find((z) => z.zone_id === focus)?.bbox : undefined;
  const { style, view } = sheetRect(size.w, size.h, ratio, manual, box);

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      setSize({ w: entry.contentRect.width, h: entry.contentRect.height });
    });
    observer.observe(canvas.current!);
    return () => observer.disconnect();
  }, []);

  function move(next: View) {
    setManual(next);
    setFocus("");
  }

  function reset() {
    move(overview);
    setAnnouncement("Zoom restaurado para 100%.");
  }

  function changeZoom(delta: number) {
    const zoom = limitZoom(view.zoom + delta);
    move(zoom === 100 ? overview : { ...view, zoom });
    setAnnouncement(`Zoom ${zoom}%.`);
  }

  function select(zone: SheetZone) {
    setHighlight(zone.zone_id);
    onSelect?.(zone.zone_id);
    setAnnouncement(`Região selecionada: ${zone.label}.`);
    if (!automatic) return;
    if (box && focus === zone.zone_id) reset();
    else {
      setManual(overview);
      setFocus(zone.zone_id);
    }
  }

  useEffect(() => {
    const element = card.current!;
    const sync = () => {
      if (document.fullscreenElement === element) setFull("native");
      else if (full === "native") {
        setFull(null);
        if (!exitingByButton.current) {
          setFocus("");
          setManual(overview);
        }
        exitingByButton.current = false;
        toggle.current?.focus();
      }
    };
    document.addEventListener("fullscreenchange", sync);
    return () => document.removeEventListener("fullscreenchange", sync);
  }, [full]);

  useEffect(() => {
    if (full !== "expanded") return;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = overflow;
    };
  }, [full]);

  async function fullscreen() {
    if (full === "expanded") {
      setFull(null);
      toggle.current?.focus();
      return;
    }
    if (document.fullscreenElement === card.current) {
      exitingByButton.current = true;
      await document.exitFullscreen();
      return;
    }
    try {
      if (card.current?.requestFullscreen && document.fullscreenEnabled !== false) {
        await card.current.requestFullscreen();
        return;
      }
    } catch {
      /* Navegadores incorporados podem recusar a API. */
    }
    setFull("expanded");
    toggle.current?.focus();
  }

  useEffect(() => {
    function escape(event: KeyboardEvent) {
      if (event.key !== "Escape" || (!full && !focus && manual.zoom === 100)) return;
      if (!full && card.current?.closest("dialog") !== document.querySelector("dialog[open]")) return;
      event.preventDefault();
      event.stopPropagation();
      setManual(overview);
      setFocus("");
      if (full === "expanded") setFull(null);
      if (document.fullscreenElement === card.current) void document.exitFullscreen();
      if (full) toggle.current?.focus();
    }
    document.addEventListener("keydown", escape, true);
    return () => document.removeEventListener("keydown", escape, true);
  }, [full, focus, manual.zoom]);

  const label = full === "expanded" ? "Sair do modo expandido" : full ? "Sair da tela cheia" : "Tela cheia";
  const action =
    "app-focus grid size-9 cursor-pointer place-items-center rounded-md hover:bg-[var(--line)] disabled:cursor-default disabled:opacity-40";
  return (
    <div
      ref={card}
      role={full === "expanded" ? "dialog" : undefined}
      aria-modal={full === "expanded" ? true : undefined}
      aria-label={full === "expanded" ? "Prancha do diagrama em tela expandida" : undefined}
      className={cn(
        "flex min-h-0 min-w-0 flex-col bg-[var(--surface)] text-[var(--ink)]",
        full === "expanded" ? "fixed inset-0 z-[100] h-dvh w-screen" : full ? "h-full w-full" : "h-full",
      )}
      onKeyDown={(event) => {
        if (event.key === "Tab" && full) {
          const targets = Array.from(
            event.currentTarget.querySelectorAll<HTMLElement>(
              'a[href], button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex="0"]',
            ),
          );
          if (targets.length === 0) return;
          const first = targets[0],
            last = targets[targets.length - 1];
          if (event.shiftKey ? event.target === first : event.target === last) {
            event.preventDefault();
            (event.shiftKey ? last : first).focus();
          }
        }
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        const target = event.target as HTMLElement | null;
        const tag = target?.tagName;
        const inputType = target instanceof HTMLInputElement ? target.type : "";
        const isTextControl =
          tag === "TEXTAREA" ||
          tag === "SELECT" ||
          (tag === "INPUT" && !["checkbox", "radio", "button", "submit", "reset", "range", "color", "file"].includes(inputType));
        if (isTextControl) return;
        if (event.key === "+" || event.key === "=") changeZoom(25);
        else if (event.key === "-") changeZoom(-25);
        else if (event.key === "0") reset();
        else if (event.key.startsWith("Arrow") && view.zoom > 100) {
          const dx = Number(event.key === "ArrowRight") - Number(event.key === "ArrowLeft");
          const dy = Number(event.key === "ArrowDown") - Number(event.key === "ArrowUp");
          move({ ...view, x: view.x + (dx * 48) / style.width, y: view.y + (dy * 48) / style.height });
        } else return;
        event.preventDefault();
      }}
    >
      <div role="status" aria-live="polite" className="sr-only">
        {announcement}
      </div>
      <p id={hintId} className="sr-only">
        Use mais e menos para alterar o zoom, zero para voltar a 100%, setas para mover quando o zoom for maior que 100% e Escape para sair do foco ou tela cheia.
      </p>
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-x-2 border-b px-2 py-1 text-xs">
        <label className="flex min-h-9 cursor-pointer items-center gap-2 font-semibold">
          <input
            type="checkbox"
            className="app-focus size-4 accent-[var(--navy-800)]"
            checked={automatic}
            onChange={({ target }) => {
              if (!target.checked) move(view);
              try {
                localStorage.setItem(preference, String(target.checked));
                window.dispatchEvent(new Event(preference));
              } catch {
                setLocalChoice(target.checked);
              }
            }}
          />
          Zoom automático
        </label>
        <div className="ml-auto flex items-center">
          <button
            type="button"
            className={action}
            disabled={view.zoom <= 50}
            aria-label="Diminuir zoom"
            onClick={() => changeZoom(-25)}
          >
            <Minus size={16} aria-hidden="true" />
          </button>
          <button
            type="button"
            className={cn(action, "w-14 font-mono font-semibold")}
            title="Voltar a 100%"
            aria-label={`Zoom ${view.zoom}%, voltar a 100%`}
            onClick={reset}
          >
            {view.zoom}%
          </button>
          <button
            type="button"
            className={action}
            disabled={view.zoom >= 400}
            aria-label="Aumentar zoom"
            onClick={() => changeZoom(25)}
          >
            <Plus size={16} aria-hidden="true" />
          </button>
          <button
            ref={toggle}
            type="button"
            className={cn(action, "ml-1 border-l")}
            title={label}
            aria-label={label}
            aria-pressed={!!full}
            onClick={fullscreen}
          >
            {full ? <Minimize2 size={17} aria-hidden="true" /> : <Maximize2 size={17} aria-hidden="true" />}
          </button>
        </div>
      </div>

      <div
        ref={canvas}
        tabIndex={0}
        role="region"
        aria-label={alt}
        aria-describedby={hintId}
        className={cn(
          "relative isolate min-h-0 flex-1 touch-pan-y overflow-clip bg-[var(--surface-subtle)] focus-visible:outline-[3px] focus-visible:-outline-offset-2 focus-visible:outline-[var(--focus-ring)]",
          view.zoom > 100 && "touch-none cursor-grab active:cursor-grabbing",
        )}
        style={{
          backgroundImage: "radial-gradient(var(--line) 0.8px, transparent 0.8px)",
          backgroundSize: "16px 16px",
        }}
        onPointerDown={(e) => {
          drag.current = null;
          if (e.button === 0 && view.zoom > 100)
            drag.current = { x: e.clientX, y: e.clientY, view, moved: false };
        }}
        onPointerMove={(e) => {
          const d = drag.current;
          if (!d || !e.buttons) return;
          const dx = e.clientX - d.x,
            dy = e.clientY - d.y;
          if (!d.moved && Math.hypot(dx, dy) < 5) return;
          d.moved = true;
          e.currentTarget.setPointerCapture(e.pointerId);
          setMoving(true);
          move({ zoom: d.view.zoom, x: d.view.x - dx / style.width, y: d.view.y - dy / style.height });
        }}
        onPointerUp={() => {
          setMoving(false);
          drag.current = null;
        }}
        onPointerCancel={() => {
          setMoving(false);
          drag.current = null;
        }}
      >
        {!!size.w && (
          <div
            data-document-paper="true"
            style={style}
            className={cn(
              "document-paper absolute select-none shadow-md",
              !moving &&
                "motion-safe:transition-[width,height,left,top] motion-safe:duration-300 motion-safe:ease-out",
            )}
          >
            <Image
              fill
              unoptimized
              loading="eager"
              draggable={false}
              src={source}
              alt={alt}
              className="pointer-events-none object-contain"
            />
            {regions.map((z) => (
              <button
                type="button"
                key={z.zone_id}
                data-zone={z.zone_id}
                title={z.label}
                aria-label={z.label}
                aria-pressed={active === z.zone_id}
                onClick={() => select(z)}
                className={cn(
                  "absolute cursor-pointer rounded-[2px] hover:bg-[var(--amber-500)]/15 hover:ring-1 hover:ring-[var(--navy-950)] focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--navy-950)] focus-visible:ring-2 focus-visible:ring-white",
                  active === z.zone_id && "bg-[var(--amber-500)]/20 ring-2 ring-[var(--amber-500)]",
                )}
                style={{
                  left: `${z.bbox.x * 100}%`,
                  top: `${z.bbox.y * 100}%`,
                  width: `${z.bbox.w * 100}%`,
                  height: `${z.bbox.h * 100}%`,
                  zIndex: z.z_index,
                }}
              />
            ))}
            {children}
          </div>
        )}
      </div>
    </div>
  );
}
