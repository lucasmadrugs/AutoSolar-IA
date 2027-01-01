"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ArrowLeft,
  BookOpen,
  Building2,
  ChevronRight,
  ContactRound,
  Cpu,
  FolderKanban,
  History,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Users,
  X,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { SystemThemeToggle } from "@/components/theme/SystemThemeToggle";
import { Badge } from "@/components/ui/badge";
import type { AuthUserInfo } from "@/lib/types";
import { cn } from "@/lib/utils";

interface AdminNavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  match: (pathname: string) => boolean;
}

const ADMIN_NAV_ITEMS: AdminNavItem[] = [
  {
    label: "Visão geral",
    href: "/admin",
    icon: LayoutDashboard,
    match: (pathname) => pathname === "/admin",
  },
  {
    label: "CRM",
    href: "/admin/crm",
    icon: ContactRound,
    match: (pathname) => pathname === "/admin/crm" || pathname.startsWith("/admin/crm/"),
  },
  {
    label: "Concessões",
    href: "/admin/concessoes",
    icon: KeyRound,
    match: (pathname) =>
      pathname === "/admin/concessoes" || pathname.startsWith("/admin/concessoes/"),
  },
  {
    label: "Empresas",
    href: "/admin/empresas",
    icon: Building2,
    match: (pathname) => pathname === "/admin/empresas" || pathname.startsWith("/admin/empresas/"),
  },
  {
    label: "Usuários",
    href: "/admin/usuarios",
    icon: Users,
    match: (pathname) => pathname === "/admin/usuarios" || pathname.startsWith("/admin/usuarios/"),
  },
  {
    label: "Projetos",
    href: "/admin/projetos",
    icon: FolderKanban,
    match: (pathname) => pathname === "/admin/projetos" || pathname.startsWith("/admin/projetos/"),
  },
  {
    label: "Auditoria",
    href: "/admin/auditoria",
    icon: History,
    match: (pathname) => pathname === "/admin/auditoria" || pathname.startsWith("/admin/auditoria/"),
  },
];

const GLOBAL_SHORTCUTS = [
  {
    label: "Biblioteca global (Normas)",
    href: "/biblioteca?tab=normas",
    icon: BookOpen,
  },
  {
    label: "Catálogo global (Equipamentos)",
    href: "/biblioteca?tab=datasheets",
    icon: Cpu,
  },
];

function resolveSectionLabel(pathname: string): string {
  return ADMIN_NAV_ITEMS.find((item) => item.match(pathname))?.label ?? "Visão geral";
}

interface AdminShellViewProps {
  pathname: string;
  user: Pick<AuthUserInfo, "nome" | "email" | "platform_role"> | null;
  onLogout?: () => void;
  children: React.ReactNode;
}

