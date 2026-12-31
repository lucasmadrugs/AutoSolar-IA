"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Compass, Crosshair, Loader2, MapPin } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { convertProjectCoordinates } from "@/lib/api";
import type { CoordenadasSirgasPayload } from "@/lib/types";
import { cn } from "@/lib/utils";

interface SirgasCoordinatePickerProps {
  projectId: string;
  installationAddress: string;
  initialCoords: CoordenadasSirgasPayload;
  latitude: string;
  longitude: string;
  confirmada: boolean;
  onChange: (next: {
    latitude: string;
    longitude: string;
    confirmada: boolean;
    preview: CoordenadasSirgasPayload | null;
  }) => void;
}

// Referências geográficas aproximadas no Brasil (fallback apenas visual do canvas — nunca gravadas sem confirmação explícita)
const DEFAULT_CENTER = { lat: -22.9056, lon: -47.0608 };
const SPAN_DEG = 0.04; // ~4.4 km de janela de ajuste fino no plano do pino

function parseCoord(raw: string): number | null {
  const clean = raw.trim().replace(",", ".");
  if (!clean) return null;
  const num = Number(clean);
  return Number.isFinite(num) ? num : null;
}

function validateLatLonInline(latStr: string, lonStr: string): string | null {
  if (!latStr.trim() && !lonStr.trim()) return null;
  const lat = parseCoord(latStr);
  const lon = parseCoord(lonStr);
  if (lat === null || lon === null) {
    return "Informe latitude e longitude em graus decimais válidos (ex.: -22.125600 e -51.388900).";
  }
  if (lat < -34.0 || lat > 6.0 || lon < -74.5 || lon > -34.0) {
    return "Coordenada fora dos limites do território brasileiro (Lat -34° a +6°, Lon -74.5° a -34°).";
  }
  return null;
}

