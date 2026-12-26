"use client";

import React, { useCallback, useEffect, useState } from "react";

import { AdminCompaniesView } from "@/components/admin/AdminCompaniesView";
import { listAdminCompanies } from "@/lib/admin-api";
import type {
  AdminCompanyListResponse,
  AdminCompanySortBy,
  AdminSortDir,
} from "@/lib/admin-types";

export default function AdminCompaniesPage() {
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [sortBy, setSortBy] = useState<AdminCompanySortBy>("created_at");
  const [sortDir, setSortDir] = useState<AdminSortDir>("desc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [reloadTick, setReloadTick] = useState(0);

  const requestKey = `${searchQuery}|${page}|${pageSize}|${sortBy}|${sortDir}|${reloadTick}`;
  const [result, setResult] = useState<{
    key: string;
    data: AdminCompanyListResponse | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  useEffect(() => {
    let active = true;

    listAdminCompanies({
      search: searchQuery,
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
            error: err instanceof Error ? err.message : "Erro ao carregar empresas.",
          }));
        }
      });

    return () => {
      active = false;
    };
  }, [requestKey, searchQuery, page, pageSize, sortBy, sortDir]);

  const handleSearchSubmit = useCallback(() => {
    setPage(1);
    setSearchQuery(searchInput.trim());
  }, [searchInput]);

  const handleClearFilters = useCallback(() => {
    setSearchInput("");
    setSearchQuery("");
    setPage(1);
  }, []);

  const handleSortChange = useCallback(
    (key: AdminCompanySortBy) => {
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
    <AdminCompaniesView
      data={result.data}
      loading={loading}
      error={loading ? null : result.error}
      searchInput={searchInput}
      onSearchInputChange={setSearchInput}
      onSearchSubmit={handleSearchSubmit}
      onClearFilters={handleClearFilters}
      hasActiveFilters={Boolean(searchQuery)}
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
