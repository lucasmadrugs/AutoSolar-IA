"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  Boxes,
  Building2,
  CheckCircle2,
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
import { Input } from "@/components/ui/input";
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
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncFeedback, setSyncFeedback] = useState<string | null>(null);

  // Filtros — Aba 1: Datasheets por Fornecedor
  const [selectedSupplier, setSelectedSupplier] = useState<string>("ALL");
  const [dsCategory, setDsCategory] = useState<"ALL" | "module" | "inverter">("ALL");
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
        if (
          requestedTab === "kits" ||
          requestedTab === "normas" ||
          requestedTab === "diagrams" ||
          requestedTab === "inmetro" ||
          requestedTab === "datasheets"
        ) {
          setActiveTab(requestedTab);
        }
        setErrorMsg(null);
      })
      .catch((err) => {
        if (!active) return;
        setErrorMsg(
          err instanceof Error
            ? err.message
            : "Não foi possível carregar os acervos da Biblioteca Técnica.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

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
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao sincronizar fornecedores.");
    } finally {
      setSyncing(false);
    }
  };

  const handleDeleteCustomEquipment = async (docId: string) => {
    setDeletingDocId(docId);
    try {
      await deleteEquipmentDocument(docId);
      setEquipmentDocs((prev) => prev.filter((item) => item.id !== docId));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao excluir equipamento.");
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
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Falha ao baixar modelo .DXF.");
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

  return (
    <div className="space-y-6">
      {/* Cabeçalho da Biblioteca */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#B45309]">
            Acervo Técnico & Homologação
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[#11182B]">
            Biblioteca Técnica
          </h1>
          <p className="max-w-2xl text-sm text-[#475569]">
            Datasheets separados por fornecedor, normas e modelos das 66 concessionárias, diagramas ABNT e documentação INMETRO.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <Button
            id="btn-library-sync"
            type="button"
            variant="outline"
            size="sm"
            onClick={handleSyncCatalog}
            disabled={syncing || loading}
          >
            {syncing ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <RefreshCw className="h-4 w-4" />
            )}
            Sincronizar Fornecedores
          </Button>
          <Button
            id="btn-library-open-register"
            type="button"
            variant="default"
            size="sm"
            onClick={() => setRegisterModalOpen(true)}
            className="font-bold shadow-xs"
          >
            <PlusCircle className="h-4 w-4" />
            Cadastrar Equipamento
            {customDocs.length > 0 && (
              <span className="ml-0.5 rounded bg-[#11182B]/15 px-1.5 py-0.5 font-mono text-[10px]">
                {customDocs.length}
              </span>
            )}
          </Button>
        </div>
      </div>

      {/* Feedback de sincronização / erro */}
      {syncFeedback && (
        <div className="flex items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs sm:text-sm font-medium text-emerald-900">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
            {syncFeedback}
          </span>
          <button
            type="button"
            onClick={() => setSyncFeedback(null)}
            className="text-xs font-bold text-emerald-700 hover:underline cursor-pointer"
          >
            Fechar
          </button>
        </div>
      )}

      {errorMsg && (
        <div className="flex items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs sm:text-sm font-medium text-rose-800">
          <span className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
            {errorMsg}
          </span>
          <button
            type="button"
            onClick={() => setErrorMsg(null)}
            className="text-xs font-bold text-rose-700 hover:underline cursor-pointer"
          >
            Fechar
          </button>
        </div>
      )}

      {/* KPIs compactos do acervo (incluindo cobertura normativa) */}
      <div className="grid grid-cols-2 gap-3.5 md:grid-cols-3 lg:grid-cols-5">
        <div className="rounded-xl border border-[#E2E8F0] bg-white p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Datasheets &amp; Equip.
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-[#11182B]">
            {loading ? "—" : equipmentDocs.length}
          </p>
          <p className="mt-0.5 text-xs text-[#64748B]">
            {moduleCount} módulos · {inverterCount} inversores
          </p>
        </div>

        <button
          id="kpi-card-normas-modelos"
          type="button"
          onClick={() => setActiveTab("normas")}
          className={cn(
            "rounded-xl border bg-white p-4 text-left transition-all cursor-pointer",
            activeTab === "normas"
              ? "border-[#F5A114] ring-1 ring-[#F5A114]/40"
              : "border-[#E2E8F0] hover:border-[#CBD5E1]",
          )}
        >
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#B45309]">
            Normas &amp; Modelos
          </p>
          <div className="mt-1 flex items-baseline gap-1.5">
            <p className="font-display text-2xl font-extrabold text-[#11182B]">
              {loading ? "—" : (normasData?.kpis.total_documentos ?? 0)}
            </p>
            <span className="font-mono text-[11px] font-bold text-[#64748B]">
              · {normasData?.kpis.total_concessionarias ?? 66} conc.
            </span>
          </div>
          <p className="mt-0.5 text-[11px] text-[#64748B]">
            <span className="font-semibold text-emerald-700">
              {normasData?.kpis.arquivos_no_cofre ?? 0} no cofre
            </span>
            {" · "}
            <span className="font-semibold text-[#11182B]">
              {normasData?.kpis.verificados ?? 0} verif.
            </span>
            {" · "}
            <span className="font-semibold text-amber-700">
              {normasData?.kpis.pendentes_pdf ?? 0} pend.
            </span>
          </p>
        </button>

        <div className="rounded-xl border border-[#E2E8F0] bg-white p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Fornecedores BR
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-[#11182B]">
            {loading ? "—" : suppliers.length}
          </p>
          <p className="mt-0.5 text-xs text-[#64748B]">
            {customDocs.length > 0
              ? `+ ${customDocs.length} cadastro(s) próprio(s)`
              : "Catálogo sincronizado"}
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-white p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Modelos de Diagramas
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-[#11182B]">
            {loading ? "—" : (diagramLibrary?.total_models ?? 0) + (diagramLibrary?.universal_models?.length ?? 3)}
          </p>
          <p className="mt-0.5 text-xs text-[#64748B]">
            3 tipos × {(diagramLibrary?.total_utilities ?? 66) + 1} padrões · {utilitiesWithOfficialCount} c/ oficial
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-white p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Documentos INMETRO
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-[#047857]">
            {loading ? "—" : inmetroPdfCount}
          </p>
          <p className="mt-0.5 text-xs text-[#64748B]">
            Portaria INMETRO nº 140/2022
          </p>
        </div>
      </div>

      {/* Seções da biblioteca */}
      <div
        role="tablist"
        aria-label="Seções da Biblioteca Técnica"
        className="flex flex-wrap items-center gap-1.5 rounded-2xl border border-[#E2E8F0] bg-white p-1.5 shadow-xs"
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
            count: normasData?.kpis.total_concessionarias ?? 66,
          },
          {
            id: "diagrams" as const,
            domId: "tab-lib-diagrams",
            label: "Modelos de Diagramas",
            icon: Compass,
            count: (diagramLibrary?.total_utilities ?? 66) + 1,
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
                "inline-flex flex-auto items-center justify-center gap-1.5 rounded-xl px-2.5 py-2.5 text-xs font-bold whitespace-nowrap transition-all cursor-pointer",
                active
                  ? "bg-[#11182B] text-white shadow-xs"
                  : "text-[#475569] hover:bg-[#F8FAFC] hover:text-[#11182B]",
              )}
            >
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0",
                  active ? "text-[#F5A114]" : "text-[#64748B]",
                )}
              />
              <span>{tab.label}</span>
              {tab.count !== undefined && (
                <span
                  className={cn(
                    "rounded-md px-1.5 py-0.5 text-[10px] font-mono font-bold",
                    active ? "bg-white/15 text-white" : "bg-[#F1F5F9] text-[#475569]",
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
        <div className="flex min-h-[320px] flex-col items-center justify-center gap-3 rounded-2xl border border-[#E2E8F0] bg-white text-sm text-[#475569]">
          <Loader2 className="h-6 w-6 animate-spin text-[#F5A114]" />
          <span>Carregando datasheets, normas das 66 concessionárias, diagramas e registros INMETRO...</span>
        </div>
      ) : (
        <>
          {/* ==================== ABA 1: DATASHEETS POR FORNECEDOR ==================== */}
          {activeTab === "datasheets" && (
            <div className="space-y-5">
              {/* Barra de filtros + seletor de fornecedores */}
              <Card className="border-[#E2E8F0] shadow-xs">
                <CardContent className="space-y-4 p-4 sm:p-5">
                  <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                    <div className="relative flex-1 max-w-md">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#94A3B8]" />
                      <Input
                        id="input-lib-ds-search"
                        value={dsSearch}
                        onChange={(e) => setDsSearch(e.target.value)}
                        placeholder="Buscar por fabricante, modelo, potência ou INMETRO..."
                        className="pl-9"
                      />
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <div className="inline-flex rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-0.5 text-xs font-semibold">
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
                              "rounded-md px-3 py-1.5 transition-all cursor-pointer",
                              dsCategory === cat.id
                                ? "bg-white text-[#11182B] font-bold shadow-2xs"
                                : "text-[#64748B] hover:text-[#11182B]",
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
                          "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer",
                          dsPopularOnly
                            ? "border-[#F5A114] bg-[#FEF3C7] text-[#92400E]"
                            : "border-[#E2E8F0] bg-white text-[#475569] hover:border-[#CBD5E1]",
                        )}
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        Mais Usados
                      </button>

                      {selectedSupplier === "ALL" && !dsSearch.trim() && supplierGroups.length > 1 && (
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={handleToggleExpandAll}
                          className="text-xs text-[#475569]"
                        >
                          {expandAllOverride === true ? "Recolher grupos" : "Expandir todos"}
                        </Button>
                      )}
                    </div>
                  </div>

                  {/* Pills de Fornecedores */}
                  <div className="border-t border-[#F1F5F9] pt-3">
                    <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                      Filtrar por Fornecedor / Distribuidor
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      <button
                        id="pill-supplier-ALL"
                        type="button"
                        onClick={() => setSelectedSupplier("ALL")}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer",
                          selectedSupplier === "ALL"
                            ? "bg-[#11182B] text-white"
                            : "border border-[#E2E8F0] bg-[#F8FAFC] text-[#475569] hover:border-[#CBD5E1] hover:text-[#11182B]",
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
                            "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer",
                            selectedSupplier === CUSTOM_SUPPLIER_KEY
                              ? "bg-[#F5A114] text-[#11182B] font-bold"
                              : "border border-[#F5A114]/40 bg-[#FFFBEB] text-[#92400E] hover:bg-[#FEF3C7]",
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
                            onClick={() => setSelectedSupplier(sup.name)}
                            className={cn(
                              "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer",
                              active
                                ? "bg-[#11182B] text-white"
                                : "border border-[#E2E8F0] bg-white text-[#334155] hover:border-[#CBD5E1] hover:bg-[#F8FAFC]",
                            )}
                          >
                            <span>{sup.name}</span>
                            <span
                              className={cn(
                                "font-mono text-[10px]",
                                active ? "text-[#F5A114]" : "text-[#64748B]",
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
                <div className="rounded-2xl border border-dashed border-[#CBD5E1] bg-white px-6 py-12 text-center">
                  <FileText className="mx-auto h-8 w-8 text-[#94A3B8]" />
                  <p className="mt-2 text-sm font-bold text-[#11182B]">
                    Nenhum datasheet encontrado com os filtros atuais.
                  </p>
                  <p className="mt-1 text-xs text-[#64748B]">
                    Limpe a busca ou clique no botão Cadastrar Equipamento no topo para adicionar um novo módulo ou inversor.
                  </p>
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
                        className="overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-xs"
                      >
                        {/* Cabeçalho do fornecedor */}
                        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#F1F5F9] bg-[#F8FAFC] px-4 py-3.5 sm:px-5">
                          <button
                            type="button"
                            onClick={() => toggleSupplierGroup(group.key, isOpen)}
                            className="flex min-w-0 flex-1 items-center gap-3 text-left cursor-pointer"
                          >
                            <div
                              className={cn(
                                "flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border",
                                group.isCustomGroup
                                  ? "border-[#F5A114]/40 bg-[#FEF3C7] text-[#92400E]"
                                  : "border-[#E2E8F0] bg-white text-[#11182B]",
                              )}
                            >
                              <Building2 className="h-4 w-4" />
                            </div>
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <h2 className="font-display text-sm sm:text-base font-extrabold text-[#11182B]">
                                  {group.name}
                                </h2>
                                <Badge variant="outline" className="font-mono text-[10px]">
                                  {group.items.length} {group.items.length === 1 ? "item" : "itens"}
                                </Badge>
                                <span className="hidden sm:inline text-[11px] text-[#64748B]">
                                  {modsInGroup} módulos · {invsInGroup} inversores
                                </span>
                              </div>
                              <p className="truncate text-xs text-[#64748B]">{group.segment}</p>
                            </div>
                          </button>

                          <div className="flex items-center gap-2">
                            {group.website && (
                              <a
                                href={group.website}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#475569] hover:text-[#11182B] transition-colors"
                              >
                                <Globe className="h-3 w-3" />
                                Portal
                              </a>
                            )}
                            <button
                              type="button"
                              onClick={() => toggleSupplierGroup(group.key, isOpen)}
                              aria-label={isOpen ? "Recolher fornecedor" : "Expandir fornecedor"}
                              className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#E2E8F0] bg-white text-[#475569] hover:text-[#11182B] cursor-pointer"
                            >
                              {isOpen ? (
                                <ChevronUp className="h-4 w-4" />
                              ) : (
                                <ChevronDown className="h-4 w-4" />
                              )}
                            </button>
                          </div>
                        </div>

                        {/* Grade de equipamentos do fornecedor */}
                        {isOpen && (
                          <div className="grid grid-cols-1 gap-3.5 p-4 sm:p-5 md:grid-cols-2 xl:grid-cols-3">
                            {group.items.map((doc) => {
                              const isCustom = Boolean(doc.integrador_id);
                              return (
                                <div
                                  key={`${group.key}-${doc.id}`}
                                  className="flex flex-col justify-between rounded-xl border border-[#E2E8F0] bg-white p-4 transition-colors hover:border-[#CBD5E1]"
                                >
                                  <div className="space-y-2.5">
                                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                                      <div className="flex flex-wrap items-center gap-1.5">
                                        <span
                                          className={cn(
                                            "inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide",
                                            doc.category === "module"
                                              ? "bg-[#FEF3C7] text-[#92400E]"
                                              : "bg-[#E0F2FE] text-[#075985]",
                                          )}
                                        >
                                          {doc.category === "module" ? (
                                            <Sun className="h-3 w-3" />
                                          ) : (
                                            <Cpu className="h-3 w-3" />
                                          )}
                                          {getInverterTopologyLabel(doc)}
                                        </span>
                                        <span className="rounded-md bg-[#F1F5F9] px-2 py-0.5 font-mono text-[11px] font-bold text-[#11182B]">
                                          {doc.power_label}
                                        </span>
                                      </div>

                                      {doc.datasheet_source_type === "official_pdf" ? (
                                        <span className="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-700">
                                          <FileCheck2 className="h-3 w-3" />
                                          PDF Oficial
                                        </span>
                                      ) : isCustom ? (
                                        <span className="inline-flex items-center gap-1 text-[10px] font-bold text-[#B45309]">
                                          Upload Próprio
                                        </span>
                                      ) : (
                                        <span className="text-[10px] font-semibold text-[#64748B]">
                                          Ficha Técnica
                                        </span>
                                      )}
                                    </div>

                                    <div>
                                      <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                                        {doc.brand}
                                      </p>
                                      <h3 className="line-clamp-2 text-sm font-bold leading-snug text-[#0F172A]">
                                        {doc.model_name}
                                      </h3>
                                    </div>

                                    <p className="font-mono text-[11px] text-[#475569]">
                                      {getCompactSpecLine(doc)}
                                    </p>

                                    {doc.inmetro_registry && (
                                      <p className="truncate text-[11px] text-[#64748B]" title={doc.inmetro_registry}>
                                        INMETRO:{" "}
                                        <span className="font-mono text-[#334155]">
                                          {doc.inmetro_registry}
                                        </span>
                                      </p>
                                    )}
                                  </div>

                                  <div className="mt-4 flex items-center gap-2 border-t border-[#F1F5F9] pt-3">
                                    <Button
                                      type="button"
                                      variant="outline"
                                      size="sm"
                                      className="flex-1 text-xs h-8"
                                      disabled={!doc.datasheet_url}
                                      onClick={() => openEquipmentPreview(doc, "datasheet")}
                                    >
                                      <FileText className="h-3.5 w-3.5 text-[#D97706]" />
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
                                      <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
                                      INMETRO
                                    </Button>
                                    {isCustom && (
                                      <Button
                                        type="button"
                                        variant="outline"
                                        size="sm"
                                        className="h-8 w-8 p-0 text-rose-600 border-rose-200 hover:bg-rose-50"
                                        aria-label="Excluir equipamento cadastrado"
                                        disabled={deletingDocId === doc.id}
                                        onClick={() => handleDeleteCustomEquipment(doc.id)}
                                      >
                                        {deletingDocId === doc.id ? (
                                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                                        ) : (
                                          <Trash2 className="h-3.5 w-3.5" />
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
                className="overflow-hidden rounded-2xl border border-[#CBD5E1] bg-white shadow-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 bg-[#11182B] px-5 py-4 text-white">
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="amber" className="text-[10px] font-bold">
                        Padrão Nacional · 27 UFs
                      </Badge>
                      <span className="font-mono text-[11px] text-slate-300">
                        ABNT NBR 16690 · NBR 5410 · NBR 5444 / IEC 60617 · ANEEL REN 1.000
                      </span>
                    </div>
                    <h2 className="font-display text-lg font-extrabold tracking-tight text-white">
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
                    <Eye className="h-4 w-4" />
                    Abrir Prancha Universal
                  </Button>
                </div>

                <div className="grid grid-cols-1 gap-4 p-5 lg:grid-cols-3">
                  {universalModels.map((model) => {
                    const dlKey = `UNIVERSAL_ABNT:${model.diagram_type}`;
                    return (
                      <div
                        key={model.model_id}
                        className="flex flex-col justify-between rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4"
                      >
                        <div className="space-y-2.5">
                          <div className="flex items-center justify-between gap-2">
                            <Badge variant="navy" className="text-[10px]">
                              {model.diagram_type_label}
                            </Badge>
                            <span className="font-mono text-[11px] font-semibold text-[#64748B]">
                              Folha {model.sheet_format}
                            </span>
                          </div>
                          <h3 className="text-sm font-extrabold text-[#11182B]">
                            {model.title}
                          </h3>
                          <p className="text-xs leading-relaxed text-[#475569]">
                            {model.recommended_for}
                          </p>
                          <ul className="space-y-1 pt-1 text-[11px] text-[#475569]">
                            {model.required_elements.slice(0, 4).map((el, i) => (
                              <li key={i} className="flex items-start gap-1.5">
                                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#F5A114]" />
                                <span>{el}</span>
                              </li>
                            ))}
                          </ul>
                        </div>

                        <div className="mt-4 flex items-center gap-2 border-t border-[#E2E8F0] pt-3">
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
                            <Eye className="h-3.5 w-3.5" />
                            Visualizar Prancha
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            className="h-8 text-xs bg-white"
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
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Download className="h-3.5 w-3.5" />
                            )}
                            .DXF
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* Modelos por Concessionária (66 Concessionárias Brasileiras) */}
              <section className="space-y-4">
                <Card className="border-[#E2E8F0] shadow-xs">
                  <CardContent className="space-y-3.5 p-4 sm:p-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h2 className="font-display text-base font-extrabold text-[#11182B]">
                          Modelos das Concessionárias do Brasil ({filteredConcessionarias.length})
                        </h2>
                        <p className="text-xs text-[#64748B]">
                          Padrões vetoriais ABNT (Simplificado, Unifilar Completo e Multifilar) integrados aos modelos e normas oficiais publicados pelas distribuidoras.
                        </p>
                      </div>

                      {utilitiesWithOfficialCount > 0 && (
                        <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-[11px] font-bold text-emerald-800">
                          <FileCheck2 className="h-3.5 w-3.5 text-emerald-600" />
                          <span>
                            {utilitiesWithOfficialCount} concessionárias com docs oficiais ({officialDocsTotalCount} arquivos)
                          </span>
                        </div>
                      )}
                    </div>

                    <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
                      <div className="relative md:col-span-5">
                        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#94A3B8]" />
                        <Input
                          id="input-lib-diag-search"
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
                          className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white px-2.5 text-xs font-semibold text-[#0F172A] focus:outline-none focus:ring-2 focus:ring-[#F5A114]/40"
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
                          className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white px-2.5 text-xs font-semibold text-[#0F172A] focus:outline-none focus:ring-2 focus:ring-[#F5A114]/40"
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
                          className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white px-2.5 text-xs font-semibold text-[#0F172A] focus:outline-none focus:ring-2 focus:ring-[#F5A114]/40"
                        >
                          <option value="ALL">Todos os tipos</option>
                          <option value="simplified">Simplificado</option>
                          <option value="complete">Unifilar Completo</option>
                          <option value="multifilar">Multifilar</option>
                        </select>
                      </div>
                    </div>

                    {/* Filtros rápidos de acervo oficial das concessionárias */}
                    <div className="flex flex-wrap items-center gap-2 border-t border-[#F1F5F9] pt-3">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                        Acervo Oficial:
                      </span>
                      <button
                        id="btn-lib-filter-official-all"
                        type="button"
                        onClick={() => setDiagOfficialFilter("ALL")}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer",
                          diagOfficialFilter === "ALL"
                            ? "bg-[#11182B] text-white"
                            : "border border-[#E2E8F0] bg-[#F8FAFC] text-[#475569] hover:border-[#CBD5E1]",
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
                            ? "bg-[#0F172A] text-white"
                            : "border border-slate-200 bg-white text-slate-800 hover:bg-slate-50",
                        )}
                      >
                        <BookOpen className="h-3.5 w-3.5" />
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
                          "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer",
                          diagOfficialFilter === "with_official"
                            ? "bg-emerald-700 text-white shadow-2xs"
                            : "border border-emerald-200 bg-emerald-50/70 text-emerald-800 hover:bg-emerald-100/70",
                        )}
                      >
                        <FileCheck2 className="h-3.5 w-3.5" />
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
                          "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer",
                          diagOfficialFilter === "direct_template"
                            ? "bg-[#D97706] text-white shadow-2xs"
                            : "border border-amber-200 bg-amber-50/80 text-amber-900 hover:bg-amber-100/70",
                        )}
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        Prancha / Template Direto ({utilitiesWithDirectTemplateCount})
                      </button>
                    </div>
                  </CardContent>
                </Card>

                {filteredConcessionarias.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-[#CBD5E1] bg-white px-6 py-10 text-center text-sm text-[#64748B]">
                    Nenhuma concessionária encontrada para os filtros selecionados.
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
                            className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-white p-4 sm:p-5 transition-colors hover:border-[#CBD5E1]"
                          >
                            <div className="space-y-2.5">
                              <div className="flex items-start justify-between gap-2">
                                <div className="min-w-0">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <h3 className="font-display text-sm sm:text-base font-extrabold text-[#11182B]">
                                      {util.short_name}
                                    </h3>
                                    {util.states.map((st) => (
                                      <span
                                        key={st}
                                        className="rounded bg-[#F1F5F9] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[#334155]"
                                      >
                                        {st}
                                      </span>
                                    ))}
                                    {officialDocs.length > 0 && (
                                      <Badge variant="emerald" className="text-[10px]">
                                        <FileCheck2 className="h-3 w-3" />
                                        {hasDirectTemplate ? "Template Oficial" : "Norma Oficial"}
                                      </Badge>
                                    )}
                                    {util.requires_visible_ac_disconnect && (
                                      <Badge variant="amber" className="text-[10px]">
                                        Exige DSV CA
                                      </Badge>
                                    )}
                                  </div>
                                  <p className="mt-0.5 text-xs text-[#64748B]">
                                    {util.group_name} ·{" "}
                                    <span className="font-mono font-semibold text-[#334155]">
                                      {util.norm_code}
                                    </span>
                                  </p>
                                </div>

                                {util.portal_url && (
                                  <a
                                    href={util.portal_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-1 text-[11px] font-semibold text-[#475569] hover:text-[#11182B]"
                                  >
                                    Portal GD
                                    <ExternalLink className="h-3 w-3" />
                                  </a>
                                )}
                              </div>

                              <p className="line-clamp-2 text-xs leading-relaxed text-[#475569]">
                                {primaryNote}
                              </p>

                              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-[#64748B]">
                                <span>
                                  Carimbo: <strong className="text-[#334155]">{util.stamp_layout}</strong>
                                </span>
                                <span>
                                  Folha padrão: <strong className="font-mono text-[#334155]">{util.default_sheet}</strong>
                                </span>
                              </div>

                              {util.utility_key === "Energisa Borborema" && !book && (
                                <p className="rounded-lg bg-amber-50 p-3 text-xs text-amber-900">
                                  Modelo Universal. Falta confirmar com a distribuidora qual norma se aplica a Borborema.
                                </p>
                              )}
                              {book && bookUrl && (
                                <section
                                  aria-label={`Modelo Norma de ${util.display_name}`}
                                  className="rounded-xl border border-slate-200 border-l-4 border-l-[#F59E0B] bg-slate-50 p-3 text-xs text-slate-700"
                                >
                                  <div className="flex flex-wrap items-center justify-between gap-2">
                                    <h4 className="flex items-center gap-1.5 font-bold text-[#0F172A]">
                                      <BookOpen className="h-4 w-4" /> Modelo Norma
                                    </h4>
                                    <span>PDF · {book.pages} páginas</span>
                                  </div>
                                  <p className="mt-1.5 leading-relaxed">
                                    {book.description}
                                  </p>
                                  <div className="mt-2 flex flex-wrap items-center gap-3">
                                    <a href={bookUrl} target="_blank" rel="noopener noreferrer"
                                      className="inline-flex items-center gap-1 rounded-lg bg-[#0F172A] px-3 py-2 font-semibold text-white hover:bg-slate-700">
                                      <Eye className="h-3.5 w-3.5" /> Ver recortes
                                    </a>
                                    <a href={`${bookUrl}&download=true`} download={book.filename}
                                      className="inline-flex items-center gap-1 py-2 font-semibold text-[#0F172A] hover:underline">
                                      <Download className="h-3.5 w-3.5" /> Baixar PDF
                                    </a>
                                  </div>
                                </section>
                              )}

                              {/* Documentos e modelos oficiais publicados pela concessionária */}
                              {officialDocs.length > 0 && (
                                <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/40 p-2.5 space-y-1.5">
                                  <div className="flex items-center justify-between gap-2">
                                    <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-900">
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
                                        className="text-[10px] font-bold text-emerald-700 hover:underline cursor-pointer"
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
                                        className="flex items-center justify-between gap-2 rounded-lg border border-emerald-200/70 bg-white px-2.5 py-1.5 transition-colors hover:border-emerald-400 hover:bg-emerald-50/30"
                                      >
                                        <div className="min-w-0 flex-1">
                                          <div className="flex items-center gap-1.5">
                                            <span
                                              className={cn(
                                                "shrink-0 rounded px-1.5 py-0.5 font-mono text-[9px] font-bold",
                                                doc.doc_type === "diagram_template"
                                                  ? "bg-amber-100 text-amber-900"
                                                  : "bg-emerald-100 text-emerald-800",
                                              )}
                                            >
                                              {doc.file_format}
                                            </span>
                                            <span className="truncate text-[11px] font-bold text-[#11182B]">
                                              {doc.title}
                                            </span>
                                          </div>
                                          <p className="mt-0.5 truncate text-[10px] text-[#64748B]">
                                            {doc.includes_drawings}
                                          </p>
                                        </div>
                                        <span className="inline-flex shrink-0 items-center gap-1 text-[10px] font-bold text-emerald-700">
                                          Abrir
                                          <ExternalLink className="h-3 w-3" />
                                        </span>
                                      </a>
                                    ))}
                                  </div>
                                </div>
                              )}
                            </div>

                            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[#F1F5F9] pt-3">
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
                                    className="inline-flex items-center gap-1 rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-[11px] font-bold text-[#11182B] hover:border-[#11182B] hover:bg-[#F8FAFC] transition-colors cursor-pointer"
                                  >
                                    <Eye className="h-3 w-3 text-[#D97706]" />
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
                                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                                ) : (
                                  <Download className="h-3.5 w-3.5" />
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
                <section className="rounded-2xl border border-[#E2E8F0] bg-white p-5">
                  <div className="mb-3 flex items-center gap-2">
                    <BookOpen className="h-4 w-4 text-[#D97706]" />
                    <h3 className="font-display text-sm font-extrabold uppercase tracking-wider text-[#11182B]">
                      Normas Técnicas ABNT & ANEEL Aplicadas nos Modelos
                    </h3>
                  </div>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
                    {diagramLibrary.abnt_reference_standards.map((std) => (
                      <div
                        key={std.code}
                        className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5"
                      >
                        <p className="font-mono text-xs font-bold text-[#11182B]">{std.code}</p>
                        <p className="mt-0.5 text-xs font-semibold text-[#334155]">{std.title}</p>
                        <p className="mt-1 text-[11px] leading-relaxed text-[#64748B]">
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
              <Card className="border-[#E2E8F0] shadow-xs">
                <CardContent className="space-y-3 p-4 sm:p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h2 className="font-display text-base font-extrabold text-[#11182B]">
                        Documentação e Registros INMETRO ({filteredInmetroDocs.length})
                      </h2>
                      <p className="text-xs text-[#64748B]">
                        Certificados de conformidade PBE Fotovoltaico / Portaria INMETRO nº 140/2022 prontos para conferência e anexo no dossiê.
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
                    <div className="relative md:col-span-5">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#94A3B8]" />
                      <Input
                        id="input-lib-inmetro-search"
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
                        className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white px-2.5 text-xs font-semibold text-[#0F172A] focus:outline-none focus:ring-2 focus:ring-[#F5A114]/40"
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
                        className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white px-2.5 text-xs font-semibold text-[#0F172A] focus:outline-none focus:ring-2 focus:ring-[#F5A114]/40"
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
                        className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white px-2.5 text-xs font-semibold text-[#0F172A] focus:outline-none focus:ring-2 focus:ring-[#F5A114]/40"
                      >
                        <option value="ALL">Todas origens</option>
                        <option value="catalog">Catálogo Oficial</option>
                        <option value="custom">Meus Uploads</option>
                      </select>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <div className="overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-xs">
                {filteredInmetroDocs.length === 0 ? (
                  <div className="px-6 py-12 text-center text-sm text-[#64748B]">
                    Nenhum documento INMETRO encontrado para os filtros informados.
                  </div>
                ) : (
                  <div className="divide-y divide-[#E2E8F0]">
                    {filteredInmetroDocs.map((doc) => {
                      const inmetroHref = resolveAssetUrl(doc.inmetro_url);
                      const isCustom = Boolean(doc.integrador_id);
                      return (
                        <div
                          key={doc.id}
                          className="flex flex-col gap-3 px-4 py-3.5 sm:px-5 lg:flex-row lg:items-center lg:justify-between hover:bg-[#F8FAFC]/70 transition-colors"
                        >
                          <div className="min-w-0 flex-1 space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={cn(
                                  "inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[10px] font-bold uppercase",
                                  doc.category === "module"
                                    ? "bg-[#FEF3C7] text-[#92400E]"
                                    : "bg-[#E0F2FE] text-[#075985]",
                                )}
                              >
                                {doc.category === "module" ? "Módulo FV" : "Inversor"}
                              </span>
                              <span className="font-mono text-xs font-bold text-[#11182B]">
                                {doc.power_label}
                              </span>
                              {isCustom && (
                                <Badge variant="amber" className="text-[10px]">
                                  Upload Próprio
                                </Badge>
                              )}
                              {inmetroHref ? (
                                <Badge variant="emerald" className="text-[10px]">
                                  <ShieldCheck className="h-3 w-3" />
                                  Certificado PDF
                                </Badge>
                              ) : (
                                <Badge variant="outline" className="text-[10px] text-[#64748B]">
                                  Sem PDF anexado
                                </Badge>
                              )}
                            </div>

                            <p className="text-sm font-bold text-[#0F172A]">
                              {doc.brand} — {doc.model_name}
                            </p>

                            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[#64748B]">
                              <span className="font-mono font-semibold text-[#047857]">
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
                              <ShieldCheck className="h-3.5 w-3.5 text-[#34D399]" />
                              Ver INMETRO
                            </Button>

                            {inmetroHref && (
                              <Button asChild variant="outline" size="sm" className="h-8 text-xs">
                                <a href={inmetroHref} download>
                                  <Download className="h-3.5 w-3.5" />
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
                              <FileText className="h-3.5 w-3.5 text-[#D97706]" />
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
      {registerModalOpen && (
        <div
          id="modal-register-equipment"
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F172A]/60 p-4 backdrop-blur-[2px]"
          onClick={() => setRegisterModalOpen(false)}
        >
          <div
            className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-3 border-b border-[#E2E8F0] bg-[#11182B] px-5 py-3.5 text-white">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-widest text-[#F5A114]">
                  Acervo da Integradora
                </p>
                <h2 className="font-display text-base font-extrabold">
                  Cadastrar Novo Módulo FV ou Inversor
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setRegisterModalOpen(false)}
                aria-label="Fechar cadastro de equipamento"
                className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/10 text-slate-200 hover:bg-white/20 cursor-pointer"
              >
                <X className="h-4 w-4" />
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
        </div>
      )}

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
