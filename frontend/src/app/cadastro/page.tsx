"use client";

import React, { useState } from "react";
import Link from "next/link";
import { landingConfig } from "@/components/landing/landingConfig";
import { useRouter } from "next/navigation";
import { AlertCircle, Building2, Loader2, UserPlus } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
    <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC] bg-[radial-gradient(ellipse_at_top,rgba(245,161,20,0.12)_0%,rgba(248,250,252,0)_58%)] px-4 py-10">
      <div className="w-full max-w-lg space-y-6">
        {/* Cabeçalho Oficial AUTOSOLAR IA */}
        <div className="text-center space-y-2.5">
          <AutoSolarLogo variant="light" className="mx-auto h-9 sm:h-10 w-auto" />
          <p className="text-xs sm:text-sm font-medium text-[#64748B]">
            Crie a conta da sua integradora para dimensionar e homologar projetos solares
          </p>
        </div>

        <Card className="overflow-hidden border-[#E2E8F0] shadow-[0_8px_30px_rgba(17,24,43,0.06)]">
          <div className="flex h-1 w-full">
            <div className="w-3/4 bg-[#11182B]" />
            <div className="w-1/4 bg-[#F5A114]" />
          </div>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg text-[#11182B]">
              <Building2 className="h-5 w-5 text-[#F5A114]" />
              Cadastro de Integradora
            </CardTitle>
            <CardDescription>
              Gerencie projetos, propostas comerciais, ART, diagramas CAD e dossiês de homologação em um só lugar.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div
                  id="register-error-banner"
                  className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700"
                >
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="reg-empresa">Razão Social / Nome da Integradora *</Label>
                  <Input
                    id="reg-empresa"
                    required
                    minLength={2}
                    placeholder="Ex: SolBrasil Engenharia Fotovoltaica Ltda"
                    value={nomeEmpresa}
                    onChange={(e) => setNomeEmpresa(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-cnpj">CNPJ (opcional)</Label>
                  <Input
                    id="reg-cnpj"
                    placeholder="00.000.000/0001-00"
                    className="font-mono"
                    value={cnpj}
                    onChange={(e) => setCnpj(maskCpfOrCnpj(e.target.value))}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-nome">Nome do Responsável *</Label>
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

              <div className="space-y-1.5">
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

              <div className="space-y-1.5">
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

              <div className="text-sm leading-5 text-slate-700">
                <div className="flex min-h-11 items-start gap-3">
                  <input required id="privacy" name="privacy" type="checkbox" className="mt-0.5 size-4 shrink-0 accent-slate-900" />
                  <div>
                    <label htmlFor="privacy">Estou ciente da </label>
                    <a href={landingConfig.privacidade} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                      Política de Privacidade
                    </a>.
                  </div>
                </div>
                <label className="flex min-h-11 items-start gap-3">
                  <input name="marketing" type="checkbox" className="mt-0.5 size-4 shrink-0 accent-slate-900" />
                  Quero receber novidades e ofertas por e-mail (opcional).
                </label>
                <a href={landingConfig.termos} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center underline">
                  Consultar a minuta dos Termos de Uso
                </a>
              </div>
              <Button
                id="btn-submit-register"
                type="submit"
                className="w-full"
                disabled={submitting}
              >
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Criando conta...
                  </>
                ) : (
                  <>
                    <UserPlus className="h-4 w-4" />
                    Criar Conta da Integradora
                  </>
                )}
              </Button>
            </form>

            <div className="mt-5 pt-4 border-t border-[#E2E8F0] text-center text-sm text-[#475569]">
              Já possui conta?{" "}
              <Link
                prefetch={false}
                id="link-go-login"
                href="/login"
                className="font-bold text-[#11182B] underline decoration-[#F5A114] decoration-2 underline-offset-4 hover:text-[#D98B08]"
              >
                Fazer login
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
