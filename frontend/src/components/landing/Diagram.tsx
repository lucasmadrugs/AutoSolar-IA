import d from "./diagram.module.css";

// A última posição da primeira fileira fica livre para o respiro da cobertura.
const rows = [5, 6, 6];
const moduleWp = 620;
const count = rows.reduce((sum, row) => sum + row, 0);
export const arrayPower = ((count * moduleWp) / 1000).toFixed(2).replace(".", ",") + " kWp";

function Roof({ id }: { id: string }) {
  return (
    <svg viewBox="0 0 360 244" aria-hidden="true" strokeWidth="1.45">
      <defs>
        <linearGradient id={id + "-glass"} x2=".8" y2="1">
          <stop stopColor="var(--cell-light)" />
          <stop offset="1" stopColor="var(--cell-dark)" />
        </linearGradient>
        <g id={id + "-module"}>
          <path d="M0 60h31v3H0zM31 0l1 2v60l-1 1Z" fill="var(--navy-700)" strokeWidth=".8" />
          <rect width="31" height="60" rx=".9" fill={`url(#${id}-glass)`} strokeWidth=".85" />
          <g stroke="white">
            <path d="M1 1h29v58H1zM1 30h29" strokeWidth="1.15" />
            <path d="M8 1v58M15.5 1v58M23 1v58M1 8h29M1 15h29M1 22h29M1 38h29M1 45h29M1 52h29"
              opacity=".62" strokeWidth=".68" />
          </g>
        </g>
        <g id={id + "-window"} strokeWidth="1">
          <rect width="37" height="21" fill="var(--surface-elevated)" />
          <path d="M2 20V2h33v18Z" fill="var(--glazing)" />
          <path d="M6 15 14 5m-4 10 8-10m6 11 8-10" stroke="white" strokeWidth="2.2" />
          <path d="M18 2v18M-2 21h41" />
        </g>
      </defs>

      {/* Fachada, oitão, veneziana e beirais em projeção paralela. */}
      <path d="m25 181 175 47 146-105-153-36Z" fill="currentColor" opacity=".09" stroke="none" />
      <g transform="matrix(1 .26 0 1 29 143)">
        <rect width="164" height="38" fill="var(--surface-subtle)" />
        <path d="M0 0h164v9H0Z" fill="currentColor" opacity=".13" />
        {[12, 64, 116].map(x => <use key={x} x={x} y="12" href={`#${id}-window`} />)}
        <path d="M4 0v38m3 0V0" strokeWidth="1" />
      </g>
      <path d="m193 186 72-121 68 21v38l-140 100Z" fill="var(--surface-elevated)" />
      <path d="m193 185 72-121 68 22v12l-67-23-73 124Z" fill="currentColor" opacity=".11" />
      <g transform="matrix(1 -.714 0 1 193 186)">
        <path d="M0 0h140M0 32h140M6 0v38m3-38v38" strokeWidth=".9" />
        <rect x="58" y="-40" width="24" height="18" fill="var(--surface-subtle)" />
        <path d="M61-36h18m-18 4h18m-18 4h18" strokeWidth="1" />
        <use x="23" y="7" href={`#${id}-window`} />
        <use x="84" y="7" href={`#${id}-window`} />
      </g>
      <path d="M18 140v6l182 47 67-128 75 23v-7l-75-23-67 128Z" fill="var(--surface-subtle)" />
      <path d="M200 186v7m67-135v7" />

      {/* O plano inclinado mantém a mesma malha de células em todas as placas. */}
      <g transform="matrix(.85 .22 -.335 .64 85 11)">
        <rect width="214" height="202" fill="var(--surface-subtle)" strokeWidth="2" />
        <path d="M2 0H214M0 198H214" strokeWidth="3.5" />
        {Array.from({ length: 26 }, (_, i) => (
          <path key={i} d={`M${7 + i * 8} 3v193`} strokeWidth=".8" opacity=".55" />
        ))}
        {rows.map((length, row) => (
          <g key={row} transform={`translate(10 ${6 + row * 64})`}>
            {Array.from({ length }, (_, col) => (
              <use key={col} x={col * 33} href={`#${id}-module`} />
            ))}
          </g>
        ))}
        <rect x="177" y="18" width="25" height="31" fill="var(--line)" />
      </g>
      <path d="m228 72 12 3 6-9V46l-12-3-6 9Z" fill="var(--surface-elevated)" />
      <path d="m240 75 6-9V46l-6 9Z" fill="var(--line)" />
      <path d="m226 52 15 4 7-11-15-4Z" fill="var(--surface-subtle)" />

      {/* Cota do arranjo e indicação de incidência solar. */}
      <path d="M198 54l22-22h121" strokeWidth="1" />
      <circle cx="198" cy="54" r="3" fill="var(--amber-400)" />
      <text x="341" y="25" textAnchor="end" fontSize="16.5" fontWeight="600" fill="currentColor" stroke="none">
        {count} × {moduleWp} Wp
      </text>
      <g transform="translate(26 42)" stroke="var(--circuit)" strokeWidth="1.7">
        <circle r="10" fill="var(--amber-400)" />
        <path d="M0-16v-5M0 16v5M-16 0h-5m37 0h5M-11-11l-4-4m26 4 4-4m-26 26-4 4" />
        <path d="m8 13 13 19m-6-2 6 2 1-6M17 8l11 16m-6-2 6 2 1-6" />
      </g>
    </svg>
  );
}

