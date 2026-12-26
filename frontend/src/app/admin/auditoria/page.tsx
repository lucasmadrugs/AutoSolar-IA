"use client";

import React, { useCallback, useEffect, useState } from "react";

import { AdminAuditView } from "@/components/admin/AdminAuditView";
import { listAdminAudit } from "@/lib/admin-api";
import type {
  AdminAuditListResponse,
  AdminAuditSortBy,
  AdminSortDir,
} from "@/lib/admin-types";

export default function AdminAuditPage() {
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [actionFilter, setActionFilter] = useState("ALL");
  const [sortBy, setSortBy] = useState<AdminAuditSortBy>("timestamp");
  const [sortDir, setSortDir] = useState<AdminSortDir>("desc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [reloadTick, setReloadTick] = useState(0);

  const requestKey = `${searchQuery}|${actionFilter}|${page}|${pageSize}|${sortBy}|${sortDir}|${reloadTick}`;
  const [result, setResult] = useState<{
    key: string;
    data: AdminAuditListResponse | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  useEffect(() => {
    let active = true;

    listAdminAudit({
      search: searchQuery,
      action: actionFilter,
      page,
      pageSize,
      sortBy,
      sortDir,
    })
      .then((res) => {
        if (active) setResult({ key: requestKey, data: res, error: null });
      })
      .catch((err) => {
        if (active) {
          setResult((prev) => ({
            key: requestKey,
            data: prev.data,
            error: err instanceof Error ? err.message : "Erro ao carregar auditoria global.",
          }));
        }
      });

    return () => {
      active = false;
    };
  }, [requestKey, searchQuery, actionFilter, page, pageSize, sortBy, sortDir]);

  const handleSearchSubmit = useCallback(() => {
    setPage(1);
    setSearchQuery(searchInput.trim());
  }, [searchInput]);

  const handleClearFilters = useCallback(() => {
    setSearchInput("");
    setSearchQuery("");
    setActionFilter("ALL");
    setPage(1);
  }, []);

  const handleSortChange = useCallback(
    (key: AdminAuditSortBy) => {
      if (key === sortBy) {
        setSortDir((prev) => (prev === "asc" ? "desc" : "asc"));
      } else {
        setSortBy(key);
        setSortDir("asc");
      }
      setPage(1);
    },
    [sortBy],
  );

  const loading = result.key !== requestKey;

  return (
    <AdminAuditView
      data={result.data}
      loading={loading}
      error={loading ? null : result.error}
      searchInput={searchInput}
      onSearchInputChange={setSearchInput}
      actionFilter={actionFilter}
      onActionFilterChange={(next) => {
        setActionFilter(next);
        setPage(1);
      }}
      onSearchSubmit={handleSearchSubmit}
      onClearFilters={handleClearFilters}
      hasActiveFilters={Boolean(searchQuery || actionFilter !== "ALL")}
      sortBy={sortBy}
      sortDir={sortDir}
      onSortChange={handleSortChange}
      page={page}
      pageSize={pageSize}
      onPageChange={setPage}
      onPageSizeChange={(nextSize) => {
        setPageSize(nextSize);
        setPage(1);
      }}
      onRetry={() => setReloadTick((tick) => tick + 1)}
    />
  );
}
