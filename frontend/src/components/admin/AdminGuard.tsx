"use client";

import React from "react";
import Link from "next/link";
import { ArrowLeft, Loader2, ShieldAlert } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AdminShell } from "@/components/admin/AdminShell";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { AuthUserInfo } from "@/lib/types";

export type AdminAccessState = "loading" | "unauthenticated" | "forbidden" | "authorized";

export function resolveAdminAccessState(
  user: Pick<AuthUserInfo, "platform_role"> | null | undefined,
  loading: boolean,
): AdminAccessState {
  if (loading) return "loading";
  if (!user) return "unauthenticated";
  if (user.platform_role !== "platform_admin") return "forbidden";
  return "authorized";
}

interface AdminGuardViewProps {
  state: AdminAccessState;
  children: React.ReactNode;
}

export function AdminGuardView({ state, children }: AdminGuardViewProps) {
  if (state === "loading") {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex min-h-screen flex-col items-center justify-center gap-4 bg-[var(--surface-subtle)] text-sm text-[var(--ink-muted)]"
      >
        <AutoSolarLogo variant="light" className="h-8 w-auto" />
        <div className="flex items-center gap-2 font-medium">
          <Loader2
            className="h-4 w-4 animate-spin text-[var(--amber-600)] motion-reduce:animate-none"
            aria-hidden="true"
          />
          Verificando permissão de plataforma…
        </div>
      </div>
    );
  }

  if (state === "unauthenticated") {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[var(--surface-subtle)] text-sm text-[var(--ink-muted)]"
      >
        <AutoSolarLogo variant="light" className="h-8 w-auto" />
        <p>Redirecionando para o login…</p>
      </div>
    );
  }

  if (state === "forbidden") {
    return (
      <main
        id="conteudo-admin-403"
        className="flex min-h-screen items-center justify-center bg-[var(--surface-subtle)] px-4 py-12"
      >
        <Card className="w-full max-w-lg border-[var(--danger-border)]">
          <CardContent className="p-8 text-center">
            <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-[var(--radius-control)] border border-dashed border-[var(--danger)] bg-[var(--danger-bg)] text-[var(--danger)]">
              <ShieldAlert className="h-7 w-7" aria-hidden="true" />
            </div>
            <p className="font-mono text-xs font-semibold uppercase tracking-[0.08em] text-[var(--danger-text)]">
              Erro 403 · Acesso negado
            </p>
            <h1 className="mt-2 font-sans text-2xl font-bold tracking-[-0.02em] text-[var(--ink)]">
              Acesso restrito
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-[var(--ink-muted)]">
              Esta área é exclusiva para administradores da plataforma (papel{" "}
              <span className="font-mono text-[13px] font-medium text-[var(--ink)]">
                platform_admin
              </span>
              ). Papéis internos da empresa não concedem acesso ao painel administrativo.
            </p>
            <div className="mt-6 flex justify-center">
              <Button asChild variant="navy">
                <Link href="/dashboard">
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  Voltar para o painel
                </Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </main>
    );
  }

  return <>{children}</>;
}

export function AdminGuard({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const state = resolveAdminAccessState(user, loading);

  return (
    <AdminGuardView state={state}>
      <AdminShell>{children}</AdminShell>
    </AdminGuardView>
  );
}