function Circuit() {
  return (
    <svg viewBox="0 15 400 123" aria-hidden="true" strokeWidth="2.4">
      {/* Circuito CC e barramento CA. A linha contínua permanece legível sem movimento. */}
      <g stroke="var(--circuit)" strokeWidth="3">
        <path d="M68 86h54m58 0h48m48 0h42v-9h5" />
        <path className={d.arrows} d="m91 81 7 5-7 5m108-10 7 5-7 5m93-10 7 5-7 5" />
      </g>
      <g stroke="none" fill="currentColor" fontSize="14" fontWeight="600" textAnchor="middle">
        <text x="94" y="71">CC</text><text x="203" y="71">CA</text>
      </g>
      <g fill="var(--surface-elevated)">
        <path d="M14 101 25 64h50l-10 37Z" fill="var(--glazing)" />
        <path d="M21 76h50M18 89h50M38 64l-11 37m23-37-11 37m24-37-11 37" strokeWidth="1.45" />
        <path d="M45 101v13m-15 0h30m-24-13-6 13m24-13 6 13" />
        <rect x="122" y="57" width="58" height="58" rx="3" />
        <path d="m123 113 55-55M131 69h18m-18 6h4m4 0h4m9 26q5-11 10-1t10-1" />
        {[228, 244, 260].map(x => (
          <g key={x} transform={`translate(${x} 59)`} strokeWidth="1.7">
            <rect width="16" height="54" rx="1.5" />
            <circle cx="8" cy="7" r="2.6" />
            <circle cx="8" cy="47" r="2.6" />
            <path d="M1 14h14M1 40h14m-10-6h6" />
          </g>
        ))}
        <rect x="231" y="80" width="42" height="8" rx="1" fill="var(--navy-700)" strokeWidth="1.5" />
      </g>
      <g transform="translate(353 30)" strokeWidth="2">
        <path d="M-21 92-7 39v-17L0 0l7 22v17l14 53m-40-7 31-25L-7 39 7 23m12 62-31-25L7 39-7 23" />
        <path d="M-24 22h48L5 12H-5ZM-30 39h60L7 29H-7ZM-24 22v7m48-7v7m-54 10v8m60-8v8M-12 60h24M-25 92h50" />
      </g>
    </svg>
  );
}

export function Diagram({ id }: { id: string }) {
  return (
    <div className={d.drawing} role="img"
      aria-label={`Prévia ilustrativa. Telhado com ${count} módulos de ${moduleWp} Wp, total de ${arrayPower}. Unifilar do arranjo em corrente contínua ao inversor de 10 kW, proteção CA tripolar de 40 A e rede de 380 V.`}>
      <div className={d.sheet}>
        <div className={d.roof}>
          <div className={d.title}><span>01</span>Arranjo fotovoltaico</div>
          <Roof id={id} />
        </div>
        <div className={d.circuit}>
          <div className={d.title}><span>02</span>Diagrama unifilar</div>
          <div className={d.schematic}>
            <Circuit />
            <div className={d.labels}>
              <div>Arranjo<strong>{arrayPower}</strong></div>
              <div>Inversor<strong>10,0 kW</strong></div>
              <div>Proteção CA<strong>3P · 40 A</strong></div>
              <div>Rede<strong>380 V</strong></div>
            </div>
          </div>
        </div>
        <div className={d.stamp}>
          <strong>AutoSolar IA</strong>
          <span>Prévia ilustrativa</span>
          <span>Folha 01/01</span>
          <span>Rev. 00</span>
        </div>
      </div>
    </div>
  );
}
