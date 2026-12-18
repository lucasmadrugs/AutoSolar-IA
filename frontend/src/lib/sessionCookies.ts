import { cookies } from "next/headers";

// Apenas um indício para a navegação. Só a API valida a sessão e libera dados.
export async function hasSessionCookie() {
  const jar = await cookies();
  return Boolean(jar.get("autosolar_access_token")?.value || jar.get("autosolar_refresh_token")?.value);
}
