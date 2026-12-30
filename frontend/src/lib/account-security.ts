type SecurityState = {
  enabled: boolean;
  required: boolean;
  recovered: boolean;
  remaining: number;
};
type Proof = { current_password: string; code: string };

async function securityRequest<T>(path: string, body?: object, method = body ? "POST" : "GET"): Promise<T> {
  const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || ""}/api/v1/${path}`, {
    method,
    credentials: "include",
    cache: "no-store",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Confira a sessão e tente novamente.");
  }
  return data;
}

export const factorStatus = () => securityRequest<SecurityState>("auth/2fa");
export const startFactor = (proof: Proof) =>
  securityRequest<{ secret: string; qr: string }>("auth/2fa/start", proof);
export const confirmFactor = (code: string) =>
  securityRequest<{ recovery_codes: string[] }>("auth/2fa/confirm", { code });

export function changeAdmin(id: string, grant: boolean, confirmation: string, proof: Proof) {
  return securityRequest(`platform/users/${encodeURIComponent(id)}/role`, {
    ...proof, confirmation, platform_role: grant ? "platform_admin" : null,
  }, "PUT");
}
