"use client";

import { useLayoutEffect, useSyncExternalStore } from "react";
import { Moon, Sun } from "lucide-react";

import {
  LANDING_THEME_ATTRIBUTE,
  LANDING_THEME_KEY,
  landingThemeScript,
  resolveLandingTheme,
  type LandingTheme,
} from "./landingTheme";
import {
  syncColorSchemeMeta,
  SYSTEM_THEME_ATTRIBUTE,
  SYSTEM_THEME_KEY,
} from "@/lib/theme";
import s from "./landing.module.css";

/**
 * Script inline pré-pintura (guia oficial do Next para evitar flash).
 * No cliente vira text/plain para não reexecutar em navegação SPA nem
 * gerar aviso do React; o atributo em <html> persiste entre navegações.
 */
export function LandingThemeScript() {
  return (
    <script
      type={typeof window === "undefined" ? "text/javascript" : "text/plain"}
      suppressHydrationWarning
      dangerouslySetInnerHTML={{ __html: landingThemeScript }}
    />
  );
}

function currentTheme(): LandingTheme {
  const applied =
    document.documentElement.getAttribute(SYSTEM_THEME_ATTRIBUTE) ??
    document.documentElement.getAttribute(LANDING_THEME_ATTRIBUTE);
  if (applied === "dark" || applied === "light") return applied;
  let stored: string | null = null;
  try {
    stored =
      localStorage.getItem(SYSTEM_THEME_KEY) ??
      localStorage.getItem(LANDING_THEME_KEY);
  } catch {
    stored = null;
  }
  return resolveLandingTheme(
    stored,
    window.matchMedia("(prefers-color-scheme: dark)").matches,
  );
}

function subscribe(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: [LANDING_THEME_ATTRIBUTE, SYSTEM_THEME_ATTRIBUTE],
  });
  window.addEventListener("storage", onChange);
  return () => {
    observer.disconnect();
    window.removeEventListener("storage", onChange);
  };
}

export function ThemeToggle() {
  // Snapshot do servidor é null (tema é estado do cliente); após hidratar,
  // o botão reflete o atributo que o script anti-flash já aplicou.
  const theme = useSyncExternalStore<LandingTheme | null>(
    subscribe,
    () => currentTheme(),
    () => null,
  );

  useLayoutEffect(() => {
    // Reaplica os atributos caso o remount de dev do React limpe <html>.
    const mode = currentTheme();
    if (!document.documentElement.hasAttribute(LANDING_THEME_ATTRIBUTE)) {
      document.documentElement.setAttribute(LANDING_THEME_ATTRIBUTE, mode);
    }
    if (!document.documentElement.hasAttribute(SYSTEM_THEME_ATTRIBUTE)) {
      document.documentElement.setAttribute(SYSTEM_THEME_ATTRIBUTE, mode);
    }
  }, []);

  const toggle = () => {
    const next: LandingTheme = currentTheme() === "dark" ? "light" : "dark";
    document.documentElement.setAttribute(LANDING_THEME_ATTRIBUTE, next);
    document.documentElement.setAttribute(SYSTEM_THEME_ATTRIBUTE, next);
    syncColorSchemeMeta(next);
    try {
      localStorage.setItem(LANDING_THEME_KEY, next);
      localStorage.setItem(SYSTEM_THEME_KEY, next);
    } catch {
      // Sem persistência disponível, a escolha vale para esta visita.
    }
  };

  const dark = theme === "dark";
  return (
    <button
      type="button"
      className={s.themeToggle}
      onClick={toggle}
      aria-pressed={theme === null ? undefined : dark}
      aria-label={dark ? "Ativar modo claro" : "Ativar modo escuro"}
      title={dark ? "Modo claro" : "Modo escuro"}
    >
      {dark ? <Sun aria-hidden /> : <Moon aria-hidden />}
    </button>
  );
}
