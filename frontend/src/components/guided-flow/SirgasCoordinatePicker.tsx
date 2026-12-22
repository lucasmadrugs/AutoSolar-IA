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
    <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-1.5 text-sm font-bold text-[#11182B]">
            <Compass className="h-4 w-4 text-[#F5A114]" />
            Localização SIRGAS 2000 (Fonte única do projeto)
          </h3>
          <p className="mt-0.5 text-xs text-[#64748B]">
            Endereço da fatura: <strong className="text-[#334155]">{installationAddress || "—"}</strong>
          </p>
        </div>
        <span
          className={cn(
            "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-bold",
            confirmada && hasValidPair
              ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]"
              : "border-[#E2E8F0] bg-white text-[#475569]",
          )}
        >
          {confirmada && hasValidPair ? (
            <>
              <CheckCircle2 className="h-3.5 w-3.5 text-[#10B981]" />
              Pino confirmado
            </>
          ) : (
            <>
              <MapPin className="h-3.5 w-3.5 text-[#64748B]" />
              Aguardando confirmação do pino
            </>
          )}
        </span>
      </div>

      {/* Plano interativo de ajuste fino do pino SIRGAS 2000 */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <div className="relative overflow-hidden rounded-lg border border-[#CBD5E1] bg-white">
            <svg
              role="application"
              aria-label="Grade interativa para posicionar pino SIRGAS 2000"
              viewBox="0 0 320 190"
              onClick={handleMapClick}
              className="h-48 w-full cursor-crosshair select-none"
            >
              <rect width="320" height="190" fill="#F1F5F9" />
              {/* Grade métrica de referência */}
              {[40, 80, 120, 160, 200, 240, 280].map((x) => (
                <line key={`vx-${x}`} x1={x} y1={0} x2={x} y2={190} stroke="#E2E8F0" strokeWidth="1" />
              ))}
              {[38, 76, 114, 152].map((y) => (
                <line key={`hy-${y}`} x1={0} y1={y} x2={320} y2={y} stroke="#E2E8F0" strokeWidth="1" />
              ))}
              {/* Eixos centrais */}
              <line x1={160} y1={0} x2={160} y2={190} stroke="#CBD5E1" strokeDasharray="4 4" />
              <line x1={0} y1={95} x2={320} y2={95} stroke="#CBD5E1" strokeDasharray="4 4" />
              {/* Rosa dos ventos */}
              <g transform="translate(28, 28)">
                <circle cx="0" cy="0" r="14" fill="#FFFFFF" stroke="#CBD5E1" />
                <text x="0" y="3.5" textAnchor="middle" fontSize="10" fontWeight="bold" fill="#11182B">
                  N
                </text>
              </g>
              {/* Pino da UC */}
              <g transform="translate(160, 95)">
                <circle cx="0" cy="0" r="18" fill={confirmada ? "#10B981" : "#F5A114"} opacity="0.2" />
                <circle cx="0" cy="0" r="6" fill={confirmada ? "#047857" : "#D97706"} stroke="#FFFFFF" strokeWidth="2" />
              </g>
              <text x="12" y="178" fontSize="9.5" fill="#475569" fontFamily="monospace">
                Clique no quadro para ajustar o pino (±0,02°) · SIRGAS 2000
              </text>
            </svg>
          </div>
          <p className="mt-1.5 text-[11px] text-[#64748B]">
            Esta coordenada alimenta automaticamente Memorial, ART/TRT, anexos e conversões GMS/UTM.
          </p>
        </div>

        <div className="lg:col-span-7 space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <Label htmlFor="field-latitude" className="text-xs font-semibold text-[#11182B]">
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
                aria-invalid={Boolean(inlineFormatError)}
                className={cn(
                  "mt-1 min-h-11 font-mono text-sm bg-white",
                  inlineFormatError && "border-red-500 focus-visible:ring-red-500",
                )}
              />
            </div>

            <div>
              <Label htmlFor="field-longitude" className="text-xs font-semibold text-[#11182B]">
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
                aria-invalid={Boolean(inlineFormatError)}
                className={cn(
                  "mt-1 min-h-11 font-mono text-sm bg-white",
                  inlineFormatError && "border-red-500 focus-visible:ring-red-500",
                )}
              />
            </div>
          </div>

          {(inlineFormatError || displayedServerError) && (
            <p role="alert" className="text-xs font-semibold text-red-700">
              {inlineFormatError || displayedServerError}
            </p>
          )}

          {/* Saídas automáticas Decimal / GMS / UTM */}
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <div className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-2">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">Decimal</p>
              <p className="mt-0.5 font-mono text-xs font-semibold text-[#11182B] tabular-nums">
                {preview?.decimal
                  ? `${preview.decimal.latitude.toFixed(6)}, ${preview.decimal.longitude.toFixed(6)}`
                  : "—"}
              </p>
            </div>
            <div className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-2">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">GMS</p>
              <p className="mt-0.5 font-mono text-[11px] font-semibold text-[#11182B] tabular-nums">
                {preview?.gms ? `${preview.gms.latitude} · ${preview.gms.longitude}` : "—"}
              </p>
            </div>
            <div className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-2">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                UTM SIRGAS 2000
              </p>
              <p className="mt-0.5 font-mono text-[11px] font-semibold text-[#11182B] tabular-nums">
                {converting ? (
                  <span className="inline-flex items-center gap-1 text-[#64748B]">
                    <Loader2 className="h-3 w-3 animate-spin" /> Calculando…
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
              className="min-h-11"
            >
              <Crosshair className="h-4 w-4 text-[#F5A114]" />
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
