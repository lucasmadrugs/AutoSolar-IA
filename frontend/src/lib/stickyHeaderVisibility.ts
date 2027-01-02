"use client";

import { type FocusEvent, type RefObject, useEffect, useLayoutEffect, useRef, useState } from "react";

export const TOP_ALWAYS_VISIBLE_PX = 32;
export const HIDE_DELTA_PX = 16;
export const SHOW_DELTA_PX = 10;

export interface StickyHeaderState {
  hidden: boolean;
  anchorY: number;
  lastY: number;
}

export interface StickyHeaderInput {
  scrollY: number;
  hasFocusInside: boolean;
  enabled: boolean;
}

export function createInitialStickyHeaderState(scrollY = 0): StickyHeaderState {
  const y = Math.max(0, scrollY);
  return { hidden: false, anchorY: y, lastY: y };
}

export function computeStickyHeaderVisibility(
  prev: StickyHeaderState,
  input: StickyHeaderInput,
): StickyHeaderState {
  const y = Math.max(0, input.scrollY);
  if (!input.enabled || input.hasFocusInside || y <= TOP_ALWAYS_VISIBLE_PX) {
    return { hidden: false, anchorY: y, lastY: y };
  }

  if (y > prev.lastY) {
    const anchorY = prev.anchorY > prev.lastY ? prev.lastY : prev.anchorY;
    if (!prev.hidden && y - anchorY >= HIDE_DELTA_PX) {
      return { hidden: true, anchorY: y, lastY: y };
    }
    return { hidden: prev.hidden, anchorY, lastY: y };
  }

  if (y < prev.lastY) {
    const anchorY = prev.anchorY < prev.lastY ? prev.lastY : prev.anchorY;
    if (prev.hidden && anchorY - y >= SHOW_DELTA_PX) {
      return { hidden: false, anchorY: y, lastY: y };
    }
    return { hidden: prev.hidden, anchorY, lastY: y };
  }

  return prev;
}

interface UseAutoHideStickyHeaderOptions {
  enabled: boolean;
  resetKey: string;
  containerRef: RefObject<HTMLElement | null>;
}

export function useAutoHideStickyHeader({
  enabled,
  resetKey,
  containerRef,
}: UseAutoHideStickyHeaderOptions) {
  const [visibility, setVisibility] = useState({
    expanded: false,
    hidden: false,
    resetKey,
  });
  const focusInsideRef = useRef(false);
  const stateRef = useRef<StickyHeaderState>(createInitialStickyHeaderState(0));

  useLayoutEffect(() => {
    // Ao recolher os detalhes, o navegador pode compensar a altura em scrollY.
    // Use a posição após o layout para não interpretar a compensação como uma subida.
    const y = Math.max(0, window.scrollY);
    stateRef.current = { hidden: visibility.hidden, anchorY: y, lastY: y };
  }, [visibility.expanded, visibility.hidden]);

  useEffect(() => {
    const currentY = Math.max(0, window.scrollY || 0);
    stateRef.current = createInitialStickyHeaderState(currentY);
    if (!enabled) return;

    let rafId: number | null = null;

    const update = () => {
      rafId = null;
      const el = containerRef.current;
      // Antes de chegar ao topo a barra faz parte do conteúdo, inclusive no celular.
      if (el && !stateRef.current.hidden && el.getBoundingClientRect().top > 0) {
        stateRef.current = createInitialStickyHeaderState(window.scrollY);
        return;
      }
      const hasFocusInside =
        focusInsideRef.current || Boolean(el && el.contains(document.activeElement));
      const next = computeStickyHeaderVisibility(stateRef.current, {
        scrollY: window.scrollY || 0,
        hasFocusInside,
        enabled,
      });
      if (next.hidden !== stateRef.current.hidden) {
        setVisibility({ hidden: next.hidden, expanded: false, resetKey });
      }
      stateRef.current = next;
    };

    const onScroll = () => {
      if (rafId !== null) return;
      rafId = window.requestAnimationFrame(update);
    };

    function restore() {
      stateRef.current = createInitialStickyHeaderState(window.scrollY);
      setVisibility({ hidden: false, expanded: false, resetKey });
    }

    window.addEventListener("pageshow", restore);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("pageshow", restore);
      window.removeEventListener("scroll", onScroll);
      if (rafId !== null) window.cancelAnimationFrame(rafId);
    };
  }, [enabled, resetKey, containerRef]);

  function onFocus() {
    focusInsideRef.current = true;
    const currentY = typeof window !== "undefined" ? Math.max(0, window.scrollY || 0) : 0;
    stateRef.current = { hidden: false, anchorY: currentY, lastY: currentY };
    setVisibility((state) => ({ ...state, hidden: false }));
  }

  function onBlur(event: FocusEvent<HTMLElement>) {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      focusInsideRef.current = false;
    }
  }

  // Não restaure a expansão de uma etapa anterior ao voltar pelo histórico.
  if (visibility.resetKey !== resetKey) {
    setVisibility({ resetKey, hidden: false, expanded: false });
  }

  return {
    hidden: enabled && visibility.hidden,
    expanded: !enabled || visibility.expanded,
    toggle: () => setVisibility((state) => ({ ...state, expanded: !state.expanded })),
    onFocus,
    onBlur,
  };
}
