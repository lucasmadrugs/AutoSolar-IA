import { Eye } from "lucide-react";

export function PreviewWatermarkOverlay({
  className = "",
}: {
  className?: string;
}) {
  return (
    <div
      role="status"
      className={`inline-flex items-center gap-1.5 rounded-[var(--radius-stamp)] border border-[var(--amber-500)]/40 bg-[var(--amber-bg)] px-2.5 py-1 text-[11px] font-semibold text-[var(--amber-700)] ${className}`}
    >
      <Eye className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>Prévia com marca d&apos;água — grátis somente em PDF; DXF, Excel e editáveis sob concessão ou projeto pago</span>
    </div>
  );
}
