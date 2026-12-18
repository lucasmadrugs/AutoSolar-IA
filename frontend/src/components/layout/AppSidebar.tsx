"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BadgeCheck,
  FolderKanban,
  LayoutDashboard,
  Library,
  Lock,
  LogOut,
  Menu,
  PlusCircle,
  ShieldCheck,
  UsersRound,
  X,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { cn } from "@/lib/utils";

interface NavItem {
  id: string;
  label: string;
  sublabel?: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  match: (pathname: string) => boolean;
}

const NAV_ITEMS: NavItem[] = [
  {
    id: "nav-dashboard",
    label: "Dashboard",
    href: "/",
    icon: LayoutDashboard,
    match: (pathname) => pathname === "/",
  },
  {
    id: "nav-novo-projeto",
    label: "Novo Projeto",
    href: "/projetos/novo",
    icon: PlusCircle,
    match: (pathname) => pathname === "/projetos/novo",
  },
  {
    id: "nav-meus-projetos",
    label: "Meus Projetos",
    href: "/projetos",
    icon: FolderKanban,
    match: (pathname) =>
      pathname === "/projetos" || (pathname.startsWith("/projetos/") && pathname !== "/projetos/novo"),
  },
  {
    id: "nav-crm",
    label: "CRM",
    href: "/crm",
    icon: UsersRound,
    match: (pathname) => pathname === "/crm",
  },
  {
    id: "nav-biblioteca",
    label: "Biblioteca",
    href: "/biblioteca",
    icon: Library,
    match: (pathname) => pathname === "/biblioteca" || pathname.startsWith("/biblioteca/"),
  },
  {
    id: "nav-perfil-tecnico",
    label: "Meu Perfil Técnico",
    href: "/perfil",
    icon: BadgeCheck,
    match: (pathname) => pathname === "/perfil",
  },
];

const POLICY_NAV_ITEM: NavItem = {
  id: "nav-politica-dados",
  label: "Política de Dados e Conformidade",
  href: "/politica-de-dados",
  icon: ShieldCheck,
  match: (pathname) => pathname === "/politica-de-dados",
};

