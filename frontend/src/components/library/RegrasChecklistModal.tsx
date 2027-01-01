"use client";

import React, { useState } from "react";
import { Globe, Loader2, Lock, Save, X } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { StatusAlert } from "@/components/ui/status-alert";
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
  return (
    <Dialog
      open={Boolean(concessionaria)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      labelledBy="regras-checklist-modal-title"
      className="w-[min(680px,94vw)] max-h-[92dvh] p-0"
    >
      {concessionaria && (
        <RegrasChecklistModalInner
          key={concessionaria.id}
          concessionaria={concessionaria}
          onClose={onClose}
          onSaved={onSaved}
        />
      )}
    </Dialog>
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
      className="flex min-h-0 flex-1 flex-col overflow-hidden bg-[var(--surface)]"
    >
      <div className="flex items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--navy-950)] px-5 py-4 text-[var(--surface)]">
        <div className="min-w-0">
          <p className="font-mono text-[10px] font-bold uppercase tracking-widest text-[var(--amber-500)]">
            Exigências de Projeto &amp; Pegadinhas
          </p>
          <h2
            id="regras-checklist-modal-title"
            className="truncate font-sans text-base font-extrabold sm:text-lg"
          >
            Editar Checklist — {concessionaria.sigla} ({concessionaria.ufs.join("/")})
          </h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Fechar modal"
          className="app-focus-dark -mr-1.5 flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-[var(--radius-pill)] bg-[var(--surface)]/10 text-[var(--surface)]/85 transition-colors hover:bg-[var(--surface)]/20 hover:text-[var(--surface)]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto p-5 space-y-4">
        {errorMsg && (
          <StatusAlert severity="blocking" title={errorMsg} />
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
                    ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                    : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)]",
                )}
              >
                <Lock className={cn("h-3.5 w-3.5", escopo === "privado" ? "text-[var(--amber-500)]" : "text-[var(--ink-muted)]")} aria-hidden="true" />
                Salvar no Meu Escritório (Privado)
              </button>
              <button
                type="button"
                onClick={() => setEscopo("global")}
                className={cn(
                  "flex items-center gap-2 rounded-xl border px-3 py-2 text-left text-xs font-bold cursor-pointer",
                  escopo === "global"
                    ? "border-[var(--amber-500)] bg-[var(--amber-bg)] text-[var(--ink)]"
                    : "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)]",
                )}
              >
                <Globe className={cn("h-3.5 w-3.5", escopo === "global" ? "text-[var(--amber-700)]" : "text-[var(--ink-muted)]")} aria-hidden="true" />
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
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5 space-y-2.5">
            <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
              Requisitos Objetivos da Concessionária
            </p>
            <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
              <Checkbox
                checked={exigeMemorialProprio}
                onChange={(e) => setExigeMemorialProprio(e.target.checked)}
                label="Exige modelo próprio de Memorial Descritivo"
              />
              <Checkbox
                checked={exigeProcuracaoPropria}
                onChange={(e) => setExigeProcuracaoPropria(e.target.checked)}
                label="Exige modelo próprio de Procuração"
              />
              <Checkbox
                checked={exigeDwgDxf}
                onChange={(e) => setExigeDwgDxf(e.target.checked)}
                label="Exige arquivo CAD editável (DWG/DXF)"
              />
              <Checkbox
                checked={exigeDsvCa}
                onChange={(e) => setExigeDsvCa(e.target.checked)}
                label="Exige DSV (Seccionamento Visível CA)"
              />
              <div className="sm:col-span-2">
                <Checkbox
                  checked={atencaoInversao}
                  onChange={(e) => setAtencaoInversao(e.target.checked)}
                  label="Atenção redobrada: Análise de Inversão de Fluxo (REN 1.059 / Art. 73-A)"
                />
              </div>
            </div>

            <div className="pt-2 border-t border-[var(--border)] flex flex-wrap items-center gap-3 text-xs">
              <span className="font-semibold text-[var(--ink-muted)]">Reconhecimento de Firma na Procuração:</span>
              {(
                [
                  { id: "nao", label: "Não exige (aceita gov.br)" },
                  { id: "condicional", label: "Apenas se manuscrita / condicional" },
                  { id: "sim", label: "Exige firma / certificação" },
                ] as const
              ).map((opt) => (
                <label key={opt.id} className="inline-flex min-h-9 cursor-pointer items-center gap-1.5 text-[var(--ink)]">
                  <input
                    type="radio"
                    name="exige-firma"
                    checked={exigeFirma === opt.id}
                    onChange={() => setExigeFirma(opt.id)}
                    className="h-4 w-4 accent-[var(--navy-950)]"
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

          <div className="flex items-center justify-end gap-2 border-t border-[var(--border)] pt-4">
            <Button type="button" variant="outline" size="sm" onClick={onClose} disabled={saving}>
              Cancelar
            </Button>
            <Button id="btn-save-regras-checklist" type="submit" variant="navy" size="sm" disabled={saving}>
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin motion-reduce:animate-none" aria-hidden="true" /> : <Save className="h-3.5 w-3.5 text-[var(--amber-500)]" aria-hidden="true" />}
              Salvar Checklist
            </Button>
          </div>
      </form>
    </div>
  );
}
