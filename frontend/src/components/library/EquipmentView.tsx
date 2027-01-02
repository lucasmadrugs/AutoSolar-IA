"use client";

import { useSyncExternalStore } from "react";
import { LayoutGrid, List } from "lucide-react";
import { Button } from "@/components/ui/button";

const key = "autosolar:equipment-view";
type View = "list" | "grid";
let fallback: View | undefined;

function read(): View {
  if (fallback) return fallback;
  try {
    return localStorage.getItem(key) === "grid" ? "grid" : "list";
  } catch {
    return "list";
  }
}

function subscribe(update: () => void) {
  window.addEventListener(key, update);
  window.addEventListener("storage", update);
  return () => {
    window.removeEventListener(key, update);
    window.removeEventListener("storage", update);
  };
}

function choose(view: View) {
  try {
    localStorage.setItem(key, view);
    fallback = undefined;
  } catch {
    fallback = view;
  }
  window.dispatchEvent(new Event(key));
}

export function useEquipmentView() {
  return useSyncExternalStore(subscribe, read, () => "list" as const);
}

export function EquipmentView({ view }: { view: View }) {
  return (
    <div role="group" aria-label="Visualização dos equipamentos"
      className="inline-flex gap-1 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-1">
      {([["list", "Lista", List], ["grid", "Grade", LayoutGrid]] as const).map(([mode, label, Icon]) => (
        <Button key={mode} type="button" size="sm" variant={view === mode ? "navy" : "ghost"}
          aria-pressed={view === mode} onClick={() => choose(mode)}>
          <Icon aria-hidden="true" />{label}
        </Button>
      ))}
    </div>
  );
}
