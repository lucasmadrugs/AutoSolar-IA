"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Download } from "lucide-react";
import { landingConfig } from "@/components/landing/landingConfig";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { getRightsScope, exerciseRight, type RightsScope } from "@/lib/api";

// Marcadores de revisão do item 87. Não são regras de expurgo.
const PENDENTE_ADVOGADO = "Prazo em revisão";
const retention = [
  ["Conta", "Apagamos os dados de acesso e substituímos a identificação. Ficam referências internas para os recibos.", PENDENTE_ADVOGADO],
  ["Projetos e arquivos", "Ao encerrar a empresa individual, removemos os projetos, clientes e arquivos privados. Em equipe, o acervo continua com a empresa.", PENDENTE_ADVOGADO],
  ["Aceites", "Mantemos os recibos com data, versão, identificadores e contexto de acesso para conferir escolhas e analisar contestações.", PENDENTE_ADVOGADO],
  ["Antifraude", "Preservamos o histórico de uso e concessão de benefícios para evitar uso duplicado.", PENDENTE_ADVOGADO],
  ["Registros de acesso", "Removemos as sessões e a auditoria da conta. Contadores de segurança e registros de infraestrutura podem permanecer.", PENDENTE_ADVOGADO],
  ["Backups", "Cópias anteriores podem conter dados até o descarte. A exclusão deve ser reaplicada antes de reabrir uma cópia restaurada.", PENDENTE_ADVOGADO],
];

export function PrivacyRights({ userId }: { userId: string }) {
  const [scope, setScope] = useState<RightsScope>();
  const [busy, setBusy] = useState<"export" | "delete" | null>(null);
  const [phrase, setPhrase] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const exportPassword = useRef<HTMLInputElement>(null);
  const deletePassword = useRef<HTMLInputElement>(null);
  const individual = scope === "company";
  const required = individual ? "EXCLUIR CONTA E PROJETOS" : "EXCLUIR MINHA CONTA";
  const channel = landingConfig.emailPrivacidade;

  useEffect(() => {
    let active = true;
    getRightsScope(userId)
      .then((value) => { if (active) setScope(value); })
      .catch(() => { if (active) setError("Não foi possível conferir a conta. Recarregue a página."); });
    return () => { active = false; };
  }, [userId]);

  async function submit(event: FormEvent, action: "export" | "delete") {
    event.preventDefault();
    const deleting = action === "delete";
    const input = deleting ? deletePassword.current : exportPassword.current;
    if (!input?.value || !scope || busy || (deleting && (scope === "review" || phrase !== required))) return;
    setBusy(action);
    setError("");
    setMessage("");
    const password = input.value;
    input.value = "";
    try {
      await exerciseRight(userId, password, deleting ? phrase : undefined);
      if (deleting) {
        window.location.replace("/login");
      } else {
        setMessage("Download iniciado. Guarde o arquivo em local seguro.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível confirmar a operação.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <section className="max-w-3xl space-y-5 text-sm leading-relaxed text-[var(--ink)]">
      <Card>
        <CardHeader>
          <CardTitle>Seus dados</CardTitle>
          <p>O ZIP reúne cadastro, escolhas e aceites em JSON. Na empresa individual, inclui também um resumo técnico dos projetos e imagens do perfil que conseguimos atribuir a você.</p>
          <p>Para proteger terceiros, faturas, documentos de clientes e arquivos compartilhados ficam de fora. Geramos a cópia na hora e não guardamos um link para download.</p>
        </CardHeader>
        {scope && <CardContent>
          <form onSubmit={(e) => submit(e, "export")} className="space-y-2">
            <label htmlFor="rights-password">Senha atual</label>
            <div className="flex flex-wrap gap-3">
              <Input className="min-w-0 sm:flex-1" id="rights-password" type="password" autoComplete="current-password" required ref={exportPassword} />
              <Button type="submit" variant="navy" loading={busy === "export"} disabled={!!busy}>
                <Download aria-hidden /> Baixar meus dados
              </Button>
            </div>
          </form>
          {message && <p role="status" className="mt-3">{message}</p>}
        </CardContent>}
      </Card>

      <Card>
        <CardHeader><CardTitle>O que acontece após a exclusão</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <dl className="divide-y divide-[var(--border)]">
            {retention.map(([name, description, term]) => (
              <div key={name} className="grid gap-1 py-3 sm:grid-cols-[10rem_1fr]">
                <dt className="font-semibold">{name}<span className="block text-xs font-normal text-[var(--ink-muted)]">{term}</span></dt><dd>{description}</dd>
              </div>
            ))}
          </dl>
          <p>Consulte também a{" "}
            <a href={landingConfig.privacidade} className="underline">Política de Privacidade</a>.</p>
          <p>{channel
            ? <>Para corrigir dados ou pedir uma revisão, escreva para <a className="break-all underline" href={`mailto:${channel}`}>{channel}</a>.</>
            : "O canal de privacidade para correções e pedidos de revisão ainda aguarda confirmação."}</p>
        </CardContent>
      </Card>

      {scope === "review" && <p>Esta conta tem vínculos que exigem revisão pelo canal de privacidade antes da exclusão.</p>}
      {(scope === "company" || scope === "personal") && (
        <details className="surface-sheet p-5" onToggle={(e) => {
          if (!e.currentTarget.open) {
            if (deletePassword.current) deletePassword.current.value = "";
            setPhrase("");
          }
        }}>
          <summary className="cursor-pointer font-semibold text-[var(--danger-text)]">Excluir minha conta</summary>
          <form className="mt-4 space-y-3" onSubmit={(e) => submit(e, "delete")}>
            <p>{individual
              ? "Você é a única pessoa desta empresa. A exclusão encerra a empresa e apaga também seus projetos, clientes e arquivos privados."
              : "A exclusão encerra seu acesso. Os projetos e arquivos compartilhados continuam com a equipe."} Esta ação é irreversível. Baixe sua cópia antes de continuar.</p>
            <label className="block" htmlFor="delete-password">Senha para exclusão</label>
            <Input id="delete-password" type="password" autoComplete="current-password" required ref={deletePassword} />
            <p id="required-phrase">Digite <strong>{required}</strong> para continuar.</p>
            <label className="block" htmlFor="rights-confirmation">Frase de confirmação</label>
            <Input id="rights-confirmation" aria-describedby="required-phrase" autoComplete="off"
              value={phrase} required onChange={(e) => setPhrase(e.target.value)} />
            <Button variant="destructive" type="submit" disabled={!!busy || phrase !== required} loading={busy === "delete"}>
              Confirmar exclusão
            </Button>
          </form>
        </details>
      )}
      {error && <p role="alert" className="text-[var(--danger-text)]">{error}</p>}
    </section>
  );
}
