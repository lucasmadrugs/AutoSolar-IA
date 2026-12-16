"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  BadgeCheck,
  Building2,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  FileCheck2,
  FileKey2,
  History,
  KeyRound,
  Loader2,
  Lock,
  Scale,
  Server,
  ShieldCheck,
  Trash2,
  Zap,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { listAuditLogs } from "@/lib/api";
import type { AuditLogEntry } from "@/lib/types";

const AUDIT_ACTION_LABELS: Record<string, string> = {
  REGISTER_INTEGRADOR: "Cadastro de integradora",
  LOGIN: "Acesso à plataforma",
  LOGOUT: "Saída da conta",
  CREATE_PROJECT: "Criação de projeto",
  UPDATE_PROJECT: "Atualização de projeto",
  DELETE_PROJECT: "Exclusão de projeto",
  VIEW_SENSITIVE_DATA: "Consulta a dados do projeto",
  GENERATE_SIGNED_URL: "Acesso seguro a documento",
  UPLOAD_PHOTO: "Upload de foto de vistoria",
  DOWNLOAD_PROPOSAL_PDF: "Download de Proposta PDF",
  DOWNLOAD_ART_PDF: "Download de Espelho ART/TRT",
  DOWNLOAD_CAD_DXF: "Download de Diagrama CAD (.DXF)",
  DOWNLOAD_HOMOLOGATION_ZIP: "Download de Dossiê (.ZIP)",
  DOWNLOAD_HOMOLOGATION_PDF: "Download de Dossiê Unificado (.PDF)",
  ANONYMIZE_CLIENTE_LGPD: "Anonimização LGPD de cliente",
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
      "Conexão à rede sujeita ao Orçamento de Conexão, vistoria técnica e instalação de medidor bidirecional pela distribuidora local (66 concessionárias/permissionárias sincronizadas no Brasil).",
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
    title: "Exercício Profissional e Emissão de ART / TRT",
    law: "Lei Federal nº 5.194/1966 (CREA/CONFEA) · Lei Federal nº 13.639/2018 (CFT/CRT)",
    summary:
      "Garante o vínculo técnico formal entre o profissional habilitado, a integradora e a unidade consumidora.",
    bullets: [
      "Emissão de espelho técnico de ART (Engenheiros — CREA) ou TRT (Técnicos Industriais / Eletrotécnicos — CFT) com quantificação automática em kWp (CC) e kW (CA).",
      "Compatibilidade com assinatura digitalizada do Responsável Técnico e campo preparado para assinatura digital Gov.br / ICP-Brasil.",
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
    if (!user) return;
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
  }, [user]);

  const loadingLogs = Boolean(user) && auditLogs === null;
  const resolvedLogs = auditLogs ?? [];

  return (
    <div className={user ? "space-y-6" : "mx-auto max-w-5xl px-4 py-8 sm:px-6 space-y-6"}>
      {/* Barra superior quando acessado sem login */}
      {!user && (
        <div className="flex items-center justify-between gap-4 pb-2 border-b border-[#E2E8F0]">
          <AutoSolarLogo variant="light" className="h-8 w-auto" />
          <Link href="/login">
            <Button variant="outline" size="sm">
              <ArrowLeft className="h-4 w-4" />
              Voltar ao Login
            </Button>
          </Link>
        </div>
      )}

      {/* Cabeçalho Institucional */}
      <div className="relative overflow-hidden rounded-2xl bg-[#11182B] p-6 sm:p-8 text-white shadow-sm">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-[#10B981]/15 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-16 left-1/3 h-40 w-40 rounded-full bg-[#F5A114]/15 blur-3xl"
        />

        <div className="relative space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#10B981]/40 bg-[#10B981]/15 px-3 py-1 text-xs font-bold text-[#34D399]">
              <ShieldCheck className="h-3.5 w-3.5" />
              LGPD · Lei nº 13.709/2018
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#F5A114]/40 bg-[#F5A114]/15 px-3 py-1 text-xs font-bold text-[#FBD38D]">
              <Scale className="h-3.5 w-3.5" />
              CDC · Lei 14.300 · ANEEL · INMETRO · ABNT
            </span>
          </div>

          <h1 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
            Política de Dados e Conformidade
          </h1>
          <p className="max-w-3xl text-sm leading-relaxed text-slate-300">
            Central de transparência do <strong className="text-white">AutoSolar IA</strong>:
            consulte nossa arquitetura de criptografia e proteção de dados pessoais (LGPD), toda a
            fundamentação legal e normativa aplicada automaticamente aos PDFs e documentos de
            engenharia, além do histórico de auditoria da sua conta.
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
            <ShieldCheck className="h-4 w-4" />
            Privacidade, Criptografia &amp; LGPD
          </TabsTrigger>
          <TabsTrigger id="tab-politica-conformidade" value="conformidade">
            <Scale className="h-4 w-4" />
            Conformidade Legal &amp; Normas (PDF / Engenharia)
          </TabsTrigger>
          {user && (
            <TabsTrigger id="tab-politica-auditoria" value="auditoria">
              <History className="h-4 w-4" />
              Auditoria da Conta
            </TabsTrigger>
          )}
        </TabsList>

        {/* ==================== SEÇÃO 1: PRIVACIDADE, CRIPTOGRAFIA & LGPD ==================== */}
        <TabsContent value="lgpd" className="space-y-6">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card className="border-[#E2E8F0]">
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#ECFDF5] text-[#10B981]">
                    <Lock className="h-5 w-5" />
                  </div>
                  <Badge variant="emerald">Ativo por padrão</Badge>
                </div>
                <CardTitle className="pt-2 text-base">
                  Criptografia de Dados Sensíveis (Fernet AES + HMAC)
                </CardTitle>
                <CardDescription>
                  Proteção automática antes da gravação no banco de dados.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-[#475569]">
                <p>
                  Todos os dados pessoais identificáveis dos clientes —{" "}
                  <strong className="text-[#0F172A]">
                    CPF/CNPJ, telefone, e-mail e endereço completo
                  </strong>{" "}
                  — são criptografados com chave mestra dedicada (
                  <code className="font-mono text-xs text-[#0F172A]">
                    Fernet / AES + HMAC-SHA256
                  </code>
                  ) antes de serem armazenados.
                </p>
                <p className="text-xs text-[#64748B]">
                  As consultas por CPF/CNPJ utilizam hash criptográfico irreversível (HMAC-SHA256),
                  permitindo localizar cadastros sem expor documentos em texto puro no banco.
                </p>
              </CardContent>
            </Card>

            <Card className="border-[#E2E8F0]">
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0F172A] text-[#F5A114]">
                    <Building2 className="h-5 w-5" />
                  </div>
                  <Badge variant="emerald">100% Segregado</Badge>
                </div>
                <CardTitle className="pt-2 text-base">
                  Isolamento Multi-Tenant e Row-Level Security (RLS)
                </CardTitle>
                <CardDescription>
                  Cada integradora acessa exclusivamente seus próprios projetos e clientes.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-[#475569]">
                <p>
                  Todas as tabelas de negócio (clientes, projetos, propostas, documentos,
                  equipamentos e auditoria) são vinculadas ao identificador exclusivo da sua empresa
                  (<code className="font-mono text-xs text-[#0F172A]">integrador_id</code>).
                </p>
                <p className="text-xs text-[#64748B]">
                  Cada requisição autenticada valida a posse do recurso no servidor (bloqueando
                  tentativas cruzadas com HTTP 403) e a estrutura conta com políticas nativas de{" "}
                  <strong className="text-[#0F172A]">Row-Level Security (RLS)</strong> para
                  PostgreSQL.
                </p>
              </CardContent>
            </Card>

            <Card className="border-[#E2E8F0]">
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#FEF3C7] text-[#D97706]">
                    <FileKey2 className="h-5 w-5" />
                  </div>
                  <Badge variant="amber">URLs 10 min</Badge>
                </div>
                <CardTitle className="pt-2 text-base">
                  Armazenamento Privado com Links Temporários Assinados
                </CardTitle>
                <CardDescription>
                  Nenhum arquivo de cliente fica exposto em links públicos permanentes.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-[#475569]">
                <p>
                  Faturas de energia, documentos complementares, fotos de vistoria, logotipos,
                  assinaturas digitais e dossiês são armazenados em bucket 100% privado e
                  particionado por integradora e projeto.
                </p>
                <p className="text-xs text-[#64748B]">
                  A visualização ou download exige verificação de propriedade da conta e gera uma{" "}
                  <strong className="text-[#0F172A]">
                    URL assinada temporária válida por 10 minutos
                  </strong>
                  .
                </p>
              </CardContent>
            </Card>

            <Card className="border-[#E2E8F0]">
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#EFF6FF] text-[#2563EB]">
                    <KeyRound className="h-5 w-5" />
                  </div>
                  <Badge variant="outline">JWT HttpOnly</Badge>
                </div>
                <CardTitle className="pt-2 text-base">
                  Autenticação Segura e Trilha de Auditoria
                </CardTitle>
                <CardDescription>
                  Proteção de sessão contra XSS e rastreabilidade completa de acessos.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-[#475569]">
                <p>
                  O acesso à plataforma utiliza tokens JWT assinados armazenados em cookies{" "}
                  <code className="font-mono text-xs text-[#0F172A]">HttpOnly</code> com renovação
                  automática de sessão e proteção contra leitura por scripts externos.
                </p>
                <p className="text-xs text-[#64748B]">
                  Ações sensíveis — criação de projetos, consultas de dados pessoais, downloads de
                  dossiês e solicitações de anonimização — são registradas com data, hora e IP em
                  trilha de auditoria.
                </p>
              </CardContent>
            </Card>
          </div>

          <Card className="border-[#E2E8F0]">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg">
                <ShieldCheck className="h-5 w-5 text-[#10B981]" />
                Bases Legais e Direitos dos Titulares (LGPD — Lei nº 13.709/2018)
              </CardTitle>
              <CardDescription>
                Diretrizes jurídicas aplicáveis ao tratamento de dados pessoais em projetos solares.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5 text-sm text-[#334155]">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-1.5">
                  <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-[#0F172A]">
                    <CheckCircle2 className="h-4 w-4 text-[#10B981]" />
                    Finalidade &amp; Base Legal
                  </p>
                  <p className="text-xs leading-relaxed text-[#475569]">
                    Os dados pessoais dos clientes são tratados exclusivamente para{" "}
                    <strong>execução de contrato e procedimentos preliminares</strong> (Art. 7º, V)
                    e <strong>cumprimento de obrigações regulatórias</strong> junto às distribuidoras
                    de energia, ANEEL, CREA e CFT (Art. 7º, II).
                  </p>
                </div>

                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-1.5">
                  <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-[#0F172A]">
                    <Server className="h-4 w-4 text-[#10B981]" />
                    Controlador e Operador
                  </p>
                  <p className="text-xs leading-relaxed text-[#475569]">
                    Conforme o Art. 5º, VI e VII da LGPD, a <strong>empresa integradora</strong>{" "}
                    atua como <strong>Controladora</strong> dos dados de seus clientes finais,
                    enquanto o <strong>AutoSolar IA</strong> atua como <strong>Operador</strong>,
                    sem jamais compartilhar, vender ou cruzar dados entre integradoras assinantes.
                  </p>
                </div>

                <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-1.5">
                  <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-[#0F172A]">
                    <Trash2 className="h-4 w-4 text-[#10B981]" />
                    Direito ao Esquecimento
                  </p>
                  <p className="text-xs leading-relaxed text-[#475569]">
                    Atendendo ao Art. 18, IV e VI da LGPD, você pode acionar a{" "}
                    <strong>Anonimização do Cliente</strong> diretamente na página de qualquer
                    projeto: os arquivos privados são excluídos permanentemente e os dados pessoais
                    são substituídos por{" "}
                    <code className="font-mono font-semibold">[ANONIMIZADO_LGPD]</code>, mantendo
                    apenas métricas técnicas (<code className="font-mono">kWp</code>, concessionária
                    e data).
                  </p>
                </div>
              </div>

              <Separator />

              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between text-xs text-[#64748B]">
                <div className="flex items-center gap-2">
                  <Database className="h-4 w-4 text-[#10B981] shrink-0" />
                  <span>
                    Infraestrutura compatível com armazenamento em nuvem privada (PostgreSQL RLS +
                    Supabase Storage / Amazon S3 / Cloudflare R2).
                  </span>
                </div>
                <span className="font-mono font-semibold text-[#0F172A] shrink-0">
                  Versão 2.0 · LGPD Compliant
                </span>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* ==================== SEÇÃO 2: CONFORMIDADE LEGAL & NORMATIVA (PDF / ENGENHARIA) ==================== */}
        <TabsContent value="conformidade" className="space-y-6">
          <Card className="border-[#FDE68A] bg-[#FFFBEB]/70">
            <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#0F172A] text-[#F5A114]">
                  <FileCheck2 className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-sm font-bold text-[#0F172A]">
                    Conformidade Legal &amp; Normativa Integrada Automaticamente ao PDF
                  </h2>
                  <p className="mt-0.5 text-xs leading-relaxed text-[#475569]">
                    Tanto a proposta comercial <strong>Simples (2 páginas)</strong> quanto a{" "}
                    <strong>Detalhada (5 páginas)</strong>, bem como o Memorial Descritivo, ART/TRT
                    e Diagramas CAD (Unifilar e Multifilar), já incluem automaticamente toda a
                    fundamentação exigida no Brasil — adaptada à concessionária selecionada em cada
                    projeto.
                  </p>
                </div>
              </div>
              <Badge variant="amber" className="shrink-0 self-start sm:self-center">
                100% Automático nos PDFs
              </Badge>
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {LEGAL_NORMS_SECTIONS.map((sec) => {
              const Icon = sec.icon;
              return (
                <Card key={sec.id} className="border-[#E2E8F0]">
                  <CardHeader className="pb-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F172A] text-[#F5A114]">
                        <Icon className="h-4 w-4" />
                      </div>
                      <Badge variant={sec.badgeVariant}>{sec.badge}</Badge>
                    </div>
                    <CardTitle className="pt-2 text-base">{sec.title}</CardTitle>
                    <p className="font-mono text-[11px] font-semibold text-[#D97706]">{sec.law}</p>
                    <CardDescription className="text-xs">{sec.summary}</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ul className="space-y-2 text-xs leading-relaxed text-[#334155]">
                      {sec.bullets.map((bullet, idx) => (
                        <li key={idx} className="flex items-start gap-2">
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#10B981]" />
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
            <Card className="border-[#E2E8F0]">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <History className="h-4 w-4 text-[#F59E0B]" />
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
                  <div className="flex items-center justify-center py-8 text-xs text-[#64748B] gap-2">
                    <Loader2 className="h-4 w-4 animate-spin text-[#F59E0B]" />
                    Carregando histórico de auditoria...
                  </div>
                ) : resolvedLogs.length === 0 ? (
                  <p className="text-sm text-[#64748B] py-4">
                    Nenhum evento de auditoria registrado ainda para esta conta.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#E2E8F0] text-[11px] font-bold uppercase tracking-wide text-[#64748B]">
                          <th className="py-2.5 pr-4">Evento</th>
                          <th className="py-2.5 px-3">Recurso</th>
                          <th className="py-2.5 px-3">Origem (IP)</th>
                          <th className="py-2.5 pl-3 text-right">Data / Hora</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#F1F5F9]">
                        {resolvedLogs.map((log) => (
                          <tr key={log.id} className="hover:bg-[#F8FAFC]">
                            <td className="py-2.5 pr-4 font-semibold text-[#0F172A]">
                              {AUDIT_ACTION_LABELS[log.acao] || log.acao}
                            </td>
                            <td className="py-2.5 px-3 text-[#475569] capitalize">
                              {log.entidade}
                            </td>
                            <td className="py-2.5 px-3 font-mono text-[#64748B]">{log.ip}</td>
                            <td className="py-2.5 pl-3 text-right font-mono text-[#64748B] whitespace-nowrap">
                              <span className="inline-flex items-center gap-1">
                                <Clock className="h-3 w-3" />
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
        <div className="flex items-center justify-center py-20 text-sm text-[#64748B] gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
          Carregando Política de Dados e Conformidade...
        </div>
      }
    >
      <PoliticaDeDadosContent />
    </Suspense>
  );
}
