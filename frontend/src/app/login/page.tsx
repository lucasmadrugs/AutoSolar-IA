"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, KeyRound, Loader2, Lock, ShieldCheck } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
      setError(err instanceof Error ? err.message : "Não foi possível entrar. Verifique suas credenciais.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC] bg-[radial-gradient(ellipse_at_top,rgba(245,161,20,0.12)_0%,rgba(248,250,252,0)_58%)] px-4 py-10">
      <div className="w-full max-w-md space-y-6">
        {/* Cabeçalho Oficial AUTOSOLAR IA */}
        <div className="text-center space-y-2.5">
          <AutoSolarLogo variant="light" className="mx-auto h-9 sm:h-10 w-auto" />
          <p className="text-xs sm:text-sm font-medium text-[#64748B]">
            Engenharia Fotovoltaica Inteligente
          </p>
        </div>

        <Card className="overflow-hidden border-[#E2E8F0] shadow-[0_8px_30px_rgba(17,24,43,0.06)]">
          <div className="flex h-1 w-full">
            <div className="w-3/4 bg-[#11182B]" />
            <div className="w-1/4 bg-[#F5A114]" />
          </div>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg text-[#11182B]">
              <KeyRound className="h-5 w-5 text-[#F5A114]" />
              Acesso do Integrador
            </CardTitle>
            <CardDescription>
              Entre com o e-mail corporativo da sua integradora para acessar seus projetos.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div
                  id="login-error-banner"
                  className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700"
                >
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              <div className="space-y-1.5">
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

              <div className="space-y-1.5">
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
                <Link href="/esqueci-minha-senha" className="flex min-h-11 items-center justify-end text-sm font-semibold text-slate-800 underline decoration-amber-500 underline-offset-4">
                  Esqueci minha senha
                </Link>
              </div>

              <Button
                id="btn-submit-login"
                type="submit"
                className="w-full"
                disabled={submitting}
              >
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Autenticando...
                  </>
                ) : (
                  <>
                    <Lock className="h-4 w-4" />
                    Entrar na Plataforma
                  </>
                )}
              </Button>
            </form>

            <div className="mt-5 pt-4 border-t border-[#E2E8F0] text-center text-sm text-[#475569]">
              Ainda não tem conta de integradora?{" "}
              <Link
                prefetch={false}
                id="link-go-register"
                href="/cadastro"
                className="font-bold text-[#11182B] underline decoration-[#F5A114] decoration-2 underline-offset-4 hover:text-[#D98B08]"
              >
                Criar conta grátis
              </Link>
            </div>
          </CardContent>
        </Card>

        <div className="flex items-center justify-center gap-1.5 text-xs font-medium text-[#64748B]">
          <ShieldCheck className="h-3.5 w-3.5 text-[#10B981]" />
          <span>Seus dados são protegidos.</span>
          <Link
            prefetch={false}
            href="/politica-de-dados"
            className="font-semibold text-[#11182B] underline underline-offset-2 hover:text-[#D98B08]"
          >
            Política de Dados e Conformidade
          </Link>
        </div>
      </div>
    </div>
  );
}
