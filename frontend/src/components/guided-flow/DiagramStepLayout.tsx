"use client";

import type { ReactNode } from "react";
import { Card, CardContent } from "@/components/ui/card";
import type { ManifestoModulo } from "@/lib/types";

interface DiagramStepLayoutProps {
  previewSlot: ReactNode;
  normCardSlot: ReactNode;
  footerSlot: ReactNode;
}

export function DiagramStepLayout({
  previewSlot,
  normCardSlot,
  footerSlot,
}: DiagramStepLayoutProps) {
  return (
    <div className="space-y-5">
      {previewSlot}
      {normCardSlot}
      {footerSlot}
    </div>
  );
}

interface DiagramNormCardsProps {
  manifesto: Pick<ManifestoModulo, "identidade" | "diagramas">;
}

export function DiagramNormCards({ manifesto }: DiagramNormCardsProps) {
  return (
    <section aria-label="Requisitos normativos do diagrama" data-testid="diagram-norm-cards">
      <Card>
        <CardContent className="grid grid-cols-1 gap-4 p-4 text-xs md:grid-cols-3 md:divide-x md:divide-[var(--border)]">
          <div>
            <h3 className="font-semibold text-[var(--ink-muted)]">
              Diagramas exigidos ({manifesto.identidade.grupo})
            </h3>
            <p className="mt-1 font-semibold text-[var(--ink)]">
              {manifesto.diagramas.tipos_exigidos.join(" · ")}
            </p>
          </div>
          <div className="md:pl-4">
            <h3 className="font-semibold text-[var(--ink-muted)]">Placa de advertência</h3>
            <p className="mt-1 text-[var(--ink)]">
              {manifesto.diagramas.placa_advertencia.dimensoes_mm ? (
                <span className="font-mono">
                  {manifesto.diagramas.placa_advertencia.dimensoes_mm}
                </span>
              ) : null}
              {manifesto.diagramas.placa_advertencia.dimensoes_mm ? " · " : ""}
              {manifesto.diagramas.placa_advertencia.texto} (
              <span className="font-mono">
                {manifesto.diagramas.placa_advertencia.norma_ref}
              </span>
              )
            </p>
          </div>
          <div className="md:pl-4">
            <h3 className="font-semibold text-[var(--ink-muted)]">Regras gráficas</h3>
            <p className="mt-1 text-[var(--ink)]">
              {manifesto.diagramas.regras_graficas[0] ||
                "Padrão técnico conforme norma da distribuidora."}
            </p>
          </div>
        </CardContent>
      </Card>
    </section>
  );
}
