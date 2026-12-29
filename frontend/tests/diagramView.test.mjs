import { test } from "node:test";
import assert from "node:assert/strict";
import { createJiti } from "jiti";

const { overview, sheetRect, validZones, previewMap } = createJiti(import.meta.url)(
  "../src/lib/diagramView.ts",
);
const canvas = { formato: "A3", orientacao: "paisagem", aspect_ratio: 1.414 };
const zone = { state: "ativo", zone_id: "inversor", bbox: { x: 0.6, y: 0.1, w: 0.1, h: 0.15 } };
const manifest = {
  canvas,
  zones: [zone],
  variante: "CPFL-A3",
  projeto_id: "p",
  concessionaria_slug: "cpfl-paulista",
  modelo_id: "cpfl",
  revisao: 2,
  mode: "complete",
};
const preview = {
  manifest,
  project_id: "p",
  concessionaria_slug: manifest.concessionaria_slug,
  diagram_model_id: "cpfl",
  revisao: 2,
  mode: "complete",
  sheet_format: "A3",
};
const request = { mode: "complete", sheet_format: "A3", orientacao: "paisagem" };

test("a prévia rejeita mapa de outro projeto, modelo, concessionária, revisão, modo, formato ou orientação", () => {
  assert.equal(previewMap(preview, request, "p"), manifest);
  for (const change of [
    { projeto_id: "q" },
    { modelo_id: "universal" },
    { concessionaria_slug: "energisa-sul-sudeste" },
    { concessionaria_slug: "neoenergia-elektro" },
    { revisao: 1 },
    { mode: "multifilar" },
    { canvas: { ...canvas, formato: "A1" } },
    { canvas: { ...canvas, orientacao: "retrato" } },
    { canvas: { ...canvas, aspect_ratio: 0 } },
  ])
    assert.equal(previewMap({ ...preview, manifest: { ...manifest, ...change } }, request, "p"), null);
  assert.equal(previewMap(preview, { ...request, mode: "simplified" }, "p"), null);
  assert.equal(previewMap(preview, { ...request, sheet_format: "A4" }, "p"), null);
});

test("sem manifesto ou sem zonas válidas, preserva a prancha inteira", () => {
  assert.equal(previewMap({ ...preview, manifest: undefined }, request, "p"), null);
  const zones = validZones([
    { ...zone, state: "inativo" },
    ...[
      null,
      { ...zone.bbox, x: NaN },
      { ...zone.bbox, w: 0 },
      { ...zone.bbox, y: -1 },
      { ...zone.bbox, h: 1 },
    ].map((bbox) => ({ ...zone, bbox })),
  ]);
  assert.deepEqual(zones, []);
  assert.equal(sheetRect(320, 480, 1.414, overview, zones[0]?.bbox).view.zoom, 100);
});

test("enquadra nas duas orientações e nos cantos, com respiro e teto de 400%", () => {
  for (const ratio of [1.414, 0.707])
    for (const [w, h] of [
      [340, 550],
      [1050, 540],
    ]) {
      for (const box of [zone.bbox, { x: 0, y: 0, w: 0.01, h: 0.01 }, { x: 0.7, y: 0.8, w: 0.3, h: 0.2 }]) {
        const { style, view } = sheetRect(w, h, ratio, overview, box);
        assert.ok(view.zoom > 100 && view.zoom <= 400);
        assert.ok(style.left + box.x * style.width >= 11 && style.top + box.y * style.height >= 11);
        assert.ok(style.left + (box.x + box.w) * style.width <= w - 11);
        assert.ok(style.top + (box.y + box.h) * style.height <= h - 11);
      }
    }
});
