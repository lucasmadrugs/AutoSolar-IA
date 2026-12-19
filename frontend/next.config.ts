import type { NextConfig } from "next";

// O Next incorpora variáveis NEXT_PUBLIC_* ao JavaScript entregue ao navegador.
for (const name of Object.keys(process.env)) {
  if (/^NEXT_PUBLIC_.*(?:API_KEY|SECRET|SERVICE_ROLE|ACCESS_KEY|ENCRYPTION_KEY|DATABASE_URL|PRIVATE_KEY)/i.test(name)
      && process.env[name]) {
    throw new Error("Credencial em variável pública. Configure as chaves somente no backend.");
  }
}

const backendOrigin = process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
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
      {
        source: "/health",
        destination: `${backendOrigin}/health`,
      },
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
