"use client";

import React, { useRef } from "react";
import Link from "next/link";
import {
  BookmarkCheck,
  FileSpreadsheet,
  FileText,
  Image as ImageIcon,
  Loader2,
  Palette,
  RotateCcw,
  Scale,
  Sparkles,
  Upload,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { resolveAssetUrl } from "@/lib/api";
import type {
  ProposalBrandingConfig,
  ProposalDetailMode,
} from "@/lib/types";
import { cn } from "@/lib/utils";

export const DEFAULT_PROPOSAL_BRANDING: ProposalBrandingConfig = {
  proposal_type: "detailed",
  design_template: "solar_tech",
  primary_color: "#11182B",
  accent_color: "#F5A114",
  highlight_color: "#10B981",
  show_company_logo: true,
};

const HEX_RE = /^#[0-9A-Fa-f]{6}$/;

// Mesma redução de luminosidade usada por _palette no PDF em papel claro.
function paperInk(value: string) {
  let [r, g, b] = [1, 3, 5].map(i => parseInt(value.slice(i, i + 2), 16));
  while (r * .2126 + g * .7152 + b * .0722 > 92 || Math.max(r, g, b) > 155) {
    [r, g, b] = [r, g, b].map(channel => Math.floor(channel * .85));
  }
  return `rgb(${r}, ${g}, ${b})`;
}

export interface ProposalPreviewSummary {
  companyName: string;
  phone?: string;
  clientName: string;
  projectCode: string;
  systemPowerKwp: number;
  finalPriceBrl: number;
  annualSavingsBrl: number;
  billReductionPct: number;
  simplePaybackLabel: string;
  utilityCompany: string;
}

interface ProposalBrandingPanelProps {
  branding: ProposalBrandingConfig;
  onChange: (next: ProposalBrandingConfig) => void;
  logoUrl: string | null;
  onUploadLogo?: (file: File) => Promise<void>;
  uploadingLogo?: boolean;
  onSaveAsCompanyDefault?: () => Promise<void>;
  savingDefault?: boolean;
  previewSummary?: ProposalPreviewSummary;
  legalReferences?: string[];
  compactMode?: boolean;
}

export function ProposalBrandingPanel({
  branding,
  onChange,
  logoUrl,
  onUploadLogo,
  uploadingLogo = false,
  onSaveAsCompanyDefault,
  savingDefault = false,
  previewSummary,
  compactMode = false,
}: ProposalBrandingPanelProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const resolvedLogo = resolveAssetUrl(logoUrl);

  function updateField<K extends keyof ProposalBrandingConfig>(
    key: K,
    value: ProposalBrandingConfig[K],
  ) {
    onChange({ ...branding, [key]: value });
  }

  function handleColorTextChange(
    key: "primary_color" | "accent_color" | "highlight_color",
    raw: string,
  ) {
    const cleaned = raw.startsWith("#") ? raw.slice(0, 7) : `#${raw.slice(0, 6)}`;
    onChange({ ...branding, [key]: cleaned.toUpperCase() });
  }

  async function handleFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file && onUploadLogo) {
      await onUploadLogo(file);
    }
    e.target.value = "";
  }

  return (
    <Card className="border-[var(--line)]">
      <CardHeader className="pb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--navy-950)] text-[var(--amber-600)]">
              <Palette className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle>Personalização Visual &amp; Formato da Proposta</CardTitle>
                <Badge variant="amber">
                  <Sparkles className="h-3 w-3" aria-hidden="true" />
                  Identidade da Integradora
                </Badge>
              </div>
              <CardDescription>
                Defina o formato, as cores e o logotipo. O PDF sempre usa papel claro.
              </CardDescription>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onChange({ ...branding, ...DEFAULT_PROPOSAL_BRANDING })}
              title="Restaurar cores e formato padrão"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Padrão
            </Button>
            {onSaveAsCompanyDefault && (
              <Button
                id="btn-save-branding-default"
                type="button"
                variant="outline"
                size="sm"
                disabled={savingDefault}
                onClick={onSaveAsCompanyDefault}
              >
                {savingDefault ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <BookmarkCheck className="h-3.5 w-3.5 text-[var(--success)]" aria-hidden="true" />
                )}
                Salvar como Padrão da Empresa
              </Button>
            )}
          </div>
        </div>
      </CardHeader>

      <CardContent>
        <div className={cn("grid grid-cols-1 gap-6", !compactMode && "xl:grid-cols-12")}>
          {/* COLUNA DE CONTROLES */}
          <div className={cn("space-y-5", !compactMode && "xl:col-span-7")}>
            {/* 1. Tipo de Proposta: Simples vs Detalhada */}
            <div className="space-y-2">
              <Label className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                1. Tipo de Proposta (Profundidade do Documento)
              </Label>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {(
                  [
                    {
                      id: "simple" as ProposalDetailMode,
                      title: "Proposta Simples (Executiva)",
                      pages: "5 páginas A4",
                      desc: "Resumo, geração, sistema, condições e aceite.",
                      icon: FileText,
                    },
                    {
                      id: "detailed" as ProposalDetailMode,
                      title: "Proposta Detalhada (Completa)",
                      pages: "6 páginas A4",
                      desc: "Inclui uma página de desempenho e o gráfico do saldo estimado em 25 anos.",
                      icon: FileSpreadsheet,
                    },
                  ] as const
                ).map((item) => {
                  const active = branding.proposal_type === item.id;
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.id}
                      id={`btn-proposal-type-${item.id}`}
                      type="button"
                      onClick={() => updateField("proposal_type", item.id)}
                      className={cn(
                        "flex flex-col items-start rounded-xl border p-3.5 text-left transition-colors duration-[var(--duration-quick)] cursor-pointer",
                        active
                          ? "border-[var(--navy-950)] bg-[var(--surface-subtle)] ring-2 ring-[var(--amber-500)]/40"
                          : "border-[var(--border)] bg-[var(--surface)] hover:border-[var(--ink-muted)]",
                      )}
                    >
                      <div className="flex w-full items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span
                            className={cn(
                              "flex h-7 w-7 items-center justify-center rounded-lg",
                              active ? "bg-[var(--navy-950)] text-[var(--amber-600)]" : "bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
                            )}
                          >
                            <Icon className="h-4 w-4" aria-hidden="true" />
                          </span>
                          <span className="text-sm font-bold text-[var(--ink)]">{item.title}</span>
                        </div>
                        <Badge variant={active ? "amber" : "outline"} className="text-[10px]">
                          {item.pages}
                        </Badge>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-[var(--ink-muted)]">{item.desc}</p>
                    </button>
                  );
                })}
              </div>
            </div>

            <fieldset className="min-w-0 space-y-3">
              <legend className="text-sm font-semibold">2. Cores da proposta</legend>
              <div className="grid gap-3 sm:grid-cols-3">
                {([
                  ["primary_color", "Cor principal"],
                  ["accent_color", "Faixas"],
                  ["highlight_color", "Gráficos"],
                ] as const).map(([key, label]) => (
                  <div className="min-w-0 space-y-2" key={key}>
                    <Label htmlFor={`color-${key}`}>{label}</Label>
                    <div className="flex items-center gap-2">
                      <input type="color" aria-label={`Escolher cor para ${label}`}
                        value={HEX_RE.test(branding[key]) ? branding[key] : DEFAULT_PROPOSAL_BRANDING[key]}
                        className="size-11 shrink-0 cursor-pointer"
                        onChange={e => updateField(key, e.target.value.toUpperCase())} />
                      <Input id={`color-${key}`} value={branding[key]} maxLength={7} className="min-w-0 px-2"
                        aria-invalid={!HEX_RE.test(branding[key])}
                        onChange={e => handleColorTextChange(key, e.target.value)} />
                    </div>
                  </div>
                ))}
              </div>
              <p className="text-xs text-[var(--ink-muted)]">Tons claros são escurecidos nos gráficos e textos para facilitar a leitura.</p>
            </fieldset>

            {/* 3. Logotipo da Integradora */}
            <div className="space-y-2">
              <Label className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                3. Logotipo da Empresa na Proposta
              </Label>
              <div className="flex flex-col gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-3">
                  <div className="flex h-12 w-24 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-[var(--line)] bg-[var(--surface)] p-1.5">
                    {resolvedLogo && branding.show_company_logo ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={resolvedLogo}
                        alt="Logo da integradora"
                        className="max-h-9 max-w-full object-contain"
                      />
                    ) : (
                      <ImageIcon className="h-5 w-5 text-[var(--ink-muted)]" aria-hidden="true" />
                    )}
                  </div>
                  <div className="space-y-1">
                    <p className="text-xs font-semibold text-[var(--ink)]">
                      {!branding.show_company_logo
                        ? "Exibição do logotipo desativada."
                        : resolvedLogo
                          ? "Logotipo vinculado ao seu Perfil Técnico"
                          : "Logotipo ausente. Envie uma imagem ou desative a exibição."}
                    </p>
                    <label className="inline-flex items-center gap-2 text-xs text-[var(--ink-muted)] cursor-pointer">
                      <input
                        id="chk-show-company-logo"
                        type="checkbox"
                        checked={branding.show_company_logo}
                        onChange={(e) => updateField("show_company_logo", e.target.checked)}
                        className="h-3.5 w-3.5 rounded border-[var(--line)] accent-[var(--navy-950)]"
                      />
                      Exibir logotipo na capa / cabeçalho do PDF
                    </label>
                  </div>
                </div>

                {onUploadLogo && (
                  <div>
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="image/png,image/jpeg,image/webp,image/svg+xml"
                      className="hidden"
                      onChange={handleFileSelect}
                    />
                    <Button
                      id="btn-upload-proposal-logo"
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={uploadingLogo}
                      onClick={() => fileInputRef.current?.click()}
                    >
                      {uploadingLogo ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <Upload className="h-3.5 w-3.5 text-[var(--amber-600)]" aria-hidden="true" />
                      )}
                      {resolvedLogo ? "Trocar Logo" : "Enviar Logo"}
                    </Button>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* COLUNA DE PRÉ-VISUALIZAÇÃO AO VIVO + CONFORMIDADE LEGAL */}
          {!compactMode && (
            <div className="xl:col-span-5">
              <ProposalLiveCoverPreview
                branding={branding}
                logoUrl={logoUrl}
                previewSummary={previewSummary}
              />
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

interface ProposalLiveCoverPreviewProps {
  branding: ProposalBrandingConfig;
  logoUrl: string | null;
  previewSummary?: Partial<ProposalPreviewSummary>;
  hideHeader?: boolean;
}

export function ProposalLiveCoverPreview({
  branding,
  logoUrl,
  previewSummary,
  hideHeader = false,
}: ProposalLiveCoverPreviewProps) {
  const primary = paperInk(HEX_RE.test(branding.primary_color) ? branding.primary_color : "#11182B");
  const highlight = HEX_RE.test(branding.highlight_color) ? branding.highlight_color : "#10B981";
  const chart = paperInk(highlight);
  const accent = HEX_RE.test(branding.accent_color) ? branding.accent_color : "#F5A114";
  const resolvedLogo = resolveAssetUrl(logoUrl);

  return (
    <div className="space-y-3">
      <div className="space-y-2">
        {!hideHeader && (
          <div className="flex items-center justify-between">
            <Label className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
              Prévia Ao Vivo da Capa / Cabeçalho PDF
            </Label>
            <Badge variant="outline" className="text-[10px]">
              {branding.proposal_type === "simple" ? "Simples · 5 págs A4" : "Detalhada · 6 págs A4"}
            </Badge>
          </div>
        )}

      </div>
      <div id="proposal-live-cover-preview" className="document-paper space-y-6 rounded-lg border p-6 shadow-sm" data-document-paper="true">
        <div className="flex items-center justify-between gap-2 border-t-4 pt-3" style={{ borderColor: accent }}>
          <strong className="break-words" style={{ color: primary }}>{previewSummary?.companyName?.trim() || "Informe a razão social"}</strong>
          {branding.show_company_logo && resolvedLogo && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={resolvedLogo} alt="" className="max-h-10 max-w-24 object-contain" />
          )}
        </div>
        <div>
          <p className="text-xs uppercase tracking-wide">Energia solar fotovoltaica</p>
          <p className="text-2xl font-bold" style={{ color: primary }}>Proposta comercial</p>
        </div>
        <svg viewBox="0 0 320 95" aria-hidden="true" className="w-full">
          <rect width="320" height="95" fill={highlight} opacity=".07"/>
          <g stroke={chart} strokeWidth="1.5" fill="none">
            <path d="M220 39a26 26 0 1 1 52 0M205 39H300" />
            <g transform="translate(48 32) skewX(-30)">
              {Array.from({ length: 21 }, (_, i) => <rect key={i} x={i % 7 * 28} y={Math.floor(i / 7) * 16} width="26" height="14" />)}
            </g>
          </g>
        </svg>
        <div>
          <p className="text-xs uppercase">Preparada para</p>
          <p className="text-lg font-bold">{previewSummary?.clientName || "Cliente de exemplo"}</p>
        </div>
        <p className="text-sm">{previewSummary?.phone?.trim() || "Informe o telefone na aba Empresa."}</p>
        <p className="border-t pt-4 text-xs">Prévia de identidade visual · dados ilustrativos</p>
      </div>
      {/* Link discreto para a aba central de Conformidade Legal */}
      <div className="flex items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-[11px] text-[#475569]">
        <span className="inline-flex items-center gap-1.5 font-medium">
          <Scale className="h-3.5 w-3.5 shrink-0 text-[#F59E0B]" aria-hidden="true" />
          Consulte as referências legais e técnicas.
        </span>
        <Link
          href="/politica-de-dados?secao=conformidade"
          className="shrink-0 font-semibold text-[#0F172A] underline underline-offset-2 hover:text-[#D97706]"
        >
          Ver normas →
        </Link>
      </div>
    </div>
  );
}
