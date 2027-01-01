import { test } from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});

const fmt = load("../src/lib/admin-format.ts");
const { resolveAdminAccessState, AdminGuardView } = load("../src/components/admin/AdminGuard.tsx");
const { AdminShellView } = load("../src/components/admin/AdminShell.tsx");
const { AdminOverviewView } = load("../src/components/admin/AdminOverviewView.tsx");
const { AdminCompaniesView } = load("../src/components/admin/AdminCompaniesView.tsx");
const { AdminUsersView } = load("../src/components/admin/AdminUsersView.tsx");
const { AdminProjectsView } = load("../src/components/admin/AdminProjectsView.tsx");
const { AdminAuditView } = load("../src/components/admin/AdminAuditView.tsx");

const noop = () => {};

test("formatDateTimeSaoPaulo converte UTC para America/Sao_Paulo e trata ausências", () => {
  const formatted = fmt.formatDateTimeSaoPaulo("2026-12-25T15:30:00Z");
  assert.match(formatted, /25\/12\/2026/);
  assert.match(formatted, /12:30/);
  assert.equal(fmt.formatDateTimeSaoPaulo(null), "Sem registro");
  assert.equal(fmt.formatDateTimeSaoPaulo(undefined), "Sem registro");
  assert.equal(fmt.formatDateTimeSaoPaulo("data-invalida"), "Sem registro");
  assert.equal(fmt.formatDateSaoPaulo("2026-12-25T01:00:00Z"), "24/12/2026");
  assert.equal(fmt.formatPlatformRole("platform_admin"), "Admin da plataforma");
  assert.equal(fmt.formatPlatformRole(null), "Nenhum");
  assert.equal(fmt.formatAuditMetadata({ escopo: "global", has_file: true }), "escopo: global · has_file: sim");
});

test("AdminGuard resolve acesso e bloqueia sem piscar conteúdo administrativo", () => {
  assert.equal(resolveAdminAccessState(null, true), "loading");
  assert.equal(resolveAdminAccessState(null, false), "unauthenticated");
  assert.equal(resolveAdminAccessState({ platform_role: null }, false), "forbidden");
  assert.equal(resolveAdminAccessState({ platform_role: "platform_editor" }, false), "forbidden");
  assert.equal(resolveAdminAccessState({ platform_role: "platform_support" }, false), "forbidden");
  assert.equal(resolveAdminAccessState({ platform_role: "platform_billing" }, false), "forbidden");
  assert.equal(resolveAdminAccessState({ platform_role: "platform_admin" }, false), "authorized");

  const secret = createElement("div", null, "CONTEUDO_ADMIN_SECRETO");

  const loadingHtml = renderToStaticMarkup(createElement(AdminGuardView, { state: "loading" }, secret));
  assert.match(loadingHtml, /Verificando permissão/);
  assert.doesNotMatch(loadingHtml, /CONTEUDO_ADMIN_SECRETO/);

  const unauthHtml = renderToStaticMarkup(
    createElement(AdminGuardView, { state: "unauthenticated" }, secret),
  );
  assert.match(unauthHtml, /Redirecionando para o login/);
  assert.doesNotMatch(unauthHtml, /CONTEUDO_ADMIN_SECRETO/);

  const forbiddenHtml = renderToStaticMarkup(createElement(AdminGuardView, { state: "forbidden" }, secret));
  assert.match(forbiddenHtml, /403/);
  assert.match(forbiddenHtml, /Acesso restrito/);
  assert.match(forbiddenHtml, /href="\/dashboard"/);
  assert.doesNotMatch(forbiddenHtml, /CONTEUDO_ADMIN_SECRETO/);

  const okHtml = renderToStaticMarkup(createElement(AdminGuardView, { state: "authorized" }, secret));
  assert.match(okHtml, /CONTEUDO_ADMIN_SECRETO/);
});

