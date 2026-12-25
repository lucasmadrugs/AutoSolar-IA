"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Building2, UserPlus } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { landingConfig } from "@/components/landing/landingConfig";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { StatusAlert } from "@/components/ui/status-alert";
import { registerIntegrador } from "@/lib/api";
import { maskCpfOrCnpj } from "@/lib/formatters";

export default function CadastroIntegradorPage() {
  const router = useRouter();
  const { setUser } = useAuth();

  const [nomeEmpresa, setNomeEmpresa] = useState("");
  const [cnpj, setCnpj] = useState("");
  const [nomeUsuario, setNomeUsuario] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const choices = new FormData(e.currentTarget);
    setSubmitting(true);
    setError(null);
    try {
      const session = await registerIntegrador(choices.has("privacy"), {
        marketing_email: choices.has("marketing"),
        nome_empresa: nomeEmpresa,
        cnpj,
        nome_usuario: nomeUsuario,
        email,
        password,
      });
      setUser(session.user);
      router.replace("/perfil?onboarding=1");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao criar conta da integradora.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--surface-subtle)] bg-[radial-gradient(ellipse_at_top,rgb(245_161_20_/_0.14)_0%,rgb(255_253_249_/_0)_58%),linear-gradient(180deg,var(--surface)_0%,var(--surface-subtle)_100%)] px-4 py-10">
      <div className="w-full max-w-lg space-y-6">
        <div className="space-y-2.5 text-center">
          <Link
            href="/"
            aria-label="AutoSolar IA — voltar à página inicial"
            className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-2"
          >
            <AutoSolarLogo variant="light" className="h-9 sm:h-10 w-auto" />
          </Link>
          <p className="text-xs sm:text-sm font-medium text-[var(--ink-muted)]">
            Crie a conta da sua integradora para dimensionar e homologar projetos solares
          </p>
        </div>

        <Card className="overflow-hidden shadow-[0_8px_30px_rgb(17_24_43_/_0.06)]">
          <div className="flex h-1 w-full" aria-hidden="true">
            <div className="w-3/4 bg-[var(--navy-950)]" />
            <div className="w-1/4 bg-[var(--amber-500)]" />
          </div>
          <CardHeader>
            <h1 className="flex items-center gap-2 font-sans text-xl font-bold leading-snug tracking-[-0.025em] text-[var(--ink)]">
              <Building2 className="h-5 w-5 shrink-0 text-[var(--amber-600)]" aria-hidden="true" />
              Cadastro de Integradora
            </h1>
            <CardDescription>
              Crie a conta da sua empresa para dimensionar sistemas, conferir a ART/TRT emitida no conselho e gerar propostas, unifilares .DXF e dossiês de homologação.
            </CardDescription>
          </CardHeader>
          <CardContent className="relative z-10">
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <StatusAlert
                  id="register-error-banner"
                  severity="blocking"
                  severityLabel="Erro no cadastro"
                  title="Não foi possível concluir o cadastro"
                  description={error}
                />
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="reg-empresa">Razão social / Nome da integradora *</Label>
                  <Input
                    id="reg-empresa"
                    required
                    minLength={2}
                    placeholder="Ex: SolBrasil Engenharia Fotovoltaica Ltda"
                    value={nomeEmpresa}
                    onChange={(e) => setNomeEmpresa(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="reg-cnpj">CNPJ (opcional)</Label>
                  <Input
                    id="reg-cnpj"
                    placeholder="00.000.000/0001-00"
                    className="font-mono"
                    value={cnpj}
                    onChange={(e) => setCnpj(maskCpfOrCnpj(e.target.value))}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="reg-nome">Nome do responsável *</Label>
                  <Input
                    id="reg-nome"
                    required
                    minLength={2}
                    placeholder="Ex: Eng. Lucas Madruga"
                    value={nomeUsuario}
                    onChange={(e) => setNomeUsuario(e.target.value)}
                  />
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="reg-email">E-mail de acesso *</Label>
                <Input
                  id="reg-email"
                  type="email"
                  required
                  autoComplete="email"
                  placeholder="engenharia@suaintegradora.com.br"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="reg-password">Senha (mínimo 8 caracteres) *</Label>
                <Input
                  id="reg-password"
                  type="password"
                  required
                  minLength={8}
                  maxLength={128}
                  autoComplete="new-password"
                  placeholder="Crie uma frase ou senha com 8+ caracteres"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>

              <div className="space-y-0.5 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/55 px-3.5 py-2">
                <Checkbox
                  required
                  id="privacy"
                  name="privacy"
                  label={
                    <span>
                      Estou ciente da{" "}
                      <a
                        href={landingConfig.privacidade}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="app-focus rounded-[var(--radius-stamp)] font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] underline-offset-4 hover:text-[var(--amber-700)]"
                      >
                        Política de Privacidade
                      </a>
                      .
                    </span>
                  }
                />
                <Checkbox
                  name="marketing"
                  label="Quero receber novidades e ofertas por e-mail (opcional)."
                />
                <div className="pl-8 pb-1">
                  <a
                    href={landingConfig.termos}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] text-xs font-medium text-[var(--ink-muted)] underline underline-offset-4 hover:text-[var(--ink)]"
                  >
                    Consultar a minuta dos Termos de Uso
                  </a>
                </div>
              </div>

              <Button
                id="btn-submit-register"
                type="submit"
                className="w-full"
                loading={submitting}
              >
                {!submitting && <UserPlus className="h-4 w-4" aria-hidden="true" />}
                {submitting ? "Criando conta…" : "Criar Conta da Integradora"}
              </Button>
            </form>

            <div className="mt-5 border-t border-[var(--border)] pt-4 text-center text-sm text-[var(--ink-muted)]">
              Já possui conta?{" "}
              <Link
                prefetch={false}
                id="link-go-login"
                href="/login"
                className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-1 font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] decoration-2 underline-offset-4 hover:text-[var(--amber-700)]"
              >
                Fazer login
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
