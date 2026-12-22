"use client";

import * as React from "react";
import { AlertTriangle, CheckCircle2, Info, ShieldAlert, X } from "lucide-react";

import { cn } from "@/lib/utils";

export type ToastTone = "neutral" | "success" | "warning" | "danger";

export interface ToastInput {
  title: string;
  description?: string;
  tone?: ToastTone;
  durationMs?: number;
}

interface ToastItem extends ToastInput {
  id: string;
  open: boolean;
}

interface ToastContextValue {
  toast: (input: ToastInput) => void;
  dismiss: (id: string) => void;
}

const ToastContext = React.createContext<ToastContextValue>({
  toast: () => {},
  dismiss: () => {},
});

export function useToast() {
  return React.useContext(ToastContext);
}

const TONE_META: Record<
  ToastTone,
  {
    Icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
    iconClass: string;
    borderClass: string;
  }
> = {
  neutral: {
    Icon: Info,
    iconClass: "text-[var(--navy-800)]",
    borderClass: "border-[var(--line)]",
  },
  success: {
    Icon: CheckCircle2,
    iconClass: "text-[var(--success-text)]",
    borderClass: "border-[var(--success-border)]",
  },
  warning: {
    Icon: AlertTriangle,
    iconClass: "text-[var(--warning-text)]",
    borderClass: "border-[var(--warning-border)]",
  },
  danger: {
    Icon: ShieldAlert,
    iconClass: "text-[var(--danger-text)]",
    borderClass: "border-[var(--danger-border)]",
  },
};

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = React.useState<ToastItem[]>([]);
  const timersRef = React.useRef<Map<string, number>>(new Map());

  const dismiss = React.useCallback((id: string) => {
    setItems((prev) => prev.map((item) => (item.id === id ? { ...item, open: false } : item)));
    const existing = timersRef.current.get(id);
    if (existing) window.clearTimeout(existing);
    const removeTimer = window.setTimeout(() => {
      setItems((prev) => prev.filter((item) => item.id !== id));
      timersRef.current.delete(id);
    }, 260);
    timersRef.current.set(id, removeTimer);
  }, []);

  const toast = React.useCallback(
    ({ title, description, tone = "neutral", durationMs = 4500 }: ToastInput) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setItems((prev) => [...prev.slice(-3), { id, title, description, tone, open: false }]);
      window.requestAnimationFrame(() => {
        setItems((prev) => prev.map((item) => (item.id === id ? { ...item, open: true } : item)));
      });
      if (durationMs > 0) {
        const timer = window.setTimeout(() => dismiss(id), durationMs);
        timersRef.current.set(id, timer);
      }
    },
    [dismiss],
  );

  React.useEffect(() => {
    const timers = timersRef.current;
    return () => {
      timers.forEach((timer) => window.clearTimeout(timer));
      timers.clear();
    };
  }, []);

  return (
    <ToastContext.Provider value={{ toast, dismiss }}>
      {children}
      <div
        aria-live="polite"
        aria-relevant="additions text"
        className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-[min(400px,calc(100vw-2rem))] flex-col gap-2.5"
      >
        {items.map((item) => {
          const tone = item.tone ?? "neutral";
          const { Icon, iconClass, borderClass } = TONE_META[tone];
          return (
            <div
              key={item.id}
              role={tone === "danger" ? "alert" : "status"}
              className={cn(
                "t-toast surface-glass pointer-events-auto flex items-start gap-3 rounded-[var(--radius-chrome-sm)] border p-3.5 pl-4",
                borderClass,
                item.open && "is-open",
              )}
            >
              <Icon className={cn("mt-0.5 h-5 w-5 shrink-0", iconClass)} aria-hidden={true} />
              <div className="min-w-0 flex-1 space-y-0.5">
                <p className="text-sm font-semibold leading-snug text-[var(--ink)]">{item.title}</p>
                {item.description && (
                  <p className="text-xs leading-relaxed text-[var(--ink-muted)]">
                    {item.description}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => dismiss(item.id)}
                aria-label="Fechar aviso"
                className="app-focus -mr-1.5 -mt-1.5 grid h-11 w-11 shrink-0 cursor-pointer place-items-center rounded-[var(--radius-pill)] text-[var(--ink-muted)] transition-colors hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}
