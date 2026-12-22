"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Lock, ShieldCheck } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { StatusAlert } from "@/components/ui/status-alert";
import { loginIntegrador } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const { setUser } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const session = await loginIntegrador({ email, password });
      setUser(session.user);
      router.replace(session.user.profile_complete ? "/dashboard" : "/perfil?onboarding=1");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Não foi possível entrar. Confira o e-mail e a senha informados.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-x-clip bg-[var(--surface-subtle)] px-4 py-12 [background-image:linear-gradient(var(--border)_1px,transparent_1px),linear-gradient(90deg,var(--border)_1px,transparent_1px)] [background-size:32px_32px]">
      <div className="relative z-10 w-full max-w-md space-y-6">
        <div className="flex justify-center">
          <Link
            href="/"
            aria-label="AutoSolar IA — voltar à página inicial"
            className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-2"
          >
            <AutoSolarLogo variant="light" className="h-9 w-auto" />
          </Link>
        </div>

        <Card marks>
          <CardHeader className="relative z-10">
            <h1 className="font-sans text-xl font-bold leading-snug tracking-[-0.025em] text-[var(--ink)]">
              Acesso do Integrador
            </h1>
            <CardDescription>
              Entre com o e-mail corporativo da sua integradora para abrir seus projetos.
            </CardDescription>
          </CardHeader>
          <CardContent className="relative z-10">
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <StatusAlert
                  id="login-error-banner"
                  severity="blocking"
                  severityLabel="Erro de acesso"
                  title="Não foi possível entrar"
                  description={error}
                />
              )}

              <div className="space-y-2">
                <Label htmlFor="login-email">E-mail corporativo</Label>
                <Input
                  id="login-email"
                  type="email"
                  required
                  autoComplete="email"
                  placeholder="engenharia@suaintegradora.com.br"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="login-password">Senha</Label>
                <Input
                  id="login-password"
                  type="password"
                  required
                  autoComplete="current-password"
                  placeholder="Sua senha"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <div className="flex justify-end pt-0.5">
                  <Link
                    href="/esqueci-minha-senha"
                    className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-1 text-sm font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] decoration-2 underline-offset-4 hover:text-[var(--amber-700)]"
                  >
                    Esqueci minha senha
                  </Link>
                </div>
              </div>

              <Button
                id="btn-submit-login"
                type="submit"
                className="w-full"
                loading={submitting}
              >
                {!submitting && <Lock className="h-4 w-4" aria-hidden="true" />}
                {submitting ? "Autenticando…" : "Entrar na Plataforma"}
              </Button>
            </form>

            <div className="mt-5 border-t border-[var(--border)] pt-4 text-center text-sm text-[var(--ink-muted)]">
              Ainda não tem conta de integradora?{" "}
              <Link
                prefetch={false}
                id="link-go-register"
                href="/cadastro"
                className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-1 font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] decoration-2 underline-offset-4 hover:text-[var(--amber-700)]"
              >
                Criar conta grátis
              </Link>
            </div>
          </CardContent>
        </Card>

        <div className="flex flex-wrap items-center justify-center gap-x-1.5 gap-y-1 text-xs font-medium text-[var(--ink-muted)]">
          <ShieldCheck className="h-4 w-4 shrink-0 text-[var(--success)]" aria-hidden="true" />
          <span>Seus dados são protegidos.</span>
          <Link
            prefetch={false}
            href="/politica-de-dados"
            className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-1 font-semibold text-[var(--ink)] underline underline-offset-4 hover:text-[var(--amber-700)]"
          >
            Política de Dados e Conformidade
          </Link>
        </div>
      </div>
    </main>
  );
}
