"use client";

import React from "react";
import { AlertTriangle, BookOpen, ExternalLink, Info, ShieldAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { PlacaAdvertenciaGuia } from "@/lib/types";

interface PlacaAdvertenciaPreviewProps {
  placa: PlacaAdvertenciaGuia;
}

function WarningPlateSvg({ placa }: PlacaAdvertenciaPreviewProps) {
  const lines = placa.texto_linhas.filter((l) => l.trim().length > 0);
  const headerLine = lines[0] ?? "CUIDADO";
  const bodyLines = lines.slice(1);
  const isSquare = placa.modelo_visual === "cpfl_quadrada_13x13";

  if (isSquare) {
    return (
      <svg
        role="img"
        viewBox="0 0 240 240"
        className="h-auto w-full max-w-[220px] drop-shadow-sm"
      >
        <title>{`${placa.titulo} — ${placa.dimensoes}`}</title>
        {/* Placa física mantém amarelo/preto reais nos dois temas */}
        <rect
          x="6"
          y="6"
          width="228"
          height="228"
          rx="16"
          fill="#FACC15"
          stroke="#111827"
          strokeWidth="6"
        />
        <rect x="16" y="16" width="208" height="58" rx="8" fill="#111827" />
        {/* Rebites ilustrativos nos cantos */}
        <circle cx="24" cy="24" r="4" fill="#6B7280" stroke="#111827" strokeWidth="1" />
        <circle cx="216" cy="24" r="4" fill="#6B7280" stroke="#111827" strokeWidth="1" />
        <circle cx="24" cy="216" r="4" fill="#6B7280" stroke="#111827" strokeWidth="1" />
        <circle cx="216" cy="216" r="4" fill="#6B7280" stroke="#111827" strokeWidth="1" />
        <text
          x="120"
          y="55"
          textAnchor="middle"
          fill="#FACC15"
          fontSize="26"
          fontWeight="800"
          fontFamily="ui-sans-serif, system-ui, sans-serif"
          letterSpacing="1.5"
        >
          {headerLine}
        </text>
        <g transform="translate(120, 108)">
          <polygon
            points="0,-24 26,20 -26,20"
            fill="#FACC15"
            stroke="#111827"
            strokeWidth="4"
            strokeLinejoin="round"
          />
          <path d="M-2,-11 L5,-11 L0,1 L7,1 L-4,15 L-1,4 L-7,4 Z" fill="#111827" />
        </g>
        {bodyLines.slice(0, 4).map((line, index) => (
          <text
            key={`${line}-${index}`}
            x="120"
            y={152 + index * 20}
            textAnchor="middle"
            fill="#111827"
            fontSize={line.length > 22 ? "12" : "14"}
            fontWeight="800"
            fontFamily="ui-sans-serif, system-ui, sans-serif"
          >
            {line}
          </text>
        ))}
      </svg>
    );
  }

  return (
    <svg
      role="img"
      viewBox="0 0 300 206"
      className="h-auto w-full max-w-[270px] drop-shadow-sm"
    >
      <title>{`${placa.titulo} — ${placa.dimensoes}`}</title>
      {/* Etiqueta/placa física mantém amarelo/preto reais nos dois temas */}
      <rect
        x="6"
        y="6"
        width="288"
        height="194"
        rx="10"
        fill="#FACC15"
        stroke="#111827"
        strokeWidth="6"
      />
      <rect
        x="16"
        y="16"
        width="268"
        height="174"
        rx="6"
        fill="none"
        stroke="#111827"
        strokeWidth="2.5"
      />
      <g transform="translate(150, 62)">
        <polygon
          points="0,-24 28,22 -28,22"
          fill="#FACC15"
          stroke="#111827"
          strokeWidth="4"
          strokeLinejoin="round"
        />
        <path d="M-2,-11 L5,-11 L0,2 L7,2 L-4,16 L-1,5 L-7,5 Z" fill="#111827" />
      </g>
      <text
        x="150"
        y="108"
        textAnchor="middle"
        fill="#111827"
        fontSize="19"
        fontWeight="900"
        fontFamily="ui-sans-serif, system-ui, sans-serif"
        letterSpacing="0.8"
      >
        {headerLine}
      </text>
      {bodyLines.slice(0, 4).map((line, index) => (
        <text
          key={`${line}-${index}`}
          x="150"
          y={130 + index * 16}
          textAnchor="middle"
          fill="#111827"
          fontSize={line.length > 28 ? "10.5" : "12"}
          fontWeight="800"
          fontFamily="ui-sans-serif, system-ui, sans-serif"
        >
          {line}
        </text>
      ))}
    </svg>
  );
}

export function PlacaAdvertenciaPreview({ placa }: PlacaAdvertenciaPreviewProps) {
  return (
    <section
      aria-labelledby="placa-advertencia-heading"
      className="rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 print:break-inside-avoid"
    >
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[var(--border)] pb-3">
        <div className="min-w-0 space-y-1">
          <div className="flex items-start gap-2">
            <ShieldAlert
              className="mt-0.5 h-4 w-4 shrink-0 text-[var(--amber-700)]"
              aria-hidden="true"
            />
            <h3
              id="placa-advertencia-heading"
              className="text-sm font-bold leading-snug text-[var(--ink)] sm:text-base"
            >
              {placa.titulo}
            </h3>
          </div>
          <p className="text-xs text-[var(--ink-muted)]">
            Representação esquemática de conferência baseada na norma citada abaixo.
          </p>
        </div>
        <Badge variant="amber" className="shrink-0 font-mono text-[11px]">
          Mínimo: {placa.quantidade_minima}{" "}
          {placa.quantidade_minima === 1 ? "unidade" : "unidades"}
        </Badge>
      </div>

      <div className="mt-4 grid gap-5 md:grid-cols-[minmax(0,260px)_1fr] md:items-start">
        <div className="flex flex-col items-center justify-center gap-2 rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface-subtle)] p-4">
          <WarningPlateSvg placa={placa} />
          <p className="text-center font-mono text-[11px] font-medium text-[var(--ink-muted)]">
            Cores físicas preservadas em qualquer tema
          </p>
        </div>

        <div className="min-w-0 space-y-3">
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
              <dt className="text-xs font-semibold text-[var(--ink-muted)]">Dimensões</dt>
              <dd className="mt-1 break-words text-sm font-medium text-[var(--ink)]">
                {placa.dimensoes}
              </dd>
            </div>
            <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
              <dt className="text-xs font-semibold text-[var(--ink-muted)]">Material</dt>
              <dd className="mt-1 break-words text-sm font-medium text-[var(--ink)]">
                {placa.material}
              </dd>
            </div>
            <div className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] p-3 sm:col-span-2">
              <dt className="text-xs font-semibold text-[var(--ink-muted)]">
                Local e fixação
              </dt>
              <dd className="mt-1 break-words text-sm text-[var(--ink)]">{placa.fixacao}</dd>
            </div>
          </dl>

          {placa.proibicoes.length > 0 && (
            <div className="rounded-[var(--radius-control)] border border-[var(--danger-border)] bg-[var(--danger-bg)] p-3 text-sm text-[var(--danger-text)]">
              <div className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div className="min-w-0 space-y-1">
                  <p className="font-semibold">Restrições e proibições na instalação</p>
                  <ul className="list-disc space-y-1 pl-4 text-xs sm:text-sm">
                    {placa.proibicoes.map((item, idx) => (
                      <li key={`${item}-${idx}`} className="break-words">
                        {item}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          {placa.observacao_divergencia && (
            <div className="rounded-[var(--radius-control)] border border-[var(--amber-border)] bg-[var(--amber-bg)] p-3 text-xs leading-relaxed text-[var(--amber-700)] sm:text-sm">
              <div className="flex items-start gap-2">
                <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <p className="min-w-0 break-words">
                  <strong className="font-semibold">Divergência interna da norma: </strong>
                  {placa.observacao_divergencia}
                </p>
              </div>
            </div>
          )}

          <details className="rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)] px-3 py-1 text-xs">
            <summary className="app-focus min-h-11 cursor-pointer rounded py-3 font-semibold text-[var(--ink)]">
              <span className="inline-flex items-center gap-2 align-middle">
                <BookOpen
                  className="h-3.5 w-3.5 shrink-0 text-[var(--amber-700)]"
                  aria-hidden="true"
                />
                <span>Fontes oficiais da sinalização ({placa.fontes.length})</span>
              </span>
            </summary>
            <ul className="mt-2 space-y-2 border-t border-[var(--border)] pt-2">
              {placa.fontes.map((fonte, idx) => (
                <li key={`${fonte.norma}-${fonte.item}-${idx}`} className="break-words text-[var(--ink-muted)]">
                  <span className="font-semibold text-[var(--ink)]">{fonte.norma}</span> ·{" "}
                  {fonte.versao} · {fonte.item} · {fonte.pagina}
                  {fonte.url_oficial && (
                    <>
                      {" "}
                      <a
                        href={fonte.url_oficial}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="app-focus inline-flex items-center gap-1 rounded font-semibold text-[var(--link)] underline underline-offset-2"
                      >
                        Abrir fonte
                        <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                        <span className="sr-only"> (abre em nova aba)</span>
                      </a>
                    </>
                  )}
                </li>
              ))}
            </ul>
          </details>
        </div>
      </div>
    </section>
  );
}
