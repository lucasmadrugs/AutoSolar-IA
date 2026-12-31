"use client";

import dynamic from "next/dynamic";
import { useEffect, useEffectEvent, useState } from "react";
import { Check, LocateFixed, MapPin, Search, ShieldCheck } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { locationRequest } from "@/lib/api";
import type {
  LocationPoint,
  LocationPreview,
  PointDetails,
  PointRole,
  SavedLocation,
  VerifiedPoint,
} from "@/lib/types";

const LocationMap = dynamic(() => import("./LocationMap"), {
  ssr: false,
  loading: () => (
    <div className="t-skeleton h-72 w-full rounded-[var(--radius-sheet)]" aria-hidden="true" />
  ),
});
const origins = {
  fatura: "CEP da fatura",
  busca: "Busca local",
  ajuste: "Ajuste no mapa",
  manual: "Entrada manual",
  gps: "Localização do dispositivo",
};
const decimal = (n: number) => n.toFixed(8);

type Props = {
  address: string;
  invoice: boolean;
  role: PointRole;
  saved?: SavedLocation["points"][PointRole] | VerifiedPoint | null;
  onConfirm: (point: VerifiedPoint) => void;
  pending?: boolean;
  wizard?: boolean;
  onDirty?: () => void;
};

export function MailingAddress({
  value,
  onChange,
  address,
}: {
  value: string | null;
  onChange: (s: string | null) => void;
  address: string;
}) {
  return (
    <div className="space-y-2 text-sm text-[var(--ink)]">
      <label className="flex cursor-pointer items-center gap-2">
        <input
          type="checkbox"
          className="size-4 accent-[var(--navy-950)]"
          checked={value === null}
          onChange={(e) => onChange(e.target.checked ? null : address)}
        />
        Mesmo endereço de correspondência
      </label>
      {value !== null && (
        <label className="block space-y-1">
          <span className="text-xs font-semibold">Endereço de correspondência</span>
          <Input
            value={value}
            maxLength={500}
            onChange={(e) => onChange(e.target.value)}
            placeholder="Informe o endereço de correspondência"
          />
        </label>
      )}
    </div>
  );
}

function Formats({ info }: { info: PointDetails }) {
  const u = info.utm;
  return (
    <div className="space-y-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-3 text-xs break-words">
      <div className="font-semibold text-[var(--ink)]">{info.city || "Município não identificado"}</div>
      <p className="font-mono select-all">{info.dms}</p>
      <p className="font-semibold text-[var(--ink-muted)]">
        UTM {u.fuso}
        {u.hemisferio[0]} · EPSG {u.epsg}
      </p>
      <p className="font-mono select-all">
        E {u.easting.toFixed(6)} m<br />N {u.northing.toFixed(6)} m
      </p>
      {info.distance !== null && (
        <p className="text-[var(--ink-muted)]">{info.distance.toLocaleString("pt-BR")} m do centro do CEP</p>
      )}
    </div>
  );
}

