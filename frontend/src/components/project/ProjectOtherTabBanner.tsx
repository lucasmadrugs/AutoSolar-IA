"use client";

import React from "react";
import { RefreshCw, Layers } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { OtherTabNotice } from "@/hooks/useProjectAutosave";

interface ProjectOtherTabBannerProps {
  notice: OtherTabNotice;
  onReload: () => void;
}

const SECTION_LABEL: Record<string, string> = {
  cliente_uc: "Cliente e UC",
  equipamentos: "Equipamentos",
  rt_art: "RT e ART/TRT",
  documentos_concessionaria: "Documentos da concessionária",
  diagramas: "Diagramas",
  proposta: "Proposta",
  revisao_final: "Revisão final",
  visao_geral: "Visão geral / CRM",
};

export function ProjectOtherTabBanner({ notice, onReload }: ProjectOtherTabBannerProps) {
  const sectionLabel = SECTION_LABEL[notice.section] || notice.section;
  return (
    <div
      id="project-other-tab-banner"
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] px-4 py-3 text-sm text-[var(--warning-text)]"
    >
      <div className="flex min-w-0 items-start gap-2.5">
        <Layers className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning-icon)]" aria-hidden="true" />
        <div className="min-w-0">
          <p className="font-semibold">
            Este projeto foi alterado em outra aba (versão {notice.versao} · {sectionLabel}).
          </p>
          <p className="text-xs text-[var(--warning-text)]/90">
            O salvamento automático foi pausado nesta aba para evitar sobrescrever dados mais recentes.
          </p>
        </div>
      </div>
      <Button
        id="btn-reload-other-tab"
        type="button"
        variant="navy"
        size="sm"
        className="min-h-11 sm:min-h-9"
        onClick={onReload}
      >
        <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
        Recarregar versão atual
      </Button>
    </div>
  );
}
