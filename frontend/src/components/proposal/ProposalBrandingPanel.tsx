"use client";

import React, { useRef } from "react";
import {
  BookmarkCheck,
  Check,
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
import { formatCurrencyBRL, formatNumberBR } from "@/lib/formatters";
import type {
  ProposalBrandingConfig,
  ProposalDesignTemplate,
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

export const COLOR_PALETTE_PRESETS: Array<{
  name: string;
  primary_color: string;
  accent_color: string;
  highlight_color: string;
}> = [
  {
    name: "Solar Tech",
    primary_color: "#11182B",
    accent_color: "#F5A114",
    highlight_color: "#10B981",
  },
  {
    name: "Azul Corporativo",
    primary_color: "#1E3A8A",
    accent_color: "#0EA5E9",
    highlight_color: "#059669",
  },
  {
    name: "Verde Sustentável",
    primary_color: "#14532D",
    accent_color: "#FACC15",
    highlight_color: "#16A34A",
  },
  {
    name: "Terracota Solar",
    primary_color: "#7C2D12",
    accent_color: "#F59E0B",
    highlight_color: "#059669",
  },
  {
    name: "Grafite Engenharia",
    primary_color: "#334155",
    accent_color: "#EA580C",
    highlight_color: "#0D9488",
  },
  {
    name: "Vinho Executivo",
    primary_color: "#4C1D3D",
    accent_color: "#EAB308",
    highlight_color: "#10B981",
  },
];

const DESIGN_TEMPLATES: Array<{
  id: ProposalDesignTemplate;
  name: string;
  subtitle: string;
}> = [
  {
    id: "solar_tech",
    name: "Solar Tech",
    subtitle: "Hero escuro + barra lateral",
  },
  {
    id: "executive_clean",
    name: "Executivo Clean",
    subtitle: "Capa branca editorial limpa",
  },
  {
    id: "bold_energy",
    name: "Energia Bold",
    subtitle: "Capa cheia de alto impacto",
  },
  {
    id: "technical_classic",
    name: "Clássico Engenharia",
    subtitle: "Moldura ABNT & quadros técnicos",
  },
];

const HEX_RE = /^#[0-9A-Fa-f]{6}$/;

function isLightHex(hex: string): boolean {
  if (!HEX_RE.test(hex)) return false;
  const r = Number.parseInt(hex.slice(1, 3), 16) / 255;
  const g = Number.parseInt(hex.slice(3, 5), 16) / 255;
  const b = Number.parseInt(hex.slice(5, 7), 16) / 255;
  const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return lum > 0.56;
}

export interface ProposalPreviewSummary {
  companyName: string;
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
  legalReferences,
  compactMode = false,
}: ProposalBrandingPanelProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const primary = HEX_RE.test(branding.primary_color) ? branding.primary_color : "#11182B";
  const accent = HEX_RE.test(branding.accent_color) ? branding.accent_color : "#F5A114";
  const highlight = HEX_RE.test(branding.highlight_color) ? branding.highlight_color : "#10B981";
  const primaryText = isLightHex(primary) ? "#11182B" : "#FFFFFF";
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

  const defaultLegalList =
    legalReferences && legalReferences.length > 0
      ? legalReferences
      : [
          "CDC — Lei Federal nº 8.078/1990 (Arts. 6º III, 30, 31, 40, 50 e 52): transparência de preços, validade, financiamento e garantias.",
          "Lei Federal nº 14.300/2022 (Arts. 16, 17 e 27): Marco Legal da Geração Distribuída (SCEE — GD II, Fio B e disponibilidade).",
          "ANEEL REN nº 1.000/2021 (REN 1.059/2023) & PRODIST Módulo 3: conexão sujeita ao Orçamento de Conexão e vistoria.",
          "Portaria INMETRO nº 140/2022 & ABNT NBR 16690 / NBR 5410 / NBR IEC 62116: equipamentos certificados e segurança elétrica.",
          "Leis nº 5.194/1966 (CREA) e nº 13.639/2018 (CFT) + LGPD Lei nº 13.709/2018 (Art. 7º, V): RT habilitado e privacidade.",
        ];

  return (
    <Card className="border-[#CBD5E1]">
      <CardHeader className="pb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#0F172A] text-[#F59E0B]">
              <Palette className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle>Personalização Visual &amp; Formato da Proposta</CardTitle>
                <Badge variant="amber">
                  <Sparkles className="h-3 w-3" />
                  Identidade da Integradora
                </Badge>
              </div>
              <CardDescription>
                Escolha o modelo (Simples ou Detalhada), o design, sua logotipo e as cores da marca — sempre em conformidade com CDC, Lei 14.300, INMETRO, ABNT e LGPD.
              </CardDescription>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onChange(DEFAULT_PROPOSAL_BRANDING)}
              title="Restaurar paleta padrão Solar Tech"
            >
              <RotateCcw className="h-3.5 w-3.5" />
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
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <BookmarkCheck className="h-3.5 w-3.5 text-[#10B981]" />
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
              <Label className="text-xs font-bold uppercase tracking-wider text-[#475569]">
                1. Tipo de Proposta (Profundidade do Documento)
              </Label>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {(
                  [
                    {
                      id: "simple" as ProposalDetailMode,
                      title: "Proposta Simples (Executiva)",
                      pages: "2 páginas A4",
                      desc: "Direto ao fechamento (ideal p/ WhatsApp): KPIs, gráfico geração, escopo + garantias, pagamento, base legal e aceite.",
                      icon: FileText,
                    },
                    {
                      id: "detailed" as ProposalDetailMode,
                      title: "Proposta Detalhada (Completa)",
                      pages: "5 páginas A4",
                      desc: "Estudo completo de engenharia e viabilidade 25 anos: capa exclusiva, GD II Fio B, NBR 5410/16690, TIR/VPL, fluxo 25a e aceite.",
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
                        "flex flex-col items-start rounded-xl border p-3.5 text-left transition-all cursor-pointer",
                        active
                          ? "border-[#0F172A] bg-[#F8FAFC] ring-2 ring-[#F59E0B]/40"
                          : "border-[#E2E8F0] bg-white hover:border-[#94A3B8]",
                      )}
                    >
                      <div className="flex w-full items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span
                            className={cn(
                              "flex h-7 w-7 items-center justify-center rounded-lg",
                              active ? "bg-[#0F172A] text-[#F59E0B]" : "bg-[#F1F5F9] text-[#475569]",
                            )}
                          >
                            <Icon className="h-4 w-4" />
                          </span>
                          <span className="text-sm font-bold text-[#0F172A]">{item.title}</span>
                        </div>
                        <Badge variant={active ? "amber" : "outline"} className="text-[10px]">
                          {item.pages}
                        </Badge>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-[#475569]">{item.desc}</p>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* 2. Tipo de Design (4 templates) */}
            <div className="space-y-2">
              <Label className="text-xs font-bold uppercase tracking-wider text-[#475569]">
                2. Tipo de Design (Layout Visual do PDF)
              </Label>
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                {DESIGN_TEMPLATES.map((tpl) => {
                  const active = branding.design_template === tpl.id;
                  return (
                    <button
                      key={tpl.id}
                      id={`btn-design-template-${tpl.id}`}
                      type="button"
                      onClick={() => updateField("design_template", tpl.id)}
                      className={cn(
                        "group relative flex flex-col rounded-xl border p-2.5 text-left transition-all cursor-pointer",
                        active
                          ? "border-[#0F172A] bg-[#F8FAFC] ring-2 ring-[#F59E0B]/40"
                          : "border-[#E2E8F0] bg-white hover:border-[#94A3B8]",
                      )}
                    >
                      {active && (
                        <span className="absolute right-2 top-2 flex h-4 w-4 items-center justify-center rounded-full bg-[#0F172A] text-[#F59E0B]">
                          <Check className="h-2.5 w-2.5" />
                        </span>
                      )}

                      {/* Miniatura dinâmica do template */}
                      <div className="mb-2 h-14 w-full overflow-hidden rounded-md border border-[#E2E8F0] bg-[#F8FAFC]">
                        {tpl.id === "solar_tech" && (
                          <div className="flex h-full flex-col">
                            <div
                              className="relative h-7 w-full border-b-2"
                              style={{ backgroundColor: primary, borderBottomColor: accent }}
                            >
                              <div
                                className="absolute inset-y-0 left-0 w-1.5"
                                style={{ backgroundColor: accent }}
                              />
                            </div>
                            <div className="mx-2 -mt-2 h-3 rounded-sm bg-white shadow-xs border border-[#E2E8F0]" />
                            <div className="mx-2 mt-1.5 flex gap-1">
                              <div className="h-2.5 flex-1 rounded-xs bg-white border border-[#E2E8F0]" />
                              <div
                                className="h-2.5 flex-1 rounded-xs"
                                style={{ backgroundColor: `${highlight}33` }}
                              />
                            </div>
                          </div>
                        )}
                        {tpl.id === "executive_clean" && (
                          <div className="flex h-full flex-col bg-white">
                            <div className="flex h-1.5 w-full">
                              <div className="w-3/4" style={{ backgroundColor: primary }} />
                              <div className="w-1/4" style={{ backgroundColor: accent }} />
                            </div>
                            <div className="px-2 pt-2">
                              <div
                                className="h-1.5 w-3/4 rounded-full"
                                style={{ backgroundColor: primary }}
                              />
                              <div
                                className="mt-1.5 h-0.5 w-full"
                                style={{ backgroundColor: accent }}
                              />
                              <div className="mt-2 flex gap-1">
                                <div
                                  className="h-3.5 flex-1 rounded-xs border-t-2 bg-[#F8FAFC]"
                                  style={{ borderTopColor: primary }}
                                />
                                <div
                                  className="h-3.5 flex-1 rounded-xs border-t-2"
                                  style={{
                                    borderTopColor: highlight,
                                    backgroundColor: `${highlight}1F`,
                                  }}
                                />
                              </div>
                            </div>
                          </div>
                        )}
                        {tpl.id === "bold_energy" && (
                          <div
                            className="flex h-full flex-col justify-between p-1.5"
                            style={{ backgroundColor: primary }}
                          >
                            <div
                              className="h-1 w-full rounded-full"
                              style={{ backgroundColor: accent }}
                            />
                            <div
                              className="h-3 w-full rounded-xs bg-white border-l-2"
                              style={{ borderLeftColor: accent }}
                            />
                            <div className="flex gap-1">
                              <div className="h-2.5 flex-1 rounded-xs bg-white/90" />
                              <div
                                className="h-2.5 flex-1 rounded-xs"
                                style={{ backgroundColor: highlight }}
                              />
                            </div>
                          </div>
                        )}
                        {tpl.id === "technical_classic" && (
                          <div className="h-full bg-white p-1">
                            <div
                              className="flex h-full flex-col justify-between border p-1"
                              style={{ borderColor: primary }}
                            >
                              <div
                                className="h-4 border-b"
                                style={{
                                  backgroundColor: `${primary}18`,
                                  borderBottomColor: primary,
                                }}
                              />
                              <div className="grid grid-cols-3 gap-0.5">
                                <div className="h-3 border border-[#CBD5E1]" />
                                <div className="h-3 border border-[#CBD5E1]" />
                                <div
                                  className="h-3 border"
                                  style={{
                                    borderColor: highlight,
                                    backgroundColor: `${highlight}22`,
                                  }}
                                />
                              </div>
                            </div>
                          </div>
                        )}
                      </div>

                      <span className="text-xs font-bold text-[#0F172A]">{tpl.name}</span>
                      <span className="mt-0.5 text-[10px] leading-tight text-[#64748B]">
                        {tpl.subtitle}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* 3. Cores da Proposta + Paletas 1-Clique */}
            <div className="space-y-2.5">
              <Label className="text-xs font-bold uppercase tracking-wider text-[#475569]">
                3. Paleta de Cores do Documento e Gráficos
              </Label>

              {/* Paletas prontas */}
              <div className="flex flex-wrap gap-1.5">
                {COLOR_PALETTE_PRESETS.map((preset) => {
                  const isCurrent =
                    primary.toUpperCase() === preset.primary_color &&
                    accent.toUpperCase() === preset.accent_color &&
                    highlight.toUpperCase() === preset.highlight_color;
                  return (
                    <button
                      key={preset.name}
                      type="button"
                      onClick={() =>
                        onChange({
                          ...branding,
                          primary_color: preset.primary_color,
                          accent_color: preset.accent_color,
                          highlight_color: preset.highlight_color,
                        })
                      }
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-all cursor-pointer",
                        isCurrent
                          ? "border-[#0F172A] bg-[#0F172A] text-white"
                          : "border-[#E2E8F0] bg-white text-[#334155] hover:border-[#94A3B8]",
                      )}
                    >
                      <span className="flex items-center -space-x-1">
                        <span
                          className="h-3 w-3 rounded-full border border-white/70"
                          style={{ backgroundColor: preset.primary_color }}
                        />
                        <span
                          className="h-3 w-3 rounded-full border border-white/70"
                          style={{ backgroundColor: preset.accent_color }}
                        />
                        <span
                          className="h-3 w-3 rounded-full border border-white/70"
                          style={{ backgroundColor: preset.highlight_color }}
                        />
                      </span>
                      {preset.name}
                    </button>
                  );
                })}
              </div>

              {/* 3 Seletores livres (color picker + hex) */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {(
                  [
                    {
                      key: "primary_color" as const,
                      label: "Cor Principal",
                      hint: "Capa, títulos e tabelas",
                      value: branding.primary_color,
                      safe: primary,
                    },
                    {
                      key: "accent_color" as const,
                      label: "Cor de Destaque",
                      hint: "Faixas e barras de geração",
                      value: branding.accent_color,
                      safe: accent,
                    },
                    {
                      key: "highlight_color" as const,
                      label: "Cor Financeira",
                      hint: "Economia, lucro e garantias",
                      value: branding.highlight_color,
                      safe: highlight,
                    },
                  ] as const
                ).map((c) => (
                  <div
                    key={c.key}
                    className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5 space-y-2"
                  >
                    <div className="space-y-0.5">
                      <Label htmlFor={`color-${c.key}`} className="block text-xs font-bold text-[#0F172A]">
                        {c.label}
                      </Label>
                      <span className="block text-[10px] leading-tight text-[#64748B]">{c.hint}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        id={`color-picker-${c.key}`}
                        type="color"
                        value={c.safe}
                        onChange={(e) => updateField(c.key, e.target.value.toUpperCase())}
                        className="h-8 w-10 shrink-0 cursor-pointer rounded border border-[#CBD5E1] bg-white p-0.5"
                        aria-label={c.label}
                      />
                      <Input
                        id={`color-${c.key}`}
                        value={c.value}
                        onChange={(e) => handleColorTextChange(c.key, e.target.value)}
                        maxLength={7}
                        className="h-8 font-mono text-xs uppercase bg-white"
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* 4. Logotipo da Integradora */}
            <div className="space-y-2">
              <Label className="text-xs font-bold uppercase tracking-wider text-[#475569]">
                4. Logotipo da Empresa na Proposta
              </Label>
              <div className="flex flex-col gap-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-3">
                  <div className="flex h-12 w-24 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-[#CBD5E1] bg-white p-1.5">
                    {resolvedLogo && branding.show_company_logo ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={resolvedLogo}
                        alt="Logo da integradora"
                        className="max-h-9 max-w-full object-contain"
                      />
                    ) : (
                      <ImageIcon className="h-5 w-5 text-[#94A3B8]" />
                    )}
                  </div>
                  <div className="space-y-1">
                    <p className="text-xs font-semibold text-[#0F172A]">
                      {resolvedLogo
                        ? "Logotipo vinculada ao seu Perfil Técnico"
                        : "Nenhuma logotipo enviada ainda"}
                    </p>
                    <label className="inline-flex items-center gap-2 text-xs text-[#475569] cursor-pointer">
                      <input
                        id="chk-show-company-logo"
                        type="checkbox"
                        checked={branding.show_company_logo}
                        onChange={(e) => updateField("show_company_logo", e.target.checked)}
                        className="h-3.5 w-3.5 rounded border-[#CBD5E1] accent-[#0F172A]"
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
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Upload className="h-3.5 w-3.5 text-[#F59E0B]" />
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
            <div className="space-y-4 xl:col-span-5">
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label className="text-xs font-bold uppercase tracking-wider text-[#475569]">
                    Prévia Ao Vivo da Capa / Cabeçalho PDF
                  </Label>
                  <Badge variant="outline" className="text-[10px]">
                    {branding.proposal_type === "simple" ? "Simples · 2 págs A4" : "Detalhada · 5 págs A4"}
                  </Badge>
                </div>

                {/* Mini-Folha A4 Interativa */}
                <div
                  id="proposal-live-cover-preview"
                  className="overflow-hidden rounded-xl border border-[#CBD5E1] shadow-sm transition-all"
                  style={{
                    backgroundColor:
                      branding.design_template === "bold_energy"
                        ? primary
                        : branding.design_template === "executive_clean" ||
                            branding.design_template === "technical_classic"
                          ? "#FFFFFF"
                          : "#F8FAFC",
                    padding: branding.design_template === "technical_classic" ? "10px" : "0px",
                  }}
                >
                  <div
                    className="overflow-hidden"
                    style={{
                      border:
                        branding.design_template === "technical_classic"
                          ? `2px solid ${primary}`
                          : "none",
                    }}
                  >
                    {/* Faixa superior Executivo Clean */}
                    {branding.design_template === "executive_clean" && (
                      <div className="flex h-2 w-full">
                        <div className="w-3/4" style={{ backgroundColor: primary }} />
                        <div className="w-1/4" style={{ backgroundColor: accent }} />
                      </div>
                    )}

                    {/* Hero / Banner Superior */}
                    <div
                      className="relative px-4 py-4"
                      style={{
                        backgroundColor:
                          branding.design_template === "executive_clean"
                            ? "#FFFFFF"
                            : branding.design_template === "technical_classic"
                              ? `${primary}14`
                              : primary,
                        color:
                          branding.design_template === "executive_clean" ||
                          branding.design_template === "technical_classic"
                            ? primary
                            : primaryText,
                        borderBottom:
                          branding.design_template === "bold_energy"
                            ? "none"
                            : `3px solid ${branding.design_template === "technical_classic" ? primary : accent}`,
                        borderTop:
                          branding.design_template === "bold_energy" ? `4px solid ${accent}` : "none",
                      }}
                    >
                      {branding.design_template === "solar_tech" && (
                        <div
                          className="absolute inset-y-0 left-0 w-1.5"
                          style={{ backgroundColor: accent }}
                        />
                      )}

                      <div className="flex items-center justify-between gap-2">
                        {resolvedLogo && branding.show_company_logo ? (
                          <div className="flex h-8 max-w-[115px] items-center rounded bg-white px-2 py-1 shadow-xs">
                            {/* eslint-disable-next-line @next/next/no-img-element */}
                            <img
                              src={resolvedLogo}
                              alt="Logo Preview"
                              className="max-h-6 max-w-full object-contain"
                            />
                          </div>
                        ) : (
                          <span
                            className="rounded px-2 py-0.5 text-[10px] font-extrabold tracking-wide"
                            style={{
                              border: `1px solid ${accent}`,
                              color:
                                branding.design_template === "executive_clean" ||
                                branding.design_template === "technical_classic"
                                  ? primary
                                  : accent,
                            }}
                          >
                            {(previewSummary?.companyName || "Sua Integradora Solar").slice(0, 22)}
                          </span>
                        )}
                        <span
                          className="font-mono text-[10px] font-bold"
                          style={{
                            color:
                              branding.design_template === "executive_clean" ||
                              branding.design_template === "technical_classic"
                                ? primary
                                : accent,
                          }}
                        >
                          {previewSummary?.projectCode || "AS-2026-0001"}
                        </span>
                      </div>

                      <p
                        className="mt-3 text-[9px] font-bold uppercase tracking-wider"
                        style={{
                          color:
                            branding.design_template === "executive_clean"
                              ? "#475569"
                              : branding.design_template === "technical_classic"
                                ? primary
                                : accent,
                        }}
                      >
                        {branding.proposal_type === "simple"
                          ? "Proposta Comercial Executiva"
                          : "Proposta Comercial & Viabilidade Solar"}
                      </p>
                      <h4 className="mt-0.5 text-sm font-extrabold leading-snug">
                        Sistema Fotovoltaico —{" "}
                        {formatNumberBR(previewSummary?.systemPowerKwp ?? 5.55, 2)} kWp
                      </h4>
                      <p className="mt-1 text-[10px] opacity-80">
                        {previewSummary?.clientName || "Cliente Exemplo"} ·{" "}
                        {previewSummary?.utilityCompany || "CPFL"}
                      </p>
                    </div>

                    {/* Corpo da Mini-Prévia */}
                    <div className="space-y-2.5 p-3.5">
                      <div className="grid grid-cols-3 gap-2">
                        <div
                          className="rounded-lg border bg-white p-2"
                          style={{
                            borderColor: "#E2E8F0",
                            borderTopWidth: branding.design_template === "executive_clean" ? "2.5px" : "1px",
                            borderTopColor:
                              branding.design_template === "executive_clean" ? primary : "#E2E8F0",
                          }}
                        >
                          <span className="block text-[8px] font-bold uppercase text-[#64748B]">
                            Investimento
                          </span>
                          <span className="mt-0.5 block font-mono text-[11px] font-extrabold text-[#0F172A]">
                            {formatCurrencyBRL(previewSummary?.finalPriceBrl ?? 16200)}
                          </span>
                        </div>
                        <div
                          className="rounded-lg border p-2"
                          style={{
                            backgroundColor:
                              branding.design_template === "bold_energy" ? "#FFFFFF" : `${accent}18`,
                            borderColor:
                              branding.design_template === "bold_energy" ? "transparent" : `${accent}66`,
                          }}
                        >
                          <span className="block text-[8px] font-bold uppercase text-[#475569]">
                            Payback
                          </span>
                          <span className="mt-0.5 block font-mono text-[10px] font-extrabold text-[#0F172A]">
                            {previewSummary?.simplePaybackLabel || "2 anos e 7m"}
                          </span>
                        </div>
                        <div
                          className="rounded-lg border p-2"
                          style={{
                            backgroundColor:
                              branding.design_template === "bold_energy" ? highlight : `${highlight}18`,
                            borderColor: `${highlight}66`,
                          }}
                        >
                          <span
                            className="block text-[8px] font-bold uppercase"
                            style={{
                              color:
                                branding.design_template === "bold_energy"
                                  ? isLightHex(highlight)
                                    ? "#0F172A"
                                    : "#FFFFFF"
                                  : highlight,
                            }}
                          >
                            Economia 1º Ano
                          </span>
                          <span
                            className="mt-0.5 block font-mono text-[11px] font-extrabold"
                            style={{
                              color:
                                branding.design_template === "bold_energy"
                                  ? isLightHex(highlight)
                                    ? "#0F172A"
                                    : "#FFFFFF"
                                  : highlight,
                            }}
                          >
                            {formatCurrencyBRL(previewSummary?.annualSavingsBrl ?? 6100)}
                          </span>
                        </div>
                      </div>

                      {/* Mini barras ilustrativas do gráfico com as cores escolhidas */}
                      <div className="rounded-lg border border-[#E2E8F0] bg-white p-2.5">
                        <div className="mb-1.5 flex items-center justify-between text-[9px] text-[#64748B]">
                          <span className="font-semibold text-[#334155]">
                            Gráfico Consumo vs. Geração
                          </span>
                          <span className="font-mono font-bold" style={{ color: highlight }}>
                            -{formatNumberBR(previewSummary?.billReductionPct ?? 84.5, 1)}% fatura
                          </span>
                        </div>
                        <div className="flex h-9 items-end gap-1.5">
                          {[68, 72, 65, 58, 52, 56, 64, 74].map((v, i) => (
                            <div key={i} className="flex flex-1 items-end gap-0.5 h-full">
                              <div
                                className="flex-1 rounded-t-xs"
                                style={{ height: `${v}%`, backgroundColor: primary }}
                              />
                              <div
                                className="flex-1 rounded-t-xs"
                                style={{
                                  height: `${Math.min(100, v + 12)}%`,
                                  backgroundColor: accent,
                                }}
                              />
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Selo de Fundamentação Legal e Normativa */}
              <div className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-3.5 space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-[#0F172A]">
                  <Scale className="h-4 w-4 shrink-0 text-[#F59E0B]" />
                  Conformidade Legal &amp; Normativa Integrada ao PDF
                </div>
                <p className="text-[11px] leading-relaxed text-[#475569]">
                  Tanto a proposta <strong>Simples</strong> quanto a <strong>Detalhada</strong> incluem automaticamente a fundamentação exigida no Brasil:
                </p>
                <ul className="space-y-1 pl-3.5 text-[10.5px] leading-snug text-[#334155] list-disc">
                  {defaultLegalList.slice(0, 5).map((ref, idx) => (
                    <li key={idx}>{ref}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
