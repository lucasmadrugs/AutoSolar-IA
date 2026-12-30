"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  TAB_SYNC_CHANNEL,
  TAB_SYNC_STORAGE_KEY,
  computeBackoffMs,
  createMutationId,
  createSerialWriteQueue,
  isRetryableNetworkError,
  isVersionConflictError,
  sanitizeCrossTabSyncPayload,
  type AutosavePhase,
  type CrossTabSyncMessage,
  type VersionConflictDetail,
} from "@/lib/projectAutosave";
import type { ProjectWriteOptions } from "@/lib/api";

export interface ConflictResolutionHandlers {
  sectionId: string;
  conflict: VersionConflictDetail;
  localSnapshot: Record<string, unknown>;
  /** Reaplica payload mesclado/resolvido por cima de conflict.versao_atual */
  onApplyResolved: (mergedPayload: Record<string, unknown>, targetVersion: number) => Promise<void>;
  /** Recarrega versão do servidor descartando rascunho local */
  onReloadSection: () => Promise<void>;
  /** Aplica rascunho local no projeto duplicado recém-criado (versao=1) */
  onApplyToDuplicate: (duplicateProjectId: string) => Promise<void>;
}

export interface OtherTabNotice {
  versao: number;
  section: string;
  updatedAt: string;
}

export interface PendingSectionHandle {
  flush: () => Promise<boolean>;
  hasPending: () => boolean;
}

export interface ProjectAutosaveCoordinator {
  projectId: string;
  versao: number;
  getVersao: () => number;
  phase: AutosavePhase;
  lastSavedAt: Date | null;
  errorMessage: string | null;
  retryAttempt: number;
  activeConflict: ConflictResolutionHandlers | null;
  otherTabNotice: OtherTabNotice | null;
  hasPendingChanges: boolean;
  syncServerVersion: (nextVersao?: number | null, options?: { section?: string; broadcast?: boolean; markSaved?: boolean; updatedAt?: string }) => void;
  setPhaseState: (phase: AutosavePhase, errorMessage?: string | null) => void;
  reportConflict: (handler: ConflictResolutionHandlers) => void;
  clearConflict: () => void;
  clearOtherTabNotice: () => void;
  registerSection: (id: string, handle: PendingSectionHandle) => () => void;
  flushAll: () => Promise<boolean>;
  /**
   * Serializa TODAS as escritas desta aba (autosaves de seções diferentes e
   * saves diretos). A tarefa deve ler getVersao() ao rodar, não ao enfileirar:
   * é isso que impede o 409 contra si mesmo entre dois formulários da etapa.
   */
  enqueueWrite: <T>(task: () => Promise<T>) => Promise<T>;
  retryNow: () => void;
  isBlockedByConflictOrTab: () => boolean;
}

