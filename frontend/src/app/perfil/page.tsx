"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BadgeCheck,
  Building2,
  CheckCircle2,
  DatabaseBackup,
  LayoutDashboard,
  Mail,
  Palette,
  PlusCircle,
  Save,
  ShieldCheck,
  UserCheck,
} from "lucide-react";

import { MarketingPreference } from "./MarketingPreference";
import { SecondFactor } from "./SecondFactor";
import { BackupData } from "./BackupData";
import { PrivacyRights } from "./PrivacyRights";
import { BetaWelcome } from "@/components/dashboard/BetaOnboarding";
import { useAuth } from "@/components/auth/AuthProvider";
import { ImageUploadZone } from "@/components/profile/ImageUploadZone";
import { ThemePreferenceControl } from "@/components/theme/SystemThemeToggle";
import {
  DEFAULT_PROPOSAL_BRANDING,
  ProposalBrandingPanel,
  ProposalLiveCoverPreview,
} from "@/components/proposal/ProposalBrandingPanel";
import { Badge, Stamp } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  getTechnicalProfile,
  resolveAssetUrl,
  saveTechnicalProfile,
  uploadProfileAsset,
} from "@/lib/api";
import { maskCNPJ, maskPhoneBR } from "@/lib/formatters";
import { companyTerms, ProposalTermsFields, readTerms } from "@/components/proposal/ProposalTermsFields";
import { PROFESSIONAL_TITLES, type TechnicalProfileInput } from "@/lib/types";
import { cn } from "@/lib/utils";

type ProfileTab = "empresa" | "rt" | "proposta" | "comunicacoes" | "backup" | "direitos" | "seguranca";

const INITIAL_FORM: TechnicalProfileInput = {
  company_name: "",
  cnpj: "",
  logo_url: null,
  phone: "",
  address: "",
  engineer_name: "",
  professional_title: "Engenheiro Eletricista",
  registration_number: "",
  rnp: "",
  signature_url: null,
  proposal_branding: DEFAULT_PROPOSAL_BRANDING,
};

