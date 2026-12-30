import type { AdminMetadataValue } from "./admin-types";

export const ADMIN_TIME_ZONE = "America/Sao_Paulo";

const dateTimeFormatter = new Intl.DateTimeFormat("pt-BR", {
  timeZone: ADMIN_TIME_ZONE,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

const dateFormatter = new Intl.DateTimeFormat("pt-BR", {
  timeZone: ADMIN_TIME_ZONE,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

const integerFormatter = new Intl.NumberFormat("pt-BR");

export function formatAdminInteger(value: number | null | undefined): string {
  return integerFormatter.format(Number.isFinite(value) ? Number(value) : 0);
}

export function formatDateTimeSaoPaulo(iso: string | null | undefined): string {
  if (!iso) return "Sem registro";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "Sem registro";
  return dateTimeFormatter.format(parsed);
}

export function formatDateSaoPaulo(iso: string | null | undefined): string {
  if (!iso) return "Sem registro";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "Sem registro";
  return dateFormatter.format(parsed);
}

const PLATFORM_ROLE_LABELS: Record<string, string> = {
  platform_admin: "Admin da plataforma",
  platform_editor: "Editor global",
  platform_support: "Suporte",
  platform_billing: "Financeiro",
};

export function formatPlatformRole(role: string | null | undefined): string {
  if (!role) return "Nenhum";
  return PLATFORM_ROLE_LABELS[role] ?? role;
}

const TENANT_ROLE_LABELS: Record<string, string> = {
  admin: "Admin da empresa",
  owner: "Proprietário",
  user: "Usuário",
  engenheiro: "Engenheiro",
  tecnico: "Técnico",
};

export function formatTenantRole(role: string | null | undefined): string {
  if (!role) return "Não informado";
  return TENANT_ROLE_LABELS[role.toLowerCase()] ?? role;
}

const PROJECT_STATUS_LABELS: Record<string, string> = {
  dimensionado: "Dimensionado",
  em_revisao: "Em revisão",
  pronto: "Pronto",
  protocolado: "Protocolado",
  homologado: "Homologado",
  concluido: "Concluído",
  concluído: "Concluído",
  cancelado: "Cancelado",
  arquivado: "Arquivado",
  nao_informado: "Não informado",
  outro_status: "Outro status",
};

export function formatProjectStatus(status: string | null | undefined): string {
  if (!status) return "Não informado";
  return PROJECT_STATUS_LABELS[status.toLowerCase()] ?? status;
}

const AUDIT_ACTION_LABELS: Record<string, string> = {
  ADMIN_INVITE_CREATED: "Convite criado",
  ADMIN_INVITE_REVOKED: "Convite revogado",
  ADMIN_MFA_ENABLED: "Autenticador configurado",
  ADMIN_MFA_RECOVERY: "Código de recuperação utilizado",
  ADMIN_DOWNLOAD_GLOBAL: "Download administrativo de arquivo global",
  GLOBAL_CATALOG_SYNC: "Sincronização do catálogo global",
  GLOBAL_NORMA_DOCUMENTO_CRIADO: "Norma global criada",
  GLOBAL_NORMA_DOCUMENTO_ATUALIZADO: "Norma global atualizada",
  GLOBAL_NORMA_DOCUMENTO_EXCLUIDO: "Norma global excluída",
  GLOBAL_NORMA_REGRAS_ATUALIZADAS: "Checklist global atualizado",
  PLATFORM_ROLE_GRANTED: "Papel da plataforma concedido",
  PLATFORM_ROLE_CHANGED: "Papel da plataforma alterado",
  PLATFORM_ROLE_REVOKED: "Papel da plataforma revogado",
};

export function formatAuditAction(action: string): string {
  return AUDIT_ACTION_LABELS[action] ?? action;
}

export function formatAuditMetadata(metadata: Record<string, AdminMetadataValue>): string {
  const entries = Object.entries(metadata).filter(([, value]) => value !== null && value !== "");
  if (entries.length === 0) return "Sem metadados";
  return entries
    .map(([key, value]) => {
      const displayValue = typeof value === "boolean" ? (value ? "sim" : "não") : String(value);
      return `${key}: ${displayValue}`;
    })
    .join(" · ");
}

export function formatPlanLabel(plan: string | null | undefined): string {
  if (!plan) return "Sem plano";
  if (plan === "free_dev") return "Beta / Free Dev";
  if (plan === "outro") return "Outro";
  return plan;
}
