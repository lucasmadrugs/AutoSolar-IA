import type { MetadataRoute } from "next";

import { siteUrl } from "@/lib/siteUrl";

// Páginas públicas (landing, lista de espera e legais) podem ser rastreadas;
// sistema, admin e autenticação ficam fora do índice. As páginas legais
// mantêm o noindex próprio enquanto os dados oficiais não são publicados.
export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: [
        "/admin",
        "/biblioteca",
        "/cadastro",
        "/catalogo",
        "/dashboard",
        "/esqueci-minha-senha",
        "/login",
        "/perfil",
        "/projetos",
        "/redefinir-senha",
      ],
    },
    sitemap: `${siteUrl()}/sitemap.xml`,
  };
}
