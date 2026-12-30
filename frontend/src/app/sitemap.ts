import type { MetadataRoute } from "next";

import { siteUrl } from "@/lib/siteUrl";

// Só URLs públicas reais de aquisição. Legais ficam fora enquanto carregam
// noindex; sistema/admin/autenticação nunca entram.
export default function sitemap(): MetadataRoute.Sitemap {
  const base = siteUrl();
  return [
    { url: `${base}/`, changeFrequency: "weekly", priority: 1 },
    { url: `${base}/lista-de-espera`, changeFrequency: "monthly", priority: 0.8 },
  ];
}
