import { landingConfig } from "@/components/landing/landingConfig";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import Link from "next/link";
import documents from "./documents.json";

export type DocumentName = keyof typeof documents;
export const names = Object.keys(documents) as DocumentName[];
const routes = {
  terms: landingConfig.termos,
  privacy: landingConfig.privacidade,
  beta: landingConfig.termoBeta,
};

export function DocumentLink({ name }: { name: DocumentName }) {
  return (
    <a href={routes[name]} target="_blank" rel="noopener noreferrer"
      className="app-focus font-semibold text-[var(--ink)] underline underline-offset-4">
      {documents[name].title}<span className="sr-only"> (abre em nova aba)</span>
    </a>
  );
}

export function LegalLinks() {
  return (
    <nav aria-label="Documentos do beta" className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
      {names.map((name) => <DocumentLink key={name} name={name} />)}
    </nav>
  );
}

export function DocumentText({ name }: { name: DocumentName }) {
  const doc = documents[name];
  const Title = name === "privacy" ? "h2" : "h1";
  const Heading = name === "privacy" ? "h3" : "h2";
  return (
    <article className="space-y-6 text-[var(--ink)]">
      <header className="space-y-2">
        <p className="font-mono text-sm text-[var(--ink-muted)]">Versão {doc.version}</p>
        <Title className="text-3xl font-bold tracking-tight">{doc.title}</Title>
      </header>
      {doc.sections.map(([heading, paragraph]) => (
        <section key={heading} id={heading === "Como exercer seus direitos" ? "direitos" : undefined}
          className="space-y-2 border-t border-[var(--border)] pt-5 print:break-inside-avoid">
          <Heading className="text-lg font-bold">{heading}</Heading>
          <p className="leading-7">{paragraph}</p>
        </section>
      ))}
    </article>
  );
}

export function DocumentPage({ name }: { name: "terms" | "beta" }) {
  return (
    <main className="min-h-screen bg-[var(--surface-subtle)] px-4 py-8 sm:py-14">
      <div className="surface-sheet mx-auto max-w-3xl space-y-8 p-5 sm:p-10">
        <Link className="app-focus inline-flex min-h-11 items-center" href="/" aria-label="AutoSolar IA — início">
          <AutoSolarLogo variant="light" className="h-8 w-auto" />
        </Link>
        <DocumentText name={name} />
        <LegalLinks />
      </div>
    </main>
  );
}
