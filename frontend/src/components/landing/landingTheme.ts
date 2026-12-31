export type LandingTheme = "light" | "dark";

export const LANDING_THEME_KEY = "autosolar-landing-theme";
export const LANDING_THEME_ATTRIBUTE = "data-landing-theme";
const SHARED_SYSTEM_THEME_KEY = "autosolar-theme";
const SHARED_SYSTEM_THEME_ATTRIBUTE = "data-theme";

export function resolveLandingTheme(
  stored: string | null,
  prefersDark: boolean,
): LandingTheme {
  if (stored === "dark" || stored === "light") return stored;
  // Sem escolha salva: claro sempre (decisão do Lucas, 2026-12-31).
  // O dispositivo só manda se a pessoa escolheu "system" explicitamente.
  if (stored === "system") return prefersDark ? "dark" : "light";
  return "light";
}

/**
 * Roda sincronamente durante o parsing do HTML, antes da primeira pintura,
 * para aplicar o tema salvo (ou o claro padrão) sem flash. Mantém sincronia
 * com `autosolar-theme` / `data-theme` para compartilhar a preferência entre
 * landing, 404 e plataforma autenticada sem alterar o escopo visual `.landing`.
 */
export const landingThemeScript = `(function(){try{var s=localStorage.getItem("${SHARED_SYSTEM_THEME_KEY}");var l=localStorage.getItem("${LANDING_THEME_KEY}");var stored=(s==="system"||s==="dark"||s==="light")?s:((l==="system"||l==="dark"||l==="light")?l:null);var t=stored==="system"?(window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"):(stored||"light");document.documentElement.setAttribute("${LANDING_THEME_ATTRIBUTE}",t);document.documentElement.setAttribute("${SHARED_SYSTEM_THEME_ATTRIBUTE}",t);var c=document.querySelector('meta[name="color-scheme"]');if(c){c.setAttribute("content",stored==="system"?"light dark":t)}}catch(e){}})()`;
