"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  BadgeCheck,
  CheckCircle2,
  Clock,
  Cpu,
  FileCheck2,
  History,
  Loader2,
  Scale,
  ShieldCheck,
  Zap,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DocumentText, LegalLinks } from "@/legal/Documents";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { listAuditLogs } from "@/lib/api";
import type { AuditLogEntry } from "@/lib/types";

const AUDIT_ACTION_LABELS: Record<string, string> = {
  PRIVACY_NOTICE_READ: "Ciência da Política de Privacidade",
  CLIENT_DATA_DECLARATION: "Declaração de base legal para envio de arquivo",
  MARKETING_EMAIL_OPT_IN: "Autorização de e-mails comerciais",
  MARKETING_EMAIL_OPT_OUT: "Revogação de e-mails comerciais",
  REGISTER_INTEGRADOR: "Cadastro de integradora",
  PASSWORD_RESET: "Redefinição de senha",
  LOGIN: "Acesso à plataforma",
  LOGOUT: "Saída da conta",
  CREATE_PROJECT: "Criação de projeto",
  UPDATE_PROJECT: "Atualização de projeto",
  DELETE_PROJECT: "Exclusão de projeto",
  VIEW_SENSITIVE_DATA: "Consulta a dados do projeto",
  GENERATE_SIGNED_URL: "Acesso seguro a documento",
  UPLOAD_PHOTO: "Upload de foto de vistoria",
  DOWNLOAD_PROPOSAL_PDF: "Download de Proposta PDF",
  DOWNLOAD_ART_PDF: "Download antigo do espelho",
  ART_REVIEW: "Conferência de ART/TRT",
  ART_METADATA: "Identificação da ART/TRT",
  DOWNLOAD_CAD_DXF: "Download de Diagrama CAD (.DXF)",
  DOWNLOAD_HOMOLOGATION_ZIP: "Download de Dossiê (.ZIP)",
  DOWNLOAD_HOMOLOGATION_PDF: "Download de Dossiê Unificado (.PDF)",
  ANONYMIZE_CLIENT_LGPD: "Anonimização LGPD de cliente",
};

