import type { Metadata } from "next";

const title = "Lista de espera do beta | AutoSolar IA";
const description =
  "Solicite convite para o beta fechado da AutoSolar IA: dimensionamento, proposta e dossiê para a concessionária para integradoras solares. O protocolo é feito pelo integrador.";

export const metadata: Metadata = {
  title,
  description,
  alternates: { canonical: "/lista-de-espera" },
  openGraph: { title, description, type: "website", locale: "pt_BR", siteName: "AutoSolar IA", url: "/lista-de-espera" },
  twitter: { card: "summary_large_image", title, description },
};

export default function WaitlistLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return children;
}
