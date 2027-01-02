"use client";

import { EquipmentView, useEquipmentView } from "@/components/library/EquipmentView";

import { inmetroLabel } from "@/lib/inmetro";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  BookOpen,
  Boxes,
  Building2,
  ChevronDown,
  ChevronUp,
  Compass,
  Cpu,
  Download,
  ExternalLink,
  Eye,
  FileCheck2,
  FileText,
  Globe,
  Loader2,
  PlusCircle,
  RefreshCw,
  Scale,
  Search,
  ShieldCheck,
  Sparkles,
  Sun,
  Trash2,
  X,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import {
  DiagramTemplatePreviewModal,
  type DiagramPreviewTarget,
} from "@/components/library/DiagramTemplatePreviewModal";
import { KitCatalog } from "@/components/library/KitCatalog";
import { NormasConcessionariasTab } from "@/components/library/NormasConcessionariasTab";
import { RegisterEquipmentForm } from "@/components/library/RegisterEquipmentForm";
import {
  DatasheetPreviewModal,
  equipmentDocToPreviewTarget,
  type DatasheetPreviewTarget,
} from "@/components/sizing/DatasheetPreviewModal";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { StatusAlert } from "@/components/ui/status-alert";
import {
  deleteEquipmentDocument,
  downloadLibraryDiagramTemplateDxf,
  getDiagramModelsLibrary,
  listConcessionarias,
  listEquipmentLibrary,
  listMajorSuppliers,
  listNormasConcessionarias,
  resolveAssetUrl,
  syncEquipmentSuppliers,
} from "@/lib/api";
import { formatNumberBR } from "@/lib/formatters";
import type {
  ConcessionariaSummary,
  DiagramLibraryResponse,
  EquipmentDocument,
  NormasConcessionariasListResponse,
  SupplierInfo,
  SheetFormat,
  UnifilarMode,
} from "@/lib/types";
import { cn } from "@/lib/utils";

type LibrarySectionTab = "kits" | "datasheets" | "normas" | "diagrams" | "inmetro";

const CUSTOM_SUPPLIER_KEY = "__MEUS_CADASTROS__";

