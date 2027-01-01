"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Download, FileUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { downloadBackup, getBackupInventory, restoreBackup, type BackupInventory } from "@/lib/api";

const phrase = "RESTAURAR DADOS";
const totals = [
  ["projetos", "Projetos"], ["clientes", "Clientes"],
  ["ucs", "UCs distintas"], ["equipamentos", "Equipamentos e itens"],
] as const;

export function BackupData({ userId }: { userId: string }) {
  const [inventory, setInventory] = useState<BackupInventory>();
  const [refresh, setRefresh] = useState(0);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState<"json" | "csv" | "restore">();
  const [result, setResult] = useState<{ restore: boolean; error: boolean; text: string }>();
  const [confirmation, setConfirmation] = useState("");
  const [declared, setDeclared] = useState(false);

  useEffect(() => {
    let active = true;
    getBackupInventory(userId)
      .then((data) => { if (active) setInventory(data); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [userId, refresh]);

  function reload() {
    setInventory(undefined);
    setFailed(false);
    setRefresh((value) => value + 1);
  }

  async function submit(event: FormEvent<HTMLFormElement>, restore: boolean) {
    event.preventDefault();
    if (!inventory || busy || (restore && (!inventory.completo || !declared || confirmation !== phrase))) return;
    const form = event.currentTarget;
    const button = (event.nativeEvent as SubmitEvent).submitter;
    const format = button?.getAttribute("value") === "csv" ? "csv" : "json";
    const data = new FormData(form);
    const password = form.elements.namedItem("current_password") as HTMLInputElement;
    password.value = "";
    setBusy(restore ? "restore" : format);
    setResult(undefined);
    try {
      if (restore) {
        const file = data.get("file");
        if (!(file instanceof File) || !file.name.toLowerCase().endsWith(".json") || file.size > 4 * 1024 * 1024) {
          throw new Error("Escolha o JSON original de até 4 MiB.");
        }
        const r = await restoreBackup(userId, data);
        form.reset();
        setConfirmation("");
        setDeclared(false);
        setResult({ restore, error: false, text: `Restauração concluída. Campos preenchidos: ${r.campos}. Projetos recriados: ${r.projetos}. Itens repostos: ${r.itens}. Registros ignorados: ${r.ignorados}.` });
        reload();
      } else {
        await downloadBackup(userId, String(data.get("current_password")), format);
        setResult({ restore, error: false, text: "Download iniciado. Guarde a cópia em local seguro." });
      }
    } catch (err) {
      setResult({ restore, error: true, text: err instanceof Error ? err.message : "Não foi possível concluir a operação." });
    } finally {
      setBusy(undefined);
    }
  }

  const feedback = result && (
    <p role={result.error ? "alert" : "status"} className={result.error ? "text-[var(--danger)]" : "font-medium"}>
      {result.text}
    </p>
  );

  return (
    <section role="tabpanel" aria-labelledby="tab-perfil-backup" className="max-w-3xl space-y-5 text-sm leading-relaxed text-[var(--ink)]">
      <Card>
        <CardHeader><CardTitle>Inventário da conta</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          {failed ? <>
            <p role="alert">Não foi possível consultar o inventário.</p>
            <Button variant="outline" onClick={reload}>Tentar novamente</Button>
          </> : !inventory ? <p role="status">Consultando inventário…</p> : inventory.completo ? <>
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {totals.map(([key, label]) => (
                <div key={key} className="flex flex-col-reverse justify-end rounded-lg bg-[var(--surface-subtle)] p-3">
                  <dt className="text-xs text-[var(--ink-muted)]">{label}</dt>
                  <dd className="text-2xl font-semibold tabular-nums">{inventory[key]}</dd>
                </div>
              ))}
            </dl>
            <p>As UCs são contadas por distribuidora. Incluímos fichas próprias e itens do catálogo da empresa, até os arquivados. Dados anonimizados ficam de fora.</p>
          </> : <p>Você pode baixar seu nome e e-mail. Para proteger os dados de terceiros, o inventário da empresa e a restauração exigem uma conta de gestão sem outros usuários vinculados.</p>}
        </CardContent>
      </Card>

      {inventory && <Card>
        <CardHeader>
          <CardTitle>Exportar dados</CardTitle>
          <p>{inventory.completo
            ? "Guarde o JSON original para restaurar nesta conta. Use o CSV para consultar os dados em uma planilha. Os arquivos contêm dados pessoais de clientes."
            : "Escolha JSON ou CSV para consultar seus dados pessoais."}</p>
          <p>A cópia exclui senhas, anexos e arquivos editáveis de projetos.</p>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => submit(e, false)} className="space-y-2">
            <label htmlFor="backup-password">Senha atual para exportar</label>
            <div className="flex flex-wrap gap-3">
              <Input id="backup-password" className="min-w-0 sm:flex-1" name="current_password" type="password" autoComplete="current-password" required />
              {(["json", "csv"] as const).map((format) => (
                <Button key={format} type="submit" value={format} variant={format === "json" ? "navy" : "outline"} disabled={!!busy} loading={busy === format}>
                  <Download aria-hidden /> Baixar {format.toUpperCase()}
                </Button>
              ))}
            </div>
            {!result?.restore && feedback}
          </form>
        </CardContent>
      </Card>}

      {inventory?.completo && <Card>
        <CardHeader>
          <CardTitle>Restaurar dados</CardTitle>
          <p>Preenche contatos em branco e repõe itens ausentes do catálogo. Mantém os dados atuais e ignora clientes excluídos ou anonimizados.</p>
          <p>Projetos ausentes com cliente válido são recalculados como novos projetos e contam na quota. Direitos de extração, documentos e propostas ficam de fora. Revise os projetos antes de usá-los.</p>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => submit(e, true)} className="space-y-4">
            <label className="block">JSON original desta conta (até 4 MiB)
              <Input className="mt-1" type="file" name="file" required accept=".json,application/json"
                onChange={() => { setDeclared(false); setConfirmation(""); setResult(undefined); }} />
            </label>
            <label className="flex items-start gap-2">
              <input className="app-focus mt-1 size-4 shrink-0" type="checkbox" required checked={declared} onChange={(e) => setDeclared(e.target.checked)} />
              Declaro que tenho base legal para usar e compartilhar os dados dos clientes nestes projetos.
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label>Digite <strong>{phrase}</strong>
                <Input className="mt-1" name="confirmation" value={confirmation} onChange={(e) => setConfirmation(e.target.value)} autoComplete="off" required />
              </label>
              <label>Senha atual para restaurar
                <Input className="mt-1" type="password" name="current_password" required autoComplete="current-password" />
              </label>
            </div>
            <Button variant="navy" type="submit" disabled={!!busy || !declared || confirmation !== phrase} loading={busy === "restore"}>
              <FileUp aria-hidden /> Confirmar restauração
            </Button>
          </form>
        </CardContent>
      </Card>}
      {result?.restore && feedback}
    </section>
  );
}
