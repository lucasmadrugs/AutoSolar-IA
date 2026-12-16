"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  BarChart3,
  CheckCircle2,
  CreditCard,
  Download,
  FileSpreadsheet,
  FileText,
  Leaf,
  Loader2,
  MapPin,
  Palette,
  Percent,
  Save,
  Scale,
  ShieldCheck,
  SlidersHorizontal,
  TrendingUp,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import {
  DEFAULT_PROPOSAL_BRANDING,
  DESIGN_TEMPLATE_LABELS,
} from "@/components/proposal/ProposalBrandingPanel";
import {
  downloadProjectProposalPdf,
  getProjectProposal,
  getTechnicalProfile,
  previewProjectProposal,
  saveProjectProposalConfig,
} from "@/lib/api";
import { formatCurrencyBRL, formatNumberBR } from "@/lib/formatters";
import type {
  Project,
  ProposalAnalysis,
  ProposalBrandingConfig,
  ProposalConfigInput,
  ProposalDetailMode,
  TechnicalProfile,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface CommercialProposalTabProps {
  project: Project;
}

const MARGIN_PRESETS = [20, 28, 35, 45];
const MILESTONE_YEARS = new Set([1, 2, 3, 4, 5, 10, 15, 20, 25]);

export function CommercialProposalTab({ project }: CommercialProposalTabProps) {
  const [analysis, setAnalysis] = useState<ProposalAnalysis | null>(null);
  const [profile, setProfile] = useState<TechnicalProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [previewing, setPreviewing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );
  const [showAdvanced, setShowAdvanced] = useState(false);

  // Identidade visual ativa (herdada do Meu Perfil Técnico) + formato da proposta (Simples vs Detalhada)
  const [branding, setBranding] = useState<ProposalBrandingConfig>(DEFAULT_PROPOSAL_BRANDING);

  // Campos controlados de precificação e premissas
  const [baseCost, setBaseCost] = useState<string>("");
  const [marginPct, setMarginPct] = useState<string>("28");
  const [finalPrice, setFinalPrice] = useState<string>("");
  const [pricingDriver, setPricingDriver] = useState<"margin" | "price">("margin");
  const [cashDiscount, setCashDiscount] = useState<string>("5");
  const [validityDays, setValidityDays] = useState<string>("15");
  const [cipMonthly, setCipMonthly] = useState<string>("28.5");
  const [energyInflation, setEnergyInflation] = useState<string>("8");
  const [discountRate, setDiscountRate] = useState<string>("10");
  const [simultaneity, setSimultaneity] = useState<string>("30");
  const [systemLosses, setSystemLosses] = useState<string>("19");
  const [financingRate, setFinancingRate] = useState<string>("1.49");
  const [proposalTitle, setProposalTitle] = useState<string>("");
  const [commercialNotes, setCommercialNotes] = useState<string>("");

  const initializedRef = useRef(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Carga inicial da análise financeira salva no projeto + perfil técnico (identidade visual)
  useEffect(() => {
    let mounted = true;
    Promise.all([getProjectProposal(project.id), getTechnicalProfile().catch(() => null)])
      .then(([data, prof]) => {
        if (!mounted) return;
        setAnalysis(data);
        setProfile(prof);
        setBaseCost(String(data.base_cost_brl));
        setMarginPct(String(data.margin_percent));
        setFinalPrice(String(data.final_price_brl));
        setCashDiscount(String(data.cash_discount_percent));
        setValidityDays(String(data.validity_days));
        setCipMonthly(String(data.cip_monthly_brl));
        setEnergyInflation(String(data.energy_inflation_annual_pct));
        setDiscountRate(String(data.discount_rate_annual_pct));
        setSimultaneity(String(data.simultaneity_pct));
        setSystemLosses(String(data.system_losses_pct));
        setProposalTitle(data.proposal_title);
        setCommercialNotes(data.commercial_notes);
        if (data.branding) {
          setBranding(data.branding);
        }
        if (data.financing_options[0]) {
          setFinancingRate(String(data.financing_options[0].monthly_rate_pct));
        }
        initializedRef.current = true;
      })
      .catch((err) => {
        if (mounted) {
          setFeedback({
            type: "error",
            text: err instanceof Error ? err.message : "Erro ao carregar análise da proposta.",
          });
        }
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [project.id]);

  function buildPayload(driverOverride?: "margin" | "price"): ProposalConfigInput {
    const activeDriver = driverOverride ?? pricingDriver;
    const num = (val: string, fallback: number) => {
      const parsed = Number(val.replace(",", "."));
      return Number.isFinite(parsed) ? parsed : fallback;
    };

    const payload: ProposalConfigInput = {
      base_cost_brl: Math.max(1000, num(baseCost, analysis?.base_cost_brl ?? 12000)),
      cash_discount_percent: Math.min(30, Math.max(0, num(cashDiscount, 5))),
      validity_days: Math.min(90, Math.max(1, Math.round(num(validityDays, 15)))),
      cip_monthly_brl: Math.max(0, num(cipMonthly, 28.5)),
      energy_inflation_annual_pct: Math.min(25, Math.max(0, num(energyInflation, 8))),
      discount_rate_annual_pct: Math.min(30, Math.max(1, num(discountRate, 10))),
      simultaneity_pct: Math.min(85, Math.max(5, num(simultaneity, 30))),
      system_losses_pct: Math.min(30, Math.max(12, num(systemLosses, 19))),
      financing_monthly_rate_pct: Math.min(5, Math.max(0.2, num(financingRate, 1.49))),
      proposal_title: proposalTitle || undefined,
      commercial_notes: commercialNotes || undefined,
      proposal_type: branding.proposal_type,
    };

    if (activeDriver === "price") {
      payload.final_price_brl = Math.max(1000, num(finalPrice, analysis?.final_price_brl ?? 16000));
    } else {
      payload.margin_percent = Math.min(200, Math.max(0, num(marginPct, 28)));
    }
    return payload;
  }

  // Recalcula preview financeiro ao vivo quando o integrador altera margem, preço ou premissas
  useEffect(() => {
    if (!initializedRef.current) return;
    if (debounceRef.current) clearTimeout(debounceRef.current);

    debounceRef.current = setTimeout(() => {
      setPreviewing(true);
      const payload = buildPayload();
      previewProjectProposal(project.id, payload)
        .then((next) => {
          setAnalysis(next);
          if (pricingDriver === "margin") {
            setFinalPrice(String(next.final_price_brl));
          } else {
            setMarginPct(String(next.margin_percent));
          }
        })
        .catch(() => {
          // mantém último preview válido
        })
        .finally(() => setPreviewing(false));
    }, 220);

    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    baseCost,
    marginPct,
    finalPrice,
    pricingDriver,
    cashDiscount,
    validityDays,
    cipMonthly,
    energyInflation,
    discountRate,
    simultaneity,
    systemLosses,
    financingRate,
  ]);

  async function handleSaveConfig() {
    setSaving(true);
    setFeedback(null);
    try {
      const saved = await saveProjectProposalConfig(project.id, buildPayload());
      setAnalysis(saved);
      setBaseCost(String(saved.base_cost_brl));
      setMarginPct(String(saved.margin_percent));
      setFinalPrice(String(saved.final_price_brl));
      if (saved.branding) {
        setBranding(saved.branding);
      }
      setFeedback({
        type: "success",
        text: "Condições comerciais e premissas financeiras salvas no projeto!",
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar condições comerciais.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleDownloadPdf() {
    setDownloading(true);
    setFeedback(null);
    try {
      const payload = buildPayload();
      // Salva automaticamente as condições e personalização atuais antes de baixar o PDF oficial
      await saveProjectProposalConfig(project.id, payload);
      const res = await downloadProjectProposalPdf(project.id, project.code, payload);
      const modeDesc = branding.proposal_type === "simple" ? "Simples (2 págs)" : "Detalhada (5 págs)";
      setFeedback({
        type: "success",
        text: `Proposta ${modeDesc} gerada e baixada com sucesso (${res.filename} · ${(res.size / 1024).toFixed(0)} KB).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao gerar o PDF da proposta comercial.",
      });
    } finally {
      setDownloading(false);
    }
  }

  if (loading || !analysis) {
    return (
      <div className="flex items-center justify-center py-16 text-sm text-[#64748B] gap-2">
        <Loader2 className="h-5 w-5 animate-spin text-[#F59E0B]" />
        Calculando engenharia financeira (Lei 14.300, TIR, VPL e Fluxo de 25 anos)...
      </div>
    );
  }

  // Dados para gráfico SVG Payback 25 anos
  const cfPoints = [
    { year: 0, simple: -analysis.final_price_brl, disc: -analysis.final_price_brl },
    ...analysis.cash_flow_25y.map((r) => ({
      year: r.year_index,
      simple: r.cumulative_simple_brl,
      disc: r.cumulative_discounted_brl,
    })),
  ];
  const minCf = Math.min(...cfPoints.map((p) => Math.min(p.simple, p.disc)), -analysis.final_price_brl);
  const maxCf = Math.max(...cfPoints.map((p) => Math.max(p.simple, p.disc)), 10000);
  const cfRange = Math.max(maxCf - minCf, 1);
  const svgW = 640;
  const svgH = 210;
  const padL = 58;
  const padR = 16;
  const padT = 16;
  const padB = 28;
  const plotW = svgW - padL - padR;
  const plotH = svgH - padT - padB;
  const toX = (yr: number) => padL + (yr / 25) * plotW;
  const toY = (val: number) => padT + ((maxCf - val) / cfRange) * plotH;
  const zeroY = toY(0);
  const simplePath = cfPoints
    .map((p, idx) => `${idx === 0 ? "M" : "L"} ${toX(p.year).toFixed(1)} ${toY(p.simple).toFixed(1)}`)
    .join(" ");
  const discPath = cfPoints
    .map((p, idx) => `${idx === 0 ? "M" : "L"} ${toX(p.year).toFixed(1)} ${toY(p.disc).toFixed(1)}`)
    .join(" ");

  const maxEnergy = Math.max(
    ...analysis.monthly_comparison.map((m) => Math.max(m.consumption_kwh, m.generation_kwh)),
    100,
  );

  return (
    <div className="space-y-6">
      {/* Barra de feedback */}
      {feedback && (
        <div
          id="proposal-feedback-banner"
          className={cn(
            "flex items-center gap-2.5 rounded-xl border px-4 py-3 text-sm font-medium",
            feedback.type === "success"
              ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]"
              : "border-red-200 bg-red-50 text-red-700",
          )}
        >
          {feedback.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[#10B981]" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Card de Controle Comercial (Ajuste rápido de Margem / Preço Final + Download PDF) */}
      <Card className="border-[#CBD5E1]">
        <CardHeader className="pb-4">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#0F172A] text-[#F59E0B]">
                <FileText className="h-5 w-5" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle>Configuração Comercial da Proposta</CardTitle>
                  {previewing && (
                    <Badge variant="amber">
                      <Loader2 className="h-3 w-3 animate-spin" />
                      Recalculando...
                    </Badge>
                  )}
                </div>
                <CardDescription>
                  Ajuste margem, preço final ou premissas da Lei 14.300 e baixe a proposta A4 personalizada com sua marca.
                </CardDescription>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                id="btn-save-proposal-config"
                type="button"
                variant="outline"
                disabled={saving || downloading}
                onClick={handleSaveConfig}
              >
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                Salvar Condições
              </Button>
              <Button
                id="btn-download-proposal-pdf"
                type="button"
                size="lg"
                disabled={downloading}
                onClick={handleDownloadPdf}
              >
                {downloading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Gerando PDF A4...
                  </>
                ) : (
                  <>
                    <Download className="h-4 w-4" />
                    {branding.proposal_type === "simple"
                      ? "Baixar Proposta Simples (2 págs)"
                      : "Baixar Proposta Detalhada (5 págs)"}
                  </>
                )}
              </Button>
            </div>
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          {/* Linha principal de precificação */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <div className="space-y-1.5">
              <Label htmlFor="proposal-base-cost">Custo Base (R$)</Label>
              <Input
                id="proposal-base-cost"
                type="number"
                step="100"
                min="1000"
                className="font-mono"
                value={baseCost}
                onChange={(e) => {
                  setPricingDriver("margin");
                  setBaseCost(e.target.value);
                }}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="proposal-margin">Margem (%)</Label>
              <Input
                id="proposal-margin"
                type="number"
                step="0.5"
                min="0"
                max="200"
                className="font-mono font-semibold"
                value={marginPct}
                onChange={(e) => {
                  setPricingDriver("margin");
                  setMarginPct(e.target.value);
                }}
              />
              <div className="flex flex-wrap gap-1">
                {MARGIN_PRESETS.map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => {
                      setPricingDriver("margin");
                      setMarginPct(String(preset));
                    }}
                    className={cn(
                      "rounded px-1.5 py-0.5 text-[10px] font-mono font-bold transition-colors cursor-pointer",
                      Number(marginPct) === preset
                        ? "bg-[#0F172A] text-white"
                        : "bg-[#F1F5F9] text-[#475569] hover:bg-[#E2E8F0]",
                    )}
                  >
                    {preset}%
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="proposal-final-price">Preço Final (R$)</Label>
              <Input
                id="proposal-final-price"
                type="number"
                step="100"
                min="1000"
                className="font-mono font-bold border-[#F59E0B] bg-[#FFFBEB]/40"
                value={finalPrice}
                onChange={(e) => {
                  setPricingDriver("price");
                  setFinalPrice(e.target.value);
                }}
              />
              <p className="text-[11px] font-mono text-[#64748B]">
                {formatCurrencyBRL(analysis.price_per_wp_brl)}/Wp instalado
              </p>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="proposal-cash-discount">Desc. à Vista (%)</Label>
              <Input
                id="proposal-cash-discount"
                type="number"
                step="0.5"
                min="0"
                max="30"
                className="font-mono"
                value={cashDiscount}
                onChange={(e) => setCashDiscount(e.target.value)}
              />
              <p className="text-[11px] font-mono text-[#047857] font-semibold">
                À vista: {formatCurrencyBRL(analysis.cash_price_brl)}
              </p>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="proposal-validity">Validade (dias)</Label>
              <Input
                id="proposal-validity"
                type="number"
                min="1"
                max="90"
                className="font-mono"
                value={validityDays}
                onChange={(e) => setValidityDays(e.target.value)}
              />
              <p className="text-[11px] text-[#64748B]">Válida até {analysis.valid_until_br}</p>
            </div>
          </div>

          {/* Toggle de premissas avançadas (Lei 14.300, CIP, Inflação, TMA, Financiamento) */}
          <div className="pt-1">
            <button
              id="btn-toggle-advanced-assumptions"
              type="button"
              onClick={() => setShowAdvanced((v) => !v)}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#475569] hover:text-[#0F172A] transition-colors cursor-pointer"
            >
              <SlidersHorizontal className="h-3.5 w-3.5 text-[#F59E0B]" />
              {showAdvanced
                ? "Ocultar premissas financeiras e texto comercial"
                : "Ajustar premissas (CIP, Inflação Energética, Simultaneidade, Perdas, TMA e Texto)"}
            </button>
          </div>

          {showAdvanced && (
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                <div className="space-y-1">
                  <Label htmlFor="proposal-cip">CIP (R$/mês)</Label>
                  <Input
                    id="proposal-cip"
                    type="number"
                    step="1"
                    min="0"
                    className="font-mono h-9 text-xs"
                    value={cipMonthly}
                    onChange={(e) => setCipMonthly(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="proposal-inflation">Inflação Energ. (%)</Label>
                  <Input
                    id="proposal-inflation"
                    type="number"
                    step="0.5"
                    min="0"
                    max="25"
                    className="font-mono h-9 text-xs"
                    value={energyInflation}
                    onChange={(e) => setEnergyInflation(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="proposal-tma">TMA Anual (%)</Label>
                  <Input
                    id="proposal-tma"
                    type="number"
                    step="0.5"
                    min="1"
                    max="30"
                    className="font-mono h-9 text-xs"
                    value={discountRate}
                    onChange={(e) => setDiscountRate(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="proposal-simultaneity">Simultaneidade (%)</Label>
                  <Input
                    id="proposal-simultaneity"
                    type="number"
                    step="5"
                    min="5"
                    max="85"
                    className="font-mono h-9 text-xs"
                    value={simultaneity}
                    onChange={(e) => setSimultaneity(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="proposal-losses">Perdas Globais (%)</Label>
                  <Input
                    id="proposal-losses"
                    type="number"
                    step="0.5"
                    min="12"
                    max="30"
                    className="font-mono h-9 text-xs"
                    value={systemLosses}
                    onChange={(e) => setSystemLosses(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="proposal-fin-rate">Juros Fin. (% a.m.)</Label>
                  <Input
                    id="proposal-fin-rate"
                    type="number"
                    step="0.05"
                    min="0.2"
                    max="5"
                    className="font-mono h-9 text-xs"
                    value={financingRate}
                    onChange={(e) => setFinancingRate(e.target.value)}
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="proposal-title-input">Título na Capa da Proposta</Label>
                  <Input
                    id="proposal-title-input"
                    value={proposalTitle}
                    onChange={(e) => setProposalTitle(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="proposal-notes-input">Observações Comerciais (Página de Aceite)</Label>
                  <Textarea
                    id="proposal-notes-input"
                    className="min-h-[60px] text-xs"
                    value={commercialNotes}
                    onChange={(e) => setCommercialNotes(e.target.value)}
                  />
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Formato da Proposta (Simples vs. Detalhada) + Referência da Identidade Visual do Perfil Técnico */}
      <Card className="border-[#E2E8F0]">
        <CardContent className="p-4 sm:p-5 space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {(
              [
                {
                  id: "simple" as ProposalDetailMode,
                  title: "Proposta Simples (Executiva)",
                  pages: "2 páginas A4",
                  desc: "Direto ao fechamento (ideal p/ WhatsApp): KPIs, geração, escopo, pagamento e aceite.",
                  icon: FileText,
                },
                {
                  id: "detailed" as ProposalDetailMode,
                  title: "Proposta Detalhada (Completa)",
                  pages: "5 páginas A4",
                  desc: "Estudo completo de engenharia e viabilidade 25 anos: GD II Fio B, TIR/VPL e fluxo 25a.",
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
                  onClick={() => setBranding((prev) => ({ ...prev, proposal_type: item.id }))}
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
                    <Badge variant={active ? "amber" : "outline"} className="text-[10px] whitespace-nowrap shrink-0">
                      {item.pages}
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#475569]">{item.desc}</p>
                </button>
              );
            })}
          </div>

          <div className="flex flex-col gap-2.5 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5 text-xs text-[#475569] sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2">
              <Palette className="h-3.5 w-3.5 shrink-0 text-[#F59E0B]" />
              <span>
                Identidade visual aplicada:{" "}
                <strong className="text-[#0F172A]">
                  {DESIGN_TEMPLATE_LABELS[branding.design_template] || branding.design_template}
                </strong>
              </span>
              <span className="inline-flex items-center -space-x-1" aria-label="Paleta ativa">
                <span
                  className="h-3.5 w-3.5 rounded-full border border-white shadow-xs"
                  style={{ backgroundColor: branding.primary_color }}
                />
                <span
                  className="h-3.5 w-3.5 rounded-full border border-white shadow-xs"
                  style={{ backgroundColor: branding.accent_color }}
                />
                <span
                  className="h-3.5 w-3.5 rounded-full border border-white shadow-xs"
                  style={{ backgroundColor: branding.highlight_color }}
                />
              </span>
              {profile?.logo_url && branding.show_company_logo && (
                <Badge variant="emerald" className="text-[10px]">
                  Logo ativa
                </Badge>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <Link
                id="link-proposal-edit-branding"
                href="/perfil"
                className="font-semibold text-[#0F172A] underline underline-offset-2 hover:text-[#D97706]"
              >
                Alterar design, cores e logo no Perfil Técnico →
              </Link>
              <Link
                href="/politica-de-dados?secao=conformidade"
                className="inline-flex items-center gap-1 font-medium text-[#64748B] hover:text-[#0F172A]"
              >
                <Scale className="h-3 w-3" />
                Ver normas
              </Link>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Preview Executivo: 4 Cards Principais */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 2xl:grid-cols-4">
        <Card className="bg-[#0F172A] text-white border-[#0F172A] overflow-hidden">
          <CardContent className="p-5">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Investimento Total
            </span>
            <p
              id="proposal-kpi-price"
              className="mt-2 font-mono text-xl sm:text-2xl font-extrabold text-[#F59E0B] tabular-nums"
            >
              {formatCurrencyBRL(analysis.final_price_brl)}
            </p>
            <p className="mt-1 text-xs text-slate-300 font-mono">
              À vista: {formatCurrencyBRL(analysis.cash_price_brl)} (-{formatNumberBR(analysis.cash_discount_percent, 1)}%)
            </p>
          </CardContent>
        </Card>

        <Card className="border-[#FDE68A] bg-[#FFFBEB]/60 overflow-hidden">
          <CardContent className="p-5">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#92400E]">
              Payback Estimado
            </span>
            <p
              id="proposal-kpi-payback"
              className="mt-2 font-display text-xl font-extrabold text-[#0F172A]"
            >
              {analysis.simple_payback_label}
            </p>
            <p className="mt-1 text-xs text-[#78350F]">
              Descontado (TMA {formatNumberBR(analysis.discount_rate_annual_pct, 0)}%):{" "}
              <strong>{analysis.discounted_payback_label}</strong>
            </p>
          </CardContent>
        </Card>

        <Card className="border-[#A7F3D0] bg-[#ECFDF5]/70 overflow-hidden">
          <CardContent className="p-5">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#047857]">
              Economia no 1º Ano
            </span>
            <p
              id="proposal-kpi-year1-savings"
              className="mt-2 font-mono text-xl sm:text-2xl font-extrabold text-[#047857] tabular-nums"
            >
              {formatCurrencyBRL(analysis.annual_savings_year1_brl)}
            </p>
            <p className="mt-1 text-xs text-[#065F46] font-mono">
              Média {formatCurrencyBRL(analysis.avg_monthly_savings_brl)}/mês
            </p>
          </CardContent>
        </Card>

        <Card className="border-[#A7F3D0] bg-[#ECFDF5]/70 overflow-hidden">
          <CardContent className="p-5">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#047857]">
              Redução na Fatura
            </span>
            <p
              id="proposal-kpi-reduction"
              className="mt-2 font-mono text-xl sm:text-2xl font-extrabold text-[#10B981] tabular-nums"
            >
              {formatNumberBR(analysis.bill_reduction_pct, 1)}%
            </p>
            <p className="mt-1 text-xs text-[#065F46] font-mono">
              {formatCurrencyBRL(analysis.avg_bill_without_solar_brl)} →{" "}
              {formatCurrencyBRL(analysis.avg_bill_with_solar_brl)}/mês
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Faixa de Indicadores Avançados: TIR, VPL, Retorno 25 anos, HSP e Lei 14.300 */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 2xl:grid-cols-5">
        <div className="rounded-xl border border-[#A7F3D0] bg-white p-4">
          <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase text-[#047857]">
            <Percent className="h-3.5 w-3.5 text-[#10B981]" />
            TIR Anual
          </div>
          <p
            id="proposal-kpi-irr"
            className="mt-1.5 font-mono text-base xl:text-lg font-extrabold tracking-tight text-[#047857] whitespace-nowrap"
          >
            {formatNumberBR(analysis.irr_annual_pct, 1)}% a.a.
          </p>
        </div>

        <div className="rounded-xl border border-[#A7F3D0] bg-white p-4">
          <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase text-[#047857]">
            <TrendingUp className="h-3.5 w-3.5 text-[#10B981]" />
            VPL (25 anos)
          </div>
          <p
            id="proposal-kpi-npv"
            className="mt-1.5 font-mono text-base xl:text-lg font-extrabold tracking-tight text-[#047857] whitespace-nowrap"
          >
            {formatCurrencyBRL(analysis.npv_brl)}
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-white p-4">
          <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase text-[#64748B]">
            <TrendingUp className="h-3.5 w-3.5 text-[#0F172A]" />
            Lucro Líquido 25a
          </div>
          <p className="mt-1.5 font-mono text-base xl:text-lg font-extrabold tracking-tight text-[#0F172A] whitespace-nowrap">
            {formatCurrencyBRL(analysis.net_profit_25y_brl)}
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-white p-4">
          <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase text-[#64748B]">
            <MapPin className="h-3.5 w-3.5 text-[#F59E0B]" />
            Irradiação Local
          </div>
          <p className="mt-1.5 font-mono text-base font-extrabold text-[#0F172A]">
            HSP {formatNumberBR(analysis.hsp_annual_avg, 2)}
          </p>
          <p className="text-[11px] text-[#64748B] leading-tight">
            {analysis.detected_location}
            <br />
            Perdas globais: {formatNumberBR(analysis.system_losses_pct, 0)}%
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-white p-4 col-span-2 lg:col-span-1">
          <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase text-[#64748B]">
            <ShieldCheck className="h-3.5 w-3.5 text-[#0F172A]" />
            Lei 14.300 ({analysis.base_year})
          </div>
          <p className="mt-1.5 font-mono text-base font-extrabold text-[#0F172A]">
            Fio B {analysis.fio_b_year1_transition_pct}%
          </p>
          <p className="text-[11px] text-[#64748B] leading-tight">
            Disp. {analysis.availability_cost_kwh} kWh
            <br />
            CIP {formatCurrencyBRL(analysis.cip_monthly_brl)}
          </p>
        </div>
      </div>

      {/* Gráficos lado a lado: Consumo vs Geração + Curva de Payback 25 anos */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        {/* Gráfico 1: Consumo vs Geração Mensal */}
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <BarChart3 className="h-4 w-4 text-[#F59E0B] shrink-0" />
                  Consumo vs. Geração Estimada
                </CardTitle>
                <CardDescription>
                  Média consumo {formatNumberBR(analysis.avg_monthly_consumption_kwh, 0)} kWh vs. geração{" "}
                  {formatNumberBR(analysis.avg_monthly_generation_kwh, 0)} kWh/mês
                </CardDescription>
              </div>
              <Badge variant="outline" className="font-mono text-[11px] whitespace-nowrap shrink-0">
                {formatNumberBR(analysis.annual_generation_year1_kwh, 0)} kWh/ano
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center gap-4 text-xs text-[#475569]">
              <span className="inline-flex items-center gap-1.5 font-semibold">
                <span className="h-2.5 w-2.5 rounded-xs bg-[#0F172A]" />
                Consumo (kWh)
              </span>
              <span className="inline-flex items-center gap-1.5 font-semibold">
                <span className="h-2.5 w-2.5 rounded-xs bg-[#F59E0B]" />
                Geração Estimada (kWh)
              </span>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
              <div className="h-44 flex items-end gap-1.5 sm:gap-2">
                {analysis.monthly_comparison.map((m, idx) => {
                  const consPct = Math.max((m.consumption_kwh / maxEnergy) * 100, 4);
                  const genPct = Math.max((m.generation_kwh / maxEnergy) * 100, 4);
                  return (
                    <div
                      key={`${m.month}-${idx}`}
                      className="flex-1 flex flex-col items-center h-full justify-end"
                    >
                      <div className="w-full h-full flex items-end justify-center gap-0.5 sm:gap-1">
                        <div
                          title={`${m.month} — Consumo: ${m.consumption_kwh} kWh`}
                          className="flex-1 max-w-[14px] rounded-t-sm bg-[#0F172A] transition-all"
                          style={{ height: `${consPct}%` }}
                        />
                        <div
                          title={`${m.month} — Geração: ${m.generation_kwh} kWh`}
                          className="flex-1 max-w-[14px] rounded-t-sm bg-[#F59E0B] transition-all"
                          style={{ height: `${genPct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
              <div className="mt-2 flex gap-1.5 sm:gap-2">
                {analysis.monthly_comparison.map((m, idx) => (
                  <div
                    key={`lbl-${m.month}-${idx}`}
                    className="flex-1 text-center text-[10px] font-bold text-[#64748B]"
                  >
                    {m.month.split("/")[0]}
                  </div>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Gráfico 2: Curva de Payback / Fluxo Acumulado 25 anos */}
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <TrendingUp className="h-4 w-4 text-[#10B981] shrink-0" />
                  Curva de Retorno (25 Anos)
                </CardTitle>
                <CardDescription>
                  Fluxo acumulado simples vs. descontado (TMA {formatNumberBR(analysis.discount_rate_annual_pct, 0)}% a.a.)
                </CardDescription>
              </div>
              <Badge variant="emerald" className="whitespace-nowrap shrink-0">
                Payback {analysis.simple_payback_label}
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center gap-4 text-xs text-[#475569]">
              <span className="inline-flex items-center gap-1.5 font-semibold">
                <span className="h-0.5 w-4 bg-[#10B981]" />
                Acumulado Simples
              </span>
              <span className="inline-flex items-center gap-1.5 font-semibold">
                <span className="h-0.5 w-4 border-t-2 border-dashed border-[#0F172A]" />
                Acumulado Descontado
              </span>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3">
              <svg viewBox={`0 0 ${svgW} ${svgH}`} className="w-full h-44 overflow-visible">
                {/* Linha guia intermediária 50% */}
                <line
                  x1={padL}
                  y1={toY(maxCf / 2)}
                  x2={svgW - padR}
                  y2={toY(maxCf / 2)}
                  stroke="#E2E8F0"
                  strokeWidth="1"
                />
                <text x={padL - 8} y={toY(maxCf / 2) + 3} textAnchor="end" fontSize="10" fill="#94A3B8">
                  {`R$ ${Math.round(maxCf / 2000)}k`}
                </text>

                {/* Linha horizontal zero (ponto de equilíbrio) */}
                <line
                  x1={padL}
                  y1={zeroY}
                  x2={svgW - padR}
                  y2={zeroY}
                  stroke="#94A3B8"
                  strokeWidth="1"
                  strokeDasharray="4 3"
                />
                <text x={padL - 8} y={zeroY + 3} textAnchor="end" fontSize="10" fontWeight="600" fill="#475569">
                  R$ 0
                </text>
                <text x={padL - 8} y={padT + 8} textAnchor="end" fontSize="10" fontWeight="600" fill="#047857">
                  {`R$ ${Math.round(maxCf / 1000)}k`}
                </text>
                {svgH - padB - zeroY > 14 && (
                  <text x={padL - 8} y={svgH - padB + 4} textAnchor="end" fontSize="10" fill="#B91C1C">
                    {`-R$ ${Math.round(Math.abs(minCf) / 1000)}k`}
                  </text>
                )}

                {/* Curvas */}
                <path d={discPath} fill="none" stroke="#0F172A" strokeWidth="1.8" strokeDasharray="5 4" />
                <path d={simplePath} fill="none" stroke="#10B981" strokeWidth="2.8" />

                {/* Marcador do Payback */}
                {analysis.simple_payback_years > 0 && analysis.simple_payback_years < 25 && (
                  <g>
                    <circle
                      cx={toX(analysis.simple_payback_years)}
                      cy={zeroY}
                      r="5"
                      fill="#F59E0B"
                      stroke="#0F172A"
                      strokeWidth="1.5"
                    />
                  </g>
                )}

                {/* Eixo X (Anos) */}
                {[0, 5, 10, 15, 20, 25].map((yr) => (
                  <text
                    key={yr}
                    x={toX(yr)}
                    y={svgH - 6}
                    textAnchor="middle"
                    fontSize="10"
                    fill="#64748B"
                  >
                    Ano {yr}
                  </text>
                ))}
              </svg>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Tabela Resumida de Fluxo de Caixa (25 anos) */}
      <Card>
        <CardHeader>
          <CardTitle>Fluxo de Caixa Projetado — Horizonte de 25 Anos (Lei 14.300)</CardTitle>
          <CardDescription>
            Escalonamento do Fio B ({analysis.fio_b_share_pct}% da tarifa), degradação anual de 0,55%, O&amp;M preventivo (0,4%/ano) e inflação energética de {formatNumberBR(analysis.energy_inflation_annual_pct, 1)}% a.a.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs sm:text-sm">
              <thead>
                <tr className="border-b border-[#E2E8F0] text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                  <th className="py-2.5 pr-3">Período</th>
                  <th className="py-2.5 px-2 text-center">Fio B GD II</th>
                  <th className="py-2.5 px-2 text-right">Geração (kWh)</th>
                  <th className="py-2.5 px-2 text-right">Tarifa Est.</th>
                  <th className="py-2.5 px-2 text-right">Economia Anual</th>
                  <th className="py-2.5 px-2 text-right">Acum. Simples</th>
                  <th className="py-2.5 pl-2 text-right">Acum. Descontado</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0] font-mono tabular-nums">
                {analysis.cash_flow_25y
                  .filter((row) => MILESTONE_YEARS.has(row.year_index))
                  .map((row) => (
                    <tr
                      key={row.year_index}
                      className={cn(
                        row.year_index === 25 ? "bg-[#ECFDF5]/60 font-bold" : "hover:bg-[#F8FAFC]",
                      )}
                    >
                      <td className="py-2.5 pr-3 font-sans font-semibold text-[#0F172A]">
                        Ano {row.year_index}{" "}
                        <span className="text-xs font-normal text-[#64748B]">({row.calendar_year})</span>
                      </td>
                      <td className="py-2.5 px-2 text-center text-[#475569]">
                        {row.fio_b_transition_pct}%
                      </td>
                      <td className="py-2.5 px-2 text-right text-[#334155]">
                        {formatNumberBR(row.generation_kwh, 0)}
                      </td>
                      <td className="py-2.5 px-2 text-right text-[#334155]">
                        {formatCurrencyBRL(row.tariff_brl_kwh)}
                      </td>
                      <td className="py-2.5 px-2 text-right font-semibold text-[#047857]">
                        {formatCurrencyBRL(row.annual_savings_brl)}
                      </td>
                      <td
                        className={cn(
                          "py-2.5 px-2 text-right font-bold",
                          row.cumulative_simple_brl >= 0 ? "text-[#047857]" : "text-red-600",
                        )}
                      >
                        {formatCurrencyBRL(row.cumulative_simple_brl)}
                      </td>
                      <td
                        className={cn(
                          "py-2.5 pl-2 text-right",
                          row.cumulative_discounted_brl >= 0 ? "text-[#047857] font-semibold" : "text-[#64748B]",
                        )}
                      >
                        {formatCurrencyBRL(row.cumulative_discounted_brl)}
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Escopo de Equipamentos + Condições de Financiamento */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <Card className="xl:col-span-7">
          <CardHeader>
            <CardTitle>Escopo Técnico, Equipamentos e Garantias</CardTitle>
            <CardDescription>
              Tabela espelhada diretamente na página 3 da Proposta Comercial PDF.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#E2E8F0] text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                    <th className="py-2.5 pr-3">Item</th>
                    <th className="py-2.5 px-2">Marca / Modelo</th>
                    <th className="py-2.5 px-2 text-center">Qtd.</th>
                    <th className="py-2.5 pl-2">Garantia</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2E8F0]">
                  {analysis.equipment_scope.map((eq, idx) => (
                    <tr key={idx}>
                      <td className="py-2.5 pr-3 font-semibold text-[#0F172A] whitespace-nowrap">
                        {eq.category}
                      </td>
                      <td className="py-2.5 px-2 text-[#334155]">
                        <span className="font-semibold text-[#0F172A]">{eq.brand}</span> — {eq.model}
                      </td>
                      <td className="py-2.5 px-2 text-center font-mono font-semibold text-[#0F172A] whitespace-nowrap">
                        {eq.quantity}
                      </td>
                      <td className="py-2.5 pl-2 font-medium text-[#047857]">{eq.warranty}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>

        <Card className="xl:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <CreditCard className="h-4 w-4 text-[#F59E0B]" />
              Opções de Pagamento &amp; Financiamento
            </CardTitle>
            <CardDescription>
              Comparativo entre parcela mensal e economia estimada ({formatCurrencyBRL(analysis.avg_monthly_savings_brl)}/mês).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] p-3.5 flex items-center justify-between">
              <div>
                <p className="text-[11px] font-bold uppercase text-[#047857]">
                  À Vista ({formatNumberBR(analysis.cash_discount_percent, 1)}% desc.)
                </p>
                <p className="font-mono text-xl font-extrabold text-[#047857]">
                  {formatCurrencyBRL(analysis.cash_price_brl)}
                </p>
              </div>
              <Badge variant="emerald">Melhor condição</Badge>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#E2E8F0] text-[10px] font-bold uppercase tracking-wider text-[#64748B]">
                    <th className="py-2">Prazo</th>
                    <th className="py-2 text-right">Parcela Est.</th>
                    <th className="py-2 text-right">Saldo vs. Economia</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2E8F0] font-mono tabular-nums">
                  {analysis.financing_options.map((opt) => (
                    <tr key={opt.months}>
                      <td className="py-2 font-sans font-bold text-[#0F172A]">
                        {opt.months}x{" "}
                        <span className="font-mono font-normal text-[#64748B]">
                          ({formatNumberBR(opt.monthly_rate_pct, 2)}%)
                        </span>
                      </td>
                      <td className="py-2 text-right font-bold text-[#0F172A]">
                        {formatCurrencyBRL(opt.installment_brl)}
                      </td>
                      <td
                        className={cn(
                          "py-2 text-right font-bold",
                          opt.monthly_net_delta_brl >= 0 ? "text-[#047857]" : "text-[#64748B]",
                        )}
                      >
                        {opt.monthly_net_delta_brl >= 0 ? "+" : ""}
                        {formatCurrencyBRL(opt.monthly_net_delta_brl)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <Separator />

            <div className="flex items-center justify-between text-xs text-[#475569]">
              <span className="inline-flex items-center gap-1.5 font-semibold text-[#047857]">
                <Leaf className="h-4 w-4 text-[#10B981]" />
                Sustentabilidade (25 anos)
              </span>
              <span className="font-mono font-bold text-[#0F172A]">
                {formatNumberBR(analysis.co2_avoided_25y_tons, 1)} tCO₂ · {analysis.trees_equivalent_25y} árvores
              </span>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