export function useProjectAutosaveCoordinator(params: {
  projectId: string;
  initialVersion: number;
  initialUpdatedAt?: string | null;
}): ProjectAutosaveCoordinator {
  const { projectId, initialVersion, initialUpdatedAt } = params;
  const [tabId] = useState<string>(() => `tab-${createMutationId()}`);

  const [versao, setVersao] = useState<number>(initialVersion || 1);
  const versaoRef = useRef<number>(initialVersion || 1);
  const [phase, setPhase] = useState<AutosavePhase>("idle");
  const [lastSavedAt, setLastSavedAt] = useState<Date | null>(
    initialUpdatedAt ? new Date(initialUpdatedAt) : null,
  );
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [retryAttempt, setRetryAttempt] = useState<number>(0);
  const [activeConflict, setActiveConflict] = useState<ConflictResolutionHandlers | null>(null);
  const [otherTabNotice, setOtherTabNotice] = useState<OtherTabNotice | null>(null);
  const [hasPendingChanges, setHasPendingChanges] = useState<boolean>(false);

  const writeQueueRef = useRef(createSerialWriteQueue());
  const sectionsRef = useRef<Map<string, PendingSectionHandle>>(new Map());
  const channelRef = useRef<BroadcastChannel | null>(null);
  const retryTriggerRef = useRef<(() => void) | null>(null);
  const activeConflictRef = useRef<ConflictResolutionHandlers | null>(null);
  const otherTabNoticeRef = useRef<OtherTabNotice | null>(null);

  useEffect(() => {
    activeConflictRef.current = activeConflict;
  }, [activeConflict]);

  useEffect(() => {
    otherTabNoticeRef.current = otherTabNotice;
  }, [otherTabNotice]);

  useEffect(() => {
    // Só avança: um project prop velho (resposta anterior chegando depois)
    // rebaixava versaoRef e a próxima escrita nascia com versaoBase velha.
    if (initialVersion >= 1 && initialVersion > versaoRef.current) {
      versaoRef.current = initialVersion;
      setVersao(initialVersion);
    }
  }, [initialVersion]);

  const broadcastSaved = useCallback(
    (nextVersao: number, section: string, updatedAt: string) => {
      const safe = sanitizeCrossTabSyncPayload({
        type: "PROJECT_SAVED",
        projectId,
        versao: nextVersao,
        section,
        tabId,
        updatedAt,
      });
      if (!safe) return;
      try {
        channelRef.current?.postMessage(safe);
      } catch {
        // ignora BroadcastChannel indisponível
      }
      if (typeof window !== "undefined") {
        try {
          // Ping efêmero sem PII removido logo após disparar evento `storage` nas demais abas
          window.localStorage.setItem(TAB_SYNC_STORAGE_KEY, JSON.stringify(safe));
          window.localStorage.removeItem(TAB_SYNC_STORAGE_KEY);
        } catch {
          // ignora restrições de armazenamento
        }
      }
    },
    [projectId, tabId],
  );

  useEffect(() => {
    if (typeof window === "undefined") return;

    const handleIncoming = (raw: unknown) => {
      const msg: CrossTabSyncMessage | null = sanitizeCrossTabSyncPayload(raw);
      if (!msg || msg.projectId !== projectId || msg.tabId === tabId) return;
      if (msg.versao > versaoRef.current) {
        const notice = {
          versao: msg.versao,
          section: msg.section,
          updatedAt: msg.updatedAt,
        };
        otherTabNoticeRef.current = notice;
        setOtherTabNotice(notice);
      }
    };

    if (typeof BroadcastChannel !== "undefined") {
      try {
        const ch = new BroadcastChannel(TAB_SYNC_CHANNEL);
        channelRef.current = ch;
        ch.onmessage = (event) => handleIncoming(event.data);
      } catch {
        channelRef.current = null;
      }
    }

    const onStorage = (event: StorageEvent) => {
      if (event.key !== TAB_SYNC_STORAGE_KEY || !event.newValue) return;
      try {
        handleIncoming(JSON.parse(event.newValue));
      } catch {
        // ignora JSON inválido
      }
    };
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener("storage", onStorage);
      try {
        channelRef.current?.close();
      } catch {
        // ignora
      }
      channelRef.current = null;
    };
  }, [projectId, tabId]);

  const recomputePending = useCallback(() => {
    let pending = false;
    sectionsRef.current.forEach((h) => {
      if (h.hasPending()) pending = true;
    });
    setHasPendingChanges(pending);
  }, []);

  // beforeunload somente quando existir alteração pendente de verdade
  useEffect(() => {
    if (typeof window === "undefined") return;
    if (!hasPendingChanges && phase !== "saving" && phase !== "dirty" && phase !== "offline_retrying") {
      return;
    }
    const handler = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [hasPendingChanges, phase]);

  const syncServerVersion = useCallback(
    (
      nextVersao?: number | null,
      options?: { section?: string; broadcast?: boolean; markSaved?: boolean; updatedAt?: string },
    ) => {
      const nowIso = options?.updatedAt || new Date().toISOString();
      if (typeof nextVersao === "number" && Number.isInteger(nextVersao) && nextVersao >= 1) {
        // Versão do servidor só cresce; resposta velha não rebaixa a conhecida.
        if (nextVersao > versaoRef.current) {
          versaoRef.current = nextVersao;
          setVersao(nextVersao);
        }
        if (options?.broadcast) {
          broadcastSaved(nextVersao, options.section || "projeto", nowIso);
        }
      }
      if (options?.markSaved) {
        setLastSavedAt(new Date(nowIso));
        setPhase("saved");
        setErrorMessage(null);
        setRetryAttempt(0);
      }
      recomputePending();
    },
    [broadcastSaved, recomputePending],
  );

  const setPhaseState = useCallback((nextPhase: AutosavePhase, msg?: string | null) => {
    setPhase(nextPhase);
    setErrorMessage(msg ?? null);
    if (nextPhase === "offline_retrying") {
      setRetryAttempt((prev) => prev + 1);
    } else if (nextPhase === "saved" || nextPhase === "idle") {
      setRetryAttempt(0);
    }
    recomputePending();
  }, [recomputePending]);

  const reportConflict = useCallback((handler: ConflictResolutionHandlers) => {
    activeConflictRef.current = handler;
    setActiveConflict(handler);
    setPhase("conflict");
    setErrorMessage(handler.conflict.message);
    recomputePending();
  }, [recomputePending]);

  const clearConflict = useCallback(() => {
    activeConflictRef.current = null;
    setActiveConflict(null);
    setPhase("idle");
    setErrorMessage(null);
    recomputePending();
  }, [recomputePending]);

  const clearOtherTabNotice = useCallback(() => {
    otherTabNoticeRef.current = null;
    setOtherTabNotice(null);
  }, []);

  const registerSection = useCallback(
    (id: string, handle: PendingSectionHandle) => {
      sectionsRef.current.set(id, handle);
      return () => {
        sectionsRef.current.delete(id);
        recomputePending();
      };
    },
    [recomputePending],
  );

  const flushAll = useCallback(async (): Promise<boolean> => {
    if (activeConflictRef.current || otherTabNoticeRef.current) {
      return false;
    }
    for (const handle of sectionsRef.current.values()) {
      if (handle.hasPending()) {
        const ok = await handle.flush();
        if (!ok) return false;
      }
    }
    return true;
  }, []);

  const enqueueWrite = useCallback(
    <T,>(task: () => Promise<T>): Promise<T> => writeQueueRef.current.enqueue(task),
    [],
  );

  const retryNow = useCallback(() => {
    retryTriggerRef.current?.();
  }, []);

  useEffect(() => {
    retryTriggerRef.current = () => {
      void flushAll();
    };
  }, [flushAll]);

  const getVersao = useCallback(() => versaoRef.current, []);
  const isBlockedByConflictOrTab = useCallback(
    () => Boolean(activeConflictRef.current || otherTabNoticeRef.current),
    [],
  );

  return useMemo(
    () => ({
      projectId,
      versao,
      getVersao,
      phase,
      lastSavedAt,
      errorMessage,
      retryAttempt,
      activeConflict,
      otherTabNotice,
      hasPendingChanges,
      syncServerVersion,
      setPhaseState,
      reportConflict,
      clearConflict,
      clearOtherTabNotice,
      registerSection,
      flushAll,
      enqueueWrite,
      retryNow,
      isBlockedByConflictOrTab,
    }),
    [
      projectId,
      versao,
      getVersao,
      phase,
      lastSavedAt,
      errorMessage,
      retryAttempt,
      activeConflict,
      otherTabNotice,
      hasPendingChanges,
      syncServerVersion,
      setPhaseState,
      reportConflict,
      clearConflict,
      clearOtherTabNotice,
      registerSection,
      flushAll,
      enqueueWrite,
      retryNow,
      isBlockedByConflictOrTab,
    ],
  );
}

