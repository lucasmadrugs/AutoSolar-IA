"use client";

import React, { useState } from "react";
import { AlertCircle, Globe, Loader2, Lock, Save, X } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { updateConcessionariaRegras } from "@/lib/api";
import type { ConcessionariaNormasSummary, NormaEscopo } from "@/lib/types";
import { cn } from "@/lib/utils";

interface RegrasChecklistModalProps {
  concessionaria: ConcessionariaNormasSummary | null;
  onClose: () => void;
  onSaved: (updated: ConcessionariaNormasSummary) => Promise<void> | void;
}

export function RegrasChecklistModal({
  concessionaria,
  onClose,
  onSaved,
}: RegrasChecklistModalProps) {
  if (!concessionaria) return null;
  return (
    <RegrasChecklistModalInner
      key={concessionaria.id}
      concessionaria={concessionaria}
      onClose={onClose}
      onSaved={onSaved}
    />
  );
}

function RegrasChecklistModalInner({
  concessionaria,
  onClose,
  onSaved,
}: {
  concessionaria: ConcessionariaNormasSummary;
  onClose: () => void;
  onSaved: (updated: ConcessionariaNormasSummary) => Promise<void> | void;
}) {
  const { user } = useAuth();
  const canManageGlobalRules = Boolean(
    user?.platform_permissions?.includes("global_rule:manage"),
  );
  const r = concessionaria.regras_projeto;

  const [escopo, setEscopo] = useState<NormaEscopo>("privado");
  const [formatosText, setFormatosText] = useState((r.formatos_aceitos || ["PDF"]).join(", "));
  const [assinaturaAceita, setAssinaturaAceita] = useState(r.assinatura_aceita || "");
  const [exigeMemorialProprio, setExigeMemorialProprio] = useState(Boolean(r.exige_modelo_memorial_proprio));
  const [exigeProcuracaoPropria, setExigeProcuracaoPropria] = useState(Boolean(r.exige_modelo_procuracao_proprio));
  const [exigeFirma, setExigeFirma] = useState<"nao" | "sim" | "condicional">(
    r.exige_reconhecimento_firma === true
      ? "sim"
      : r.exige_reconhecimento_firma === false
        ? "nao"
        : "condicional",
  );
  const [exigeDwgDxf, setExigeDwgDxf] = useState(Boolean(r.exige_dwg_dxf));
  const [exigeDsvCa, setExigeDsvCa] = useState(Boolean(r.exige_dsv_ca));
  const [atencaoInversao, setAtencaoInversao] = useState(Boolean(r.atencao_inversao_fluxo));
  const [regrasInversao, setRegrasInversao] = useState(r.regras_inversao_fluxo || "");
  const [obsPadraoEntrada, setObsPadraoEntrada] = useState(r.obs_padrao_entrada || "");
  const [pegadinhasText, setPegadinhasText] = useState((r.pegadinhas_reprovacao || []).join("\n"));
  const [notasPersonalizadas, setNotasPersonalizadas] = useState(r.notas_personalizadas || "");

  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setErrorMsg(null);
    try {
      const formatos = formatosText
        .split(",")
        .map((f) => f.trim().toUpperCase())
        .filter(Boolean);
      const pegadinhas = pegadinhasText
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean);

      const updated = await updateConcessionariaRegras(concessionaria.id, {
        escopo: canManageGlobalRules ? escopo : "privado",
        formatos_aceitos: formatos.length > 0 ? formatos : ["PDF"],
        assinatura_aceita: assinaturaAceita.trim(),
        exige_modelo_memorial_proprio: exigeMemorialProprio,
        exige_modelo_procuracao_proprio: exigeProcuracaoPropria,
        exige_reconhecimento_firma:
          exigeFirma === "sim" ? true : exigeFirma === "nao" ? false : null,
        exige_dwg_dxf: exigeDwgDxf,
        exige_dsv_ca: exigeDsvCa,
        atencao_inversao_fluxo: atencaoInversao,
        regras_inversao_fluxo: regrasInversao.trim(),
        obs_padrao_entrada: obsPadraoEntrada.trim(),
        pegadinhas_reprovacao: pegadinhas,
        notas_personalizadas: notasPersonalizadas.trim(),
      });
      await onSaved(updated);
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao salvar checklist da concessionária.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      id="modal-regras-checklist"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F172A]/60 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="flex max-h-[92vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between gap-3 border-b border-[#E2E8F0] bg-[#11182B] px-5 py-4 text-white">
          <div className="min-w-0">
            <p className="text-[10px] font-bold uppercase tracking-widest text-[#F5A114]">
              Exigências de Projeto &amp; Pegadinhas
            </p>
            <h2 className="font-display text-base sm:text-lg font-extrabold truncate">
              Editar Checklist — {concessionaria.sigla} ({concessionaria.ufs.join("/")})
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar modal"
            className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/10 text-slate-200 hover:bg-white/20 cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto p-5 space-y-4">
          {errorMsg && (
            <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-800">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
              <span>{errorMsg}</span>
            </div>
          )}

          {/* Escopo */}
          {canManageGlobalRules && (
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <button
                type="button"
                onClick={() => setEscopo("privado")}
                className={cn(
                  "flex items-center gap-2 rounded-xl border px-3 py-2 text-left text-xs font-bold cursor-pointer",
                  escopo === "privado"
                    ? "border-[#11182B] bg-[#11182B] text-white"
                    : "border-[#E2E8F0] bg-[#F8FAFC] text-[#334155]",
                )}
              >
                <Lock className={cn("h-3.5 w-3.5", escopo === "privado" ? "text-[#F5A114]" : "text-[#64748B]")} />
                Salvar no Meu Escritório (Privado)
              </button>
              <button
                type="button"
                onClick={() => setEscopo("global")}
                className={cn(
                  "flex items-center gap-2 rounded-xl border px-3 py-2 text-left text-xs font-bold cursor-pointer",
                  escopo === "global"
                    ? "border-[#F5A114] bg-[#FFFBEB] text-[#11182B]"
                    : "border-[#E2E8F0] bg-[#F8FAFC] text-[#334155]",
                )}
              >
                <Globe className={cn("h-3.5 w-3.5", escopo === "global" ? "text-[#D97706]" : "text-[#64748B]")} />
                Atualizar Padrão Global (Plataforma)
              </button>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="regras-formatos">Formatos Aceitos (separados por vírgula)</Label>
              <Input
                id="regras-formatos"
                value={formatosText}
                onChange={(e) => setFormatosText(e.target.value)}
                placeholder="PDF, DWG, DXF, XLSX"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="regras-assinatura">Tipo de Assinatura Aceita</Label>
              <Input
                id="regras-assinatura"
                value={assinaturaAceita}
                onChange={(e) => setAssinaturaAceita(e.target.value)}
                placeholder="gov.br / ICP-Brasil ou manuscrita com RG"
              />
            </div>
          </div>

          {/* Flags objetivas */}
          <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-2.5">
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
              Requisitos Objetivos da Concessionária
            </p>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs font-medium text-[#1E293B]">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={exigeMemorialProprio}
                  onChange={(e) => setExigeMemorialProprio(e.target.checked)}
                  className="h-4 w-4 rounded border-[#CBD5E1] accent-[#11182B]"
                />
                Exige modelo próprio de Memorial Descritivo
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={exigeProcuracaoPropria}
                  onChange={(e) => setExigeProcuracaoPropria(e.target.checked)}
                  className="h-4 w-4 rounded border-[#CBD5E1] accent-[#11182B]"
                />
                Exige modelo próprio de Procuração
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={exigeDwgDxf}
                  onChange={(e) => setExigeDwgDxf(e.target.checked)}
                  className="h-4 w-4 rounded border-[#CBD5E1] accent-[#11182B]"
                />
                Exige arquivo CAD editável (DWG/DXF)
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={exigeDsvCa}
                  onChange={(e) => setExigeDsvCa(e.target.checked)}
                  className="h-4 w-4 rounded border-[#CBD5E1] accent-[#11182B]"
                />
                Exige DSV (Seccionamento Visível CA)
              </label>
              <label className="flex items-center gap-2 cursor-pointer sm:col-span-2">
                <input
                  type="checkbox"
                  checked={atencaoInversao}
                  onChange={(e) => setAtencaoInversao(e.target.checked)}
                  className="h-4 w-4 rounded border-[#CBD5E1] accent-[#D97706]"
                />
                Atenção redobrada: Análise de Inversão de Fluxo (REN 1.059 / Art. 73-A)
              </label>
            </div>

            <div className="pt-2 border-t border-[#E2E8F0] flex flex-wrap items-center gap-3 text-xs">
              <span className="font-semibold text-[#475569]">Reconhecimento de Firma na Procuração:</span>
              {(
                [
                  { id: "nao", label: "Não exige (aceita gov.br)" },
                  { id: "condicional", label: "Apenas se manuscrita / condicional" },
                  { id: "sim", label: "Exige firma / certificação" },
                ] as const
              ).map((opt) => (
                <label key={opt.id} className="inline-flex items-center gap-1.5 cursor-pointer text-[#1E293B]">
                  <input
                    type="radio"
                    name="exige-firma"
                    checked={exigeFirma === opt.id}
                    onChange={() => setExigeFirma(opt.id)}
                    className="accent-[#11182B]"
                  />
                  {opt.label}
                </label>
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="regras-padrao">Observações sobre Padrão de Entrada (DPS / Disjuntor / Aterramento / Cabos)</Label>
            <Textarea
              id="regras-padrao"
              rows={2}
              value={obsPadraoEntrada}
              onChange={(e) => setObsPadraoEntrada(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="regras-inversao">Regras de Inversão de Fluxo / Grid-Zero</Label>
            <Textarea
              id="regras-inversao"
              rows={2}
              value={regrasInversao}
              onChange={(e) => setRegrasInversao(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="regras-pegadinhas">
              Principais Motivos de Reprovação (&ldquo;Pegadinhas da Concessionária&rdquo; — 1 por linha)
            </Label>
            <Textarea
              id="regras-pegadinhas"
              rows={3}
              value={pegadinhasText}
              onChange={(e) => setPegadinhasText(e.target.value)}
              placeholder="Ex: Divergência entre corrente do disjuntor no unifilar e na foto do padrão"
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="regras-notas">Notas Internas do Integrador</Label>
            <Textarea
              id="regras-notas"
              rows={2}
              value={notasPersonalizadas}
              onChange={(e) => setNotasPersonalizadas(e.target.value)}
              placeholder="Anotações de engenharia, prazos observados na regional, contatos..."
            />
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-[#E2E8F0] pt-4">
            <Button type="button" variant="outline" size="sm" onClick={onClose} disabled={saving}>
              Cancelar
            </Button>
            <Button id="btn-save-regras-checklist" type="submit" variant="navy" size="sm" disabled={saving}>
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5 text-[#F5A114]" />}
              Salvar Checklist
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
