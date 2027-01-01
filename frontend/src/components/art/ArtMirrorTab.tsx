"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Copy, FileCheck2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  useSectionAutosave,
  type ProjectAutosaveCoordinator,
} from "@/hooks/useProjectAutosave";
import { getProjectArtDraft, saveProjectArtConfig, uploadGuidedFlowDocument, resolveAssetUrl } from "@/lib/api";
import {
  normalizeArtDraft,
  allowReplacement,
  confirmationReason,
  omittedFields,
  copyBlock,
  copyValue,
  mirrorGroups,
} from "@/lib/artMirror";
import { isVersionConflictError } from "@/lib/projectAutosave";
import type { ArtAttestation, ArtConfigInput, EtapaDestinoId } from "@/lib/types";

interface Props {
  projectId: string;
  focusField?: string | null;
  onDataChanged: () => void;
  onJump: (step: EtapaDestinoId, field: string) => void;
  onProposal: () => void;
  coordinator?: ProjectAutosaveCoordinator | null;
  onReloadProject?: () => Promise<void>;
}

const linkStyle = "app-focus inline-flex min-h-11 items-center py-1 text-xs font-semibold underline underline-offset-4 text-[var(--amber-700)] sm:min-h-9";
const hints = {
  confere: "Coincide",
  divergente: "Bloqueia o pacote pronto. Corrija a origem ou substitua o PDF.",
  nao_verificado: "Compare manualmente.",
};

const attestLabels: Record<ArtAttestation, string> = {
  document_type: "O tipo do documento corresponde à ART ou TRT indicada no espelho.",
  identifier: "O número ou código informado corresponde ao do documento.",
  client_name: "O titular ou contratante corresponde ao projeto.",
  engineer_name: "O responsável técnico e o registro correspondem ao perfil.",
  system_power_kwp: "A potência instalada corresponde à do projeto.",
};


/** Causa real sanitizada: mensagem do backend + status/código, sem detalhe interno. */
function realErrorMessage(err: unknown, fallback: string): string {
  if (!(err instanceof Error) || !err.message || /^Erro HTTP \d+$/.test(err.message)) return fallback;
  const meta = err as Error & { status?: unknown; code?: unknown };
  const parts: string[] = [];
  if (typeof meta.status === "number") parts.push(`HTTP ${meta.status}`);
  if (typeof meta.code === "string" && /^[a-z0-9_]+$/i.test(meta.code)) parts.push(meta.code);
  return parts.length ? `${err.message} (${parts.join(" · ")})` : err.message;
}