export function SirgasCoordinatePicker({
  projectId,
  installationAddress,
  initialCoords,
  latitude,
  longitude,
  confirmada,
  onChange,
}: SirgasCoordinatePickerProps) {
  const [livePreview, setLivePreview] = useState<CoordenadasSirgasPayload | null>(null);
  const [converting, setConverting] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const inlineFormatError = validateLatLonInline(latitude, longitude);
  const parsedLat = parseCoord(latitude);
  const parsedLon = parseCoord(longitude);
  const hasValidPair = parsedLat !== null && parsedLon !== null && !inlineFormatError;
  const preview = livePreview ?? initialCoords;
  const displayedServerError = hasValidPair ? serverError : null;

  const centerLat = parsedLat ?? initialCoords.decimal?.latitude ?? DEFAULT_CENTER.lat;
  const centerLon = parsedLon ?? initialCoords.decimal?.longitude ?? DEFAULT_CENTER.lon;

  useEffect(() => {
    if (!hasValidPair) {
      return;
    }
    let cancelled = false;
    const timer = setTimeout(async () => {
      setConverting(true);
      setServerError(null);
      try {
        const res = await convertProjectCoordinates(projectId, {
          latitude,
          longitude,
          confirmada,
        });
        if (!cancelled) {
          setLivePreview(res);
        }
      } catch (err) {
        if (!cancelled) {
          setServerError(
            err instanceof Error ? err.message : "Não foi possível converter para SIRGAS 2000.",
          );
        }
      } finally {
        if (!cancelled) setConverting(false);
      }
    }, 300);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [projectId, latitude, longitude, confirmada, hasValidPair]);

  function handleMapClick(e: React.MouseEvent<SVGSVGElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    const rx = (e.clientX - rect.left) / rect.width; // 0..1
    const ry = (e.clientY - rect.top) / rect.height; // 0..1
    const nextLon = centerLon + (rx - 0.5) * SPAN_DEG;
    const nextLat = centerLat - (ry - 0.5) * SPAN_DEG;
    onChange({
      latitude: nextLat.toFixed(6),
      longitude: nextLon.toFixed(6),
      confirmada: false,
      preview,
    });
  }

  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h4 className="flex items-center gap-1.5 text-sm font-bold text-[var(--ink)]">
            <Compass className="h-4 w-4 text-[var(--amber-500)]" aria-hidden="true" />
            Localização SIRGAS 2000 (Fonte única do projeto)
          </h4>
          <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
            Endereço da fatura: <strong className="text-[var(--ink)]">{installationAddress || "—"}</strong>
          </p>
        </div>
        <span
          role="status"
          aria-live="polite"
          className={cn(
            "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-bold",
            confirmada && hasValidPair
              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
              : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)]",
          )}
        >
          {confirmada && hasValidPair ? (
            <>
              <CheckCircle2 className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
              Pino confirmado
            </>
          ) : (
            <>
              <MapPin className="h-3.5 w-3.5 text-[var(--ink-muted)]" aria-hidden="true" />
              Aguardando confirmação do pino
            </>
          )}
        </span>
      </div>

      {/* Plano interativo de ajuste fino do pino SIRGAS 2000 */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <div className="relative overflow-hidden rounded-lg border border-[var(--line)] bg-[var(--surface)]">
            <svg
              aria-hidden="true"
              viewBox="0 0 320 190"
              onClick={handleMapClick}
              className="h-48 w-full cursor-crosshair select-none"
            >
              <rect width="320" height="190" fill="var(--surface-subtle)" />
              {/* Grade métrica de referência */}
              {[40, 80, 120, 160, 200, 240, 280].map((x) => (
                <line key={`vx-${x}`} x1={x} y1={0} x2={x} y2={190} stroke="var(--border)" strokeWidth="1" />
              ))}
              {[38, 76, 114, 152].map((y) => (
                <line key={`hy-${y}`} x1={0} y1={y} x2={320} y2={y} stroke="var(--border)" strokeWidth="1" />
              ))}
              {/* Eixos centrais */}
              <line x1={160} y1={0} x2={160} y2={190} stroke="var(--line)" strokeDasharray="4 4" />
              <line x1={0} y1={95} x2={320} y2={95} stroke="var(--line)" strokeDasharray="4 4" />
              {/* Rosa dos ventos */}
              <g transform="translate(28, 28)">
                <circle cx="0" cy="0" r="14" fill="var(--surface)" stroke="var(--line)" />
                <text x="0" y="3.5" textAnchor="middle" fontSize="10" fontWeight="bold" fill="var(--navy-950)">
                  N
                </text>
              </g>
              {/* Pino da UC */}
              <g transform="translate(160, 95)">
                <circle cx="0" cy="0" r="18" fill={confirmada ? "var(--success)" : "var(--amber-500)"} opacity="0.2" />
                <circle cx="0" cy="0" r="6" fill={confirmada ? "var(--success-text)" : "var(--amber-700)"} stroke="var(--surface)" strokeWidth="2" />
              </g>
              <text x="12" y="178" fontSize="9.5" fill="var(--ink-muted)" fontFamily="monospace">
                Clique no quadro para ajustar o pino (±0,02°) · SIRGAS 2000
              </text>
            </svg>
          </div>
          <p id="sirgas-coords-help" className="mt-1.5 text-[11px] text-[var(--ink-muted)]">
            Esta coordenada alimenta automaticamente memorial, espelho para emissão, anexos e conversões GMS/UTM. Use os campos de latitude e longitude para entrada precisa pelo teclado.
          </p>
        </div>

        <div className="lg:col-span-7 space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <Label htmlFor="field-latitude" className="text-xs font-semibold text-[var(--ink)]">
                Latitude decimal (SIRGAS 2000)
              </Label>
              <Input
                id="field-latitude"
                value={latitude}
                placeholder="-22.125600"
                onChange={(e) =>
                  onChange({
                    latitude: e.target.value,
                    longitude,
                    confirmada: false,
                    preview,
                  })
                }
                aria-invalid={Boolean(inlineFormatError || displayedServerError)}
                aria-describedby={
                  inlineFormatError || displayedServerError
                    ? "sirgas-coords-error sirgas-coords-help"
                    : "sirgas-coords-help"
                }
                className={cn(
                  "mt-1 min-h-11 font-mono text-sm bg-[var(--surface)]",
                  (inlineFormatError || displayedServerError) && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
                )}
              />
            </div>

            <div>
              <Label htmlFor="field-longitude" className="text-xs font-semibold text-[var(--ink)]">
                Longitude decimal (SIRGAS 2000)
              </Label>
              <Input
                id="field-longitude"
                value={longitude}
                placeholder="-51.388900"
                onChange={(e) =>
                  onChange({
                    latitude,
                    longitude: e.target.value,
                    confirmada: false,
                    preview,
                  })
                }
                aria-invalid={Boolean(inlineFormatError || displayedServerError)}
                aria-describedby={
                  inlineFormatError || displayedServerError
                    ? "sirgas-coords-error sirgas-coords-help"
                    : "sirgas-coords-help"
                }
                className={cn(
                  "mt-1 min-h-11 font-mono text-sm bg-[var(--surface)]",
                  (inlineFormatError || displayedServerError) && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
                )}
              />
            </div>
          </div>

          {(inlineFormatError || displayedServerError) && (
            <p id="sirgas-coords-error" role="alert" className="text-xs font-semibold text-[var(--danger-text)]">
              {inlineFormatError || displayedServerError}
            </p>
          )}

          {/* Saídas automáticas Decimal / GMS / UTM */}
          <div role="status" aria-live="polite" className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">Decimal</p>
              <p className="mt-0.5 font-mono text-xs font-semibold text-[var(--ink)] tabular-nums">
                {preview?.decimal
                  ? `${preview.decimal.latitude.toFixed(6)}, ${preview.decimal.longitude.toFixed(6)}`
                  : "—"}
              </p>
            </div>
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">GMS</p>
              <p className="mt-0.5 font-mono text-[11px] font-semibold text-[var(--ink)] tabular-nums">
                {preview?.gms ? `${preview.gms.latitude} · ${preview.gms.longitude}` : "—"}
              </p>
            </div>
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                UTM SIRGAS 2000
              </p>
              <p className="mt-0.5 font-mono text-[11px] font-semibold text-[var(--ink)] tabular-nums">
                {converting ? (
                  <span className="inline-flex items-center gap-1 text-[var(--ink-muted)]">
                    <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" /> Calculando…
                  </span>
                ) : preview?.utm ? (
                  `F${preview.utm.fuso}${preview.utm.hemisferio} · E ${Math.round(preview.utm.easting)} · N ${Math.round(preview.utm.northing)}`
                ) : (
                  "—"
                )}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <Button
              id="btn-confirm-sirgas-pin"
              type="button"
              size="sm"
              aria-pressed={Boolean(confirmada && hasValidPair)}
              variant={confirmada && hasValidPair ? "outline" : "navy"}
              disabled={!hasValidPair || converting}
              onClick={() =>
                onChange({
                  latitude,
                  longitude,
                  confirmada: !confirmada,
                  preview,
                })
              }
              className="h-auto min-h-11 max-w-full whitespace-normal py-2 text-center"
            >
              <Crosshair className="h-4 w-4 shrink-0 text-[var(--amber-500)]" aria-hidden="true" />
              {confirmada && hasValidPair
                ? "Localização SIRGAS 2000 confirmada"
                : "Confirmar pino SIRGAS 2000"}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
