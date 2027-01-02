"use client";

import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BadgeCheck,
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
import { usePlatformContext } from "@/components/layout/PlatformContext";
import { SystemThemeToggle } from "@/components/theme/SystemThemeToggle";
import { cn } from "@/lib/utils";

interface NavItem {
  id: string;
  label: string;
  sublabel?: string;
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

interface SidebarNavProps {
  pathname: string;
  onboardingLocked: boolean;
  isPlatformAdmin?: boolean;
  isMobileDrawer: boolean;
  onNavigate: () => void;
}

function SidebarNav({
  pathname,
  onboardingLocked,
  isPlatformAdmin = false,
  isMobileDrawer,
  onNavigate,
}: SidebarNavProps) {
  const [pendingNav, setPendingNav] = useState<{
    fromPathname: string;
    href: string;
  } | null>(null);

  const navRef = useRef<HTMLElement>(null);
  const pillRef = useRef<HTMLSpanElement>(null);
  const wasVisibleRef = useRef(false);
  const lastActiveHrefRef = useRef<string | null>(null);

  const routeActiveHref =
    NAV_ITEMS.find((item) => {
      const locked = onboardingLocked && item.href !== "/perfil";
      return !locked && item.match(pathname);
    })?.href ?? (POLICY_NAV_ITEM.match(pathname) ? POLICY_NAV_ITEM.href : null);

  const activeHref =
    pendingNav && pendingNav.fromPathname === pathname ? pendingNav.href : routeActiveHref;

  const movePill = useCallback((targetHref: string | null, animate: boolean) => {
    const navEl = navRef.current;
    const pillEl = pillRef.current;
    if (!navEl || !pillEl) return;

    const activeEl = targetHref
      ? Array.from(navEl.querySelectorAll<HTMLAnchorElement>("a[data-nav-href]")).find(
          (el) => el.dataset.navHref === targetHref,
        ) ?? null
      : null;
    if (!activeEl) {
      pillEl.style.opacity = "0";
      wasVisibleRef.current = false;
      lastActiveHrefRef.current = null;
      return;
    }

    const navRect = navEl.getBoundingClientRect();
    const tabRect = activeEl.getBoundingClientRect();
    const top = tabRect.top - navRect.top;
    const left = tabRect.left - navRect.left;
    const width = tabRect.width;
    const height = tabRect.height;

    if (!animate) {
      const prevTransition = pillEl.style.transition;
      pillEl.style.transition = "none";
      pillEl.style.transform = `translate3d(${left}px, ${top}px, 0)`;
      pillEl.style.width = `${width}px`;
      pillEl.style.height = `${height}px`;
      pillEl.style.opacity = "1";
      void pillEl.offsetHeight;
      pillEl.style.transition = prevTransition;
    } else {
      pillEl.style.transform = `translate3d(${left}px, ${top}px, 0)`;
      pillEl.style.width = `${width}px`;
      pillEl.style.height = `${height}px`;
      pillEl.style.opacity = "1";
    }

    navEl.dataset.sliding = "true";
    wasVisibleRef.current = true;
    lastActiveHrefRef.current = targetHref;
  }, []);

  useLayoutEffect(() => {
    const shouldAnimate =
      wasVisibleRef.current &&
      lastActiveHrefRef.current !== null &&
      lastActiveHrefRef.current !== activeHref;
    movePill(activeHref, shouldAnimate);
  }, [activeHref, onboardingLocked, movePill]);

  useEffect(() => {
    const navEl = navRef.current;
    const handleResize = () => movePill(lastActiveHrefRef.current, false);
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(handleResize) : null;
    if (navEl && ro) ro.observe(navEl);
    window.addEventListener("resize", handleResize);
    return () => {
      ro?.disconnect();
      window.removeEventListener("resize", handleResize);
    };
  }, [movePill]);

  const handleLinkClick = (href: string) => (e: React.MouseEvent<HTMLAnchorElement>) => {
    const isModifiedClick = e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0;
    if (!isModifiedClick && href !== activeHref) {
      setPendingNav({ fromPathname: pathname, href });
    }
    onNavigate();
  };

  return (
    <nav
      ref={navRef}
      aria-label="Menu principal"
      className="t-sidebar-nav flex flex-1 flex-col justify-between px-3 py-4"
    >
      <span ref={pillRef} className="t-sidebar-pill" aria-hidden="true" />

      <div className="space-y-1">
        {onboardingLocked && (
          <div
            id={isMobileDrawer ? "sidebar-onboarding-notice-mobile" : "sidebar-onboarding-notice"}
            className="mb-3 rounded-[var(--radius-control)] border border-[var(--amber-500)]/40 bg-[var(--amber-500)]/12 px-3.5 py-3 text-xs leading-snug text-[var(--on-dark)]"
          >
            <p className="font-semibold text-[var(--amber-400)]">Configuração inicial</p>
            <p className="mt-1 text-[var(--on-dark)]/85">
              Finalize o <strong>Meu Perfil Técnico</strong> para liberar o Dashboard e criar projetos.
            </p>
          </div>
        )}

        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeHref === item.href;
          const routeActive = routeActiveHref === item.href;
          const isWizard = item.href === "/projetos/novo";
          const isProfileItem = item.href === "/perfil";
          const locked = onboardingLocked && !isProfileItem;
          const itemId = isMobileDrawer ? `${item.id}-mobile` : item.id;

          if (locked) {
            return (
              <div
                key={item.href}
                id={itemId}
                aria-disabled="true"
                title="Conclua e salve seu Perfil Técnico primeiro para liberar esta aba"
                className="flex min-h-11 items-center justify-between rounded-[var(--radius-control)] bg-[var(--on-dark)]/[0.03] px-3.5 py-2.5 text-sm font-medium text-[var(--on-dark)]/45 cursor-not-allowed select-none"
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-[18px] w-[18px] shrink-0 text-[var(--on-dark)]/40" aria-hidden={true} />
                  <span>{item.label}</span>
                </span>
                <Lock className="h-3.5 w-3.5 shrink-0 text-[var(--on-dark)]/40" aria-hidden={true} />
              </div>
            );
          }

          const badgeLabel = onboardingLocked && isProfileItem ? "1º Passo" : item.sublabel;

          return (
            <Link
              key={item.href}
              id={itemId}
              href={item.href}
              data-nav-href={item.href}
              data-active={isActive ? "true" : "false"}
              aria-current={routeActive ? "page" : undefined}
              onClick={handleLinkClick(item.href)}
              className={cn(
                "t-sidebar-tab app-focus-dark flex min-h-11 items-center justify-between rounded-[var(--radius-control)] px-3.5 py-2.5 text-sm font-semibold",
                isActive
                  ? "text-[var(--on-amber)]"
                  : isWizard
                    ? "text-[var(--on-dark)] hover:text-[var(--amber-400)]"
                    : "text-[var(--on-dark)]/80 hover:text-[var(--on-dark)]",
              )}
            >
              <span className="flex items-center gap-3">
                <Icon
                  aria-hidden={true}
                  className={cn(
                    "h-[18px] w-[18px] shrink-0",
                    isActive
                      ? "text-[var(--on-amber)]"
                      : isWizard
                        ? "text-[var(--amber-400)]"
                        : "text-[var(--on-dark)]/65",
                  )}
                />
                <span>{item.label}</span>
              </span>
              {badgeLabel && (
                <span
                  className={cn(
                    "rounded-[var(--radius-stamp)] px-1.5 py-0.5 text-[11px] font-semibold",
                    isActive
                      ? "bg-[var(--chrome-dark)]/15 text-[var(--on-amber)]"
                      : "bg-[var(--amber-500)]/20 text-[var(--amber-400)]",
                  )}
                >
                  {badgeLabel}
                </span>
              )}
            </Link>
          );
        })}
      </div>

      {/* Atalho administrativo (somente platform_admin) e Política de Dados */}
      <div className="mt-4 space-y-1 border-t border-[var(--on-dark)]/10 pt-3">
        {isPlatformAdmin && (
          <Link
            id={isMobileDrawer ? "nav-painel-admin-mobile" : "nav-painel-admin"}
            href="/admin"
            data-active="false"
            onClick={() => onNavigate()}
            className="app-focus-dark flex min-h-11 items-center gap-3 rounded-[var(--radius-control)] px-3.5 py-2.5 text-xs font-semibold text-[var(--amber-400)] transition-colors hover:bg-[var(--on-dark)]/10 hover:text-[var(--on-dark)]"
          >
            <Shield aria-hidden={true} className="h-4 w-4 shrink-0 text-[var(--amber-400)]" />
            <span>Painel Admin</span>
          </Link>
        )}
        {(() => {
          const PolicyIcon = POLICY_NAV_ITEM.icon;
          const isActive = activeHref === POLICY_NAV_ITEM.href;
          const routeActive = routeActiveHref === POLICY_NAV_ITEM.href;
          const policyId = isMobileDrawer ? `${POLICY_NAV_ITEM.id}-mobile` : POLICY_NAV_ITEM.id;
          return (
            <Link
              id={policyId}
              href={POLICY_NAV_ITEM.href}
              data-nav-href={POLICY_NAV_ITEM.href}
              data-active={isActive ? "true" : "false"}
              aria-current={routeActive ? "page" : undefined}
              onClick={handleLinkClick(POLICY_NAV_ITEM.href)}
              className={cn(
                "t-sidebar-tab app-focus-dark flex min-h-11 items-center gap-3 rounded-[var(--radius-control)] px-3.5 py-2.5 text-xs font-semibold",
                isActive
                  ? "text-[var(--on-amber)]"
                  : "text-[var(--on-dark)]/75 hover:text-[var(--on-dark)]",
              )}
            >
              <PolicyIcon
                aria-hidden={true}
                className={cn(
                  "h-4 w-4 shrink-0",
                  isActive ? "text-[var(--on-amber)]" : "text-[var(--success-border)]",
                )}
              />
              <span>{POLICY_NAV_ITEM.label}</span>
            </Link>
          );
        })()}
      </div>
    </nav>
  );
}

