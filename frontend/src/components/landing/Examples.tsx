import { ArrowRight, FileArchive, FileCheck2, FileText, Zap } from "lucide-react";
import s from "./landing.module.css";

export function DataRows({ rows }: { rows: string[][] }) {
  return (
    <dl className={s.rows}>
      {rows.map(([label, value]) => (
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
      ))}
    </dl>
  );
}

export function Invoice() {
  return (
    <div className={s.invoice}>
      <div className={s.bill}>
        <Zap aria-hidden /> Fatura
        <span />
        <svg aria-hidden viewBox="0 0 100 25" stroke="currentColor" strokeWidth="5">
          {[12, 16, 10, 19, 17, 21, 15, 17, 23, 19, 21, 22].map((h, i) => (
            <path key={i} d={`M${i * 8 + 4} 25v-${h}`} />
          ))}
        </svg>
      </div>
      <ArrowRight aria-hidden />
      <DataRows rows={[["Consumo", "1.250 kWh"], ["Tarifa", "R$ 0,92/kWh"], ["Classe", "B1"]]} />
    </div>
  );
}

export function Projection() {
  return (
    <svg className={s.chart} role="img" aria-label="Exemplo de fluxo de caixa acumulado com retorno no quarto ano" viewBox="0 0 424 152">
      <g fill="none" stroke="var(--border)">
        <path d="M12 12h400M12 48h400M12 84h400M12 120h400M12 12v108M92 12v108M172 12v108M252 12v108M332 12v108M412 12v108" />
        <path d="M12 84H412" stroke="var(--ink-muted)" strokeDasharray="4 4" />
      </g>
      <path fill="var(--amber-500)" fillOpacity=".12" d="M12 116 92 101 172 84 252 64 332 40 412 12V84H12Z" />
      <path fill="none" stroke="var(--amber-500)" strokeWidth="3" d="M12 116 92 101 172 84 252 64 332 40 412 12" />
      {[116, 101, 84, 64, 40, 12].map((y, i) => (
        <g key={y}>
          <circle cx={12 + 80 * i} cy={y} r="4" fill="var(--surface)" stroke="var(--amber-600)" strokeWidth="2" />
          <text x={12 + 80 * i} y="142" fontSize="12" textAnchor="middle" fill="var(--ink-muted)">{i * 2}</text>
        </g>
      ))}
      <path d="M172 75V39" stroke="var(--ink-muted)" strokeDasharray="3 3" />
      <text x="12" y="34" fontSize="14" fontWeight="600" fill="var(--ink)">Payback estimado — exemplo</text>
    </svg>
  );
}

export function Dossier() {
  return (
    <div className={s.dossier}>
      <div><FileArchive aria-hidden />.ZIP</div>
      <ul>
        {["Memorial_Descritivo.pdf", "04_ART_TRT_Emitida.pdf", "Unifilar.dxf"].map(file => (
          <li key={file}><FileText aria-hidden />{file}<FileCheck2 aria-hidden /></li>
        ))}
      </ul>
    </div>
  );
}
