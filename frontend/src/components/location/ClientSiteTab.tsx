"use client";

import { useState } from "react";
import { FileText, MapPinned, Save, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { extractInvoice, updateProject } from "@/lib/api";
import type { InvoiceExtractionResponse, Project, PointRole, VerifiedPoint } from "@/lib/types";
import { LocationPicker, MailingAddress } from "./LocationPicker";

export function ClientSiteTab({ project, onSaved }: { project: Project; onSaved: (p: Project) => void }) {
  const site = project.location;
  const [name, setName] = useState(project.client_name);
  const [document, setDocument] = useState(project.client_document);
  const [phone, setPhone] = useState(project.client_phone ?? "");
  const [email, setEmail] = useState(project.client_email ?? "");
  const [address, setAddress] = useState(project.installation_address);
  const [mailing, setMailing] = useState(site.mailing);
  const [uc, setUc] = useState(site.uc);
  const [role, setRole] = useState<PointRole>("entrada");
  const [upload, setUpload] = useState<InvoiceExtractionResponse | null>(null);
  const [accepted, setAccepted] = useState(false);
  const [error, setError] = useState("");
  const [working, setWorking] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const changed = address.trim() !== project.installation_address || uc.trim() !== site.uc;
  const saved = changed ? null : site.points[role];
  const invoices = project.attachments.filter((a) => a.category === "invoice");
  if (project.anonimizado_lgpd) return <p>Dados removidos por anonimização.</p>;

  async function read(file: File) {
    setWorking(true);
    setError("");
    setUpload(null);
    try {
      const result = await extractInvoice(accepted, file, project.module_power_wp);
      setUpload(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível ler a fatura.");
    } finally {
      setWorking(false);
    }
  }
  async function save(point?: VerifiedPoint | null) {
    setError("");
    if (address.trim().length < 5 || (mailing !== null && mailing.trim().length < 5)) {
      setError("Preencha o endereço da instalação e o de correspondência ou vincule os dois.");
      return;
    }
    setWorking(true);
    try {
      const updated = await updateProject(project.id, {
        client_name: name,
        client_document: document,
        client_phone: phone,
        client_email: email,
        installation_address: address.trim(),
        invoice: upload?.attachment,
        location: {
          version: site.version,
          mailing,
          uc: uc.trim(),
          points: point === undefined ? {} : { [role]: point },
        },
      });
      onSaved(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao salvar. Confira os dados.");
    } finally {
      setWorking(false);
    }
  }
  return (
    <div id="cliente-uc" className="space-y-4 text-sm text-[var(--ink)]">
      <div className="space-y-4 rounded-2xl border border-[var(--border)] bg-white p-4 shadow-xs sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-bold">Cliente e unidade consumidora</h2>
            <p className="mt-1 text-xs text-[var(--ink-muted)]">
              {project.utility_company || "Distribuidora pendente"} ·{" "}
              {String(project.homologation_config?.consumer_class || "B1 — Residencial")} ·{" "}
              {invoices.length ? invoices.length + " fatura(s) vinculada(s)" : "Sem fatura"}
            </p>
          </div>
          <Button variant="outline" type="button" onClick={() => setShowUpload(!showUpload)}>
            <Upload />
            Ler fatura
          </Button>
        </div>
        {showUpload && (
          <div className="space-y-3 rounded-xl border border-[var(--border)] bg-[var(--surface-subtle)] p-4">
            <label className="flex items-start gap-2 text-xs">
              <input type="checkbox" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
              Tenho autorização para tratar estes dados e realizar a leitura automática local da fatura.
            </label>
            <Input
              aria-label="Ler nova fatura"
              type="file"
              accept="application/pdf,image/jpeg,image/png"
              disabled={!accepted || working}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void read(f);
                e.target.value = "";
              }}
            />
          </div>
        )}
        {upload && (
          <div className="space-y-2 rounded-lg bg-[var(--warning-bg)] p-3 text-xs text-[var(--warning-text)]">
            <p className="flex items-center gap-2 break-all">
              <FileText size={16} /> {upload.attachment.original_filename} · anexar ao salvar
            </p>
            <p>
              {upload.extracted.client_name} · {upload.extracted.utility_company}
            </p>
            <p>
              {upload.extracted.installation_address || "Endereço não reconhecido. Preencha manualmente."}
            </p>
            {upload.extracted.mailing_address && (
              <p>Correspondência · {upload.extracted.mailing_address}</p>
            )}
            <div className="flex flex-wrap gap-2">
              {upload.extracted.installation_address && (
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    const a = upload.extracted.installation_address,
                      m = upload.extracted.mailing_address;
                    setAddress(a);
                    if (m && m !== a) setMailing(m);
                  }}
                >
                  Usar endereço lido
                </Button>
              )}
              <Button type="button" variant="outline" onClick={() => setUpload(null)}>
                Descartar
              </Button>
            </div>
          </div>
        )}
        <details className="rounded-xl border border-[var(--border)] px-3 py-2.5">
          <summary className="cursor-pointer text-sm font-semibold">Titular e contatos · {name}</summary>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <label>
              Titular
              <Input value={name} onChange={(e) => setName(e.target.value)} />
            </label>
            <label>
              CPF/CNPJ
              <Input value={document} onChange={(e) => setDocument(e.target.value)} />
            </label>
            <label>
              Telefone
              <Input value={phone} onChange={(e) => setPhone(e.target.value)} />
            </label>
            <label>
              E-mail
              <Input value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
          </div>
        </details>
        <div className="grid gap-3 sm:grid-cols-[1fr_12rem]">
          <label className="min-w-0 space-y-1.5 text-xs font-semibold">
            <span>Endereço da instalação</span>
            <Input
              id="site-address"
              value={address}
              maxLength={500}
              onChange={(e) => setAddress(e.target.value)}
            />
          </label>
          <label className="space-y-1.5 text-xs font-semibold">
            <span>Número da UC</span>
            <Input
              placeholder="Pendente"
              maxLength={40}
              value={uc}
              onChange={(e) => setUc(e.target.value)}
            />
          </label>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <MailingAddress value={mailing} onChange={setMailing} address={address} />
          <Button variant="outline" type="button" disabled={working} onClick={() => save()}>
            <Save />
            Salvar dados
          </Button>
        </div>
        {changed && (
          <p className="text-xs text-[var(--warning-text)]">
            Ao salvar uma alteração de endereço ou UC, confirme novamente os pontos afetados.
          </p>
        )}
      </div>
      <div className="space-y-4 rounded-2xl border border-[var(--border)] bg-white p-4 shadow-xs sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold">
            <MapPinned size={19} className="text-[var(--amber-700)]" />
            Mapa da instalação
          </h2>
          <select
            aria-label="Finalidade do ponto"
            className="max-w-full rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-2 text-xs font-semibold"
            value={role}
            onChange={(e) => setRole(e.target.value as PointRole)}
          >
            <option value="entrada">Padrão de entrada</option>
            <option value="centroide">Centroide da geração</option>
          </select>
        </div>
        {project.utility_company.includes("Energisa") && project.inverter_power_kw > 10 && (
          <p className="rounded-lg bg-[var(--warning-bg)] p-3 text-xs text-[var(--warning-text)]">
            NDU 013 §7.2.6 · informe também o centroide da área de geração na planta UTM.{" "}
            {site.points.centroide && !changed ? "Centroide registrado." : "Centroide pendente."}
          </p>
        )}
        <LocationPicker
          key={JSON.stringify([address, role, uc, site.version])}
          address={address}
          saved={saved}
          role={role}
          invoice={!!upload && address === upload.extracted.installation_address}
          pending={working}
          onConfirm={save}
        />
        {saved && (
          <button
            type="button"
            className="text-xs font-semibold text-[var(--danger-text)] hover:underline"
            disabled={working}
            onClick={() => save(null)}
          >
            Retirar confirmação deste ponto
          </button>
        )}
      </div>
      {working && <p role="status">Processando…</p>}
      {error && (
        <p role="alert" className="sticky bottom-3 rounded-lg bg-[var(--danger-bg)] p-3 text-sm text-[var(--danger-text)]">
          {error}
        </p>
      )}
    </div>
  );
}
