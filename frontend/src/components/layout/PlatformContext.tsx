"use client";

import React, { createContext, useCallback, useContext, useMemo, useState } from "react";

export interface ProjectHeaderContext {
  code: string;
  clientName: string;
  utilityCompany?: string;
  currentStepLabel?: string;
  stepNumber?: number | null;
  totalSteps?: number;
}

interface PlatformContextValue {
  projectContext: ProjectHeaderContext | null;
  setProjectContext: (context: ProjectHeaderContext | null) => void;
}

const PlatformContext = createContext<PlatformContextValue>({
  projectContext: null,
  setProjectContext: () => {},
});

export function PlatformProvider({ children }: { children: React.ReactNode }) {
  const [projectContext, setProjectContextState] = useState<ProjectHeaderContext | null>(null);

  const setProjectContext = useCallback((context: ProjectHeaderContext | null) => {
    setProjectContextState(context);
  }, []);

  const value = useMemo(
    () => ({ projectContext, setProjectContext }),
    [projectContext, setProjectContext],
  );

  return <PlatformContext.Provider value={value}>{children}</PlatformContext.Provider>;
}

export function usePlatformContext() {
  return useContext(PlatformContext);
}
