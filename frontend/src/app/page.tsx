import type { Metadata } from "next";

import { hasSessionCookie } from "@/lib/sessionCookies";
import { Hero, Pillars, StartButton } from "@/components/landing/Hero";
import { Comparison, Deliverables, Steps } from "@/components/landing/Workflow";
import { LandingHeader } from "@/components/landing/LandingHeader";
import { LandingThemeScript } from "@/components/landing/ThemeToggle";
import { Closing, Coverage, Footer } from "@/components/landing/Institutional";
import { Faq } from "@/components/landing/Faq";
import { distribuidoras } from "@/components/landing/distribuidoras";
import s from "@/components/landing/landing.module.css";

const title = "AutoSolar IA | Engenharia fotovoltaica para integradoras";
const description = "Da leitura da fatura ao dossiê de homologação. Dimensionamento elétrico determinístico, proposta com payback, espelho para emissão da ART/TRT, unifilar .DXF e memorial para integradoras solares.";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "https://autosolar-ia.onrender.com"),
  title,
  description,
  alternates: { canonical: "/" },
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "any" },
      { url: "/brand/autosolar-mark.png", type: "image/png" },
    ],
    apple: [{ url: "/brand/autosolar-mark.png", type: "image/png" }],
    shortcut: ["/favicon.ico"],
  },
  openGraph: {
    title,
    description,
    type: "website",
    locale: "pt_BR",
    siteName: "AutoSolar IA",
    url: "/",
  },
  twitter: { card: "summary_large_image", title, description },
};

export default async function LandingPage() {
  const hasSession = await hasSessionCookie();
  const totalConcessionarias = distribuidoras.length;
  return (
    <div className={s.landing} id="inicio">
      <LandingThemeScript />
      <a className={s.skip} href="#conteudo">Ir ao conteúdo</a>
      <LandingHeader hasSession={hasSession} />
      <main id="conteudo" tabIndex={-1}>
        <Hero hasSession={hasSession} totalConcessionarias={totalConcessionarias} />
        <Pillars totalConcessionarias={totalConcessionarias} />
        <Comparison hasSession={hasSession} />
        <Deliverables hasSession={hasSession} />
        <Steps />
        <Coverage hasSession={hasSession} />
        <Faq totalConcessionarias={totalConcessionarias} />
        <Closing hasSession={hasSession} />
      </main>
      <Footer hasSession={hasSession} />
      {!hasSession && (
        <div className={s.mobileCta}>
          <p>Beta fechado</p>
          <StartButton hasSession={hasSession} />
        </div>
      )}
    </div>
  );
}
