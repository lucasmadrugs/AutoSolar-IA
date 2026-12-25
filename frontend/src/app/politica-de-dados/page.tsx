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
import { landingConfig } from "@/components/landing/landingConfig";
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
        <div className="flex items-center justify-between gap-4 pb-2 border-b border-[var(--border)]">
          <AutoSolarLogo variant="light" className="h-8 w-auto" />
          <Button asChild variant="outline" size="sm">
            <Link href="/login">
              <ArrowLeft className="h-4 w-4" />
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
              LGPD · Lei nº 13.709/2018 · Versão 1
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
            <ShieldCheck className="h-4 w-4" />
            Privacidade e LGPD
          </TabsTrigger>
          <TabsTrigger id="tab-politica-conformidade" value="conformidade">
            <Scale className="h-4 w-4" />
            Normas e documentos
          </TabsTrigger>
          {user && (
            <TabsTrigger id="tab-politica-auditoria" value="auditoria">
              <History className="h-4 w-4" />
              Auditoria da Conta
            </TabsTrigger>
          )}
        </TabsList>

        {/* ==================== SEÇÃO 1: PRIVACIDADE, CRIPTOGRAFIA & LGPD ==================== */}
        <TabsContent value="lgpd">
          <article className="space-y-7 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 text-base leading-7 text-[var(--ink)] sm:p-8 [&_h2]:mb-2 [&_h2]:text-lg [&_h2]:font-bold [&_h2]:text-[var(--ink)]">
            <section>
              <h2>Quem decide como seus dados são usados?</h2>
              {landingConfig.razaoSocial && <p>{landingConfig.razaoSocial} {landingConfig.cnpj}</p>}
              <p>A integradora solar decide por que e como usar os dados dos seus clientes. Para preparar projetos em nome dela, o AutoSolar IA atua como operador, seguindo suas instruções. Para as decisões próprias sobre gestão de contas e segurança do serviço, o responsável pelo AutoSolar IA atua como controlador.</p>
            </section>
            <section>
              <h2>Quais dados usamos e para quê?</h2>
              <ul className="list-disc space-y-2 pl-5">
                <li><strong>Conta e equipe.</strong> Nome, e-mail, telefone e CNPJ permitem identificar a empresa e administrar acessos. O registro profissional, a imagem da assinatura e o logotipo podem compor documentos técnicos.</li>
                <li><strong>Projetos.</strong> A integradora fornece nome, CPF ou CNPJ, contatos, endereço, unidade consumidora, faturas, tarifas, consumo, fotos e documentos para dimensionar o sistema e preparar propostas e pedidos de conexão.</li>
                <li><strong>Atendimento.</strong> Etapas, observações e situação do pagamento ajudam a equipe a acompanhar a contratação e a instalação.</li>
                <li><strong>Comunicações opcionais.</strong> Com sua autorização, usamos o e-mail da conta para novidades e ofertas. Você pode revogar a autorização no perfil a qualquer momento, sem afetar o serviço.</li>
                <li><strong>Declarações.</strong> Registramos a conta, a empresa, a data e a versão da declaração para documentar a ciência desta política, as escolhas de marketing e os avisos sobre projetos e exportações.</li>
                <li><strong>Segurança.</strong> Podemos registrar identificadores da conta, ações, datas e endereço IP para investigar incidentes e rastrear alterações.</li>
              </ul>
            </section>
            <section>
              <h2>Como funciona a leitura de faturas por IA?</h2>
              <p>Quando a integração está habilitada, a leitura automática pode enviar à OpenAI os primeiros 5.000 caracteres do texto extraído da fatura. Esse trecho pode conter nome, endereço, documento e número da unidade consumidora. A IA auxilia na extração de dados como consumo e tarifa. Confira os valores antes de prosseguir. O dimensionamento elétrico usa cálculos determinísticos.</p>
            </section>
            <section>
              <h2>O que autoriza o tratamento?</h2>
              <p>Conforme a finalidade, o controlador deve identificar a base aplicável do art. 7º da LGPD. Para prestar o serviço ao titular, pode ser a execução de contrato ou medidas preliminares a pedido dele. Outras hipóteses incluem obrigações legais ou regulatórias e exercício regular de direitos em processos. O uso de legítimo interesse para segurança exige avaliar necessidade, impacto e salvaguardas. Quando houver consentimento, ele deve ser específico e pode ser revogado.</p>
            </section>
            <section>
              <h2>Quem pode receber dados?</h2>
              <p>Além da equipe autorizada da integradora, fornecedores de infraestrutura podem processar dados para hospedar a aplicação, o banco e os arquivos. Conforme o ambiente, usamos armazenamento local, Supabase ou serviços compatíveis com S3. Quando você solicita uma nova senha, o Resend recebe o endereço de e-mail e o link temporário para entregar a mensagem. A integradora pode encaminhar documentos às distribuidoras e aos conselhos profissionais para registro e conexão.</p>
              <p className="mt-3">A hospedagem e a leitura por IA podem envolver tratamento fora do Brasil. Transferências internacionais exigem um mecanismo válido nos termos do art. 33 da LGPD e das regras da ANPD.</p>
            </section>
            <section>
              <h2>Como protegemos a conta e os documentos?</h2>
              <p>Usamos controles de acesso por empresa, criptografia de campos do cadastro de clientes e links temporários para arquivos privados. Os cookies de autenticação mantêm a sessão e permitem renová-la. Por padrão, os prazos são de 30 minutos para acesso e 14 dias para renovação, sujeitos à configuração. Bloquear esses cookies pode impedir o login.</p>
            </section>
            <section>
              <h2>Por quanto tempo os dados ficam registrados?</h2>
              <p>O prazo depende da finalidade e das obrigações aplicáveis. Ao fim do tratamento, os dados devem ser eliminados, salvo hipóteses de conservação do art. 16 da LGPD. O encerramento da conta não implica remoção imediata de registros de auditoria e cópias de segurança.</p>
              <p className="mt-3">A função de anonimização substitui campos de identificação em todos os projetos desse cliente na integradora e solicita a exclusão de anexos e fotos. Preserva dados técnicos. É preciso verificar separadamente outros registros, arquivos exportados e cópias já enviadas a terceiros.</p>
            </section>
            <section id="direitos" className="rounded-lg bg-[var(--surface-subtle)] p-4">
              <h2>Como exercer seus direitos?</h2>
              <p>Você pode pedir confirmação do tratamento, acesso, correção, portabilidade conforme a regulamentação e informações sobre compartilhamento. Pode solicitar anonimização, bloqueio ou eliminação de dados desnecessários, excessivos ou tratados em desacordo com a lei. Pode também consultar as consequências de negar consentimento, revogá-lo e pedir a eliminação dos dados tratados com essa base, ressalvadas as exceções legais.</p>
              <p className="mt-3">Para dados de projetos, procure a integradora que coletou a fatura. Para dados da conta, procure o responsável pelo AutoSolar IA pelo canal informado na contratação, se disponível. Indique o pedido e apenas os dados necessários para localizar o cadastro. Podemos solicitar confirmação de identidade. Nunca envie senhas.</p>
              {landingConfig.encarregado && <p>Encarregado — {landingConfig.encarregado}</p>}
              {landingConfig.emailPrivacidade && (
                <a className="inline-block break-all py-2 font-semibold underline" href={`mailto:${landingConfig.emailPrivacidade}`}>{landingConfig.emailPrivacidade}</a>
              )}
              <p className="mt-3">Se o controlador não atender ao pedido de forma satisfatória, você pode apresentar uma petição à <a className="underline" href="https://www.gov.br/anpd/pt-br">Autoridade Nacional de Proteção de Dados (ANPD)</a>.</p>
            </section>
          </article>
        </TabsContent>

        {/* ==================== SEÇÃO 2: CONFORMIDADE LEGAL & NORMATIVA (PDF / ENGENHARIA) ==================== */}
        <TabsContent value="conformidade" className="space-y-6">
          <Card className="border-[var(--amber-border)] bg-[var(--amber-bg)]/70">
            <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--navy-950)] text-[var(--amber-500)]">
                  <FileCheck2 className="h-5 w-5" />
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
                        <Icon className="h-4 w-4" />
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
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--success)]" />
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
                      <History className="h-4 w-4 text-[var(--amber-600)]" />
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
                    <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-600)]" />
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
        <div className="flex items-center justify-center py-20 text-sm text-[var(--ink-muted)] gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-[var(--amber-600)]" />
          Carregando Política de Privacidade e Conformidade...
        </div>
      }
    >
      <PoliticaDeDadosContent />
    </Suspense>
  );
}
