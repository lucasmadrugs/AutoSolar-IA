"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Check, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { getProjectGuidedFlow } from "@/lib/api";
import type { AuthUserInfo, DashboardSummary, GuidedFlowResponse } from "@/lib/types";
import { steps } from "./firstSteps";

const memory = new Set<string>();

function remember(key: string) {
  memory.add(key);
  try {
    localStorage.setItem(key, "1");
  } catch {
    // A navegação continua mesmo quando o navegador proíbe armazenamento.
  }
}

function useVisible(key: string, once: boolean) {
  const [visibleKey, setVisibleKey] = useState("");
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      if (memory.has(key)) return;
      try {
        if (localStorage.getItem(key)) return;
      } catch {
        // Usar apenas a memória da aba.
      }
      setVisibleKey(key);
      if (once) remember(key);
    });
    return () => cancelAnimationFrame(frame);
  }, [key, once]);

  function dismiss(focusId: string) {
    remember(key);
    setVisibleKey("");
    document.getElementById(focusId)?.focus();
  }
  return { visible: visibleKey === key, dismiss };
}

export function BetaWelcome({ user, ready }: { user: AuthUserInfo; ready: boolean }) {
  const { visible, dismiss } = useVisible(`beta:welcome:${user.usuario_id}`, true);
  if (!visible) return null;
  return (
    <section aria-labelledby="beta-welcome" className="surface-sheet space-y-3 p-5 text-[var(--ink)]">
      <h2 id="beta-welcome" className="text-xl font-bold">Boas-vindas ao beta do AutoSolar IA</h2>
      <p className="max-w-3xl text-sm leading-relaxed">
        Da fatura ao dossiê, você dimensiona o sistema e reúne os documentos do projeto.
        O primeiro projeto é grátis, somente em PDF, com a identidade do projeto travada.
      </p>
      <p className="max-w-3xl text-sm leading-relaxed">
        Fora do escopo validado, o resultado é um estudo. A emissão da ART ou TRT oficial e o
        protocolo na concessionária ficam com o integrador. A aprovação depende da concessionária.
      </p>
      <div className="flex flex-wrap gap-2">
        {ready ? (
          <Button className="transition-none" asChild variant="outline"><Link href="/projetos/novo">Criar primeiro projeto</Link></Button>
        ) : (
          <Button className="transition-none" type="button" variant="outline" onClick={() => dismiss("profile-start")}>
            Começar pelo Perfil Técnico
          </Button>
        )}
        <Button className="transition-none" type="button" variant="ghost" onClick={() => dismiss(ready ? "cta-dashboard-novo-projeto" : "profile-start")}>
          Dispensar boas-vindas
        </Button>
      </div>
    </section>
  );
}

const labels = ["Criar projeto", "Escolher concessionária do recorte", "Completar UC e equipamentos", "Gerar dossiê"];

export function BetaChecklist({ user, summary }: { user: AuthUserInfo; summary: DashboardSummary }) {
  const { visible, dismiss } = useVisible(`beta:steps:${user.usuario_id}`, false);
  // O resumo traz os projetos em ordem decrescente. Nunca substituir o primeiro por um mais recente.
  const first = summary.recent_projects.at(-1) ?? null;
  const available = summary.total_projects === summary.recent_projects.length && !first?.anonimizado_lgpd;
  const [flow, setFlow] = useState<GuidedFlowResponse | null>(null);

  useEffect(() => {
    if (!visible || !available || !first) return;
    let active = true;
    getProjectGuidedFlow(first.id)
      .then(data => { if (active) setFlow(data); })
      .catch(() => { if (active) setFlow(null); });
    return () => { active = false; };
  }, [available, first, visible]);

  const done = steps(first, flow);
  if (!visible || !available || !done || done.every(Boolean)) return null;
  return (
    <section aria-labelledby="beta-steps" className="surface-sheet p-5 text-[var(--ink)]">
      <div className="flex flex-wrap items-center justify-between gap-x-3">
        <h2 id="beta-steps" className="text-lg font-bold">Primeiros passos{first && ` · ${first.code}`}</h2>
        <Button className="transition-none" type="button" variant="ghost" onClick={() => dismiss("cta-dashboard-novo-projeto")}>
          Dispensar checklist
        </Button>
      </div>
      <ol className="my-3 grid gap-3 text-sm sm:grid-cols-2 xl:grid-cols-4">
        {labels.map((label, i) => (
          <li key={label} className="flex items-center gap-2">
            <span aria-hidden="true" className="grid size-7 shrink-0 place-items-center rounded-full border border-current font-mono">
              {done[i] ? <Check size={16} /> : i + 1}
            </span>
            <span><span className="sr-only">{done[i] ? "Concluído. " : "Pendente. "}</span>{label}</span>
          </li>
        ))}
      </ol>
      {first && !done[1] && (
        <p className="text-sm">Confira a distribuidora da fatura. Fora do recorte, o projeto segue como estudo.</p>
      )}
      {first && <Link href={`/projetos/${first.id}`}
        className="app-focus inline-flex min-h-11 items-center gap-2 text-sm font-semibold underline underline-offset-4">
        Continuar primeiro projeto <ArrowRight size={16} aria-hidden="true" />
      </Link>}
    </section>
  );
}
