import type { NextConfig } from "next";

// O Next incorpora variáveis NEXT_PUBLIC_* ao JavaScript entregue ao navegador.
for (const name of Object.keys(process.env)) {
  if (/^NEXT_PUBLIC_.*(?:API_KEY|SECRET|SERVICE_ROLE|ACCESS_KEY|ENCRYPTION_KEY|DATABASE_URL|PRIVATE_KEY)/i.test(name)
      && process.env[name]) {
    throw new Error("Credencial em variável pública. Configure as chaves somente no backend.");
  }
}

const backendOrigin = process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000";

const production = process.env.NODE_ENV === "production";

// Fontes locais e recursos servidos pela própria origem (inclusive na Vercel).
// Autorize só as origens configuradas para API separada e conteúdo do Storage.
function webOrigin(value?: string) {
  if (!value || value.startsWith("/")) return "";
  const url = new URL(value);
  if (!["http:", "https:"].includes(url.protocol)) throw new Error("Origem HTTP(S) inválida");
  return url.origin;
}

const api = webOrigin(process.env.NEXT_PUBLIC_API_URL);
const storage = webOrigin(process.env.NEXT_PUBLIC_SUPABASE_URL);
const tiles = [
  "https://tile.openstreetmap.org",
  "https://services.terrascope.be",
  "https://global.imagery.hotosm.org",
  "https://tiles.imagery.hotosm.org",
].join(" ");
const csp = [
  "default-src 'self'",
  "base-uri 'self'",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "form-action 'self'",
  // A hidratação do App Router usa scripts inline. Eval só no servidor de desenvolvimento.
  `script-src 'self' 'unsafe-inline' ${production ? "" : "'unsafe-eval'"}`,
  "style-src 'self' 'unsafe-inline'",
  "font-src 'self' data:",
  `img-src 'self' data: blob: ${tiles} ${api} ${storage}`,
  `connect-src 'self' ${api} ${storage} ${production ? "" : "ws: wss:"}`,
  `frame-src 'self' blob: ${api} ${storage}`,
  "worker-src 'self' blob:",
  "report-uri /api/csp-report",
].map((directive) => directive.trim().replace(/ +/g, " ")).join("; ");

const nextConfig: NextConfig = {
  async headers() {
    const headers = [
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "X-Frame-Options", value: "DENY" },
      { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      // LocationPicker usa o GPS somente na própria origem.
      { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(self)" },
      // Após revisar os relatórios, trocar a chave por Content-Security-Policy e refazer o build.
      { key: "Content-Security-Policy-Report-Only", value: csp },
    ];
    if (production) {
      headers.push({ key: "Strict-Transport-Security", value: "max-age=31536000" });
    }
    return [
      { source: "/:path*", headers },
      {
        // Marca pública sem hash no nome: cache de 1 dia com revalidação
        // em segundo plano, sem immutable (troca de logo propaga).
        source: "/brand/:path*",
        headers: [
          {
            key: "Cache-Control",
            value: "public, max-age=86400, stale-while-revalidate=604800",
          },
        ],
      },
    ];
  },
  async redirects() {
    // URLs legadas/adivinhadas das páginas legais (404 em produção até
    // 2026-12-30). As páginas reais são /politica-de-dados e /termos-de-uso;
    // redirect permanente em vez de página duplicada.
    return [
      {
        source: "/politica-de-privacidade",
        destination: "/politica-de-dados",
        permanent: true,
      },
      {
        source: "/termos",
        destination: "/termos-de-uso",
        permanent: true,
      },
    ];
  },
  experimental: {
    // Evita HTTP 500 por timeout padrão de 30s do proxy durante geração de PDFs/Dossiês pesados em planos gratuitos (0.1 vCPU)
    proxyTimeout: 180_000,
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backendOrigin}/api/:path*`,
      },
      {
        source: "/equipment-assets/:path*",
        destination: `${backendOrigin}/equipment-assets/:path*`,
      },
      ...["health", "ready", "live"].map((path) => ({
        source: `/${path}`,
        destination: `${backendOrigin}/${path}`,
      })),
    ];
  },
  images: {
    unoptimized: true,
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
