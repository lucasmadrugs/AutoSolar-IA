"use client";

import React, { useCallback, useEffect, useState } from "react";

import { AdminOverviewView } from "@/components/admin/AdminOverviewView";
import { getAdminOverview } from "@/lib/admin-api";
import type { AdminOverviewResponse } from "@/lib/admin-types";

export default function AdminOverviewPage() {
  const [reloadTick, setReloadTick] = useState(0);
  const [result, setResult] = useState<{
    tick: number;
    data: AdminOverviewResponse | null;
    error: string | null;
  }>({ tick: -1, data: null, error: null });

  const handleRetry = useCallback(() => {
    setReloadTick((tick) => tick + 1);
  }, []);

  useEffect(() => {
    let active = true;

    getAdminOverview()
      .then((res) => {
        if (active) setResult({ tick: reloadTick, data: res, error: null });
      })
      .catch((err) => {
        if (active) {
          setResult((prev) => ({
            tick: reloadTick,
            data: prev.data,
            error: err instanceof Error ? err.message : "Erro ao carregar a visão geral.",
          }));
        }
      });

    return () => {
      active = false;
    };
  }, [reloadTick]);

  const loading = result.tick !== reloadTick;
  return (
    <AdminOverviewView
      data={result.data}
      loading={loading}
      error={loading ? null : result.error}
      onRetry={handleRetry}
    />
  );
}
