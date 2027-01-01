"use client";

import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { mountSatellite } from "./satellite";
import { Layers, MapPinned, Satellite } from "lucide-react";
import { locationRequest } from "@/lib/api";
import type { MapContext, LocationPoint } from "@/lib/types";

const pin = L.divIcon({
  className: "uc-pin",
  iconSize: [32, 42],
  iconAnchor: [16, 40],
  html: '<svg width="32" height="42" viewBox="0 0 32 42"><path fill="#f5a114" stroke="#11182b" stroke-width="2" d="M16 40C13 35 1 26 1 16a15 15 0 1 1 30 0c0 10-12 19-15 24Z"/><circle cx="16" cy="16" r="6" fill="#fffdf9" stroke="#11182b" stroke-width="3"/></svg>',
});

type Props = { point: LocationPoint | null; cityOnly: boolean; onMove: (p: LocationPoint) => void };
type Layer = "ruas" | "local" | "aerea";

export default function LocationMap({ point, cityOnly, onMove }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const move = useRef(onMove);
  const [layer, setLayer] = useState<Layer>("ruas");
  const [satelliteFailed, setSatelliteFailed] = useState(false);
  const [notice, setNotice] = useState("");
  const [image, setImage] = useState<File | null>(null);
  const lat = point?.lat,
    lon = point?.lon;
  useEffect(() => {
    move.current = onMove;
  }, [onMove]);

  useEffect(() => {
    const node = host.current!;
    const m = (map.current = L.map(node, {
      scrollWheelZoom: false,
      minZoom: 3,
      maxZoom: 21,
      worldCopyJump: false,
      maxBounds: [
        [-40, -82],
        [13, -19],
      ],
      attributionControl: false,
    }).setView([-15, -51], 4));
    L.control.attribution({ prefix: false }).addTo(m);
    L.control.scale({ imperial: false, position: "bottomleft" }).addTo(m);
    m.on("click", ({ latlng }) => move.current({ lat: latlng.lat, lon: latlng.lng, source: "ajuste" }));
    const resize = new ResizeObserver(() => m.invalidateSize());
    resize.observe(node);
    return () => {
      resize.disconnect();
      m.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    const m = map.current;
    if (!m || lat === undefined || lon === undefined) return;
    const marker = L.marker([lat, lon], {
      icon: pin,
      draggable: true,
      title: "Arraste para ajustar",
      alt: "Ponto da instalação",
    }).addTo(m);
    marker.on("dragend", () => {
      const here = marker.getLatLng();
      move.current({ lat: here.lat, lon: here.lng, source: "ajuste" });
    });
    m.setView(
      [lat, lon],
      cityOnly ? 11 : point?.source === "ajuste" && m.getZoom() >= 14 ? m.getZoom() : 17,
      { animate: false },
    );
    return () => {
      marker.remove();
    };
  }, [lat, lon, cityOnly, point?.source]);

  const satellite = layer === "aerea" && !image && !!point;
  useEffect(() => {
    if (!satellite) return;
    return mountSatellite(map.current!, setNotice, () => {
      setSatelliteFailed(true);
      setNotice("As imagens de satélite e aéreas não carregaram. Voltamos ao mapa de ruas.");
      setLayer("ruas");
    });
  }, [satellite]);

  useEffect(() => {
    const m = map.current!;
    const ctrl = new AbortController();
    const group = L.layerGroup().addTo(m);
    function unavailable(msg: string) {
      if (ctrl.signal.aborted) return;
      setNotice(msg);
      setLayer("local");
      setImage(null);
    }
    function tile(url: string, credits: string, options: L.TileLayerOptions = {}) {
      const tiles = L.tileLayer(url, { attribution: credits, maxNativeZoom: 19, maxZoom: 21, ...options });
      let errors = 0,
        loaded = false;
      tiles.on("tileload", () => {
        loaded = true;
      });
      tiles.on("tileerror", () => {
        if (!loaded && ++errors >= 3)
          unavailable(
            satelliteFailed
              ? "O satélite e as ruas não carregaram. Mostrando as referências locais."
              : "Imagens indisponíveis. Mostrando as referências locais.",
          );
      });
      tiles.addTo(group);
    }
    async function load() {
      if (layer === "ruas") {
        // Não buscar mosaicos da posição inicial se uma consulta local ainda está em curso.
        if (lat === undefined) {
          await new Promise((resolve) => setTimeout(resolve, 650));
          if (ctrl.signal.aborted) return;
        }
        tile(
          "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
          '<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>',
          { referrerPolicy: "strict-origin" },
        );
        return;
      }
      if (layer === "aerea") {
        if (image) {
          try {
            const { loadScene } = await import("./localScene");
            const result = await loadScene(image);
            if (ctrl.signal.aborted) return;
            if (lat !== undefined && lon !== undefined && !result.bounds.contains([lat, lon]))
              throw new Error("Imagem fora da área do ponto.");
            L.imageOverlay(result.url, result.bounds).addTo(group);
            if (lat === undefined) m.fitBounds(result.bounds);
            setNotice("Imagem local · confira a data e o alinhamento antes de marcar.");
          } catch (e) {
            unavailable(e instanceof Error ? e.message : "Não foi possível ler a imagem.");
          }
          return;
        }
        if (lat === undefined || lon === undefined) {
          unavailable("Indique primeiro a região de interesse.");
        }
        return;
      }
      if (lat === undefined || lon === undefined) return;
      try {
        if (m.getZoom() === 17 && !image) m.setZoom(15, { animate: false });
        const data = await locationRequest<MapContext>(
          "context",
          { lat, lon, source: "ajuste" },
          ctrl.signal,
        );
        if (ctrl.signal.aborted) return;
        for (const rings of data.rings) {
          L.polygon(
            rings.map((r) => r.map(([x, y]) => L.latLng(y, x))),
            {
              weight: 1.5,
              color: "#648399",
              fillColor: "#e7f3fa",
              fillOpacity: 0.4,
              interactive: false,
            },
          ).addTo(group);
        }
        const labels = L.layerGroup().addTo(group);
        function paint() {
          labels.clearLayers();
          const seen: L.Point[] = [];
          const center = m.latLngToContainerPoint([lat!, lon!]);
          const size = m.getSize();
          for (const [y, x, name] of data.labels) {
            const pos = m.latLngToContainerPoint([y, x]);
            if (pos.x < 0 || pos.y < 0 || pos.x > size.x || pos.y > size.y) continue;
            const dot = L.circleMarker([y, x], {
              radius: 3,
              weight: 1,
              color: "#537b98",
              fillOpacity: 0.85,
              interactive: false,
            }).addTo(labels);
            if (
              pos.x < 72 ||
              pos.x > size.x - 72 ||
              pos.y < 56 ||
              pos.y > size.y - 18 ||
              (Math.abs(center.y - pos.y) < 80 && Math.abs(center.x - pos.x) < 100) ||
              seen.some((p) => Math.abs(p.y - pos.y) < 58 && Math.abs(p.x - pos.x) < 175)
            )
              continue;
            seen.push(pos);
            const text = document.createElement("span");
            text.textContent = name;
            dot.bindTooltip(text, {
              className: "uc-geo-label",
              permanent: true,
              direction: "top",
              opacity: 0.92,
              offset: [0, -3],
            });
          }
        }
        paint();
        m.on("moveend", paint);
        ctrl.signal.addEventListener("abort", () => m.off("moveend", paint));
      } catch {
        if (!ctrl.signal.aborted) setNotice("Base de referência indisponível. Digite as coordenadas.");
      }
    }
    void load();
    return () => {
      ctrl.abort();
      group.remove();
    };
  }, [layer, image, lat, lon, satelliteFailed]);

  return (
    <div className="min-w-0 space-y-2">
      <div className="flex flex-wrap items-center gap-1 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-1">
        {(
          [
            ["ruas", "Ruas", MapPinned],
            ["aerea", "Satélite e aéreas", Satellite],
            ["local", "Offline", Layers],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            aria-pressed={layer === id}
            className="flex flex-auto items-center justify-center gap-1.5 rounded-lg px-2 py-2 text-xs font-semibold text-[var(--ink-muted)] aria-pressed:bg-[var(--navy-950)] aria-pressed:text-[var(--surface)]"
            onClick={() => {
              if (id === layer && !image && !satelliteFailed) return;
              setSatelliteFailed(false);
              setImage(null);
              setLayer(id);
              setNotice(id === "aerea" ? "Consultando o acervo aberto…" : "");
            }}
          >
            <Icon size={15} aria-hidden="true" />
            {label}
          </button>
        ))}
      </div>
      <div className="relative isolate overflow-hidden rounded-xl border border-[var(--border)]">
        <div
          ref={host}
          aria-label="Mapa interativo da instalação"
          data-layer={layer}
          className="h-[290px] w-full sm:h-[344px]"
        />
        <span className="pointer-events-none absolute right-3 top-3 z-[500] rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-xs font-bold text-[var(--ink)]">
          ↑ N
        </span>
      </div>
      {notice && (
        <p className="text-xs text-[var(--warning-text)]" role="status">
          {notice}
        </p>
      )}
      {(satellite || satelliteFailed) && point && (
        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-xs">
          <a
            className="font-semibold text-[var(--ink)] underline"
            href={`https://www.google.com/maps/@?api=1&map_action=map&center=${point.lat.toFixed(6)},${point.lon.toFixed(6)}&zoom=20&basemap=satellite`}
            target="_blank"
            rel="noopener noreferrer"
          >
            Ver satélite no Google Maps ↗
          </a>
          <span className="text-[var(--ink-muted)]">Ao abrir, o Google recebe as coordenadas do pino.</span>
        </div>
      )}
      {layer === "local" && (
        <p className="text-xs text-[var(--ink-muted)]">
          Limite municipal e centros aproximados de CEP. Sem imagem do terreno.
        </p>
      )}
      <div className="flex flex-wrap items-center justify-between gap-1 text-[11px] text-[var(--ink-muted)]">
        <span>
          IBGE · CEP Aberto (E. M. R. Oliveira, 2014) ·{" "}
          <a className="underline" href="/api/v1/extraction/reference/ceps.zip" download>
            Base ODbL
          </a>
          {" · "}
          <a className="underline" href="/mapa-licencas.txt" target="_blank" rel="noreferrer">
            Licenças
          </a>
        </span>
        <label className="cursor-pointer font-semibold text-[var(--ink)] underline">
          Abrir GeoTIFF local
          <input
            type="file"
            className="sr-only"
            accept=".tif,.tiff"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) {
                setSatelliteFailed(false);
                setImage(f);
                setNotice("Lendo imagem local…");
                setLayer("aerea");
              }
              e.target.value = "";
            }}
          />
        </label>
      </div>
    </div>
  );
}
