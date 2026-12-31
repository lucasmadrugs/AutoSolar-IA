"use client";

import { useEffect } from "react";
import { catchError, type ErrorInfo } from "next/error";

function failureType(error: unknown) {
  const message = error instanceof Error ? error.message : typeof error === "string" ? error : "";
  if (
    (error instanceof Error && error.name === "ChunkLoadError") ||
    /ChunkLoadError|loading (?:css )?chunk .+ failed|failed to load chunk|failed to fetch dynamically imported module|importing a module script failed/i.test(
      message,
    )
  )
    return "CHUNK_LOAD";
  return error instanceof TypeError ? "RENDER_TYPE" : "RENDER";
}

type RecoveryProps = Pick<ErrorInfo, "error" | "retry"> & { onBack?: () => void };

export function ProjectRecovery({ error, retry, onBack }: RecoveryProps) {
  const code = failureType(error);
  const scope = onBack ? "rt_art" : "projeto";
  useEffect(() => {
    // Diagnóstico local de categorias fixas, sem URL, mensagem, stack ou identificadores.
    window.performance?.mark?.(`autosolar:${scope}:${code}`);
  }, [scope, code]);

  const Heading = onBack ? "h2" : "h1";
  return (
    <section role="alert" className="surface-sheet mx-auto max-w-2xl space-y-4 p-6 text-sm text-[var(--ink)]">
      <Heading className="text-lg font-bold">
        {onBack ? "Não foi possível abrir a etapa RT" : "Não foi possível abrir o projeto"}
      </Heading>
      <p>Os dados salvos do projeto não foram apagados.</p>
      <p>
        {code === "CHUNK_LOAD"
          ? "Uma parte da página não carregou. Recarregue a página uma vez. Se o problema continuar, volte e abra o projeto mais tarde."
          : "Tente novamente. Se o problema continuar, volte para outra etapa e tente mais tarde."}
      </p>
      <div className="flex flex-wrap items-center gap-4">
        <button
          type="button"
          className="app-focus min-h-11 rounded-lg bg-[var(--navy-950)] px-4 py-3 font-semibold text-white"
          onClick={retry}
        >
          Tentar novamente
        </button>
        {onBack ? (
          <button type="button" className="app-focus inline-flex min-h-11 items-center px-2 underline" onClick={onBack}>
            Voltar para Equipamentos
          </button>
        ) : (
          <a className="app-focus inline-flex min-h-11 items-center px-2 underline" href="?tab=visao_geral">
            Voltar à visão geral
          </a>
        )}
      </div>
    </section>
  );
}

export const RtBoundary = catchError(({ onBack }: { onBack: () => void }, { error, retry }: ErrorInfo) => (
  <ProjectRecovery error={error} retry={retry} onBack={onBack} />
));
