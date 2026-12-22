"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  BadgeCheck,
  Building2,
  CheckCircle2,
  LayoutDashboard,
  Loader2,
  Palette,
  PlusCircle,
  Save,
  Sparkles,
  UserCheck,
} from "lucide-react";

import { MarketingPreference } from "./MarketingPreference";
import { useAuth } from "@/components/auth/AuthProvider";
import { ImageUploadZone } from "@/components/profile/ImageUploadZone";
import {
  DEFAULT_PROPOSAL_BRANDING,
  ProposalBrandingPanel,
  ProposalLiveCoverPreview,
} from "@/components/proposal/ProposalBrandingPanel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import {
  getTechnicalProfile,
  resolveAssetUrl,
  saveTechnicalProfile,
  uploadProfileAsset,
} from "@/lib/api";
import { maskCNPJ, maskPhoneBR } from "@/lib/formatters";
import { PROFESSIONAL_TITLES, type TechnicalProfileInput } from "@/lib/types";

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
  const [form, setForm] = useState<TechnicalProfileInput>(INITIAL_FORM);
  const [isComplete, setIsComplete] = useState(false);
  const [justUnlockedOnboarding, setJustUnlockedOnboarding] = useState(false);
  const [loading, setLoading] = useState(true);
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
      .catch((err) => {
        if (mounted) {
          setFeedback({
            type: "error",
            text: err instanceof Error ? err.message : "Erro ao carregar o perfil técnico.",
          });
        }
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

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
    } catch (err) {
      setLogoStatus({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao enviar logotipo.",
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
    } catch (err) {
      setSignatureStatus({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao enviar assinatura PNG.",
      });
    } finally {
      setUploadingSignature(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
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
          text: "Perfil Técnico e identidade visual salvos! Todas as propostas, memoriais e pranchas usarão automaticamente estas configurações.",
        });
      }
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar o perfil técnico.",
      });
    } finally {
      setSaving(false);
    }
  }

  const resolvedLogo = resolveAssetUrl(form.logo_url);
  const resolvedSignature = resolveAssetUrl(form.signature_url);
  const isOnboardingMode = !loading && (!isComplete || Boolean(user && !user.profile_complete));

  return (
    <div className="space-y-6">
      {/* Banner de Primeiro Acesso / Configuração Inicial Obrigatória */}
      {isOnboardingMode && (
        <div
          id="profile-onboarding-banner"
          className="relative overflow-hidden rounded-2xl bg-[#11182B] p-6 text-white shadow-sm"
        >
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-12 -top-12 h-44 w-44 rounded-full bg-[#F5A114]/20 blur-3xl"
          />
          <div className="relative space-y-3">
            <div className="inline-flex items-center gap-1.5 rounded-full border border-[#F5A114]/40 bg-[#F5A114]/15 px-3 py-1 text-xs font-bold text-[#FBD38D]">
              <Sparkles className="h-3.5 w-3.5 text-[#F5A114]" />
              1º Passo Obrigatório · Configuração Inicial da Conta
            </div>
            <h2 className="font-display text-xl sm:text-2xl font-extrabold tracking-tight text-white">
              Configure seu Perfil Técnico e a Identidade Visual da sua Proposta
            </h2>
            <p className="max-w-3xl text-sm leading-relaxed text-slate-300">
              Antes de acessar o <strong className="text-white">Dashboard</strong> ou criar seu{" "}
              <strong className="text-white">Novo Projeto</strong>, preencha os dados da sua
              integradora, do Responsável Técnico e personalize o{" "}
              <strong className="text-[#FBD38D]">
                design, paleta de cores e logotipo das suas propostas comerciais
              </strong>
              . Você pode alterar essas configurações aqui sempre que quiser.
            </p>
            <div className="flex flex-wrap items-center gap-2 pt-1 text-xs font-semibold text-slate-200">
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-white/8 px-2.5 py-1">
                <Building2 className="h-3.5 w-3.5 text-[#F5A114]" />
                1. Dados da Empresa
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-white/8 px-2.5 py-1">
                <UserCheck className="h-3.5 w-3.5 text-[#F5A114]" />
                2. Responsável Técnico
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-white/8 px-2.5 py-1">
                <Palette className="h-3.5 w-3.5 text-[#F5A114]" />
                3. Design, Paleta de Cores &amp; Logo da Proposta
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Cabeçalho */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#0F172A]">
              Meu Perfil Técnico
            </h1>
            {!loading && (
              <Badge variant={isComplete ? "emerald" : "amber"}>
                {isComplete ? "Cadastro Completo" : "Configuração Pendente"}
              </Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-[#64748B]">
            Cadastre os dados da integradora, do responsável técnico e a identidade visual padrão das suas propostas comerciais.
          </p>
        </div>
      </div>

      {feedback && (
        <div
          id="profile-feedback-banner"
          className={`flex flex-col gap-3 rounded-xl border p-4 text-sm sm:flex-row sm:items-center sm:justify-between ${
            feedback.type === "success"
              ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]"
              : "border-red-200 bg-red-50 text-red-700"
          }`}
        >
          <div className="flex items-start gap-2.5">
            {feedback.type === "success" ? (
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-[#10B981]" />
            ) : (
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />
            )}
            <span className="font-medium">{feedback.text}</span>
          </div>

          {feedback.type === "success" && justUnlockedOnboarding && (
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button id="btn-onboarding-go-dashboard" asChild variant="outline" size="sm">
                <Link href="/dashboard">
                  <LayoutDashboard className="h-4 w-4" />
                  Ir para o Dashboard
                </Link>
              </Button>
              <Button id="btn-onboarding-go-new-project" asChild size="sm">
                <Link href="/projetos/novo">
                  <PlusCircle className="h-4 w-4" />
                  Criar Novo Projeto
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </Button>
            </div>
          )}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-16 text-sm text-[#64748B] gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
          Carregando perfil técnico...
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          <div className="xl:col-span-8 space-y-6">
            {/* Bloco 1: Dados da Empresa */}
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F172A] text-[#F59E0B]">
                    <Building2 className="h-4 w-4" />
                  </div>
                  <div>
                    <CardTitle>Dados da Empresa Integradora</CardTitle>
                    <CardDescription>
                      Identificação corporativa utilizada nos cabeçalhos das propostas e carimbos técnicos.
                    </CardDescription>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label htmlFor="company-name">Razão Social *</Label>
                    <Input
                      id="company-name"
                      required
                      placeholder="Ex: Energia Solar Paulista Engenharia Ltda"
                      value={form.company_name}
                      onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                    />
                  </div>

                  <div className="space-y-1.5">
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

                  <div className="space-y-1.5">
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

                  <div className="space-y-1.5 sm:col-span-2">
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
                  helperText="PNG, JPG ou WebP (recomendado PNG com fundo transparente, até 15 MB)"
                  accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
                  imageUrl={form.logo_url}
                  uploading={uploadingLogo}
                  statusMessage={logoStatus}
                  onFileSelected={handleUploadLogo}
                />
              </CardContent>
            </Card>

            {/* Bloco 2: Responsável Técnico */}
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F172A] text-[#F59E0B]">
                    <UserCheck className="h-4 w-4" />
                  </div>
                  <div>
                    <CardTitle>Dados do Responsável Técnico (RT)</CardTitle>
                    <CardDescription>
                      Credenciais profissionais (CREA / CFT) e assinatura digitalizada para homologação junto às concessionárias.
                    </CardDescription>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label htmlFor="engineer-name">Nome Completo do Responsável Técnico *</Label>
                    <Input
                      id="engineer-name"
                      required
                      placeholder="Ex: Lucas Henrique Madruga"
                      value={form.engineer_name}
                      onChange={(e) => setForm({ ...form, engineer_name: e.target.value })}
                    />
                  </div>

                  <div className="space-y-1.5">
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

                  <div className="space-y-1.5">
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

                  <div className="space-y-1.5 sm:col-span-2">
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

            {/* Identidade Visual Padrão das Propostas Comerciais */}
            <ProposalBrandingPanel
              branding={form.proposal_branding || DEFAULT_PROPOSAL_BRANDING}
              onChange={(next) => setForm((prev) => ({ ...prev, proposal_branding: next }))}
              logoUrl={form.logo_url}
              onUploadLogo={handleUploadLogo}
              uploadingLogo={uploadingLogo}
              compactMode
            />

            <div className="flex justify-end">
              <Button id="btn-save-profile" type="submit" size="lg" disabled={saving}>
                {saving ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Salvando Perfil...
                  </>
                ) : isOnboardingMode ? (
                  <>
                    <CheckCircle2 className="h-4 w-4" />
                    Salvar Perfil e Liberar Acesso
                    <ArrowRight className="h-4 w-4" />
                  </>
                ) : (
                  <>
                    <Save className="h-4 w-4" />
                    Salvar Perfil Técnico
                  </>
                )}
              </Button>
            </div>
          </div>

          {/* Coluna direita: Pré-visualizações ao vivo (Carimbo Técnico + Capa da Proposta PDF) */}
          <div className="xl:col-span-4">
            <div className="sticky top-6 space-y-5">
              <Card className="overflow-hidden">
                <CardHeader className="bg-[#0F172A] text-white">
                  <div className="flex items-center gap-2">
                    <BadgeCheck className="h-4 w-4 text-[#F59E0B]" />
                    <CardTitle className="text-white text-sm">
                      Pré-visualização do Carimbo Técnico
                    </CardTitle>
                  </div>
                  <CardDescription className="text-slate-400 text-xs">
                    Visual de referência para Memorial Descritivo e Diagrama Unifilar.
                  </CardDescription>
                </CardHeader>
                <CardContent className="p-5 space-y-4">
                  <div className="rounded-xl border border-[#CBD5E1] bg-white p-4 space-y-3">
                    <div className="flex items-center justify-between gap-3 border-b border-[#E2E8F0] pb-3">
                      <div className="min-w-0">
                        <p className="text-xs font-extrabold uppercase tracking-wide text-[#0F172A] truncate">
                          {form.company_name || "Razão Social da Integradora"}
                        </p>
                        <p className="mt-0.5 font-mono text-[11px] text-[#64748B]">
                          CNPJ: {form.cnpj || "00.000.000/0000-00"}
                        </p>
                        <p className="text-[11px] text-[#64748B] truncate">
                          {form.phone || "(00) 00000-0000"}
                        </p>
                      </div>
                      {resolvedLogo ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                          src={resolvedLogo}
                          alt="Logo preview"
                          className="h-10 max-w-[96px] object-contain shrink-0"
                        />
                      ) : (
                        <div className="flex h-10 w-20 shrink-0 items-center justify-center rounded-md border border-dashed border-[#CBD5E1] bg-[#F8FAFC] text-[10px] font-semibold text-[#94A3B8]">
                          LOGO
                        </div>
                      )}
                    </div>

                    <p className="text-[11px] text-[#64748B] leading-snug">
                      {form.address || "Endereço comercial da integradora"}
                    </p>

                    <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-center">
                      <div className="mx-auto flex h-14 items-center justify-center">
                        {resolvedSignature ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img
                            src={resolvedSignature}
                            alt="Assinatura preview"
                            className="max-h-12 max-w-[180px] object-contain"
                          />
                        ) : (
                          <span className="text-[11px] italic text-[#94A3B8]">
                            Assinatura digitalizada (PNG)
                          </span>
                        )}
                      </div>
                      <div className="mt-1 border-t border-[#CBD5E1] pt-1.5">
                        <p className="text-xs font-bold text-[#0F172A]">
                          {form.engineer_name || "Nome do Responsável Técnico"}
                        </p>
                        <p className="text-[11px] text-[#475569]">{form.professional_title}</p>
                        <p className="mt-0.5 font-mono text-[11px] text-[#64748B]">
                          {form.registration_number || "CREA / CFT"}
                          {form.rnp ? ` · RNP ${form.rnp}` : ""}
                        </p>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Prévia Ao Vivo da Capa da Proposta PDF */}
              <Card className="overflow-hidden border-[#CBD5E1]">
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Palette className="h-4 w-4 text-[#F59E0B]" />
                      <CardTitle className="text-sm">Prévia Ao Vivo da Proposta PDF</CardTitle>
                    </div>
                    <Badge variant="outline" className="text-[10px]">
                      {(form.proposal_branding || DEFAULT_PROPOSAL_BRANDING).proposal_type ===
                      "simple"
                        ? "Simples · 2 págs"
                        : "Detalhada · 5 págs"}
                    </Badge>
                  </div>
                  <CardDescription className="text-xs">
                    Atualiza em tempo real conforme o design, cores e logotipo escolhidos.
                  </CardDescription>
                </CardHeader>
                <CardContent className="pt-0">
                  <ProposalLiveCoverPreview
                    branding={form.proposal_branding || DEFAULT_PROPOSAL_BRANDING}
                    logoUrl={form.logo_url}
                    hideHeader
                    previewSummary={{
                      companyName: form.company_name || "Sua Integradora Solar",
                    }}
                  />
                </CardContent>
              </Card>
            </div>
          </div>
        </form>
      )}
      {!loading && user && <MarketingPreference key={user.usuario_id} />}
    </div>
  );
}
