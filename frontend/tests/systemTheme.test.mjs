import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");

const tokensCss = read("../src/app/tokens.css");
const globalsCss = read("../src/app/globals.css");
const layoutTsx = read("../src/app/layout.tsx");
const themeLib = read("../src/lib/theme.ts");
const themeToggle = read("../src/components/theme/SystemThemeToggle.tsx");
const landingTheme = read("../src/components/landing/landingTheme.ts");
const landingToggle = read("../src/components/landing/ThemeToggle.tsx");
const platformHeader = read("../src/components/layout/PlatformHeader.tsx");
const appSidebar = read("../src/components/layout/AppSidebar.tsx");
const adminShell = read("../src/components/admin/AdminShell.tsx");
const profilePage = read("../src/app/perfil/page.tsx");

function extractBlock(css, marker) {
  const start = css.indexOf(marker);
  assert.ok(start >= 0, `Bloco não encontrado: ${marker}`);
  const openBrace = css.indexOf("{", start);
  let depth = 0;
  for (let i = openBrace; i < css.length; i++) {
    if (css[i] === "{") depth++;
    if (css[i] === "}") {
      depth--;
      if (depth === 0) return css.slice(openBrace + 1, i);
    }
  }
  throw new Error(`Bloco não fechado: ${marker}`);
}

function parseVars(block, base = {}) {
  const vars = { ...base };
  for (const match of block.matchAll(/(--[a-z0-9-]+)\s*:\s*([^;]+);/gi)) {
    vars[match[1]] = match[2].trim();
  }
  return vars;
}