export function LocationPicker({
  address,
  invoice,
  role,
  saved,
  onConfirm,
  pending,
  wizard,
  onDirty,
}: Props) {
  const initial = saved
    ? { lat: saved.lat, lon: saved.lon, source: saved.source, accuracy_m: saved.accuracy_m }
    : null;
  const [query, setQuery] = useState("");
  const [target, setTarget] = useState(() => ({ value: saved ? "" : address }));
  const [results, setResults] = useState<LocationPreview | null>(null);
  const [point, setPoint] = useState<LocationPoint | null>(initial);
  const [info, setInfo] = useState<PointDetails | null>(saved && "utm" in saved ? saved : null);
  const [reason, setReason] = useState(saved?.justification || "");
  const [lat, setLat] = useState(initial ? decimal(initial.lat) : "");
  const [lon, setLon] = useState(initial ? decimal(initial.lon) : "");
  const [warning, setWarning] = useState("");
  const [gps, setGps] = useState("");
  const [cityOnly, setCityOnly] = useState(false);
  const [edited, setEdited] = useState(false);
  const [selected, setSelected] = useState("");
  const label = role === "entrada" ? "Padrão de entrada" : "Centroide da geração";
  const isSaved = !!saved && (wizard || !edited);

  function place(p: LocationPoint, city = false, name = "") {
    onDirty?.();
    setTarget({ value: "" });
    setLat(decimal(p.lat));
    setLon(decimal(p.lon));
    setInfo(null);
    setPoint(p);
    setSelected(name);
    setReason("");
    setCityOnly(city);
    setWarning("");
    setEdited(true);
    setGps("");
  }
  function typeLocation(y: string, x: string) {
    const a = Number(y.replace(",", ".")),
      b = Number(x.replace(",", "."));
    onDirty?.();
    setTarget({ value: "" });
    setLat(y);
    setLon(x);
    setPoint(null);
    setSelected("");
    setInfo(null);
    setReason("");
    setEdited(true);
    setCityOnly(false);
    setGps("");
    if (
      y.trim() &&
      x.trim() &&
      Number.isFinite(a) &&
      Number.isFinite(b) &&
      a >= -34 &&
      a <= 6 &&
      b >= -74 &&
      b <= -28
    ) {
      setPoint({ lat: a, lon: b, source: "manual" });
      setWarning("");
    } else setWarning("Informe latitude e longitude decimais no Brasil.");
  }
  function locate() {
    if (!navigator.geolocation) {
      setWarning("GPS indisponível. Posicione o pino manualmente.");
      return;
    }
    setGps("Localizando…");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        place({
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          source: "gps",
          accuracy_m: pos.coords.accuracy,
        });
        setGps("Precisão informada pelo aparelho ± " + Math.ceil(pos.coords.accuracy) + " m");
      },
      () => {
        setGps("");
        setWarning("Localização indisponível. Posicione o pino manualmente.");
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 },
    );
  }

  const chooseSuggestion = useEffectEvent(place);
  useEffect(() => {
    if (!target.value.trim()) return;
    const cancel = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const data = await locationRequest<LocationPreview>(
          "preview",
          { address: target.value },
          cancel.signal,
        );
        if (cancel.signal.aborted) return;
        setResults(data);
        if (data.matches.length === 1 && !data.warnings.length) {
          const hit = data.matches[0];
          const source = invoice && target.value === address && hit.source === "cep" ? "fatura" : "busca";
          chooseSuggestion({ lat: hit.lat, lon: hit.lon, source }, hit.source === "municipio", hit.title);
        }
      } catch (e) {
        if (!cancel.signal.aborted)
          setWarning(e instanceof Error ? e.message : "Não foi possível procurar o CEP.");
      }
    }, 350);
    return () => {
      clearTimeout(timer);
      cancel.abort();
    };
  }, [target, address, invoice]);

  useEffect(() => {
    if (!point || !address.trim()) return;
    const cancel = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const data = await locationRequest<LocationPreview>("preview", { address, point }, cancel.signal);
        if (!cancel.signal.aborted) setInfo(data.point);
      } catch (e) {
        if (!cancel.signal.aborted)
          setWarning(e instanceof Error ? e.message : "Verifique as coordenadas.");
      }
    }, 220);
    return () => {
      clearTimeout(timer);
      cancel.abort();
    };
  }, [address, point]);

  function search() {
    const term = query.trim() || address;
    onDirty?.();
    setEdited(true);
    setTarget({ value: term });
    setSelected("");
    setPoint(null);
    setInfo(null);
    setWarning("");
    setLat("");
    setLon("");
    setGps("");
    setResults(null);
  }
  return (
    <section className="min-w-0 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-bold text-[var(--ink)]">
          <MapPin size={17} className="text-[var(--amber-700)]" aria-hidden="true" />
          {label}
        </h3>
        <span
          className={
            "rounded-md border px-2.5 py-1 text-xs font-semibold " +
            (isSaved
              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
              : "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]")
          }
        >
          {isSaved ? (wizard ? "Conferido · salvar com projeto" : "Confirmado") : "A confirmar"}
        </span>
      </div>
      <div className="grid min-w-0 gap-4 xl:grid-cols-[minmax(0,1.45fr)_minmax(260px,1fr)]">
        <div className="min-w-0 space-y-3">
          <div className="flex gap-2">
            <Input
              aria-label="Busca local por CEP ou rua"
              value={query}
              maxLength={500}
              placeholder="Buscar outro CEP ou rua, cidade e UF"
              className="min-w-0 text-xs"
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  search();
                }
              }}
            />
            <Button
              type="button"
              title="Buscar"
              variant="outline"
              aria-label="Buscar endereço no mapa"
              onClick={search}
            >
              <Search size={16} aria-hidden="true" />
            </Button>
          </div>
          {results && !selected && !point && (
            <div className="max-h-40 space-y-1 overflow-y-auto text-xs">
              <p className="font-semibold text-[var(--ink-muted)]">
                {results.matches.length
                  ? "Escolha a referência da instalação"
                  : "Sem resultado local. Tente o CEP ou posicione manualmente."}
              </p>
              {results.warnings.map((msg) => (
                <p className="text-[var(--warning-text)]" key={msg}>
                  {msg}
                </p>
              ))}
              {results.matches.map((m) => (
                <button
                  key={m.title}
                  type="button"
                  className="w-full cursor-pointer rounded-lg border border-[var(--border)] p-2 text-left hover:bg-[var(--surface-subtle)]"
                  onClick={() =>
                    place({ lat: m.lat, lon: m.lon, source: "busca" }, m.source === "municipio", m.title)
                  }
                >
                  {m.title}
                </button>
              ))}
            </div>
          )}
          <LocationMap point={point} cityOnly={cityOnly} onMove={(p) => place(p)} />
        </div>
        <div className="min-w-0 space-y-3 text-[var(--ink)]">
          <div className="text-xs leading-relaxed">
            <div className="mb-1 flex items-center gap-1.5 font-bold text-[var(--ink)]">
              <ShieldCheck size={16} className="text-[var(--success-text)]" aria-hidden="true" />
              SIRGAS 2000 · EPSG 4674
            </div>
            {point && (
              <p>
                {origins[point.source]}
                {selected && " · " + selected}
              </p>
            )}
            {isSaved && saved && "confirmed_at" in saved ? (
              <p>Conferido em {new Date(saved.confirmed_at).toLocaleString("pt-BR")}</p>
            ) : (
              <p>
                {cityOnly
                  ? "Referência municipal. Ajuste o ponto para confirmar."
                  : role === "centroide"
                    ? "Indique o centro da área de geração. Confira o levantamento do RT."
                    : "O CEP indica uma área aproximada. Arraste o pino ou clique no padrão de entrada."}
              </p>
            )}
          </div>
          <div className="grid grid-cols-2 gap-2">
            <label className="min-w-0 text-xs font-semibold">
              Latitude
              <Input
                className="mt-1 px-2 font-mono text-xs"
                value={lat}
                placeholder="Graus"
                onChange={(e) => typeLocation(e.target.value, lon)}
              />
            </label>
            <label className="min-w-0 text-xs font-semibold">
              Longitude
              <Input
                className="mt-1 px-2 font-mono text-xs"
                value={lon}
                placeholder="Graus"
                onChange={(e) => typeLocation(lat, e.target.value)}
              />
            </label>
          </div>
          {info && <Formats info={info} />}
          <button
            type="button"
            onClick={locate}
            className="flex items-center gap-1.5 text-xs font-semibold text-[var(--ink)] hover:underline"
          >
            <LocateFixed size={15} aria-hidden="true" />
            Usar GPS no local
          </button>
          {gps && <p className="text-xs">{gps}</p>}
          {isSaved && info?.accuracy_m != null && (
            <p className="text-xs">Precisão do aparelho ± {Math.ceil(info.accuracy_m)} m</p>
          )}
          {warning && (
            <p role="alert" className="text-xs text-[var(--danger-text)]">
              {warning}
            </p>
          )}
          {!cityOnly && !!info?.warnings.length && (
            <div className="space-y-2 rounded-lg bg-[var(--warning-bg)] p-3 text-xs text-[var(--warning-text)]">
              {info.warnings.map((s) => (
                <div key={s}>{s}</div>
              ))}
              <Input
                aria-label="Justificativa"
                disabled={isSaved}
                placeholder="Justifique a divergência"
                maxLength={250}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>
          )}
          {!isSaved && (
            <Button
              type="button"
              variant="navy"
              className="h-auto min-h-10 w-full whitespace-normal"
              disabled={
                pending ||
                !point ||
                !info ||
                cityOnly ||
                info.city_reference ||
                (role === "centroide" && (point.source === "fatura" || point.source === "busca")) ||
                (!!info.warnings.length && reason.trim().length < 5)
              }
              onClick={() => {
                if (point) onConfirm({ ...point, confirm: true, justification: reason });
              }}
            >
              <Check size={16} aria-hidden="true" />
              {wizard ? "Confirmar ponto" : "Confirmar ponto e salvar"}
            </Button>
          )}
        </div>
      </div>
    </section>
  );
}
