"use client";

import Image from "next/image";
import { type FormEvent, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { confirmFactor, factorStatus, startFactor } from "@/lib/account-security";

export function SecondFactor() {
  const [status, setStatus] = useState<Awaited<ReturnType<typeof factorStatus>>>();
  const [setup, setSetup] = useState<Awaited<ReturnType<typeof startFactor>>>();
  const [codes, setCodes] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    factorStatus().then((value) => { if (active) setStatus(value); })
      .catch(() => { if (active) setError("Não foi possível verificar a segurança. Recarregue a página."); });
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    event.currentTarget.reset();
    setBusy(true);
    setError("");
    const code = String(data.get("code") ?? "").trim();
    try {
      if (setup) {
        const result = await confirmFactor(code);
        setSetup(undefined);
        setCodes(result.recovery_codes);
      } else {
        setSetup(await startFactor({ current_password: String(data.get("password")), code }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível concluir a configuração.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="surface-sheet max-w-2xl space-y-4 p-6 text-sm text-[var(--ink)]">
      <h2 className="text-lg font-semibold">Verificação em duas etapas</h2>
      {error && <p role="alert">{error}</p>}
      {!status && !error && <p role="status">Consultando segurança da conta…</p>}
      {codes.length > 0 ? (
        <>
          <p role="status">2FA ativado. Todas as sessões foram encerradas.</p>
          <p>Guarde estes códigos em um lugar seguro agora. Cada um funciona uma vez e esta lista só aparece aqui.
            Ao trocar de autenticador, os códigos anteriores deixam de valer.</p>
          <ul className="space-y-1 break-all rounded-lg bg-[var(--surface-subtle)] p-4 font-mono">
            {codes.map((code, i) => <li key={i}>{code}</li>)}
          </ul>
          <Button type="button" onClick={() => window.location.replace("/login")}>Guardei os códigos. Entrar novamente</Button>
        </>
      ) : status && (
        <form key={setup ? "confirm" : "start"} onSubmit={submit} className="space-y-4">
          {setup ? (
            <>
              <p>Escaneie o QR no aplicativo autenticador ou digite a chave abaixo. Não compartilhe a chave. A configuração expira em 10 minutos.</p>
              <Image src={setup.qr} alt="QR para configurar o autenticador" width={240} height={240} unoptimized />
              <code className="block break-all">{setup.secret}</code>
              <label className="block">Código de seis dígitos do novo autenticador
                <Input name="code" required inputMode="numeric" pattern="[0-9]{6}" autoComplete="one-time-code" />
              </label>
              <p>Ao confirmar, todas as sessões serão encerradas. Guarde os códigos de recuperação antes de sair.</p>
              <Button type="submit" loading={busy}>Confirmar e gerar códigos</Button>
              <Button type="button" variant="outline" disabled={busy} onClick={() => { setError(""); setSetup(undefined); }}>Voltar</Button>
            </>
          ) : (
            <>
              <p>{status.enabled ? `Ativo. Restam ${status.remaining} códigos de recuperação.`
                : status.required ? "Ative o 2FA para liberar o painel administrativo."
                : "Adicione um código do aplicativo autenticador ao login com senha."}</p>
              {status.recovered && <p>Você usou um código de recuperação. Inicie a troca de autenticador em até 10 minutos após o login.</p>}
              <label className="block">Senha atual
                <Input name="password" type="password" required autoComplete="current-password" />
              </label>
              {status.enabled && !status.recovered && (
                <label className="block">Código atual do autenticador ou de recuperação
                  <Input name="code" type="password" required autoComplete="one-time-code" maxLength={64} />
                </label>
              )}
              <Button type="submit" loading={busy}>{status.enabled ? "Trocar autenticador" : "Configurar autenticador"}</Button>
            </>
          )}
        </form>
      )}
    </section>
  );
}
