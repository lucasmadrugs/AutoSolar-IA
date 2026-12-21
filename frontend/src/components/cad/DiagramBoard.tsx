"use client";

import Image from "next/image";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle, ArrowLeft, Check, ChevronRight, Eye, EyeOff, Layers, Loader2,
  LockKeyhole, Maximize2, Minus, PencilRuler, Plus, Redo2, RotateCcw, Save,
  Search, Trash2, Undo2, X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { getDiagramEditor, getDiagramRevision, renderDiagramEdit } from "@/lib/api";
import type { DiagramEdits, DiagramZone, EditorManifest, UnifilarRequest, ZoneEdit } from "@/lib/types";
import { cn } from "@/lib/utils";

interface BoardProps {
  projectId: string;
  filename: string;
  options: UnifilarRequest;
  onClose: () => void;
  onSaved: (revision: number) => void;
}

const origins = {
  modelo_oficial_reproduzido: "Modelo oficial reproduzido",
  conforme_texto_norma: "Conforme texto da norma",
  universal_fallback: "Base universal",
};

function Sheet({ model, selected, select, insert, zoom, showSlots, busy }: {
  model: EditorManifest;
  selected: string;
  select: (id: string) => void;
  insert: (id: string) => void;
  zoom: number;
  showSlots: boolean;
  busy: boolean;
}) {
  // Isola as classes de estilo geradas pelo ezdxf das demais prévias da página.
  const svg = useMemo(() => "data:image/svg+xml;charset=utf-8," + encodeURIComponent(model.preview.data), [model.preview.data]);
  const drag = useRef<{ x: number; y: number; active: boolean } | null>(null);

  return (
    <div
      className="min-h-0 min-w-0 overflow-auto overscroll-contain bg-slate-200 [container-type:size]"
      style={{ backgroundImage: "radial-gradient(#b9c5d6 0.7px, transparent 0.7px)", backgroundSize: "16px 16px" }}
      onPointerDown={(event) => {
        if (event.pointerType === "mouse" && event.button === 0) {
          drag.current = { x: event.clientX, y: event.clientY, active: false };
        }
      }}
      onPointerMove={(event) => {
        const last = drag.current;
        if (!last || event.buttons !== 1 || zoom <= 100) return;
        const dx = last.x - event.clientX;
        const dy = last.y - event.clientY;
        if (!last.active && Math.hypot(dx, dy) < 4) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        event.currentTarget.scrollBy(dx, dy);
        drag.current = { x: event.clientX, y: event.clientY, active: true };
      }}
      onPointerUp={() => { drag.current = null; }}
      onPointerCancel={() => { drag.current = null; }}
    >
      <div className="flex min-h-full w-max min-w-full select-none p-3 sm:p-5">
        <div
          className={cn("relative m-auto isolate shrink-0 bg-white shadow-lg", zoom > 100 && "cursor-grab active:cursor-grabbing")}
          style={{
            width: `calc(min(100cqw - 40px, (100cqh - 40px) * ${model.canvas.aspect_ratio}) * ${zoom / 100})`,
            aspectRatio: model.canvas.aspect_ratio,
          }}
        >
          <Image fill unoptimized loading="eager" src={svg} alt="Prévia vetorial do diagrama"
            className="pointer-events-none" />
          {model.zones.filter(z => z.state === "ativo").map(z => (
            <button key={z.zone_id} type="button" title={z.label} aria-label={z.label}
              data-zone={z.zone_id} aria-pressed={z.zone_id === selected}
              onClick={() => select(z.zone_id)}
              className={cn("absolute cursor-pointer rounded-[2px] hover:bg-sky-400/15 hover:ring-1 hover:ring-sky-500 focus-visible:ring-2 focus-visible:ring-sky-600",
                z.zone_id === selected && "bg-amber-300/20 ring-2 ring-amber-500")}
              style={{
                left: `${z.bbox.x * 100}%`, top: `${z.bbox.y * 100}%`,
                width: `${z.bbox.w * 100}%`, height: `${z.bbox.h * 100}%`, zIndex: z.z_index,
              }} />
          ))}
          {showSlots && model.insert_slots.map(slot => (
            <button type="button" key={slot.slot_id} title={slot.label} aria-label={slot.label}
              disabled={busy} onClick={() => insert(slot.zone_type)}
              className="group absolute flex size-5 -translate-x-1/2 -translate-y-1/2 cursor-pointer items-center justify-center rounded-full border border-teal-600 bg-teal-50 text-teal-800 shadow-sm hover:bg-teal-700 hover:text-white focus-visible:ring-2 disabled:opacity-50"
              style={{ left: `${slot.anchor.x * 100}%`, top: `${slot.anchor.y * 100}%`, zIndex: model.zones.length + 1 }}>
              <Plus size={14} />
              <span className="pointer-events-none absolute bottom-full mb-1 hidden w-max rounded bg-slate-900 px-2 py-1 text-xs text-white group-hover:block group-focus-visible:block">
                {slot.label}
              </span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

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
      <button type="button" onClick={back} className="flex cursor-pointer items-center gap-1 text-xs font-semibold text-slate-600 hover:text-slate-900">
        <ArrowLeft size={14} /> Todas as regiões
      </button>
      <div>
        <h3 className="text-sm font-extrabold">{zone.label}</h3>
        <p className="mt-1 text-xs leading-relaxed text-slate-500">
          As alterações valem para este desenho. O dimensionamento e a lista de equipamentos permanecem iguais.
        </p>
      </div>
      {zone.locked_by_norm && (
        <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs leading-relaxed text-amber-950">
          <strong className="flex items-center gap-1"><LockKeyhole size={14} /> Conteúdo normativo</strong>
          A alteração pode invalidar a documentação. Confirme o texto com o responsável técnico antes do protocolo.
          {locked && <Button type="button" size="sm" variant="outline" className="mt-2 w-full"
            onClick={() => setUnlocked(true)}>Estou ciente, desbloquear</Button>}
        </div>
      )}
      <fieldset disabled={locked} className="space-y-3">
        {zone.fields_schema.map(field => {
          const value = edit?.values?.[field.key] ?? zone.values[field.key];
          const required = zone.required_fields.includes(field.key);
          return (
            <label key={field.key} className="block space-y-1 text-xs font-semibold text-slate-600">
              <span className="break-words">{field.label}</span>
              {field.type === "select" ? (
                <Select required={required} value={value} onChange={e => change(field.key, e.target.value)}>
                  {field.options.map(option => <option key={option} value={option}>{option.replaceAll("_", " ")}</option>)}
                </Select>
              ) : zone.values[field.key].length > 48 ? (
                <textarea className="block min-h-20 w-full rounded-lg border p-2 text-xs leading-relaxed font-normal text-slate-900"
                  maxLength={field.max_length} value={value} required={required}
                  onChange={e => change(field.key, e.target.value.replace(/[\r\n]+/g, " "))} />
              ) : (
                <Input className="h-9 text-xs font-normal text-slate-900" maxLength={field.max_length}
                  value={value} required={required} onChange={e => change(field.key, e.target.value)} />
              )}
            </label>
          );
        })}
        {!zone.fields_schema.length && <p className="text-xs text-slate-600">Símbolo definido pelo modelo.</p>}
      </fieldset>
      <div className="flex flex-wrap gap-2">
        {edit && <Button type="button" size="sm" variant="outline" onClick={() => update()}>
          <RotateCcw /> Restaurar região
        </Button>}
        {zone.removable && <Button type="button" size="sm" variant="ghost" className="text-red-700"
          onClick={() => { update(edit?.ativo ? undefined : { ativo: false }); back(); }}>
          <Trash2 /> Remover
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
      <h3 className="flex items-center gap-2 text-sm font-bold"><Layers size={16} /> Regiões da prancha</h3>
      <div className="relative mt-3">
        <Search className="absolute top-2.5 left-3 size-4 text-slate-400" />
        <Input aria-label="Buscar região" placeholder="Buscar região ou bloco" value={filter}
          className="h-9 pl-9 text-xs" onChange={e => setFilter(e.target.value)} />
      </div>
      {!!slots.length && (
        <div className="mt-4 flex flex-wrap gap-1.5">
          {slots.map(slot => <button key={slot.slot_id} type="button" disabled={busy} onClick={() => insert(slot.zone_type)}
            className="cursor-pointer rounded-md border border-teal-200 bg-teal-50 px-2 py-1.5 text-xs font-semibold text-teal-800 hover:border-teal-500 disabled:opacity-50">
            {slot.label}
          </button>)}
        </div>
      )}
      {[...new Set(zones.map(z => z.group))].map(group => (
        <div key={group} className="mt-5">
          <h4 className="mb-1 text-[10px] font-bold tracking-widest text-slate-500 uppercase">{group.replaceAll("_", " ")}</h4>
          {zones.filter(z => z.group === group).map(z => (
            <button key={z.zone_id} type="button" onClick={() => select(z.zone_id)}
              className="flex w-full cursor-pointer items-center gap-2 border-b border-slate-100 py-2.5 text-left text-xs font-semibold hover:text-sky-700">
              <span className="min-w-0 flex-1 break-words">{z.label}</span>
              {model.overrides_ativos[z.zone_id] && <Check aria-label="Personalizado" size={14} className="text-teal-600" />}
              {z.locked_by_norm && <LockKeyhole size={13} className="text-amber-600" />}
              <ChevronRight size={14} className="text-slate-400" />
            </button>
          ))}
        </div>
      ))}
      {!slots.length && !zones.length && <p className="mt-4 text-xs">Nenhuma região encontrada.</p>}
    </div>
  );
}

export function DiagramBoard({ projectId, filename, options, onClose, onSaved }: BoardProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [initial, setInitial] = useState<EditorManifest>();
  const [history, setHistory] = useState<DiagramEdits[]>([]);
  const [index, setIndex] = useState(0);
  const [rendered, setRendered] = useState<{ edits: DiagramEdits; model: EditorManifest }>();
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [restoring, setRestoring] = useState(false);
  const [selected, setSelected] = useState("");
  const [zoom, setZoom] = useState(100);
  const [showSlots, setShowSlots] = useState(true);
  const edits = history[index];
  const dirty = !!initial && initial.overrides_ativos !== edits;
  const model = dirty ? rendered?.model ?? initial : initial;
  const pending = dirty && rendered?.edits !== edits;
  const zone = model?.zones.find(z => z.zone_id === selected);

  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    const controller = new AbortController();
    getDiagramEditor(projectId, options, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      setInitial(result);
      setHistory([result.overrides_ativos]);
    }).catch(err => {
      if (!controller.signal.aborted) setError(err.message);
    });
    return () => {
      controller.abort();
      el.close();
    };
  }, [projectId, options]);

  useEffect(() => {
    if (!initial || !pending) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const next = await renderDiagramEdit(initial, options, edits, false, controller.signal);
        if (!controller.signal.aborted) setRendered({ edits, model: next });
      } catch (err) {
        if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Falha ao renderizar.");
      }
    }, 320);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [initial, options, edits, pending]);

  function close() {
    if (!saving && (!dirty || window.confirm("Descartar as alterações que ainda não foram salvas?"))) onClose();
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
      const saved = await renderDiagramEdit(initial, options, edits, true);
      onSaved(saved.revisao);
    } catch (err) {
      setSaving(false);
      setError(err instanceof Error ? err.message : "Falha ao salvar revisão.");
    }
  }

  return (
    <dialog ref={dialog} aria-label="Editar Diagrama" onCancel={e => { e.preventDefault(); close(); }}
      className="fixed inset-0 m-0 h-dvh max-h-none w-screen max-w-none bg-white p-0 text-slate-900 backdrop:bg-slate-950/60 open:flex open:flex-col">
      <header className="flex flex-wrap items-center justify-between gap-2 bg-[#11182B] px-4 py-3 text-white">
        <div className="flex min-w-0 items-center gap-3">
          <PencilRuler className="shrink-0 text-amber-400" />
          <div className="min-w-0">
            <h2 className="text-sm font-bold">Editar Diagrama</h2>
            <p className="truncate font-mono text-[11px] text-slate-300">{filename}</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {initial && (initial.revisao > 1 ? (
            <select aria-label="Restaurar revisão" value="" disabled={saving || restoring || pending}
              onChange={e => restore(Number(e.target.value))}
              className="max-w-36 rounded-md bg-slate-800 px-2 py-1.5 text-xs text-white">
              <option value="" disabled>R{initial.revisao}{dirty ? " · Rascunho" : " · Histórico"}</option>
              {Array.from({ length: initial.revisao-1 }, (_, i) => initial.revisao-i-1).map(revision => (
                <option key={revision} value={revision}>Restaurar R{revision}</option>
              ))}
            </select>
          ) : <span className="text-xs text-slate-300">R{initial.revisao}{dirty && " · Rascunho"}</span>)}
          <Button type="button" size="sm" disabled={!dirty || pending || saving || restoring} onClick={save}>
            {saving ? <Loader2 className="animate-spin" /> : <Save />} Salvar revisão
          </Button>
          <Button type="button" size="icon" variant="ghost" className="text-white hover:bg-white/10"
            aria-label="Fechar editor" disabled={saving} onClick={close}><X /></Button>
        </div>
      </header>
      {error && <div role="alert" className="bg-red-50 px-4 py-2 text-xs text-red-800">{error}</div>}
      {!model ? !error && <div className="m-auto flex items-center gap-2 text-sm"><Loader2 className="animate-spin" /> Carregando prancha…</div> : (
        <div inert={restoring || saving} className="grid min-h-0 flex-1 grid-rows-[minmax(0,1fr)_minmax(0,38%)] lg:grid-cols-[minmax(0,1fr)_320px] lg:grid-rows-1">
          <section className="flex min-h-0 min-w-0 flex-col">
            <div className="flex flex-wrap items-center gap-1 border-b p-1.5 sm:px-3">
              <Button type="button" variant="ghost" size="icon" title="Desfazer" disabled={saving || !index}
                onClick={() => undoRedo(-1)}><Undo2 /></Button>
              <Button type="button" variant="ghost" size="icon" title="Refazer" disabled={saving || index === history.length-1}
                onClick={() => undoRedo(1)}><Redo2 /></Button>
              <Button type="button" variant="ghost" size="sm" title="Restaurar modelo" disabled={saving || !Object.keys(edits).length}
                onClick={() => { setSelected(""); change({}); }}>
                <RotateCcw /><span className="hidden sm:inline">Restaurar modelo</span>
              </Button>
              <Button type="button" variant="ghost" size="sm" aria-pressed={showSlots} title="Pontos de inserção"
                className={showSlots ? "bg-teal-50 text-teal-800" : ""} onClick={() => setShowSlots(!showSlots)}>
                {showSlots ? <Eye /> : <EyeOff />} <span className="hidden sm:inline">Inserções</span>
              </Button>
              <div className="ml-auto flex items-center">
                <Button type="button" variant="ghost" size="icon" title="Diminuir zoom" disabled={zoom <= 50}
                  onClick={() => setZoom(zoom-25)}><Minus /></Button>
                <span className="w-12 text-center font-mono text-xs">{zoom}%</span>
                <Button type="button" variant="ghost" size="icon" title="Aumentar zoom" disabled={zoom >= 400}
                  onClick={() => setZoom(zoom+25)}><Plus /></Button>
                <Button type="button" variant="ghost" size="icon" title="Ajustar à tela"
                  onClick={() => setZoom(100)}><Maximize2 /></Button>
              </div>
            </div>
            <div className="grid min-h-0 flex-1">
              <Sheet model={model} selected={selected} select={setSelected} insert={insert}
                zoom={zoom} showSlots={showSlots} busy={pending || saving} />
            </div>
            <footer className="flex items-center justify-between gap-2 border-t px-4 py-2 text-[11px] text-slate-600" aria-live="polite">
              <span>{model.canvas.formato} · {model.canvas.width_mm} × {model.canvas.height_mm} mm · {model.canvas.entity_count} entidades</span>
              {pending && !error ? <span className="flex items-center gap-1"><Loader2 size={13} className="animate-spin" /> Atualizando…</span>
                : <span>{origins[model.origem_layout]}</span>}
            </footer>
          </section>
          <aside className="flex min-h-0 flex-col border-l bg-white">
            <div key={zone?.zone_id} className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
              {zone ? <Inspector zone={zone} edit={edits[selected]} update={edit => update(selected, edit)} back={() => setSelected("")} />
                : <RegionList model={model} select={setSelected} insert={insert} busy={pending || saving} />}
            </div>
            {!!model.alertas_normativos.length && (
              <details className="max-h-[38%] overflow-y-auto border-t border-amber-200 bg-amber-50 text-xs text-amber-950">
                <summary className="cursor-pointer px-4 py-3 font-bold">
                  <AlertTriangle size={14} className="mr-1 inline" /> Avisos técnicos ({model.alertas_normativos.length})
                </summary>
                <ul className="list-disc space-y-2 px-7 pb-3">
                  {model.alertas_normativos.map((alert, i) => <li key={i}>{alert}</li>)}
                </ul>
              </details>
            )}
          </aside>
        </div>
      )}
    </dialog>
  );
}
