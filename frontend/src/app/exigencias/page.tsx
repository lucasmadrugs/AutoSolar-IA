"use client";

import React, { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft, Loader2 } from "lucide-react";

import { UtilityRequirementsGuide } from "@/components/requirements/UtilityRequirementsGuide";
import { Button } from "@/components/ui/button";

function safeProjectId(raw: string | null): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  return /^[a-zA-Z0-9_-]{1,80}$/.test(trimmed) ? trimmed : null;
}

function ExigenciasPageContent() {
  const searchParams = useSearchParams();
  const initialUtility = searchParams.get("concessionaria") ?? "";
  const projectId = safeProjectId(searchParams.get("projeto"));

  return (
    <div className="mx-auto w-full max-w-[1380px] space-y-4 px-4 py-4 sm:px-6 lg:px-8 lg:py-5">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0 space-y-1">
          <h1 className="text-2xl font-extrabold tracking-tight text-[var(--ink)] sm:text-3xl">
            O que a concessionária exige
          </h1>
          <p className="max-w-3xl text-sm leading-relaxed text-[var(--ink-muted)]">
            Confira o que exigir antes de comprar, na instalação e na vistoria — somente da
            distribuidora selecionada.
          </p>
        </div>

        {projectId && (
          <Button asChild variant="outline" className="min-h-11 shrink-0 print:hidden">
            <Link href={`/projetos/${encodeURIComponent(projectId)}`}>
              <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
              Voltar ao projeto
            </Link>
          </Button>
        )}
      </header>

      <UtilityRequirementsGuide initialUtility={initialUtility} />
    </div>
  );
}

export default function ExigenciasPage() {
  return (
    <Suspense
      fallback={
        <div
          role="status"
          aria-live="polite"
          className="flex min-h-64 items-center justify-center gap-2 px-4 py-16 text-sm text-[var(--ink-muted)]"
        >
          <Loader2
            className="h-5 w-5 animate-spin text-[var(--amber-600)] motion-reduce:animate-none"
            aria-hidden="true"
          />
          <span>Carregando guia de exigências...</span>
        </div>
      }
    >
      <ExigenciasPageContent />
    </Suspense>
  );
}