test("AdminShell expõe navegação lateral, atalhos globais reais e selo somente leitura", () => {
  const html = renderToStaticMarkup(
    createElement(
      AdminShellView,
      {
        pathname: "/admin/projetos",
        user: { nome: "Socio Teste", email: "socio@example.org", platform_role: "platform_admin" },
      },
      createElement("p", null, "Miolo"),
    ),
  );

  for (const href of [
    "/admin",
    "/admin/crm",
    "/admin/empresas",
    "/admin/usuarios",
    "/admin/projetos",
    "/admin/auditoria",
    "/biblioteca?tab=normas",
    "/biblioteca?tab=datasheets",
    "/dashboard",
  ]) {
    assert.ok(html.includes(`href="${href}"`), `Faltando link ${href}`);
  }
  assert.match(html, /Somente leitura/);
  assert.match(html, /platform_admin/);
  assert.match(html, /aria-current="page"/);
  assert.doesNotMatch(html, /Excluir|Bloquear|Banir|Resetar senha|Exportar CSV/i);
});

test("AdminOverviewView cobre carregando, vazio, erro e dados", () => {
  const loadingHtml = renderToStaticMarkup(
    createElement(AdminOverviewView, { data: null, loading: true, error: null, onRetry: noop }),
  );
  assert.match(loadingHtml, /aria-busy="true"/);

  const errorHtml = renderToStaticMarkup(
    createElement(AdminOverviewView, { data: null, loading: false, error: "Falha teste", onRetry: noop }),
  );
  assert.match(errorHtml, /role="alert"/);
  assert.match(errorHtml, /Falha teste/);
  assert.match(errorHtml, /Tentar novamente/);

  const emptyHtml = renderToStaticMarkup(
    createElement(AdminOverviewView, { data: null, loading: false, error: null }),
  );
  assert.match(emptyHtml, /Sem dados disponíveis/);

  const dataHtml = renderToStaticMarkup(
    createElement(AdminOverviewView, {
      loading: false,
      error: null,
      data: {
        generated_at: "2026-12-25T15:30:00Z",
        totals: {
          companies: 5,
          active_companies: 4,
          users: 9,
          active_users: 8,
          projects: 12,
          companies_without_projects: 1,
          stale_projects_7d: 3,
          dossier_exports_total: 4,
          projects_with_dossier_export: 2,
        },
        signups: {
          companies_7d: 2,
          companies_30d: 5,
          users_7d: 3,
          users_30d: 9,
          projects_7d: 4,
          projects_30d: 10,
        },
        projects_by_utility: [{ label: "CPFL Paulista", count: 7 }],
        projects_by_status: [{ label: "dimensionado", count: 12 }],
        projects_by_stage: [{ label: "Dimensionado", count: 10 }],
      },
    }),
  );
  assert.match(dataHtml, /Sem atualização \(7\+ dias\)/);
  assert.match(dataHtml, /\/admin\/projetos\?stale=1/);
  assert.match(dataHtml, /CPFL Paulista/);
  assert.match(dataHtml, /25\/12\/2026/);
});

const { listAdminCompanies, listAdminUsers, listAdminProjects, listAdminAudit } = load("../src/lib/admin-api.ts");

const commonTableProps = {
  searchInput: "",
  onSearchInputChange: noop,
  onSearchSubmit: noop,
  onClearFilters: noop,
  hasActiveFilters: false,
  sortDir: "desc",
  onSortChange: noop,
  page: 1,
  pageSize: 20,
  onPageChange: noop,
  onPageSizeChange: noop,
  onRetry: noop,
};

