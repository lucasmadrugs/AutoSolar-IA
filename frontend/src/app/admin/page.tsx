"use client";

import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";

import { AdminOverviewView } from "@/components/admin/AdminOverviewView";
import { UtilityAvailability } from "@/components/admin/UtilityAvailability";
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
    <div className="space-y-4">
      <Link className="app-focus surface-sheet flex min-h-12 items-center justify-between gap-2 px-4 py-3 font-semibold hover:underline" href="/admin/convites">
        Convites do beta <span className="text-sm">Gerar ou revogar →</span>
      </Link>
      <UtilityAvailability />
      <AdminOverviewView
        data={result.data}
        loading={loading}
        error={loading ? null : result.error}
        onRetry={handleRetry}
      />
    </div>
  );
}
