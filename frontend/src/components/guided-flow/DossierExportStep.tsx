"use client";

import { normLabel } from "@/lib/journey";

import React, { useEffect, useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ClipboardCheck,
  Download,
  ExternalLink,
  Eye,
  FileArchive,
  FileText,
  Loader2,
  ShieldCheck,
} from "lucide-react";

import { AbntDocumentPreviewModal, type AbntPreviewDocId } from "@/components/homologation/AbntDocumentPreviewModal";
import { Stamp } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  downloadHomologationDocument,
  downloadHomologationUnifiedPdf,
  downloadHomologationZip,
  getProjectHomologation,
} from "@/lib/api";
import type { ProjectAutosaveCoordinator } from "@/hooks/useProjectAutosave";
import { formatDocumentDisplayName } from "@/lib/documentDisplayNames";
import type {
  EtapaFluxoId,
  GuidedFlowResponse,
  HomologationDocumentKey,
  HomologationDossier,
  Project,
} from "@/lib/types";

interface DossierExportStepProps {
  project: Project;
  flow: GuidedFlowResponse;
  onNavigateEtapa: (etapa: EtapaFluxoId) => void;
  onExportCompleted: () => Promise<void>;
  coordinator?: ProjectAutosaveCoordinator | null;
  onProjectUpdated?: (updated: Project) => void;
  onReloadProject?: () => Promise<void>;
}

