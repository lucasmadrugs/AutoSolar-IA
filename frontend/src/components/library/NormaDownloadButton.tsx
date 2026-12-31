"use client";

import { useState } from "react";
import { Download, Loader2 } from "lucide-react";

import { Button, type ButtonProps } from "@/components/ui/button";
import { downloadNormaArquivo } from "@/lib/api";
import type { NormaDocumento } from "@/lib/types";

type Props = Pick<ButtonProps, "variant" | "className" | "children"> & {
  doc: NormaDocumento;
};

export function NormaDownloadButton({ doc, children, ...props }: Props) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function download() {
    setPending(true);
    setError("");
    try {
      await downloadNormaArquivo(doc);
    } catch (err) {
      setError(err instanceof Error && !(err instanceof TypeError)
        ? err.message : "Falha na conexão. Tente baixar novamente.");
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <Button type="button" size="sm" {...props} onClick={download} disabled={pending}>
        {pending ? <Loader2 className="animate-spin" aria-hidden="true" /> : <Download aria-hidden="true" />}
        {children}
      </Button>
      {error && <span role="alert" className="basis-full text-xs text-[var(--danger-text)]">{error}</span>}
    </>
  );
}