export interface UseSectionAutosaveOptions<TPayload extends Record<string, unknown>> {
  coordinator: ProjectAutosaveCoordinator | null;
  sectionId: string;
  debounceMs?: number;
  saveFn: (payload: TPayload, opts: ProjectWriteOptions) => Promise<number | undefined>;
  onReloadSection: () => Promise<void>;
  onApplyToDuplicate?: (duplicateProjectId: string, snapshot: TPayload) => Promise<void>;
  draftEtapa?: import("@/lib/types").EtapaFluxoId;
  draftSubetapa?: string | null;
}

export function useSectionAutosave<TPayload extends Record<string, unknown>>({
  coordinator,
  sectionId,
  debounceMs = 1000,
  saveFn,
  onReloadSection,
  onApplyToDuplicate,
  draftEtapa,
  draftSubetapa,
}: UseSectionAutosaveOptions<TPayload>) {
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pendingPayloadRef = useRef<TPayload | null>(null);
  const pendingSignatureRef = useRef<string | null>(null);
  const mutationIdRef = useRef<string | null>(null);
  const attemptRef = useRef<number>(0);
  const queuedSaveRef = useRef<{ signature: string; promise: Promise<boolean> } | null>(null);
  const executeSaveRef = useRef<(() => Promise<boolean>) | null>(null);

  const clearTimers = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    if (retryTimerRef.current) {
      clearTimeout(retryTimerRef.current);
      retryTimerRef.current = null;
    }
  }, []);

  const executeSave = useCallback(
    async (explicitPayload?: TPayload, explicitOpts?: Partial<ProjectWriteOptions>): Promise<boolean> => {
      if (!coordinator) return true;
      if (coordinator.isBlockedByConflictOrTab()) {
        return false;
      }
      const payload = explicitPayload ?? pendingPayloadRef.current;
      if (!payload) return true;

      if (explicitPayload) {
        const sig = JSON.stringify(explicitPayload);
        if (sig !== pendingSignatureRef.current) {
          pendingSignatureRef.current = sig;
          mutationIdRef.current = createMutationId();
        }
        pendingPayloadRef.current = explicitPayload;
      }

      if (!mutationIdRef.current) {
        mutationIdRef.current = createMutationId();
      }
      clearTimers();
      const signature = JSON.stringify(payload);
      // Mesmo payload já na fila/em voo: espera a mesma escrita (flush no blur
      // não duplica nem retorna false só porque outra seção está salvando).
      if (queuedSaveRef.current?.signature === signature) {
        return queuedSaveRef.current.promise;
      }
      const currentMutationId = mutationIdRef.current;

      const runSave = async (): Promise<boolean> => {
        // Recheca ao rodar: se a escrita anterior da fila gerou conflito real,
        // esta não dispara com versaoBase velha por cima.
        if (coordinator.isBlockedByConflictOrTab()) return false;
        coordinator.setPhaseState("saving");
        // versaoBase lida DENTRO da fila: já inclui o que a própria aba gravou.
        const baseVersion = explicitOpts?.versaoBase ?? coordinator.getVersao();
        const opts: ProjectWriteOptions = {
          versaoBase: baseVersion,
          mutationId: currentMutationId,
          draftMode: explicitOpts?.draftMode ?? true,
          draftEtapa: explicitOpts?.draftEtapa ?? draftEtapa,
          draftSubetapa: explicitOpts?.draftSubetapa ?? draftSubetapa,
        };
        try {
        const nextVersion = await saveFn(payload, opts);
        // Só limpa pendência e exibe "Salvo às HH:MM" depois do 2xx do servidor
        if (pendingSignatureRef.current === JSON.stringify(payload)) {
          pendingPayloadRef.current = null;
          pendingSignatureRef.current = null;
          mutationIdRef.current = null;
        }
        attemptRef.current = 0;
        coordinator.syncServerVersion(nextVersion ?? baseVersion, {
          section: sectionId,
          broadcast: true,
          markSaved: true,
        });
        return true;
      } catch (err) {
        if (isVersionConflictError(err)) {
          clearTimers();
          coordinator.reportConflict({
            sectionId,
            conflict: err.conflict,
            localSnapshot: payload as Record<string, unknown>,
            onApplyResolved: async (mergedPayload, targetVersion) => {
              const newMut = createMutationId();
              const resolvedVersion = await saveFn(mergedPayload as TPayload, {
                versaoBase: targetVersion,
                mutationId: newMut,
                draftMode: true,
                draftEtapa,
                draftSubetapa,
              });
              pendingPayloadRef.current = null;
              pendingSignatureRef.current = null;
              mutationIdRef.current = null;
              attemptRef.current = 0;
              coordinator.clearConflict();
              coordinator.syncServerVersion(resolvedVersion ?? targetVersion, {
                section: sectionId,
                broadcast: true,
                markSaved: true,
              });
            },
            onReloadSection: async () => {
              pendingPayloadRef.current = null;
              pendingSignatureRef.current = null;
              mutationIdRef.current = null;
              attemptRef.current = 0;
              coordinator.clearConflict();
              await onReloadSection();
            },
            onApplyToDuplicate: async (duplicateProjectId) => {
              if (onApplyToDuplicate) {
                await onApplyToDuplicate(duplicateProjectId, payload);
              }
              pendingPayloadRef.current = null;
              pendingSignatureRef.current = null;
              mutationIdRef.current = null;
              attemptRef.current = 0;
              coordinator.clearConflict();
            },
          });
          return false;
        }
        if (isRetryableNetworkError(err)) {
          const delay = computeBackoffMs(attemptRef.current);
          attemptRef.current += 1;
          coordinator.setPhaseState("offline_retrying", "Sem conexão — tentando de novo");
          retryTimerRef.current = setTimeout(() => {
            void executeSaveRef.current?.();
          }, delay);
          return false;
        }
        coordinator.setPhaseState("error", err instanceof Error ? err.message : "Falha ao salvar rascunho.");
        return false;
        }
      };

      const promise = coordinator.enqueueWrite(runSave);
      queuedSaveRef.current = { signature, promise };
      try {
        return await promise;
      } finally {
        if (queuedSaveRef.current?.promise === promise) {
          queuedSaveRef.current = null;
        }
      }
    },
    [clearTimers, coordinator, draftEtapa, draftSubetapa, onApplyToDuplicate, onReloadSection, saveFn, sectionId],
  );

  useEffect(() => {
    executeSaveRef.current = () => executeSave();
  }, [executeSave]);

  const scheduleSave = useCallback(
    (payload: TPayload) => {
      if (!coordinator || coordinator.isBlockedByConflictOrTab()) return;
      const sig = JSON.stringify(payload);
      if (sig === pendingSignatureRef.current && timerRef.current) {
        return;
      }
      pendingPayloadRef.current = payload;
      pendingSignatureRef.current = sig;
      // Nova edição gera novo mutationId (retries da mesma edição preservam o mesmo!)
      mutationIdRef.current = createMutationId();
      attemptRef.current = 0;
      clearTimers();
      coordinator.setPhaseState("dirty");
      timerRef.current = setTimeout(() => {
        timerRef.current = null;
        void executeSave();
      }, debounceMs);
    },
    [clearTimers, coordinator, debounceMs, executeSave],
  );

  const flush = useCallback(
    async (explicitPayload?: TPayload, explicitOpts?: Partial<ProjectWriteOptions>): Promise<boolean> => {
      if (!explicitPayload && !pendingPayloadRef.current) return true;
      return executeSave(explicitPayload, explicitOpts);
    },
    [executeSave],
  );

  const cancelPending = useCallback(() => {
    clearTimers();
    pendingPayloadRef.current = null;
    pendingSignatureRef.current = null;
    mutationIdRef.current = null;
    attemptRef.current = 0;
  }, [clearTimers]);

  useEffect(() => {
    if (!coordinator) return;
    return coordinator.registerSection(sectionId, {
      flush: () => flush(),
      hasPending: () => Boolean(pendingPayloadRef.current),
    });
  }, [coordinator, flush, sectionId]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const onOnline = () => {
      if (pendingPayloadRef.current && !coordinator?.isBlockedByConflictOrTab()) {
        void executeSave();
      }
    };
    window.addEventListener("online", onOnline);
    return () => {
      window.removeEventListener("online", onOnline);
    };
  }, [coordinator, executeSave]);

  useEffect(() => {
    return () => {
      clearTimers();
    };
  }, [clearTimers]);

  return { scheduleSave, flush, cancelPending };
}
