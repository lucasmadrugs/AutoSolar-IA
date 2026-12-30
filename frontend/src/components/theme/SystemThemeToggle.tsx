"use client";

import React, { useEffect, useId, useSyncExternalStore } from "react";
import { Monitor, Moon, Sun } from "lucide-react";

import {
  applyResolvedThemeAttributes,
  applyThemePreference,
  getSystemPrefersDark,
  LEGACY_LANDING_THEME_ATTRIBUTE,
  LEGACY_LANDING_THEME_KEY,
  readResolvedTheme,
  readStoredThemePreference,
  SYSTEM_THEME_ATTRIBUTE,
  SYSTEM_THEME_KEY,
  systemThemeScript,
  type ThemeMode,
  type ThemePreference,
} from "@/lib/theme";
import { cn } from "@/lib/utils";

/**
 * Script inline pré-pintura no <head> do RootLayout.
 * No cliente usa type="text/plain" para não reexecutar em navegação SPA nem gerar aviso React.
 */
export function SystemThemeScript() {
  return (
    <script
      type={typeof window === "undefined" ? "text/javascript" : "text/plain"}
      suppressHydrationWarning
      dangerouslySetInnerHTML={{ __html: systemThemeScript }}
    />
  );
}

function subscribeTheme(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: [SYSTEM_THEME_ATTRIBUTE, LEGACY_LANDING_THEME_ATTRIBUTE],
  });
  const onStorage = (event: StorageEvent) => {
    if (
      event.key === null ||
      event.key === SYSTEM_THEME_KEY ||
      event.key === LEGACY_LANDING_THEME_KEY
    ) {
      const pref = readStoredThemePreference();
      const mode: ThemeMode =
        pref === "system" ? (getSystemPrefersDark() ? "dark" : "light") : pref;
      applyResolvedThemeAttributes(mode, pref);
      onChange();
    }
  };
  const mq = window.matchMedia("(prefers-color-scheme: dark)");
  const onSystemChange = () => onChange();
  window.addEventListener("storage", onStorage);
  mq.addEventListener("change", onSystemChange);
  return () => {
    observer.disconnect();
    window.removeEventListener("storage", onStorage);
    mq.removeEventListener("change", onSystemChange);
  };
}

/**
 * Sincroniza mudanças de prefers-color-scheme do sistema operacional apenas quando
 * não há escolha explícita salva (nunca apaga preferência manual do usuário) e
 * reflete alterações feitas em outras abas via evento storage.
 */
