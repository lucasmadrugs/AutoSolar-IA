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
  const sectionLabel = isProjectDetail
    ? projectContext?.code || "Projeto"
    : SECTION_LABELS.find((item) => item.match(pathname))?.label ?? "Plataforma";
  const underProjects = isProjectDetail || pathname === "/projetos/novo";

  return (
    <div className="hidden px-8 pt-3 lg:block">
      <header className="surface-glass mx-auto flex w-full max-w-[1380px] flex-wrap items-center gap-3 rounded-[var(--radius-chrome-md)] px-4 py-2">
        <nav
          aria-label="Localização atual"
          className="flex min-w-0 flex-1 flex-wrap items-center gap-1.5 text-sm [overflow-wrap:anywhere]"
        >
          <Link
            href={underProjects ? "/projetos" : onboardingLocked ? "/perfil?onboarding=1" : "/dashboard"}
            className="app-focus rounded-[var(--radius-stamp)] px-1.5 py-1 text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
          >
            {underProjects ? "Meus Projetos" : "AutoSolar"}
          </Link>
          <ChevronRight className="size-4 shrink-0 text-[var(--ink-subtle)]" aria-hidden="true" />
          <span aria-current="page" className="min-w-0 font-semibold text-[var(--ink)]">
            {sectionLabel}
          </span>
        </nav>
        {onboardingLocked && <Stamp status="pendencia" label="Perfil técnico pendente" />}
        <SystemThemeToggle variant="surface" />
      </header>
    </div>
  );
}
