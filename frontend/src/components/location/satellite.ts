import L from "leaflet";

// O mosaico HOT (OpenAerialMap) serve uma grade de contagem até z13.
// Abaixo dessa escala, exiba só o mosaico em cores naturais do Sentinel-2.
const HOT_MIN_ZOOM = 14;
const REGION_ZOOM = 14;
const DETAIL_ZOOM = 19;

type Tile = HTMLImageElement | null;
type Coverage = "loading" | "visible" | "empty" | "error";
const key = (z: number, x: number, y: number) => `${z}/${x}/${y}`;

// Verificar a posição central evita considerar uma imagem da borda como
// cobertura da área em análise. O HOT pode responder 200 com PNG transparente.
function centerCoverage(map: L.Map, tiles: Map<string, Tile>, zoom: number, detail: boolean): Coverage {
  const { x, y } = map.project(map.getCenter(), zoom).divideBy(256);
  const tx = Math.floor(x),
    ty = Math.floor(y);
  const img = tiles.get(key(zoom, tx, ty));
  if (img === undefined) return "loading";
  if (!img) return "error";
  if (!detail) return "visible";
  try {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 1;
    const ctx = canvas.getContext("2d");
    if (!ctx) return "visible";
    ctx.drawImage(
      img,
      Math.floor((x - tx) * img.naturalWidth),
      Math.floor((y - ty) * img.naturalHeight),
      1,
      1,
      0,
      0,
      1,
      1,
    );
    return ctx.getImageData(0, 0, 1, 1).data[3] ? "visible" : "empty";
  } catch {
    // O navegador pode restringir a leitura dos pixels.
    return "error";
  }
}

export function mountSatellite(map: L.Map, report: (text: string) => void, fallback: () => void) {
  const region = new Map<string, Tile>();
  const detail = new Map<string, Tile>();
  const group = L.layerGroup().addTo(map);
  let disposed = false;
  let expired = false;
  let timer: number;
  let initialView = true;

  function update() {
    if (disposed) return;
    const zoom = map.getZoom();
    const high =
      zoom >= HOT_MIN_ZOOM ? centerCoverage(map, detail, Math.min(zoom, DETAIL_ZOOM), true) : "empty";
    const low = centerCoverage(map, region, Math.min(zoom, REGION_ZOOM), false);
    if (high === "visible") {
      initialView = false;
      report("OpenAerialMap no centro do mapa. Confira a data e a posição em campo.");
      return;
    }
    if (!expired && (high === "loading" || low === "loading")) {
      report(
        low === "visible"
          ? "Sentinel-2 · 2021 · 10 m/pixel. Buscando mais detalhes…"
          : "Carregando imagens…",
      );
      return;
    }
    if (low !== "visible") {
      disposed = true;
      fallback();
      return;
    }
    if (initialView && zoom > 15) {
      initialView = false;
      map.setZoom(15, { animate: false });
      return;
    }
    const reason =
      zoom < HOT_MIN_ZOOM
        ? "Aproxime para consultar imagens aéreas."
        : high === "empty"
          ? "Sem cobertura aérea no centro do mapa."
          : "Não foi possível carregar os detalhes aéreos.";
    report(`Sentinel-2 · 2021 · 10 m/pixel. Apenas referência regional. ${reason}`);
  }

  function start() {
    window.clearTimeout(timer);
    expired = false;
    timer = window.setTimeout(() => {
      expired = true;
      update();
    }, 10000);
    update();
  }
  function moved() {
    initialView = false;
    start();
  }
  function add(layer: L.TileLayer, index: Map<string, Tile>) {
    function onTile({ coords, tile, type }: L.TileEvent) {
      if (disposed) return;
      const id = key(coords.z, coords.x, coords.y);
      if (type === "tileunload") {
        index.delete(id);
        return;
      }
      index.set(id, type === "tileload" ? (tile as HTMLImageElement) : null);
      update();
    }
    layer.on("tileload", onTile);
    layer.on("tileerror", onTile);
    layer.on("tileunload", onTile);
    layer.addTo(group);
  }

  const common = { maxZoom: 21, referrerPolicy: "no-referrer", noWrap: true } as const;
  add(
    L.tileLayer.wms("https://services.terrascope.be/wms/v2", {
      ...common,
      layers: "WORLDCOVER_2021_S2_TCC",
      format: "image/png",
      version: "1.1.1",
      uppercase: true,
      maxNativeZoom: REGION_ZOOM,
      zIndex: 1,
      attribution:
        '<a href="https://esa-worldcover.org/en/data-access" target="_blank" rel="noreferrer">ESA WorldCover · Copernicus Sentinel-2 (2021)</a>',
    }),
    region,
  );
  add(
    L.tileLayer("https://global.imagery.hotosm.org/{z}/{x}/{y}.png", {
      ...common,
      minZoom: HOT_MIN_ZOOM,
      maxNativeZoom: DETAIL_ZOOM,
      crossOrigin: "anonymous",
      zIndex: 2,
      attribution:
        '<a href="https://openaerialmap.org/" target="_blank" rel="noreferrer">OpenAerialMap · OIN · CC BY 4.0</a>',
    }),
    detail,
  );
  map.on("moveend", moved);
  start();
  return () => {
    disposed = true;
    window.clearTimeout(timer);
    map.off("moveend", moved);
    group.remove();
  };
}
