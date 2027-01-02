"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { usePlatformContext } from "@/components/layout/PlatformContext";
import { SystemThemeToggle } from "@/components/theme/SystemThemeToggle";
import { Stamp } from "@/components/ui/badge";

const SECTION_LABELS: Array<{ match: (pathname: string) => boolean; label: string }> = [
  { match: (p) => p === "/dashboard", label: "Visão geral" },
  { match: (p) => p === "/projetos/novo", label: "Novo Projeto" },
  { match: (p) => p === "/projetos", label: "Meus Projetos" },
  { match: (p) => p === "/catalogo", label: "Catálogo da Empresa" },
  { match: (p) => p.startsWith("/biblioteca"), label: "Biblioteca Técnica" },
  { match: (p) => p.startsWith("/exigencias"), label: "O que a concessionária exige" },
  { match: (p) => p === "/perfil", label: "Meu Perfil Técnico" },
  { match: (p) => p === "/politica-de-dados", label: "Política de Dados e Conformidade" },
];

export function PlatformHeader() {
  const pathname = usePathname();
  const { user } = useAuth();
  const { projectContext } = usePlatformContext();

  const onboardingLocked = Boolean(user && !user.profile_complete);
  const isProjectDetail =
    pathname.startsWith("/projetos/") && pathname !== "/projetos/novo";
  const isNewProject = pathname === "/projetos/novo";

  const sectionLabel =
    SECTION_LABELS.find((item) => item.match(pathname))?.label ?? "Plataforma";

  return (
    <div className="sticky top-3 z-20 hidden lg:block px-8 pt-3 pointer-events-none">
      <header className="surface-glass pointer-events-auto mx-auto flex min-h-12 w-full max-w-[1380px] items-center justify-between gap-4 rounded-[var(--radius-chrome-md)] border-[var(--border)]/80 px-5 py-2">
        <nav aria-label="Localização atual" className="flex min-w-0 items-center gap-1.5 text-sm">
          {isProjectDetail ? (
            <>
              <Link
                href="/projetos"
                className="app-focus shrink-0 rounded-[var(--radius-stamp)] px-1.5 py-1 text-[var(--ink-muted)] transition-colors hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
              >
                Meus Projetos
              </Link>
              <ChevronRight
                className="h-4 w-4 shrink-0 text-[var(--ink-subtle)]"
                aria-hidden="true"
              />
              {projectContext ? (
                <div className="flex min-w-0 items-center gap-2.5">
                  <span className="shrink-0 font-mono text-xs font-semibold text-[var(--link)]">
                    {projectContext.code}
                  </span>
                  <span className="truncate font-semibold text-[var(--ink)]">
                    {projectContext.clientName}
                  </span>
                  {projectContext.currentStepLabel && (
                    <span className="inline-flex shrink-0 items-center rounded-[var(--radius-stamp)] border border-[var(--amber-border)] bg-[var(--amber-bg)] px-2 py-0.5 text-xs font-semibold text-[var(--amber-700)]">
                      {projectContext.stepNumber && projectContext.totalSteps
                        ? `Etapa ${projectContext.stepNumber}/${projectContext.totalSteps} · ${projectContext.currentStepLabel}`
                        : projectContext.currentStepLabel}
                    </span>
                  )}
                  {projectContext.utilityCompany && (
                    <span className="hidden shrink-0 rounded-[var(--radius-stamp)] border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5 font-mono text-[11.5px] font-medium text-[var(--ink-muted)] xl:inline-flex">
                      {projectContext.utilityCompany}
                    </span>
                  )}
                </div>
              ) : (
                <span aria-current="page" className="font-semibold text-[var(--ink)]">
                  Projeto
                </span>
              )}
            </>
          ) : isNewProject ? (
            <>
              <Link
                href="/projetos"
                className="app-focus shrink-0 rounded-[var(--radius-stamp)] px-1.5 py-1 text-[var(--ink-muted)] transition-colors hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
              >
                Meus Projetos
              </Link>
              <ChevronRight
                className="h-4 w-4 shrink-0 text-[var(--ink-subtle)]"
                aria-hidden="true"
              />
              <span aria-current="page" className="font-semibold text-[var(--ink)]">
                Novo Projeto
              </span>
            </>
          ) : (
            <>
              <Link
                href={onboardingLocked ? "/perfil?onboarding=1" : "/dashboard"}
                className="app-focus shrink-0 rounded-[var(--radius-stamp)] px-1.5 py-1 text-[var(--ink-muted)] transition-colors hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
              >
                AutoSolar
              </Link>
              <ChevronRight
                className="h-4 w-4 shrink-0 text-[var(--ink-subtle)]"
                aria-hidden="true"
              />
              <span aria-current="page" className="font-semibold text-[var(--ink)]">
                {sectionLabel}
              </span>
            </>
          )}
        </nav>

        <div className="flex shrink-0 items-center gap-3 min-w-0">
          {onboardingLocked ? (
            <Stamp status="pendencia" label="Perfil técnico pendente" />
          ) : user?.nome_empresa ? (
            <span
              className="max-w-[240px] truncate text-xs font-medium text-[var(--ink-muted)]"
              title={user.nome_empresa}
            >
              {user.nome_empresa}
            </span>
          ) : null}
          <SystemThemeToggle variant="surface" />
        </div>
      </header>
    </div>
  );
}
