"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";

import { AdminProjectsView } from "@/components/admin/AdminProjectsView";
import { listAdminProjects } from "@/lib/admin-api";
import type {
  AdminProjectListResponse,
  AdminProjectSortBy,
  AdminSortDir,
} from "@/lib/admin-types";

function AdminProjectsContent() {
  const searchParams = useSearchParams();
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [utilityFilter, setUtilityFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [stageFilter, setStageFilter] = useState("ALL");
  const [staleOnly, setStaleOnly] = useState(() => searchParams.get("stale") === "1");
  const [sortBy, setSortBy] = useState<AdminProjectSortBy>("updated_at");
  const [sortDir, setSortDir] = useState<AdminSortDir>("desc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [reloadTick, setReloadTick] = useState(0);

  const requestKey = `${searchQuery}|${utilityFilter}|${statusFilter}|${stageFilter}|${staleOnly}|${page}|${pageSize}|${sortBy}|${sortDir}|${reloadTick}`;
  const [result, setResult] = useState<{
    key: string;
    data: AdminProjectListResponse | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  useEffect(() => {
    let active = true;

    listAdminProjects({
      search: searchQuery,
      utility: utilityFilter,
      status: statusFilter,
      stage: stageFilter,
      staleOnly,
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
            error: err instanceof Error ? err.message : "Erro ao carregar projetos.",
          }));
        }
      });

    return () => {
      active = false;
    };
  }, [requestKey, searchQuery, utilityFilter, statusFilter, stageFilter, staleOnly, page, pageSize, sortBy, sortDir]);

  const handleSearchSubmit = useCallback(() => {
    setPage(1);
    setSearchQuery(searchInput.trim());
  }, [searchInput]);

  const handleClearFilters = useCallback(() => {
    setSearchInput("");
    setSearchQuery("");
    setUtilityFilter("ALL");
    setStatusFilter("ALL");
    setStageFilter("ALL");
    setStaleOnly(false);
    setPage(1);
  }, []);

  const handleSortChange = useCallback(
    (key: AdminProjectSortBy) => {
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

  const hasActiveFilters = Boolean(
    searchQuery || utilityFilter !== "ALL" || statusFilter !== "ALL" || stageFilter !== "ALL" || staleOnly,
  );
  const loading = result.key !== requestKey;

  return (
    <AdminProjectsView
      data={result.data}
      loading={loading}
      error={loading ? null : result.error}
      searchInput={searchInput}
      onSearchInputChange={setSearchInput}
      utilityFilter={utilityFilter}
      onUtilityFilterChange={(next) => {
        setUtilityFilter(next);
        setPage(1);
      }}
      statusFilter={statusFilter}
      onStatusFilterChange={(next) => {
        setStatusFilter(next);
        setPage(1);
      }}
      stageFilter={stageFilter}
      onStageFilterChange={(next) => {
        setStageFilter(next);
        setPage(1);
      }}
      staleOnly={staleOnly}
      onStaleOnlyChange={(checked) => {
        setStaleOnly(checked);
        setPage(1);
      }}
      onSearchSubmit={handleSearchSubmit}
      onClearFilters={handleClearFilters}
      hasActiveFilters={hasActiveFilters}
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

export default function AdminProjectsPage() {
  return (
    <Suspense
      fallback={
        <AdminProjectsView
          data={null}
          loading={true}
          error={null}
          searchInput=""
          onSearchInputChange={() => {}}
          utilityFilter="ALL"
          onUtilityFilterChange={() => {}}
          statusFilter="ALL"
          onStatusFilterChange={() => {}}
          stageFilter="ALL"
          onStageFilterChange={() => {}}
          staleOnly={false}
          onStaleOnlyChange={() => {}}
          onSearchSubmit={() => {}}
          onClearFilters={() => {}}
          hasActiveFilters={false}
          sortBy="updated_at"
          sortDir="desc"
          onSortChange={() => {}}
          page={1}
          pageSize={20}
          onPageChange={() => {}}
          onPageSizeChange={() => {}}
        />
      }
    >
      <AdminProjectsContent />
    </Suspense>
  );
}