export function AppSidebar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const { projectContext } = usePlatformContext();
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

  const navContent = (isMobileDrawer: boolean) => (
    <div className="app-scrollbar-dark flex h-full flex-col overflow-y-auto bg-[var(--chrome-dark)] text-[var(--on-dark)]">
      {/* Marca Oficial AUTOSOLAR IA */}
      <div className="flex shrink-0 items-center justify-between gap-2 border-b border-[var(--on-dark)]/10 px-5 py-5">
        <Link
          href={onboardingLocked ? "/perfil?onboarding=1" : "/dashboard"}
          className="app-focus-dark flex min-h-11 items-center rounded-[var(--radius-stamp)] transition-opacity duration-[var(--duration-quick)] hover:opacity-90"
          onClick={() => setMobileOpen(false)}
          aria-label="AutoSolar IA — ir para o painel"
        >
          <AutoSolarLogo variant="dark" className="h-[25px] w-auto" />
        </Link>
        {isMobileDrawer && (
          <button
            ref={closeBtnRef}
            type="button"
            aria-label="Fechar menu"
            onClick={() => setMobileOpen(false)}
            className="app-focus-dark grid h-11 w-11 shrink-0 cursor-pointer place-items-center rounded-[var(--radius-control)] text-[var(--on-dark)]/75 transition-colors hover:bg-[var(--on-dark)]/10 hover:text-[var(--on-dark)]"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        )}
      </div>

      {/* Navegação principal + Política de Dados no final da coluna */}
      <SidebarNav
        pathname={pathname}
        onboardingLocked={onboardingLocked}
        isPlatformAdmin={user?.platform_role === "platform_admin"}
        isMobileDrawer={isMobileDrawer}
        onNavigate={() => setMobileOpen(false)}
      />

      {/* Rodapé com Conta Conectada + Sair */}
      <div className="border-t border-[var(--on-dark)]/10 p-4 pb-6">
        {user && (
          <div className="space-y-2.5 rounded-[var(--radius-control)] border border-[var(--on-dark)]/10 bg-[var(--chrome-dark-elevated)]/70 px-3.5 py-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold text-[var(--on-dark)]/75">
                Conta conectada
              </span>
              <span
                className="inline-flex h-2 w-2 rounded-full bg-[var(--success-border)]"
                aria-hidden="true"
              />
            </div>
            <div className="min-w-0">
              <p
                id="sidebar-tenant-company"
                className="truncate text-xs font-bold text-[var(--on-dark)]"
                title={user.nome_empresa}
              >
                {user.nome_empresa}
              </p>
              <p className="truncate text-[11px] text-[var(--on-dark)]/75" title={user.email}>
                {user.email}
              </p>
            </div>
            <button
              id="btn-logout"
              type="button"
              onClick={() => logout()}
              className="app-focus-dark flex min-h-11 w-full cursor-pointer items-center justify-center gap-2 rounded-[var(--radius-control)] border border-[var(--on-dark)]/15 bg-[var(--on-dark)]/5 px-3 text-xs font-semibold text-[var(--on-dark)] transition-colors duration-[var(--duration-quick)] hover:border-[var(--danger-border)]/60 hover:bg-[var(--danger)]/25 hover:text-[var(--on-dark)]"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Sair da Conta
            </button>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Top bar mobile (chrome em navy com contexto compacto do projeto) */}
      <header className="sticky top-0 z-30 flex min-h-14 items-center justify-between gap-2 border-b border-[var(--on-dark)]/10 bg-[var(--chrome-dark)] px-3 text-[var(--on-dark)] lg:hidden">
        <div className="flex min-w-0 items-center gap-2.5">
          <Link
            href={onboardingLocked ? "/perfil?onboarding=1" : "/dashboard"}
            className="app-focus-dark flex min-h-11 shrink-0 items-center rounded-[var(--radius-stamp)] px-1"
            aria-label="AutoSolar IA — ir para o painel"
          >
            <AutoSolarLogo variant="dark" className="h-[22px] w-auto" />
          </Link>
          {projectContext && (
            <span className="truncate border-l border-[var(--on-dark)]/15 pl-2.5 font-mono text-[11px] font-medium text-[var(--on-dark)]/80">
              {projectContext.code}
            </span>
          )}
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
      <aside className="hidden border-r border-[var(--chrome-dark-elevated)] lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:w-64 lg:flex-col">
        {navContent(false)}
      </aside>
    </>
  );
}
