import type { Metadata } from "next";
import Link from "next/link";

import { landingThemeScript } from "@/components/landing/landingTheme";
import s from "@/components/landing/landing.module.css";

export const metadata: Metadata = {
  title: "Página não encontrada | AutoSolar IA",
  robots: { index: false, follow: false },
};

export default function NotFound() {
  return (
    <div className={s.landing}>
      <script dangerouslySetInnerHTML={{ __html: landingThemeScript }} />
      <main className="flex min-h-dvh items-center justify-center px-6 py-16">
      <div className="w-full max-w-xl text-center">
        <p className="font-mono text-sm font-semibold tracking-[0.2em] text-[var(--amber-700)]">
          ERRO 404
        </p>
        <h1 className="mt-4 text-4xl font-extrabold tracking-tight text-[var(--ink)] sm:text-5xl">
          Página não encontrada
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[var(--ink-muted)]">
          O endereço pode ter mudado ou não existir mais. Volte para a página
          inicial ou entre na sua conta para continuar de onde parou.
        </p>
        <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
          <Link
            href="/"
            className="rounded-full bg-[var(--ink)] px-6 py-3 font-semibold text-[var(--surface)] transition hover:opacity-90 focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-[var(--amber-500)]"
          >
            Voltar para a página inicial
          </Link>
          <Link
            href="/login"
            className="rounded-full border border-[var(--line)] bg-[var(--surface)] px-6 py-3 font-semibold text-[var(--ink)] transition hover:border-[var(--ink)] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-[var(--amber-500)]"
          >
            Entrar na conta
          </Link>
        </div>
        </div>
      </main>
    </div>
  );
}
