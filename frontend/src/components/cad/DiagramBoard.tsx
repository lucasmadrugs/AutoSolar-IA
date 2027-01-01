"use client";

import { DiagramViewport } from "./DiagramViewport";
import { PreviewWatermarkOverlay } from "@/components/project/PreviewWatermarkOverlay";
import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle, ArrowLeft, Check, ChevronRight, Eye, EyeOff, Layers, Loader2,
  LockKeyhole, PencilRuler, Plus, Redo2, RotateCcw, Save,
  Search, Trash2, Undo2, X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  useSectionAutosave,
  type ProjectAutosaveCoordinator,
} from "@/hooks/useProjectAutosave";
import { getDiagramEditor, getDiagramRevision, renderDiagramEdit } from "@/lib/api";
import { isVersionConflictError } from "@/lib/projectAutosave";
import type { DiagramEdits, DiagramZone, EditorManifest, UnifilarRequest, ZoneEdit } from "@/lib/types";

interface BoardProps {
  projectId: string;
  filename: string;
  options: UnifilarRequest;
  onClose: () => void;
  onSaved: (revision: number) => void;
  coordinator?: ProjectAutosaveCoordinator | null;
  onReloadProject?: () => Promise<void>;
}

const origins = {
  modelo_oficial_reproduzido: "Modelo oficial reproduzido",
  conforme_texto_norma: "Conforme texto da norma",
  universal_fallback: "Base universal",
};

function Inspector({ zone, edit, update, back }: {
  zone: DiagramZone;
  edit?: ZoneEdit;
  update: (edit?: ZoneEdit) => void;
  back: () => void;
}) {
  const [unlocked, setUnlocked] = useState(false);
  const locked = zone.locked_by_norm && !unlocked && !edit?.desbloqueado;
  function change(key: string, value: string) {
    update({
      ...edit, desbloqueado: zone.locked_by_norm,
      values: { ...edit?.values, [key]: value },
    });
  }

  return (
    <div className="space-y-4 p-4">
      <button type="button" onClick={back} className="app-focus flex min-h-11 cursor-pointer items-center gap-1 rounded px-2 text-xs font-semibold text-[var(--ink-muted)] hover:text-[var(--ink)]">
        <ArrowLeft size={14} aria-hidden="true" /> Todas as regiões
      </button>
      <div>
        <h3 className="text-sm font-extrabold">{zone.label}</h3>
        <p className="mt-1 text-xs leading-relaxed text-[var(--ink-muted)]">
          As alterações valem para este desenho. O dimensionamento e a lista de equipamentos permanecem iguais.
        </p>
      </div>
      {zone.locked_by_norm && (
        <div className="space-y-2 rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] p-3 text-xs leading-relaxed text-[var(--warning-text)]">
          <strong className="flex items-center gap-1"><LockKeyhole size={14} aria-hidden="true" /> Conteúdo normativo</strong>
          A alteração pode invalidar a documentação. Confirme o texto com o responsável técnico antes do protocolo.
          {locked && <Button type="button" size="sm" variant="outline" className="mt-2 w-full"
            onClick={() => setUnlocked(true)}>Estou ciente, desbloquear</Button>}
        </div>
      )}
      <fieldset disabled={locked} className="space-y-3">
        <legend className="sr-only">Campos da região {zone.label}</legend>
        {zone.fields_schema.map(field => {
          const value = edit?.values?.[field.key] ?? zone.values[field.key];
          const required = zone.required_fields.includes(field.key);
          return (
            <label key={field.key} className="block space-y-1 text-xs font-semibold text-[var(--ink-muted)]">
              <span className="break-words">{field.label}</span>
              {field.type === "select" ? (
                <Select required={required} value={value} onChange={e => change(field.key, e.target.value)}>
                  {field.options.map(option => <option key={option} value={option}>{option.replaceAll("_", " ")}</option>)}
                </Select>
              ) : zone.values[field.key].length > 48 ? (
                <textarea className="app-focus block min-h-20 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] p-2 text-xs leading-relaxed font-normal text-[var(--ink)]"
                  maxLength={field.max_length} value={value} required={required}
                  onChange={e => change(field.key, e.target.value.replace(/[\r\n]+/g, " "))} />
              ) : (
                <Input className="h-9 text-xs font-normal text-[var(--ink)]" maxLength={field.max_length}
                  value={value} required={required} onChange={e => change(field.key, e.target.value)} />
              )}
            </label>
          );
        })}
        {!zone.fields_schema.length && <p className="text-xs text-[var(--ink-muted)]">Símbolo definido pelo modelo.</p>}
      </fieldset>
      <div className="flex flex-wrap gap-2">
        {edit && <Button type="button" size="sm" variant="outline" onClick={() => update()}>
          <RotateCcw aria-hidden="true" /> Restaurar região
        </Button>}
        {zone.removable && <Button type="button" size="sm" variant="ghost" className="text-[var(--danger-text)]"
          onClick={() => { update(edit?.ativo ? undefined : { ativo: false }); back(); }}>
          <Trash2 aria-hidden="true" /> Remover
        </Button>}
      </div>
    </div>
  );
}

