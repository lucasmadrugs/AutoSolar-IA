"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BadgeCheck,
  ChevronDown,
  CircleUserRound,
  PanelLeftClose,
  PanelLeftOpen,
  Boxes,
  ClipboardCheck,
  FolderKanban,
  LayoutDashboard,
  Library,
  Lock,
  LogOut,
  Menu,
  PlusCircle,
  Shield,
  ShieldCheck,
  X,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { SystemThemeToggle } from "@/components/theme/SystemThemeToggle";
import { cn } from "@/lib/utils";

interface NavItem {
  id: string;
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  match: (pathname: string) => boolean;
}

const NAV_ITEMS: NavItem[] = [
  {
    id: "nav-dashboard",
    label: "Dashboard",
    href: "/dashboard",
    icon: LayoutDashboard,
    match: (pathname) => pathname === "/dashboard",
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
    id: "nav-catalogo",
    label: "Catálogo da Empresa",
    href: "/catalogo",
    icon: Boxes,
    match: (pathname) => pathname === "/catalogo",
  },
  {
    id: "nav-biblioteca",
    label: "Biblioteca",
    href: "/biblioteca",
    icon: Library,
    match: (pathname) => pathname === "/biblioteca" || pathname.startsWith("/biblioteca/"),
  },
  {
    id: "nav-exigencias",
    label: "Exigências por Concessionária",
    href: "/exigencias",
    icon: ClipboardCheck,
    match: (pathname) => pathname === "/exigencias" || pathname.startsWith("/exigencias/"),
  },
];

const ACCOUNT_ITEMS: NavItem[] = [
  {
    id: "nav-perfil-tecnico",
    label: "Meu Perfil Técnico",
    href: "/perfil",
    icon: BadgeCheck,
    match: (pathname) => pathname === "/perfil",
  },
  {
    id: "nav-politica-dados",
    label: "Política de Dados e Conformidade",
    href: "/politica-de-dados",
    icon: ShieldCheck,
    match: (pathname) => pathname === "/politica-de-dados",
  },
];

const ADMIN_ITEM: NavItem = {
  id: "nav-painel-admin",
  label: "Painel Admin",
  href: "/admin",
  icon: Shield,
  match: (pathname) => pathname === "/admin" || pathname.startsWith("/admin/"),
};

function MenuLabel({ collapsed, children }: { collapsed: boolean; children: string }) {
  if (!collapsed) return <span>{children}</span>;
  return (
    <span
      role="tooltip"
      className="pointer-events-none fixed left-20 z-50 hidden max-w-60 rounded-md bg-[var(--chrome-dark-elevated)] px-3 py-2 text-left text-xs font-semibold text-[var(--on-dark)] shadow-lg group-hover:block group-focus-visible:block"
    >
      {children}
    </span>
  );
}

