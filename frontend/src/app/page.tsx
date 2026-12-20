import type { Metadata } from "next";

import { hasSessionCookie } from "@/lib/sessionCookies";
import { Hero, Pillars } from "@/components/landing/Hero";
import { Comparison, Deliverables, Steps } from "@/components/landing/Workflow";
import { LandingHeader } from "@/components/landing/LandingHeader";
import { Access, Audience, Closing, Coverage, Footer } from "@/components/landing/Institutional";
import { Faq } from "@/components/landing/Faq";
import s from "@/components/landing/landing.module.css";

const title = "AutoSolar IA | Engenharia fotovoltaica para integradoras";
const description = "Da leitura da fatura ao dossiê de homologação. Dimensionamento elétrico determinístico, proposta com payback, ART, unifilar .DXF e memorial para integradoras solares.";

export const metadata: Metadata = {
  title,
  description,
  openGraph: { title, description, type: "website", locale: "pt_BR", siteName: "AutoSolar IA" },
};

export default async function LandingPage() {
  const hasSession = await hasSessionCookie();
  return (
    <div className={s.landing} id="inicio">
      <a className={s.skip} href="#conteudo">Ir ao conteúdo</a>
      <LandingHeader hasSession={hasSession} />
      <main id="conteudo">
        <Hero hasSession={hasSession} />
        <Pillars />
        <Comparison />
        <Deliverables />
        <Steps />
        <Coverage />
        <Audience />
        {!hasSession && <Access />}
        <Faq />
        <Closing hasSession={hasSession} />
      </main>
      <Footer hasSession={hasSession} />
    </div>
  );
}