function resolveHex(vars, name, depth = 0) {
  assert.ok(depth < 8, `Ciclo ao resolver variável ${name}`);
  const raw = vars[name];
  assert.ok(raw, `Token ausente: ${name}`);
  const ref = raw.match(/^var\((--[a-z0-9-]+)\)$/i);
  if (ref) return resolveHex(vars, ref[1], depth + 1);
  assert.match(raw, /^#[0-9a-f]{6}$/i, `Token ${name} não é hex #rrggbb: ${raw}`);
  return raw;
}

function luminance(hex) {
  const channels = hex
    .replace("#", "")
    .match(/../g)
    .map((value) => parseInt(value, 16) / 255)
    .map((value) => (value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4));
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

function contrast(fg, bg) {
  const [light, dark] = [luminance(fg), luminance(bg)].sort((a, b) => b - a);
  return (light + 0.05) / (dark + 0.05);
}

test("preferência de tema é compartilhada com a landing com retrocompatibilidade", () => {
  assert.match(themeLib, /SYSTEM_THEME_KEY = "autosolar-theme"/);
  assert.match(themeLib, /SYSTEM_THEME_ATTRIBUTE = "data-theme"/);
  assert.match(themeLib, /LEGACY_LANDING_THEME_KEY = "autosolar-landing-theme"/);
  assert.match(themeLib, /LEGACY_LANDING_THEME_ATTRIBUTE = "data-landing-theme"/);
  assert.match(themeLib, /function resolveThemePreference/);
  assert.match(themeLib, /function resolveSystemTheme/);
  assert.match(themeLib, /prefers-color-scheme: dark/);
  assert.match(landingTheme, /SYSTEM_THEME_KEY/);
  assert.match(landingTheme, /SYSTEM_THEME_ATTRIBUTE/);
  assert.match(landingToggle, /syncThemePreference|SYSTEM_THEME_KEY/);
});

test("resolução de preferência: escolha salva vence OS; sistema acompanha prefers-color-scheme", async () => {
  const { resolveThemePreference, resolveSystemTheme } = await import("../src/lib/theme.ts");

  assert.equal(resolveThemePreference("dark", null), "dark");
  assert.equal(resolveThemePreference("light", "dark"), "light");
  assert.equal(resolveThemePreference(null, "dark"), "dark");
  assert.equal(resolveThemePreference(null, "light"), "light");
  assert.equal(resolveThemePreference("invalid", "invalid"), "system");

  assert.equal(resolveSystemTheme("dark", null, false), "dark");
  assert.equal(resolveSystemTheme("light", "dark", true), "light");
  assert.equal(resolveSystemTheme(null, "dark", false), "dark");
  assert.equal(resolveSystemTheme(null, null, true), "dark");
  assert.equal(resolveSystemTheme(null, null, false), "light");
});

test("layout raiz previne flash antes da hidratação e declara colorScheme light dark", () => {
  assert.match(layoutTsx, /colorScheme:\s*"light dark"/);
  assert.match(layoutTsx, /suppressHydrationWarning/);
  assert.ok(
    layoutTsx.indexOf("<SystemThemeScript />") < layoutTsx.indexOf("{children}"),
    "SystemThemeScript precisa executar antes da árvore principal",
  );
  assert.match(layoutTsx, /<SystemThemeSync \/>/);
});

test("controles de tema acessíveis existem na plataforma, admin e perfil", () => {
  assert.match(themeToggle, /aria-pressed/);
  assert.match(themeToggle, /role="radiogroup"/);
  assert.match(themeToggle, /Ativar modo escuro/);
  assert.match(themeToggle, /Ativar modo claro/);
  assert.match(themeToggle, /data-testid="system-theme-toggle"/);
  assert.match(platformHeader, /<SystemThemeToggle/);
  assert.match(appSidebar, /<SystemThemeToggle/);
  assert.match(adminShell, /<SystemThemeToggle/);
  assert.match(profilePage, /<ThemePreferenceControl/);
});

test("documento, prancha, PDF e carimbo permanecem isolados em papel claro no modo escuro", () => {
  const paperBlock = extractBlock(globalsCss, ".document-paper");
  assert.match(paperBlock, /color-scheme:\s*only light;/);
  assert.match(paperBlock, /background-color:\s*#ffffff;/i);
  assert.match(paperBlock, /color:\s*#11182b;/i);

  const previewFiles = [
    "../src/components/cad/DiagramViewport.tsx",
    "../src/components/library/DiagramTemplatePreviewModal.tsx",
    "../src/components/sizing/DatasheetPreviewModal.tsx",
    "../src/components/library/NormaPreviewModal.tsx",
    "../src/components/proposal/ProposalBrandingPanel.tsx",
    "../src/components/profile/ImageUploadZone.tsx",
    "../src/app/perfil/page.tsx",
  ];
  for (const file of previewFiles) {
    const source = read(file);
    assert.match(source, /document-paper/, `${file} precisa usar .document-paper`);
    assert.match(source, /data-document-paper=/, `${file} precisa expor data-document-paper`);
  }
});

test("tokens.css cobre light, dark explícito e prefers-color-scheme sem override sobre light", () => {
  assert.match(tokensCss, /color-scheme:\s*light dark;/);
  assert.match(tokensCss, /html\[data-theme="light"\]\s*\{[^}]*color-scheme:\s*light;/);
  assert.match(tokensCss, /html\[data-theme="dark"\]\s*\{[^}]*color-scheme:\s*dark;/);
  assert.match(
    tokensCss,
    /@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*html:not\(\[data-theme="light"\]\)/,
  );
  assert.match(globalsCss, /@media\s*\(prefers-reduced-motion:\s*reduce\)/);
});

test("contraste WCAG AA calculado diretamente de tokens.css nos modos claro e escuro", () => {
  const lightVars = parseVars(extractBlock(tokensCss, ":root"));
  const darkVars = parseVars(extractBlock(tokensCss, 'html[data-theme="dark"]'), lightVars);

  const textPairs = [
    ["--ink", "--surface", "texto principal sobre cartão"],
    ["--ink", "--surface-subtle", "texto principal sobre fundo sutil"],
    ["--ink-secondary", "--surface", "texto secundário sobre cartão"],
    ["--ink-muted", "--surface", "texto auxiliar sobre cartão"],
    ["--ink-muted", "--surface-subtle", "texto auxiliar sobre fundo sutil"],
    ["--ink-subtle", "--surface", "texto discreto sobre cartão"],
    ["--ink-subtle", "--surface-subtle", "texto discreto sobre fundo sutil"],
    ["--on-dark", "--chrome-dark", "texto sobre chrome escuro"],
    ["--on-dark", "--chrome-dark-elevated", "texto sobre chrome escuro elevado"],
    ["--on-amber", "--amber-500", "texto sobre botão âmbar"],
    ["--on-amber", "--amber-400", "texto sobre destaque âmbar 400"],
    ["--active-fg", "--active-bg", "item ativo de navegação/aba"],
    ["--control-checked-fg", "--control-checked-bg", "checkbox/radio marcado"],
    ["--on-solid", "--success", "texto sobre botão sucesso"],
    ["--on-solid", "--danger", "texto sobre botão perigo"],
    ["--link", "--surface", "link sobre cartão"],
    ["--link", "--surface-subtle", "link sobre fundo sutil"],
    ["--amber-700", "--amber-bg", "texto âmbar sobre fundo âmbar"],
    ["--amber-text", "--surface", "texto âmbar sobre cartão"],
    ["--success-text", "--success-bg", "texto sucesso sobre alerta sucesso"],
    ["--warning-text", "--warning-bg", "texto alerta sobre alerta aviso"],
    ["--danger-text", "--danger-bg", "texto erro sobre alerta erro"],
    ["--info-text", "--info-bg", "texto info sobre alerta info"],
  ];

  const uiPairsCommon = [
    ["--amber-400", "--chrome-dark", "ícone/anel âmbar sobre chrome escuro"],
    ["--control-checked-bg", "--surface", "checkbox/radio marcado sobre cartão"],
    ["--success-icon", "--surface", "ícone sucesso sobre cartão"],
    ["--warning-icon", "--surface", "ícone aviso sobre cartão"],
    ["--danger-icon", "--surface", "ícone erro sobre cartão"],
  ];

  const focusPairs = {
    claro: ["--ink", "--surface", "anel de foco sobre cartão"],
    escuro: ["--amber-400", "--surface", "anel de foco sobre cartão"],
  };

  const darkUiExtra = [
    ["--line", "--surface", "borda de input sobre cartão"],
    ["--line", "--surface-subtle", "borda de controle sobre fundo sutil"],
  ];

  for (const [mode, vars] of [
    ["claro", lightVars],
    ["escuro", darkVars],
  ]) {
    for (const [fgName, bgName, label] of textPairs) {
      const fg = resolveHex(vars, fgName);
      const bg = resolveHex(vars, bgName);
      const ratio = contrast(fg, bg);
      assert.ok(
        ratio >= 4.5,
        `[${mode}] ${label} (${fgName} ${fg} sobre ${bgName} ${bg}): ${ratio.toFixed(2)}:1 < 4.5:1`,
      );
    }
    const modeUiPairs = [
      ...uiPairsCommon,
      focusPairs[mode],
      ...(mode === "escuro" ? darkUiExtra : []),
    ];
    for (const [fgName, bgName, label] of modeUiPairs) {
      const fg = resolveHex(vars, fgName);
      const bg = resolveHex(vars, bgName);
      const ratio = contrast(fg, bg);
      assert.ok(
        ratio >= 3.0,
        `[${mode}] UI ${label} (${fgName} ${fg} sobre ${bgName} ${bg}): ${ratio.toFixed(2)}:1 < 3.0:1`,
      );
    }
  }
});