function normalizeText(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

function getCompactSpecLine(doc: EquipmentDocument): string {
  const specs = doc.specs_json || {};
  if (doc.category === "module") {
    const parts: string[] = [];
    const voc = specs.voc_v ?? specs.voc;
    const vmpp = specs.vmpp_v ?? specs.vmpp;
    if (voc) parts.push(`Voc ${formatNumberBR(Number(voc), 1)} V`);
    if (vmpp) parts.push(`Vmpp ${formatNumberBR(Number(vmpp), 1)} V`);
    if (specs.efficiency_pct) parts.push(`Ef. ${formatNumberBR(Number(specs.efficiency_pct), 1)}%`);
    if (specs.technology) parts.push(String(specs.technology));
    return parts.join(" · ") || "Módulo Fotovoltaico Homologado";
  }
  const parts: string[] = [];
  if (specs.phase) parts.push(String(specs.phase));
  if (specs.mppt_count) parts.push(`${specs.mppt_count} MPPT`);
  if (specs.max_dc_voltage_v) parts.push(`Máx. ${specs.max_dc_voltage_v} V CC`);
  if (specs.efficiency_pct) parts.push(`Ef. ${formatNumberBR(Number(specs.efficiency_pct), 1)}%`);
  return parts.join(" · ") || "Inversor Fotovoltaico On-Grid";
}

function getInverterTopologyLabel(doc: EquipmentDocument): string {
  if (doc.category === "module") return "Módulo FV";
  const invType = String(doc.specs_json?.inverter_type || "string");
  if (invType === "micro") return "Microinversor";
  if (invType === "hybrid") return "Inversor Híbrido";
  return "Inversor String";
}

export default function BibliotecaPage() {
  const { user } = useAuth();
  const canSyncGlobalCatalog = Boolean(
    user?.platform_permissions?.includes("global_catalog:sync"),
  );
  const [activeTab, setActiveTab] = useState<LibrarySectionTab>("datasheets");

  // Dados carregados da API
  const [equipmentDocs, setEquipmentDocs] = useState<EquipmentDocument[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierInfo[]>([]);
  const [concessionarias, setConcessionarias] = useState<ConcessionariaSummary[]>([]);
  const [utilityStates, setUtilityStates] = useState<string[]>([]);
  const [utilityGroups, setUtilityGroups] = useState<string[]>([]);
  const [diagramLibrary, setDiagramLibrary] = useState<DiagramLibraryResponse | null>(null);
  const [normasData, setNormasData] = useState<NormasConcessionariasListResponse | null>(null);
  const [registerModalOpen, setRegisterModalOpen] = useState(false);

  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const ready = !loading && !loadFailed;

  function retryLoad() {
    setLoading(true);
    setLoadFailed(false);
    setReloadKey((k) => k + 1);
  }

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncFeedback, setSyncFeedback] = useState<string | null>(null);

  // Filtros — Aba 1: Datasheets por Fornecedor
  const [selectedSupplier, setSelectedSupplier] = useState<string>("ALL");
  const [dsCategory, setDsCategory] = useState<"ALL" | "module" | "inverter">("ALL");
  const view = useEquipmentView();
  const [dsSearch, setDsSearch] = useState("");
  const [dsPopularOnly, setDsPopularOnly] = useState(false);
  const [expandedSuppliers, setExpandedSuppliers] = useState<Record<string, boolean>>({});
  const [expandAllOverride, setExpandAllOverride] = useState<boolean | null>(null);
  const [deletingDocId, setDeletingDocId] = useState<string | null>(null);

  // Filtros — Aba 2: Modelos de Diagramas
  const [diagSearch, setDiagSearch] = useState("");
  const [diagUf, setDiagUf] = useState<string>("ALL");
  const [diagGroup, setDiagGroup] = useState<string>("ALL");
  const [diagTypeFilter, setDiagTypeFilter] = useState<"ALL" | UnifilarMode>("ALL");
  const [diagOfficialFilter, setDiagOfficialFilter] = useState<
    "ALL" | "with_official" | "direct_template" | "modelo_norma"
  >("ALL");
  const [expandedOfficialDocs, setExpandedOfficialDocs] = useState<Record<string, boolean>>({});
  const [showAllUtilities, setShowAllUtilities] = useState(false);
  const [downloadingDxfKey, setDownloadingDxfKey] = useState<string | null>(null);

  // Filtros — Aba 3: Documentos INMETRO
  const [inmetroSearch, setInmetroSearch] = useState("");
  const [inmetroCategory, setInmetroCategory] = useState<"ALL" | "module" | "inverter">("ALL");
  const [inmetroSupplier, setInmetroSupplier] = useState<string>("ALL");
  const [inmetroSource, setInmetroSource] = useState<"ALL" | "catalog" | "custom">("ALL");

  // Modais de Prévia (Datasheet/INMETRO PDF e Diagrama CAD Vetorial)
  const [pdfModal, setPdfModal] = useState<{
    target: DatasheetPreviewTarget;
    initialDoc: "datasheet" | "inmetro";
  } | null>(null);
  const [diagramModalTarget, setDiagramModalTarget] = useState<DiagramPreviewTarget | null>(null);

  useEffect(() => {
    let active = true;
    const requestedTab =
      typeof window !== "undefined"
        ? new URLSearchParams(window.location.search).get("tab")
        : null;

    Promise.all([
      listEquipmentLibrary(),
      listMajorSuppliers(),
      listConcessionarias(),
      getDiagramModelsLibrary(),
      listNormasConcessionarias(),
    ])
      .then(([docsRes, suppliersRes, concRes, diagRes, normasRes]) => {
        if (!active) return;
        setEquipmentDocs(docsRes);
        setSuppliers(suppliersRes);
        setConcessionarias(concRes.items);
        setUtilityStates(concRes.states);
        setUtilityGroups(concRes.groups);
        setDiagramLibrary(diagRes);
        setNormasData(normasRes);
      })
      .catch(() => {
        if (active) setLoadFailed(true);
      })
      .finally(() => {
        if (!active) return;
        if (reloadKey === 0 && (
          requestedTab === "kits" ||
          requestedTab === "normas" ||
          requestedTab === "diagrams" ||
          requestedTab === "inmetro" ||
          requestedTab === "datasheets"
        )) {
          setActiveTab(requestedTab);
        }
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [reloadKey]);

  const reloadEquipmentOnly = useCallback(async () => {
    const docsRes = await listEquipmentLibrary();
    setEquipmentDocs(docsRes);
  }, []);

  const reloadNormasOnly = useCallback(async () => {
    const normasRes = await listNormasConcessionarias();
    setNormasData(normasRes);
  }, []);

  const handleSyncCatalog = async () => {
    setSyncing(true);
    setSyncFeedback(null);
    try {
      const res = await syncEquipmentSuppliers();
      await reloadEquipmentOnly();
      setSyncFeedback(
        `Sincronização concluída: ${res.total_synced} equipamentos ativos de ${res.suppliers_count} grandes fornecedores (${res.official_datasheets_count} datasheets oficiais).`,
      );
    } catch {
      setErrorMsg("Erro ao sincronizar fornecedores.");
    } finally {
      setSyncing(false);
    }
  };

  const handleDeleteCustomEquipment = async (docId: string) => {
    setDeletingDocId(docId);
    try {
      await deleteEquipmentDocument(docId);
      setEquipmentDocs((prev) => prev.filter((item) => item.id !== docId));
    } catch {
      setErrorMsg("Erro ao excluir equipamento.");
    } finally {
      setDeletingDocId(null);
    }
  };

  const handleDownloadDxfQuick = async (utilityKey: string, mode: UnifilarMode, sheetFormat: SheetFormat = "A3") => {
    const key = `${utilityKey}:${mode}`;
    setDownloadingDxfKey(key);
    try {
      await downloadLibraryDiagramTemplateDxf({
        utility: utilityKey,
        mode,
        sheetFormat,
        includeStringBox: true,
      });
    } catch {
      setErrorMsg("Falha ao baixar modelo .DXF.");
    } finally {
      setDownloadingDxfKey(null);
    }
  };

  const openEquipmentPreview = (doc: EquipmentDocument, initialDoc: "datasheet" | "inmetro") => {
    setPdfModal({
      target: equipmentDocToPreviewTarget(doc),
      initialDoc,
    });
  };

  // Equipamentos customizados da integradora
  const customDocs = useMemo(
    () => equipmentDocs.filter((d) => Boolean(d.integrador_id)),
    [equipmentDocs],
  );

  // Lista filtrada base da Aba 1 (antes de agrupar por fornecedor)
  const filteredDatasheetDocs = useMemo(() => {
    const term = normalizeText(dsSearch);
    return equipmentDocs.filter((doc) => {
      if (dsCategory !== "ALL" && doc.category !== dsCategory) return false;
      if (dsPopularOnly && !doc.is_popular) return false;
      if (term) {
        const hay = normalizeText(
          `${doc.brand} ${doc.model_name} ${doc.power_label} ${doc.inmetro_registry} ${(doc.suppliers_json || []).join(" ")} ${String(doc.specs_json?.technology || "")} ${String(doc.specs_json?.phase || "")}`,
        );
        if (!hay.includes(term)) return false;
      }
      return true;
    });
  }, [equipmentDocs, dsCategory, dsPopularOnly, dsSearch]);

  // Grupos por fornecedor para Aba 1
  const supplierGroups = useMemo(() => {
    const supplierMeta = new Map<string, SupplierInfo>();
    suppliers.forEach((s) => supplierMeta.set(s.name, s));

    const groups: {
      key: string;
      name: string;
      segment: string;
      website?: string;
      isCustomGroup?: boolean;
      items: EquipmentDocument[];
    }[] = [];

    // 1. Grupo "Meus Equipamentos Cadastrados" (se houver itens customizados filtrados)
    const filteredCustom = filteredDatasheetDocs.filter((d) => Boolean(d.integrador_id));
    if (filteredCustom.length > 0) {
      groups.push({
        key: CUSTOM_SUPPLIER_KEY,
        name: "Meus Equipamentos Cadastrados",
        segment: "Módulos e inversores cadastrados manualmente pela sua integradora",
        isCustomGroup: true,
        items: filteredCustom,
      });
    }

    // 2. Grupos dos grandes fornecedores sincronizados
    const knownNames = new Set(suppliers.map((s) => s.name));
    for (const sup of suppliers) {
      const items = filteredDatasheetDocs.filter((doc) =>
        (doc.suppliers_json || []).some((name) => name === sup.name),
      );
      if (items.length > 0) {
        groups.push({
          key: sup.name,
          name: sup.name,
          segment: sup.segment,
          website: sup.website,
          items,
        });
      }
    }

    // 3. Outros fornecedores customizados (se o integrador digitou um fornecedor próprio)
    const extraSupplierMap = new Map<string, EquipmentDocument[]>();
    for (const doc of filteredDatasheetDocs) {
      for (const supName of doc.suppliers_json || []) {
        if (
          supName &&
          !knownNames.has(supName) &&
          supName !== "Cadastro Próprio da Integradora"
        ) {
          const list = extraSupplierMap.get(supName) || [];
          list.push(doc);
          extraSupplierMap.set(supName, list);
        }
      }
    }
    extraSupplierMap.forEach((items, supName) => {
      groups.push({
        key: supName,
        name: supName,
        segment: "Fornecedor adicional cadastrado pela integradora",
        items,
      });
    });

    if (selectedSupplier === "ALL") return groups;
    return groups.filter((g) => g.key === selectedSupplier);
  }, [filteredDatasheetDocs, suppliers, selectedSupplier]);

  // Contagens por fornecedor para os pills do topo
  const supplierPillCounts = useMemo(() => {
    const counts = new Map<string, number>();
    counts.set(CUSTOM_SUPPLIER_KEY, customDocs.length);
    for (const sup of suppliers) {
      const c = equipmentDocs.filter((doc) => (doc.suppliers_json || []).includes(sup.name)).length;
      counts.set(sup.name, c);
    }
    return counts;
  }, [equipmentDocs, suppliers, customDocs.length]);

  const isSupplierGroupOpen = (groupKey: string, index: number): boolean => {
    if (selectedSupplier !== "ALL" || dsSearch.trim().length > 0) return true;
    if (groupKey in expandedSuppliers) return expandedSuppliers[groupKey];
    if (expandAllOverride !== null) return expandAllOverride;
    return index < 2 || groupKey === CUSTOM_SUPPLIER_KEY;
  };

  const toggleSupplierGroup = (groupKey: string, currentOpen: boolean) => {
    setExpandedSuppliers((prev) => ({ ...prev, [groupKey]: !currentOpen }));
  };

  const handleToggleExpandAll = () => {
    const next = expandAllOverride === true ? false : true;
    setExpandAllOverride(next);
    setExpandedSuppliers({});
  };

  // Mapa de modelos de diagramas por concessionária
  const modelsByUtility = useMemo(() => {
    const map = new Map<string, DiagramLibraryResponse["models"]>();
    for (const m of diagramLibrary?.models || []) {
      const list = map.get(m.utility_key) || [];
      list.push(m);
      map.set(m.utility_key, list);
    }
    return map;
  }, [diagramLibrary]);

  const utilitiesWithOfficialCount = useMemo(
    () =>
      diagramLibrary?.utilities_with_official_docs ??
      concessionarias.filter((c) => (c.official_documents?.length ?? 0) > 0).length,
    [diagramLibrary, concessionarias],
  );

  const officialDocsTotalCount = useMemo(
    () => diagramLibrary?.official_documents_count ?? 0,
    [diagramLibrary],
  );

  const utilitiesWithDirectTemplateCount = useMemo(
    () =>
      concessionarias.filter((c) =>
        (c.official_documents || []).some(
          (d) =>
            d.doc_type === "diagram_template" ||
            (d.doc_type === "project_model" && d.file_format !== "PORTAL"),
        ),
      ).length,
    [concessionarias],
  );

  // Concessionárias filtradas na Aba 2
  const filteredConcessionarias = useMemo(() => {
    const term = normalizeText(diagSearch);
    return concessionarias.filter((c) => {
      if (diagUf !== "ALL" && !c.states.includes(diagUf)) return false;
      if (diagGroup !== "ALL" && c.group_name !== diagGroup) return false;
      const docs = c.official_documents || [];
      if (diagOfficialFilter === "modelo_norma" && !c.modelo_norma) return false;
      if (diagOfficialFilter === "with_official" && docs.length === 0) return false;
      if (
        diagOfficialFilter === "direct_template" &&
        !docs.some(
          (d) =>
            d.doc_type === "diagram_template" ||
            (d.doc_type === "project_model" && d.file_format !== "PORTAL"),
        )
      ) {
        return false;
      }
      if (term) {
        const normBook = c.modelo_norma ? `Modelo Norma ${c.modelo_norma.description} ${c.modelo_norma.sources.join(" ")}` : "";
        const docsHay = docs.map((d) => `${d.title} ${d.norm_ref} ${d.includes_drawings}`).join(" ");
        const hay = normalizeText(
          `${c.utility_key} ${c.short_name} ${c.display_name} ${c.group_name} ${c.norm_code} ${c.norm_title} ${c.states.join(" ")} ${docsHay} ${normBook}`,
        );
        if (!hay.includes(term)) return false;
      }
      return true;
    });
  }, [concessionarias, diagUf, diagGroup, diagSearch, diagOfficialFilter]);

  const universalModels = useMemo(() => {
    const all = diagramLibrary?.universal_models || [];
    if (diagTypeFilter === "ALL") return all;
    return all.filter((m) => m.diagram_type === diagTypeFilter);
  }, [diagramLibrary, diagTypeFilter]);

  const isUtilityFilterActive =
    diagSearch.trim().length > 0 ||
    diagUf !== "ALL" ||
    diagGroup !== "ALL" ||
    diagOfficialFilter !== "ALL";
  const visibleConcessionarias =
    showAllUtilities || isUtilityFilterActive
      ? filteredConcessionarias
      : filteredConcessionarias.slice(0, 12);

  // Documentos INMETRO filtrados na Aba 3
  const filteredInmetroDocs = useMemo(() => {
    const term = normalizeText(inmetroSearch);
    return equipmentDocs.filter((doc) => {
      if (inmetroCategory !== "ALL" && doc.category !== inmetroCategory) return false;
      if (inmetroSource === "catalog" && doc.integrador_id) return false;
      if (inmetroSource === "custom" && !doc.integrador_id) return false;
      if (inmetroSupplier !== "ALL") {
        if (inmetroSupplier === CUSTOM_SUPPLIER_KEY) {
          if (!doc.integrador_id) return false;
        } else if (!(doc.suppliers_json || []).includes(inmetroSupplier)) {
          return false;
        }
      }
      if (term) {
        const hay = normalizeText(
          `${doc.brand} ${doc.model_name} ${doc.power_label} ${doc.inmetro_registry} ${(doc.suppliers_json || []).join(" ")}`,
        );
        if (!hay.includes(term)) return false;
      }
      return true;
    });
  }, [equipmentDocs, inmetroCategory, inmetroSource, inmetroSupplier, inmetroSearch]);

  const inmetroPdfCount = useMemo(
    () => equipmentDocs.filter((d) => Boolean(d.inmetro_url)).length,
    [equipmentDocs],
  );
  const moduleCount = useMemo(
    () => equipmentDocs.filter((d) => d.category === "module").length,
    [equipmentDocs],
  );
  const inverterCount = useMemo(
    () => equipmentDocs.filter((d) => d.category === "inverter").length,
    [equipmentDocs],
  );

  const totalConcessionariasCount =
    normasData?.kpis.total_concessionarias ?? concessionarias.length;
  const totalDiagramUtilitiesCount =
    diagramLibrary?.total_utilities ?? concessionarias.length;

  return (
    <div className="space-y-6">
      {/* Cabeçalho da Biblioteca */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <h1 className="font-sans text-2xl font-extrabold tracking-tight text-[var(--ink)] sm:text-3xl">
            Biblioteca Técnica
          </h1>
          <p className="max-w-2xl text-sm text-[var(--ink-muted)]">
            Datasheets separados por fornecedor, normas e modelos das concessionárias, diagramas ABNT e documentação INMETRO.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          {canSyncGlobalCatalog && (
            <Button
              id="btn-library-sync"
              type="button"
              variant="outline"
              size="sm"
              onClick={handleSyncCatalog}
              disabled={syncing || !ready}
            >
              {syncing ? (
                <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden="true" />
              ) : (
                <RefreshCw className="h-4 w-4" aria-hidden="true" />
              )}
              Sincronizar Fornecedores
            </Button>
          )}
          <Button
            id="btn-library-open-register"
            type="button"
            variant="default"
            size="sm"
            onClick={() => setRegisterModalOpen(true)}
            className="font-bold"
          >
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            Cadastrar Equipamento
            {customDocs.length > 0 && (
              <span className="ml-0.5 rounded-[var(--radius-stamp)] bg-[var(--ink)]/12 px-1.5 py-0.5 font-mono text-[10px]">
                {customDocs.length}
              </span>
            )}
          </Button>
        </div>
      </div>

      {/* Feedback de sincronização / erro */}
      {syncFeedback && (
        <StatusAlert
          severity="success"
          title={syncFeedback}
          action={
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setSyncFeedback(null)}
            >
              Fechar
            </Button>
          }
        />
      )}

      {errorMsg && (
        <StatusAlert
          severity="blocking"
          title={errorMsg}
          action={
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setErrorMsg(null)}
            >
              Fechar
            </Button>
          }
        />
      )}

      {/* KPIs compactos do acervo (incluindo cobertura normativa) */}
      {ready && <div className="grid grid-cols-2 gap-3.5 md:grid-cols-3 lg:grid-cols-5">
        <div className="rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
            Datasheets &amp; Equip.
          </p>
          <p className="mt-1 font-sans text-2xl font-extrabold tabular-nums text-[var(--ink)]">
            {equipmentDocs.length}
          </p>
          <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
            {moduleCount} módulos · {inverterCount} inversores
          </p>
        </div>

        <button
          id="kpi-card-normas-modelos"
          type="button"
          onClick={() => setActiveTab("normas")}
          className={cn(
            "app-focus rounded-[var(--radius-sheet)] border bg-[var(--surface)] p-4 text-left transition-colors cursor-pointer",
            activeTab === "normas"
              ? "border-[var(--amber-500)] ring-1 ring-[var(--amber-500)]/40"
              : "border-[var(--border)] hover:border-[var(--line)]",
          )}
        >
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--amber-700)]">
            Normas &amp; Modelos
          </p>
          <div className="mt-1 flex items-baseline gap-1.5">
            <p className="font-sans text-2xl font-extrabold tabular-nums text-[var(--ink)]">
              {(normasData?.kpis.total_documentos ?? 0)}
            </p>
            <span className="font-mono text-[11px] font-bold text-[var(--ink-muted)]">
              · {totalConcessionariasCount} conc.
            </span>
          </div>
          <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
            <span className="font-semibold text-[var(--success-text)]">
              {normasData?.kpis.arquivos_no_cofre ?? 0} anexos
            </span>
            {" · "}
            <span className="font-semibold text-[var(--ink)]">
              {normasData?.kpis.verificados ?? 0} verif.
            </span>
            {" · "}
            <span className="font-semibold text-[var(--amber-700)]">
              {normasData?.kpis.pendentes_pdf ?? 0} pend.
            </span>
          </p>
        </button>

        <div className="rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
            Fornecedores BR
          </p>
          <p className="mt-1 font-sans text-2xl font-extrabold tabular-nums text-[var(--ink)]">
            {suppliers.length}
          </p>
          <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
            {customDocs.length > 0
              ? `+ ${customDocs.length} cadastro(s) próprio(s)`
              : "Catálogo sincronizado"}
          </p>
        </div>

        <div className="rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
            Modelos de Diagramas
          </p>
          <p className="mt-1 font-sans text-2xl font-extrabold tabular-nums text-[var(--ink)]">
            {(diagramLibrary?.total_models ?? 0) + (diagramLibrary?.universal_models?.length ?? 3)}
          </p>
          <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
            3 tipos × {totalDiagramUtilitiesCount + 1} padrões · {utilitiesWithOfficialCount} c/ oficial
          </p>
        </div>

        <div className="rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
            Documentos INMETRO
          </p>
          <p className="mt-1 font-sans text-2xl font-extrabold tabular-nums text-[var(--success-text)]">
            {inmetroPdfCount}
          </p>
          <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
            Portaria INMETRO nº 140/2022
          </p>
        </div>
      </div>}

      {/* Seções da biblioteca */}
      <div
        role="tablist"
        aria-label="Seções da Biblioteca Técnica"
        className="flex flex-wrap items-center gap-1.5 rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] p-1.5"
      >
        {[
          {
            id: "datasheets" as const,
            domId: "tab-lib-datasheets",
            label: "Datasheets por Fornecedor",
            icon: FileText,
            count: equipmentDocs.length,
          },
          {
            id: "kits" as const,
            domId: "tab-lib-kits",
            label: "Catálogo de kits",
            icon: Boxes,
            count: undefined,
          },
          {
            id: "normas" as const,
            domId: "tab-lib-normas",
            label: "Normas & Concessionárias",
            icon: Scale,
            count: totalConcessionariasCount,
          },
          {
            id: "diagrams" as const,
            domId: "tab-lib-diagrams",
            label: "Modelos de Diagramas",
            icon: Compass,
            count: totalDiagramUtilitiesCount + 1,
          },
          {
            id: "inmetro" as const,
            domId: "tab-lib-inmetro",
            label: "Documentos INMETRO",
            icon: ShieldCheck,
            count: inmetroPdfCount,
          },
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              id={tab.domId}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                "inline-flex min-h-11 flex-auto cursor-pointer items-center justify-center gap-1.5 rounded-[var(--radius-control)] px-3 py-2 text-xs font-bold whitespace-nowrap transition-colors",
                active
                  ? "app-focus-dark bg-[var(--navy-950)] text-[var(--surface)]"
                  : "app-focus text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]",
              )}
            >
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0",
                  active ? "text-[var(--amber-500)]" : "text-[var(--ink-muted)]",
                )}
              aria-hidden="true" />
              <span>{tab.label}</span>
              {ready && tab.count !== undefined && (
                <span
                  className={cn(
                    "rounded-[var(--radius-stamp)] px-1.5 py-0.5 text-[10px] font-mono font-bold tabular-nums",
                    active ? "bg-[var(--surface)]/15 text-[var(--surface)]" : "bg-[var(--surface-subtle)] text-[var(--ink-muted)]",
                  )}
                >
                  {tab.count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Conteúdo principal */}
      {activeTab === "kits" ? <KitCatalog /> : loading ? (
        <div role="status" aria-busy="true" className="flex min-h-[320px] flex-col items-center justify-center gap-3 rounded-[var(--radius-sheet)] border border-[var(--border)] bg-[var(--surface)] text-sm text-[var(--ink-muted)]">
          <Loader2 className="h-6 w-6 animate-spin text-[var(--amber-600)] motion-reduce:animate-none" aria-hidden="true" />
          <span>Carregando datasheets, normas, diagramas e registros INMETRO…</span>
        </div>
      ) : loadFailed ? (
        <StatusAlert
          severity="blocking"
          title="Não foi possível carregar a Biblioteca. Verifique sua conexão e tente novamente."
          action={<Button type="button" onClick={retryLoad}>Tentar novamente</Button>}
        />
      ) : (
        <>
          {/* ==================== ABA 1: DATASHEETS POR FORNECEDOR ==================== */}
          {activeTab === "datasheets" && (
            <div className="space-y-5">
              {/* Barra de filtros + seletor de fornecedores */}
              <Card className="border-[var(--border)]">
                <CardContent className="space-y-4 p-4 sm:p-5">
                  <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                    <div className="relative flex-1 max-w-md">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-muted)]" aria-hidden="true" />
                      <Input
                        id="input-lib-ds-search"
                        type="search"
                        aria-label="Buscar datasheet por fabricante, modelo, potência ou INMETRO"
                        autoComplete="off"
                        autoCapitalize="none"
                        spellCheck={false}
                        value={dsSearch}
                        onChange={(e) => setDsSearch(e.target.value)}
                        placeholder="Buscar por fabricante, modelo, potência ou INMETRO..."
                        className="pl-9"
                      />
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <div className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-0.5 text-xs font-semibold">
                        {[
                          { id: "ALL" as const, label: "Todos" },
                          { id: "module" as const, label: "Módulos FV" },
                          { id: "inverter" as const, label: "Inversores" },
                        ].map((cat) => (
                          <button
                            key={cat.id}
                            type="button"
                            onClick={() => setDsCategory(cat.id)}
                            className={cn(
                              "rounded-md px-3 py-1.5 transition-colors duration-[var(--duration-quick)] cursor-pointer",
                              dsCategory === cat.id
                                ? "bg-[var(--surface)] text-[var(--ink)] font-bold "
                                : "text-[var(--ink-muted)] hover:text-[var(--ink)]",
                            )}
                          >
                            {cat.label}
                          </button>
                        ))}
                      </div>

                      <button
                        type="button"
                        onClick={() => setDsPopularOnly((v) => !v)}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                          dsPopularOnly
                            ? "border-[var(--amber-500)] bg-[var(--amber-bg)] text-[var(--amber-700)]"
                            : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)] hover:border-[var(--line)]",
                        )}
                      >
                        <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                        Mais Usados
                      </button>

                      <EquipmentView view={view} />

                      {selectedSupplier === "ALL" && !dsSearch.trim() && supplierGroups.length > 1 && (
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={handleToggleExpandAll}
                          className="text-xs text-[var(--ink-muted)]"
                        >
                          {expandAllOverride === true ? "Recolher grupos" : "Expandir todos"}
                        </Button>
                      )}
                    </div>
                  </div>

                  {/* Pills de Fornecedores */}
                  <div className="border-t border-[var(--border)] pt-3">
                    <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                      Filtrar por Fornecedor / Distribuidor
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      <button
                        id="pill-supplier-ALL"
                        type="button"
                        onClick={() => setSelectedSupplier("ALL")}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                          selectedSupplier === "ALL"
                            ? "bg-[var(--navy-950)] text-[var(--surface)]"
                            : "border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:border-[var(--line)] hover:text-[var(--ink)]",
                        )}
                      >
                        <span>Todos os Fornecedores</span>
                        <span className="font-mono text-[10px] opacity-80">
                          {equipmentDocs.length}
                        </span>
                      </button>

                      {customDocs.length > 0 && (
                        <button
                          id="pill-supplier-custom"
                          type="button"
                          onClick={() => setSelectedSupplier(CUSTOM_SUPPLIER_KEY)}
                          className={cn(
                            "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                            selectedSupplier === CUSTOM_SUPPLIER_KEY
                              ? "bg-[var(--amber-500)] text-[var(--ink)] font-bold"
                              : "border border-[var(--amber-500)]/40 bg-[var(--amber-bg)] text-[var(--amber-700)] hover:bg-[var(--amber-bg)]",
                          )}
                        >
                          <span>Meus Cadastros</span>
                          <span className="font-mono text-[10px]">{customDocs.length}</span>
                        </button>
                      )}

                      {suppliers.map((sup) => {
                        const count = supplierPillCounts.get(sup.name) || 0;
                        const active = selectedSupplier === sup.name;
                        return (
                          <button
                            key={sup.name}
                            type="button"
                            aria-pressed={active}
                            onClick={() => setSelectedSupplier(sup.name)}
                            className={cn(
                              "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                              active
                                ? "bg-[var(--navy-950)] text-[var(--surface)]"
                                : "border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--line)] hover:bg-[var(--surface-subtle)]",
                            )}
                          >
                            <span>{sup.name}</span>
                            <span
                              className={cn(
                                "font-mono text-[10px]",
                                active ? "text-[var(--amber-500)]" : "text-[var(--ink-muted)]",
                              )}
                            >
                              {count}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Seções agrupadas por Fornecedor */}
              {supplierGroups.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-[var(--line)] bg-[var(--surface)] px-6 py-12 text-center">
                  <FileText className="mx-auto h-8 w-8 text-[var(--ink-muted)]" aria-hidden="true" />
                  <p className="mt-2 text-sm font-bold text-[var(--ink)]">
                    {equipmentDocs.length ? "Nenhum datasheet encontrado com os filtros atuais." : "Nenhum equipamento cadastrado."}
                  </p>
                  {equipmentDocs.length ? (
                    <Button type="button" variant="outline" className="mt-3" onClick={() => {
                      setDsSearch("");
                      setSelectedSupplier("ALL");
                      setDsCategory("ALL");
                      setDsPopularOnly(false);
                    }}>Limpar filtros</Button>
                  ) : (
                    <Button type="button" className="mt-3" onClick={() => setRegisterModalOpen(true)}>
                      Cadastrar equipamento
                    </Button>
                  )}
                </div>
              ) : (
                <div className="space-y-4">
                  {supplierGroups.map((group, idx) => {
                    const isOpen = isSupplierGroupOpen(group.key, idx);
                    const modsInGroup = group.items.filter((i) => i.category === "module").length;
                    const invsInGroup = group.items.filter((i) => i.category === "inverter").length;
                    return (
                      <section
                        key={group.key}
                        className="overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface)]"
                      >
                        {/* Cabeçalho do fornecedor */}
                        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface-subtle)] px-4 py-3.5 sm:px-5">
                          <button
                            type="button"
                            onClick={() => toggleSupplierGroup(group.key, isOpen)}
                            className="flex min-w-0 flex-1 items-center gap-3 text-left cursor-pointer"
                          >
                            <div
                              className={cn(
                                "flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border",
                                group.isCustomGroup
                                  ? "border-[var(--amber-500)]/40 bg-[var(--amber-bg)] text-[var(--amber-700)]"
                                  : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink)]",
                              )}
                            >
                              <Building2 className="h-4 w-4" aria-hidden="true" />
                            </div>
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <h2 className="font-sans text-sm sm:text-base font-extrabold text-[var(--ink)]">
                                  {group.name}
                                </h2>
                                <Badge variant="outline" className="font-mono text-[10px]">
                                  {group.items.length} {group.items.length === 1 ? "item" : "itens"}
                                </Badge>
                                <span className="hidden sm:inline text-[11px] text-[var(--ink-muted)]">
                                  {modsInGroup} módulos · {invsInGroup} inversores
                                </span>
                              </div>
                              <p className="truncate text-xs text-[var(--ink-muted)]">{group.segment}</p>
                            </div>
                          </button>

                          <div className="flex items-center gap-2">
                            {group.website && (
                              <a
                                href={group.website}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink-muted)] hover:text-[var(--ink)] transition-colors"
                              >
                                <Globe className="h-3 w-3" aria-hidden="true" />
                                Portal
                              </a>
                            )}
                            <button
                              type="button"
                              onClick={() => toggleSupplierGroup(group.key, isOpen)}
                              aria-label={isOpen ? "Recolher fornecedor" : "Expandir fornecedor"}
                              className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface)] text-[var(--ink-muted)] hover:text-[var(--ink)] cursor-pointer"
                            >
                              {isOpen ? (
                                <ChevronUp className="h-4 w-4" aria-hidden="true" />
                              ) : (
                                <ChevronDown className="h-4 w-4" aria-hidden="true" />
                              )}
                            </button>
                          </div>
                        </div>

                        {/* Grade de equipamentos do fornecedor */}
                        {isOpen && (
                          <div className={cn("@container grid grid-cols-1 p-3 sm:p-5", view === "grid" ? "gap-3.5 md:grid-cols-2 xl:grid-cols-3" : "gap-2")}>
                            {group.items.map((doc) => {
                              const isCustom = Boolean(doc.integrador_id);
                              return (
                                <div
                                  key={`${group.key}-${doc.id}`}
                                  className={cn(
                                    "flex min-w-0 flex-col justify-between rounded-xl border border-[var(--border)] bg-[var(--surface)] transition-colors hover:border-[var(--line)]",
                                    view === "grid" ? "p-4" : "gap-3 p-3 @2xl:flex-row @2xl:items-center",
                                  )}
                                >
                                  <div className={cn("min-w-0 flex-1 [overflow-wrap:anywhere]", view === "grid" ? "space-y-2.5" : "space-y-1")}>
                                    <div className={cn("flex flex-wrap items-center gap-1.5", view === "grid" && "justify-between")}>
                                      <div className="flex flex-wrap items-center gap-1.5">
                                        <span
                                          className={cn(
                                            "inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide",
                                            doc.category === "module"
                                              ? "bg-[var(--amber-bg)] text-[var(--amber-700)]"
                                              : "bg-[var(--surface-subtle)] text-[var(--navy-800)]",
                                          )}
                                        >
                                          {doc.category === "module" ? (
                                            <Sun className="h-3 w-3" aria-hidden="true" />
                                          ) : (
                                            <Cpu className="h-3 w-3" aria-hidden="true" />
                                          )}
                                          {getInverterTopologyLabel(doc)}
                                        </span>
                                        <span className="rounded-md bg-[var(--surface-subtle)] px-2 py-0.5 font-mono text-[11px] font-bold text-[var(--ink)]">
                                          {doc.power_label}
                                        </span>
                                      </div>

                                      {doc.datasheet_source_type === "official_pdf" ? (
                                        <span className="inline-flex items-center gap-1 text-[10px] font-bold text-[var(--success-text)]">
                                          <FileCheck2 className="h-3 w-3" aria-hidden="true" />
                                          PDF Oficial
                                        </span>
                                      ) : isCustom ? (
                                        <span className="inline-flex items-center gap-1 text-[10px] font-bold text-[var(--amber-700)]">
                                          Upload Próprio
                                        </span>
                                      ) : (
                                        <span className="text-[10px] font-semibold text-[var(--ink-muted)]">
                                          Ficha Técnica
                                        </span>
                                      )}
                                    </div>

                                    <div>
                                      <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                                        {doc.brand}
                                      </p>
                                      <h3 className="line-clamp-2 text-sm font-bold leading-snug text-[var(--ink)]">
                                        {doc.model_name}
                                      </h3>
                                    </div>

                                    <p className="font-mono text-[11px] text-[var(--ink-muted)]">
                                      {getCompactSpecLine(doc)}
                                    </p>

                                    {!doc.integrador_id && doc.category === "module" && typeof doc.specs_json?.inmetro_warning === "string" && (
                                      <p className="text-xs text-[var(--ink)]">{doc.specs_json.inmetro_warning}</p>
                                    )}
                                    {doc.inmetro_registry && (
                                      <p className="truncate text-[11px] text-[var(--ink-muted)]" title={doc.inmetro_registry}>
                                        INMETRO:{" "}
                                        <span className="font-mono text-[var(--ink)]">
                                          {doc.inmetro_registry}
                                        </span>
                                      </p>
                                    )}
                                  </div>

                                  <div className={cn("flex flex-wrap items-center gap-2", view === "grid" && "mt-4 border-t border-[var(--border)] pt-3")}>
                                    <Button
                                      type="button"
                                      variant="outline"
                                      size="sm"
                                      className="flex-1 text-xs h-8"
                                      disabled={!doc.datasheet_url}
                                      onClick={() => openEquipmentPreview(doc, "datasheet")}
                                    >
                                      <FileText className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                                      Datasheet
                                    </Button>
                                    <Button
                                      type="button"
                                      variant="outline"
                                      size="sm"
                                      className="flex-1 text-xs h-8"
                                      disabled={!doc.inmetro_url}
                                      onClick={() => openEquipmentPreview(doc, "inmetro")}
                                    >
                                      <ShieldCheck className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
                                      INMETRO
                                    </Button>
                                    {isCustom && (
                                      <Button
                                        type="button"
                                        variant="outline"
                                        size="sm"
                                        className="h-8 w-8 p-0 text-[var(--danger)] border-[var(--danger-border)] hover:bg-[var(--danger-bg)]"
                                        aria-label="Excluir equipamento cadastrado"
                                        disabled={deletingDocId === doc.id}
                                        onClick={() => handleDeleteCustomEquipment(doc.id)}
                                      >
                                        {deletingDocId === doc.id ? (
                                          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                                        ) : (
                                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                                        )}
                                      </Button>
                                    )}
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        )}
                      </section>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* ==================== ABA 2: MODELOS DE DIAGRAMAS (UNIVERSAL + CONCESSIONÁRIAS) ==================== */}
          {activeTab === "diagrams" && (
            <div className="space-y-6">
              {/* Bloco Destaque: MODELO UNIVERSAL ABNT */}
              <section
                id="section-universal-diagram-models"
                className="overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)]"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 bg-[var(--navy-950)] px-5 py-4 text-[var(--surface)]">
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="amber" className="text-[10px] font-bold">
                        Padrão Nacional · 27 UFs
                      </Badge>
                      <span className="font-mono text-[11px] text-[var(--surface)]/75">
                        ABNT NBR 16690 · NBR 5410 · NBR 5444 / IEC 60617 · ANEEL REN 1.000
                      </span>
                    </div>
                    <h2 className="font-sans text-lg font-extrabold tracking-tight text-[var(--surface)]">
                      Modelo Universal ABNT (Unifilar & Multifilar)
                    </h2>
                  </div>
                  <Button
                    id="btn-preview-universal-complete"
                    type="button"
                    variant="default"
                    size="sm"
                    onClick={() =>
                      setDiagramModalTarget({
                        utilityKey: "UNIVERSAL_ABNT",
                        utilityName: "Modelo Universal ABNT",
                        initialMode: "complete",
                        initialSheet: "A3",
                        isUniversal: true,
                      })
                    }
                  >
                    <Eye className="h-4 w-4" aria-hidden="true" />
                    Abrir Prancha Universal
                  </Button>
                </div>

                <div className="grid grid-cols-1 gap-4 p-5 lg:grid-cols-3">
                  {universalModels.map((model) => {
                    const dlKey = `UNIVERSAL_ABNT:${model.diagram_type}`;
                    return (
                      <div
                        key={model.model_id}
                        className="flex flex-col justify-between rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4"
                      >
                        <div className="space-y-2.5">
                          <div className="flex items-center justify-between gap-2">
                            <Badge variant="navy" className="text-[10px]">
                              {model.diagram_type_label}
                            </Badge>
                            <span className="font-mono text-[11px] font-semibold text-[var(--ink-muted)]">
                              Folha {model.sheet_format}
                            </span>
                          </div>
                          <h3 className="text-sm font-extrabold text-[var(--ink)]">
                            {model.title}
                          </h3>
                          <p className="text-xs leading-relaxed text-[var(--ink-muted)]">
                            {model.recommended_for}
                          </p>
                          <ul className="space-y-1 pt-1 text-[11px] text-[var(--ink-muted)]">
                            {model.required_elements.slice(0, 4).map((el, i) => (
                              <li key={i} className="flex items-start gap-1.5">
                                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--amber-500)]" />
                                <span>{el}</span>
                              </li>
                            ))}
                          </ul>
                        </div>

                        <div className="mt-4 flex items-center gap-2 border-t border-[var(--border)] pt-3">
                          <Button
                            id={`btn-preview-${model.model_id}`}
                            type="button"
                            variant="navy"
                            size="sm"
                            className="flex-1 h-8 text-xs"
                            onClick={() =>
                              setDiagramModalTarget({
                                utilityKey: "UNIVERSAL_ABNT",
                                utilityName: "Modelo Universal ABNT",
                                initialMode: model.diagram_type,
                                initialSheet: model.sheet_format,
                                isUniversal: true,
                              })
                            }
                          >
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                            Visualizar Prancha
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            className="h-8 text-xs bg-[var(--surface)]"
                            disabled={downloadingDxfKey === dlKey}
                            onClick={() =>
                              handleDownloadDxfQuick(
                                "UNIVERSAL_ABNT",
                                model.diagram_type,
                                model.sheet_format,
                              )
                            }
                          >
                            {downloadingDxfKey === dlKey ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                            ) : (
                              <Download className="h-3.5 w-3.5" aria-hidden="true" />
                            )}
                            .DXF
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* Modelos por Concessionária (64 Concessionárias Brasileiras) */}
              <section className="space-y-4">
                <Card className="border-[var(--border)]">
                  <CardContent className="space-y-3.5 p-4 sm:p-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h2 className="font-sans text-base font-extrabold text-[var(--ink)]">
                          Modelos das Concessionárias do Brasil ({filteredConcessionarias.length})
                        </h2>
                        <p className="text-xs text-[var(--ink-muted)]">
                          Padrões vetoriais ABNT (Simplificado, Unifilar Completo e Multifilar) integrados aos modelos e normas oficiais publicados pelas distribuidoras.
                        </p>
                      </div>

                      {utilitiesWithOfficialCount > 0 && (
                        <div className="inline-flex items-center gap-1.5 rounded-full border border-[var(--success-border)] bg-[var(--success-bg)] px-3 py-1 text-[11px] font-bold text-[var(--success-text)]">
                          <FileCheck2 className="h-3.5 w-3.5 text-[var(--success)]" aria-hidden="true" />
                          <span>
                            {utilitiesWithOfficialCount} concessionárias com docs oficiais ({officialDocsTotalCount} arquivos)
                          </span>
                        </div>
                      )}
                    </div>

                    <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
                      <div className="relative md:col-span-5">
                        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-muted)]" aria-hidden="true" />
                        <Input
                          id="input-lib-diag-search"
                        type="search"
                        aria-label="Pesquisar concessionária, UF, norma ou modelo"
                        autoComplete="off"
                        autoCapitalize="none"
                        spellCheck={false}
                          value={diagSearch}
                          onChange={(e) => setDiagSearch(e.target.value)}
                          placeholder="Pesquisar concessionária, UF, norma ou modelo (ex: CEMIG, DUB, NDU 013, DWG)..."
                          className="pl-9"
                        />
                      </div>

                      <div className="md:col-span-2">
                        <select
                          aria-label="Filtrar por estado (UF)"
                          value={diagUf}
                          onChange={(e) => setDiagUf(e.target.value)}
                          className="h-9 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 text-xs font-semibold text-[var(--ink)] focus:outline-none focus:ring-2 focus:ring-[var(--amber-500)]/40"
                        >
                          <option value="ALL">Todos os Estados</option>
                          {utilityStates.map((uf) => (
                            <option key={uf} value={uf}>
                              UF: {uf}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="md:col-span-3">
                        <select
                          aria-label="Filtrar por grupo econômico"
                          value={diagGroup}
                          onChange={(e) => setDiagGroup(e.target.value)}
                          className="h-9 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 text-xs font-semibold text-[var(--ink)] focus:outline-none focus:ring-2 focus:ring-[var(--amber-500)]/40"
                        >
                          <option value="ALL">Todos os Grupos</option>
                          {utilityGroups.map((grp) => (
                            <option key={grp} value={grp}>
                              {grp}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="md:col-span-2">
                        <select
                          aria-label="Filtrar tipo de diagrama"
                          value={diagTypeFilter}
                          onChange={(e) => setDiagTypeFilter(e.target.value as "ALL" | UnifilarMode)}
                          className="h-9 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 text-xs font-semibold text-[var(--ink)] focus:outline-none focus:ring-2 focus:ring-[var(--amber-500)]/40"
                        >
                          <option value="ALL">Todos os tipos</option>
                          <option value="simplified">Simplificado</option>
                          <option value="complete">Unifilar Completo</option>
                          <option value="multifilar">Multifilar</option>
                        </select>
                      </div>
                    </div>

                    {/* Filtros rápidos de acervo oficial das concessionárias */}
                    <div className="flex flex-wrap items-center gap-2 border-t border-[var(--border)] pt-3">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                        Acervo Oficial:
                      </span>
                      <button
                        id="btn-lib-filter-official-all"
                        type="button"
                        onClick={() => setDiagOfficialFilter("ALL")}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                          diagOfficialFilter === "ALL"
                            ? "bg-[var(--navy-950)] text-[var(--surface)]"
                            : "border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:border-[var(--line)]",
                        )}
                      >
                        Todas ({concessionarias.length})
                      </button>
                      <button
                        id="btn-lib-filter-modelo-norma"
                        type="button"
                        aria-pressed={diagOfficialFilter === "modelo_norma"}
                        onClick={() => setDiagOfficialFilter((prev) =>
                          prev === "modelo_norma" ? "ALL" : "modelo_norma",
                        )}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold cursor-pointer",
                          diagOfficialFilter === "modelo_norma"
                            ? "bg-[var(--navy-950)] text-[var(--surface)]"
                            : "border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:bg-[var(--surface-subtle)]",
                        )}
                      >
                        <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                        Modelo Norma ({concessionarias.filter((c) => c.modelo_norma).length})
                      </button>
                      <button
                        id="btn-lib-filter-official-docs"
                        type="button"
                        onClick={() =>
                          setDiagOfficialFilter((prev) =>
                            prev === "with_official" ? "ALL" : "with_official",
                          )
                        }
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                          diagOfficialFilter === "with_official"
                            ? "bg-[var(--success-text)] text-[var(--surface)] "
                            : "border border-[var(--success-border)] bg-[var(--success-bg)]/70 text-[var(--success-text)] hover:bg-[var(--success-bg)]",
                        )}
                      >
                        <FileCheck2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Com Modelo / Norma Oficial ({utilitiesWithOfficialCount})
                      </button>
                      <button
                        id="btn-lib-filter-direct-templates"
                        type="button"
                        onClick={() =>
                          setDiagOfficialFilter((prev) =>
                            prev === "direct_template" ? "ALL" : "direct_template",
                          )
                        }
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                          diagOfficialFilter === "direct_template"
                            ? "bg-[var(--amber-700)] text-[var(--surface)] "
                            : "border border-[var(--amber-border)] bg-[var(--amber-bg)]/80 text-[var(--warning-text)] hover:bg-[var(--amber-bg)]",
                        )}
                      >
                        <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                        Prancha / Template Direto ({utilitiesWithDirectTemplateCount})
                      </button>
                    </div>
                  </CardContent>
                </Card>

                {filteredConcessionarias.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-[var(--line)] bg-[var(--surface)] px-6 py-10 text-center text-sm text-[var(--ink-muted)]">
                    {concessionarias.length ? (
                      <>
                        <p>Nenhuma concessionária encontrada para os filtros selecionados.</p>
                        <Button type="button" variant="outline" className="mt-3" onClick={() => {
                          setDiagSearch("");
                          setDiagUf("ALL");
                          setDiagGroup("ALL");
                          setDiagOfficialFilter("ALL");
                          setDiagTypeFilter("ALL");
                        }}>Limpar filtros</Button>
                      </>
                    ) : (
                      <>
                        <p>Nenhuma concessionária disponível no momento.</p>
                        <Button type="button" variant="outline" className="mt-3" onClick={retryLoad}>Atualizar biblioteca</Button>
                      </>
                    )}
                  </div>
                ) : (
                  <>
                    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                      {visibleConcessionarias.map((util) => {
                        const utilModels = modelsByUtility.get(util.utility_key) || [];
                        const officialDocs = util.official_documents || [];
                        const book = util.modelo_norma;
                        const bookUrl = book && resolveAssetUrl(
                          `/api/v1/concessionarias/diagram-library/modelo-norma?utility=${encodeURIComponent(util.utility_key)}`,
                        );
                        const hasDirectTemplate = officialDocs.some(
                          (d) =>
                            d.doc_type === "diagram_template" ||
                            (d.doc_type === "project_model" && d.file_format !== "PORTAL"),
                        );
                        const isDocsExpanded = Boolean(expandedOfficialDocs[util.utility_key]);
                        const visibleOfficialDocs = isDocsExpanded
                          ? officialDocs
                          : officialDocs.slice(0, 2);

                        const activeModes: UnifilarMode[] =
                          diagTypeFilter === "ALL"
                            ? ["simplified", "complete", "multifilar"]
                            : [diagTypeFilter];
                        const primaryMode = activeModes[0] || "complete";
                        const primaryNote =
                          utilModels.find((m) => m.diagram_type === primaryMode)
                            ?.utility_specific_notes || util.norm_title;
                        const dlKey = `${util.utility_key}:${primaryMode}`;

                        return (
                          <div
                            key={util.utility_key}
                            className="flex flex-col justify-between rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 transition-colors hover:border-[var(--line)]"
                          >
                            <div className="space-y-2.5">
                              <div className="flex items-start justify-between gap-2">
                                <div className="min-w-0">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <h3 className="font-sans text-sm sm:text-base font-extrabold text-[var(--ink)]">
                                      {util.short_name}
                                    </h3>
                                    {util.states.map((st) => (
                                      <span
                                        key={st}
                                        className="rounded bg-[var(--surface-subtle)] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[var(--ink)]"
                                      >
                                        {st}
                                      </span>
                                    ))}
                                    {officialDocs.length > 0 && (
                                      <Badge variant="emerald" className="text-[10px]">
                                        <FileCheck2 className="h-3 w-3" aria-hidden="true" />
                                        {hasDirectTemplate ? "Template Oficial" : "Norma Oficial"}
                                      </Badge>
                                    )}
                                    {util.requires_visible_ac_disconnect && (
                                      <Badge variant="amber" className="text-[10px]">
                                        Exige DSV CA
                                      </Badge>
                                    )}
                                  </div>
                                  <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
                                    {util.group_name} ·{" "}
                                    <span className="font-mono font-semibold text-[var(--ink)]">
                                      {util.norm_code}
                                    </span>
                                  </p>
                                </div>

                                {util.portal_url && (
                                  <a
                                    href={util.portal_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink-muted)] hover:text-[var(--ink)]"
                                  >
                                    Portal GD
                                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                  </a>
                                )}
                              </div>

                              <p className="line-clamp-2 text-xs leading-relaxed text-[var(--ink-muted)]">
                                {primaryNote}
                              </p>

                              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-[var(--ink-muted)]">
                                <span>
                                  Carimbo: <strong className="text-[var(--ink)]">{util.stamp_layout}</strong>
                                </span>
                                <span>
                                  Folha padrão: <strong className="font-mono text-[var(--ink)]">{util.default_sheet}</strong>
                                </span>
                              </div>

                              {book && bookUrl && (
                                <section
                                  aria-label={`Modelo Norma de ${util.display_name}`}
                                  className="rounded-[var(--radius-sheet)] border border-[var(--amber-border)] bg-[var(--amber-bg)]/45 p-3 text-xs text-[var(--ink)]"
                                >
                                  <div className="flex flex-wrap items-center justify-between gap-2">
                                    <h4 className="flex items-center gap-1.5 font-bold text-[var(--ink)]">
                                      <BookOpen className="h-4 w-4 text-[var(--amber-700)]" aria-hidden="true" /> Modelo Norma
                                    </h4>
                                    <span className="font-mono text-[11px] text-[var(--ink-muted)]">PDF · {book.pages} páginas</span>
                                  </div>
                                  <p className="mt-1.5 leading-relaxed text-[var(--ink-muted)]">
                                    {book.description}
                                  </p>
                                  <div className="mt-2 flex flex-wrap items-center gap-3">
                                    <a href={bookUrl} target="_blank" rel="noopener noreferrer"
                                      className="app-focus-dark inline-flex min-h-9 items-center gap-1 rounded-[var(--radius-control)] bg-[var(--navy-950)] px-3 py-1.5 font-semibold text-[var(--surface)] transition-colors hover:bg-[var(--navy-800)]">
                                      <Eye className="h-3.5 w-3.5" aria-hidden="true" /> Ver recortes
                                    </a>
                                    <a href={`${bookUrl}&download=true`} download={book.filename}
                                      className="app-focus inline-flex min-h-9 items-center gap-1 rounded-[var(--radius-stamp)] px-1 py-1.5 font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] underline-offset-4 hover:text-[var(--amber-700)]">
                                      <Download className="h-3.5 w-3.5" aria-hidden="true" /> Baixar PDF
                                    </a>
                                  </div>
                                </section>
                              )}

                              {/* Documentos e modelos oficiais publicados pela concessionária */}
                              {officialDocs.length > 0 && (
                                <div className="rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)]/40 p-2.5 space-y-1.5">
                                  <div className="flex items-center justify-between gap-2">
                                    <span className="text-[10px] font-bold uppercase tracking-wider text-[var(--success-text)]">
                                      Disponibilizado pela Concessionária ({officialDocs.length})
                                    </span>
                                    {officialDocs.length > 2 && (
                                      <button
                                        type="button"
                                        onClick={() =>
                                          setExpandedOfficialDocs((prev) => ({
                                            ...prev,
                                            [util.utility_key]: !isDocsExpanded,
                                          }))
                                        }
                                        className="text-[10px] font-bold text-[var(--success-text)] hover:underline cursor-pointer"
                                      >
                                        {isDocsExpanded
                                          ? "Recolher"
                                          : `+${officialDocs.length - 2} docs`}
                                      </button>
                                    )}
                                  </div>

                                  <div className="space-y-1.5">
                                    {visibleOfficialDocs.map((doc) => (
                                      <a
                                        key={doc.doc_id}
                                        href={doc.url}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        title={`${doc.title} — ${doc.includes_drawings}`}
                                        className="flex items-center justify-between gap-2 rounded-lg border border-[var(--success-border)] bg-[var(--surface)] px-2.5 py-1.5 transition-colors hover:border-[var(--success)] hover:bg-[var(--success-bg)]/30"
                                      >
                                        <div className="min-w-0 flex-1">
                                          <div className="flex items-center gap-1.5">
                                            <span
                                              className={cn(
                                                "shrink-0 rounded px-1.5 py-0.5 font-mono text-[9px] font-bold",
                                                doc.doc_type === "diagram_template"
                                                  ? "bg-[var(--amber-bg)] text-[var(--warning-text)]"
                                                  : "bg-[var(--success-bg)] text-[var(--success-text)]",
                                              )}
                                            >
                                              {doc.file_format}
                                            </span>
                                            <span className="truncate text-[11px] font-bold text-[var(--ink)]">
                                              {doc.title}
                                            </span>
                                          </div>
                                          <p className="mt-0.5 truncate text-[10px] text-[var(--ink-muted)]">
                                            {doc.includes_drawings}
                                          </p>
                                        </div>
                                        <span className="inline-flex shrink-0 items-center gap-1 text-[10px] font-bold text-[var(--success-text)]">
                                          Abrir
                                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                        </span>
                                      </a>
                                    ))}
                                  </div>
                                </div>
                              )}
                            </div>

                            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-3">
                              <div className="flex flex-wrap items-center gap-1.5">
                                {activeModes.map((mode) => (
                                  <button
                                    key={mode}
                                    type="button"
                                    onClick={() =>
                                      setDiagramModalTarget({
                                        utilityKey: util.utility_key,
                                        utilityName: util.short_name,
                                        initialMode: mode,
                                        initialSheet: mode === "multifilar" ? "A3" : util.default_sheet,
                                        isUniversal: false,
                                        officialDocuments: officialDocs,
                                      })
                                    }
                                    className="inline-flex items-center gap-1 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1.5 text-[11px] font-bold text-[var(--ink)] hover:border-[var(--navy-950)] hover:bg-[var(--surface-subtle)] transition-colors cursor-pointer"
                                  >
                                    <Eye className="h-3 w-3 text-[var(--amber-700)]" aria-hidden="true" />
                                    {mode === "simplified"
                                      ? "Simplificado"
                                      : mode === "complete"
                                        ? "Unifilar Completo"
                                        : "Multifilar"}
                                  </button>
                                ))}
                              </div>

                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                className="h-8 text-xs"
                                title="Download .DXF editável disponível em projetos pagos ou com concessão DXF"
                                disabled={downloadingDxfKey === dlKey}
                                onClick={() =>
                                  handleDownloadDxfQuick(
                                    util.utility_key,
                                    primaryMode,
                                    primaryMode === "multifilar" ? "A3" : util.default_sheet,
                                  )
                                }
                              >
                                {downloadingDxfKey === dlKey ? (
                                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                                ) : (
                                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                                )}
                                Baixar .DXF
                              </Button>
                            </div>
                          </div>
                        );
                      })}
                    </div>

                    {!isUtilityFilterActive && filteredConcessionarias.length > 12 && (
                      <div className="flex justify-center pt-1">
                        <Button
                          id="btn-lib-toggle-all-utilities"
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => setShowAllUtilities((v) => !v)}
                        >
                          {showAllUtilities
                            ? "Mostrar menos concessionárias"
                            : `Mostrar todas as ${filteredConcessionarias.length} concessionárias`}
                        </Button>
                      </div>
                    )}
                  </>
                )}
              </section>

              {/* Base Normativa ABNT & ANEEL */}
              {diagramLibrary && diagramLibrary.abnt_reference_standards.length > 0 && (
                <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
                  <div className="mb-3 flex items-center gap-2">
                    <BookOpen className="h-4 w-4 text-[var(--amber-700)]" aria-hidden="true" />
                    <h3 className="font-sans text-sm font-extrabold uppercase tracking-wider text-[var(--ink)]">
                      Normas Técnicas ABNT & ANEEL Aplicadas nos Modelos
                    </h3>
                  </div>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
                    {diagramLibrary.abnt_reference_standards.map((std) => (
                      <div
                        key={std.code}
                        className="rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-3.5"
                      >
                        <p className="font-mono text-xs font-bold text-[var(--ink)]">{std.code}</p>
                        <p className="mt-0.5 text-xs font-semibold text-[var(--ink)]">{std.title}</p>
                        <p className="mt-1 text-[11px] leading-relaxed text-[var(--ink-muted)]">
                          {std.scope}
                        </p>
                      </div>
                    ))}
                  </div>
                </section>
              )}
            </div>
          )}

          {/* ==================== ABA 3: DOCUMENTOS INMETRO ==================== */}
          {activeTab === "inmetro" && (
            <div className="space-y-4">
              <Card className="border-[var(--border)]">
                <CardContent className="space-y-3 p-4 sm:p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h2 className="font-sans text-base font-extrabold text-[var(--ink)]">
                        Documentação e Registros INMETRO ({filteredInmetroDocs.length})
                      </h2>
                      <p className="text-xs text-[var(--ink-muted)]">
                        Consulte os registros e os documentos anexados. As referências do catálogo não comprovam registro.
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
                    <div className="relative md:col-span-5">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-muted)]" aria-hidden="true" />
                      <Input
                        id="input-lib-inmetro-search"
                        type="search"
                        aria-label="Pesquisar registro INMETRO, fabricante ou modelo"
                        autoComplete="off"
                        autoCapitalize="none"
                        spellCheck={false}
                        value={inmetroSearch}
                        onChange={(e) => setInmetroSearch(e.target.value)}
                        placeholder="Pesquisar nº registro INMETRO, fabricante ou modelo..."
                        className="pl-9"
                      />
                    </div>

                    <div className="md:col-span-2">
                      <select
                        aria-label="Filtrar categoria INMETRO"
                        value={inmetroCategory}
                        onChange={(e) =>
                          setInmetroCategory(e.target.value as "ALL" | "module" | "inverter")
                        }
                        className="h-9 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 text-xs font-semibold text-[var(--ink)] focus:outline-none focus:ring-2 focus:ring-[var(--amber-500)]/40"
                      >
                        <option value="ALL">Todas categorias</option>
                        <option value="module">Módulos FV</option>
                        <option value="inverter">Inversores</option>
                      </select>
                    </div>

                    <div className="md:col-span-3">
                      <select
                        aria-label="Filtrar fornecedor INMETRO"
                        value={inmetroSupplier}
                        onChange={(e) => setInmetroSupplier(e.target.value)}
                        className="h-9 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 text-xs font-semibold text-[var(--ink)] focus:outline-none focus:ring-2 focus:ring-[var(--amber-500)]/40"
                      >
                        <option value="ALL">Todos os fornecedores</option>
                        {customDocs.length > 0 && (
                          <option value={CUSTOM_SUPPLIER_KEY}>Meus Cadastros</option>
                        )}
                        {suppliers.map((sup) => (
                          <option key={sup.name} value={sup.name}>
                            {sup.name}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="md:col-span-2">
                      <select
                        aria-label="Filtrar origem INMETRO"
                        value={inmetroSource}
                        onChange={(e) =>
                          setInmetroSource(e.target.value as "ALL" | "catalog" | "custom")
                        }
                        className="h-9 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 text-xs font-semibold text-[var(--ink)] focus:outline-none focus:ring-2 focus:ring-[var(--amber-500)]/40"
                      >
                        <option value="ALL">Todas origens</option>
                        <option value="catalog">Catálogo Oficial</option>
                        <option value="custom">Meus Uploads</option>
                      </select>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <div className="overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface)]">
                {filteredInmetroDocs.length === 0 ? (
                  <div className="px-6 py-12 text-center text-sm text-[var(--ink-muted)]">
                    {equipmentDocs.length ? (
                      <>
                        <p>Nenhum documento INMETRO encontrado para os filtros informados.</p>
                        <Button type="button" variant="outline" className="mt-3" onClick={() => {
                          setInmetroSearch("");
                          setInmetroSupplier("ALL");
                          setInmetroCategory("ALL");
                          setInmetroSource("ALL");
                        }}>Limpar filtros</Button>
                      </>
                    ) : (
                      <>
                        <p>Nenhum registro INMETRO disponível no momento.</p>
                        <Button type="button" variant="outline" className="mt-3" onClick={retryLoad}>Atualizar biblioteca</Button>
                      </>
                    )}
                  </div>
                ) : (
                  <div className="divide-y divide-[var(--border)]">
                    {filteredInmetroDocs.map((doc) => {
                      const inmetroHref = resolveAssetUrl(doc.inmetro_url);
                      const isCustom = Boolean(doc.integrador_id);
                      return (
                        <div
                          key={doc.id}
                          className="flex flex-col gap-3 px-4 py-3.5 sm:px-5 lg:flex-row lg:items-center lg:justify-between hover:bg-[var(--surface-subtle)]/70 transition-colors"
                        >
                          <div className="min-w-0 flex-1 space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={cn(
                                  "inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[10px] font-bold uppercase",
                                  doc.category === "module"
                                    ? "bg-[var(--amber-bg)] text-[var(--amber-700)]"
                                    : "bg-[var(--surface-subtle)] text-[var(--navy-800)]",
                                )}
                              >
                                {doc.category === "module" ? "Módulo FV" : "Inversor"}
                              </span>
                              <span className="font-mono text-xs font-bold text-[var(--ink)]">
                                {doc.power_label}
                              </span>
                              {isCustom && (
                                <Badge variant="amber" className="text-[10px]">
                                  Upload Próprio
                                </Badge>
                              )}
                              {inmetroHref ? (
                                <Badge variant="emerald" className="text-[10px]">
                                  <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                                  {inmetroLabel(doc.inmetro_url)}
                                </Badge>
                              ) : (
                                <Badge variant="outline" className="text-[10px] text-[var(--ink-muted)]">
                                  Sem PDF anexado
                                </Badge>
                              )}
                            </div>

                            <p className="text-sm font-bold text-[var(--ink)]">
                              {doc.brand} — {doc.model_name}
                            </p>

                            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[var(--ink-muted)]">
                              <span className="font-mono font-semibold text-[var(--success-text)]">
                                {doc.inmetro_registry || "Número de registro não informado"}
                              </span>
                              {doc.suppliers_json && doc.suppliers_json.length > 0 && (
                                <span className="truncate">
                                  · {doc.suppliers_json.slice(0, 3).join(", ")}
                                  {doc.suppliers_json.length > 3
                                    ? ` +${doc.suppliers_json.length - 3}`
                                    : ""}
                                </span>
                              )}
                            </div>
                          </div>

                          <div className="flex flex-wrap items-center gap-2 shrink-0">
                            <Button
                              type="button"
                              variant="navy"
                              size="sm"
                              className="h-8 text-xs"
                              disabled={!doc.inmetro_url}
                              onClick={() => openEquipmentPreview(doc, "inmetro")}
                            >
                              <ShieldCheck className="h-3.5 w-3.5 text-[var(--success-border)]" aria-hidden="true" />
                              Ver INMETRO
                            </Button>

                            {inmetroHref && (
                              <Button asChild variant="outline" size="sm" className="h-8 text-xs">
                                <a href={inmetroHref} download>
                                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                                  Baixar PDF
                                </a>
                              </Button>
                            )}

                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              className="h-8 text-xs"
                              disabled={!doc.datasheet_url}
                              onClick={() => openEquipmentPreview(doc, "datasheet")}
                            >
                              <FileText className="h-3.5 w-3.5 text-[var(--amber-700)]" aria-hidden="true" />
                              Datasheet
                            </Button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ==================== ABA 2: NORMAS & CONCESSIONÁRIAS ==================== */}
          {activeTab === "normas" && (
            <NormasConcessionariasTab
              data={normasData}
              onRefresh={reloadNormasOnly}
            />
          )}
        </>
      )}

      {/* Modal de Cadastro de Equipamento (acionado pelo botão superior direito + Cadastrar Equipamento) */}
      <Dialog
        open={registerModalOpen}
        onOpenChange={setRegisterModalOpen}
        labelledBy="register-equipment-modal-title"
        className="w-[min(1024px,95vw)] max-h-[92dvh] p-0"
      >
        <div
          id="modal-register-equipment"
          className="flex min-h-0 flex-1 flex-col overflow-hidden bg-[var(--surface-subtle)]"
        >
          <div className="flex items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--navy-950)] px-5 py-3.5 text-[var(--surface)]">
            <div>
              <p className="font-mono text-[10px] font-bold uppercase tracking-widest text-[var(--amber-500)]">
                Acervo da Integradora
              </p>
              <h2
                id="register-equipment-modal-title"
                className="font-sans text-base font-extrabold"
              >
                Cadastrar Novo Módulo FV ou Inversor
              </h2>
            </div>
            <button
              type="button"
              onClick={() => setRegisterModalOpen(false)}
              aria-label="Fechar cadastro de equipamento"
              className="app-focus-dark -mr-1.5 flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-[var(--radius-pill)] bg-[var(--surface)]/10 text-[var(--surface)]/85 transition-colors hover:bg-[var(--surface)]/20 hover:text-[var(--surface)]"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-4 sm:p-5">
            <RegisterEquipmentForm
              suppliers={suppliers}
              customDocs={customDocs}
              onCreated={async () => {
                await reloadEquipmentOnly();
              }}
              onDeleted={async (docId) => {
                setEquipmentDocs((prev) => prev.filter((item) => item.id !== docId));
              }}
              onPreviewDoc={openEquipmentPreview}
              onGoToDatasheets={() => {
                setRegisterModalOpen(false);
                setSelectedSupplier(CUSTOM_SUPPLIER_KEY);
                setActiveTab("datasheets");
              }}
            />
          </div>
        </div>
      </Dialog>

      {/* Modal de visualização de Datasheet / Certificado INMETRO */}
      <DatasheetPreviewModal
        target={pdfModal?.target ?? null}
        initialDoc={pdfModal?.initialDoc ?? "datasheet"}
        onClose={() => setPdfModal(null)}
      />

      {/* Modal de pré-visualização vetorial SVG e download .DXF de Modelos de Diagramas */}
      <DiagramTemplatePreviewModal
        target={diagramModalTarget}
        onClose={() => setDiagramModalTarget(null)}
      />
    </div>
  );
}
