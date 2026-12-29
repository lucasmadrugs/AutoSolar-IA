import { Suspense } from "react";
import { Loader2 } from "lucide-react";

import { EntitlementsPanel } from "@/components/admin/EntitlementsPanel";

export default function AdminConcessoesPage() {
  return (
    <Suspense
      fallback={
        <div role="status" className="flex items-center gap-2 py-12 text-sm text-[var(--ink-muted)]">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Carregando concessões…
        </div>
      }
    >
      <EntitlementsPanel />
    </Suspense>
  );
}
