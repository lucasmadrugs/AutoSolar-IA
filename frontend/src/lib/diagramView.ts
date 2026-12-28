import type { SheetZone, UnifilarPreview, UnifilarRequest } from "./types";

export function previewMap(preview: UnifilarPreview, options: UnifilarRequest, projectId: string) {
  const map = preview.manifest;
  if (
    !map?.canvas ||
    !map.variante ||
    !Array.isArray(map.zones) ||
    map.projeto_id !== projectId ||
    preview.project_id !== projectId ||
    map.concessionaria_slug !== preview.concessionaria_slug ||
    map.modelo_id !== preview.diagram_model_id ||
    map.revisao !== preview.revisao ||
    map.mode !== preview.mode ||
    map.mode !== options.mode ||
    map.canvas.formato !== preview.sheet_format ||
    (options.sheet_format && map.canvas.formato !== options.sheet_format) ||
    map.canvas.orientacao !== options.orientacao ||
    !(map.canvas.aspect_ratio > 0 && Number.isFinite(map.canvas.aspect_ratio))
  )
    return null;
  return map;
}

export function validZones(zones: SheetZone[]) {
  return zones.filter(
    ({ state, bbox: b, zone_id }) =>
      state === "ativo" &&
      zone_id &&
      b &&
      [b.x, b.y, b.w, b.h].every(Number.isFinite) &&
      b.x >= 0 &&
      b.y >= 0 &&
      b.w > 0 &&
      b.h > 0 &&
      b.x + b.w <= 1 + 1e-10 &&
      b.y + b.h <= 1 + 1e-10,
  );
}

export type View = { zoom: number; x: number; y: number };
export const overview: View = { zoom: 100, x: 0.5, y: 0.5 };
export const limitZoom = (value: number) => Math.min(400, Math.max(50, value));

// O centro é normalizado no SVG. As dimensões em pixels pertencem somente à janela atual.
export function sheetRect(width: number, height: number, ratio: number, view: View, box?: SheetZone["bbox"]) {
  const base = Math.max(1, Math.min(width - 24, (height - 24) * ratio));
  const zoom = box
    ? Math.max(
        100,
        limitZoom(Math.floor(84 * Math.min(width / (base * box.w), height / ((base / ratio) * box.h)))),
      )
    : view.zoom;
  const w = (base * zoom) / 100,
    h = w / ratio;
  const x = box ? box.x + box.w / 2 : view.x;
  const y = box ? box.y + box.h / 2 : view.y;
  // Manter as bordas acessíveis inclusive quando a zona encosta na margem.
  const offset = (size: number, sheet: number, center: number) =>
    sheet <= size - 24
      ? (size - sheet) / 2
      : Math.min(12, Math.max(size - sheet - 12, size / 2 - sheet * center));
  const left = offset(width, w, x),
    top = offset(height, h, y);
  return {
    style: { width: w, height: h, left, top },
    view: { zoom, x: (width / 2 - left) / w, y: (height / 2 - top) / h },
  };
}