export function SystemThemeSync() {
  useEffect(() => {
    const syncFromStoredOrSystem = () => {
      const pref = readStoredThemePreference();
      const resolved: ThemeMode =
        pref === "system" ? (getSystemPrefersDark() ? "dark" : "light") : pref;
      applyResolvedThemeAttributes(resolved, pref);
    };

    syncFromStoredOrSystem();

    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onMediaChange = () => {
      if (readStoredThemePreference() === "system") {
        applyResolvedThemeAttributes(mq.matches ? "dark" : "light", "system");
      }
    };
    const onStorage = (event: StorageEvent) => {
      if (
        event.key === null ||
        event.key === SYSTEM_THEME_KEY ||
        event.key === LEGACY_LANDING_THEME_KEY
      ) {
        syncFromStoredOrSystem();
      }
    };

    mq.addEventListener("change", onMediaChange);
    window.addEventListener("storage", onStorage);
    return () => {
      mq.removeEventListener("change", onMediaChange);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  return null;
}

export interface SystemThemeToggleProps {
  variant?: "surface" | "dark-chrome";
  className?: string;
}

export function SystemThemeToggle({
  variant = "surface",
  className,
}: SystemThemeToggleProps) {
  const mode = useSyncExternalStore<ThemeMode | null>(
    subscribeTheme,
    () => readResolvedTheme(),
    () => null,
  );

  const isDark = mode === "dark";
  const label = isDark ? "Ativar modo claro" : "Ativar modo escuro";

  const handleToggle = () => {
    const current = readResolvedTheme();
    const target: ThemeMode = current === "dark" ? "light" : "dark";
    const systemMode: ThemeMode = getSystemPrefersDark() ? "dark" : "light";
    // Segue Modern Web Guidance: se o alvo coincide com o sistema no momento do clique,
    // remove o override para voltar a seguir o SO; se diverge, fixa explicitamente.
    applyThemePreference(target === systemMode ? "system" : target);
  };

  return (
    <button
      type="button"
      onClick={handleToggle}
      aria-pressed={mode === null ? undefined : isDark}
      aria-label={label}
      title={isDark ? "Modo claro" : "Modo escuro"}
      data-testid="system-theme-toggle"
      className={cn(
        "inline-flex shrink-0 cursor-pointer items-center justify-center rounded-[var(--radius-control)] border transition-colors duration-[var(--duration-quick)] motion-reduce:transition-none",
        variant === "dark-chrome"
          ? "app-focus-dark h-11 w-11 border-[var(--on-dark)]/15 bg-[var(--on-dark)]/5 text-[var(--on-dark)]/90 hover:border-[var(--amber-400)]/60 hover:bg-[var(--on-dark)]/12 hover:text-[var(--on-dark)]"
          : "app-focus h-9 w-9 border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)] hover:border-[var(--line)] hover:bg-[var(--surface-hover)] hover:text-[var(--ink)]",
        className,
      )}
    >
      {isDark ? (
        <Sun className="h-4 w-4" aria-hidden="true" />
      ) : (
        <Moon className="h-4 w-4" aria-hidden="true" />
      )}
    </button>
  );
}

const PREF_OPTIONS: Array<{
  value: ThemePreference;
  label: string;
  description: string;
  Icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
}> = [
  {
    value: "system",
    label: "Sistema",
    description: "Acompanha o tema do seu dispositivo.",
    Icon: Monitor,
  },
  {
    value: "light",
    label: "Claro",
    description: "Papel quente clássico.",
    Icon: Sun,
  },
  {
    value: "dark",
    label: "Escuro",
    description: "Interface escura com pranchas claras.",
    Icon: Moon,
  },
];

export function ThemePreferenceControl({ className }: { className?: string }) {
  const groupLabelId = useId();
  const radioRefs = React.useRef<Array<HTMLButtonElement | null>>([]);
  const snapshot = useSyncExternalStore<string | null>(
    subscribeTheme,
    () => `${readStoredThemePreference()}:${getSystemPrefersDark() ? "dark" : "light"}`,
    () => null,
  );

  const [preference, systemMode] = (snapshot?.split(":") ?? [null, "light"]) as [
    ThemePreference | null,
    ThemeMode,
  ];

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    const isNext = event.key === "ArrowRight" || event.key === "ArrowDown";
    const isPrev = event.key === "ArrowLeft" || event.key === "ArrowUp";
    if (!isNext && !isPrev) return;
    event.preventDefault();
    const currentIndex = Math.max(
      0,
      PREF_OPTIONS.findIndex((opt) => opt.value === preference),
    );
    const nextIndex = (currentIndex + (isNext ? 1 : -1) + PREF_OPTIONS.length) % PREF_OPTIONS.length;
    applyThemePreference(PREF_OPTIONS[nextIndex].value);
    radioRefs.current[nextIndex]?.focus();
  };

  return (
    <div className={cn("space-y-2.5", className)}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p id={groupLabelId} className="text-sm font-semibold text-[var(--ink)]">
          Tema da interface
        </p>
        {snapshot && (
          <span className="text-xs text-[var(--ink-muted)]">
            {preference === "system"
              ? `Seguindo dispositivo (${systemMode === "dark" ? "escuro" : "claro"})`
              : `Fixado em ${preference === "dark" ? "escuro" : "claro"}`}
          </span>
        )}
      </div>

      <div
        role="radiogroup"
        aria-labelledby={groupLabelId}
        onKeyDown={handleKeyDown}
        className="grid grid-cols-1 gap-2 sm:grid-cols-3"
      >
        {PREF_OPTIONS.map(({ value, label, description, Icon }, idx) => {
          const checked = preference === value;
          return (
            <button
              key={value}
              ref={(el) => {
                radioRefs.current[idx] = el;
              }}
              type="button"
              role="radio"
              aria-checked={preference === null ? false : checked}
              tabIndex={checked || (preference === null && idx === 0) ? 0 : -1}
              onClick={() => applyThemePreference(value)}
              className={cn(
                "app-focus flex min-h-11 cursor-pointer items-start gap-2.5 rounded-[var(--radius-control)] border px-3.5 py-3 text-left transition-colors duration-[var(--duration-quick)] motion-reduce:transition-none",
                checked
                  ? "border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                  : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink)] hover:bg-[var(--surface-hover)]",
              )}
            >
              <Icon
                className={cn(
                  "mt-0.5 h-4 w-4 shrink-0",
                  checked ? "text-[var(--amber-400)]" : "text-[var(--ink-muted)]",
                )}
                aria-hidden={true}
              />
              <span className="min-w-0">
                <span className="block text-sm font-semibold leading-tight">{label}</span>
                <span
                  className={cn(
                    "mt-0.5 block text-xs leading-snug",
                    checked ? "text-[var(--active-fg)]/85" : "text-[var(--ink-muted)]",
                  )}
                >
                  {description}
                </span>
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
