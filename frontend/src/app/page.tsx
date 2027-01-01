import type { Metadata } from "next";

import { hasSessionCookie } from "@/lib/sessionCookies";
import { siteUrl } from "@/lib/siteUrl";
import { Hero, Pillars, StartButton } from "@/components/landing/Hero";
import { Comparison, Deliverables, Steps } from "@/components/landing/Workflow";
import { LandingHeader } from "@/components/landing/LandingHeader";
import { LandingThemeScript } from "@/components/landing/ThemeToggle";
import { Closing, Coverage, Footer } from "@/components/landing/Institutional";
import dynamic from "next/dynamic";

// FAQ é cliente e fica abaixo da dobra: chunk separado do JS inicial.
const Faq = dynamic(() =>
  import("@/components/landing/Faq").then((m) => m.Faq),
);
import { distribuidoras } from "@/components/landing/distribuidoras";
import s from "@/components/landing/landing.module.css";

const title = "AutoSolar IA | Engenharia fotovoltaica para integradoras";
const description = "Dos dados da fatura ao dossiê para revisão do integrador. Dimensionamento elétrico determinístico, proposta com payback estimado, espelho para emissão da ART/TRT, unifilar .DXF e memorial para integradoras solares, no escopo validado de cada concessionária. O protocolo é feito pelo integrador e a aprovação é decisão da distribuidora.";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl()),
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
