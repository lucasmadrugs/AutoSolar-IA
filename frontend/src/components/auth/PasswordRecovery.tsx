"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { LegalLinks } from "@/legal/Documents";
import { CheckCircle2, KeyRound, Mail } from "lucide-react";

import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { StatusAlert } from "@/components/ui/status-alert";
import { recoverPassword } from "@/lib/api";

export function PasswordRecovery({ reset }: { reset: boolean }) {
  const token = useRef("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!reset || token.current) return;
    token.current = new URLSearchParams(window.location.hash.slice(1)).get("token") || "";
    window.history.replaceState(window.history.state, "", window.location.pathname);
    if (!token.current) setError("Abra o link recebido por e-mail ou solicite um novo.");
  }, [reset]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get("password") || "");
    if (reset && password !== form.get("confirmation")) {
      setError("As senhas não coincidem.");
      return;
    }
    if (reset && !token.current) {
      setError("Solicite um novo link de recuperação.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const result = await recoverPassword(
        reset
          ? { token: token.current, password }
          : { email: String(form.get("email")).trim() },
      );
      token.current = "";
      setMessage(result.message);
    } catch (err) {
      setError(
        err instanceof TypeError || !(err instanceof Error)
          ? "Não foi possível conectar. Tente novamente."
          : err.message,
      );
    } finally {
      setBusy(false);
    }
  }

  const Icon = message ? CheckCircle2 : reset ? KeyRound : Mail;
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
            Recuperação de acesso da integradora
          </p>
        </div>

        <Card className="overflow-hidden shadow-[0_8px_30px_rgb(17_24_43_/_0.06)]">
          <div className="flex h-1 w-full" aria-hidden="true">
            <div className="w-3/4 bg-[var(--navy-950)]" />
            <div className="w-1/4 bg-[var(--amber-500)]" />
          </div>
          <CardHeader>
            <h1 className="flex items-center gap-2 font-sans text-xl font-bold leading-snug tracking-[-0.025em] text-[var(--ink)]">
              <Icon
                className={
                  message
                    ? "h-5 w-5 shrink-0 text-[var(--success)]"
                    : "h-5 w-5 shrink-0 text-[var(--amber-600)]"
                }
                aria-hidden="true"
              />
              {message
                ? reset
                  ? "Senha atualizada"
                  : "Confira seu e-mail"
                : reset
                  ? "Crie uma nova senha"
                  : "Recuperar senha"}
            </h1>
            {!message && (
              <CardDescription>
                {reset
                  ? "Use de 8 a 128 caracteres. As sessões anteriores serão encerradas."
                  : "Informe o e-mail cadastrado. O link de recuperação vale por 30 minutos."}
              </CardDescription>
            )}
          </CardHeader>
          <CardContent className="relative z-10 space-y-4">
            {message ? (
              <StatusAlert
                severity="success"
                severityLabel={reset ? "Atualizado" : "Enviado"}
                title={reset ? "Senha redefinida" : "Solicitação registrada"}
                description={message}
              />
            ) : (
              <form onSubmit={submit} className="space-y-4">
                {reset ? (
                  <>
                    <div className="space-y-2">
                      <Label htmlFor="password">Nova senha</Label>
                      <Input
                        id="password"
                        name="password"
                        type="password"
                        autoComplete="new-password"
                        minLength={8}
                        maxLength={128}
                        required
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="confirmation">Confirme a nova senha</Label>
                      <Input
                        id="confirmation"
                        name="confirmation"
                        type="password"
                        autoComplete="new-password"
                        minLength={8}
                        maxLength={128}
                        required
                      />
                    </div>
                  </>
                ) : (
                  <div className="space-y-2">
                    <Label htmlFor="email">E-mail de acesso</Label>
                    <Input
                      id="email"
                      name="email"
                      type="email"
                      autoComplete="email"
                      maxLength={200}
                      required
                    />
                  </div>
                )}
                {error && (
                  <StatusAlert
                    severity="blocking"
                    severityLabel="Atenção"
                    title="Não foi possível concluir"
                    description={error}
                  />
                )}
                <p className="text-sm text-[var(--ink-muted)]">
                  {reset
                    ? "Usamos o código do link para validar a troca da sua senha."
                    : "Usamos o e-mail para localizar a conta e enviar o link de recuperação."}
                </p>
                <LegalLinks />
                <Button type="submit" loading={busy} className="w-full">
                  {busy
                    ? "Aguarde…"
                    : reset
                      ? "Salvar nova senha"
                      : "Enviar link de recuperação"}
                </Button>
              </form>
            )}
            <div className="flex flex-col items-center gap-1 border-t border-[var(--border)] pt-3">
              {reset && error && (
                <Link
                  className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-2 text-sm font-medium text-[var(--ink-muted)] underline underline-offset-4 hover:text-[var(--ink)]"
                  href="/esqueci-minha-senha"
                >
                  Solicitar novo link
                </Link>
              )}
              <Link
                href="/login"
                className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-2 text-sm font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] decoration-2 underline-offset-4 hover:text-[var(--amber-700)]"
              >
                Voltar ao login
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
