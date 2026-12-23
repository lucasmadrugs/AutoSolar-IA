"use client";

import { useEffect, useState } from "react";
import { Mail } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { StatusAlert } from "@/components/ui/status-alert";
import { marketingPreference } from "@/lib/api";

export function MarketingPreference() {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState<{ type: "info" | "success" | "error"; text: string } | null>(
    null,
  );

  useEffect(() => {
    let active = true;
    marketingPreference()
      .then((value) => {
        if (active) setEnabled(value);
      })
      .catch(() => {
        if (active) {
          setStatus({
            type: "error",
            text: "Não foi possível consultar sua preferência. Recarregue a página.",
          });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function update(value: boolean) {
    setSaving(true);
    setStatus(null);
    try {
      setEnabled(await marketingPreference(value));
      setStatus({
        type: "success",
        text: value ? "Autorização registrada." : "Autorização revogada.",
      });
    } catch {
      setStatus({
        type: "error",
        text: "Não foi possível confirmar a alteração. Recarregue a página e tente novamente.",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <CardHeader className="border-b border-[var(--border)] pb-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-control)] bg-[var(--navy-950)] text-[var(--amber-500)]">
            <Mail className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <CardTitle className="font-sans text-base">Comunicações por e-mail</CardTitle>
            <CardDescription className="text-xs">
              Gerencie o recebimento opcional de novidades e ofertas da plataforma.
            </CardDescription>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 p-5">
        <Checkbox
          checked={enabled === true}
          disabled={enabled === null || saving}
          onChange={(e) => update(e.target.checked)}
          label="Quero receber novidades e ofertas por e-mail (opcional)."
          description="Desmarque para cancelar a qualquer momento. A alteração é salva automaticamente."
        />

        {status?.type === "error" ? (
          <StatusAlert
            severity="blocking"
            severityLabel="Erro"
            title="Não foi possível atualizar preferência"
            description={status.text}
          />
        ) : status?.type === "success" ? (
          <StatusAlert
            severity="success"
            severityLabel="Salvo"
            title={status.text}
          />
        ) : (
          <p role="status" className="text-xs text-[var(--ink-muted)]">
            {saving
              ? "Salvando preferência…"
              : enabled === null
                ? "Consultando preferência atual…"
                : "Preferência sincronizada com sua conta."}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
