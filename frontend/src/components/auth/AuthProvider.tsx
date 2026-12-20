"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { AppSidebar } from "@/components/layout/AppSidebar";
import { getAuthSession, logoutIntegrador } from "@/lib/api";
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
  if (["/", "/termos-de-uso", "/esqueci-minha-senha", "/redefinir-senha"].includes(pathname)) return children;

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
  const needsProfileOnboarding = Boolean(user && !user.profile_complete);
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
    } else if (user && !user.profile_complete && !isAllowedDuringOnboarding) {
      router.replace("/perfil?onboarding=1");
    } else if (user && user.profile_complete && isAuthRoute) {
      router.replace("/dashboard");
    }
  }, [loading, user, isAuthRoute, isOpenInfoRoute, isAllowedDuringOnboarding, router]);

  const logout = useCallback(async () => {
    await logoutIntegrador();
    setUser(null);
    router.replace("/login");
  }, [router]);

  return (
    <AuthContext.Provider value={{ user, loading, setUser, refreshUser, logout }}>
      {loading ? (
        <div className="min-h-screen flex flex-col items-center justify-center bg-[#F8FAFC] bg-[radial-gradient(ellipse_at_top,rgba(245,161,20,0.10)_0%,rgba(248,250,252,0)_55%)] gap-4 text-sm text-[#475569]">
          <AutoSolarLogo variant="light" className="h-8 sm:h-9 w-auto" />
          <div className="flex items-center gap-2 font-medium text-[#475569]">
            <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" />
            Carregando plataforma...
          </div>
        </div>
      ) : isAuthRoute || (isOpenInfoRoute && !user) ? (
        <div className="min-h-screen bg-[#F8FAFC]">{children}</div>
      ) : user && needsProfileOnboarding && !isAllowedDuringOnboarding ? (
        <div className="min-h-screen flex flex-col items-center justify-center bg-[#F8FAFC] gap-3 text-sm text-[#475569]">
          <AutoSolarLogo variant="light" className="h-8 w-auto" />
          <div className="flex items-center gap-2 font-medium">
            <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" />
            Encaminhando para a configuração do seu Perfil Técnico...
          </div>
        </div>
      ) : user ? (
        <div className="min-h-screen flex flex-col lg:flex-row">
          <AppSidebar />
          <main className="flex-1 lg:pl-64 min-w-0">
            <div className="mx-auto w-full max-w-[1380px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
              {children}
            </div>
          </main>
        </div>
      ) : (
        <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC] text-sm text-[#64748B]">
          Redirecionando para o login...
        </div>
      )}
    </AuthContext.Provider>
  );
}
