"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BadgeCheck,
  FolderKanban,
  LayoutDashboard,
  Menu,
  PlusCircle,
  SunMedium,
  X,
} from "lucide-react";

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
    sublabel: "Wizard",
    href: "/projetos/novo",
    icon: PlusCircle,
    match: (pathname) => pathname === "/projetos/novo",
  },
  {
    id: "nav-meus-projetos",
    label: "Meus Projetos",
    href: "/projetos",
    icon: FolderKanban,
    match: (pathname) => pathname === "/projetos" || (pathname.startsWith("/projetos/") && pathname !== "/projetos/novo"),
  },
  {
    id: "nav-perfil-tecnico",
    label: "Meu Perfil Técnico",
    href: "/perfil",
    icon: BadgeCheck,
    match: (pathname) => pathname === "/perfil",
  },
];

export function AppSidebar() {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navContent = (
    <div className="flex h-full flex-col bg-[#0F172A] text-white">
      {/* Marca AutoSolar IA */}
      <div className="flex items-center justify-between px-5 py-6 border-b border-white/10">
        <Link
          href="/"
          className="flex items-center gap-3 group"
          onClick={() => setMobileOpen(false)}
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#F59E0B] text-[#0F172A] shadow-sm transition-transform group-hover:scale-105">
            <SunMedium className="h-6 w-6 stroke-[2.25]" />
          </div>
          <div>
            <div className="font-display text-lg font-extrabold tracking-tight text-white leading-none">
              AutoSolar <span className="text-[#F59E0B]">IA</span>
            </div>
            <p className="mt-1 text-[11px] font-medium tracking-wide text-slate-400">
              Engenharia Fotovoltaica BR
            </p>
          </div>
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

      {/* Navegação enxuta — Exatamente 4 itens */}
      <nav aria-label="Menu principal" className="flex-1 px-3 py-5 space-y-1.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = item.match(pathname);
          const isWizard = item.href === "/projetos/novo";

          return (
            <Link
              key={item.href}
              id={item.id}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={cn(
                "flex items-center justify-between rounded-xl px-3.5 py-3 text-sm font-semibold transition-all duration-150",
                active
                  ? "bg-[#F59E0B] text-[#0F172A] shadow-sm"
                  : isWizard
                    ? "text-amber-300 hover:bg-white/10 hover:text-amber-200"
                    : "text-slate-300 hover:bg-white/8 hover:text-white",
              )}
            >
              <span className="flex items-center gap-3">
                <Icon
                  className={cn(
                    "h-[18px] w-[18px] shrink-0",
                    active ? "text-[#0F172A]" : isWizard ? "text-[#F59E0B]" : "text-slate-400",
                  )}
                />
                <span>{item.label}</span>
              </span>
              {item.sublabel && (
                <span
                  className={cn(
                    "rounded-md px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider",
                    active
                      ? "bg-[#0F172A]/15 text-[#0F172A]"
                      : "bg-[#F59E0B]/15 text-[#F59E0B]",
                  )}
                >
                  {item.sublabel}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Rodapé informativo técnico */}
      <div className="p-4 pb-12 border-t border-white/10">
        <div className="rounded-xl bg-white/5 px-3.5 py-3">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Engine Normativa
            </span>
            <span className="inline-flex h-2 w-2 rounded-full bg-[#10B981]" />
          </div>
          <p className="mt-1 text-xs text-slate-300 leading-relaxed">
            NBR 5410 · NBR 16690 · Lei 14.300
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Top bar mobile */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between bg-[#0F172A] px-4 text-white lg:hidden">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F59E0B] text-[#0F172A]">
            <SunMedium className="h-5 w-5" />
          </div>
          <span className="font-display text-base font-extrabold">
            AutoSolar <span className="text-[#F59E0B]">IA</span>
          </span>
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
            className="fixed inset-0 bg-[#0F172A]/60 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-50 w-64 max-w-[82vw] h-full shadow-xl">{navContent}</aside>
        </div>
      )}

      {/* Sidebar fixa desktop */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:w-64 lg:flex-col border-r border-slate-800">
        {navContent}
      </aside>
    </>
  );
}