function SidebarNav({ mobile, collapsed, onNavigate }: {
  mobile: boolean;
  collapsed: boolean;
  onNavigate: () => void;
}) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const onboardingLocked = Boolean(user && !user.profile_complete);
  const accountActive = ACCOUNT_ITEMS.some((item) => item.match(pathname));
  const [accountOpen, setAccountOpen] = useState(accountActive || onboardingLocked);
  const accountId = mobile ? "account-actions-mobile" : "account-actions";
  const row = cn(
    "group app-focus-dark flex min-h-11 w-full items-center gap-3 rounded-[var(--radius-control)] py-2 text-left text-sm font-semibold",
    collapsed ? "justify-center" : "px-3",
  );

  function renderItem(item: NavItem) {
    const Icon = item.icon;
    const active = item.match(pathname);
    const isProfileItem = item.href === "/perfil";
    const locked = onboardingLocked && !isProfileItem && NAV_ITEMS.includes(item);
    const id = mobile ? item.id + "-mobile" : item.id;
    if (locked) {
      return (
        <div key={item.id} id={id} aria-disabled="true" title="Complete o perfil técnico para liberar"
          className={cn(row, "cursor-not-allowed text-[var(--on-dark)]/60")}>
          <Icon className="size-5 shrink-0" aria-hidden={true} />
          <MenuLabel collapsed={collapsed}>{item.label}</MenuLabel>
          {!collapsed && <Lock className="ml-auto size-4 shrink-0" aria-hidden="true" />}
        </div>
      );
    }

    return (
      <Link
        key={item.id}
        id={id}
        href={item.href}
        aria-label={collapsed ? item.label : undefined}
        data-active={active}
        aria-current={active ? "page" : undefined}
        onClick={onNavigate}
        className={cn(row, "t-sidebar-tab", active
          ? "text-[var(--on-amber)]"
          : "text-[var(--on-dark)]/85 hover:text-[var(--on-dark)]")}
      >
        <Icon aria-hidden={true} className={cn("size-[18px] shrink-0",
          !active && (item.href === "/projetos/novo" || item.href === "/admin") && "text-[var(--amber-400)]")} />
        <MenuLabel collapsed={collapsed}>{item.label}</MenuLabel>
      </Link>
    );
  }

  return (
    <nav aria-label="Menu principal" className="flex flex-1 flex-col gap-4 px-3 py-4">
      {onboardingLocked && !collapsed && (
        <p className="rounded-md border border-[var(--amber-500)]/40 p-3 text-xs">
          Finalize o <strong>Meu Perfil Técnico</strong> para liberar o Dashboard e criar projetos.
        </p>
      )}
      <div className="space-y-1">{NAV_ITEMS.map(renderItem)}</div>
      <div className="mt-auto space-y-2">
        {user?.platform_role === "platform_admin" && renderItem(ADMIN_ITEM)}
        <div className="border-t border-[var(--on-dark)]/15 pt-3">
          <button
            type="button"
            className={cn(row, "cursor-pointer hover:bg-[var(--chrome-dark-elevated)]",
              accountActive && !accountOpen && "text-[var(--amber-400)]")}
            aria-label="Conta conectada"
            aria-expanded={accountOpen}
            aria-controls={accountId}
            onClick={() => setAccountOpen(!accountOpen)}
          >
            <CircleUserRound className="size-5 shrink-0" aria-hidden="true" />
            <MenuLabel collapsed={collapsed}>Conta conectada</MenuLabel>
            {!collapsed && <ChevronDown aria-hidden="true" className={cn("ml-auto size-4", accountOpen && "rotate-180")} />}
          </button>
          <div id={accountId} hidden={!accountOpen} className="space-y-1">
            {!collapsed && user?.nome_empresa && (
              <p className="px-3 py-1 text-xs text-[var(--on-dark)]/75 [overflow-wrap:anywhere]">{user.nome_empresa}</p>
            )}
            {ACCOUNT_ITEMS.map(renderItem)}
            <button
              type="button"
              id={mobile ? "btn-logout-mobile" : "btn-logout"}
              aria-label="Sair da conta"
              onClick={() => logout()}
              className={cn(row, "cursor-pointer hover:bg-[var(--danger)]/25")}
            >
              <LogOut className="size-[18px] shrink-0" aria-hidden="true" />
              <MenuLabel collapsed={collapsed}>Sair da conta</MenuLabel>
            </button>
          </div>
        </div>
      </div>
    </nav>
  );
}