test("Views tabulares cobrem carregando, vazio, erro, acessibilidade de tabela, copy honesta e LGPD", () => {
  const companiesData = {
    total: 1,
    page: 1,
    page_size: 20,
    total_pages: 1,
    search_truncated: false,
    search_scan_limit: null,
    items: [
      {
        id: "c1",
        nome_empresa: "Solar Exemplo",
        cnpj_masked: "41.***.***/****-52",
        plano: "free_dev",
        ativo: true,
        created_at: "2026-12-20T15:00:00Z",
        members_count: 2,
        projects_count: 3,
        last_activity_at: null,
      },
    ],
  };

  for (const [Component, props, data, marker] of [
    [AdminCompaniesView, { ...commonTableProps, sortBy: "created_at" }, companiesData, "41\\.\\*\\*\\*\\.\\*\\*\\*/\\*\\*\\*\\*-52"],
    [
      AdminUsersView,
      {
        ...commonTableProps,
        sortBy: "created_at",
        platformRoleFilter: "all",
        onPlatformRoleFilterChange: noop,
      },
      {
        total: 1,
        page: 1,
        page_size: 20,
        total_pages: 1,
        search_truncated: false,
        search_scan_limit: null,
        items: [
          {
            id: "u1",
            nome: "Ana Teste",
            email: "ana@example.org",
            integrador_id: "c1",
            company_name: "Solar Exemplo",
            role: "admin",
            platform_role: "platform_admin",
            ativo: true,
            created_at: "2026-12-20T15:00:00Z",
            last_session_at: null,
          },
        ],
      },
      "Sessão mais recente",
    ],
    [
      AdminProjectsView,
      {
        ...commonTableProps,
        sortBy: "updated_at",
        utilityFilter: "ALL",
        onUtilityFilterChange: noop,
        statusFilter: "ALL",
        onStatusFilterChange: noop,
        stageFilter: "ALL",
        onStageFilterChange: noop,
        staleOnly: false,
        onStaleOnlyChange: noop,
      },
      {
        total: 1,
        page: 1,
        page_size: 20,
        total_pages: 1,
        search_truncated: false,
        search_scan_limit: null,
        filters: { utilities: ["CPFL Paulista"], statuses: ["dimensionado"], stages: ["Dimensionado"] },
        items: [
          {
            id: "p1",
            code: "AS-2026-0001",
            integrador_id: "c1",
            company_name: "Solar Exemplo",
            utility_company: "CPFL Paulista",
            status: "dimensionado",
            stage: "Dimensionado",
            is_stale_7d: true,
            created_at: "2026-12-10T15:00:00Z",
            updated_at: "2026-12-11T15:00:00Z",
            dossier_exports_count: 0,
            dossier_exported_at: null,
          },
        ],
      },
      "Sem atualização \\(7\\+ d\\)",
    ],
    [
      AdminAuditView,
      {
        ...commonTableProps,
        sortBy: "timestamp",
        actionFilter: "ALL",
        onActionFilterChange: noop,
      },
      {
        total: 1,
        page: 1,
        page_size: 20,
        total_pages: 1,
        available_actions: ["GLOBAL_CATALOG_SYNC"],
        items: [
          {
            id: "a1",
            timestamp: "2026-12-25T15:30:00Z",
            actor_user_id: "u1-12345678-abcd",
            actor_name: "Ana Teste",
            acao: "GLOBAL_CATALOG_SYNC",
            entidade: "equipment_library",
            entidade_id: null,
            resultado: "registrado",
            metadata: { total_synced: 10 },
          },
        ],
      },
      "Sincronização do catálogo global",
    ],
  ]) {
    const loadHtml = renderToStaticMarkup(createElement(Component, { ...props, data: null, loading: true, error: null }));
    assert.match(loadHtml, /aria-busy="true"/);

    const errHtml = renderToStaticMarkup(createElement(Component, { ...props, data: null, loading: false, error: "Erro simulado" }));
    assert.match(errHtml, /role="alert"/);
    assert.match(errHtml, /Erro simulado/);

    const emptyHtml = renderToStaticMarkup(
      createElement(Component, {
        ...props,
        hasActiveFilters: true,
        data: { ...data, items: [], total: 0, total_pages: 0 },
        loading: false,
        error: null,
      }),
    );
    assert.match(emptyHtml, /Limpar filtros/);

    const fullHtml = renderToStaticMarkup(createElement(Component, { ...props, data, loading: false, error: null }));
    assert.match(fullHtml, new RegExp(marker));
    assert.match(fullHtml, /aria-sort="descending"/);
    assert.doesNotMatch(fullHtml, /aria-sort="none"/);
    assert.match(fullHtml, /<th[^>]*scope="col"[^>]*>.*<button[^>]*type="button"[^>]*aria-describedby="[^"]+"/);
    assert.match(fullHtml, /Ordenável/);
    assert.match(fullHtml, /<caption/);
    if (Component !== AdminAuditView) {
      assert.match(fullHtml, /Sem registro/);
    }
    if (Component === AdminUsersView) {
      assert.match(fullHtml, /user_sessions/);
      assert.match(fullHtml, /email_verified/);
      assert.doesNotMatch(fullHtml, />Último login</);
    }
    if (Component === AdminAuditView) {
      assert.match(fullHtml, /ID: u1-12345/);
      assert.match(fullHtml, /não possui coluna de resultado/);
      assert.doesNotMatch(fullHtml, /ana@example\.org/);
    }
    assert.doesNotMatch(fullHtml, /Excluir|Bloquear|Banir|Resetar senha/i);

    if (Component !== AdminAuditView) {
      const truncatedHtml = renderToStaticMarkup(
        createElement(Component, {
          ...props,
          data: { ...data, search_truncated: true, search_scan_limit: 500 },
          loading: false,
          error: null,
        }),
      );
      assert.match(truncatedHtml, /role="status"/);
      assert.match(truncatedHtml, /500/);
      assert.match(truncatedHtml, /parcial/i);
    }
  }
});

