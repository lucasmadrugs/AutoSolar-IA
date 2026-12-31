"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Gift, ShieldCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { StatusAlert } from "@/components/ui/status-alert";
import { designateFreeProject } from "@/lib/api";
import type { EtapaFluxoId, ProjectEntitlementStatus } from "@/lib/types";

const TECH_EXTRACTION_STEPS = new Set<EtapaFluxoId>([
  "diagramas",
  "dossie",
  "documentos_concessionaria",
]);

export function ProjectEntitlementBanner({
  projectId,
  activeEtapa,
  entitlement,
  onEntitlementUpdated,
  onGoToClientStep,
}: {
  projectId: string;
  activeEtapa: EtapaFluxoId;
  entitlement: ProjectEntitlementStatus | null;
  onEntitlementUpdated: (next: ProjectEntitlementStatus) => void;
  onGoToClientStep: () => void;
}) {
  const [designating, setDesignating] = useState(false);
  const [designateError, setDesignateError] = useState("");
  const statusRef = useRef<HTMLDivElement | null>(null);
  const shouldFocusStatusRef = useRef(false);

  useEffect(() => {
    if (shouldFocusStatusRef.current && entitlement?.is_designated_project) {
      shouldFocusStatusRef.current = false;
      statusRef.current?.focus();
    }
  }, [entitlement?.is_designated_project]);

  if (!entitlement) return null;

  const isTechStep = TECH_EXTRACTION_STEPS.has(activeEtapa);
  const showBlocked =
    entitlement.blocked_code === "ACCOUNT_SUSPENDED" ||
    entitlement.blocked_code === "IDENTITY_DRIFT_BLOCKED" ||
    ((entitlement.blocked_code === "CNPJ_REQUIRED" ||
      entitlement.blocked_code === "CNPJ_DIVERGENT" ||
      entitlement.blocked_code === "CNPJ_INVALID") &&
      isTechStep) ||
    (entitlement.blocked_code === "IDENTITY_INCOMPLETE" && isTechStep) ||
    (entitlement.blocked_code === "FREE_QUOTA_EXHAUSTED" && isTechStep);

  async function handleDesignate() {
    setDesignating(true);
    setDesignateError("");
    try {
      const res = await designateFreeProject(projectId);
      shouldFocusStatusRef.current = Boolean(res.entitlement.is_designated_project);
      onEntitlementUpdated(res.entitlement);
    } catch (err) {
      shouldFocusStatusRef.current = false;
      setDesignateError(
        err instanceof Error ? err.message : "Não foi possível indicar este projeto como grátis.",
      );
    } finally {
      setDesignating(false);
    }
  }

  return (
    <div className="space-y-3">
      {showBlocked && entitlement.blocked_message && (
        <StatusAlert
          severity={
            entitlement.blocked_code === "FREE_QUOTA_EXHAUSTED" ||
            entitlement.blocked_code === "IDENTITY_INCOMPLETE"
              ? "warning"
              : "blocking"
          }
          severityLabel={
            entitlement.blocked_code === "ACCOUNT_SUSPENDED"
              ? "Suspenso"
              : entitlement.blocked_code === "IDENTITY_DRIFT_BLOCKED"
                ? "Identidade alterada"
                : entitlement.blocked_code === "IDENTITY_INCOMPLETE"
                  ? "Dados pendentes"
                  : entitlement.blocked_code?.startsWith("CNPJ_")
                    ? "CNPJ pendente"
                    : "Direito utilizado"
          }
          title={
            entitlement.blocked_code === "ACCOUNT_SUSPENDED"
              ? "Extração de arquivos suspensa"
              : entitlement.blocked_code === "IDENTITY_DRIFT_BLOCKED"
                ? "Este projeto já está vinculado a outra instalação"
                : entitlement.blocked_code === "IDENTITY_INCOMPLETE"
                  ? "Complete UC e titular para usar o projeto grátis"
                  : entitlement.blocked_code === "CNPJ_DIVERGENT"
                    ? "CNPJ divergente entre cadastro e perfil técnico"
                    : entitlement.blocked_code === "CNPJ_INVALID"
                      ? "CNPJ da integradora inválido"
                      : entitlement.blocked_code === "CNPJ_REQUIRED"
                        ? "Cadastre o CNPJ da integradora"
                        : "Projeto grátis deste CNPJ já utilizado"
          }
          description={entitlement.blocked_message}
          action={
            entitlement.blocked_code?.startsWith("CNPJ_") ? (
              <Link
                href="/perfil"
                className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:bg-[var(--surface-subtle)] sm:min-h-9"
              >
                Abrir perfil da empresa
              </Link>
            ) : entitlement.blocked_code === "IDENTITY_INCOMPLETE" ? (
              <Button type="button" size="sm" variant="outline" className="min-h-11 sm:min-h-9" onClick={onGoToClientStep}>
                Ir para Cliente e UC
              </Button>
            ) : undefined
          }
        />
      )}

      {isTechStep && entitlement.can_designate_here && (
        <div
          ref={statusRef}
          tabIndex={-1}
          role="status"
          aria-live="polite"
          className="app-focus flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-chrome-sm)] border border-[var(--amber-500)]/35 bg-[var(--amber-bg)]/60 px-4 py-2.5 text-xs text-[var(--ink)]"
        >
          <div className="flex min-w-0 items-center gap-2">
            {entitlement.is_designated_project ? (
              <ShieldCheck className="h-4 w-4 shrink-0 text-[var(--amber-700)]" aria-hidden="true" />
            ) : (
              <Gift className="h-4 w-4 shrink-0 text-[var(--amber-700)]" aria-hidden="true" />
            )}
            <span className="min-w-0">
              {entitlement.is_designated_project
                ? "Este projeto está indicado como seu projeto grátis (diagramas e documentos em PDF; DXF, Excel do memorial e arquivos editáveis nos projetos pagos ou concessão do suporte). Você ainda pode trocar antes de baixar o primeiro PDF."
                : entitlement.designated_project_id
                  ? "Seu CNPJ tem projeto grátis disponível indicado em outro projeto ainda não extraído (diagramas e documentos em PDF; DXF, Excel do memorial e arquivos editáveis nos projetos pagos ou concessão do suporte). Você pode trocar para este projeto."
                  : "Seu CNPJ tem um projeto grátis disponível: diagramas e documentos em PDF; DXF, Excel do memorial e arquivos editáveis nos projetos pagos ou concessão do suporte."}
            </span>
          </div>
          {!entitlement.is_designated_project && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center sm:min-h-9 sm:py-1.5"
              loading={designating}
              onClick={() => void handleDesignate()}
            >
              Indicar este projeto como o grátis
            </Button>
          )}
        </div>
      )}

      {designateError && (
        <StatusAlert
          severity="blocking"
          severityLabel="Erro"
          title="Não foi possível indicar o projeto"
          description={designateError}
        />
      )}
    </div>
  );
}