export function AppSidebar() {
  const { user } = useAuth();
  const storageKey = `autosolar:sidebar:${user?.usuario_id}`;
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem(storageKey) === "collapsed";
    } catch {
      return false;
    }
  });

  function toggleSidebar() {
    setCollapsed(!collapsed);
    try {
      localStorage.setItem(storageKey, collapsed ? "expanded" : "collapsed");
    } catch {
      // Sem armazenamento, a preferência ainda vale durante a sessão.
    }
  }

  const [mobileOpen, setMobileOpen] = useState(false);

  const openBtnRef = useRef<HTMLButtonElement>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);
  const wasOpenRef = useRef(false);

  const onboardingLocked = Boolean(user && !user.profile_complete);

  useEffect(() => {
    if (mobileOpen) {
      wasOpenRef.current = true;
      closeBtnRef.current?.focus();
      const onKeyDown = (e: KeyboardEvent) => {
        if (e.key === "Escape") {
          setMobileOpen(false);
        }
      };
      window.addEventListener("keydown", onKeyDown);
      return () => window.removeEventListener("keydown", onKeyDown);
    }
    if (wasOpenRef.current) {
      wasOpenRef.current = false;
      openBtnRef.current?.focus();
    }
  }, [mobileOpen]);

  function navContent(mobile: boolean) {
    const compact = !mobile && collapsed;
    const ToggleIcon = compact ? PanelLeftOpen : PanelLeftClose;
    const toggleLabel = compact ? "Expandir menu lateral" : "Recolher menu lateral";
    return (
      <div className="app-scrollbar-dark flex h-full flex-col overflow-y-auto bg-[var(--chrome-dark)] text-[var(--on-dark)]">
        <div className={cn("flex shrink-0 items-center gap-1 border-b border-[var(--on-dark)]/10 py-3",
          compact ? "flex-col" : "justify-between px-4")}>
          <Link
            href={onboardingLocked ? "/perfil?onboarding=1" : "/dashboard"}
            className="app-focus-dark flex min-h-11 min-w-0 items-center justify-center rounded-md"
            onClick={() => setMobileOpen(false)}
            aria-label="AutoSolar IA — ir para o painel"
          >
            <AutoSolarLogo variant={compact ? "mark" : "dark"} className={compact ? "size-9" : "h-6 w-auto"} />
          </Link>
          <button
            ref={mobile ? closeBtnRef : undefined}
            type="button"
            aria-label={mobile ? "Fechar menu" : toggleLabel}
            aria-expanded={mobile ? undefined : !collapsed}
            onClick={mobile ? () => setMobileOpen(false) : toggleSidebar}
            className="group app-focus-dark grid size-11 shrink-0 cursor-pointer place-items-center rounded-md hover:bg-[var(--on-dark)]/10"
          >
            {mobile ? <X className="size-5" aria-hidden="true" /> : <ToggleIcon className="size-5" aria-hidden="true" />}
            {compact && <MenuLabel collapsed>{toggleLabel}</MenuLabel>}
          </button>
        </div>
        <SidebarNav mobile={mobile} collapsed={compact} onNavigate={() => setMobileOpen(false)} />
      </div>
    );
  }

  return (
    <>
      {/* Menu mobile independente da preferência de desktop */}
      <header className="flex min-h-14 items-center justify-between gap-2 border-b border-[var(--on-dark)]/10 bg-[var(--chrome-dark)] px-3 text-[var(--on-dark)] lg:hidden">
        <div className="flex min-w-0 items-center gap-2.5">
          <Link
            href={onboardingLocked ? "/perfil?onboarding=1" : "/dashboard"}
            className="app-focus-dark flex min-h-11 shrink-0 items-center rounded-[var(--radius-stamp)] px-1"
            aria-label="AutoSolar IA — ir para o painel"
          >
            <AutoSolarLogo variant="dark" className="h-[22px] w-auto" />
          </Link>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <SystemThemeToggle variant="dark-chrome" />
          <button
            ref={openBtnRef}
            type="button"
            aria-label="Abrir menu"
            aria-expanded={mobileOpen}
            aria-controls="mobile-platform-nav"
            onClick={() => setMobileOpen(true)}
            className="app-focus-dark grid h-11 w-11 shrink-0 cursor-pointer place-items-center rounded-[var(--radius-control)] text-[var(--on-dark)]/85 transition-colors hover:bg-[var(--on-dark)]/10 hover:text-[var(--on-dark)]"
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </header>

      {/* Drawer mobile acessível */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <button
            type="button"
            aria-label="Fechar menu"
            tabIndex={-1}
            className="fixed inset-0 cursor-pointer bg-[var(--chrome-dark)]/65 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside
            id="mobile-platform-nav"
            role="dialog"
            aria-modal="true"
            aria-label="Menu principal"
            className="relative z-50 h-full w-64 max-w-[84vw] shadow-xl"
          >
            {navContent(true)}
          </aside>
        </div>
      )}

      {/* Sidebar fixa desktop */}
      <aside className={cn("hidden shrink-0 border-r border-[var(--chrome-dark-elevated)] lg:sticky lg:top-0 lg:z-30 lg:flex lg:h-dvh lg:flex-col",
        collapsed ? "lg:w-20" : "lg:w-64")}>
        {navContent(false)}
      </aside>
    </>
  );
}