export function ArtMirrorTab(props: Props) {
  const [loaded, setLoaded] = useState<{ data: unknown } | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    getProjectArtDraft(props.projectId)
      .then((data) => {
        if (active) setLoaded({ data });
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, [props.projectId, attempt]);

  useEffect(() => {
    if (!loaded || props.focusField !== "art_assinada") return;
    const section = document.getElementById("field-art_assinada");
    section?.focus({ preventScroll: true });
    section?.scrollIntoView({ block: "start" });
  }, [loaded, props.focusField]);

  if (!loaded)
    return (
      <div role={failed ? "alert" : "status"} className="surface-sheet p-5">
        {failed ? (
          <>
            Não foi possível abrir os dados do projeto.{" "}
            <Button
              variant="outline"
              onClick={() => {
                setFailed(false);
                setAttempt(attempt + 1);
              }}
            >
              Tentar novamente
            </Button>
          </>
        ) : (
          "Abrindo dados do projeto…"
        )}
      </div>
    );
  return (
    <ArtMirrorForm
      {...props}
      initialDraft={loaded.data}
      onRefreshFailed={() => {
        setLoaded(null);
        setFailed(true);
      }}
    />
  );
}

export function ArtMirrorForm({
  projectId,
  onDataChanged,
  onJump,
  onProposal,
  coordinator = null,
  onReloadProject,
  initialDraft,
  onRefreshFailed,
}: Props & {
  initialDraft: unknown;
  onRefreshFailed: () => void;
}) {
  const [draft, setDraft] = useState(() => normalizeArtDraft(initialDraft));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [description, setDescription] = useState(draft.activity_description);
  const [number, setNumber] = useState(draft.protocol_number);
  const [code, setCode] = useState(draft.validation_code);
  const [attested, setAttested] = useState<ArtAttestation[]>([]);
  const baselineRef = useRef({
    activity_description: draft.activity_description,
    protocol_number: draft.protocol_number,
    validation_code: draft.validation_code,
  });

  function receive(input: unknown) {
    const data = normalizeArtDraft(input);
    setAttested([]);
    setDraft(data);
    setNumber(data.protocol_number);
    setCode(data.validation_code);
    setDescription(data.activity_description);
    baselineRef.current = {
      activity_description: data.activity_description,
      protocol_number: data.protocol_number,
      validation_code: data.validation_code,
    };
    return data;
  }

  function buildArtDiff(
    overrides?: Partial<{ activity_description: string; protocol_number: string; validation_code: string }>,
  ): ArtConfigInput {
    const nextDesc = overrides?.activity_description ?? description;
    const nextNum = overrides?.protocol_number ?? number;
    const nextCode = overrides?.validation_code ?? code;
    const diff: ArtConfigInput = {};
    if (nextDesc !== baselineRef.current.activity_description) diff.activity_description = nextDesc;
    if (nextNum !== baselineRef.current.protocol_number) diff.protocol_number = nextNum;
    if (nextCode !== baselineRef.current.validation_code) diff.validation_code = nextCode;
    return diff;
  }

  const autosave = useSectionAutosave<Record<string, unknown>>({
    coordinator,
    sectionId: "rt_art",
    draftEtapa: "rt_art",
    saveFn: async (diff, opts) => {
      const raw = await saveProjectArtConfig(projectId, diff as ArtConfigInput, {
        ...opts,
        draftMode: true,
      });
      const saved = normalizeArtDraft(raw);
      if (saved.review.sha256 !== draft.review.sha256 || saved.review.fingerprint !== draft.review.fingerprint) {
        setAttested([]);
      }
      setDraft(saved);
      baselineRef.current = {
        activity_description: saved.activity_description,
        protocol_number: saved.protocol_number,
        validation_code: saved.validation_code,
      };
      onDataChanged();
      return raw.project_versao;
    },
    onReloadSection: async () => {
      if (onReloadProject) await onReloadProject();
      else {
        receive(await getProjectArtDraft(projectId));
      }
    },
    onApplyToDuplicate: async (dupId, snapshot) => {
      await saveProjectArtConfig(dupId, snapshot as ArtConfigInput, {
        versaoBase: 1,
        draftMode: true,
        draftEtapa: "rt_art",
      });
    },
  });

  function scheduleArtChange(
    overrides: Partial<{ activity_description: string; protocol_number: string; validation_code: string }>,
  ) {
    if (overrides.activity_description !== undefined) setDescription(overrides.activity_description);
    if (overrides.protocol_number !== undefined) setNumber(overrides.protocol_number);
    if (overrides.validation_code !== undefined) setCode(overrides.validation_code);
    const diff = buildArtDiff(overrides);
    if (Object.keys(diff).length > 0) {
      autosave.scheduleSave(diff as Record<string, unknown>);
    } else {
      autosave.cancelPending();
    }
  }

  async function copy(value: string, label: string) {
    try {
      await copyValue(value, navigator.clipboard);
      setStatus("Cópia concluída · " + label);
    } catch {
      setStatus("Cópia indisponível. Selecione o texto para copiar manualmente.");
    }
  }

  async function update(action: "upload" | "save" | "confirm" | "description", file?: File) {
    if (busy || (action === "confirm" && reason)) return;
    if (action === "upload" && !allowReplacement(draft.review, (message) => window.confirm(message))) return;
    setBusy(true);
    setStatus("");
    setError("");
    try {
      if (action === "upload" && file) {
        // Drena o autosave antes do upload: salvar durante o envio muda a
        // versão/fingerprint do projeto e derruba o anexo no servidor.
        const flushed = coordinator ? await coordinator.flushAll() : await autosave.flush();
        if (!flushed) {
          setError("Há alterações não salvas ou um conflito pendente. Salve/resolva antes de anexar o PDF.");
          return;
        }
        autosave.cancelPending();
        const up = await uploadGuidedFlowDocument(
          projectId,
          "art_assinada",
          file,
          draft.review.sha256,
          { versaoBase: coordinator?.getVersao() },
        );
        const nextVer = up.project_versao ? Number(up.project_versao) : undefined;
        if (nextVer && Number.isInteger(nextVer)) {
          coordinator?.syncServerVersion(nextVer, {
            section: "rt_art",
            broadcast: true,
            markSaved: true,
          });
        }
        try {
          receive(await getProjectArtDraft(projectId));
        } catch {
          onRefreshFailed();
          return;
        }
      } else if (action === "description") {
        const raw = await saveProjectArtConfig(
          projectId,
          { activity_description: description },
          { versaoBase: coordinator?.getVersao(), draftMode: true, draftEtapa: "rt_art" },
        );
        autosave.cancelPending();
        coordinator?.syncServerVersion(raw.project_versao, {
          section: "rt_art",
          broadcast: true,
          markSaved: true,
        });
        const saved = normalizeArtDraft(raw);
        if (saved.review.sha256 !== draft.review.sha256 || saved.review.fingerprint !== draft.review.fingerprint) {
          setAttested([]);
        }
        setDraft(saved);
        baselineRef.current.activity_description = saved.activity_description;
        if (saved.activity_description !== description) {
          setError("Confira a descrição salva antes de continuar.");
          return;
        }
      } else {
        const payload: ArtConfigInput =
          action === "confirm"
            ? {
                confirm_review: true,
                attested_items: attested,
                review_sha256: draft.review.sha256 ?? "",
                review_fingerprint: draft.review.fingerprint,
                protocol_number: number,
                validation_code: code,
              }
            : { protocol_number: number, validation_code: code };
        const raw = await saveProjectArtConfig(projectId, payload, {
          versaoBase: coordinator?.getVersao(),
          draftMode: action !== "confirm",
          draftEtapa: "rt_art",
        });
        autosave.cancelPending();
        coordinator?.syncServerVersion(raw.project_versao, {
          section: "rt_art",
          broadcast: true,
          markSaved: true,
        });
        const saved = receive(raw);
        if (action === "confirm" && saved.review.state !== "conferido") {
          setError("A conferência continua pendente. Confira os dados abaixo.");
          return;
        }
      }
      onDataChanged();
      setStatus(
        action === "description"
          ? "Descrição salva no projeto."
          : action === "upload"
            ? "PDF recebido. Confira os dados abaixo."
            : action === "save"
              ? "Identificação salva."
              : "Conferência registrada.",
      );
    } catch (err) {
      if (isVersionConflictError(err) && coordinator) {
        const localSnapshot: Record<string, unknown> =
          action === "description"
            ? { activity_description: description }
            : action === "save"
              ? { protocol_number: number, validation_code: code }
              : {};
        coordinator.reportConflict({
          sectionId: "rt_art",
          conflict: err.conflict,
          localSnapshot,
          onApplyResolved: async (merged, targetVersion) => {
            if (Object.keys(merged).length === 0) {
              coordinator.clearConflict();
              if (onReloadProject) await onReloadProject();
              return;
            }
            const raw = await saveProjectArtConfig(projectId, merged as ArtConfigInput, {
              versaoBase: targetVersion,
              draftMode: true,
            });
            coordinator.clearConflict();
            coordinator.syncServerVersion(raw.project_versao, {
              section: "rt_art",
              broadcast: true,
              markSaved: true,
            });
            receive(raw);
            onDataChanged();
          },
          onReloadSection: async () => {
            autosave.cancelPending();
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
            else receive(await getProjectArtDraft(projectId));
          },
          onApplyToDuplicate: async (dupId) => {
            if (Object.keys(localSnapshot).length > 0) {
              await saveProjectArtConfig(dupId, localSnapshot as ArtConfigInput, {
                versaoBase: 1,
                draftMode: true,
              });
            }
            coordinator.clearConflict();
          },
        });
        return;
      }
      setError(
        realErrorMessage(
          err,
          action === "upload"
            ? "Não foi possível anexar o PDF. Confira o arquivo e tente novamente."
            : "Não foi possível salvar. Reabra a etapa RT e confira os dados antes de tentar novamente.",
        ),
      );
    } finally {
      setBusy(false);
    }
  }
  const { review, client_site } = draft;
  const groups = mirrorGroups(draft);
  const url =
    review.file_url?.startsWith("/api/v1/storage/asset?") && review.state !== "indisponivel"
      ? resolveAssetUrl(review.file_url)
      : null;
  const dirty = number !== draft.protocol_number || code !== draft.validation_code;
  const doc = client_site.client_document;
  const missing = omittedFields(groups, description);
  const reason = confirmationReason(review, dirty, attested);
  const edited = description !== draft.activity_description;
  return (
    <div className="space-y-5 text-sm text-[var(--ink)]">
      <section className="surface-sheet space-y-5 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-bold">Espelho para emissão da ART/TRT</h2>
          <Button
            variant="outline"
            onClick={() => copy(copyBlock(groups, description), "Bloco com documento mascarado")}
          >
            <Copy aria-hidden="true" size={16} />
            Copiar tudo
          </Button>
        </div>
        <p>
          Emita no CREA/CFT. O AutoSolar prepara os dados e confere o documento anexado; ele não emite ART/TRT.
        </p>
        <p className="text-xs text-[var(--ink-muted)]">
          A cópia em bloco inclui a descrição e mantém o CPF/CNPJ mascarado. Confira o preço informado com o
          contrato.
        </p>
        {missing.length > 0 && (
          <p className="text-xs font-medium text-[var(--amber-700)]">
            Ao copiar tudo, o bloco indicará os campos omitidos por falta de dados — {missing.join(", ")}.
          </p>
        )}
        <div className="grid items-start gap-5 lg:grid-cols-2">
          {groups.map((group) => (
            <div key={group.title} className="rounded-xl border border-[var(--line)] p-4">
              <h3 className="mb-2 font-bold">{group.title}</h3>
              <dl className="divide-y divide-[var(--line)]">
                {group.fields.map((f) => (
                  <div key={f.label} className="flex flex-wrap items-center justify-between gap-1 py-2">
                    <dt className="text-xs text-[var(--ink-muted)]">{f.label}</dt>
                    <dd className="flex min-w-0 flex-wrap items-center gap-1 font-medium">
                      {f.value ? (
                        <>
                          <span className="break-all">{f.value}</span>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="size-11 sm:size-9"
                            aria-label={"Copiar " + f.label}
                            onClick={() => copy(f.value, f.label)}
                          >
                            <Copy size={15} aria-hidden="true" />
                          </Button>
                          {f.key === "client_document" &&
                            /^(?:\d{11}|\d{14})$/.test(doc.replace(/[.\s/-]/g, "")) && (
                              <button type="button" className={linkStyle} onClick={() => copy(doc, "Documento completo")}>
                                Copiar completo
                              </button>
                            )}
                        </>
                      ) : f.origin === "conselho" ? (
                        "Preencher no CREA/CFT"
                      ) : f.origin === "perfil" ? (
                        <Link href="/perfil" className={linkStyle}>
                          Completar no perfil
                        </Link>
                      ) : (
                        <button
                          type="button"
                          className={linkStyle}
                          onClick={() => {
                            if (f.origin === "proposta") onProposal();
                            else if (f.origin === "cliente_uc" || f.origin === "equipamentos")
                              onJump(f.origin, f.key);
                          }}
                        >
                          {f.origin === "proposta"
                            ? "Ver proposta"
                            : f.origin === "cliente_uc"
                              ? "Completar em Cliente e UC"
                              : "Ver equipamentos"}
                        </button>
                      )}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          ))}
        </div>
        <div className="space-y-2">
          <Label htmlFor="art-description">Descrição da atividade</Label>
          <p id="art-help" className="text-xs">
            Indique projeto, execução ou ambos conforme o contrato. Salve o texto livre para usá-lo quando voltar.
            Ele não muda o cadastro nem os cálculos.
          </p>
          {!description && draft.technical_observations && (
            <Button
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => scheduleArtChange({ activity_description: draft.technical_observations })}
            >
              Usar sugestão do projeto
            </Button>
          )}
          <Textarea
            id="art-description"
            maxLength={3000}
            disabled={busy}
            aria-describedby="art-help"
            rows={3}
            value={description}
            onChange={(e) => scheduleArtChange({ activity_description: e.target.value })}
            onBlur={() => void autosave.flush()}
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" disabled={busy || !edited} onClick={() => update("description")}>
              Salvar descrição
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!description.trim()}
              onClick={() => copy(description, "Texto da atividade")}
            >
              Copiar descrição
            </Button>
            {edited && <span className="text-xs">Alterações ainda não salvas</span>}
          </div>
        </div>
      </section>
      <section id="field-art_assinada" tabIndex={-1} className="surface-sheet space-y-4 p-5">
        <h2 className="flex items-center gap-2 text-lg font-bold">
          <FileCheck2 aria-hidden="true" size={20} />
          Documento emitido pelo conselho
        </h2>
        <p>
          Esta comparação não autentica o documento no CREA/CFT. A assinatura do projeto é separada. Na Energisa,
          acima de 10 kW, confira a assinatura ICP-Brasil do RT no memorial, unifilar e anexos aplicáveis.
        </p>
        <div className="rounded-lg bg-[var(--surface-subtle)] p-4">
          <div role="status" aria-live="polite">
            <strong>{review.blocked ? "Pendente para o pacote pronto" : "Situação do anexo"}</strong>
            <p>{review.message}</p>
          </div>
          {review.original_filename && (
            <div className="mt-2 space-y-1 break-all text-xs">
              {url ? (
                <a className={linkStyle} href={url} target="_blank" rel="noopener noreferrer">
                  Abrir {review.original_filename}
                  <span className="sr-only"> (abre em nova aba)</span>
                </a>
              ) : (
                review.original_filename
              )}
              {review.uploaded_at && (
                <p>
                  Envio em {new Date(review.uploaded_at).toLocaleString("pt-BR")}
                  {review.file_size && ` · ${review.file_size.toLocaleString("pt-BR")} bytes`}
                </p>
              )}
              {review.sha256 && <p className="font-mono">SHA-256 {review.sha256}</p>}
              {review.reviewed_at && <p>Conferido em {new Date(review.reviewed_at).toLocaleString("pt-BR")}</p>}
            </div>
          )}
        </div>
        <fieldset disabled={busy} className="space-y-4">
          <legend className="sr-only">Anexo e conferência da ART/TRT</legend>
          <Label htmlFor="art-pdf">
            {review.original_filename
              ? "Substituir PDF e refazer a identificação e conferência"
              : "Anexar ART/TRT em PDF"}
          </Label>
          <Input
            id="art-pdf"
            type="file"
            accept="application/pdf,.pdf"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) void update("upload", file);
            }}
          />
          <div className="grid items-end gap-3 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="art-number">Número da ART/TRT</Label>
              <Input
                id="art-number"
                maxLength={60}
                value={number}
                onChange={(e) => scheduleArtChange({ protocol_number: e.target.value })}
                onBlur={() => void autosave.flush()}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="art-code">Código de validação</Label>
              <Input
                id="art-code"
                autoComplete="off"
                maxLength={100}
                value={code}
                onChange={(e) => scheduleArtChange({ validation_code: e.target.value })}
                onBlur={() => void autosave.flush()}
              />
            </div>
          </div>
          <Button variant="outline" disabled={!dirty} onClick={() => update("save")}>
            Salvar identificação
          </Button>
          {review.sha256 && review.state !== "indisponivel" && (
            <>
              <h3 className="font-bold">Projeto × ART/TRT</h3>
              <p className="text-xs">
                A leitura de texto é uma ajuda. Abra o PDF e compare também os campos sem leitura automática.
              </p>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <caption className="sr-only">Comparação entre projeto e PDF da ART/TRT</caption>
                  <thead>
                    <tr>
                      {["Campo", "Projeto ou informado", "PDF", "Conferência"].map((title) => (
                        <th scope="col" className="p-2" key={title}>
                          {title}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {review.rows.map((row) => (
                      <tr className="border-t border-[var(--line)]" key={row.key}>
                        <th className="p-2" scope="row">
                          {row.label}
                        </th>
                        <td className="max-w-52 break-words p-2">{row.project || "—"}</td>
                        <td className="max-w-52 break-words p-2">{row.document || "Sem leitura"}</td>
                        <td
                          className={row.state === "divergente" ? "p-2 font-bold text-[var(--amber-700)]" : "p-2"}
                        >
                          {hints[row.state]}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {review.state !== "conferido" && (
                <>
                  {review.required_attestations.length > 0 && (
                    <fieldset
                      className="space-y-2 rounded-lg border border-[var(--line)] p-4"
                      disabled={dirty || !review.can_confirm}
                    >
                      <legend className="font-semibold">Atestação manual do documento</legend>
                      <p>
                        Não foi possível identificar o tipo com segurança. Confira cada item no PDF. Se houver
                        diferença, corrija os dados ou substitua o arquivo.
                      </p>
                      {review.required_attestations.map((key) => (
                        <label key={key} className="flex min-h-11 cursor-pointer items-start gap-2.5 py-2">
                          <input
                            type="checkbox"
                            className="app-focus mt-0.5 size-5 shrink-0 accent-[var(--navy-950)]"
                            checked={attested.includes(key)}
                            onChange={(e) =>
                              setAttested(
                                e.target.checked ? [...attested, key] : attested.filter((item) => item !== key),
                              )
                            }
                          />
                          <span>{attestLabels[key]}</span>
                        </label>
                      ))}
                    </fieldset>
                  )}
                  {reason && (
                    <p id="art-confirm-reason" role="status" className="text-xs">
                      {reason}
                    </p>
                  )}
                  <Button
                    disabled={Boolean(reason)}
                    aria-describedby={reason ? "art-confirm-reason" : undefined}
                    onClick={() => update("confirm")}
                  >
                    {review.required_attestations.length
                      ? "Registrar conferência manual"
                      : "Conferi o PDF com o projeto"}
                  </Button>
                </>
              )}
            </>
          )}
        </fieldset>
        {error && <p role="alert">{error}</p>}
      </section>
      <div
        role="status"
        className="sticky bottom-4 w-fit rounded-lg bg-[var(--surface)] px-3 text-xs font-semibold shadow-sm"
      >
        {busy ? "Aguarde…" : status}
      </div>
    </div>
  );
}
