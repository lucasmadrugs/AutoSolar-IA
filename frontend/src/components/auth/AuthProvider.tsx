"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { AppSidebar } from "@/components/layout/AppSidebar";
import { PlatformProvider } from "@/components/layout/PlatformContext";
import { PlatformHeader } from "@/components/layout/PlatformHeader";
import { ToastProvider } from "@/components/ui/toast";
import { getAuthSession, logoutIntegrador } from "@/lib/api";
import { PendingDocuments } from "@/legal/Confirmations";
import type { AuthUserInfo } from "@/lib/types";

interface AuthContextValue {
  user: AuthUserInfo | null;
  loading: boolean;
  setUser: (user: AuthUserInfo | null) => void;
  refreshUser: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  setUser: () => {},
  refreshUser: async () => {},
  logout: async () => {},
});

export function useAuth() {
  return useContext(AuthContext);
}

const PUBLIC_AUTH_ROUTES = new Set(["/login", "/cadastro"]);
const OPEN_INFO_ROUTES = new Set(["/politica-de-dados"]);
const ONBOARDING_ALLOWED_ROUTES = new Set(["/perfil", "/politica-de-dados"]);

interface AuthProviderProps {
  children: React.ReactNode;
  hasCookie: boolean;
}

export function AuthProvider({ children, hasCookie }: AuthProviderProps) {
  const pathname = usePathname();
  // A página institucional nunca consulta a API, mesmo com cookies antigos.
  if (["/", "/lista-de-espera", "/termos-de-uso", "/termo-de-beta", "/esqueci-minha-senha", "/redefinir-senha"].includes(pathname)) return children;

  return (
    <SessionProvider pathname={pathname} hasCookie={hasCookie}>
      {children}
    </SessionProvider>
  );
}

function SessionProvider({ children, hasCookie, pathname }: AuthProviderProps & { pathname: string }) {
  const router = useRouter();
  const [user, setUser] = useState<AuthUserInfo | null>(null);
  // Uma API hospedada em outro domínio pode ter seus próprios cookies.
  const checkSession = hasCookie || Boolean(process.env.NEXT_PUBLIC_API_URL);
  const [loading, setLoading] = useState(checkSession);

  const isAuthRoute = PUBLIC_AUTH_ROUTES.has(pathname);
  const isOpenInfoRoute = OPEN_INFO_ROUTES.has(pathname);
  const isAdminRoute = pathname === "/admin" || pathname.startsWith("/admin/");
  const needsProfileOnboarding = Boolean(user && !user.profile_complete && !isAdminRoute);
  const isAllowedDuringOnboarding = ONBOARDING_ALLOWED_ROUTES.has(pathname);

  const refreshUser = useCallback(async () => {
    try {
      const session = await getAuthSession();
      setUser(session.user);
    } catch {
      setUser(null);
    }
  }, []);

  useEffect(() => {
    if (!checkSession) return;
    let active = true;
    getAuthSession()
      .then((session) => {
        if (active) setUser(session.user);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [checkSession]);

  useEffect(() => {
    if (loading) return;
    if (!user && !isAuthRoute && !isOpenInfoRoute) {
      router.replace("/login");
    } else if (user && !user.profile_complete && !isAllowedDuringOnboarding && !isAdminRoute) {
      router.replace("/perfil?onboarding=1");
    } else if (user && user.profile_complete && isAuthRoute) {
      router.replace("/dashboard");
    }
  }, [loading, user, isAuthRoute, isOpenInfoRoute, isAllowedDuringOnboarding, isAdminRoute, router]);

  const logout = useCallback(async () => {
    await logoutIntegrador();
    setUser(null);
    router.replace("/login");
  }, [router]);

  const pending = user && !isOpenInfoRoute && (
    <PendingDocuments
      key={user.usuario_id}
      user={user}
      onConfirmed={() => setUser((current) =>
        current?.usuario_id === user.usuario_id ? { ...current, pending_legal: [] } : current
      )}
    />
  );

  return (
    <AuthContext.Provider value={{ user, loading, setUser, refreshUser, logout }}>
      <PlatformProvider>
        <ToastProvider>
          {loading ? (
            <div
              role="status"
              aria-live="polite"
              className="flex min-h-screen flex-col items-center justify-center gap-4 bg-[var(--surface-subtle)] text-sm text-[var(--ink-muted)]"
            >
              <AutoSolarLogo variant="light" className="h-8 w-auto sm:h-9" />
              <div className="flex items-center gap-2 font-medium">
                <Loader2
                  className="h-4 w-4 animate-spin text-[var(--amber-600)] motion-reduce:animate-none"
                  aria-hidden="true"
                />
                Carregando plataforma…
              </div>
            </div>
          ) : isAuthRoute || (isOpenInfoRoute && !user) ? (
            <div className="min-h-screen bg-[var(--surface-subtle)]">{children}</div>
          ) : user && isAdminRoute ? (
            <>{pending}{children}</>
          ) : user && needsProfileOnboarding && !isAllowedDuringOnboarding ? (
            <div
              role="status"
              aria-live="polite"
              className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[var(--surface-subtle)] text-sm text-[var(--ink-muted)]"
            >
              <AutoSolarLogo variant="light" className="h-8 w-auto" />
              <div className="flex items-center gap-2 font-medium">
                <Loader2
                  className="h-4 w-4 animate-spin text-[var(--amber-600)] motion-reduce:animate-none"
                  aria-hidden="true"
                />
                Encaminhando para a configuração do seu Perfil Técnico…
              </div>
            </div>
          ) : user ? (
            <div className="flex min-h-screen flex-col bg-[var(--surface-subtle)] lg:flex-row">
              <a href="#conteudo-plataforma" className="skip-link">
                Ir ao conteúdo principal
              </a>
              <AppSidebar key={user.usuario_id} />
              <div className="flex min-w-0 flex-1 flex-col">
                <PlatformHeader />
                {pending}
                <main id="conteudo-plataforma" tabIndex={-1} className="min-w-0 flex-1 focus:outline-none">
                  <div className="mx-auto w-full max-w-[1380px] px-4 py-6 sm:px-6 lg:px-8 lg:py-7">
                    {children}
                  </div>
                </main>
              </div>
            </div>
          ) : (
            <div
              role="status"
              aria-live="polite"
              className="flex min-h-screen items-center justify-center bg-[var(--surface-subtle)] text-sm text-[var(--ink-muted)]"
            >
              Redirecionando para o login…
            </div>
          )}
        </ToastProvider>
      </PlatformProvider>
    </AuthContext.Provider>
  );
}
