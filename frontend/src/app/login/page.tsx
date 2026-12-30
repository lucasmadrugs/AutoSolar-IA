"use client";

import React, { useState } from "react";
import Link from "next/link";
import { LegalLinks } from "@/legal/Documents";
import { useRouter } from "next/navigation";
import { KeyRound, Lock, ShieldCheck } from "lucide-react";

import { useBetaChallenge } from "@/components/auth/BetaChallenge";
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
  const challenge = useBetaChallenge();
  const { setUser } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (challenge.token === null || submitting) return;
    const code = String(new FormData(e.currentTarget as HTMLFormElement).get("code") ?? "").trim();
    setSubmitting(true);
    setError(null);
    try {
      const credentials = { email, password, code, captcha_token: challenge.token };
      const session = await loginIntegrador(credentials);
      if (session.user.admin_mfa_pending) {
        window.location.replace("/perfil");
        return;
      }
      setUser(session.user);
      router.replace(session.user.profile_complete ? "/dashboard" : "/perfil?onboarding=1");
    } catch (err) {
      challenge.reset();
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
    <main className="flex min-h-screen items-center justify-center bg-[var(--surface-subtle)] bg-[radial-gradient(ellipse_at_top,rgb(245_161_20_/_0.14)_0%,rgb(255_253_249_/_0)_58%),linear-gradient(180deg,var(--surface)_0%,var(--surface-subtle)_100%)] px-4 py-10">
      <div className="w-full max-w-md space-y-6">
        <div className="space-y-2.5 text-center">
          <Link
            href="/"
            aria-label="AutoSolar IA — voltar à página inicial"
            className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-2"
          >
            <AutoSolarLogo variant="light" className="h-9 sm:h-10 w-auto" />
          </Link>
          <p className="text-xs sm:text-sm font-medium text-[var(--ink-muted)]">
            Engenharia Fotovoltaica Inteligente
          </p>
        </div>

        <Card className="overflow-hidden shadow-[0_8px_30px_rgb(17_24_43_/_0.06)]">
          <div className="flex h-1 w-full" aria-hidden="true">
            <div className="w-3/4 bg-[var(--navy-950)]" />
            <div className="w-1/4 bg-[var(--amber-500)]" />
          </div>
          <CardHeader>
            <h1 className="flex items-center gap-2 font-sans text-xl font-bold leading-snug tracking-[-0.025em] text-[var(--ink)]">
              <KeyRound className="h-5 w-5 shrink-0 text-[var(--amber-600)]" aria-hidden="true" />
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

              <div className="space-y-2">
                <Label htmlFor="login-code">Código 2FA, se ativado</Label>
                <Input id="login-code" name="code" type="password" autoComplete="one-time-code"
                  maxLength={64} placeholder="Autenticador ou recuperação" />
              </div>
              <p className="text-sm text-[var(--ink-muted)]">
                Usamos e-mail e senha para autenticar você e cookies para manter o acesso.
                Entrar não confirma documentos nem autoriza ofertas.
              </p>
              <LegalLinks />
              {challenge.widget}
              <Button
                disabled={challenge.token === null}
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
              Já recebeu um convite?{" "}
              <Link
                prefetch={false}
                id="link-go-register"
                href="/cadastro"
                className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-1 font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] decoration-2 underline-offset-4 hover:text-[var(--amber-700)]"
              >
                Usar convite
              </Link>
              <Link href="/lista-de-espera" className="app-focus ml-2 underline">Solicitar convite</Link>
            </div>
          </CardContent>
        </Card>

        <div className="flex flex-wrap items-center justify-center gap-x-1.5 gap-y-1 text-xs font-medium text-[var(--ink-muted)]">
          <ShieldCheck className="h-4 w-4 shrink-0 text-[var(--success)]" aria-hidden="true" />
          <span>Seus dados são protegidos.</span>
        </div>
      </div>
    </main>
  );
}
