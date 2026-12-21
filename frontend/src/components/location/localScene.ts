import L from "leaflet";
import { fromBlob } from "geotiff";

// Recortes geográficos pequenos. Nunca enviar a imagem da UC para um servidor.
export async function loadScene(file: File) {
  if (file.size > 64 * 1024 * 1024) throw new Error("Use um recorte de até 64 MB.");
  const tif = await fromBlob(file);
  const image = await tif.getImage();
  const keys = image.getGeoKeys();
  const [west, south, east, north] = image.getBoundingBox();
  const [dx, dy] = image.getResolution();
  if (
    ![west, south, east, north, dx, dy].every(Number.isFinite) ||
    dx <= 0 ||
    dy >= 0 ||
    west >= east ||
    north <= south ||
    image.getSamplesPerPixel() < 3 ||
    ![0, 1, 2].every((i) => image.getBitsPerSample(i) === 8) ||
    keys?.ProjectedCSTypeGeoKey ||
    ![4326, 4674].includes(Number(keys?.GeographicTypeGeoKey)) ||
    image.getFileDirectory().hasTag("ModelTransformation") ||
    image.getWidth() * image.getHeight() > 25000000 ||
    west < -75 ||
    east > -27 ||
    north > 7 ||
    south < -35 ||
    east - west > 0.2 ||
    north - south > 0.2
  ) {
    throw new Error(
      "Use um recorte RGB de 8 bits orientado ao norte em EPSG:4326 ou 4674, até 0,2° e 25 MP.",
    );
  }
  const scale = Math.min(1, 2048 / Math.max(image.getWidth(), image.getHeight()));
  const canvas = document.createElement("canvas");
  const width = (canvas.width = Math.max(1, Math.round(scale * image.getWidth())));
  const height = (canvas.height = Math.max(1, Math.round(scale * image.getHeight())));
  const rgb = await image.readRGB({ width, height, interleave: true });
  const ctx = canvas.getContext("2d")!;
  const pixels = ctx.createImageData(width, height);
  // A imagem tem linhas igualmente espaçadas em graus. Leaflet usa Web Mercator.
  const merc = L.CRS.EPSG3857;
  const top = merc.project(L.latLng(north, west)).y,
    bottom = merc.project(L.latLng(south, west)).y;
  for (let y = 0; y < height; y++) {
    const lat = merc.unproject(L.point(0, top + ((bottom - top) * (y + 0.5)) / height)).lat;
    const row = Math.min(height - 1, Math.floor(((north - lat) * height) / (north - south)));
    for (let x = 0; x < width; x++) {
      const src = (row * width + x) * 3,
        dst = (y * width + x) * 4;
      pixels.data[dst] = rgb[src];
      pixels.data[dst + 1] = rgb[src + 1];
      pixels.data[dst + 2] = rgb[src + 2];
      pixels.data[dst + 3] = 255;
    }
  }
  ctx.putImageData(pixels, 0, 0);
  return { url: canvas.toDataURL(), bounds: L.latLngBounds([south, west], [north, east]) };
}
