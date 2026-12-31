export type ThemeMode = "light" | "dark";
export type ThemePreference = "system" | "light" | "dark";

export const SYSTEM_THEME_KEY = "autosolar-theme";
export const SYSTEM_THEME_ATTRIBUTE = "data-theme";
export const LEGACY_LANDING_THEME_KEY = "autosolar-landing-theme";
export const LEGACY_LANDING_THEME_ATTRIBUTE = "data-landing-theme";

function normalizeStoredTheme(value: string | null | undefined): ThemeMode | null {
  return value === "dark" || value === "light" ? value : null;
}

function normalizeStoredPreference(
  value: string | null | undefined,
): ThemePreference | null {
  return value === "system" || value === "dark" || value === "light" ? value : null;
}

export function resolveThemePreference(
  storedSystem: string | null | undefined,
  storedLanding: string | null | undefined,
): ThemePreference {
  // Decisão do Lucas (2026-12-31): sem escolha salva, o padrão é claro.
  // "system" só vale quando a pessoa escolheu Sistema explicitamente no perfil.
  return (
    normalizeStoredPreference(storedSystem) ??
    normalizeStoredPreference(storedLanding) ??
    "light"
  );
}

export function resolveSystemTheme(
  storedSystem: string | null | undefined,
  storedLanding: string | null | undefined,
  prefersDark: boolean,
): ThemeMode {
  const pref = resolveThemePreference(storedSystem, storedLanding);
  if (pref === "dark" || pref === "light") return pref;
  return prefersDark ? "dark" : "light";
}

export function getSystemPrefersDark(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return false;
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

export function readStoredThemePreference(): ThemePreference {
  if (typeof window === "undefined") return "light";
  try {
    return resolveThemePreference(
      window.localStorage.getItem(SYSTEM_THEME_KEY),
      window.localStorage.getItem(LEGACY_LANDING_THEME_KEY),
    );
  } catch {
    return "light";
  }
}

export function readResolvedTheme(): ThemeMode {
  if (typeof document === "undefined") return "light";
  const applied =
    normalizeStoredTheme(document.documentElement.getAttribute(SYSTEM_THEME_ATTRIBUTE)) ??
    normalizeStoredTheme(document.documentElement.getAttribute(LEGACY_LANDING_THEME_ATTRIBUTE));
  if (applied) return applied;
  const pref = readStoredThemePreference();
  if (pref === "dark" || pref === "light") return pref;
  return getSystemPrefersDark() ? "dark" : "light";
}

export function syncColorSchemeMeta(preference: ThemePreference): void {
  if (typeof document === "undefined") return;
  let meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
  if (!meta) {
    meta = document.createElement("meta");
    meta.name = "color-scheme";
    document.head.appendChild(meta);
  }
  meta.content = preference === "system" ? "light dark" : preference;
}

export function applyResolvedThemeAttributes(mode: ThemeMode, preference: ThemePreference): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.setAttribute(SYSTEM_THEME_ATTRIBUTE, mode);
  root.setAttribute(LEGACY_LANDING_THEME_ATTRIBUTE, mode);
  syncColorSchemeMeta(preference);
}

export function applyThemePreference(preference: ThemePreference): ThemeMode {
  const resolved: ThemeMode =
    preference === "system" ? (getSystemPrefersDark() ? "dark" : "light") : preference;

  if (typeof window !== "undefined") {
    try {
      // Grava inclusive "system": ausência de chave significa padrão claro,
      // então seguir o dispositivo precisa ser uma escolha explícita salva.
      window.localStorage.setItem(SYSTEM_THEME_KEY, preference);
      window.localStorage.setItem(LEGACY_LANDING_THEME_KEY, preference);
    } catch {
      // Sem persistência disponível, a escolha vale para esta sessão.
    }
  }

  applyResolvedThemeAttributes(resolved, preference);
  return resolved;
}

/**
 * Script inline síncrono pré-pintura para evitar flash (FOUC) em todo o app.
 * Ordem de leitura: autosolar-theme -> autosolar-landing-theme -> claro (padrão).
 * prefers-color-scheme só entra se a preferência salva for "system".
 * Aplica data-theme, data-landing-theme e mantém <meta name="color-scheme"> em sincronia.
 */
export const systemThemeScript = `(function(){try{var s=localStorage.getItem("${SYSTEM_THEME_KEY}");var l=localStorage.getItem("${LEGACY_LANDING_THEME_KEY}");var p=(s==="system"||s==="dark"||s==="light")?s:((l==="system"||l==="dark"||l==="light")?l:null);var m=p==="system"?(window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"):(p||"light");var r=document.documentElement;r.setAttribute("${SYSTEM_THEME_ATTRIBUTE}",m);r.setAttribute("${LEGACY_LANDING_THEME_ATTRIBUTE}",m);var c=document.querySelector('meta[name="color-scheme"]');if(c){c.setAttribute("content",p==="system"?"light dark":m)}}catch(e){}})()`;
