"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { useBetaChallenge } from "@/components/auth/BetaChallenge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader } from "@/components/ui/card";

const base = process.env.NEXT_PUBLIC_API_URL || "";
const states = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");

export default function WaitlistPage() {
  const challenge = useBetaChallenge();
  const [sending, setSending] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sending || challenge.token === null) return;
    const data = new FormData(event.currentTarget);
    setSending(true);
    setError("");
    try {
      const result = await fetch(base + "/api/v1/auth/waitlist", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: data.get("name"),
          contact: data.get("contact"),
          email: data.get("email"),
          city: data.get("city"),
          uf: data.get("uf"),
          consent: data.has("consent"),
          utilities: String(data.get("utilities"))
            .split(/[,;\n]+/)
            .map((x) => x.trim())
            .filter(Boolean),
          captcha_token: challenge.token,
        }),
      });
      if (result.ok) return setDone(true);
      const message = (await result.json()).detail;
      setError(typeof message === "string" ? message : "Confira os dados informados.");
      challenge.reset();
    } catch {
      setError("Falha de conexão. Tente enviar novamente.");
      challenge.reset();
    } finally {
      setSending(false);
    }
  }
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col justify-center gap-6 px-4 py-8">
      <Link href="/" className="app-focus self-center" aria-label="AutoSolar IA — início">
        <AutoSolarLogo variant="light" className="h-10 w-auto" />
      </Link>
      <Card className="border-t-4 border-t-[var(--amber-500)]">
        <CardHeader>
          <p className="text-xs font-bold uppercase tracking-wide text-[var(--amber-700)]">Beta fechado</p>
          <h1 className="text-2xl font-bold">{done ? "Pedido recebido" : "Solicitar convite"}</h1>
          <p className="text-sm text-[var(--ink-muted)]">
            {done
              ? "Seu pedido está na lista de espera. A equipe pode entrar em contato pelo e-mail indicado."
              : "Conte onde sua integradora atua. A solicitação entra na lista de espera e não cria uma conta."}
          </p>
        </CardHeader>
        <CardContent>
          {done ? (
            <div role="status" className="flex items-center gap-2">
              <CheckCircle2 aria-hidden />{" "}
              <Link className="underline" href="/">
                Voltar ao início
              </Link>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-4">
              {(
                [
                  ["contact", "Seu nome", 140],
                  ["name", "Empresa", 160],
                  ["email", "E-mail para contato e convite", 200],
                ] as const
              ).map(([name, label, max]) => (
                <div className="space-y-1.5" key={name}>
                  <Label htmlFor={name}>{label}</Label>
                  <Input
                    name={name}
                    id={name}
                    type={name === "email" ? "email" : "text"}
                    minLength={2}
                    maxLength={max}
                    required
                  />
                </div>
              ))}
              <div className="grid grid-cols-[1fr_6rem] gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="city">Cidade</Label>
                  <Input id="city" name="city" minLength={2} maxLength={120} required />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="uf">UF</Label>
                  <select
                    required
                    id="uf"
                    name="uf"
                    defaultValue=""
                    className="block min-h-11 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2"
                  >
                    <option value="" disabled>
                      UF
                    </option>
                    {states.map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="utilities">Concessionárias que atende</Label>
                <Input
                  id="utilities"
                  name="utilities"
                  placeholder="Ex. CPFL Paulista, Elektro"
                  maxLength={500}
                  required
                />
                <p className="text-xs text-[var(--ink-muted)]">Separe os nomes por vírgulas.</p>
              </div>
              <label className="flex items-start gap-3 text-sm">
                <input name="consent" type="checkbox" required className="mt-1 size-4 shrink-0" />
                Autorizo o contato por e-mail sobre a participação no beta fechado do AutoSolar IA.
              </label>
              <Link className="text-sm underline" href="/politica-de-dados" target="_blank">
                Política de dados
              </Link>
              {challenge.widget}
              {error && (
                <p role="alert" className="text-sm text-[var(--danger-text)]">
                  {error}
                </p>
              )}
              <Button className="w-full" type="submit" loading={sending} disabled={challenge.token === null}>
                Entrar na lista de espera <ArrowRight />
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
      <p className="text-center text-sm">
        Já tem um convite?{" "}
        <Link href="/cadastro" className="font-semibold underline">
          Usar meu código
        </Link>
      </p>
    </main>
  );
}