export function DossierExportStep({
  project,
  flow,
  onNavigateEtapa,
  onExportCompleted,
  coordinator = null,
  onProjectUpdated,
  onReloadProject,
}: DossierExportStepProps) {
  const [dossier, setDossier] = useState<HomologationDossier | null>(null);
  const [loading, setLoading] = useState(true);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewDoc, setPreviewDoc] = useState<AbntPreviewDocId>("cover");
  const [techReviewConfirmed, setTechReviewConfirmed] = useState(false);
  const [techReviewError, setTechReviewError] = useState<string | null>(null);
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
  const isCpflUtility =
    (flow.manifesto.identidade.id ?? "").startsWith("cpfl/") ||
    /cpfl/i.test(flow.utility_company);

  async function handleExport(kind: "zip" | "unified", mode: "estudo" | "pronto") {
    // Regra central 6.2: tentar exportar sem passar pela Revisão final (ou com stale/bloqueio) leva à Revisão final!
    if (mustReturnToReview || (mode === "pronto" && (flow.ess_review || rev.bloqueado_exportacao_pronto))) {
      onNavigateEtapa("revisao_final");
      return;
    }
    if (!techReviewConfirmed) {
      const msg = "Marque a confirmação de revisão técnica pelo RT antes de baixar o pacote.";
      setTechReviewError(msg);
      setFeedback({ type: "error", text: msg });
      document.getElementById("chk-dossier-tech-review")?.focus();
      return;
    }
    setTechReviewError(null);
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
        text: `Arquivo gerado: ${formatDocumentDisplayName(res.filename)} (${Math.round(res.size / 1024)} KB).`,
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
      setFeedback({
        type: "success",
        text: `Documento baixado: ${formatDocumentDisplayName(res.filename)}.`,
      });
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
        <StatusAlert
          severity={feedback.type === "error" ? "blocking" : "success"}
          severityLabel={feedback.type === "error" ? "Erro" : "Concluído"}
          title={feedback.type === "error" ? "Atenção na exportação" : "Pacote gerado"}
          description={feedback.text}
        />
      )}

      {/* Barreira de Revisão Final / Erro Grave */}
      {mustReturnToReview && (
        <StatusAlert
          severity={rev.bloqueado_exportacao_estudo ? "blocking" : "warning"}
          severityLabel={rev.bloqueado_exportacao_estudo ? "Bloqueia exportação" : "Revisão pendente"}
          title={
            rev.bloqueado_exportacao_estudo
              ? "Exportação bloqueada por erro grave de norma"
              : rev.artefatos_desatualizados.length > 0
                ? "Há artefatos desatualizados após alteração em dados-base"
                : "Passe pela Revisão final antes de exportar"
          }
          description="Qualquer tentativa de exportação levará você à Revisão final para conferir pendências, erros graves ou regerar artefatos desatualizados."
          action={
            <Button
              id="btn-dossier-goto-review"
              type="button"
              variant="navy"
              onClick={() => onNavigateEtapa("revisao_final")}
            >
              <ClipboardCheck className="h-4 w-4 text-[var(--amber-500)]" aria-hidden="true" />
              Abrir Revisão final
            </Button>
          }
        />
      )}

      {/* Dossiê de Homologação — foco em baixar arquivos e ver o estado de cada um */}
      <Card marks>
        <CardHeader className="relative z-10 border-b border-[var(--border)] pb-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0 flex-1 basis-64">
              <h2 className="flex items-center gap-2 font-sans text-base font-bold leading-snug tracking-[-0.02em] text-[var(--ink)]">
                <FileArchive className="h-4 w-4 text-[var(--amber-600)]" aria-hidden="true" />
                Dossiê de Homologação — {flow.utility_company}
              </h2>
              <CardDescription className="mt-0.5 text-xs">
                Confira o estado de cada arquivo e baixe o dossiê consolidado ou os documentos avulsos.
              </CardDescription>
            </div>
            <Stamp
              className="h-auto max-w-full whitespace-normal text-left leading-snug"
              status={rev.apto_para_protocolo ? "pronto" : (rev.bloqueado_exportacao_estudo ? "bloqueado" : "em_revisao")}
              label={
                flow.honest_status?.rotulo ??
                dossier?.honest_status?.rotulo ??
                (rev.apto_para_protocolo ? "Pronto para conferência final e protocolo" : "Estudo exportável — não pronto para protocolo")
              }
            />
          </div>
        </CardHeader>

        <CardContent className="relative z-10 space-y-5 p-5">
          {/* Confirmação do RT e Botões de Exportação */}
          <div className="space-y-3 rounded-[var(--radius-control)] border border-[var(--line)] bg-[var(--surface)] p-4">
            <Checkbox
              id="chk-dossier-tech-review"
              checked={techReviewConfirmed}
              aria-invalid={Boolean(techReviewError) || undefined}
              aria-describedby={techReviewError ? "dossier-tech-review-error" : undefined}
              onChange={(e) => {
                setTechReviewConfirmed(e.target.checked);
                if (e.target.checked) setTechReviewError(null);
              }}
              label={
                <span className="text-xs leading-relaxed text-[var(--ink)]">
                  {flow.ess_review
                    ? "Estou ciente de que o pacote é de estudo e precisa de revisão técnica."
                    : "Declaro, como integrador/RT, que conferi os dados técnicos, modelos aplicáveis e assinaturas exigidas antes de gerar o pacote para revisão e protocolo próprio na concessionária."}
                </span>
              }
            />
            {techReviewError && (
              <p id="dossier-tech-review-error" role="alert" className="text-xs font-semibold text-[var(--danger-text)]">
                {techReviewError}
              </p>
            )}

            <p className="text-xs leading-relaxed text-[var(--ink-muted)]">
              No projeto grátis, o dossiê exporta apenas arquivos em PDF (sem <span className="font-mono">.DXF</span>, Excel do memorial ou formulários editáveis <span className="font-mono">.xlsx/.xlsm/.docx</span>).
              {isCpflUtility && (
                <>
                  {" "}Na CPFL, os Anexos E/F/G oficiais existem apenas em <span className="font-mono">.docx/.xlsx</span> e exigem projeto pago ou concessão.
                </>
              )}
            </p>

            <div className="flex flex-col gap-2.5 pt-1 sm:flex-row sm:flex-wrap">
              {!flow.ess_review && !rev.bloqueado_exportacao_pronto && (
                <>
                  <Button
                    id="btn-export-pronto-zip"
                    type="button"
                    variant="navy"
                    loading={exporting === "zip-pronto"}
                    disabled={Boolean(exporting)}
                    onClick={() => handleExport("zip", "pronto")}
                    className="h-auto min-h-11 w-full max-w-full whitespace-normal text-center sm:w-auto sm:whitespace-nowrap"
                  >
                    {exporting !== "zip-pronto" && (
                      <ShieldCheck className="h-4 w-4 shrink-0 text-[var(--amber-500)]" aria-hidden="true" />
                    )}
                    Exportar Dossiê Pronto (.ZIP)
                  </Button>
                  <Button
                    id="btn-export-pronto-pdf"
                    type="button"
                    variant="outline"
                    loading={exporting === "unified-pronto"}
                    disabled={Boolean(exporting)}
                    onClick={() => handleExport("unified", "pronto")}
                    className="h-auto min-h-11 w-full max-w-full whitespace-normal text-center sm:w-auto sm:whitespace-nowrap"
                  >
                    {exporting !== "unified-pronto" && (
                      <FileText className="h-4 w-4 shrink-0" aria-hidden="true" />
                    )}
                    Exportar Dossiê Pronto (PDF Único)
                  </Button>
                </>
              )}

              <Button
                id="btn-export-estudo-zip"
                type="button"
                variant={rev.bloqueado_exportacao_pronto ? "navy" : "outline"}
                loading={exporting === "zip-estudo"}
                disabled={Boolean(exporting)}
                onClick={() => handleExport("zip", "estudo")}
                className="h-auto min-h-11 w-full max-w-full whitespace-normal text-center sm:w-auto sm:whitespace-nowrap"
              >
                {exporting !== "zip-estudo" && (
                  <Download className="h-4 w-4 shrink-0 text-[var(--amber-600)]" aria-hidden="true" />
                )}
                Baixar Pacote de Estudo (.ZIP)
              </Button>

              <Button
                id="btn-export-estudo-pdf"
                type="button"
                variant="outline"
                loading={exporting === "unified-estudo"}
                disabled={Boolean(exporting)}
                onClick={() => handleExport("unified", "estudo")}
                className="h-auto min-h-11 w-full max-w-full whitespace-normal text-center sm:w-auto sm:whitespace-nowrap"
              >
                {exporting !== "unified-estudo" && (
                  <FileText className="h-4 w-4 shrink-0 text-[var(--amber-700)]" aria-hidden="true" />
                )}
                Baixar Dossiê Unificado de Estudo (PDF)
              </Button>
            </div>
          </div>

          {/* Lista de arquivos do pacote: Tabela no desktop + lista empilhada no mobile */}
          {loading ? (
            <div
              role="status"
              className="flex items-center gap-2 py-4 text-xs text-[var(--ink-muted)]"
            >
              <Loader2 className="h-4 w-4 animate-spin text-[var(--amber-600)]" aria-hidden="true" />
              Carregando composição do pacote…
            </div>
          ) : (
            dossier && (
              <div className="space-y-3">
                <h3 className="text-xs font-semibold text-[var(--ink-muted)]">
                  Arquivos do pacote ({dossier.package_files.length} arquivos)
                </h3>

                {/* Desktop */}
                <div className="hidden md:block">
                  <Table regionLabel="Arquivos do pacote de homologação">
                    <TableHeader>
                      <TableRow>
                        <TableHead>Arquivo</TableHead>
                        <TableHead>Documento</TableHead>
                        <TableHead>Tipo</TableHead>
                        <TableHead numeric>Estado</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {dossier.package_files.map((item) => {
                        const displayName = formatDocumentDisplayName(item.filename, item.title);
                        return (
                          <TableRow key={item.filename}>
                            <TableCell className="font-semibold text-[var(--ink)]">
                              {displayName}
                            </TableCell>
                            <TableCell>
                              {item.title && item.title !== displayName && (
                                <p className="text-xs font-semibold text-[var(--ink)]">{item.title}</p>
                              )}
                              <p className="text-[11.5px] text-[var(--ink-muted)]">{item.note}</p>
                            </TableCell>
                            <TableCell technical className="whitespace-nowrap">
                              {item.file_type}
                            </TableCell>
                            <TableCell numeric>
                              <Stamp
                                status={item.status === "ready" ? "pronto" : "pendencia"}
                                label={item.status === "ready" ? "Pronto" : "Conferir"}
                              />
                            </TableCell>
                          </TableRow>
                        );
                      })}
                    </TableBody>
                  </Table>
                </div>

                {/* Mobile */}
                <ul className="divide-y divide-[var(--border)] rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] md:hidden">
                  {dossier.package_files.map((item) => {
                    const displayName = formatDocumentDisplayName(item.filename, item.title);
                    return (
                      <li key={item.filename} className="space-y-1.5 p-3.5 text-xs">
                        <div className="flex flex-col items-start gap-1.5">
                          <Stamp
                            status={item.status === "ready" ? "pronto" : "pendencia"}
                            label={item.status === "ready" ? "Pronto" : "Conferir"}
                          />
                          <p className="w-full min-w-0 text-[12px] font-semibold [overflow-wrap:anywhere] text-[var(--ink)]">
                            {displayName}
                          </p>
                        </div>
                        {item.title && item.title !== displayName && (
                          <p className="font-medium text-[var(--ink)]">{item.title}</p>
                        )}
                        <p className="text-[11.5px] text-[var(--ink-muted)]">
                          <span className="font-mono">{item.file_type}</span> · {item.note}
                        </p>
                      </li>
                    );
                  })}
                </ul>

                {/* Downloads avulsos rápidos e editor inline A4 */}
                <div className="flex flex-wrap gap-2 pt-1">
                  <Button
                    id="btn-open-abnt-preview"
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setPreviewDoc("cover");
                      setPreviewOpen(true);
                    }}
                    className="min-h-11 text-xs"
                  >
                    <Eye className="h-3.5 w-3.5 text-[var(--ink)]" aria-hidden="true" />
                    Abrir editor de documentos (A4)
                  </Button>
                  {(
                    [
                      ["access_form", "Formulário (PDF)"],
                      ["memorial", "Memorial (PDF)"],
                      ...(!flow.applicant_is_holder
                        ? ([["procuracao", "Procuração (PDF)"]] as Array<[HomologationDocumentKey, string]>)
                        : []),
                      ["plaque", "Placa Advertência (PDF)"],
                      ["datasheets", "Datasheets + INMETRO (PDF)"],
                    ] as Array<[HomologationDocumentKey, string]>
                  ).map(([key, label]) => (
                    <Button
                      key={key}
                      type="button"
                      size="sm"
                      variant="outline"
                      loading={exporting === key}
                      disabled={Boolean(exporting)}
                      onClick={() => handleIndividualDoc(key)}
                      className="min-h-11 text-xs"
                    >
                      {exporting !== key && (
                        <Download className="h-3.5 w-3.5 text-[var(--ink-muted)]" aria-hidden="true" />
                      )}
                      {label}
                    </Button>
                  ))}
                </div>
              </div>
            )
          )}

          {/* Norma, escopo e transparência recolhidos atrás de "ver detalhes" */}
          <details
            data-testid="dossier-norm-details"
            className="group rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/70"
          >
            <summary className="app-focus flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-[var(--radius-control)] px-3.5 py-2.5 text-xs font-semibold text-[var(--ink)] hover:bg-[var(--surface-subtle)] [&::-webkit-details-marker]:hidden">
              <ChevronDown
                className="h-4 w-4 shrink-0 -rotate-90 text-[var(--ink-muted)] transition-transform group-open:rotate-0 motion-reduce:transition-none"
                aria-hidden="true"
              />
              <span>
                Ver detalhes de norma, escopo e transparência
                {nonOfficialDocs.length > 0
                  ? ` (${nonOfficialDocs.length} sem modelo oficial)`
                  : nonApplicableSubs.length > 0
                    ? ` (${nonApplicableSubs.length} não aplicável)`
                    : ""}
              </span>
            </summary>
            <div className="grid grid-cols-1 gap-3 border-t border-[var(--border)] p-3.5 md:grid-cols-2">
              <div className="space-y-1.5 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface)] p-3.5 text-xs">
                <p className="font-semibold text-[var(--ink-muted)]">
                  Norma, revisão e escopo declarado
                </p>
                <p className="font-mono font-semibold text-[var(--ink)]">
                  {flow.manifesto.identidade.normas
                    .map(normLabel)
                    .join(" · ")}
                </p>
                <p className="text-[var(--ink-muted)]">
                  Ligações: {flow.manifesto.escopo.ligacoes_suportadas.join(", ")} · Potência até{" "}
                  <span className="font-mono font-medium text-[var(--ink)]">
                    {flow.manifesto.escopo.potencia_max_kw} kW
                  </span>
                </p>
                <p className="text-[var(--ink-muted)]">{flow.manifesto.identidade.promessa_honesta}</p>
              </div>

              <div className="space-y-1.5 rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface)] p-3.5 text-xs">
                <p className="font-semibold text-[var(--ink-muted)]">
                  Transparência dos modelos e aplicabilidade
                </p>
                {flow.ess_review ? <p>{flow.ess_review.notice}</p> : nonOfficialDocs.length > 0 ? (
                  <p className="text-[var(--warning-text)]">
                    <strong>Sem modelo oficial gerado pela plataforma:</strong>{" "}
                    {nonOfficialDocs.map((d) => d.nome_oficial).join("; ")}.
                  </p>
                ) : (
                  <p className="font-semibold text-[var(--success-text)]">
                    Todos os modelos aplicáveis são oficiais e validados.
                  </p>
                )}
                {nonApplicableSubs.length > 0 && (
                  <p className="text-[var(--ink-muted)]">
                    <strong>Não aplicáveis neste projeto:</strong>{" "}
                    {nonApplicableSubs
                      .map((s) => `${s.titulo} (${s.motivo_nao_aplicavel || "não aplicável"})`)
                      .join("; ")}
                    .
                  </p>
                )}
              </div>
            </div>
          </details>
        </CardContent>
      </Card>

      {/* Instruções de Protocolo — acesso ao portal visível, passo a passo em detalhes */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="font-sans text-base">
                Protocolo — {flow.manifesto.protocolo.canal_portal}
              </CardTitle>
              <CardDescription className="text-xs">
                Passos externos executados pelo integrador/RT após baixar o dossiê.
              </CardDescription>
            </div>
            {flow.manifesto.protocolo.portal_url && (
              <Button asChild variant="outline" size="sm" className="min-h-11 text-xs">
                <a
                  href={flow.manifesto.protocolo.portal_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <ExternalLink className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                  Acessar portal
                  <span className="sr-only"> (abre em nova aba)</span>
                </a>
              </Button>
            )}
          </div>
        </CardHeader>
        <CardContent className="pt-0">
          <details
            data-testid="dossier-protocol-details"
            className="group rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-subtle)]/70"
          >
            <summary className="app-focus flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-[var(--radius-control)] px-3.5 py-2.5 text-xs font-semibold text-[var(--ink)] hover:bg-[var(--surface-subtle)] [&::-webkit-details-marker]:hidden">
              <ChevronDown
                className="h-4 w-4 shrink-0 -rotate-90 text-[var(--ink-muted)] transition-transform group-open:rotate-0 motion-reduce:transition-none"
                aria-hidden="true"
              />
              <span>Ver instruções de protocolo e ordem de upload</span>
            </summary>
            <div className="grid grid-cols-1 gap-5 border-t border-[var(--border)] p-4 text-xs md:grid-cols-2">
              <div className="space-y-1.5">
                <p className="font-semibold text-[var(--ink)]">Ordem recomendada de upload</p>
                <ol className="list-decimal space-y-1 pl-4 text-[var(--ink-muted)]">
                  {flow.manifesto.protocolo.ordem_upload.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ol>
              </div>
              <div className="space-y-1.5">
                <p className="font-semibold text-[var(--ink)]">Passos externos do integrador / RT</p>
                <ul className="list-disc space-y-1 pl-4 text-[var(--ink-muted)]">
                  {flow.manifesto.protocolo.passos_externos_integrador.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ul>
                <p className="pt-1.5 text-[11.5px] text-[var(--ink-muted)]">
                  <strong className="text-[var(--ink)]">Procuração:</strong>{" "}
                  {flow.applicant_is_holder
                    ? "Não aplicável neste projeto (solicitante é o próprio titular da UC)."
                    : flow.manifesto.protocolo.procuracao_regra}
                </p>
              </div>
            </div>
          </details>
        </CardContent>
      </Card>

      <div className="surface-sheet flex flex-wrap items-center justify-between gap-3 p-4">
        <Button
          type="button"
          variant="outline"
          onClick={() => onNavigateEtapa("revisao_final")}
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Voltar (Revisão final)
        </Button>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--success-text)]">
          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
          Etapa 7 de 7 · Dossiê
        </span>
      </div>

      {dossier && (
        <AbntDocumentPreviewModal
          open={previewOpen}
          onOpenChange={setPreviewOpen}
          initialDoc={previewDoc}
          project={project}
          flow={flow}
          dossier={dossier}
          coordinator={coordinator}
          onProjectUpdated={onProjectUpdated}
          onDossierUpdated={(next) => setDossier(next)}
          onReloadProject={onReloadProject}
          onDownloadDoc={(docKey) => void handleIndividualDoc(docKey)}
          exporting={exporting}
        />
      )}
    </div>
  );
}
