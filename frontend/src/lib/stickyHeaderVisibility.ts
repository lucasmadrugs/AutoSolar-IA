"use client";

import { type FocusEvent, type RefObject, useEffect, useRef, useState } from "react";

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
  const [visibility, setVisibility] = useState<{ hidden: boolean; resetKey: string }>({
    hidden: false,
    resetKey,
  });
  const focusInsideRef = useRef(false);
  const stateRef = useRef<StickyHeaderState>(createInitialStickyHeaderState(0));

  useEffect(() => {
    const currentY = Math.max(0, window.scrollY || 0);
    stateRef.current = createInitialStickyHeaderState(currentY);
    if (!enabled) return;

    let rafId: number | null = null;

    const update = () => {
      rafId = null;
      const el = containerRef.current;
      const hasFocusInside =
        focusInsideRef.current || Boolean(el && el.contains(document.activeElement));
      const next = computeStickyHeaderVisibility(stateRef.current, {
        scrollY: window.scrollY || 0,
        hasFocusInside,
        enabled,
      });
      if (next.hidden !== stateRef.current.hidden) {
        setVisibility({ hidden: next.hidden, resetKey });
      }
      stateRef.current = next;
    };

    const onScroll = () => {
      if (rafId !== null) return;
      rafId = window.requestAnimationFrame(update);
    };

    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (rafId !== null) window.cancelAnimationFrame(rafId);
    };
  }, [enabled, resetKey, containerRef]);

  function onFocus() {
    focusInsideRef.current = true;
    const currentY = typeof window !== "undefined" ? Math.max(0, window.scrollY || 0) : 0;
    stateRef.current = { hidden: false, anchorY: currentY, lastY: currentY };
    setVisibility({ hidden: false, resetKey });
  }

  function onBlur(event: FocusEvent<HTMLElement>) {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      focusInsideRef.current = false;
    }
  }

  const hidden = enabled && visibility.resetKey === resetKey ? visibility.hidden : false;
  return { hidden, onFocus, onBlur };
}