function RegionList({ model, select, insert, busy }: {
  model: EditorManifest;
  select: (id: string) => void;
  insert: (id: string) => void;
  busy: boolean;
}) {
  const [filter, setFilter] = useState("");
  const matches = (text: string) => text.toLocaleLowerCase().includes(filter.trim().toLocaleLowerCase());
  const zones = model.zones.filter(z => z.state === "ativo" && matches(z.label));
  const slots = model.insert_slots.filter(slot => matches(slot.label));
  return (
    <div className="p-4">
      <h3 className="flex items-center gap-2 text-sm font-bold"><Layers size={16} aria-hidden="true" /> Regiões da prancha</h3>
      <div className="relative mt-3">
        <Search className="pointer-events-none absolute top-3.5 left-3 size-4 text-[var(--ink-subtle)] sm:top-2.5" aria-hidden="true" />
        <Input aria-label="Buscar região" placeholder="Buscar região ou bloco" value={filter}
          className="min-h-11 pl-9 text-xs sm:h-9" onChange={e => setFilter(e.target.value)} />
      </div>
      {!!slots.length && (
        <div className="mt-4 flex flex-wrap gap-1.5">
          {slots.map(slot => <button key={slot.slot_id} data-region-slot={slot.slot_id} type="button" disabled={busy} onClick={() => insert(slot.zone_type)}
            className="app-focus min-h-11 min-w-11 cursor-pointer rounded-md border border-[var(--success-border)] bg-[var(--success-bg)] px-3 py-2 text-xs font-semibold text-[var(--success-text)] hover:border-[var(--success)] disabled:opacity-50">
            {slot.label}
          </button>)}
        </div>
      )}
      {[...new Set(zones.map(z => z.group))].map(group => (
        <div key={group} className="mt-5">
          <h4 className="mb-1 text-[10px] font-bold tracking-widest text-[var(--ink-muted)] uppercase">{group.replaceAll("_", " ")}</h4>
          {zones.filter(z => z.group === group).map(z => (
            <button key={z.zone_id} type="button" onClick={() => select(z.zone_id)}
              className="app-focus flex min-h-11 w-full cursor-pointer items-center gap-2 border-b border-[var(--border)] px-1 py-2.5 text-left text-xs font-semibold hover:text-[var(--amber-700)] sm:min-h-9">
              <span className="min-w-0 flex-1 break-words">{z.label}</span>
              {model.overrides_ativos[z.zone_id] && <Check role="img" aria-label="Personalizado" size={14} className="text-[var(--success)]" />}
              {z.locked_by_norm && <LockKeyhole role="img" size={13} aria-label="Conteúdo normativo" className="text-[var(--amber-700)]" />}
              <ChevronRight size={14} aria-hidden="true" className="text-[var(--ink-subtle)]" />
            </button>
          ))}
        </div>
      ))}
      {!slots.length && !zones.length && <p className="mt-4 text-xs" role="status">Nenhuma região encontrada.</p>}
    </div>
  );
}

