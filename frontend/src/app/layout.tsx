import type { Metadata } from "next";
import localFont from "next/font/local";
import { hasSessionCookie } from "@/lib/sessionCookies";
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
});

export const metadata: Metadata = {
  title: "AUTOSOLAR IA — Engenharia Fotovoltaica Inteligente para Integradores",
  description:
    "Plataforma SaaS de engenharia fotovoltaica para integradores de energia solar no Brasil: leitura inteligente de faturas, dimensionamento determinístico, proposta PDF, conferência de ART/TRT, CAD DXF e homologação.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="pt-BR"
      className={`${inter.variable} ${plusJakarta.variable} ${jetbrainsMono.variable} h-full antialiased`}
    >
      <body className="min-h-full bg-[var(--surface-subtle)] text-[var(--ink)]">
        <AuthProvider hasCookie={await hasSessionCookie()}>{children}</AuthProvider>
      </body>
    </html>
  );
}
