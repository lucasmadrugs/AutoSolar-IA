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
    badgeClass: "bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]",
  },
  {
    id: "padrao_entrada",
    label: "Padrão de Entrada",
    shortBadge: "PADRÃO DE ENTRADA",
    badgeClass: "bg-[#E0F2FE] text-[#075985] border-[#BAE6FD]",
  },
  {
    id: "memorial",
    label: "Memorial",
    shortBadge: "MEMORIAL",
    badgeClass: "bg-[#EDE9FE] text-[#5B21B6] border-[#DDD6FE]",
  },
  {
    id: "procuracao",
    label: "Procuração",
    shortBadge: "PROCURAÇÃO",
    badgeClass: "bg-[#FCE7F3] text-[#9D174D] border-[#FBCFE8]",
  },
  {
    id: "formularios",
    label: "Formulários",
    shortBadge: "FORMULÁRIO",
    badgeClass: "bg-[#CCFBF1] text-[#115E59] border-[#99F6E4]",
  },
  {
    id: "cad_unifilar",
    label: "CAD / Unifilar",
    shortBadge: "CAD / UNIFILAR",
    badgeClass: "bg-[#E0E7FF] text-[#3730A3] border-[#C7D2FE]",
  },
  {
    id: "termos_vistoria",
    label: "Termos & Vistoria",
    shortBadge: "TERMOS / VISTORIA",
    badgeClass: "bg-[#FFEDD5] text-[#9A3412] border-[#FED7AA]",
  },
  {
    id: "portal_canal",
    label: "Portal & Canal",
    shortBadge: "PORTAL / CANAL",
    badgeClass: "bg-[#F1F5F9] text-[#334155] border-[#CBD5E1]",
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
    pillClass: "bg-emerald-50 text-emerald-800 border-emerald-200",
    dotClass: "bg-emerald-500",
  },
  link_portal_sem_pdf: {
    label: "Link Oficial",
    pillClass: "bg-sky-50 text-sky-800 border-sky-200",
    dotClass: "bg-sky-500",
  },
  pendente_upload_manual: {
    label: "Pendente Upload",
    pillClass: "bg-amber-50 text-amber-800 border-amber-200",
    dotClass: "bg-amber-500",
  },
  arquivo_proprio: {
    label: "Arquivo Próprio",
    pillClass: "bg-violet-50 text-violet-800 border-violet-200",
    dotClass: "bg-violet-500",
  },
  revisao_antiga: {
    label: "Revisão Antiga",
    pillClass: "bg-rose-50 text-rose-800 border-rose-200",
    dotClass: "bg-rose-500",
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
