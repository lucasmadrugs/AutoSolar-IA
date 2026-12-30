// Origem pública do site: configuração existente, sem domínio inventado.
// O fallback é o endereço atual de publicação já usado pela landing.
export function siteUrl(): string {
  const configured = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  return (configured || "https://autosolar-ia.onrender.com").replace(/\/+$/, "");
}
