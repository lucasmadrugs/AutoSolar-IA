"use client";

import React from "react";
import { AlertOctagon, ArrowUpRight, CheckCircle2, Info, ShieldAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ComplianceCheckItem, EtapaDestinoId } from "@/lib/types";
import { groupAuditChecklist } from "@/lib/auditBuckets";
import { cn } from "@/lib/utils";

export { groupAuditChecklist, resolveAuditBucket } from "@/lib/auditBuckets";

interface AdvancedAuditSectionProps {
  items: ComplianceCheckItem[];
  onNavigate?: (etapa: EtapaDestinoId, subetapa?: string | null, field?: string | null) => void;
}

export function AdvancedAuditSection({ items, onNavigate }: AdvancedAuditSectionProps) {
  const groups = groupAuditChecklist(items);

  return (
    <Card className="border-[var(--line)]">
      <CardHeader className="border-b border-[var(--border)] pb-3">
        <CardTitle className="font-sans text-base">Auditoria de Conformidade (somente leitura)</CardTitle>
        <CardDescription className="text-xs">
          Classificação separada em bloqueio de exportação, bloqueio de protocolo, confirmação do RT e informação.
          Para alterar qualquer dado, use o link para editar na origem.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 p-4 sm:p-5">
        {groups.map((group) => {
          const isExportBlock = group.bucket === "bloqueia_exportacao";
          const isProtocolBlock = group.bucket === "bloqueia_protocolo";
          const isRt = group.bucket === "confirmacao_rt";

          const Icon = isExportBlock
            ? AlertOctagon
            : isProtocolBlock
              ? ShieldAlert
              : isRt
                ? Info
                : CheckCircle2;

          return (
            <section
              key={group.bucket}
              data-audit-bucket={group.bucket}
              className="space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] pb-1.5">
                <div className="flex items-center gap-2">
                  <Icon
                    className={cn(
                      "h-4 w-4",
                      isExportBlock || isProtocolBlock
                        ? "text-[var(--danger-text)]"
                        : isRt
                          ? "text-[var(--warning)]"
                          : "text-[var(--success-text)]",
                    )}
                    aria-hidden="true"
                  />
                  <h3 className="text-xs font-bold text-[var(--ink)]">{group.label}</h3>
                  <Badge
                    variant={
                      group.items.length === 0
                        ? "outline"
                        : isExportBlock || isProtocolBlock
                          ? "destructive"
                          : isRt
                            ? "amber"
                            : "emerald"
                    }
                    className="font-mono text-[10px]"
                  >
                    {group.items.length}
                  </Badge>
                </div>
                <p className="text-[11px] text-[var(--ink-muted)]">{group.description}</p>
              </div>

              {group.items.length === 0 ? (
                <p className="text-[11px] text-[var(--ink-muted)] pl-6">Nenhum item nesta categoria.</p>
              ) : (
                <ul className="space-y-2">
                  {group.items.map((item) => (
                    <li
                      key={`${group.bucket}-${item.code}`}
                      className={cn(
                        "flex flex-col gap-2.5 rounded-[var(--radius-sheet)] border p-3 sm:flex-row sm:items-start sm:justify-between",
                        isExportBlock || isProtocolBlock
                          ? "border-[var(--danger)] border-dashed bg-[var(--danger-bg)]/70"
                          : isRt
                            ? "border-[var(--warning-border)] bg-[var(--warning-bg)]/50"
                            : "border-[var(--border)] bg-[var(--surface-subtle)]",
                      )}
                    >
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-[10px] font-semibold uppercase tracking-wide text-[var(--ink-muted)]">
                            {item.code}
                          </span>
                          <p className="text-xs font-bold text-[var(--ink)]">{item.title}</p>
                        </div>
                        <p className="text-xs text-[var(--ink)]/90">{item.detail}</p>
                        {item.recommendation && (
                          <p className="text-[11px] text-[var(--ink-muted)]">{item.recommendation}</p>
                        )}
                      </div>
                      {item.target_etapa && onNavigate && item.action_label && (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            onNavigate(
                              item.target_etapa!,
                              item.target_subetapa ?? null,
                              item.target_field ?? null,
                            )
                          }
                          className="shrink-0 min-h-9 gap-1 text-xs"
                        >
                          {item.action_label}
                          <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </CardContent>
    </Card>
  );
}