export default function TechnicalProfilePage() {
  const router = useRouter();
  const { user, refreshUser } = useAuth();
  const [activeTab, setActiveTab] = useState<ProfileTab>(user?.admin_mfa_pending ? "seguranca" : "empresa");
  const [form, setForm] = useState<TechnicalProfileInput>(INITIAL_FORM);
  const [isComplete, setIsComplete] = useState(false);
  const [justUnlockedOnboarding, setJustUnlockedOnboarding] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [saving, setSaving] = useState(false);
  const [uploadingLogo, setUploadingLogo] = useState(false);
  const [uploadingSignature, setUploadingSignature] = useState(false);
  const [logoStatus, setLogoStatus] = useState<{
    type: "success" | "warning" | "error";
    text: string;
  } | null>(null);
  const [signatureStatus, setSignatureStatus] = useState<{
    type: "success" | "warning" | "error";
    text: string;
  } | null>(null);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  useEffect(() => {
    let mounted = true;
    getTechnicalProfile()
      .then((profile) => {
        if (!mounted) return;
        setForm({
          company_name: profile.company_name || "",
          cnpj: profile.cnpj || "",
          logo_url: profile.logo_url,
          phone: profile.phone || "",
          address: profile.address || "",
          engineer_name: profile.engineer_name || "",
          professional_title: profile.professional_title || "Engenheiro Eletricista",
          registration_number: profile.registration_number || "",
          rnp: profile.rnp || "",
          signature_url: profile.signature_url,
          proposal_branding: profile.proposal_branding || DEFAULT_PROPOSAL_BRANDING,
        });
        setIsComplete(profile.is_complete);
      })
      .catch(() => {
        if (mounted) setLoadFailed(true);
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [reloadKey]);

  async function handleUploadLogo(file: File) {
    setUploadingLogo(true);
    setLogoStatus(null);
    try {
      const res = await uploadProfileAsset("logo", file);
      setForm((prev) => ({ ...prev, logo_url: res.file_url }));
      setLogoStatus({
        type: "success",
        text: `Logotipo "${res.original_filename}" salvo com sucesso.`,
      });
    } catch {
      setLogoStatus({
        type: "error",
        text: "Erro ao enviar logotipo.",
      });
    } finally {
      setUploadingLogo(false);
    }
  }

  async function handleUploadSignature(file: File) {
    setUploadingSignature(true);
    setSignatureStatus(null);
    try {
      const res = await uploadProfileAsset("signature", file);
      setForm((prev) => ({ ...prev, signature_url: res.file_url }));
      if (res.warning) {
        setSignatureStatus({ type: "warning", text: res.warning });
      } else {
        setSignatureStatus({
          type: "success",
          text: `Assinatura PNG transparente verificada ("${res.original_filename}").`,
        });
      }
    } catch {
      setSignatureStatus({
        type: "error",
        text: "Erro ao enviar assinatura PNG.",
      });
    } finally {
      setUploadingSignature(false);
    }
  }

  function focusFieldById(fieldId: string) {
    window.requestAnimationFrame(() => {
      const el = document.getElementById(fieldId);
      if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "center" });
        el.focus();
      }
    });
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    const empresaChecks: Array<[string, string, string]> = [
      [form.company_name, "company-name", "Razão Social"],
      [form.cnpj, "company-cnpj", "CNPJ"],
      [form.phone, "company-phone", "Telefone / WhatsApp"],
      [form.address, "company-address", "Endereço Comercial Completo"],
    ];
    for (const [val, fieldId, label] of empresaChecks) {
      if (!val.trim()) {
        setActiveTab("empresa");
        setFeedback({
          type: "error",
          text: `Preencha o campo obrigatório "${label}" na aba Empresa antes de salvar.`,
        });
        focusFieldById(fieldId);
        return;
      }
    }

    const rtChecks: Array<[string, string, string]> = [
      [form.engineer_name, "engineer-name", "Nome Completo do Responsável Técnico"],
      [form.registration_number, "registration-number", "Nº Registro CREA / CFT"],
    ];
    for (const [val, fieldId, label] of rtChecks) {
      if (!val.trim()) {
        setActiveTab("rt");
        setFeedback({
          type: "error",
          text: `Preencha o campo obrigatório "${label}" na aba Responsável Técnico antes de salvar.`,
        });
        focusFieldById(fieldId);
        return;
      }
    }

    const palette = form.proposal_branding || DEFAULT_PROPOSAL_BRANDING;
    for (const [key, label] of [
      ["primary_color", "Cor principal"], ["accent_color", "Faixas"], ["highlight_color", "Gráficos"],
    ] as const) {
      if (!/^#[0-9a-f]{6}$/i.test(palette[key])) {
        setActiveTab("proposta");
        setFeedback({ type: "error", text: `Confira o campo “${label}” da proposta. Use o formato #123ABC.` });
        focusFieldById("color-" + key);
        return;
      }
    }
    const invalid = document.querySelector<HTMLInputElement>("#proposal-defaults input:invalid");
    if (invalid) {
      setActiveTab("proposta");
      setFeedback({ type: "error", text: `Confira ${invalid.labels?.[0]?.textContent || "as condições da proposta"}. ${invalid.validationMessage}` });
      focusFieldById(invalid.id);
      return;
    }

    const wasIncomplete = !isComplete || Boolean(user && !user.profile_complete);
    setSaving(true);
    setFeedback(null);
    try {
      const saved = await saveTechnicalProfile(form);
      setIsComplete(saved.is_complete);
      await refreshUser();

      if (wasIncomplete && saved.is_complete) {
        setJustUnlockedOnboarding(true);
        setFeedback({
          type: "success",
          text: "Tudo pronto! Seu Perfil Técnico e a identidade visual das propostas foram salvos. Seu acesso ao Dashboard e à criação de projetos foi liberado.",
        });
        router.replace("/perfil");
        if (typeof window !== "undefined") {
          window.scrollTo({ top: 0, behavior: "smooth" });
        }
      } else {
        setFeedback({
          type: "success",
          text: "Perfil salvo. As novas propostas usarão as condições padrão da integradora.",
        });
      }
    } catch {
      setFeedback({
        type: "error",
        text: "Erro ao salvar o perfil técnico.",
      });
    } finally {
      setSaving(false);
    }
  }

  const resolvedLogo = resolveAssetUrl(form.logo_url);
  const resolvedSignature = resolveAssetUrl(form.signature_url);
  const isOnboardingMode = !loading && !loadFailed && (!isComplete || Boolean(user && !user.profile_complete));
  const empresaReady = Boolean(
    form.company_name.trim() && form.cnpj.trim() && form.phone.trim() && form.address.trim(),
  );
  const rtReady = Boolean(form.engineer_name.trim() && form.registration_number.trim());

  const tabs: Array<{
    id: ProfileTab;
    label: string;
    Icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
    ready?: boolean;
  }> = [
    { id: "empresa", label: "Empresa", Icon: Building2, ready: empresaReady },
    { id: "rt", label: "Responsável Técnico", Icon: UserCheck, ready: rtReady },
    { id: "proposta", label: "Identidade da Proposta", Icon: Palette },
    { id: "comunicacoes", label: "Comunicações", Icon: Mail },
    { id: "seguranca", label: "Segurança", Icon: ShieldCheck },
    { id: "backup", label: "Backup e Dados", Icon: DatabaseBackup },
    { id: "direitos", label: "Privacidade e dados", Icon: ShieldCheck },
  ];

  return (
    <div className="@container/profile min-w-0 space-y-6 [overflow-wrap:anywhere]">
      {isOnboardingMode && user?.plano === "beta_convite" && (
        <BetaWelcome key={user.usuario_id} user={user} ready={false} />
      )}
      {/* Banner de Primeiro Acesso / Configuração Inicial Obrigatória */}
      {isOnboardingMode && (
        <section
          id="profile-onboarding-banner"
          className="overflow-hidden rounded-[var(--radius-sheet)] border border-[var(--chrome-dark)] border-b-2 border-b-[var(--amber-500)] bg-[var(--chrome-dark)] p-6 text-[var(--on-dark)]"
        >
          <div className="space-y-3">
            <p className="text-xs font-semibold text-[var(--amber-400)]">
              Configuração inicial obrigatória da conta
            </p>
            <h2 className="font-sans text-xl font-bold tracking-[-0.025em] text-[var(--on-dark)] sm:text-2xl">
              Configure seu Perfil Técnico e a Identidade Visual da sua Proposta
            </h2>
            <p className="max-w-3xl text-sm leading-relaxed text-[var(--on-dark)]/80">
              Antes de acessar o <strong className="text-[var(--on-dark)]">Dashboard</strong> ou
              criar seu <strong className="text-[var(--on-dark)]">Novo Projeto</strong>, preencha os
              dados da sua integradora, do Responsável Técnico e personalize o{" "}
              <strong className="text-[var(--amber-400)]">
                formato, cor de destaque e logotipo das suas propostas comerciais
              </strong>
              . Você pode alterar essas configurações aqui sempre que quiser.
            </p>
            <div className="flex flex-wrap items-center gap-2 pt-1 text-xs font-semibold">
              <button
                type="button"
                id="profile-start"
                onClick={() => setActiveTab("empresa")}
                className="app-focus-dark inline-flex min-h-10 cursor-pointer items-center gap-1.5 rounded-[var(--radius-control)] border border-[var(--on-dark)]/20 bg-[var(--chrome-dark-elevated)] px-3 py-1.5 text-[var(--on-dark)] hover:border-[var(--amber-500)]"
              >
                <Building2 className="h-3.5 w-3.5 text-[var(--amber-400)]" aria-hidden="true" />
                1. Dados da Empresa
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("rt")}
                className="app-focus-dark inline-flex min-h-10 cursor-pointer items-center gap-1.5 rounded-[var(--radius-control)] border border-[var(--on-dark)]/20 bg-[var(--chrome-dark-elevated)] px-3 py-1.5 text-[var(--on-dark)] hover:border-[var(--amber-500)]"
              >
                <UserCheck className="h-3.5 w-3.5 text-[var(--amber-400)]" aria-hidden="true" />
                2. Responsável Técnico
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("proposta")}
                className="app-focus-dark inline-flex min-h-10 cursor-pointer items-center gap-1.5 rounded-[var(--radius-control)] border border-[var(--on-dark)]/20 bg-[var(--chrome-dark-elevated)] px-3 py-1.5 text-[var(--on-dark)] hover:border-[var(--amber-500)]"
              >
                <Palette className="h-3.5 w-3.5 text-[var(--amber-400)]" aria-hidden="true" />
                3. Design, Paleta e Logo da Proposta
              </button>
            </div>
          </div>
        </section>
      )}

      {/* Cabeçalho */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-sans text-2xl font-bold tracking-[-0.03em] text-[var(--ink)] sm:text-3xl">
              Meu Perfil Técnico
            </h1>
            {!loading && !loadFailed && (
              <Stamp
                status={isComplete ? "pronto" : "pendencia"}
                label={isComplete ? "Cadastro completo" : "Configuração pendente"}
              />
            )}
          </div>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            Cadastre os dados da integradora, do responsável técnico e a identidade visual padrão das suas propostas comerciais.
          </p>
        </div>
      </div>

      {/* Preferência de aparência compartilhada com a página inicial */}
      <Card>
        <CardContent className="space-y-3 p-4">
          <div>
            <p className="text-sm font-semibold text-[var(--ink)]">Aparência da plataforma</p>
            <p className="text-xs text-[var(--ink-muted)]">
              Vale para a jornada, o painel e a página inicial. Pranchas, diagramas e PDFs permanecem sempre claros.
            </p>
          </div>
          <ThemePreferenceControl />
        </CardContent>
      </Card>

      {feedback && (
        <StatusAlert
          id="profile-feedback-banner"
          severity={feedback.type === "success" ? "success" : "blocking"}
          severityLabel={feedback.type === "success" ? "Salvo" : "Atenção"}
          title={feedback.type === "success" ? "Configurações atualizadas" : "Revise os dados obrigatórios"}
          description={feedback.text}
          action={
            feedback.type === "success" && justUnlockedOnboarding ? (
              <div className="flex flex-wrap items-center gap-2">
                <Button id="btn-onboarding-go-dashboard" asChild variant="outline" size="sm" className="min-h-11">
                  <Link href="/dashboard">
                    <LayoutDashboard className="h-4 w-4" aria-hidden="true" />
                    Ir para o Dashboard
                  </Link>
                </Button>
                <Button id="btn-onboarding-go-new-project" asChild size="sm" className="min-h-11">
                  <Link href="/projetos/novo">
                    <PlusCircle className="h-4 w-4" aria-hidden="true" />
                    {user?.plano === "beta_convite" ? "Criar primeiro projeto" : "Criar Novo Projeto"}
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </Button>
              </div>
            ) : undefined
          }
        />
      )}

      {/* Navegação por assunto (evita formulário infinito) */}
      {!loading && (
        <div
          role="tablist"
          aria-label="Seções do perfil técnico e configurações"
          className="surface-sheet grid grid-cols-2 gap-1.5 p-1.5 @min-[36rem]/profile:grid-cols-12 @min-[64rem]/profile:grid-cols-7"
        >
          {tabs.map(({ id, label, Icon, ready }) => {
            const selected = activeTab === id;
            return (
              <button
                key={id}
                id={`tab-perfil-${id}`}
                role="tab"
                type="button"
                aria-selected={selected}
                onClick={() => setActiveTab(id)}
                className={cn(
                  "app-focus inline-flex min-h-11 min-w-0 flex-col cursor-pointer items-center justify-center gap-1.5 rounded-[var(--radius-control)] px-1 py-2 text-xs font-semibold transition-colors duration-[var(--duration-quick)]",
                  "last:col-span-2",
                  "@min-[36rem]/profile:col-span-3 @min-[36rem]/profile:last:col-span-3 @min-[36rem]/profile:[&:nth-child(-n+3)]:col-span-4",
                  "@min-[64rem]/profile:col-span-1 @min-[64rem]/profile:last:col-span-1 @min-[64rem]/profile:[&:nth-child(-n+3)]:col-span-1",
                  selected
                    ? "border border-[var(--active-border)] bg-[var(--active-bg)] text-[var(--active-fg)]"
                    : "text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]",
                )}
              >
                <Icon
                  className={cn(
                    "h-4 w-4 shrink-0",
                    selected ? "text-[var(--amber-400)]" : "text-[var(--ink-muted)]",
                  )}
                  aria-hidden={true}
                />
                <span className="text-balance">{label}</span>
                {isOnboardingMode && typeof ready === "boolean" && (
                  <span
                    className={cn(
                      "rounded-[var(--radius-stamp)] border px-1.5 py-0.5 text-[10px] font-semibold leading-none",
                      ready
                        ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
                        : selected
                          ? "border-[var(--amber-400)] bg-[var(--chrome-dark-elevated)] text-[var(--amber-400)]"
                          : "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
                    )}
                  >
                    {ready ? "Conferido" : "Pendente"}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}

      {loading ? (
        <SkeletonGroup label="Carregando perfil técnico…" className="grid min-w-0 grid-cols-1 gap-6">
          <div className="surface-sheet space-y-4 p-6">
            <Skeleton className="h-6 w-56" />
            <Skeleton className="h-11 w-full" />
            <div className="grid grid-cols-2 gap-4">
              <Skeleton className="h-11 w-full" />
              <Skeleton className="h-11 w-full" />
            </div>
            <Skeleton className="h-32 w-full" />
          </div>
          <div className="surface-sheet h-72" />
        </SkeletonGroup>
      ) : activeTab === "seguranca" ? (
        user && <SecondFactor key={user.usuario_id} />
      ) : activeTab === "backup" ? (
        user && <BackupData key={user.usuario_id} userId={user.usuario_id} />
      ) : activeTab === "direitos" ? (
        user && <PrivacyRights key={user.usuario_id} userId={user.usuario_id} />
      ) : activeTab === "comunicacoes" ? (
        <div className="w-full">
          {user && <MarketingPreference key={user.usuario_id} />}
        </div>
      ) : loadFailed ? (
        <StatusAlert
          severity="blocking"
          title="Não foi possível carregar o perfil técnico"
          description="Verifique sua conexão e tente novamente."
          action={
            <Button type="button" onClick={() => {
              setLoading(true);
              setLoadFailed(false);
              setReloadKey((k) => k + 1);
            }}>
              Tentar novamente
            </Button>
          }
        />
      ) : (
        <>
          <form onSubmit={handleSubmit} noValidate className="min-w-0 space-y-6">
            {/* Aba 1: Dados da Empresa */}
            <div hidden={activeTab !== "empresa"}>
              <Card>
                <CardHeader className="border-b border-[var(--border)] pb-4">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-control)] bg-[var(--chrome-dark)] text-[var(--amber-400)]">
                      <Building2 className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <div>
                      <CardTitle className="font-sans">Dados da Empresa Integradora</CardTitle>
                      <CardDescription className="text-xs">
                        Identificação corporativa utilizada nos cabeçalhos das propostas e carimbos técnicos.
                      </CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4 p-5">
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div className="space-y-2 sm:col-span-2">
                      <Label htmlFor="company-name">Razão Social *</Label>
                      <Input
                        id="company-name"
                        required
                        placeholder="Ex: Energia Solar Paulista Engenharia Ltda"
                        value={form.company_name}
                        onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                      />
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="company-cnpj">CNPJ *</Label>
                      <Input
                        id="company-cnpj"
                        required
                        placeholder="00.000.000/0000-00"
                        className="font-mono"
                        value={form.cnpj}
                        onChange={(e) => setForm({ ...form, cnpj: maskCNPJ(e.target.value) })}
                      />
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="company-phone">Telefone / WhatsApp *</Label>
                      <Input
                        id="company-phone"
                        required
                        placeholder="(19) 99999-9999"
                        className="font-mono"
                        value={form.phone}
                        onChange={(e) => setForm({ ...form, phone: maskPhoneBR(e.target.value) })}
                      />
                    </div>

                    <div className="space-y-2 sm:col-span-2">
                      <Label htmlFor="company-address">Endereço Comercial Completo *</Label>
                      <Input
                        id="company-address"
                        required
                        placeholder="Av. Brasil, 1500 - Sala 402, Campinas - SP, CEP 13070-178"
                        value={form.address}
                        onChange={(e) => setForm({ ...form, address: e.target.value })}
                      />
                    </div>
                  </div>

                  <Separator className="my-2" />

                  <ImageUploadZone
                    id="logo-upload-input"
                    label="Logotipo da Empresa"
                    helperText="PNG, JPG ou WebP (recomendado fundo transparente, até 15 MB)"
                    accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
                    imageUrl={form.logo_url}
                    uploading={uploadingLogo}
                    statusMessage={logoStatus}
                    onFileSelected={handleUploadLogo}
                  />
                </CardContent>
              </Card>
            </div>

            {/* Aba 2: Responsável Técnico */}
            <div hidden={activeTab !== "rt"}>
              <Card>
                <CardHeader className="border-b border-[var(--border)] pb-4">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-control)] bg-[var(--chrome-dark)] text-[var(--amber-400)]">
                      <UserCheck className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <div>
                      <CardTitle className="font-sans">Dados do Responsável Técnico (RT)</CardTitle>
                      <CardDescription className="text-xs">
                        Credenciais profissionais (CREA / CFT) e assinatura digitalizada para homologação junto às concessionárias.
                      </CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4 p-5">
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div className="space-y-2 sm:col-span-2">
                      <Label htmlFor="engineer-name">Nome Completo do Responsável Técnico *</Label>
                      <Input
                        id="engineer-name"
                        required
                        placeholder="Ex: Lucas Henrique Madruga"
                        value={form.engineer_name}
                        onChange={(e) => setForm({ ...form, engineer_name: e.target.value })}
                      />
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="professional-title">Título Profissional *</Label>
                      <Select
                        id="professional-title"
                        value={form.professional_title}
                        onChange={(e) => setForm({ ...form, professional_title: e.target.value })}
                      >
                        {PROFESSIONAL_TITLES.map((title) => (
                          <option key={title} value={title}>
                            {title}
                          </option>
                        ))}
                      </Select>
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="registration-number">Nº Registro CREA / CFT *</Label>
                      <Input
                        id="registration-number"
                        required
                        placeholder="Ex: CREA-SP 5069184210 ou CFT-BR 0123456"
                        className="font-mono"
                        value={form.registration_number}
                        onChange={(e) => setForm({ ...form, registration_number: e.target.value })}
                      />
                    </div>

                    <div className="space-y-2 sm:col-span-2">
                      <Label htmlFor="engineer-rnp">RNP (Registro Nacional do Profissional)</Label>
                      <Input
                        id="engineer-rnp"
                        placeholder="Ex: 2614987321 (opcional para CFT)"
                        className="font-mono"
                        value={form.rnp}
                        onChange={(e) => setForm({ ...form, rnp: e.target.value })}
                      />
                    </div>
                  </div>

                  <Separator className="my-2" />

                  <ImageUploadZone
                    id="signature-upload-input"
                    label="Assinatura Digitalizada (PNG Transparente)"
                    helperText="Envie exclusivamente em PNG com fundo transparente para inserção limpa nos memoriais e pranchas"
                    accept=".png,image/png"
                    imageUrl={form.signature_url}
                    checkerboard
                    uploading={uploadingSignature}
                    statusMessage={signatureStatus}
                    onFileSelected={handleUploadSignature}
                  />
                </CardContent>
              </Card>
            </div>

            {/* Aba 3: Identidade Visual da Proposta */}
            <div hidden={activeTab !== "proposta"}>
              <ProposalBrandingPanel
                branding={form.proposal_branding || DEFAULT_PROPOSAL_BRANDING}
                onChange={(next) => setForm((prev) => ({ ...prev, proposal_branding: next }))}
                logoUrl={form.logo_url}
                onUploadLogo={handleUploadLogo}
                uploadingLogo={uploadingLogo}
                compactMode
              />
              {logoStatus && <p role="status" className="mt-3 text-sm">{logoStatus.text}</p>}
              <div id="proposal-defaults" className="mt-5">
                <ProposalTermsFields
                  defaults
                  profile={form}
                  terms={readTerms(form.proposal_branding?.default_terms ?? {})}
                  flush={() => {}}
                  change={(patch) => setForm(prev => {
                    const branding = prev.proposal_branding ?? DEFAULT_PROPOSAL_BRANDING;
                    const default_terms = companyTerms({ ...branding.default_terms, ...patch });
                    return { ...prev, proposal_branding: { ...branding, default_terms } };
                  })}
                />
              </div>
            </div>

            <div className="surface-sheet flex flex-wrap items-center justify-between gap-3 p-4">
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                {activeTab === "empresa" && (
                  <Button className="max-w-full whitespace-normal" type="button" variant="outline" onClick={() => setActiveTab("rt")}>
                    Próxima seção: Responsável Técnico
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                )}
                {activeTab === "rt" && (
                  <Button className="max-w-full whitespace-normal" type="button" variant="outline" onClick={() => setActiveTab("proposta")}>
                    Próxima seção: Identidade da Proposta
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                )}
              </div>

              <Button className="max-w-full whitespace-normal" id="btn-save-profile" type="submit" size="lg" loading={saving}>
                {!saving &&
                  (isOnboardingMode ? (
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Save className="h-4 w-4" aria-hidden="true" />
                  ))}
                {saving
                  ? "Salvando Perfil…"
                  : isOnboardingMode
                    ? "Salvar Perfil e Liberar Acesso"
                    : "Salvar Perfil Técnico"}
                {!saving && isOnboardingMode && (
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                )}
              </Button>
            </div>
          </form>

          <div className="grid min-w-0 gap-5 @min-[48rem]/profile:grid-cols-2">
              <Card className="overflow-hidden">
                <CardHeader className="border-b border-[var(--amber-500)] bg-[var(--chrome-dark)] text-[var(--on-dark)]">
                  <div className="flex items-center gap-2">
                    <BadgeCheck className="h-4 w-4 text-[var(--amber-400)]" aria-hidden="true" />
                    <CardTitle className="font-sans text-sm text-[var(--on-dark)]">
                      Pré-visualização do Carimbo Técnico
                    </CardTitle>
                  </div>
                  <CardDescription className="text-xs text-[var(--on-dark)]/75">
                    Visual de referência para Memorial Descritivo e Diagrama Unifilar.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4 p-5">
                  <div
                    data-document-paper="true"
                    className="document-paper space-y-3 rounded-none border border-[#111111] bg-[#FFFFFF] p-4 font-sans text-[#111111]"
                  >
                    <div className="flex items-center justify-between gap-3 border-b border-[#111111] pb-3">
                      <div className="min-w-0">
                        <p className="truncate text-xs font-bold uppercase tracking-wide text-[#111111]">
                          {form.company_name || "Razão Social da Integradora"}
                        </p>
                        <p className="mt-0.5 font-mono text-[11px] text-[#333333]">
                          CNPJ: {form.cnpj || "00.000.000/0000-00"}
                        </p>
                        <p className="truncate font-mono text-[11px] text-[#333333]">
                          {form.phone || "(00) 00000-0000"}
                        </p>
                      </div>
                      {resolvedLogo ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                          src={resolvedLogo}
                          alt="Prévia do logotipo da integradora"
                          className="h-10 max-w-[96px] shrink-0 object-contain"
                        />
                      ) : (
                        <span className="shrink-0 text-[10px] font-medium text-[#555555]">
                          Sem logotipo
                        </span>
                      )}
                    </div>

                    <p className="text-[11px] leading-snug text-[#333333]">
                      {form.address || "Endereço comercial da integradora"}
                    </p>

                    <div className="border-t border-[#CCCCCC] pt-3 text-center">
                      <div className="mx-auto flex h-14 items-center justify-center">
                        {resolvedSignature && (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img
                            src={resolvedSignature}
                            alt="Prévia da assinatura do responsável técnico"
                            className="max-h-12 max-w-[180px] object-contain"
                          />
                        )}
                      </div>
                      <div className="mt-1 border-t border-[#111111] pt-1.5">
                        <p className="text-xs font-bold text-[#111111]">
                          {form.engineer_name || "Nome do Responsável Técnico"}
                        </p>
                        <p className="text-[11px] text-[#333333]">
                          {form.professional_title}
                        </p>
                        <p className="mt-0.5 font-mono text-[11px] text-[#333333]">
                          {form.registration_number || "CREA / CFT"}
                          {form.rnp ? ` · RNP ${form.rnp}` : ""}
                        </p>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Prévia Ao Vivo da Capa da Proposta PDF */}
              <Card className="overflow-hidden">
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Palette className="h-4 w-4 text-[var(--amber-600)]" aria-hidden="true" />
                      <CardTitle className="font-sans text-sm">
                        Prévia Ao Vivo da Proposta PDF
                      </CardTitle>
                    </div>
                    <Badge variant="outline" className="text-[10.5px]">
                      {(form.proposal_branding || DEFAULT_PROPOSAL_BRANDING).proposal_type ===
                      "simple"
                        ? "Simples · 5 págs"
                        : "Detalhada · 6 págs"}
                    </Badge>
                  </div>
                  <CardDescription className="text-xs">
                    Confira a paleta, o contato e o logotipo em papel claro.
                  </CardDescription>
                </CardHeader>
                <CardContent className="pt-0">
                  <ProposalLiveCoverPreview
                    branding={form.proposal_branding || DEFAULT_PROPOSAL_BRANDING}
                    logoUrl={form.logo_url}
                    hideHeader
                    previewSummary={{
                      companyName: form.company_name,
                      phone: form.phone,
                    }}
                  />
                </CardContent>
              </Card>
          </div>
        </>
      )}
    </div>
  );
}
