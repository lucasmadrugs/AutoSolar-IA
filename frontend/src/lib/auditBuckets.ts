import type { AuditBucket, ComplianceCheckItem } from "./types";

export interface AuditBucketGroup {
  bucket: AuditBucket;
  label: string;
  description: string;
  items: ComplianceCheckItem[];
}

export const AUDIT_BUCKET_META: Array<{ bucket: AuditBucket; label: string; description: string }> = [
  {
    bucket: "bloqueia_exportacao",
    label: "Bloqueia exportação",
    description: "Erros técnicos ou de segurança que impedem gerar o pacote de homologação.",
  },
  {
    bucket: "bloqueia_protocolo",
    label: "Bloqueia protocolo",
    description: "Pendências obrigatórias para considerar o dossiê apto ao protocolo.",
  },
  {
    bucket: "confirmacao_rt",
    label: "Confirmação do RT",
    description: "Decisões, evidências ou verificações que exigem confirmação humana.",
  },
  {
    bucket: "informacao",
    label: "Informação",
    description: "Itens atendidos, conferidos ou registros informativos sem bloqueio.",
  },
];

const VALID_BUCKETS = new Set<AuditBucket>([
  "bloqueia_exportacao",
  "bloqueia_protocolo",
  "confirmacao_rt",
  "informacao",
]);

export function resolveAuditBucket(item: ComplianceCheckItem): AuditBucket {
  if (!item.bucket || !VALID_BUCKETS.has(item.bucket)) {
    throw new Error(`Item de auditoria sem bucket explícito válido: ${item.code}`);
  }
  return item.bucket;
}

export function groupAuditChecklist(items: ComplianceCheckItem[]): AuditBucketGroup[] {
  const buckets: Record<AuditBucket, ComplianceCheckItem[]> = {
    bloqueia_exportacao: [],
    bloqueia_protocolo: [],
    confirmacao_rt: [],
    informacao: [],
  };
  for (const item of items) {
    buckets[resolveAuditBucket(item)].push(item);
  }
  return AUDIT_BUCKET_META.map((meta) => ({
    ...meta,
    items: buckets[meta.bucket],
  }));
}
