"use client";

import React, { useCallback, useEffect, useState } from "react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AdminUsersView } from "@/components/admin/AdminUsersView";
import { listAdminUsers } from "@/lib/admin-api";
import type {
  AdminSortDir,
  AdminUserListResponse,
  AdminUserSortBy,
} from "@/lib/admin-types";

export default function AdminUsersPage() {
  const { user } = useAuth();
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [platformRoleFilter, setPlatformRoleFilter] = useState("all");
  const [sortBy, setSortBy] = useState<AdminUserSortBy>("created_at");
  const [sortDir, setSortDir] = useState<AdminSortDir>("desc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [reloadTick, setReloadTick] = useState(0);

  const requestKey = `${searchQuery}|${platformRoleFilter}|${page}|${pageSize}|${sortBy}|${sortDir}|${reloadTick}`;
  const [result, setResult] = useState<{
    key: string;
    data: AdminUserListResponse | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  useEffect(() => {
    let active = true;

    listAdminUsers({
      search: searchQuery,
      platformRole: platformRoleFilter,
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
            error: err instanceof Error ? err.message : "Erro ao carregar usuários.",
          }));
        }
      });

    return () => {
      active = false;
    };
  }, [requestKey, searchQuery, platformRoleFilter, page, pageSize, sortBy, sortDir]);

  const handleSearchSubmit = useCallback(() => {
    setPage(1);
    setSearchQuery(searchInput.trim());
  }, [searchInput]);

  const handleClearFilters = useCallback(() => {
    setSearchInput("");
    setSearchQuery("");
    setPlatformRoleFilter("all");
    setPage(1);
  }, []);

  const handleSortChange = useCallback(
    (key: AdminUserSortBy) => {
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
    <AdminUsersView
      actorId={user?.usuario_id}
      data={result.data}
      loading={loading}
      error={loading ? null : result.error}
      searchInput={searchInput}
      onSearchInputChange={setSearchInput}
      platformRoleFilter={platformRoleFilter}
      onPlatformRoleFilterChange={(next) => {
        setPlatformRoleFilter(next);
        setPage(1);
      }}
      onSearchSubmit={handleSearchSubmit}
      onClearFilters={handleClearFilters}
      hasActiveFilters={Boolean(searchQuery || platformRoleFilter !== "all")}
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
