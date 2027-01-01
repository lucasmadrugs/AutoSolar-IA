"use client";

import React, { useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  Eye,
  FileText,
  FileUp,
  Loader2,
  PlusCircle,
  ShieldCheck,
  Sun,
  Trash2,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { createEquipmentDocument, deleteEquipmentDocument } from "@/lib/api";
import type { EquipmentCategory, EquipmentDocument, SupplierInfo } from "@/lib/types";
import { cn } from "@/lib/utils";

interface RegisterEquipmentFormProps {
  suppliers: SupplierInfo[];
  customDocs: EquipmentDocument[];
  onCreated: (doc: EquipmentDocument) => Promise<void> | void;
  onDeleted: (docId: string) => Promise<void> | void;
  onPreviewDoc: (doc: EquipmentDocument, initialDoc: "datasheet" | "inmetro") => void;
  onGoToDatasheets: () => void;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function RegisterEquipmentForm({
  suppliers,
  customDocs,
  onCreated,
  onDeleted,
  onPreviewDoc,
  onGoToDatasheets,
}: RegisterEquipmentFormProps) {
  const [category, setCategory] = useState<EquipmentCategory>("module");
  const [brand, setBrand] = useState("");
  const [modelName, setModelName] = useState("");
  const [powerValue, setPowerValue] = useState("");
  const [inmetroRegistry, setInmetroRegistry] = useState("");
  const [selectedSuppliers, setSelectedSuppliers] = useState<string[]>([]);
  const [customSupplier, setCustomSupplier] = useState("");

  // Especificações opcionais de Módulo FV
  const [voc, setVoc] = useState("");
  const [vmpp, setVmpp] = useState("");
  const [isc, setIsc] = useState("");
  const [imp, setImp] = useState("");
  const [modEfficiency, setModEfficiency] = useState("");
  const [technology, setTechnology] = useState("N-Type TOPCon Bifacial");
  const [areaM2, setAreaM2] = useState("");

  // Especificações opcionais de Inversor
  const [inverterType, setInverterType] = useState<"string" | "micro" | "hybrid">("string");
  const [phase, setPhase] = useState("Monofásico/Bifásico 220V");
  const [mpptCount, setMpptCount] = useState("2");
  const [maxDcVoltage, setMaxDcVoltage] = useState("600");
  const [maxDcKwp, setMaxDcKwp] = useState("");
  const [invEfficiency, setInvEfficiency] = useState("98.0");

  // Arquivos PDF
  const [datasheetFile, setDatasheetFile] = useState<File | null>(null);
  const [inmetroFile, setInmetroFile] = useState<File | null>(null);
  const datasheetInputRef = useRef<HTMLInputElement | null>(null);
  const inmetroInputRef = useRef<HTMLInputElement | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [createdDoc, setCreatedDoc] = useState<EquipmentDocument | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const toggleSupplier = (name: string) => {
    setSelectedSuppliers((prev) =>
      prev.includes(name) ? prev.filter((item) => item !== name) : [...prev, name],
    );
  };

  const handleFilePick = (
    file: File | null | undefined,
    setter: (f: File | null) => void,
    fieldLabel: string,
  ) => {
    if (!file) {
      setter(null);
      return;
    }
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setErrorMsg(`O arquivo de ${fieldLabel} deve estar no formato PDF (.pdf).`);
      return;
    }
    setErrorMsg(null);
    setter(file);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setCreatedDoc(null);

    if (!brand.trim() || !modelName.trim() || !powerValue.trim()) {
      setErrorMsg("Preencha Fabricante, Modelo e Potência Nominal antes de salvar.");
      return;
    }

    const numericPower = Number(powerValue.replace(",", "."));
    if (!Number.isFinite(numericPower) || numericPower <= 0) {
      setErrorMsg("Informe uma potência numérica válida (ex.: 585 para módulos ou 5.0 para inversores).");
      return;
    }

    const formattedPowerLabel =
      category === "module"
        ? `${Math.round(numericPower)} Wp`
        : `${numericPower.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 2 })} kW`;

    const specsJson: Record<string, unknown> =
      category === "module"
        ? {
            power_wp: Math.round(numericPower),
            technology: technology.trim() || "Monocristalino",
            ...(voc ? { voc: Number(voc.replace(",", ".")), voc_v: Number(voc.replace(",", ".")) } : {}),
            ...(vmpp ? { vmpp: Number(vmpp.replace(",", ".")), vmpp_v: Number(vmpp.replace(",", ".")) } : {}),
            ...(isc ? { isc: Number(isc.replace(",", ".")), isc_a: Number(isc.replace(",", ".")) } : {}),
            ...(imp ? { imp: Number(imp.replace(",", ".")), imp_a: Number(imp.replace(",", ".")) } : {}),
            ...(modEfficiency ? { efficiency_pct: Number(modEfficiency.replace(",", ".")) } : {}),
            ...(areaM2 ? { area_m2: Number(areaM2.replace(",", ".")) } : {}),
          }
        : {
            power_kw: numericPower,
            inverter_type: inverterType,
            phase,
            voltage_v: phase.includes("380V") ? 380 : 220,
            mppt_count: Math.max(1, Number(mpptCount) || 2),
            max_dc_voltage_v: Math.max(60, Number(maxDcVoltage) || 600),
            ...(maxDcKwp ? { max_dc_kwp: Number(maxDcKwp.replace(",", ".")) } : {}),
            ...(invEfficiency ? { efficiency_pct: Number(invEfficiency.replace(",", ".")) } : {}),
          };

    const allSuppliers = [...selectedSuppliers];
    if (customSupplier.trim() && !allSuppliers.includes(customSupplier.trim())) {
      allSuppliers.push(customSupplier.trim());
    }

    setSubmitting(true);
    try {
      const saved = await createEquipmentDocument({
        category,
        brand: brand.trim(),
        model_name: modelName.trim(),
        power_label: formattedPowerLabel,
        inmetro_registry: inmetroRegistry.trim(),
        specs_json: specsJson,
        suppliers: allSuppliers,
        datasheet_file: datasheetFile,
        inmetro_file: inmetroFile,
      });

      setCreatedDoc(saved);
      await onCreated(saved);

      // Limpa o formulário para permitir novos cadastros imediatamente
      setBrand("");
      setModelName("");
      setPowerValue("");
      setInmetroRegistry("");
      setSelectedSuppliers([]);
      setCustomSupplier("");
      setVoc("");
      setVmpp("");
      setIsc("");
      setImp("");
      setModEfficiency("");
      setAreaM2("");
      setMaxDcKwp("");
      setDatasheetFile(null);
      setInmetroFile(null);
      if (datasheetInputRef.current) datasheetInputRef.current.value = "";
      if (inmetroInputRef.current) inmetroInputRef.current.value = "";
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao cadastrar equipamento.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (docId: string) => {
    setDeletingId(docId);
    setErrorMsg(null);
    try {
      await deleteEquipmentDocument(docId);
      await onDeleted(docId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Não foi possível excluir o equipamento.");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-6">
      {createdDoc && (
        <div
          id="library-register-success-banner"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)] px-4 py-3.5 text-sm text-[var(--success-text)]"
        >
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--success)]" aria-hidden="true" />
            <div>
              <p className="font-bold">
                Equipamento cadastrado na sua Biblioteca: {createdDoc.brand} {createdDoc.model_name}
              </p>
              <p className="text-xs text-[var(--success-text)]">
                Já disponível para dimensionamento nos projetos, visualização na aba Datasheets e inclusão automática no Dossiê.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {(createdDoc.datasheet_url || createdDoc.inmetro_url) && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="bg-[var(--surface)]"
                onClick={() =>
                  onPreviewDoc(createdDoc, createdDoc.datasheet_url ? "datasheet" : "inmetro")
                }
              >
                <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                Visualizar PDF
              </Button>
            )}
            <Button type="button" variant="default" size="sm" onClick={onGoToDatasheets}>
              Ver nos Datasheets
            </Button>
          </div>
        </div>
      )}

      {errorMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-[var(--danger-border)] bg-[var(--danger-bg)] px-4 py-3 text-sm font-medium text-[var(--danger-text)]">
          <AlertCircle className="h-4 w-4 shrink-0 text-[var(--danger)]" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}

      <form id="library-register-equipment-form" onSubmit={handleSubmit} className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Coluna esquerda: Identificação + Especificações Técnicas */}
        <div className="space-y-6 xl:col-span-7">
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-4">
              <CardTitle className="text-base font-bold text-[var(--ink)]">
                1. Tipo e Identificação do Equipamento
              </CardTitle>
              <p className="text-xs text-[var(--ink-muted)]">
                Equipamentos cadastrados ficam disponíveis exclusivamente para sua integradora em todos os projetos e dossiês.
              </p>
            </CardHeader>
            <CardContent className="space-y-5">
              {/* Seletor de categoria */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <button
                  id="btn-reg-category-module"
                  type="button"
                  onClick={() => setCategory("module")}
                  className={cn(
                    "flex items-center gap-3 rounded-xl border p-3.5 text-left transition-colors duration-[var(--duration-quick)] cursor-pointer",
                    category === "module"
                      ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                      : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--line)] hover:bg-[var(--surface-subtle)]",
                  )}
                >
                  <div
                    className={cn(
                      "flex h-10 w-10 shrink-0 items-center justify-center rounded-lg",
                      category === "module" ? "bg-[var(--amber-500)] text-[var(--ink)]" : "bg-[var(--amber-bg)] text-[var(--amber-700)]",
                    )}
                  >
                    <Sun className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div>
                    <p className="text-sm font-bold">Módulo Fotovoltaico</p>
                    <p
                      className={cn(
                        "text-[11px]",
                        category === "module" ? "text-[var(--surface)]/75" : "text-[var(--ink-muted)]",
                      )}
                    >
                      Painéis mono, bifacial, TOPCon, PERC
                    </p>
                  </div>
                </button>

                <button
                  id="btn-reg-category-inverter"
                  type="button"
                  onClick={() => setCategory("inverter")}
                  className={cn(
                    "flex items-center gap-3 rounded-xl border p-3.5 text-left transition-colors duration-[var(--duration-quick)] cursor-pointer",
                    category === "inverter"
                      ? "border-[var(--navy-950)] bg-[var(--navy-950)] text-[var(--surface)]"
                      : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--line)] hover:bg-[var(--surface-subtle)]",
                  )}
                >
                  <div
                    className={cn(
                      "flex h-10 w-10 shrink-0 items-center justify-center rounded-lg",
                      category === "inverter" ? "bg-[var(--amber-500)] text-[var(--ink)]" : "bg-[var(--surface-subtle)] text-[var(--navy-800)]",
                    )}
                  >
                    <Cpu className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div>
                    <p className="text-sm font-bold">Inversor / Micro / Híbrido</p>
                    <p
                      className={cn(
                        "text-[11px]",
                        category === "inverter" ? "text-[var(--surface)]/75" : "text-[var(--ink-muted)]",
                      )}
                    >
                      String On-Grid, MLPE ou Híbrido
                    </p>
                  </div>
                </button>
              </div>

              {/* Campos obrigatórios */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="reg-eq-brand" className="text-xs font-semibold text-[var(--ink)]">
                    Fabricante *
                  </Label>
                  <Input
                    id="reg-eq-brand"
                    required
                    value={brand}
                    onChange={(e) => setBrand(e.target.value)}
                    placeholder={category === "module" ? "Ex.: Jinko Solar, Canadian, Trina" : "Ex.: Growatt, Solis, Deye, WEG"}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-eq-power" className="text-xs font-semibold text-[var(--ink)]">
                    {category === "module" ? "Potência Nominal (Wp) *" : "Potência Nominal CA (kW) *"}
                  </Label>
                  <Input
                    id="reg-eq-power"
                    required
                    type="text"
                    inputMode="decimal"
                    value={powerValue}
                    onChange={(e) => setPowerValue(e.target.value)}
                    placeholder={category === "module" ? "Ex.: 585" : "Ex.: 5.0"}
                  />
                </div>

                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="reg-eq-model" className="text-xs font-semibold text-[var(--ink)]">
                    Modelo Completo *
                  </Label>
                  <Input
                    id="reg-eq-model"
                    required
                    value={modelName}
                    onChange={(e) => setModelName(e.target.value)}
                    placeholder={
                      category === "module"
                        ? "Ex.: Tiger Neo 585W N-Type Bifacial (JKM585N-72HL4-BDV)"
                        : "Ex.: MIN 5000TL-X (5,0 kW Bifásico 220V)"
                    }
                  />
                </div>

                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="reg-eq-inmetro" className="text-xs font-semibold text-[var(--ink)]">
                    Nº Registro INMETRO {category === "module" ? "(opcional)" : "(Portaria nº 140/2022)"}
                  </Label>
                  <Input
                    id="reg-eq-inmetro"
                    value={inmetroRegistry}
                    onChange={(e) => setInmetroRegistry(e.target.value)}
                    placeholder="Ex.: 008420/2024 — Portaria INMETRO 140/2022"
                  />
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Especificações Elétricas */}
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3">
              <CardTitle className="text-base font-bold text-[var(--ink)]">
                2. Especificações Técnicas (Opcional)
              </CardTitle>
              <p className="text-xs text-[var(--ink-muted)]">
                Usadas automaticamente no dimensionamento elétrico de strings, proteções e memorial descritivo.
              </p>
            </CardHeader>
            <CardContent>
              {category === "module" ? (
                <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3">
                  <div className="space-y-1">
                    <Label htmlFor="reg-mod-voc" className="text-xs text-[var(--ink-muted)]">Voc (V)</Label>
                    <Input
                      id="reg-mod-voc"
                      value={voc}
                      onChange={(e) => setVoc(e.target.value)}
                      placeholder="51.2"
                      inputMode="decimal"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="reg-mod-vmpp" className="text-xs text-[var(--ink-muted)]">Vmpp (V)</Label>
                    <Input
                      id="reg-mod-vmpp"
                      value={vmpp}
                      onChange={(e) => setVmpp(e.target.value)}
                      placeholder="42.8"
                      inputMode="decimal"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="reg-mod-isc" className="text-xs text-[var(--ink-muted)]">Isc (A)</Label>
                    <Input
                      id="reg-mod-isc"
                      value={isc}
                      onChange={(e) => setIsc(e.target.value)}
                      placeholder="14.5"
                      inputMode="decimal"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="reg-mod-imp" className="text-xs text-[var(--ink-muted)]">Imp (A)</Label>
                    <Input
                      id="reg-mod-imp"
                      value={imp}
                      onChange={(e) => setImp(e.target.value)}
                      placeholder="13.6"
                      inputMode="decimal"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="reg-mod-eff" className="text-xs text-[var(--ink-muted)]">Eficiência (%)</Label>
                    <Input
                      id="reg-mod-eff"
                      value={modEfficiency}
                      onChange={(e) => setModEfficiency(e.target.value)}
                      placeholder="22.6"
                      inputMode="decimal"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="reg-mod-area" className="text-xs text-[var(--ink-muted)]">Área (m²)</Label>
                    <Input
                      id="reg-mod-area"
                      value={areaM2}
                      onChange={(e) => setAreaM2(e.target.value)}
                      placeholder="2.58"
                      inputMode="decimal"
                    />
                  </div>
                  <div className="col-span-2 space-y-1 sm:col-span-3">
                    <Label htmlFor="reg-mod-tech" className="text-xs text-[var(--ink-muted)]">Tecnologia da Célula</Label>
                    <Input
                      id="reg-mod-tech"
                      value={technology}
                      onChange={(e) => setTechnology(e.target.value)}
                      placeholder="N-Type TOPCon Bifacial"
                    />
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3">
                  <div className="space-y-1">
                    <Label htmlFor="reg-inv-type" className="text-xs text-[var(--ink-muted)]">Topologia</Label>
                    <select
                      id="reg-inv-type"
                      value={inverterType}
                      onChange={(e) => setInverterType(e.target.value as "string" | "micro" | "hybrid")}
                      className="h-9 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 text-sm text-[var(--ink)] focus:outline-none focus:ring-2 focus:ring-[var(--amber-500)]/40"
                    >
                      <option value="string">String On-Grid</option>
                      <option value="micro">Microinversor MLPE</option>
                      <option value="hybrid">Híbrido (Baterias)</option>
                    </select>
                  </div>
                  <div className="col-span-2 space-y-1 sm:col-span-2">
                    <Label htmlFor="reg-inv-phase" className="text-xs text-[var(--ink-muted)]">Conexão / Fase CA</Label>
                    <select
                      id="reg-inv-phase"
                      value={phase}
                      onChange={(e) => setPhase(e.target.value)}
                      className="h-9 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 text-sm text-[var(--ink)] focus:outline-none focus:ring-2 focus:ring-[var(--amber-500)]/40"
                    >
                      <option value="Monofásico/Bifásico 220V">Monofásico / Bifásico 220V</option>
                      <option value="Monofásico 127V">Monofásico 127V</option>
                      <option value="Trifásico 220V">Trifásico 220V</option>
                      <option value="Trifásico 380V">Trifásico 380V</option>
                    </select>
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="reg-inv-mppt" className="text-xs text-[var(--ink-muted)]">Qtd. MPPT</Label>
                    <Input
                      id="reg-inv-mppt"
                      type="number"
                      min={1}
                      max={16}
                      value={mpptCount}
                      onChange={(e) => setMpptCount(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="reg-inv-maxdc" className="text-xs text-[var(--ink-muted)]">Tensão Máx. CC (V)</Label>
                    <Input
                      id="reg-inv-maxdc"
                      type="number"
                      value={maxDcVoltage}
                      onChange={(e) => setMaxDcVoltage(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="reg-inv-maxkwp" className="text-xs text-[var(--ink-muted)]">Máx. Entrada CC (kWp)</Label>
                    <Input
                      id="reg-inv-maxkwp"
                      value={maxDcKwp}
                      onChange={(e) => setMaxDcKwp(e.target.value)}
                      placeholder="7.5"
                      inputMode="decimal"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="reg-inv-eff" className="text-xs text-[var(--ink-muted)]">Eficiência (%)</Label>
                    <Input
                      id="reg-inv-eff"
                      value={invEfficiency}
                      onChange={(e) => setInvEfficiency(e.target.value)}
                      placeholder="98.0"
                      inputMode="decimal"
                    />
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Coluna direita: Fornecedores + Upload de PDFs (Datasheet e INMETRO) */}
        <div className="space-y-6 xl:col-span-5">
          {/* Upload de Documentos PDF */}
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3">
              <CardTitle className="text-base font-bold text-[var(--ink)]">
                3. Upload de Datasheet e Documentação INMETRO
              </CardTitle>
              <p className="text-xs text-[var(--ink-muted)]">
                Envie os arquivos em formato PDF. Eles ficam prontos para averiguação e são anexados automaticamente ao Dossiê.
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* Upload Datasheet PDF */}
              <div>
                <Label className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
                  Datasheet Técnico (PDF)
                </Label>
                <input
                  ref={datasheetInputRef}
                  id="input-lib-datasheet-pdf"
                  type="file"
                  accept="application/pdf,.pdf"
                  className="hidden"
                  onChange={(e) =>
                    handleFilePick(e.target.files?.[0], setDatasheetFile, "Datasheet")
                  }
                />
                {datasheetFile ? (
                  <div className="flex items-center justify-between gap-2 rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)]/70 px-3.5 py-3">
                    <div className="flex min-w-0 items-center gap-2.5">
                      <FileText className="h-5 w-5 shrink-0 text-[var(--success-text)]" aria-hidden="true" />
                      <div className="min-w-0">
                        <p className="truncate text-xs font-bold text-[var(--success-text)]">
                          {datasheetFile.name}
                        </p>
                        <p className="text-[11px] text-[var(--success-text)]">
                          {formatFileSize(datasheetFile.size)} · Pronto para envio
                        </p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setDatasheetFile(null);
                        if (datasheetInputRef.current) datasheetInputRef.current.value = "";
                      }}
                      className="rounded-lg p-1 text-[var(--success-text)] hover:bg-[var(--success-bg)] cursor-pointer"
                      aria-label="Remover arquivo datasheet"
                    >
                      <X className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => datasheetInputRef.current?.click()}
                    className="flex w-full items-center gap-3 rounded-xl border border-dashed border-[var(--line)] bg-[var(--surface-subtle)] px-4 py-4 text-left transition-colors hover:border-[var(--amber-500)] hover:bg-[var(--amber-bg)]/50 cursor-pointer"
                  >
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--ink-muted)]">
                      <FileUp className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="text-xs font-bold text-[var(--ink)]">
                        Selecionar PDF do Datasheet
                      </p>
                      <p className="text-[11px] text-[var(--ink-muted)]">
                        Formato aceito: .pdf (ficha técnica do fabricante)
                      </p>
                    </div>
                  </button>
                )}
              </div>

              {/* Upload Documentação INMETRO PDF */}
              <div>
                <Label className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
                  Documentação / Certificado INMETRO (PDF{category === "module" ? ", opcional" : ""})
                </Label>
                <input
                  ref={inmetroInputRef}
                  id="input-lib-inmetro-pdf"
                  type="file"
                  accept="application/pdf,.pdf"
                  className="hidden"
                  onChange={(e) =>
                    handleFilePick(e.target.files?.[0], setInmetroFile, "Documentação INMETRO")
                  }
                />
                {inmetroFile ? (
                  <div className="flex items-center justify-between gap-2 rounded-xl border border-[var(--success-border)] bg-[var(--success-bg)]/70 px-3.5 py-3">
                    <div className="flex min-w-0 items-center gap-2.5">
                      <ShieldCheck className="h-5 w-5 shrink-0 text-[var(--success-text)]" aria-hidden="true" />
                      <div className="min-w-0">
                        <p className="truncate text-xs font-bold text-[var(--success-text)]">
                          {inmetroFile.name}
                        </p>
                        <p className="text-[11px] text-[var(--success-text)]">
                          {formatFileSize(inmetroFile.size)} · Pronto para envio
                        </p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setInmetroFile(null);
                        if (inmetroInputRef.current) inmetroInputRef.current.value = "";
                      }}
                      className="rounded-lg p-1 text-[var(--success-text)] hover:bg-[var(--success-bg)] cursor-pointer"
                      aria-label="Remover arquivo INMETRO"
                    >
                      <X className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => inmetroInputRef.current?.click()}
                    className="flex w-full items-center gap-3 rounded-xl border border-dashed border-[var(--line)] bg-[var(--surface-subtle)] px-4 py-4 text-left transition-colors hover:border-[var(--success)] hover:bg-[var(--success-bg)]/40 cursor-pointer"
                  >
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--success-text)]">
                      <ShieldCheck className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="text-xs font-bold text-[var(--ink)]">
                        Selecionar PDF da Certificação INMETRO
                      </p>
                      <p className="text-[11px] text-[var(--ink-muted)]">
                        Registro PBE / Portaria INMETRO nº 140/2022 (.pdf)
                      </p>
                    </div>
                  </button>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Fornecedores Vinculados */}
          <Card className="border-[var(--border)]">
            <CardHeader className="pb-3">
              <CardTitle className="text-base font-bold text-[var(--ink)]">
                4. Vincular a Fornecedor (Opcional)
              </CardTitle>
              <p className="text-xs text-[var(--ink-muted)]">
                Selecione em quais distribuidores você adquire este equipamento para encontrá-lo por fornecedor.
              </p>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex flex-wrap gap-1.5">
                {suppliers.map((sup) => {
                  const active = selectedSuppliers.includes(sup.name);
                  return (
                    <button
                      key={sup.name}
                      type="button"
                      onClick={() => toggleSupplier(sup.name)}
                      className={cn(
                        "rounded-full px-3 py-1 text-xs font-semibold transition-colors duration-[var(--duration-quick)] cursor-pointer",
                        active
                          ? "bg-[var(--navy-950)] text-[var(--surface)]"
                          : "border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink-muted)] hover:border-[var(--line)] hover:text-[var(--ink)]",
                      )}
                    >
                      {sup.name}
                    </button>
                  );
                })}
              </div>
              <div className="space-y-1">
                <Label htmlFor="reg-custom-supplier" className="text-xs text-[var(--ink-muted)]">
                  Ou informe outro fornecedor
                </Label>
                <Input
                  id="reg-custom-supplier"
                  value={customSupplier}
                  onChange={(e) => setCustomSupplier(e.target.value)}
                  placeholder="Ex.: Distribuidor Regional Solar"
                />
              </div>
            </CardContent>
          </Card>

          <Button
            id="btn-lib-submit-equipment"
            type="submit"
            variant="default"
            size="lg"
            className="w-full font-bold"
            disabled={submitting}
          >
            {submitting ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <PlusCircle className="h-4 w-4" aria-hidden="true" />
            )}
            {submitting ? "Salvando equipamento e PDFs..." : "Salvar Equipamento na Biblioteca"}
          </Button>
        </div>
      </form>

      {/* Lista de equipamentos cadastrados pelo próprio integrador */}
      <Card className="border-[var(--border)]">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base font-bold text-[var(--ink)]">
                Meus Equipamentos Cadastrados ({customDocs.length})
              </CardTitle>
              <p className="text-xs text-[var(--ink-muted)]">
                Módulos e inversores enviados manualmente pela sua empresa.
              </p>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {customDocs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[var(--line)] bg-[var(--surface-subtle)] px-4 py-8 text-center text-xs text-[var(--ink-muted)]">
              Você ainda não cadastrou equipamentos próprios. Informe o modelo exato e a ficha oficial. Para inversores, confira também a comprovação INMETRO.
            </div>
          ) : (
            <div className="divide-y divide-[var(--border)] rounded-xl border border-[var(--border)]">
              {customDocs.map((doc) => (
                <div
                  key={doc.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 bg-[var(--surface)] first:rounded-t-xl last:rounded-b-xl"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={doc.category === "module" ? "amber" : "navy"} className="text-[10px]">
                        {doc.category === "module" ? "Módulo FV" : "Inversor"}
                      </Badge>
                      <span className="font-mono text-xs font-bold text-[var(--ink)]">
                        {doc.power_label}
                      </span>
                      {doc.datasheet_url && (
                        <Badge variant="emerald" className="text-[10px]">
                          Datasheet PDF
                        </Badge>
                      )}
                      {doc.inmetro_url && (
                        <Badge variant="emerald" className="text-[10px]">
                          INMETRO PDF
                        </Badge>
                      )}
                    </div>
                    <p className="text-sm font-bold text-[var(--ink)]">
                      {doc.brand} — {doc.model_name}
                    </p>
                    <p className="text-xs text-[var(--ink-muted)]">
                      {doc.inmetro_registry || "Registro INMETRO não informado"}
                      {doc.suppliers_json && doc.suppliers_json.length > 0
                        ? ` · ${doc.suppliers_json.join(", ")}`
                        : ""}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={!doc.datasheet_url}
                      onClick={() => onPreviewDoc(doc, "datasheet")}
                    >
                      <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                      Datasheet
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={!doc.inmetro_url}
                      onClick={() => onPreviewDoc(doc, "inmetro")}
                    >
                      <ShieldCheck className="h-3.5 w-3.5 text-[var(--success-text)]" aria-hidden="true" />
                      INMETRO
                    </Button>
                    <Button
                      id={`btn-delete-custom-eq-${doc.id}`}
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={deletingId === doc.id}
                      className="text-[var(--danger-text)] hover:bg-[var(--danger-bg)] hover:text-[var(--danger-text)] border-[var(--danger-border)]"
                      onClick={() => handleDelete(doc.id)}
                    >
                      {deletingId === doc.id ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      Excluir
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
