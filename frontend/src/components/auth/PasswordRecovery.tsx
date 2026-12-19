"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { CheckCircle2, KeyRound, Mail } from "lucide-react";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
      const result = await recoverPassword(reset
        ? { token: token.current, password }
        : { email: String(form.get("email")).trim() });
      token.current = "";
      setMessage(result.message);
    } catch (err) {
      setError(err instanceof TypeError || !(err instanceof Error)
        ? "Não foi possível conectar. Tente novamente."
        : err.message);
    } finally {
      setBusy(false);
    }
  }

  const Icon = message ? CheckCircle2 : reset ? KeyRound : Mail;
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-md space-y-7">
        <AutoSolarLogo variant="light" className="mx-auto h-9 w-auto" />
        <Card>
          <CardHeader>
            <Icon className="mb-3 size-6 text-amber-600" aria-hidden />
            <CardTitle className="text-xl">
              {message ? (reset ? "Senha atualizada" : "Confira seu e-mail")
                : reset ? "Crie uma nova senha" : "Recuperar senha"}
            </CardTitle>
            <CardDescription role="status">
              {message || (reset ? "Use de 8 a 128 caracteres. As sessões anteriores serão encerradas."
                : "Informe o e-mail cadastrado. O link de recuperação vale por 30 minutos.")}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {!message && (
              <form onSubmit={submit} className="space-y-4">
                {reset ? (
                  <>
                    <div className="space-y-2">
                      <Label htmlFor="password">Nova senha</Label>
                      <Input id="password" name="password" type="password" autoComplete="new-password" minLength={8} maxLength={128} required />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="confirmation">Confirme a nova senha</Label>
                      <Input id="confirmation" name="confirmation" type="password" autoComplete="new-password" minLength={8} maxLength={128} required />
                    </div>
                  </>
                ) : (
                  <div className="space-y-2">
                    <Label htmlFor="email">E-mail de acesso</Label>
                    <Input id="email" name="email" type="email" autoComplete="email" maxLength={200} required />
                  </div>
                )}
                {error && <p role="alert" className="text-sm text-red-800">{error}</p>}
                <Button type="submit" disabled={busy} className="min-h-11 w-full">
                  {busy ? "Aguarde…" : reset ? "Salvar nova senha" : "Enviar link de recuperação"}
                </Button>
              </form>
            )}
            {reset && error && <Link className="flex min-h-11 items-center justify-center text-sm underline" href="/esqueci-minha-senha">Solicitar novo link</Link>}
            <Link href="/login" className="flex min-h-11 items-center justify-center text-sm font-semibold underline underline-offset-4">
              Voltar ao login
            </Link>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
