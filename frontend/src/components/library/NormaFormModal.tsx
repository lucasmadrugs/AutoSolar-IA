"use client";

import React, { useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileUp,
  Globe,
  Loader2,
  Lock,
  Trash2,
  Upload,
  X,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { createNormaDocumento, deleteNormaDocumento, updateNormaDocumento } from "@/lib/api";
import { formatFileSize } from "@/lib/formatters";
import type {
  ConcessionariaNormasSummary,
  NormaCategoria,
  NormaDocumento,
  NormaEscopo,
  NormaStatusVerificacao,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import {
  NORMA_ALLOWED_EXTENSIONS,
  NORMA_CATEGORIAS,
  NORMA_STATUS_META,
  validateNormaFileClient,
} from "./normasConstants";

export interface NormaModalInitialState {
  mode: "create" | "edit";
  doc?: NormaDocumento | null;
  defaultConcessionariaId?: string | null;
  defaultCategoria?: NormaCategoria;
}

interface NormaFormModalProps {
  initial: NormaModalInitialState | null;
  concessionarias: ConcessionariaNormasSummary[];
  onClose: () => void;
  onSaved: (message: string) => Promise<void> | void;
}

export function NormaFormModal({
  initial,
  concessionarias,
  onClose,
  onSaved,
}: NormaFormModalProps) {
  if (!initial) return null;
  return (
    <NormaFormModalInner
      key={initial.doc?.id ?? `new-${initial.defaultConcessionariaId ?? "nac"}-${initial.defaultCategoria ?? "norma_mmgd"}`}
      initial={initial}
      concessionarias={concessionarias}
      onClose={onClose}
      onSaved={onSaved}
    />
  );
}

function NormaFormModalInner({
  initial,
  concessionarias,
  onClose,
  onSaved,
}: {
  initial: NormaModalInitialState;
  concessionarias: ConcessionariaNormasSummary[];
  onClose: () => void;
  onSaved: (message: string) => Promise<void> | void;
}) {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const isEdit = initial.mode === "edit" && Boolean(initial.doc);
  const existingDoc = initial.doc ?? null;
  // Se o usuário tentar anexar PDF em um doc global mas não for admin, cria cópia no acervo privado
  const canEditExistingDirectly = Boolean(isEdit && existingDoc?.pode_editar);

  const [concessionariaId, setConcessionariaId] = useState<string>(
    existingDoc?.concessionaria_id ?? initial.defaultConcessionariaId ?? "",
  );
  const [categoria, setCategoria] = useState<NormaCategoria>(
    existingDoc?.categoria ?? initial.defaultCategoria ?? "norma_mmgd",
  );
  const [titulo, setTitulo] = useState(existingDoc?.titulo ?? "");
  const [codigoNorma, setCodigoNorma] = useState(existingDoc?.codigo_norma ?? "");
  const [revisao, setRevisao] = useState(existingDoc?.revisao ?? "");
  const [dataPublicacao, setDataPublicacao] = useState(existingDoc?.data_publicacao ?? "");
  const [formato, setFormato] = useState(existingDoc?.formato ?? "PDF");
  const [urlOficial, setUrlOficial] = useState(existingDoc?.url_oficial ?? "");
  const [statusVerificacao, setStatusVerificacao] = useState<NormaStatusVerificacao>(
    existingDoc?.status_verificacao ?? "arquivo_proprio",
  );
  const [resumoExigencias, setResumoExigencias] = useState(existingDoc?.resumo_exigencias ?? "");
  const [notasPraticas, setNotasPraticas] = useState(existingDoc?.notas_praticas ?? "");
  const observacaoVerificacao = existingDoc?.observacao_verificacao ?? "";
  const [escopo, setEscopo] = useState<NormaEscopo>(
    canEditExistingDirectly && existingDoc
      ? existingDoc.escopo
      : isAdmin && !isEdit
        ? "privado"
        : "privado",
  );

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const acceptFile = (file: File | null) => {
    setFileError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const validationErr = validateNormaFileClient(file);
    if (validationErr) {
      setFileError(validationErr);
      return;
    }
    setSelectedFile(file);
    const ext = file.name.split(".").pop()?.toUpperCase();
    if (ext === "DWG" || ext === "DXF") setFormato("DWG/DXF");
    else if (ext) setFormato(ext);
    if (statusVerificacao === "pendente_upload_manual" || statusVerificacao === "link_portal_sem_pdf") {
      setStatusVerificacao(escopo === "global" ? "oficial_verificado" : "arquivo_proprio");
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0] ?? null;
    acceptFile(file);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (titulo.trim().length < 3) {
      setErrorMsg("Informe um título com pelo menos 3 caracteres.");
      return;
    }

    setSaving(true);
    try {
      if (canEditExistingDirectly && existingDoc) {
        await updateNormaDocumento(existingDoc.id, {
          categoria,
          titulo: titulo.trim(),
          codigo_norma: codigoNorma.trim(),
          revisao: revisao.trim(),
          data_publicacao: dataPublicacao.trim(),
          formato,
          url_oficial: urlOficial.trim(),
          resumo_exigencias: resumoExigencias.trim(),
          notas_praticas: notasPraticas.trim(),
          status_verificacao: statusVerificacao,
          observacao_verificacao: observacaoVerificacao.trim(),
          arquivo: selectedFile,
        });
        await onSaved(
          selectedFile
            ? `Arquivo "${selectedFile.name}" anexado e documento atualizado com sucesso.`
            : "Norma / modelo atualizado com sucesso.",
        );
      } else {
        await createNormaDocumento({
          concessionaria_id: concessionariaId || null,
          categoria,
          titulo: titulo.trim(),
          codigo_norma: codigoNorma.trim(),
          revisao: revisao.trim(),
          data_publicacao: dataPublicacao.trim(),
          formato,
          url_oficial: urlOficial.trim() || undefined,
          resumo_exigencias: resumoExigencias.trim(),
          notas_praticas: notasPraticas.trim(),
          status_verificacao: statusVerificacao,
          observacao_verificacao: observacaoVerificacao.trim(),
          escopo: isAdmin ? escopo : "privado",
          arquivo: selectedFile,
        });
        await onSaved(
          escopo === "global" && isAdmin
            ? "Documento salvo no acervo global do sistema."
            : "Documento salvo no seu acervo privado da integradora.",
        );
      }
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao salvar norma / modelo.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!existingDoc || !existingDoc.pode_excluir) return;
    setDeleting(true);
    setErrorMsg(null);
    try {
      await deleteNormaDocumento(existingDoc.id);
      await onSaved("Documento excluído da biblioteca.");
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao excluir documento.");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div
      id="modal-norma-form"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F172A]/60 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="flex max-h-[92vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabeçalho */}
        <div className="flex items-center justify-between gap-3 border-b border-[#E2E8F0] bg-[#11182B] px-5 py-4 text-white">
          <div className="min-w-0">
            <p className="text-[10px] font-bold uppercase tracking-widest text-[#F5A114]">
              Curadoria Normativa &amp; Modelos
            </p>
            <h2 className="font-display text-base sm:text-lg font-extrabold truncate">
              {canEditExistingDirectly
                ? "Atualizar Norma / Anexar Arquivo"
                : isEdit
                  ? "Anexar Versão no Meu Acervo Privado"
                  : "Adicionar Norma / Modelo"}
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

        {/* Formulário */}
        <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto p-5 space-y-4">
          {errorMsg && (
            <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-800">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
              <span>{errorMsg}</span>
            </div>
          )}

          {/* Toggle de Escopo (somente na criação ou quando criando versão privada) */}
          {!canEditExistingDirectly && (
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3">
              <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                Escopo de Visibilidade (Multi-Tenant)
              </p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <button
                  type="button"
                  onClick={() => setEscopo("privado")}
                  className={cn(
                    "flex items-center gap-2.5 rounded-xl border px-3 py-2.5 text-left transition-all cursor-pointer",
                    escopo === "privado"
                      ? "border-[#11182B] bg-[#11182B] text-white"
                      : "border-[#E2E8F0] bg-white text-[#334155] hover:border-[#CBD5E1]",
                  )}
                >
                  <Lock className={cn("h-4 w-4 shrink-0", escopo === "privado" ? "text-[#F5A114]" : "text-[#64748B]")} />
                  <div>
                    <p className="text-xs font-bold">Meu Acervo / Nota do Integrador</p>
                    <p className={cn("text-[10px]", escopo === "privado" ? "text-slate-300" : "text-[#64748B]")}>
                      Privado da sua empresa (isolado por tenant)
                    </p>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={!isAdmin}
                  onClick={() => isAdmin && setEscopo("global")}
                  className={cn(
                    "flex items-center gap-2.5 rounded-xl border px-3 py-2.5 text-left transition-all",
                    !isAdmin && "opacity-50 cursor-not-allowed",
                    isAdmin && "cursor-pointer",
                    escopo === "global"
                      ? "border-[#F5A114] bg-[#FFFBEB] text-[#11182B]"
                      : "border-[#E2E8F0] bg-white text-[#334155] hover:border-[#CBD5E1]",
                  )}
                >
                  <Globe className={cn("h-4 w-4 shrink-0", escopo === "global" ? "text-[#D97706]" : "text-[#64748B]")} />
                  <div>
                    <p className="text-xs font-bold">Global do Sistema</p>
                    <p className="text-[10px] text-[#64748B]">
                      {isAdmin ? "Visível para todos os integradores (Admin)" : "Exclusivo perfil administrador"}
                    </p>
                  </div>
                </button>
              </div>
            </div>
          )}

          {/* Concessionária + Categoria */}
          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="norma-conc">Concessionária / Base</Label>
              <Select
                id="norma-conc"
                value={concessionariaId}
                disabled={canEditExistingDirectly}
                onChange={(e) => setConcessionariaId(e.target.value)}
              >
                <option value="">Base Regulatória Nacional (Federal / ABNT)</option>
                {concessionarias.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.sigla} — {c.ufs.join("/")} ({c.grupo_economico})
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="norma-categoria">Categoria do Documento *</Label>
              <Select
                id="norma-categoria"
                value={categoria}
                onChange={(e) => setCategoria(e.target.value as NormaCategoria)}
              >
                {NORMA_CATEGORIAS.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.label}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {/* Título */}
          <div className="space-y-1.5">
            <Label htmlFor="norma-titulo">Título do Documento / Modelo *</Label>
            <Input
              id="norma-titulo"
              required
              placeholder="Ex: GED 15303 — Conexão de Micro e Minigeração Distribuída"
              value={titulo}
              onChange={(e) => setTitulo(e.target.value)}
            />
          </div>

          {/* Código, Revisão, Data, Status */}
          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="norma-codigo">Código da Norma</Label>
              <Input
                id="norma-codigo"
                placeholder="Ex: ND 5.30, GED 15303"
                value={codigoNorma}
                onChange={(e) => setCodigoNorma(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="norma-revisao">Revisão / Edição</Label>
              <Input
                id="norma-revisao"
                placeholder="Ex: Rev. 2.13 ou Ver. 05"
                value={revisao}
                onChange={(e) => setRevisao(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="norma-data">Publicação / Vigência</Label>
              <Input
                id="norma-data"
                placeholder="Ex: 2025-08 ou 08/2025"
                value={dataPublicacao}
                onChange={(e) => setDataPublicacao(e.target.value)}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="norma-url">URL Oficial da Concessionária (opcional)</Label>
              <Input
                id="norma-url"
                type="url"
                placeholder="https://..."
                value={urlOficial}
                onChange={(e) => setUrlOficial(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="norma-status">Status de Verificação</Label>
              <Select
                id="norma-status"
                value={statusVerificacao}
                onChange={(e) => setStatusVerificacao(e.target.value as NormaStatusVerificacao)}
              >
                {(Object.keys(NORMA_STATUS_META) as NormaStatusVerificacao[]).map((key) => (
                  <option key={key} value={key}>
                    {NORMA_STATUS_META[key].label}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {/* Upload Drag-and-Drop */}
          <div className="space-y-1.5">
            <Label>Anexar Arquivo (PDF, DOCX, ODT, XLSX, DWG, DXF ou ZIP · máx. 25 MB)</Label>
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={cn(
                "flex flex-col items-center justify-center gap-1.5 rounded-xl border-2 border-dashed px-4 py-5 text-center transition-colors cursor-pointer",
                dragActive
                  ? "border-[#F5A114] bg-[#FFFBEB]"
                  : selectedFile
                    ? "border-emerald-300 bg-emerald-50/60"
                    : "border-[#CBD5E1] bg-[#F8FAFC] hover:border-[#94A3B8]",
              )}
            >
              <input
                ref={fileInputRef}
                id="input-norma-file"
                type="file"
                accept={NORMA_ALLOWED_EXTENSIONS.join(",")}
                className="hidden"
                onChange={(e) => acceptFile(e.target.files?.[0] ?? null)}
              />
              {selectedFile ? (
                <>
                  <CheckCircle2 className="h-6 w-6 text-emerald-600" />
                  <p className="text-xs font-bold text-emerald-900">{selectedFile.name}</p>
                  <p className="text-[11px] text-emerald-700">
                    {formatFileSize(selectedFile.size)} · Clique para substituir
                  </p>
                </>
              ) : (
                <>
                  <FileUp className="h-6 w-6 text-[#64748B]" />
                  <p className="text-xs font-bold text-[#11182B]">
                    Arraste o arquivo aqui ou clique para selecionar
                  </p>
                  <p className="text-[11px] text-[#64748B]">
                    {existingDoc?.has_uploaded_file
                      ? `Arquivo atual no cofre: ${existingDoc.original_filename || "anexado"} (enviar novo substitui o atual)`
                      : "Armazenado em cofre privado com validação de extensão e assinatura binária"}
                  </p>
                </>
              )}
            </div>
            {fileError && (
              <p className="text-xs font-semibold text-rose-700">{fileError}</p>
            )}
          </div>

          {/* Resumo + Notas Práticas */}
          <div className="space-y-1.5">
            <Label htmlFor="norma-resumo">Resumo Prático do Documento</Label>
            <Textarea
              id="norma-resumo"
              rows={2}
              placeholder="Descreva em 1–2 linhas o que esta norma ou modelo define/exige no projeto."
              value={resumoExigencias}
              onChange={(e) => setResumoExigencias(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="norma-notas">Notas &amp; Exigências Práticas do Escritório</Label>
            <Textarea
              id="norma-notas"
              rows={2}
              placeholder="Ex: Aprovação mais rápida anexando foto da etiqueta do disjuntor geral + ART assinada gov.br..."
              value={notasPraticas}
              onChange={(e) => setNotasPraticas(e.target.value)}
            />
          </div>

          {/* Rodapé */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E2E8F0] pt-4">
            <div>
              {canEditExistingDirectly && existingDoc?.pode_excluir && existingDoc.escopo === "privado" && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleDelete}
                  disabled={deleting || saving}
                  className="text-rose-600 border-rose-200 hover:bg-rose-50"
                >
                  {deleting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
                  Excluir
                </Button>
              )}
            </div>
            <div className="flex items-center gap-2">
              <Button type="button" variant="outline" size="sm" onClick={onClose} disabled={saving}>
                Cancelar
              </Button>
              <Button id="btn-submit-norma-form" type="submit" variant="navy" size="sm" disabled={saving}>
                {saving ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Upload className="h-3.5 w-3.5 text-[#F5A114]" />
                )}
                {canEditExistingDirectly ? "Salvar Alterações" : "Cadastrar na Biblioteca"}
              </Button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