export function AdminShellView({ pathname, user, onLogout, children }: AdminShellViewProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const openBtnRef = useRef<HTMLButtonElement>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);
  const wasOpenRef = useRef(false);

  const sectionLabel = resolveSectionLabel(pathname);

  useEffect(() => {
    if (mobileOpen) {
      wasOpenRef.current = true;
      closeBtnRef.current?.focus();
      const handleKeyDown = (event: KeyboardEvent) => {
        if (event.key === "Escape") setMobileOpen(false);
      };
      window.addEventListener("keydown", handleKeyDown);
      return () => window.removeEventListener("keydown", handleKeyDown);
    }
    if (wasOpenRef.current) {
      wasOpenRef.current = false;
      openBtnRef.current?.focus();
    }
  }, [mobileOpen]);

  const sidebarBody = (isMobile: boolean) => (
    <div className="app-scrollbar-dark flex h-full flex-col overflow-y-auto bg-[var(--chrome-dark)] text-[var(--on-dark)]">
      <div className="flex shrink-0 items-center justify-between gap-2 border-b border-[var(--on-dark)]/10 px-5 py-5">
        <Link
          href="/admin"
          onClick={() => setMobileOpen(false)}
          className="app-focus-dark flex min-h-11 items-center gap-2 rounded-[var(--radius-stamp)]"
          aria-label="AutoSolar IA — Painel Admin"
        >
          <AutoSolarLogo variant="dark" className="h-[22px] w-auto" />
        </Link>
        {isMobile && (
          <button
            ref={closeBtnRef}
            type="button"
            aria-label="Fechar menu administrativo"
            onClick={() => setMobileOpen(false)}
            className="app-focus-dark grid h-11 w-11 shrink-0 cursor-pointer place-items-center rounded-[var(--radius-control)] text-[var(--on-dark)]/75 hover:bg-[var(--on-dark)]/10 hover:text-[var(--on-dark)]"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        )}
      </div>

      <div className="px-5 pt-4 pb-1">
        <span className="inline-flex items-center rounded-[var(--radius-stamp)] border border-[var(--amber-500)]/40 bg-[var(--amber-500)]/15 px-2.5 py-1 font-mono text-[11px] font-semibold text-[var(--amber-400)]">
          Admin Beta · Leitura
        </span>
      </div>

      <nav
        aria-label="Navegação do painel administrativo"
        className="flex flex-1 flex-col gap-6 px-3 py-4"
      >
        <ul className="space-y-1">
          {ADMIN_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = item.match(pathname);
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  onClick={() => setMobileOpen(false)}
                  className={cn(
                    "app-focus-dark flex min-h-11 items-center gap-3 rounded-[var(--radius-control)] px-3.5 py-2.5 text-sm font-semibold transition-colors",
                    active
                      ? "bg-[var(--amber-500)] text-[var(--on-amber)]"
                      : "text-[var(--on-dark)]/80 hover:bg-[var(--on-dark)]/10 hover:text-[var(--on-dark)]",
                  )}
                >
                  <Icon
                    aria-hidden={true}
                    className={cn(
                      "h-[18px] w-[18px] shrink-0",
                      active ? "text-[var(--on-amber)]" : "text-[var(--on-dark)]/65",
                    )}
                  />
                  <span>{item.label}</span>
                </Link>
              </li>
            );
          })}
        </ul>

        <div className="border-t border-[var(--on-dark)]/10 pt-4">
          <p className="mb-2 px-3.5 text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--on-dark)]/60">
            Conteúdo global
          </p>
          <ul className="space-y-1">
            {GLOBAL_SHORTCUTS.map((item) => {
              const Icon = item.icon;
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className="app-focus-dark flex min-h-11 items-center gap-3 rounded-[var(--radius-control)] px-3.5 py-2 text-xs font-semibold text-[var(--on-dark)]/75 transition-colors hover:bg-[var(--on-dark)]/10 hover:text-[var(--on-dark)]"
                  >
                    <Icon className="h-4 w-4 shrink-0 text-[var(--on-dark)]/65" aria-hidden={true} />
                    <span>{item.label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      </nav>

      <div className="space-y-3 border-t border-[var(--on-dark)]/10 p-4 pb-6">
        <Link
          href="/dashboard"
          onClick={() => setMobileOpen(false)}
          className="app-focus-dark flex min-h-11 items-center gap-2.5 rounded-[var(--radius-control)] border border-[var(--on-dark)]/15 bg-[var(--on-dark)]/5 px-3.5 text-xs font-semibold text-[var(--on-dark)]/85 transition-colors hover:bg-[var(--on-dark)]/10 hover:text-[var(--on-dark)]"
        >
          <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
          Voltar ao AutoSolar
        </Link>

        {user && (
          <div className="space-y-2.5 rounded-[var(--radius-control)] border border-[var(--on-dark)]/10 bg-[var(--chrome-dark-elevated)]/70 px-3.5 py-3">
            <div className="flex items-center justify-between gap-2">
              <span className="truncate text-xs font-bold text-[var(--on-dark)]">{user.nome}</span>
              <span className="shrink-0 rounded-[var(--radius-stamp)] bg-[var(--amber-500)]/20 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[var(--amber-400)]">
                {user.platform_role ?? "platform_admin"}
              </span>
            </div>
            <p className="truncate text-[11px] text-[var(--on-dark)]/75" title={user.email}>
              {user.email}
            </p>
            <button
              type="button"
              onClick={() => onLogout?.()}
              className="app-focus-dark flex min-h-10 w-full cursor-pointer items-center justify-center gap-2 rounded-[var(--radius-control)] border border-[var(--on-dark)]/15 bg-[var(--on-dark)]/5 px-3 text-xs font-semibold text-[var(--on-dark)] transition-colors hover:border-[var(--danger-border)]/60 hover:bg-[var(--danger)]/25 hover:text-[var(--on-dark)]"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Sair da conta
            </button>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen flex-col bg-[var(--surface-subtle)] lg:flex-row">
      <a href="#conteudo-admin" className="skip-link">
        Ir ao conteúdo principal
      </a>

      <header className="sticky top-0 z-30 flex min-h-14 items-center justify-between gap-2 border-b border-[var(--on-dark)]/10 bg-[var(--chrome-dark)] px-3 text-[var(--on-dark)] lg:hidden">
        <div className="flex min-w-0 items-center gap-2.5">
          <Link
            href="/admin"
            className="app-focus-dark flex min-h-11 shrink-0 items-center rounded-[var(--radius-stamp)] px-1"
            aria-label="AutoSolar IA — Painel Admin"
          >
            <AutoSolarLogo variant="dark" className="h-[20px] w-auto" />
          </Link>
          <span className="truncate border-l border-[var(--on-dark)]/15 pl-2.5 text-xs font-semibold text-[var(--amber-400)]">
            {sectionLabel}
          </span>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <SystemThemeToggle variant="dark-chrome" />
          <button
            ref={openBtnRef}
            type="button"
            aria-label="Abrir menu administrativo"
            aria-expanded={mobileOpen}
            aria-controls="mobile-admin-nav"
            onClick={() => setMobileOpen(true)}
            className="app-focus-dark grid h-11 w-11 shrink-0 cursor-pointer place-items-center rounded-[var(--radius-control)] text-[var(--on-dark)]/85 hover:bg-[var(--on-dark)]/10 hover:text-[var(--on-dark)]"
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </header>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <button
            type="button"
            aria-label="Fechar menu administrativo"
            tabIndex={-1}
            className="fixed inset-0 cursor-pointer bg-[var(--chrome-dark)]/65 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside
            id="mobile-admin-nav"
            role="dialog"
            aria-modal="true"
            aria-label="Menu administrativo"
            className="relative z-50 h-full w-72 max-w-[85vw] shadow-xl"
          >
            {sidebarBody(true)}
          </aside>
        </div>
      )}

      <aside className="hidden border-r border-[var(--chrome-dark-elevated)] lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:w-64 lg:flex-col">
        {sidebarBody(false)}
      </aside>

      <div className="flex min-w-0 flex-1 flex-col lg:pl-64">
        <div className="sticky top-3 z-20 hidden px-8 pt-3 lg:block">
          <header className="surface-glass mx-auto flex min-h-12 w-full max-w-[1380px] items-center justify-between gap-4 rounded-[var(--radius-chrome-md)] border-[var(--border)]/80 px-5 py-2">
            <nav aria-label="Localização no painel administrativo" className="flex items-center gap-1.5 text-sm">
              <Link
                href="/admin"
                className="app-focus rounded-[var(--radius-stamp)] px-1.5 py-1 text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
              >
                Admin
              </Link>
              <ChevronRight className="h-4 w-4 text-[var(--ink-subtle)]" aria-hidden="true" />
              <span aria-current="page" className="font-semibold text-[var(--ink)]">
                {sectionLabel}
              </span>
            </nav>
            <div className="flex items-center gap-2.5">
              <Badge variant="outline">
                {["Visão geral", "CRM", "Concessões", "Convites", "Usuários"].includes(sectionLabel)
                  ? "Uso interno"
                  : "Somente leitura"}
              </Badge>
              <span className="font-mono text-[11px] font-medium text-[var(--ink-muted)]">
                America/Sao_Paulo
              </span>
              <SystemThemeToggle variant="surface" />
            </div>
          </header>
        </div>

        <main id="conteudo-admin" tabIndex={-1} className="min-w-0 flex-1 focus:outline-none">
          <div className="mx-auto w-full max-w-[1380px] px-4 py-6 sm:px-6 lg:px-8 lg:py-7">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}

export function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  return (
    <AdminShellView pathname={pathname} user={user} onLogout={() => void logout()}>
      {children}
    </AdminShellView>
  );
}
