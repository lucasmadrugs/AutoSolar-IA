import type { NormaCategoria, NormaStatusVerificacao } from "@/lib/types";

export const NORMA_CATEGORIAS: {
  id: NormaCategoria;
  label: string;
  shortBadge: string;
  badgeClass: string;
}[] = [
  {
    id: "norma_mmgd",
    label: "Norma MMGD",
    shortBadge: "NORMA MMGD",
    badgeClass: "bg-[var(--amber-bg)] text-[var(--amber-700)] border-[var(--amber-border)]",
  },
  {
    id: "padrao_entrada",
    label: "Padrão de Entrada",
    shortBadge: "PADRÃO DE ENTRADA",
    badgeClass: "bg-[var(--surface-subtle)] text-[var(--navy-950)] border-[var(--line)]",
  },
  {
    id: "memorial",
    label: "Memorial",
    shortBadge: "MEMORIAL",
    badgeClass: "bg-[var(--surface-subtle)] text-[var(--ink)] border-[var(--border)]",
  },
  {
    id: "procuracao",
    label: "Procuração",
    shortBadge: "PROCURAÇÃO",
    badgeClass: "bg-[var(--surface)] text-[var(--ink)] border-[var(--line)]",
  },
  {
    id: "formularios",
    label: "Formulários",
    shortBadge: "FORMULÁRIO",
    badgeClass: "bg-[var(--success-bg)] text-[var(--success-text)] border-[var(--success-border)]",
  },
  {
    id: "cad_unifilar",
    label: "CAD / Unifilar",
    shortBadge: "CAD / UNIFILAR",
    badgeClass: "bg-[var(--navy-950)] text-[var(--surface)] border-[var(--navy-950)]",
  },
  {
    id: "termos_vistoria",
    label: "Termos & Vistoria",
    shortBadge: "TERMOS / VISTORIA",
    badgeClass: "bg-[var(--warning-bg)] text-[var(--warning-text)] border-[var(--warning-border)]",
  },
  {
    id: "portal_canal",
    label: "Portal & Canal",
    shortBadge: "PORTAL / CANAL",
    badgeClass: "bg-[var(--surface-subtle)] text-[var(--ink-muted)] border-[var(--border)]",
  },
];

export const NORMA_CATEGORIA_MAP: Record<
  NormaCategoria,
  { label: string; shortBadge: string; badgeClass: string }
> = Object.fromEntries(
  NORMA_CATEGORIAS.map((c) => [c.id, { label: c.label, shortBadge: c.shortBadge, badgeClass: c.badgeClass }]),
) as Record<NormaCategoria, { label: string; shortBadge: string; badgeClass: string }>;

export const NORMA_STATUS_META: Record<
  NormaStatusVerificacao,
  { label: string; pillClass: string; dotClass: string }
> = {
  oficial_verificado: {
    label: "Oficial Verificado",
    pillClass: "bg-[var(--success-bg)] text-[var(--success-text)] border-[var(--success-border)]",
    dotClass: "bg-[var(--success)]",
  },
  link_portal_sem_pdf: {
    label: "Link Oficial",
    pillClass: "bg-[var(--surface-subtle)] text-[var(--navy-950)] border-[var(--line)]",
    dotClass: "bg-[var(--navy-800)]",
  },
  pendente_upload_manual: {
    label: "Pendente Upload",
    pillClass: "bg-[var(--warning-bg)] text-[var(--warning-text)] border-[var(--warning-border)]",
    dotClass: "bg-[var(--warning)]",
  },
  arquivo_proprio: {
    label: "Arquivo Próprio",
    pillClass: "bg-[var(--surface)] text-[var(--ink)] border-[var(--navy-800)]",
    dotClass: "bg-[var(--navy-950)]",
  },
  revisao_antiga: {
    label: "Revisão Antiga",
    pillClass: "bg-[var(--danger-bg)] text-[var(--danger-text)] border-[var(--danger-border)]",
    dotClass: "bg-[var(--danger)]",
  },
};

export const NORMA_ALLOWED_EXTENSIONS = [
  ".pdf",
  ".docx",
  ".doc",
  ".odt",
  ".xlsx",
  ".xlsm",
  ".xls",
  ".dwg",
  ".dxf",
  ".zip",
] as const;

export const NORMA_MAX_FILE_BYTES = 30 * 1024 * 1024; // 30 MB

export function validateNormaFileClient(file: File): string | null {
  const lower = file.name.toLowerCase();
  const hasAllowedExt = NORMA_ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
  if (!hasAllowedExt) {
    return `Formato não suportado. Envie arquivos ${NORMA_ALLOWED_EXTENSIONS.join(", ")}.`;
  }
  if (file.size === 0) {
    return "O arquivo selecionado está vazio.";
  }
  if (file.size > NORMA_MAX_FILE_BYTES) {
    return "O arquivo ultrapassa o limite máximo de 30 MB.";
  }
  return null;
}

export function formatShortDateBR(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric" });
}