function formatAuditDate(iso: string): string {
  try {
    return new Intl.DateTimeFormat("pt-BR", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

const LEGAL_NORMS_SECTIONS = [
  {
    id: "cdc",
    badge: "Propostas Comerciais",
    badgeVariant: "amber" as const,
    icon: Scale,
    title: "Código de Defesa do Consumidor (CDC)",
    law: "Lei Federal nº 8.078/1990 — Arts. 6º III, 30, 31, 40, 50 e 52",
    summary:
      "Aplicado automaticamente em todas as Propostas Comerciais geradas em PDF (tanto no formato Simples quanto no Detalhado).",
    bullets: [
      "Transparência total de preços à vista, descontos comerciais e estimativa de parcelas em financiamento (Art. 6º, III e Art. 52).",
      "Vinculação clara de oferta, especificações de equipamentos e prazo de validade da proposta (15 dias padrão, configurável — Arts. 30, 31 e 40).",
      "Detalhamento de garantias legais e contratuais de módulos, inversores, estrutura e serviços de instalação/homologação (Art. 50).",
    ],
  },
  {
    id: "gd",
    badge: "Geração Distribuída",
    badgeVariant: "emerald" as const,
    icon: Zap,
    title: "Marco Legal da GD & Regulação ANEEL",
    law: "Lei Federal nº 14.300/2022 (Arts. 16, 17 e 27) · ANEEL REN nº 1.000/2021 (REN 1.059/2023) · PRODIST Módulo 3",
    summary:
      "Fundamenta o motor financeiro (SCEE — GD II), os memoriais descritivos e os formulários de solicitação de acesso.",
    bullets: [
      "Sistema de Compensação de Energia Elétrica (SCEE — GD II) com escalonamento anual da componente TUSD Fio B (Art. 27 da Lei 14.300/2022).",
      "Aplicação correta do custo de disponibilidade conforme padrão de entrada (30 kWh Monofásico, 50 kWh Bifásico ou 100 kWh Trifásico).",
      "Conexão à rede sujeita ao Orçamento de Conexão, vistoria técnica e instalação de medidor bidirecional pela distribuidora local (64 concessionárias/permissionárias sincronizadas no Brasil).",
    ],
  },
  {
    id: "inmetro-abnt",
    badge: "Engenharia & Segurança",
    badgeVariant: "outline" as const,
    icon: Cpu,
    title: "Certificação INMETRO & Normas Técnicas ABNT",
    law: "Portaria INMETRO nº 140/2022 · ABNT NBR 16690:2019 · NBR 5410:2004 · NBR 16612 · NBR IEC 62116",
    summary:
      "Integra a memória de cálculo, o checklist anti-reprovação, o dossiê de homologação e os diagramas CAD Unifilar e Multifilar.",
    bullets: [
      "Portaria INMETRO nº 140/2022 (PBE Fotovoltaico): exigência de módulos fotovoltaicos e inversores com registro ativo de conformidade e proteção anti-ilhamento certificada.",
      "ABNT NBR 16690:2019 e NBR 16612: dimensionamento de strings FV com correção térmica de Voc_max, cabeamento solar 1,8 kV CC e proteções CC (DPS Classe II, seccionadora e fusíveis gPV).",
      "ABNT NBR 5410:2004 e NBR IEC 62116: proteções CA (disjuntor termomagnético multipolar, DPS Classe II CA), ampacidade corrigida, queda de tensão <= 2% e malha de aterramento/BEP.",
    ],
  },
  {
    id: "crea-cft",
    badge: "Responsabilidade Técnica",
    badgeVariant: "outline" as const,
    icon: BadgeCheck,
    title: "Responsabilidade técnica e conferência de ART/TRT",
    law: "Lei Federal nº 5.194/1966 (CREA/CONFEA) · Lei Federal nº 13.639/2018 (CFT/CRT)",
    summary:
      "O espelho para conferência não substitui o registro da responsabilidade técnica no conselho competente.",
    bullets: [
      "O profissional emite a ART/TRT no conselho e anexa o PDF ao projeto. A plataforma registra a identificação do arquivo e a conferência interna.",
      "Cada projeto guarda o PDF atual e até cinco versões anteriores na cota da integradora. Ao substituir o arquivo, a versão que excede esse limite é excluída. A auditoria registra a ação e o hash, sem o conteúdo do PDF.",
      "A assinatura de memoriais, diagramas e anexos pelo responsável técnico é uma etapa separada.",
      "Carimbo técnico padronizado ABNT nos arquivos CAD (.DXF) contendo nome do RT, registro profissional, RNP e dados da empresa integradora.",
    ],
  },
];

function PoliticaDeDadosContent() {
  const { user } = useAuth();
  const searchParams = useSearchParams();
  const sectionParam = searchParams.get("secao");
  const [manualTab, setManualTab] = useState<{ param: string | null; tab: string } | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[] | null>(null);

  const defaultTab =
    sectionParam === "conformidade"
      ? "conformidade"
      : sectionParam === "auditoria" && user
        ? "auditoria"
        : "lgpd";

  const activeTab =
    manualTab && manualTab.param === sectionParam
      ? manualTab.tab === "auditoria" && !user
        ? "lgpd"
        : manualTab.tab
      : defaultTab;

  useEffect(() => {
    if (!user || activeTab !== "auditoria") return;
    let mounted = true;
    listAuditLogs({ limit: 15 })
      .then((logs) => {
        if (mounted) setAuditLogs(logs);
      })
      .catch(() => {
        if (mounted) setAuditLogs([]);
      });
    return () => {
      mounted = false;
    };
  }, [user, activeTab]);

  const loadingLogs = Boolean(user) && auditLogs === null;
  const resolvedLogs = auditLogs ?? [];

  return (
    <div className={user ? "space-y-6" : "mx-auto max-w-5xl px-4 py-8 sm:px-6 space-y-6"}>
      {/* Barra superior quando acessado sem login */}
      {!user && (
        <div className="flex flex-wrap items-center justify-between gap-4 pb-2 border-b border-[var(--border)]">
          <AutoSolarLogo variant="light" className="h-8 w-auto" />
          <Button asChild variant="outline" size="sm">
            <Link href="/login">
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Voltar ao Login
            </Link>
          </Button>
        </div>
      )}

      {/* Cabeçalho Institucional */}
      <div className="overflow-hidden rounded-[var(--radius-sheet)] border border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]">
        <div className="flex h-1 w-full" aria-hidden="true">
          <span className="w-3/4 bg-[var(--navy-800)]" />
          <span className="w-1/4 bg-[var(--amber-500)]" />
        </div>
        <div className="space-y-3 p-6 sm:p-8">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-[var(--radius-stamp)] border border-[var(--success)]/45 bg-[var(--success)]/15 px-2.5 py-1 font-mono text-[11px] font-semibold text-[var(--surface)]">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              LGPD · Lei nº 13.709/2018
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-[var(--radius-stamp)] border border-[var(--amber-500)]/45 bg-[var(--amber-500)]/15 px-2.5 py-1 font-mono text-[11px] font-semibold text-[var(--amber-500)]">
              <Scale className="h-3.5 w-3.5" aria-hidden="true" />
              CDC · Lei 14.300 · ANEEL · INMETRO · ABNT
            </span>
          </div>

          <h1 className="font-sans text-2xl font-extrabold tracking-tight text-[var(--surface)] sm:text-3xl">
            Política de Privacidade e Conformidade
          </h1>
          <p className="max-w-3xl text-sm leading-relaxed text-[var(--surface)]/80">
            Entenda como usamos dados pessoais, consulte seus direitos e confira as referências técnicas dos documentos.
          </p>
        </div>
      </div>

      {/* Navegação por Seções Separadas */}
      <Tabs
        value={activeTab}
        onValueChange={(tab) => setManualTab({ param: sectionParam, tab })}
        className="space-y-6"
      >
        <TabsList className="h-auto min-h-11 w-full flex-wrap justify-start gap-1">
          <TabsTrigger id="tab-politica-lgpd" value="lgpd">
            <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            Privacidade e LGPD
          </TabsTrigger>
          <TabsTrigger id="tab-politica-conformidade" value="conformidade">
            <Scale className="h-4 w-4" aria-hidden="true" />
            Normas e documentos
          </TabsTrigger>
          {user && (
            <TabsTrigger id="tab-politica-auditoria" value="auditoria">
              <History className="h-4 w-4" aria-hidden="true" />
              Auditoria da Conta
            </TabsTrigger>
          )}
        </TabsList>

        {/* ==================== SEÇÃO 1: PRIVACIDADE, CRIPTOGRAFIA & LGPD ==================== */}
        <TabsContent value="lgpd">
          <div className="space-y-6 rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-8">
            <DocumentText name="privacy" />
            <LegalLinks />
          </div>
        </TabsContent>

        {/* ==================== SEÇÃO 2: CONFORMIDADE LEGAL & NORMATIVA (PDF / ENGENHARIA) ==================== */}
        <TabsContent value="conformidade" className="space-y-6">
          <Card className="border-[var(--amber-border)] bg-[var(--amber-bg)]/70">
            <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--navy-950)] text-[var(--amber-500)]">
                  <FileCheck2 className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <h2 className="text-sm font-bold text-[var(--ink)]">
                    Referências legais e técnicas
                  </h2>
                  <p className="mt-0.5 text-xs leading-relaxed text-[var(--ink-muted)]">
                    Confira as normas aplicáveis com a distribuidora e o responsável técnico antes de assinar e protocolar os documentos.
          </p>
                </div>
              </div>
              <Badge variant="amber" className="shrink-0 self-start sm:self-center">
                Referências
              </Badge>
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {LEGAL_NORMS_SECTIONS.map((sec) => {
              const Icon = sec.icon;
              return (
                <Card key={sec.id} className="border-[var(--border)]">
                  <CardHeader className="pb-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--navy-950)] text-[var(--amber-500)]">
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </div>
                      <Badge variant={sec.badgeVariant}>{sec.badge}</Badge>
                    </div>
                    <CardTitle className="pt-2 text-base">{sec.title}</CardTitle>
                    <p className="font-mono text-[11px] font-semibold text-[var(--amber-700)]">{sec.law}</p>
                    <CardDescription className="text-xs">{sec.summary}</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ul className="space-y-2 text-xs leading-relaxed text-[var(--ink)]">
                      {sec.bullets.map((bullet, idx) => (
                        <li key={idx} className="flex items-start gap-2">
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--success)]" aria-hidden="true" />
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </TabsContent>

        {/* ==================== SEÇÃO 3: AUDITORIA DA CONTA ==================== */}
        {user && (
          <TabsContent value="auditoria" className="space-y-6">
            <Card className="border-[var(--border)]">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <History className="h-4 w-4 text-[var(--amber-600)]" aria-hidden="true" />
                      Registro de Auditoria da sua Conta ({user.nome_empresa})
                    </CardTitle>
                    <CardDescription>
                      Histórico recente de operações sensíveis registradas automaticamente para
                      rastreabilidade LGPD.
                    </CardDescription>
                  </div>
                  <Badge variant="emerald" className="text-[11px]">
                    Monitoramento Ativo
                  </Badge>
                </div>
              </CardHeader>
              <CardContent>
                {loadingLogs ? (
                  <div className="flex items-center justify-center py-8 text-xs text-[var(--ink-muted)] gap-2">
                    <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-600)]" aria-hidden="true" />
                    Carregando histórico de auditoria...
                  </div>
                ) : resolvedLogs.length === 0 ? (
                  <p className="text-sm text-[var(--ink-muted)] py-4">
                    Nenhum evento de auditoria registrado ainda para esta conta.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[var(--border)] text-[11px] font-bold uppercase tracking-wide text-[var(--ink-muted)]">
                          <th className="py-2.5 pr-4">Evento</th>
                          <th className="py-2.5 px-3">Recurso</th>
                          <th className="py-2.5 px-3">Origem (IP)</th>
                          <th className="py-2.5 pl-3 text-right">Data / Hora</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)]">
                        {resolvedLogs.map((log) => (
                          <tr key={log.id} className="hover:bg-[var(--surface-subtle)]">
                            <td className="py-2.5 pr-4 font-semibold text-[var(--ink)]">
                              {AUDIT_ACTION_LABELS[log.acao] || log.acao}
                            </td>
                            <td className="py-2.5 px-3 text-[var(--ink-muted)] capitalize">
                              {log.entidade}
                            </td>
                            <td className="py-2.5 px-3 font-mono text-[var(--ink-muted)]">{log.ip}</td>
                            <td className="py-2.5 pl-3 text-right font-mono text-[var(--ink-muted)] whitespace-nowrap">
                              <span className="inline-flex items-center gap-1">
                                <Clock className="h-3 w-3" aria-hidden="true" />
                                {formatAuditDate(log.timestamp)}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        )}
      </Tabs>
    </div>
  );
}

export default function PoliticaDeDadosPage() {
  return (
    <Suspense
      fallback={
        <div className="flex items-center justify-center py-20 text-sm text-[var(--ink-muted)] gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-[var(--amber-600)]" aria-hidden="true" />
          Carregando Política de Privacidade e Conformidade...
        </div>
      }
    >
      <PoliticaDeDadosContent />
    </Suspense>
  );
}
