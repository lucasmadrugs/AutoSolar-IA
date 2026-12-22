"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ClipboardCheck,
  Download,
  ExternalLink,
  FileArchive,
  FileText,
  Loader2,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  downloadHomologationDocument,
  downloadHomologationUnifiedPdf,
  downloadHomologationZip,
  getProjectHomologation,
} from "@/lib/api";
import type {
  EtapaFluxoId,
  GuidedFlowResponse,
  HomologationDocumentKey,
  HomologationDossier,
  Project,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface DossierExportStepProps {
  project: Project;
  flow: GuidedFlowResponse;
  onNavigateEtapa: (etapa: EtapaFluxoId) => void;
  onExportCompleted: () => Promise<void>;
}

export function DossierExportStep({
  project,
  flow,
  onNavigateEtapa,
  onExportCompleted,
}: DossierExportStepProps) {
  const [dossier, setDossier] = useState<HomologationDossier | null>(null);
  const [loading, setLoading] = useState(true);
  const [techReviewConfirmed, setTechReviewConfirmed] = useState(false);
  const [exporting, setExporting] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  const rev = flow.revisao_final;
  const mustReturnToReview =
    !rev.revisao_concluida ||
    rev.bloqueado_exportacao_estudo ||
    rev.artefatos_desatualizados.length > 0;

  useEffect(() => {
    let mounted = true;
    getProjectHomologation(project.id)
      .then((d) => {
        if (mounted) setDossier(d);
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [project.id, flow.invalidation.base_fingerprint]);

  const nonOfficialDocs = flow.manifesto.documentos.filter(
    (d) => d.status_template !== "oficial_preenchido",
  );
  const nonApplicableSubs = flow.subetapas_avaliadas.filter((s) => !s.aplicavel);

  async function handleExport(kind: "zip" | "unified", mode: "estudo" | "pronto") {
    // Regra central 6.2: tentar exportar sem passar pela Revisão final (ou com stale/bloqueio) leva à Revisão final!
    if (mustReturnToReview || (mode === "pronto" && rev.bloqueado_exportacao_pronto)) {
      onNavigateEtapa("revisao_final");
      return;
    }
    if (!techReviewConfirmed) {
      setFeedback({
        type: "error",
        text: "Marque a confirmação de revisão técnica pelo RT antes de baixar o pacote.",
      });
      return;
    }
    setExporting(`${kind}-${mode}`);
    setFeedback(null);
    try {
      const res =
        kind === "zip"
          ? await downloadHomologationZip(true, project.id, project.code, undefined, mode)
          : await downloadHomologationUnifiedPdf(true, project.id, project.code, undefined, mode);
      await onExportCompleted();
      setFeedback({
        type: "success",
        text: `Arquivo gerado: ${res.filename} (${Math.round(res.size / 1024)} KB).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao exportar dossiê.",
      });
    } finally {
      setExporting(null);
    }
  }

  async function handleIndividualDoc(docKey: HomologationDocumentKey) {
    if (mustReturnToReview) {
      onNavigateEtapa("revisao_final");
      return;
    }
    setExporting(docKey);
    setFeedback(null);
    try {
      const res = await downloadHomologationDocument(project.id, project.code, docKey);
      setFeedback({ type: "success", text: `Documento baixado: ${res.filename}.` });
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Erro ao gerar documento individual.",
      });
    } finally {
      setExporting(null);
    }
  }

  return (
    <div className="space-y-5">
      {feedback && (
        <div
          role={feedback.type === "error" ? "alert" : "status"}
          className={cn(
            "rounded-xl border px-4 py-3 text-xs font-semibold",
            feedback.type === "success"
              ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]"
              : "border-red-200 bg-red-50 text-red-700",
          )}
        >
          {feedback.text}
        </div>
      )}

      {/* Barreira de Revisão Final / Erro Grave */}
      {mustReturnToReview && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-2.5 text-xs text-amber-950">
            {rev.bloqueado_exportacao_estudo ? (
              <ShieldAlert className="h-5 w-5 shrink-0 text-red-600 mt-0.5" />
            ) : (
              <AlertTriangle className="h-5 w-5 shrink-0 text-amber-700 mt-0.5" />
            )}
            <div>
              <p className="font-bold">
                {rev.bloqueado_exportacao_estudo
                  ? "Exportação bloqueada por erro grave de norma"
                  : rev.artefatos_desatualizados.length > 0
                    ? "Há artefatos desatualizados após alteração em dados-base"
                    : "Passe pela Revisão final antes de exportar"}
              </p>
              <p className="mt-0.5">
                Qualquer tentativa de exportação levará você à Revisão final para conferir pendências, erros graves ou regerar artefatos desatualizados.
              </p>
            </div>
          </div>
          <Button
            id="btn-dossier-goto-review"
            type="button"
            variant="navy"
            size="sm"
            onClick={() => onNavigateEtapa("revisao_final")}
            className="min-h-11"
          >
            <ClipboardCheck className="h-4 w-4 text-[#F5A114]" />
            Abrir Revisão final
          </Button>
        </div>
      )}

      {/* Capa declarativa do Dossiê */}
      <Card className="border-[#E2E8F0] shadow-xs">
        <CardHeader className="border-b border-[#F1F5F9] pb-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <FileArchive className="h-4 w-4 text-[#F5A114]" />
                Dossiê de Homologação — {flow.utility_company}
              </CardTitle>
              <CardDescription className="mt-0.5 text-xs">
                Capa declara norma/revisão, escopo suportado, modelos não oficiais e itens não aplicáveis.
              </CardDescription>
            </div>
            <Badge variant={rev.apto_para_protocolo ? "emerald" : "amber"}>
              {rev.apto_para_protocolo ? "Apto para protocolo" : "Pacote de estudo / conferência"}
            </Badge>
          </div>
        </CardHeader>

        <CardContent className="p-5 space-y-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs space-y-1.5">
              <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#64748B]">
                Norma, Revisão e Escopo Declarado
              </p>
              <p className="font-semibold text-[#11182B]">
                {flow.manifesto.identidade.normas
                  .map((n) => `${n.codigo} (${n.revisao})`)
                  .join(" · ")}
              </p>
              <p className="text-[#475569]">
                Ligações: {flow.manifesto.escopo.ligacoes_suportadas.join(", ")} · Potência até{" "}
                {flow.manifesto.escopo.potencia_max_kw} kW
              </p>
              <p className="text-[#475569]">{flow.manifesto.identidade.promessa_honesta}</p>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs space-y-1.5">
              <p className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#64748B]">
                Transparência dos Modelos e Aplicabilidade
              </p>
              {nonOfficialDocs.length > 0 ? (
                <p className="text-amber-900">
                  <strong>Sem modelo oficial gerado pela plataforma:</strong>{" "}
                  {nonOfficialDocs.map((d) => d.nome_oficial).join("; ")}.
                </p>
              ) : (
                <p className="text-[#047857] font-semibold">
                  Todos os modelos aplicáveis são oficiais e validados.
                </p>
              )}
              {nonApplicableSubs.length > 0 && (
                <p className="text-[#475569]">
                  <strong>Não aplicáveis neste projeto:</strong>{" "}
                  {nonApplicableSubs
                    .map((s) => `${s.titulo} (${s.motivo_nao_aplicavel || "não aplicável"})`)
                    .join("; ")}
                  .
                </p>
              )}
            </div>
          </div>

          {/* Confirmação do RT e Botões de Exportação */}
          <div className="rounded-xl border border-[#CBD5E1] bg-white p-4 space-y-3">
            <label className="flex items-start gap-2.5 text-xs text-[#11182B] cursor-pointer">
              <input
                id="chk-dossier-tech-review"
                type="checkbox"
                checked={techReviewConfirmed}
                onChange={(e) => setTechReviewConfirmed(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-[#11182B]"
              />
              <span>
                Declaro, como integrador/RT, que conferi os dados técnicos, modelos aplicáveis e
                assinaturas exigidas antes de gerar o pacote para revisão e protocolo próprio na
                concessionária.
              </span>
            </label>

            <div className="flex flex-wrap gap-2.5 pt-1">
              {!rev.bloqueado_exportacao_pronto && (
                <>
                  <Button
                    id="btn-export-pronto-zip"
                    type="button"
                    variant="navy"
                    disabled={Boolean(exporting)}
                    onClick={() => handleExport("zip", "pronto")}
                    className="min-h-11"
                  >
                    {exporting === "zip-pronto" ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <ShieldCheck className="h-4 w-4 text-[#10B981]" />
                    )}
                    Exportar Dossiê Pronto (.ZIP)
                  </Button>
                  <Button
                    id="btn-export-pronto-pdf"
                    type="button"
                    variant="outline"
                    disabled={Boolean(exporting)}
                    onClick={() => handleExport("unified", "pronto")}
                    className="min-h-11"
                  >
                    <FileText className="h-4 w-4" />
                    Exportar Dossiê Pronto (PDF Único)
                  </Button>
                </>
              )}

              <Button
                id="btn-export-estudo-zip"
                type="button"
                variant={rev.bloqueado_exportacao_pronto ? "navy" : "outline"}
                disabled={Boolean(exporting)}
                onClick={() => handleExport("zip", "estudo")}
                className="min-h-11"
              >
                {exporting === "zip-estudo" ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Download className="h-4 w-4 text-[#F5A114]" />
                )}
                Baixar Pacote de Estudo (.ZIP)
              </Button>

              <Button
                id="btn-export-estudo-pdf"
                type="button"
                variant="outline"
                disabled={Boolean(exporting)}
                onClick={() => handleExport("unified", "estudo")}
                className="min-h-11"
              >
                {exporting === "unified-estudo" ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <FileText className="h-4 w-4 text-[#D97706]" />
                )}
                Baixar Dossiê Unificado de Estudo (PDF)
              </Button>
            </div>
          </div>

          {/* Lista de arquivos do pacote */}
          {loading ? (
            <div className="flex items-center gap-2 py-4 text-xs text-[#64748B]">
              <Loader2 className="h-4 w-4 animate-spin text-[#F5A114]" />
              Carregando composição do pacote...
            </div>
          ) : (
            dossier && (
              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[#64748B]">
                  Arquivos do pacote ({dossier.package_files.length} arquivos)
                </h4>
                <div className="divide-y divide-[#F1F5F9] rounded-xl border border-[#E2E8F0] bg-white">
                  {dossier.package_files.map((item) => (
                    <div
                      key={item.filename}
                      className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
                    >
                      <div className="min-w-0">
                        <p className="font-mono font-bold text-[#11182B]">{item.filename}</p>
                        <p className="text-[11px] text-[#64748B]">
                          {item.title} · {item.note}
                        </p>
                      </div>
                      <Badge variant={item.status === "ready" ? "emerald" : "amber"}>
                        {item.file_type}
                      </Badge>
                    </div>
                  ))}
                </div>

                {/* Downloads avulsos rápidos */}
                <div className="flex flex-wrap gap-2 pt-2">
                  {(
                    [
                      ["access_form", "Formulário (PDF)"],
                      ["memorial", "Memorial (PDF)"],
                      ["procuracao", "Procuração (PDF)"],
                      ["plaque", "Placa Advertência (PDF)"],
                      ["datasheets", "Datasheets + INMETRO (PDF)"],
                    ] as Array<[HomologationDocumentKey, string]>
                  ).map(([key, label]) => (
                    <Button
                      key={key}
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={Boolean(exporting)}
                      onClick={() => handleIndividualDoc(key)}
                      className="min-h-10 text-xs"
                    >
                      <Download className="h-3.5 w-3.5 text-[#64748B]" />
                      {label}
                    </Button>
                  ))}
                </div>
              </div>
            )
          )}
        </CardContent>
      </Card>

      {/* Instruções de Protocolo no Portal da Concessionária */}
      <Card className="border-[#E2E8F0] shadow-xs">
        <CardHeader className="border-b border-[#F1F5F9] pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">
                Instruções de Protocolo — {flow.manifesto.protocolo.canal_portal}
              </CardTitle>
              <CardDescription className="text-xs">
                Passos externos executados pelo integrador/RT após a geração do dossiê.
              </CardDescription>
            </div>
            {flow.manifesto.protocolo.portal_url && (
              <Button asChild variant="outline" size="sm" className="min-h-10 text-xs">
                <a
                  href={flow.manifesto.protocolo.portal_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <ExternalLink className="h-3.5 w-3.5 text-[#D97706]" />
                  Acessar portal
                </a>
              </Button>
            )}
          </div>
        </CardHeader>
        <CardContent className="p-5 grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
          <div className="space-y-1.5">
            <p className="font-bold text-[#11182B]">Ordem recomendada de upload</p>
            <ol className="list-decimal pl-4 space-y-1 text-[#334155]">
              {flow.manifesto.protocolo.ordem_upload.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ol>
          </div>
          <div className="space-y-1.5">
            <p className="font-bold text-[#11182B]">Passos externos do integrador / RT</p>
            <ul className="list-disc pl-4 space-y-1 text-[#334155]">
              {flow.manifesto.protocolo.passos_externos_integrador.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ul>
            <p className="pt-1.5 text-[11px] text-[#64748B]">
              <strong>Procuração:</strong> {flow.manifesto.protocolo.procuracao_regra}
            </p>
          </div>
        </CardContent>
      </Card>

      <div className="flex items-center justify-between rounded-xl border border-[#E2E8F0] bg-white p-4 shadow-xs">
        <Button
          type="button"
          variant="outline"
          onClick={() => onNavigateEtapa("revisao_final")}
          className="min-h-11"
        >
          <ArrowLeft className="h-4 w-4" />
          Voltar (Revisão final)
        </Button>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#047857]">
          <CheckCircle2 className="h-4 w-4" />
          Etapa 7 de 7 · Dossiê
        </span>
      </div>
    </div>
  );
}
