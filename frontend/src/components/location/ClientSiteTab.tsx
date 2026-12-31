"use client";

import { useEffect, useRef, useState } from "react";
import { MapPinned, Save, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { InvoiceMergeDiffPanel } from "@/components/wizard/InvoiceMergeDiffPanel";
import {
  useSectionAutosave,
  type ProjectAutosaveCoordinator,
} from "@/hooks/useProjectAutosave";
import { applyInvoiceMerge, getProject, previewInvoiceMerge, updateProject } from "@/lib/api";
import { validateCpfCnpjInline } from "@/lib/formatters";
import { isVersionConflictError } from "@/lib/projectAutosave";
import type {
  InvoiceMergeDecision,
  InvoiceMergePreviewResponse,
  Project,
  ProjectUpdateInput,
  PointRole,
  VerifiedPoint,
} from "@/lib/types";
import { LocationPicker, MailingAddress } from "./LocationPicker";

interface ClientSiteTabProps {
  project: Project;
  onSaved: (p: Project, opts?: { fromAutosave?: boolean }) => void;
  coordinator?: ProjectAutosaveCoordinator | null;
  onReloadProject?: () => Promise<void>;
}

export function ClientSiteTab({
  project,
  onSaved,
  coordinator = null,
  onReloadProject,
}: ClientSiteTabProps) {
  const site = project.location;
  const [name, setName] = useState(project.client_name);
  const [document, setDocument] = useState(project.client_document);
  const [phone, setPhone] = useState(project.client_phone ?? "");
  const [email, setEmail] = useState(project.client_email ?? "");
  const [address, setAddress] = useState(project.installation_address);
  const [mailing, setMailing] = useState(site.mailing);
  const [uc, setUc] = useState(site.uc);
  const [role, setRole] = useState<PointRole>("entrada");
  const [mergePreview, setMergePreview] = useState<InvoiceMergePreviewResponse | null>(null);
  const [accepted, setAccepted] = useState(false);
  const [error, setError] = useState("");
  const [working, setWorking] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const latestProjectRef = useRef(project);
  useEffect(() => {
    latestProjectRef.current = project;
  }, [project]);
  const baselineRef = useRef({
    name: project.client_name,
    document: project.client_document,
    phone: project.client_phone ?? "",
    email: project.client_email ?? "",
    address: project.installation_address,
    mailing: site.mailing,
    uc: site.uc,
  });

  function syncBaselineFromProject(p: Project) {
    latestProjectRef.current = p;
    baselineRef.current = {
      name: p.client_name,
      document: p.client_document,
      phone: p.client_phone ?? "",
      email: p.client_email ?? "",
      address: p.installation_address,
      mailing: p.location.mailing,
      uc: p.location.uc,
    };
  }

  // Documento tem um estado só: este campo visível valida inline e o erro
  // some ao corrigir (derivado do valor atual, sem estado de aviso separado).
  const documentError = validateCpfCnpjInline(document);
  useEffect(() => {
    // Correção vinda de fora (fatura/outro formulário) reflete aqui se o
    // usuário não está editando o documento agora.
    if (document === baselineRef.current.document && project.client_document !== document) {
      baselineRef.current.document = project.client_document;
      setDocument(project.client_document);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project.client_document]);

  const changed = address.trim() !== project.installation_address || uc.trim() !== site.uc;
  const saved = changed ? null : site.points[role];
  const invoices = project.attachments.filter((a) => a.category === "invoice");

  function buildDraftPayload(
    overrides?: Partial<{
      name: string;
      document: string;
      phone: string;
      email: string;
      address: string;
      mailing: string | null;
      uc: string;
    }>,
    point?: VerifiedPoint | null,
  ): Record<string, unknown> {
    const base = baselineRef.current;
    const nextName = overrides?.name ?? name;
    const nextDoc = overrides?.document ?? document;
    const nextPhone = overrides?.phone ?? phone;
    const nextEmail = overrides?.email ?? email;
    const nextAddress = (overrides?.address ?? address).trim();
    const nextMailing = overrides && "mailing" in overrides ? overrides.mailing ?? null : mailing;
    const nextUc = (overrides?.uc ?? uc).trim();

    const diff: Record<string, unknown> = {};
    if (nextName !== base.name) diff.client_name = nextName;
    if (nextDoc !== base.document) diff.client_document = nextDoc;
    if (nextPhone !== base.phone) diff.client_phone = nextPhone;
    if (nextEmail !== base.email) diff.client_email = nextEmail;
    if (nextAddress !== base.address) diff.installation_address = nextAddress;

    const locDiff: Record<string, unknown> = {};
    if (nextMailing !== base.mailing) locDiff.mailing = nextMailing;
    if (nextUc !== base.uc) locDiff.uc = nextUc;
    if (point !== undefined) locDiff.points = { [role]: point };
    if (Object.keys(locDiff).length > 0) {
      diff.location = {
        version: latestProjectRef.current.location.version,
        ...locDiff,
      };
    }
    return diff;
  }

  const autosave = useSectionAutosave<Record<string, unknown>>({
    coordinator,
    sectionId: "cliente_uc",
    draftEtapa: "cliente_uc",
    saveFn: async (payload, opts) => {
      // location.version do payload é da hora da digitação; se a escrita
      // anterior da fila já gravou localização, usa a versão que ela devolveu.
      const freshPayload =
        payload.location && typeof payload.location === "object"
          ? {
              ...payload,
              location: {
                ...(payload.location as Record<string, unknown>),
                version: latestProjectRef.current.location.version,
              },
            }
          : payload;
      const updated = await updateProject(project.id, freshPayload as ProjectUpdateInput, {
        ...opts,
        draftMode: true,
      });
      syncBaselineFromProject(updated);
      onSaved(updated, { fromAutosave: true });
      return updated.versao;
    },
    onReloadSection: async () => {
      if (onReloadProject) await onReloadProject();
    },
    onApplyToDuplicate: async (dupId, snapshot) => {
      await updateProject(dupId, snapshot as ProjectUpdateInput, {
        versaoBase: 1,
        draftMode: true,
        draftEtapa: "cliente_uc",
      });
    },
  });

  if (project.anonimizado_lgpd) return <p>Dados removidos por anonimização.</p>;

  function scheduleFieldChange(
    overrides: Partial<{
      name: string;
      document: string;
      phone: string;
      email: string;
      address: string;
      mailing: string | null;
      uc: string;
    }>,
  ) {
    if (overrides.name !== undefined) setName(overrides.name);
    if (overrides.document !== undefined) setDocument(overrides.document);
    if (overrides.phone !== undefined) setPhone(overrides.phone);
    if (overrides.email !== undefined) setEmail(overrides.email);
    if (overrides.address !== undefined) setAddress(overrides.address);
    if ("mailing" in overrides) setMailing(overrides.mailing ?? null);
    if (overrides.uc !== undefined) setUc(overrides.uc);
    setError("");
    const diff = buildDraftPayload(overrides);
    if (Object.keys(diff).length > 0) {
      autosave.scheduleSave(diff);
    } else {
      autosave.cancelPending();
    }
  }

  async function read(file: File) {
    setWorking(true);
    setError("");
    setMergePreview(null);
    try {
      const result = await previewInvoiceMerge(project.id, accepted, file);
      setMergePreview(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível ler a fatura.");
    } finally {
      setWorking(false);
    }
  }

  async function handleApplyMerge(decisions: InvoiceMergeDecision[], confirmWrongBill: boolean) {
    if (!mergePreview) return;
    setWorking(true);
    setError("");
    try {
      // Na fila serial da aba: não disputa versaoBase com autosave em voo.
      const merged = await (coordinator
        ? coordinator.enqueueWrite(() =>
            applyInvoiceMerge(
              project.id,
              {
                extracted: mergePreview.extracted,
                field_provenance: mergePreview.field_provenance,
                attachment: mergePreview.attachment ?? null,
                decisions,
                confirmar_fatura_divergente: confirmWrongBill,
              },
              { versaoBase: coordinator.getVersao() },
            ),
          )
        : applyInvoiceMerge(
            project.id,
            {
              extracted: mergePreview.extracted,
              field_provenance: mergePreview.field_provenance,
              attachment: mergePreview.attachment ?? null,
              decisions,
              confirmar_fatura_divergente: confirmWrongBill,
            },
            {},
          ));
      if (merged.project_versao) {
        coordinator?.syncServerVersion(merged.project_versao, {
          section: "cliente_uc",
          broadcast: true,
          markSaved: true,
        });
      }
      const updated = await getProject(project.id);
      syncBaselineFromProject(updated);
      setName(updated.client_name);
      setDocument(updated.client_document);
      setPhone(updated.client_phone ?? "");
      setEmail(updated.client_email ?? "");
      setAddress(updated.installation_address);
      setMailing(updated.location.mailing);
      setUc(updated.location.uc);
      setMergePreview(null);
      setShowUpload(false);
      autosave.cancelPending();
      onSaved(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível aplicar as escolhas da fatura.");
    } finally {
      setWorking(false);
    }
  }

  async function save(point?: VerifiedPoint | null) {
    setError("");
    if (point !== undefined) {
      if (address.trim().length < 5 || (mailing !== null && mailing.trim().length < 5)) {
        setError("Preencha o endereço da instalação e o de correspondência ou vincule os dois.");
        return;
      }
    }
    const payload = buildDraftPayload(undefined, point);
    if (point === undefined && Object.keys(payload).length === 0) {
      return;
    }
    setWorking(true);
    try {
      if (coordinator && point === undefined) {
        const ok = await autosave.flush(payload, { draftMode: true });
        if (!ok && !coordinator.activeConflict) {
          setError("Não foi possível salvar agora. Verifique sua conexão.");
        }
        return;
      }
      // Confirmar/retirar ponto também entra na fila: antes furava o autosave
      // em voo com a mesma versaoBase e gerava conflito contra si mesmo.
      const updated = await (coordinator
        ? coordinator.enqueueWrite(() =>
            updateProject(
              project.id,
              (payload.location && typeof payload.location === "object"
                ? {
                    ...payload,
                    location: {
                      ...(payload.location as Record<string, unknown>),
                      version: latestProjectRef.current.location.version,
                    },
                  }
                : payload) as ProjectUpdateInput,
              {
                versaoBase: coordinator.getVersao(),
                draftMode: point === undefined,
              },
            ),
          )
        : updateProject(project.id, payload as ProjectUpdateInput, {
            draftMode: point === undefined,
          }));
      syncBaselineFromProject(updated);
      coordinator?.syncServerVersion(updated.versao, {
        section: "cliente_uc",
        broadcast: true,
        markSaved: true,
      });
      autosave.cancelPending();
      onSaved(updated);
    } catch (e) {
      if (isVersionConflictError(e) && coordinator) {
        coordinator.reportConflict({
          sectionId: "cliente_uc",
          conflict: e.conflict,
          localSnapshot: payload,
          onApplyResolved: async (merged, targetVersion) => {
            const updated = await updateProject(project.id, merged as ProjectUpdateInput, {
              versaoBase: targetVersion,
              draftMode: point === undefined,
            });
            syncBaselineFromProject(updated);
            coordinator.clearConflict();
            coordinator.syncServerVersion(updated.versao, {
              section: "cliente_uc",
              broadcast: true,
              markSaved: true,
            });
            onSaved(updated);
          },
          onReloadSection: async () => {
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
          },
          onApplyToDuplicate: async (dupId) => {
            await updateProject(dupId, payload as ProjectUpdateInput, {
              versaoBase: 1,
              draftMode: true,
            });
            coordinator.clearConflict();
          },
        });
        return;
      }
      setError(e instanceof Error ? e.message : "Falha ao salvar. Confira os dados.");
    } finally {
      setWorking(false);
    }
  }
  return (
    <div id="cliente-uc" className="space-y-4 text-sm text-[var(--ink)]">
      <div className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-sans text-lg font-bold">Cliente e unidade consumidora</h2>
            <p className="mt-1 text-xs text-[var(--ink-muted)]">
              {project.utility_company || "Distribuidora pendente"} ·{" "}
              {String(project.homologation_config?.consumer_class || "Classe pendente")} ·{" "}
              {invoices.length ? invoices.length + " fatura(s) vinculada(s)" : "Sem fatura"}
            </p>
          </div>
          <Button variant="outline" type="button" onClick={() => setShowUpload(!showUpload)}>
            <Upload aria-hidden="true" />
            Conferir fatura
          </Button>
        </div>
        {showUpload && (
          <div className="space-y-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4">
            <label className="flex items-start gap-2 text-xs">
              <input type="checkbox" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
              Tenho autorização para tratar os dados da fatura. Preencherei manualmente os dados de fotos e PDFs escaneados.
            </label>
            <Input
              aria-label="Ler nova fatura"
              type="file"
              accept="application/pdf,image/jpeg,image/png"
              disabled={!accepted || working}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void read(f);
                e.target.value = "";
              }}
            />
          </div>
        )}
        {mergePreview && (
          <InvoiceMergeDiffPanel
            preview={mergePreview}
            busy={working}
            onApply={handleApplyMerge}
            onDiscard={() => setMergePreview(null)}
          />
        )}
        <details
          open={documentError ? true : undefined}
          className="rounded-xl border border-[var(--border)] px-3 py-2.5"
        >
          <summary className="cursor-pointer text-sm font-semibold">
            Titular e contatos · {name}
            {documentError && (
              <span className="ml-2 text-xs font-bold text-[var(--danger-text)]">
                CPF / CNPJ com formato inválido
              </span>
            )}
          </summary>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <label>
              Titular
              <Input
                value={name}
                onChange={(e) => scheduleFieldChange({ name: e.target.value })}
                onBlur={() => void autosave.flush()}
              />
            </label>
            <label>
              CPF/CNPJ
              <Input
                id="field-client_document"
                value={document}
                placeholder="000.000.000-00"
                onChange={(e) => scheduleFieldChange({ document: e.target.value })}
                onBlur={() => void autosave.flush()}
                aria-invalid={Boolean(documentError)}
                aria-describedby={documentError ? "field-client_document-error" : undefined}
                className={documentError ? "border-[var(--danger)] focus-visible:ring-[var(--danger)]" : undefined}
              />
              {documentError && (
                <p
                  id="field-client_document-error"
                  role="alert"
                  className="mt-1 text-[11px] font-semibold text-[var(--danger-text)]"
                >
                  CPF / CNPJ: {documentError}
                </p>
              )}
            </label>
            <label>
              Telefone
              <Input
                value={phone}
                onChange={(e) => scheduleFieldChange({ phone: e.target.value })}
                onBlur={() => void autosave.flush()}
              />
            </label>
            <label>
              E-mail
              <Input
                value={email}
                onChange={(e) => scheduleFieldChange({ email: e.target.value })}
                onBlur={() => void autosave.flush()}
              />
            </label>
          </div>
        </details>
        <div className="grid gap-3 sm:grid-cols-[1fr_12rem]">
          <label className="min-w-0 space-y-1.5 text-xs font-semibold">
            <span>Endereço da instalação</span>
            <Input
              id="site-address"
              value={address}
              maxLength={500}
              onChange={(e) => scheduleFieldChange({ address: e.target.value })}
              onBlur={() => void autosave.flush()}
            />
          </label>
          <label className="space-y-1.5 text-xs font-semibold">
            <span>Número da UC</span>
            <Input
              id="field-uc_number"
              placeholder="Pendente"
              maxLength={40}
              value={uc}
              onChange={(e) => scheduleFieldChange({ uc: e.target.value })}
              onBlur={() => void autosave.flush()}
            />
          </label>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <MailingAddress
            value={mailing}
            onChange={(next) => scheduleFieldChange({ mailing: next })}
            address={address}
          />
          <Button variant="outline" type="button" disabled={working} onClick={() => save()}>
            <Save aria-hidden="true" />
            Salvar dados
          </Button>
        </div>
        {changed && (
          <p className="text-xs text-[var(--warning-text)]">
            Ao salvar uma alteração de endereço ou UC, confirme novamente os pontos afetados.
          </p>
        )}
      </div>
      <div className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 font-sans text-lg font-bold">
            <MapPinned size={19} className="text-[var(--amber-700)]" aria-hidden="true" />
            Mapa da instalação
          </h2>
          <select
            aria-label="Finalidade do ponto"
            className="max-w-full rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-2 text-xs font-semibold"
            value={role}
            onChange={(e) => setRole(e.target.value as PointRole)}
          >
            <option value="entrada">Padrão de entrada</option>
            <option value="centroide">Centroide da geração</option>
          </select>
        </div>
        {project.utility_company.includes("Energisa") && project.inverter_power_kw > 10 && (
          <p className="rounded-lg bg-[var(--warning-bg)] p-3 text-xs text-[var(--warning-text)]">
            NDU 013 §7.2.6 · informe também o centroide da área de geração na planta UTM.{" "}
            {site.points.centroide && !changed ? "Centroide registrado." : "Centroide pendente."}
          </p>
        )}
        <LocationPicker
          key={JSON.stringify([address, role, uc, site.version])}
          address={address}
          saved={saved}
          role={role}
          invoice={!!mergePreview && address === mergePreview.extracted.installation_address}
          pending={working}
          onConfirm={save}
        />
        {saved && (
          <button
            type="button"
            className="text-xs font-semibold text-[var(--danger-text)] hover:underline"
            disabled={working}
            onClick={() => save(null)}
          >
            Retirar confirmação deste ponto
          </button>
        )}
      </div>
      {working && <p role="status">Processando…</p>}
      {error && (
        <p role="alert" className="sticky bottom-3 rounded-lg bg-[var(--danger-bg)] p-3 text-sm text-[var(--danger-text)]">
          {error}
        </p>
      )}
    </div>
  );
}