export function DiagramBoard({
  projectId,
  filename,
  options,
  onClose,
  onSaved,
  coordinator = null,
  onReloadProject,
}: BoardProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const panelContainerRef = useRef<HTMLDivElement>(null);
  const prevSelectedRef = useRef("");
  const [initial, setInitial] = useState<EditorManifest>();
  const [history, setHistory] = useState<DiagramEdits[]>([]);
  const [index, setIndex] = useState(0);
  const [rendered, setRendered] = useState<{ edits: DiagramEdits; model: EditorManifest }>();
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [restoring, setRestoring] = useState(false);
  const [selected, setSelected] = useState("");
  const [showSlots, setShowSlots] = useState(true);
  const [confirmDiscard, setConfirmDiscard] = useState(false);
  const edits = history[index];
  const dirty = !!initial && initial.overrides_ativos !== edits;
  const model = dirty ? rendered?.model ?? initial : initial;
  const pending = dirty && rendered?.edits !== edits;
  const zone = model?.zones.find(z => z.zone_id === selected);
  const activePanelZoneId = zone?.zone_id ?? "";

  useEffect(() => {
    if (prevSelectedRef.current === activePanelZoneId) return;
    prevSelectedRef.current = activePanelZoneId;
    const container = panelContainerRef.current;
    if (!container) return;
    const raf = window.requestAnimationFrame(() => {
      const target = container.querySelector<HTMLElement>(activePanelZoneId ? "button" : "input, button");
      target?.focus();
    });
    return () => window.cancelAnimationFrame(raf);
  }, [activePanelZoneId]);

  const diagramAutosave = useSectionAutosave<Record<string, unknown>>({
    coordinator,
    sectionId: "diagramas",
    draftEtapa: "diagramas",
    saveFn: async (payload, opts) => {
      if (!initial) return undefined;
      const nextEdits = (payload.edits as DiagramEdits) ?? edits;
      const saved = await renderDiagramEdit(initial, options, nextEdits, true, undefined, {
        ...opts,
        versaoBase: opts.versaoBase ?? coordinator?.getVersao() ?? initial.project_versao,
      });
      setInitial(saved);
      setHistory([saved.overrides_ativos]);
      setIndex(0);
      setRendered(undefined);
      return saved.project_versao;
    },
    onReloadSection: async () => {
      if (onReloadProject) await onReloadProject();
      onClose();
    },
    onApplyToDuplicate: async () => {
      // Diagrama duplicado mantém versão 1; o usuário pode reabrir no projeto duplicado.
    },
  });

  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    const controller = new AbortController();
    getDiagramEditor(projectId, options, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      setInitial(result);
      setHistory([result.overrides_ativos]);
      if (result.project_versao) {
        coordinator?.syncServerVersion(result.project_versao, { section: "diagramas" });
      }
    }).catch(err => {
      if (!controller.signal.aborted) setError(err.message);
    });
    return () => {
      controller.abort();
      el.close();
    };
  }, [projectId, options, coordinator]);

  useEffect(() => {
    if (!initial || !pending) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const next = await renderDiagramEdit(initial, options, edits, false, controller.signal);
        if (!controller.signal.aborted) {
          setRendered({ edits, model: next });
          diagramAutosave.scheduleSave({ edits });
        }
      } catch (err) {
        if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Falha ao renderizar.");
      }
    }, 320);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [initial, options, edits, pending, diagramAutosave]);

  function close() {
    if (saving) return;
    if (dirty && !coordinator) {
      setConfirmDiscard(true);
      return;
    }
    if (dirty && coordinator) {
      void diagramAutosave.flush({ edits }).then((ok) => {
        if (ok) onClose();
      });
      return;
    }
    onClose();
  }

  function change(next: DiagramEdits) {
    setError("");
    const updated = [...history.slice(Math.max(0, index - 49), index + 1), next];
    setHistory(updated);
    setIndex(updated.length - 1);
  }

  function update(id: string, edit?: ZoneEdit) {
    const next = { ...edits };
    if (edit) next[id] = edit;
    else delete next[id];
    change(next);
  }

  function insert(id: string) {
    update(id, edits[id]?.ativo === false ? undefined : { ativo: true });
    setSelected(id);
  }

  function undoRedo(delta: number) {
    setError("");
    setIndex(index + delta);
  }

  async function restore(revision: number) {
    if (!initial || !revision) return;
    setRestoring(true);
    try {
      change(await getDiagramRevision(initial, revision));
      setSelected("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao carregar revisão.");
    } finally {
      setRestoring(false);
    }
  }

  async function save() {
    if (!initial || !dirty || pending || saving) return;
    setSaving(true);
    try {
      diagramAutosave.cancelPending();
      const saved = await renderDiagramEdit(initial, options, edits, true, undefined, {
        versaoBase: coordinator?.getVersao() ?? initial.project_versao,
        draftEtapa: "diagramas",
      });
      coordinator?.syncServerVersion(saved.project_versao, {
        section: "diagramas",
        broadcast: true,
        markSaved: true,
      });
      onSaved(saved.revisao);
    } catch (err) {
      setSaving(false);
      if (isVersionConflictError(err) && coordinator) {
        coordinator.reportConflict({
          sectionId: "diagramas",
          conflict: err.conflict,
          localSnapshot: {},
          onApplyResolved: async (_merged, targetVersion) => {
            const saved = await renderDiagramEdit(initial, options, edits, true, undefined, {
              versaoBase: targetVersion,
              draftEtapa: "diagramas",
            });
            coordinator.clearConflict();
            coordinator.syncServerVersion(saved.project_versao, {
              section: "diagramas",
              broadcast: true,
              markSaved: true,
            });
            onSaved(saved.revisao);
          },
          onReloadSection: async () => {
            coordinator.clearConflict();
            if (onReloadProject) await onReloadProject();
            onClose();
          },
          onApplyToDuplicate: async () => {
            coordinator.clearConflict();
          },
        });
        return;
      }
      setError(err instanceof Error ? err.message : "Falha ao salvar revisão.");
    }
  }

  return (
    <dialog ref={dialog} aria-labelledby="diagram-board-title" onCancel={e => { e.preventDefault(); close(); }}
      className="fixed inset-0 m-0 h-dvh max-h-none w-full max-w-none bg-[var(--surface)] p-0 text-[var(--ink)] backdrop:bg-[var(--chrome-dark)]/60 open:flex open:flex-col">
      <header className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1.5 bg-[var(--chrome-dark)] px-3 py-2 text-[var(--on-dark)] sm:px-4 sm:py-3">
        <div className="flex min-w-0 items-center gap-3">
          <PencilRuler className="shrink-0 text-[var(--amber-400)]" aria-hidden="true" />
          <div className="min-w-0">
            <h2 id="diagram-board-title" className="text-sm font-bold">Editar Diagrama</h2>
            <p className="truncate font-mono text-[11px] text-[var(--on-dark)]/75">{filename}</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 sm:gap-3">
          {initial && (initial.revisao > 1 ? (
            <select aria-label="Restaurar revisão" value="" disabled={saving || restoring || pending}
              onChange={e => restore(Number(e.target.value))}
              className="app-focus-dark min-h-11 max-w-28 rounded-md bg-[var(--chrome-dark-elevated)] px-2 py-1.5 text-xs text-[var(--on-dark)] sm:min-h-9 sm:max-w-36">
              <option value="" disabled>R{initial.revisao}{dirty ? " · Rascunho" : " · Histórico"}</option>
              {Array.from({ length: initial.revisao-1 }, (_, i) => initial.revisao-i-1).map(revision => (
                <option key={revision} value={revision}>Restaurar R{revision}</option>
              ))}
            </select>
          ) : <span className="text-xs text-[var(--on-dark)]/75">R{initial.revisao}{dirty && " · Rascunho"}</span>)}
          <Button type="button" size="sm" className="min-h-11 px-2.5 sm:min-h-9 sm:px-3" disabled={!dirty || pending || saving || restoring} onClick={save}>
            {saving ? <Loader2 className="animate-spin" aria-hidden="true" /> : <Save aria-hidden="true" />} Salvar revisão
          </Button>
          <Button type="button" size="icon" variant="ghost" className="app-focus-dark text-[var(--on-dark)] hover:bg-[var(--on-dark)]/10"
            aria-label="Fechar editor" disabled={saving} onClick={close}><X aria-hidden="true" /></Button>
        </div>
      </header>
      {error && <div role="alert" className="bg-[var(--danger-bg)] px-4 py-2 text-xs text-[var(--danger-text)]">{error}</div>}
      {!model ? !error && <div role="status" aria-live="polite" className="m-auto flex items-center gap-2 text-sm"><Loader2 className="animate-spin" aria-hidden="true" /> Carregando prancha…</div> : (
        <div inert={restoring || saving} className="grid min-h-0 flex-1 grid-rows-[minmax(0,1fr)_minmax(0,32%)] lg:grid-cols-[minmax(0,1fr)_320px] lg:grid-rows-1">
          <section className="flex min-h-0 min-w-0 flex-col">
            <div className="flex flex-wrap items-center gap-1 border-b p-1.5 sm:px-3">
              <Button type="button" variant="ghost" size="icon" aria-label="Desfazer" title="Desfazer" disabled={saving || !index}
                onClick={() => undoRedo(-1)}><Undo2 aria-hidden="true" /></Button>
              <Button type="button" variant="ghost" size="icon" aria-label="Refazer" title="Refazer" disabled={saving || index === history.length-1}
                onClick={() => undoRedo(1)}><Redo2 aria-hidden="true" /></Button>
              <Button type="button" variant="ghost" size="sm" className="min-h-11 min-w-11 sm:min-h-9 sm:min-w-0" aria-label="Restaurar modelo" title="Restaurar modelo" disabled={saving || !Object.keys(edits).length}
                onClick={() => { setSelected(""); change({}); }}>
                <RotateCcw aria-hidden="true" /><span className="hidden sm:inline">Restaurar modelo</span>
              </Button>
              <Button type="button" variant="ghost" size="sm" aria-label="Pontos de inserção" aria-pressed={showSlots} title="Pontos de inserção"
                className={`min-h-11 min-w-11 sm:min-h-9 sm:min-w-0 ${showSlots ? "bg-[var(--success-bg)] text-[var(--success-text)]" : ""}`} onClick={() => setShowSlots(!showSlots)}>
                {showSlots ? <Eye aria-hidden="true" /> : <EyeOff aria-hidden="true" />} <span className="hidden sm:inline">Inserções</span>
              </Button>
              {model.preview_watermark_applied && <PreviewWatermarkOverlay className="ml-auto" />}
            </div>
            <div className="min-h-0 flex-1">
              <DiagramViewport key={model.variante} svg={model.preview.data} alt="Prévia vetorial do diagrama"
                zones={model.zones} ratio={model.canvas.aspect_ratio} selected={selected} onSelect={setSelected}>
                {showSlots && model.insert_slots.map(slot => (
                  <button type="button" key={slot.slot_id} data-insert-slot={slot.slot_id} title={slot.label} aria-label={slot.label}
                    disabled={pending || saving} onClick={() => insert(slot.zone_type)}
                    className="app-focus group absolute flex size-11 min-h-11 min-w-11 -translate-x-1/2 -translate-y-1/2 cursor-pointer items-center justify-center rounded-full bg-transparent p-0 hover:z-50! focus-visible:z-50! disabled:opacity-50"
                    style={{ left: `${slot.anchor.x * 100}%`, top: `${slot.anchor.y * 100}%`, zIndex: model.zones.length + 1 }}>
                    <span data-slot-dot="" aria-hidden="true"
                      className="flex size-7 items-center justify-center rounded-full border-[1.5px] border-[#0a7a5c]! bg-[#e7f4ee] text-[#07634a] shadow-sm group-hover:bg-[#07634a] group-hover:text-[#ffffff] group-focus-visible:bg-[#07634a] group-focus-visible:text-[#ffffff]">
                      <Plus size={14} aria-hidden="true" />
                    </span>
                    <span aria-hidden="true"
                      className={`pointer-events-none absolute hidden max-w-[14rem] truncate rounded bg-[#11182b] px-2 py-1 text-xs text-[#fffdf9] shadow-sm group-hover:block group-focus-visible:block ${slot.anchor.y < 0.15 ? "top-full mt-1" : "bottom-full mb-1"}`}>
                      {slot.label}
                    </span>
                  </button>
                ))}
              </DiagramViewport>
            </div>
            <footer className="flex flex-wrap items-center justify-between gap-2 border-t px-4 py-2 text-[11px] text-[var(--ink-muted)]" aria-live="polite">
              <span>{model.canvas.formato} · {model.canvas.width_mm} × {model.canvas.height_mm} mm · {model.canvas.entity_count} entidades</span>
              {pending && !error ? <span className="flex items-center gap-1"><Loader2 size={13} className="animate-spin" aria-hidden="true" /> Atualizando…</span>
                : <span>{origins[model.origem_layout]}</span>}
            </footer>
          </section>
          <aside className="flex min-h-0 flex-col border-l bg-[var(--surface)]">
            <div ref={panelContainerRef} key={zone?.zone_id} className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
              {zone ? <Inspector zone={zone} edit={edits[selected]} update={edit => update(selected, edit)} back={() => setSelected("")} />
                : <RegionList model={model} select={setSelected} insert={insert} busy={pending || saving} />}
            </div>
            {!!model.alertas_normativos.length && (
              <details className="max-h-[38%] overflow-y-auto border-t border-[var(--warning-border)] bg-[var(--warning-bg)] text-xs text-[var(--warning-text)]">
                <summary className="app-focus min-h-11 cursor-pointer px-4 py-3 font-bold">
                  <AlertTriangle size={14} className="mr-1 inline" aria-hidden="true" /> Avisos técnicos ({model.alertas_normativos.length})
                </summary>
                <ul className="list-disc space-y-2 px-7 pb-3">
                  {model.alertas_normativos.map((alert, i) => <li key={i}>{alert}</li>)}
                </ul>
              </details>
            )}
          </aside>
        </div>
      )}
      <ConfirmDialog
        open={confirmDiscard}
        onOpenChange={setConfirmDiscard}
        title="Descartar alterações não salvas?"
        description="As modificações feitas nesta revisão do diagrama serão perdidas ao fechar o editor."
        confirmLabel="Descartar e fechar"
        cancelLabel="Continuar editando"
        destructive
        onConfirm={() => {
          setConfirmDiscard(false);
          onClose();
        }}
      />
    </dialog>
  );
}