test("admin-api envia busca apenas no header X-Admin-Search e nunca na query string", async () => {
  const calls = [];
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), headers: init?.headers });
    return new Response(
      JSON.stringify({ items: [], total: 0, page: 1, page_size: 20, total_pages: 0 }),
      { status: 200, headers: { "content-type": "application/json" } },
    );
  };
  try {
    await listAdminCompanies({ search: "Solar São João" });
    await listAdminUsers({ search: "teste@empresa.org", platformRole: "platform_admin" });
    await listAdminProjects({ search: "AS-2026", utility: "CPFL Paulista" });
    await listAdminAudit({ search: "GLOBAL_CATALOG_SYNC", action: "GLOBAL_CATALOG_SYNC" });
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.equal(calls.length, 4);
  for (const call of calls) {
    assert.doesNotMatch(call.url, /[?&]search=/);
    assert.ok(call.headers?.["X-Admin-Search"], `Faltando X-Admin-Search em ${call.url}`);
  }
  assert.equal(calls[0].headers["X-Admin-Search"], encodeURIComponent("Solar São João"));
  assert.equal(calls[1].headers["X-Admin-Search"], encodeURIComponent("teste@empresa.org"));
});

test("Confirmação de admin identifica a conta e exige nova prova", () => {
  const { AdminRoleAction } = load("../src/components/admin/AdminRoleAction.tsx");
  const row = { id: "target", email: "sintetico@example.test", company_name: "Exemplo", ativo: true };
  const render = (role, actorId) => renderToStaticMarkup(createElement(AdminRoleAction, {
    row: { ...row, platform_role: role }, actorId,
  }));
  assert.equal(render("platform_admin", "target"), "");
  assert.match(render(null, "actor"), /PROMOVER/);
  assert.match(render("platform_admin", "actor"), /REVOGAR/);
  assert.match(render(null, "actor"), /sintetico@example.test/);
  assert.match(render(null, "actor"), /autocomplete="current-password"/i);
  assert.match(render(null, "actor"), /autocomplete="one-time-code"/i);
  assert.equal(fmt.formatAuditAction("ADMIN_INVITE_CREATED"), "Convite criado");
});

test("Admin de usuários permite confirmação e não anuncia somente leitura", () => {
  const html = renderToStaticMarkup(createElement(AdminShellView, { pathname: "/admin/usuarios", user: null }));
  assert.doesNotMatch(html, /Somente leitura/);
  assert.match(html, /Uso interno/);
});

test("a visão geral identifica o controle de concessionárias como ação interna", () => {
  const { UtilityAvailability } = load("../src/components/admin/UtilityAvailability.tsx");
  const html = renderToStaticMarkup(createElement(AdminShellView, { pathname: "/admin", user: null },
    createElement(UtilityAvailability)));
  assert.match(html, /Disponibilidade das concessionárias/);
  assert.match(html, /todas as empresas/);
  assert.match(html, /Uso interno/);
  assert.doesNotMatch(html, /Somente leitura/);
});
