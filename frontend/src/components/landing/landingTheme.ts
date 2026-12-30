export type LandingTheme = "light" | "dark";

export const LANDING_THEME_KEY = "autosolar-landing-theme";
export const LANDING_THEME_ATTRIBUTE = "data-landing-theme";

export function resolveLandingTheme(
  stored: string | null,
  prefersDark: boolean,
): LandingTheme {
  if (stored === "dark" || stored === "light") return stored;
  return prefersDark ? "dark" : "light";
}

/**
 * Roda sincronamente durante o parsing do HTML, antes da primeira pintura,
 * para aplicar o tema salvo (ou o do sistema) sem flash. Escopo restrito:
 * o atributo só tem efeito CSS dentro do wrapper `.landing` (e da página
 * 404, que reutiliza esse wrapper) — o sistema autenticado não é afetado.
 */
export const landingThemeScript = `(function(){try{var t=localStorage.getItem("${LANDING_THEME_KEY}");if(t!=="dark"&&t!=="light"){t=window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}document.documentElement.setAttribute("${LANDING_THEME_ATTRIBUTE}",t)}catch(e){}})()`;
