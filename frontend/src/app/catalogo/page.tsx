"use client";

import { useEffect, useState } from "react";
import { Boxes, Library, LockKeyhole, Tags } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { kitApi } from "@/lib/api";
import { catalogRequest, type Catalog, type Data, type Actions } from "@/lib/companyCatalog";
import { CompanyItems } from "./CompanyItems";
import { CompanyKits } from "./CompanyKits";

const sections = [
  { label: "Meus kits", Icon: Boxes },
  { label: "Meus itens e preços", Icon: Tags },
  { label: "Biblioteca global", Icon: Library },
];

export default function CatalogPage() {
  const [section, select] = useState(0);
  const [data, setData] = useState<Data>();
  const [attempt, retry] = useState(0);
  const [failure, setFailure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let current = true;
    Promise.all([catalogRequest<Catalog>("catalogo"), kitApi.list()])
      .then(([inventory, kits]) => {
        if (current) {
          setData({ ...inventory, kits });
          setBusy(false);
        }
      })
      .catch(() => {
        if (current) {
          setFailure(true);
          setBusy(false);
        }
      });
    return () => {
      current = false;
    };
  }, [attempt]);

  const run: Actions["run"] = async (operation, success) => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await operation();
      setNotice(success);
      retry((n) => n + 1);
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível salvar.");
      setBusy(false);
      return false;
    }
  };
  function navigate(index: number) {
    setNotice("");
    setError("");
    select(index);
  }
  const actions = data && { data, run, busy, error };
  return (
    <div className="space-y-5 text-sm">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Catálogo da Empresa</h1>
          <p className="mt-1 text-[var(--ink-muted)]">
            Organize seus materiais e monte kits para os próximos projetos.
          </p>
        </div>
        <span className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs font-medium">
          <LockKeyhole className="size-3.5" aria-hidden="true" />
          Preços privados da empresa
        </span>
      </header>
      <nav
        aria-label="Áreas do catálogo"
        className="flex flex-wrap gap-1 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-1.5"
      >
        {sections.map(({ label, Icon }, index) => (
          <Button
            key={label}
            className="flex-auto text-xs sm:text-sm"
            aria-pressed={section === index}
            variant={section === index ? "navy" : "ghost"}
            onClick={() => navigate(index)}
          >
            <Icon aria-hidden="true" />
            {label}
          </Button>
        ))}
      </nav>
      {notice && (
        <p role="status" className="rounded-xl bg-[var(--success-bg)] p-3 text-[var(--success-text)]">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="rounded-xl bg-[var(--danger-bg)] p-3 text-[var(--danger-text)]">
          {error}
        </p>
      )}
      {failure ? (
        <div role="alert" className="space-y-3">
          <p>Não foi possível carregar o catálogo.</p>
          <Button
            onClick={() => {
              setFailure(false);
              retry((n) => n + 1);
            }}
          >
            Tentar novamente
          </Button>
        </div>
      ) : !actions ? (
        <SkeletonGroup label="Carregando catálogo…" className="space-y-3">
          <Skeleton className="h-11 w-full" />
          <Skeleton className="h-11 w-full" />
          <Skeleton className="h-11 w-2/3" />
        </SkeletonGroup>
      ) : (
        <>
          {!data?.can_edit && (
            <p>
              Você pode consultar o catálogo e usar kits nos projetos. Somente administradores podem fazer
              alterações.
            </p>
          )}
          <div hidden={section !== 0}>
            <CompanyKits {...actions} navigate={navigate} />
          </div>
          <div hidden={section !== 1}>
            <CompanyItems {...actions} navigate={navigate} />
          </div>
          <div hidden={section !== 2}>
            <CompanyItems {...actions} global navigate={navigate} />
          </div>
        </>
      )}
    </div>
  );
}
