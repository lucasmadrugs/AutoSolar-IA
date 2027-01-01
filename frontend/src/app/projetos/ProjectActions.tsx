import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogBody, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ApiResponseError, duplicateProject } from "@/lib/api";
import { CRM_STAGES, type ProjectListItem } from "@/lib/types";

export function StageBoard({ projects, stage, onDuplicate }: {
  projects: ProjectListItem[];
  stage: string;
  onDuplicate: (project: ProjectListItem) => void;
}) {
  return (
    <div className="flex gap-3 overflow-x-auto pb-3" role="region" aria-label="Projetos por etapa" tabIndex={0}>
      {CRM_STAGES.filter((name) => !stage || name === stage).map((name) => {
        const items = projects.filter((project) => project.crm_etapa === name);
        return (
          <section key={name} className="w-72 max-w-full shrink-0 space-y-3 rounded-xl bg-[var(--surface-subtle)] p-3">
            <h2 className="font-semibold text-[var(--ink)]">{name} ({items.length})</h2>
            {!items.length && <p className="text-sm text-[var(--ink-muted)]">Sem projetos nesta etapa.</p>}
            {items.map((item) => (
              <article key={item.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3">
                <Link href={`/projetos/${item.id}`} className="block break-words text-sm font-semibold text-[var(--link)]">
                  {item.client_name || "Cliente a preencher"} · {item.code}
                </Link>
                <p className="my-2 text-sm text-[var(--ink-muted)]">
                  {item.utility_company}{item.status === "rascunho" && " · Rascunho"}
                </p>
                <Button variant="outline" aria-label={`Duplicar projeto ou cliente de ${item.code}`} onClick={() => onDuplicate(item)}>
                  Duplicar
                </Button>
              </article>
            ))}
          </section>
        );
      })}
    </div>
  );
}

export function DuplicateDialog({ source, onClose }: { source: ProjectListItem; onClose: () => void }) {
  const router = useRouter();
  const [mode, setMode] = useState<"project" | "client">("project");
  const [name, setName] = useState("");
  const [average, setAverage] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (busy || !confirmed || name.trim().length < 2) return;
    setBusy(true);
    setError("");
    try {
      const draft = await duplicateProject(source.id, {
        mode, client_name: name.trim(), confirmed,
        average_consumption_kwh: average ? Number(average) : undefined,
      });
      router.push(`/projetos/${draft.id}`);
    } catch (cause) {
      setBusy(false);
      setError(cause instanceof ApiResponseError && cause.status === 429
        ? "Limite de projetos atingido. Solicite liberação à administração."
        : "Não foi possível criar o rascunho. Confira o cadastro e os equipamentos de origem.");
    }
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open && !busy) onClose(); }} labelledBy="duplicate-title">
      <DialogHeader onClose={busy ? undefined : onClose}>
        <DialogTitle id="duplicate-title">Duplicar a partir de {source.code}</DialogTitle>
      </DialogHeader>
      <form onSubmit={submit} className="flex min-h-0 flex-col">
        <DialogBody className="space-y-4 text-sm">
          <label className="block">O que reaproveitar?
            <Select value={mode} onChange={(event) => setMode(event.target.value === "client" ? "client" : "project")}>
              <option value="project">Duplicar projeto</option>
              <option value="client">Duplicar cliente</option>
            </Select>
          </label>
          <p>{mode === "project"
            ? "Reaproveita o perfil elétrico e a seleção de módulos e inversores. Revise o dimensionamento e os preços."
            : "Reaproveita concessionária, ligação, classe, tensão e tarifa. O consumo informado orienta um novo dimensionamento."}</p>
          <p>O rascunho terá um cliente independente. Dados pessoais da origem, UC, endereço, documentos, assinaturas e direitos de extração ficam de fora.</p>
          <label className="block">Nome do novo cliente
            <Input required autoComplete="off" minLength={2} maxLength={200} value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <label className="block">Consumo médio estimado (kWh/mês){mode === "project" && " · opcional"}
            <Input type="number" required={mode === "client"} min="0.01" max="500000" step="0.01" value={average} onChange={(e) => setAverage(e.target.value)} />
          </label>
          <Checkbox checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)}
            label="Declaro que tenho base legal para usar e compartilhar os dados deste cliente neste projeto." />
          {error && <p role="alert" className="text-[var(--danger-text)]">{error}</p>}
        </DialogBody>
        <DialogFooter>
          <Button type="button" variant="outline" disabled={busy} onClick={onClose}>Cancelar</Button>
          <Button type="submit" loading={busy} disabled={!confirmed || name.trim().length < 2 || busy}>Criar rascunho</Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}
