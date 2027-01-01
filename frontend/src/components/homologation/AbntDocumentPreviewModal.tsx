"use client";

import React, { useMemo, useRef, useState } from "react";
import { Download, FileText } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogBody,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { formatDocumentDisplayName } from "@/lib/documentDisplayNames";
import { formatNumberBR } from "@/lib/formatters";
import { normLabel } from "@/lib/journey";
import type {
  GuidedFlowResponse,
  HomologationDocumentKey,
  HomologationDossier,
  Project,
} from "@/lib/types";
import s from "./abntDocumentPaperStyles";

export type AbntPreviewDocId = "cover" | "memorial" | "access_form" | "procuracao";

interface AbntDocumentPreviewModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  initialDoc?: AbntPreviewDocId;
  project: Project;
  flow: GuidedFlowResponse;
  dossier: HomologationDossier;
  onDownloadDoc?: (docKey: HomologationDocumentKey) => void;
  exporting?: string | null;
}

function docDownloadKey(tab: AbntPreviewDocId): HomologationDocumentKey | null {
  if (tab === "memorial") return "memorial";
  if (tab === "access_form") return "access_form";
  if (tab === "procuracao") return "procuracao";
  return null;
}

export function AbntDocumentPreviewModal({
  open,
  onOpenChange,
  initialDoc = "cover",
  project,
  flow,
  dossier,
  onDownloadDoc,
  exporting = null,
}: AbntDocumentPreviewModalProps) {
  const tabs = useMemo(() => {
    const list: Array<{ id: AbntPreviewDocId; label: string }> = [
      { id: "cover", label: "Capa e índice" },
      { id: "memorial", label: "Memorial descritivo" },
      { id: "access_form", label: "Formulário de acesso" },
    ];
    if (!flow.applicant_is_holder) {
      list.push({ id: "procuracao", label: "Procuração particular" });
    }
    return list;
  }, [flow.applicant_is_holder]);

  const resolvedInitial = tabs.some((t) => t.id === initialDoc) ? initialDoc : "cover";
  const [activeDoc, setActiveDoc] = useState<AbntPreviewDocId>(resolvedInitial);
  const [prevOpen, setPrevOpen] = useState(open);
  const [prevInitial, setPrevInitial] = useState(initialDoc);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);

  if (open !== prevOpen || initialDoc !== prevInitial) {
    setPrevOpen(open);
    setPrevInitial(initialDoc);
    if (open) {
      setActiveDoc(resolvedInitial);
    }
  }

  const officialDocs = flow.manifesto.documentos.filter(
    (d) => d.status_template === "oficial_preenchido",
  );
  const nonOfficialDocs = flow.manifesto.documentos.filter(
    (d) => d.status_template !== "oficial_preenchido",
  );
  const nonApplicableSubs = flow.subetapas_avaliadas.filter((sub) => !sub.aplicavel);
  const accessFormIsOfficial = Boolean(
    dossier.official_forms ||
      officialDocs.some((d) => d.adapter_gerador === "access_form"),
  );
  const memorialIsOfficial = Boolean(
    dossier.official_forms ||
      officialDocs.some((d) => d.adapter_gerador === "memorial"),
  );
  const normSummary =
    flow.manifesto.identidade.normas.map(normLabel).join(" · ") || dossier.norm_code;
  const calc = dossier.calculations;
  const isWatermarked = Boolean(dossier.preview_watermark_applied);
  const readinessLabel =
    flow.honest_status?.rotulo ??
    dossier.honest_status?.rotulo ??
    (dossier.apto_para_protocolo
      ? "Apto para conferência final e protocolo (após assinaturas exigidas)"
      : "Pacote de estudo / conferência — revisar pendências antes do protocolo");
  const currentDownloadKey = docDownloadKey(activeDoc);
  const downloadLabel =
    activeDoc === "access_form" && accessFormIsOfficial
      ? "Baixar formulário oficial"
      : activeDoc === "memorial" && memorialIsOfficial
        ? "Baixar documento oficial"
        : "Baixar PDF";

  function handleTabKeyDown(event: React.KeyboardEvent<HTMLButtonElement>, index: number) {
    let nextIndex: number | null = null;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
    else if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = tabs.length - 1;
    if (nextIndex === null) return;
    event.preventDefault();
    const nextTab = tabs[nextIndex];
    setActiveDoc(nextTab.id);
    tabRefs.current[nextIndex]?.focus();
  }

  const activeTabLabel = tabs.find((t) => t.id === activeDoc)?.label ?? "Documento";

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      labelledBy="abnt-preview-dialog-title"
      className="flex w-[min(920px,96vw)] flex-col overflow-hidden"
    >
      <DialogHeader onClose={() => onOpenChange(false)}>
        <DialogTitle id="abnt-preview-dialog-title" className="flex items-center gap-2">
          <FileText className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" aria-hidden="true" />
          Prévia resumida — padrão visual inspirado na ABNT
        </DialogTitle>
        <DialogDescription className="text-xs">
          Prévia resumida em papel A4 claro (margens 30/20/20/30 mm, paginação e tabelas sóbrias no
          PDF) para documentos gerados pela AutoSolar IA — projeto{" "}
          <span className="font-mono">{project.code}</span>. O PDF completo inclui todas as seções
          técnicas e anexos; sem logotipo, assinatura ou dados inventados.
        </DialogDescription>
      </DialogHeader>

      <div className="shrink-0 space-y-2.5 border-b border-[var(--border)] bg-[var(--surface)] px-4 py-3 sm:px-6">
        <div
          role="tablist"
          aria-label="Documentos gerados pela AutoSolar"
          className="flex flex-wrap gap-1.5"
        >
          {tabs.map((tab, index) => {
            const selected = activeDoc === tab.id;
            return (
              <button
                key={tab.id}
                ref={(el) => {
                  tabRefs.current[index] = el;
                }}
                id={`abnt-tab-${tab.id}`}
                type="button"
                role="tab"
                aria-selected={selected}
                aria-controls={`abnt-panel-${tab.id}`}
                tabIndex={selected ? 0 : -1}
                onClick={() => setActiveDoc(tab.id)}
                onKeyDown={(e) => handleTabKeyDown(e, index)}
                className={
                  selected
                    ? "app-focus min-h-11 rounded border border-[var(--ink)] bg-[var(--ink)] px-3 text-xs font-bold text-[var(--surface)] sm:min-h-9"
                    : "app-focus min-h-11 rounded border border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] hover:border-[var(--line)] sm:min-h-9"
                }
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        {officialDocs.length > 0 && (
          <p className="rounded border border-[var(--border)] bg-[var(--surface-subtle)] px-3 py-2 text-[11.5px] leading-snug text-[var(--ink-muted)]">
            <strong className="text-[var(--ink)]">Modelos oficiais intocáveis:</strong>{" "}
            {officialDocs.map((d) => d.nome_oficial).join("; ")} preservam o layout original da
            concessionária e não são reformatados pela AutoSolar.
          </p>
        )}
      </div>

      <DialogBody className="p-0">
        <div
          id={`abnt-panel-${activeDoc}`}
          role="tabpanel"
          aria-labelledby={`abnt-tab-${activeDoc}`}
          className={s.desk}
        >
          <article
            data-document-paper="true"
            data-abnt-doc={activeDoc}
            aria-label={`Prévia resumida A4: ${activeTabLabel}`}
            className={`document-paper ${s.sheet}`}
          >
            {activeDoc !== "cover" && (
              <header className={s.runningHeader}>
                <span>
                  {activeTabLabel} · {project.code}
                </span>
                <span className={s.runningPage}>Prévia resumida</span>
              </header>
            )}

            {isWatermarked && (
              <div className={s.watermark} role="status">
                Prévia com marca d&apos;água — detalhamento técnico completo liberado após vincular o direito do projeto
              </div>
            )}

            {activeDoc === "cover" && (
              <>
                <header className={s.docHeader}>
                  <div className={s.docHeaderMain}>
                    <p className={s.kicker}>
                      Dossiê de homologação · Lei 14.300 / REN 1.000 (1.059)
                    </p>
                    <h3 className={s.title}>
                      Solicitação de Acesso — Microgeração Fotovoltaica
                    </h3>
                    <p className={s.subtitle}>
                      {project.client_name} · UC {dossier.uc_number || "Pendente"} ·{" "}
                      {formatNumberBR(project.system_power_kwp, 2)} kWp (CC) /{" "}
                      {formatNumberBR(project.inverter_power_kw, 2)} kW (CA)
                    </p>
                  </div>
                  <div className={s.headerAside}>
                    <div className={s.mono}>
                      <strong>{project.code}</strong>
                    </div>
                    <div>
                      {dossier.utility_display_name} ({dossier.norm_code})
                    </div>
                  </div>
                </header>

                <div className={s.notice}>
                  <p>
                    <strong>Estado do pacote:</strong> {readinessLabel}
                  </p>
                  <p>
                    <strong>Norma e escopo:</strong> {normSummary} · Ligações{" "}
                    {flow.manifesto.escopo.ligacoes_suportadas.join(", ")} · até{" "}
                    {flow.manifesto.escopo.potencia_max_kw} kW.
                  </p>
                  {nonOfficialDocs.length > 0 && (
                    <p>
                      <strong>Sem modelo oficial gerado pela plataforma:</strong>{" "}
                      {nonOfficialDocs.map((d) => d.nome_oficial).join("; ")}.
                    </p>
                  )}
                  {nonApplicableSubs.length > 0 && (
                    <p>
                      <strong>Não aplicáveis:</strong>{" "}
                      {nonApplicableSubs
                        .map((sub) => `${sub.titulo} (${sub.motivo_nao_aplicavel || "não aplicável"})`)
                        .join("; ")}
                      .
                    </p>
                  )}
                </div>

                <h4 className={s.sectionHeading}>1 Índice do dossiê técnico</h4>
                {isWatermarked && dossier.package_files.length === 0 ? (
                  <p className={s.notice}>
                    A relação completa de arquivos do pacote é exibida quando o direito de extração
                    está vinculado ao projeto.
                  </p>
                ) : (
                  <div
                    tabIndex={0}
                    role="region"
                    aria-label="Índice do dossiê técnico"
                    className={s.tableRegion}
                  >
                    <table className={s.table}>
                      <caption>Composição prevista do pacote consolidado</caption>
                      <thead>
                        <tr>
                          <th scope="col" className={s.centerCell}>Item</th>
                          <th scope="col">Documento</th>
                          <th scope="col" className={s.centerCell}>Formato</th>
                          <th scope="col" className={s.numCell}>Situação</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dossier.package_files.map((item, idx) => (
                          <tr key={item.filename}>
                            <td className={`${s.mono} ${s.centerCell}`}>
                              {String(idx + 1).padStart(2, "0")}
                            </td>
                            <td>{formatDocumentDisplayName(item.filename, item.title)}</td>
                            <td className={`${s.mono} ${s.centerCell}`}>{item.file_type}</td>
                            <td className={s.numCell}>
                              {item.status === "ready" ? "Pronto" : "Conferir"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                <footer className={s.runningFooter}>
                  <span>Dossiê consolidado via AutoSolar IA</span>
                  <span>
                    Conformidade: {dossier.checklist_passed}/{dossier.checklist_total} itens
                  </span>
                </footer>
              </>
            )}

            {activeDoc === "memorial" && (
              <>
                <header className={s.docHeader}>
                  <div className={s.docHeaderMain}>
                    <p className={s.kicker}>
                      Solicitação de acesso · Microgeração distribuída on-grid
                    </p>
                    <h3 className={s.title}>Memorial Descritivo Técnico e de Cálculo</h3>
                    <p className={s.subtitle}>
                      {formatNumberBR(project.system_power_kwp, 2)} kWp (CC) /{" "}
                      {formatNumberBR(project.inverter_power_kw, 2)} kW (CA) ·{" "}
                      {dossier.utility_display_name} ({dossier.norm_code})
                    </p>
                  </div>
                  <div className={s.headerAside}>
                    <div className={s.mono}>{project.code}</div>
                  </div>
                </header>

                {memorialIsOfficial ? (
                  <div className={s.notice}>
                    <p>
                      <strong>Modelo oficial da concessionária (intocável):</strong> Esta
                      distribuidora utiliza documento oficial próprio. A AutoSolar não reformata o
                      layout oficial; os dados abaixo são apenas prévia resumida da fonte única.
                    </p>
                  </div>
                ) : (
                  <div className={s.notice}>
                    <p>
                      <strong>Prévia resumida (seções 1–4):</strong> o PDF completo do memorial
                      reúne as 11 seções técnicas, gráfico mensal de geração, anexo fotográfico,
                      placa de advertência e responsabilidade técnica.
                    </p>
                  </div>
                )}

                <h4 className={s.sectionHeading}>
                  1 Identificação da unidade consumidora e padrão de entrada
                </h4>
                <div
                  tabIndex={0}
                  role="region"
                  aria-label="Identificação da unidade consumidora"
                  className={s.tableRegion}
                >
                  <table className={s.table}>
                    <caption>Dados cadastrais e de conexão da fonte única</caption>
                    <tbody>
                      <tr>
                        <th scope="row">Titular / Acessante</th>
                        <td className={s.kvValue}>{project.client_name}</td>
                      </tr>
                      <tr>
                        <th scope="row">CPF / CNPJ</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {project.client_document || "Não informado"}
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Unidade consumidora (UC)</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {dossier.uc_number || "Pendente"}
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Classe / Subgrupo</th>
                        <td className={s.kvValue}>
                          {dossier.consumer_class || "Não informada"} ·{" "}
                          {dossier.subgroup || "Não informado"}
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Endereço da instalação</th>
                        <td className={s.kvValue}>{project.installation_address}</td>
                      </tr>
                      <tr>
                        <th scope="row">Coordenadas (SIRGAS 2000)</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          Lat {dossier.latitude || "Pendente"} | Long{" "}
                          {dossier.longitude || "Pendente"}
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Ligação / Tensão / Disjuntor</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {project.connection_type} · {calc.voltage_label} ·{" "}
                          {calc.entrance_breaker_a > 0
                            ? `${calc.entrance_breaker_a} A (${formatNumberBR(calc.available_power_kw, 2)} kW)`
                            : "Disjuntor não declarado"}
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Potência de geração (inversor)</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {formatNumberBR(calc.inverter_power_kw, 2)} kW{" "}
                          <span className={calc.power_within_limit ? s.stampOk : s.stampAlert}>
                            {calc.power_within_limit ? "CONFORME" : "AUMENTO CARGA"}
                          </span>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                <h4 className={s.sectionHeading}>
                  2 Memória de cálculo e proteções (NBR 16690 / NBR 5410)
                </h4>
                <div className={s.formula}>{calc.dc_formula_text}</div>
                <div className={s.formula}>{calc.ac_formula_text}</div>
                <div
                  tabIndex={0}
                  role="region"
                  aria-label="Resumo de proteções elétricas"
                  className={s.tableRegion}
                >
                  <table className={s.table}>
                    <caption>Especificações de proteção e aterramento</caption>
                    <tbody>
                      <tr>
                        <th scope="row">Disjuntor de proteção CA</th>
                        <td className={s.kvValue}>{calc.ac_breaker_specification}</td>
                      </tr>
                      <tr>
                        <th scope="row">Proteção contra surtos (DPS)</th>
                        <td className={s.kvValue}>{calc.dps_specification}</td>
                      </tr>
                      <tr>
                        <th scope="row">Aterramento / equipotencialização</th>
                        <td className={s.kvValue}>{calc.grounding_specification}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                <h4 className={s.sectionHeading}>3 Fundamentação normativa aplicável</h4>
                {isWatermarked && dossier.applicable_norms.length === 0 ? (
                  <p className={s.notice}>
                    Lista normativa detalhada liberada no PDF gerado após vincular o direito do projeto.
                  </p>
                ) : (
                  <ul className={s.normsList}>
                    {dossier.applicable_norms.map((norm) => (
                      <li key={norm}>{norm}</li>
                    ))}
                  </ul>
                )}

                <h4 className={s.sectionHeading}>4 Responsabilidade técnica</h4>
                <div className={s.sigGrid}>
                  <div className={s.sigCol}>
                    <div className={s.sigSpace} aria-hidden="true" />
                    <div className={s.sigLine}>
                      <strong>Responsável técnico</strong>
                      <br />
                      Espaço reservado para assinatura
                    </div>
                  </div>
                </div>
              </>
            )}

            {activeDoc === "access_form" && (
              <>
                <header className={s.docHeader}>
                  <div className={s.docHeaderMain}>
                    <p className={s.kicker}>
                      Anexo I — REN ANEEL nº 1.000/2021 (1.059/2023)
                    </p>
                    <h3 className={s.title}>Formulário de Solicitação de Acesso</h3>
                    <p className={s.subtitle}>
                      {dossier.utility_display_name} ({dossier.norm_code}) · Projeto{" "}
                      <span className={s.mono}>{project.code}</span>
                    </p>
                  </div>
                </header>

                {accessFormIsOfficial ? (
                  <div className={s.notice}>
                    <p>
                      <strong>Modelo oficial da concessionária (intocável):</strong> Esta
                      distribuidora exige formulário próprio oficial. A AutoSolar não reformata o
                      layout oficial; os dados abaixo são apenas prévia resumida da fonte única.
                    </p>
                  </div>
                ) : (
                  <div className={s.notice}>
                    <p>
                      Prévia resumida do formulário genérico de estudo gerado pela AutoSolar IA em
                      padrão visual inspirado na ABNT (margens 30/20/20/30 mm, paginação e tabelas
                      sóbrias). Conferir exigências locais antes do protocolo.
                    </p>
                  </div>
                )}

                <h4 className={s.sectionHeading}>1 Dados da UC e da central geradora</h4>
                <div
                  tabIndex={0}
                  role="region"
                  aria-label="Dados da UC e central geradora"
                  className={s.tableRegion}
                >
                  <table className={s.table}>
                    <caption>Resumo para solicitação de orçamento de conexão</caption>
                    <tbody>
                      <tr>
                        <th scope="row">Titular / Razão social</th>
                        <td className={s.kvValue}>{project.client_name}</td>
                      </tr>
                      <tr>
                        <th scope="row">CPF / CNPJ</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {project.client_document || "Não informado"}
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Nº da UC</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {dossier.uc_number || "Pendente"}
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Endereço</th>
                        <td className={s.kvValue}>{project.installation_address}</td>
                      </tr>
                      <tr>
                        <th scope="row">Potência módulos / inversor</th>
                        <td className={`${s.kvValue} ${s.mono}`}>
                          {formatNumberBR(project.system_power_kwp, 2)} kWp /{" "}
                          {formatNumberBR(project.inverter_power_kw, 2)} kW
                        </td>
                      </tr>
                      <tr>
                        <th scope="row">Modalidade SCEE</th>
                        <td className={s.kvValue}>
                          {dossier.remote_self_consumption
                            ? "Autoconsumo remoto"
                            : "Geração na própria UC"}
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                <div className={s.sigGrid}>
                  <div className={s.sigCol}>
                    <div className={s.sigSpace} aria-hidden="true" />
                    <div className={s.sigLine}>
                      <strong>Responsável técnico</strong>
                    </div>
                  </div>
                  <div className={s.sigCol}>
                    <div className={s.sigSpace} aria-hidden="true" />
                    <div className={s.sigLine}>
                      <strong>{project.client_name}</strong>
                      <br />
                      Titular da UC
                    </div>
                  </div>
                </div>
              </>
            )}

            {activeDoc === "procuracao" && !flow.applicant_is_holder && (
              <>
                <h3 className={s.legalTitle}>Procuração Particular</h3>
                <p className={s.legalSubtitle}>
                  Outorga de poderes para solicitação de acesso · {dossier.utility_display_name}
                </p>

                <div className={s.partyBlock}>
                  <strong>OUTORGANTE (TITULAR DA UNIDADE CONSUMIDORA):</strong>{" "}
                  <strong>{project.client_name}</strong>, CPF/CNPJ{" "}
                  <span className={s.mono}>{project.client_document || "______________________"}</span>,
                  titular da UC <span className={s.mono}>{dossier.uc_number || "________"}</span>,
                  localizada em {project.installation_address}.
                </div>

                <div className={s.partyBlock}>
                  <strong>OUTORGADO:</strong> Identificação da empresa integradora e do responsável
                  técnico preenchida automaticamente a partir do Perfil Técnico no PDF exportado.
                </div>

                <p className={s.legalParagraph}>
                  Pelo presente instrumento particular de mandato, o(a) OUTORGANTE nomeia e constitui
                  o(a) OUTORGADO(A) como seu bastante procurador para, perante a concessionária{" "}
                  <strong>{dossier.utility_display_name}</strong>, praticar os atos necessários ao
                  protocolo, acompanhamento, cumprimento de exigências técnicas, solicitação de
                  vistoria e homologação do sistema de microgeração distribuída fotovoltaica de{" "}
                  <strong>{formatNumberBR(project.system_power_kwp, 2)} kWp</strong> (inversor{" "}
                  <strong>{formatNumberBR(project.inverter_power_kw, 2)} kW</strong>), nos termos da
                  Lei nº 14.300/2022 e da REN ANEEL nº 1.000/2021 (1.059/2023), referente ao projeto{" "}
                  <span className={s.mono}>{project.code}</span>.
                </p>

                <p className={s.legalDate}>
                  Local e data: ________________________, ______ de __________________ de ________.
                </p>

                <div className={s.sigGrid}>
                  <div className={s.sigCol}>
                    <div className={s.sigSpace} aria-hidden="true" />
                    <div className={s.sigLine}>
                      <strong>{project.client_name}</strong>
                      <br />
                      Outorgante · CPF/CNPJ:{" "}
                      <span className={s.mono}>
                        {project.client_document || "______________________"}
                      </span>
                    </div>
                  </div>
                </div>
              </>
            )}
          </article>
        </div>
      </DialogBody>

      <DialogFooter className="justify-between">
        <p className="text-[11.5px] text-[var(--ink-muted)]">
          Papel A4 mantido claro nos dois temas. Padrão visual inspirado na ABNT (margens
          30/20/20/30 mm, paginação e tabelas sóbrias no PDF).
        </p>
        <div className="flex flex-wrap items-center gap-2">
          {currentDownloadKey && onDownloadDoc && (
            <Button
              id="btn-abnt-preview-download"
              type="button"
              variant="outline"
              size="sm"
              loading={exporting === currentDownloadKey}
              disabled={Boolean(exporting)}
              onClick={() => onDownloadDoc(currentDownloadKey)}
              className="min-h-11 text-xs sm:min-h-9"
            >
              {exporting !== currentDownloadKey && (
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {downloadLabel}
            </Button>
          )}
          <Button
            type="button"
            variant="navy"
            size="sm"
            onClick={() => onOpenChange(false)}
            className="min-h-11 text-xs sm:min-h-9"
          >
            Fechar
          </Button>
        </div>
      </DialogFooter>
    </Dialog>
  );
}
