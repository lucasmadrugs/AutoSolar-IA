import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import { SystemThemeScript, SystemThemeSync } from "@/components/theme/SystemThemeToggle";
import { hasSessionCookie } from "@/lib/sessionCookies";
import { siteUrl } from "@/lib/siteUrl";
import "./globals.css";

import { AuthProvider } from "@/components/auth/AuthProvider";

const inter = localFont({
  src: "./fonts/inter-latin-wght-normal.woff2",
  weight: "100 900",
  variable: "--font-inter",
  display: "swap",
});

const plusJakarta = localFont({
  src: [
    { path: "./fonts/plus-jakarta-sans-latin-600-normal.woff2", weight: "600" },
    { path: "./fonts/plus-jakarta-sans-latin-700-normal.woff2", weight: "700" },
    { path: "./fonts/plus-jakarta-sans-latin-800-normal.woff2", weight: "800" },
  ],
  variable: "--font-jakarta",
  display: "swap",
});

const jetbrainsMono = localFont({
  src: [
    { path: "./fonts/jetbrains-mono-latin-500-normal.woff2", weight: "500" },
    { path: "./fonts/jetbrains-mono-latin-600-normal.woff2", weight: "600" },
  ],
  variable: "--font-jetbrains",
  display: "swap",
  // Mono só aparece em rótulos técnicos; sem preload ela não disputa
  // banda com Inter/Jakarta na primeira pintura da landing.
  preload: false,
});

export const viewport: Viewport = {
  colorScheme: "light dark",
  // Padrão claro ao entrar: a barra do navegador acompanha o papel quente,
  // sem seguir o prefers-color-scheme do dispositivo.
  themeColor: "#f6f2e9",
};

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl()),
  applicationName: "AutoSolar IA",
  appleWebApp: { capable: true, title: "AutoSolar IA", statusBarStyle: "default" },
  title: "AUTOSOLAR IA — Engenharia Fotovoltaica Inteligente para Integradores",
  description:
    "Da leitura da fatura ao dossiê para a concessionária: dimensionamento elétrico determinístico, proposta com payback, espelho para emissão da ART/TRT, unifilar .DXF e memorial para integradoras solares. O protocolo é feito pelo integrador.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="pt-BR"
      suppressHydrationWarning
      className={`${inter.variable} ${plusJakarta.variable} ${jetbrainsMono.variable} h-full antialiased`}
    >
      <head>
        <SystemThemeScript />
      </head>
      <body className="min-h-full bg-[var(--surface-subtle)] text-[var(--ink)]">
        <SystemThemeSync />
        <AuthProvider hasCookie={await hasSessionCookie()}>{children}</AuthProvider>
      </body>
    </html>
  );
}