export function AppSidebar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const onboardingLocked = Boolean(user && !user.profile_complete);

  const navContent = (
    <div className="flex h-full flex-col overflow-y-auto bg-[#11182B] text-white">
      {/* Marca Oficial AUTOSOLAR IA */}
      <div className="relative shrink-0 overflow-hidden px-5 py-6 border-b border-white/10">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-10 left-1/2 h-24 w-44 -translate-x-1/2 rounded-full bg-[#F5A114]/12 blur-2xl"
        />
        <div className="relative flex items-center justify-between gap-2">
          <Link
            href={onboardingLocked ? "/perfil?onboarding=1" : "/"}
            className="flex flex-col items-start group"
            onClick={() => setMobileOpen(false)}
          >
            <AutoSolarLogo
              variant="dark"
              className="h-[26px] w-auto transition-opacity duration-150 group-hover:opacity-90"
            />
            <span className="mt-2 whitespace-nowrap text-[9.5px] font-semibold uppercase tracking-[0.15em] text-slate-400">
              Engenharia Fotovoltaica
            </span>
          </Link>
          <button
            type="button"
            aria-label="Fechar menu"
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
      </div>

      {/* Navegação principal + Política de Dados no final da coluna */}
      <nav aria-label="Menu principal" className="flex flex-1 flex-col justify-between px-3 py-5">
        <div className="space-y-1.5">
          {onboardingLocked && (
            <div
              id="sidebar-onboarding-notice"
              className="mb-3 rounded-xl border border-[#F5A114]/35 bg-[#F5A114]/12 px-3 py-2.5 text-[11px] leading-snug text-[#FDE68A]"
            >
              <p className="font-bold text-[#F5A114]">Configuração inicial</p>
              <p className="mt-0.5 text-slate-200">
                Finalize o <strong>Meu Perfil Técnico</strong> para liberar o Dashboard e criar projetos.
              </p>
            </div>
          )}

          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = item.match(pathname);
            const isWizard = item.href === "/projetos/novo";
            const isProfileItem = item.href === "/perfil";
            const locked = onboardingLocked && !isProfileItem;

            if (locked) {
              return (
                <div
                  key={item.href}
                  id={item.id}
                  aria-disabled="true"
                  title="Conclua e salve seu Perfil Técnico primeiro para liberar esta aba"
                  className="flex items-center justify-between rounded-xl px-3.5 py-3 text-sm font-semibold text-slate-500 bg-white/[0.02] cursor-not-allowed select-none opacity-65"
                >
                  <span className="flex items-center gap-3">
                    <Icon className="h-[18px] w-[18px] shrink-0 text-slate-500" />
                    <span>{item.label}</span>
                  </span>
                  <Lock className="h-3.5 w-3.5 shrink-0 text-slate-500" />
                </div>
              );
            }

            const badgeLabel = onboardingLocked && isProfileItem ? "1º Passo" : item.sublabel;

            return (
              <Link
                key={item.href}
                id={item.id}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center justify-between rounded-xl px-3.5 py-3 text-sm font-semibold transition-all duration-150",
                  active
                    ? "bg-[#F5A114] text-[#11182B] shadow-sm shadow-[#F5A114]/20"
                    : isWizard
                      ? "text-[#FBD38D] hover:bg-white/10 hover:text-[#F5A114]"
                      : "text-slate-300 hover:bg-white/8 hover:text-white",
                )}
              >
                <span className="flex items-center gap-3">
                  <Icon
                    className={cn(
                      "h-[18px] w-[18px] shrink-0",
                      active ? "text-[#11182B]" : isWizard ? "text-[#F5A114]" : "text-slate-400",
                    )}
                  />
                  <span>{item.label}</span>
                </span>
                {badgeLabel && (
                  <span
                    className={cn(
                      "rounded-md px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider",
                      active
                        ? "bg-[#11182B]/15 text-[#11182B]"
                        : "bg-[#F5A114]/15 text-[#F5A114]",
                    )}
                  >
                    {badgeLabel}
                  </span>
                )}
              </Link>
            );
          })}
        </div>

        {/* Aba Política de Dados no final da coluna de opções */}
        <div className="pt-4 mt-4 border-t border-white/10">
          {(() => {
            const PolicyIcon = POLICY_NAV_ITEM.icon;
            const active = POLICY_NAV_ITEM.match(pathname);
            return (
              <Link
                id={POLICY_NAV_ITEM.id}
                href={POLICY_NAV_ITEM.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-xs font-semibold transition-all duration-150",
                  active
                    ? "bg-[#F5A114] text-[#11182B] shadow-sm shadow-[#F5A114]/20"
                    : "text-slate-400 hover:bg-white/8 hover:text-white",
                )}
              >
                <PolicyIcon
                  className={cn(
                    "h-4 w-4 shrink-0",
                    active ? "text-[#11182B]" : "text-[#10B981]",
                  )}
                />
                <span>{POLICY_NAV_ITEM.label}</span>
              </Link>
            );
          })()}
        </div>
      </nav>

      {/* Rodapé com Conta Conectada + Sair */}
      <div className="p-4 pb-8 border-t border-white/10 space-y-2.5">
        {user && (
          <div className="rounded-xl border border-white/8 bg-white/[0.04] px-3.5 py-3 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                Integradora Conectada
              </span>
              <span className="inline-flex h-2 w-2 rounded-full bg-[#10B981]" />
            </div>
            <div className="min-w-0">
              <p
                id="sidebar-tenant-company"
                className="truncate text-xs font-bold text-white"
                title={user.nome_empresa}
              >
                {user.nome_empresa}
              </p>
              <p className="truncate text-[11px] text-slate-400" title={user.email}>
                {user.email}
              </p>
            </div>
            <button
              id="btn-logout"
              type="button"
              onClick={() => logout()}
              className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-2.5 py-1.5 text-xs font-semibold text-slate-200 hover:bg-red-500/20 hover:border-red-400/40 hover:text-red-200 transition-colors cursor-pointer"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sair da Conta
            </button>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Top bar mobile */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between bg-[#11182B] px-4 text-white border-b border-white/10 lg:hidden">
        <Link href={onboardingLocked ? "/perfil?onboarding=1" : "/"} className="flex items-center">
          <AutoSolarLogo variant="dark" className="h-[22px] w-auto" />
        </Link>
        <button
          type="button"
          aria-label="Abrir menu"
          onClick={() => setMobileOpen(true)}
          className="rounded-lg p-2 text-slate-300 hover:bg-white/10 hover:text-white"
        >
          <Menu className="h-5 w-5" />
        </button>
      </header>

      {/* Overlay mobile */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#11182B]/65 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-50 w-64 max-w-[82vw] h-full shadow-xl">{navContent}</aside>
        </div>
      )}

      {/* Sidebar fixa desktop */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:w-64 lg:flex-col border-r border-[#1E293B]">
        {navContent}
      </aside>
    </>
  );
}
