"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listCrm } from "@/lib/api";
import { formatDateBR } from "@/lib/formatters";
import type { CrmTableRow } from "@/lib/types";

function milestone(value: string | null) {
  return value ? <time dateTime={value} className="text-[#047857]">{formatDateBR(value)}</time> : "—";
}

export default function CrmPage() {
  const [rows, setRows] = useState<CrmTableRow[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    listCrm()
      .then((data) => { if (active) setRows(data); })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Erro ao carregar o CRM.");
      });
    return () => { active = false; };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-extrabold text-[#11182B] sm:text-3xl">CRM</h1>
        <p className="mt-1 text-sm text-[#64748B]">Acompanhamento dos clientes por projeto.</p>
      </div>
      <Card className="overflow-x-auto">
        {error ? (
          <p role="alert" className="p-5 text-sm text-red-700">{error}</p>
        ) : !rows?.length ? (
          <p role="status" className="p-8 text-center text-sm text-[#64748B]">
            {rows ? "Nenhum projeto salvo." : "Carregando projetos..."}
          </p>
        ) : (
          <table aria-label="Acompanhamento dos clientes" className="w-full whitespace-nowrap text-left text-xs text-[#64748B]">
            <thead className="bg-[#F8FAFC] text-[#475569]">
              <tr>
                {["Código", "Cliente", "Contato", "Aceite", "Contrato", "Pagamento", "Instalação", "Concluído", "Ação"].map((label) => (
                  <th scope="col" className="px-3 py-3.5 font-semibold" key={label}>{label}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y tabular-nums">
              {rows.map((row) => (
                <tr key={row.id} className="border-t hover:bg-[#F8FAFC] [&>td]:px-3 [&>td]:py-3">
                  <th scope="row" className="px-3 font-mono font-medium">{row.code}</th>
                  <td className="min-w-40 max-w-64 whitespace-normal break-words font-semibold text-[#0F172A]">{row.client_name}</td>
                  <td>{milestone(row.data_contato)}</td>
                  <td>{milestone(row.data_aceite)}</td>
                  <td>{milestone(row.data_contrato)}</td>
                  <td>{milestone(row.data_pagamento)}</td>
                  <td>
                    {row.data_instalacao && !row.instalado ? (
                      <span className="inline-flex flex-col text-[#92400E]">
                        {formatDateBR(row.data_instalacao)}
                        <span className="text-[11px] font-semibold">Agendada</span>
                      </span>
                    ) : milestone(row.data_instalacao)}
                  </td>
                  <td>{milestone(row.data_concluido)}</td>
                  <td className="text-right">
                    <Button asChild size="sm" variant="navy">
                      <Link href={`/projetos/${row.id}`} aria-label={`Abrir ${row.code}`}>
                        Abrir <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
