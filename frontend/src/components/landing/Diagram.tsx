// Prancha demonstrativa. As duas instâncias têm definições SVG independentes.
export function Diagram({ id }: { id: string }) {
  return (
    <svg viewBox="0 0 720 324" fill="none" stroke="currentColor" strokeLinejoin="round"
      strokeLinecap="round" role="img" aria-label="Unifilar ilustrativo com arranjo fotovoltaico, inversor, proteção CA e conexão à rede">
      <defs>
        <pattern id={id + "-grid"} width="48" height="48" patternUnits="userSpaceOnUse">
          <path d="M12 0v48M24 0v48M36 0v48M0 12h48M0 24h48M0 36h48" opacity=".065" />
          <path d="M0 48V0h48" opacity=".2" />
        </pattern>
        <pattern id={id + "-cells"} width="6.667" height="6" patternUnits="userSpaceOnUse">
          <rect x=".3" y=".3" width="6.06" height="5.4" rx=".9" fill="currentColor" fillOpacity=".06"
            strokeWidth=".64" strokeOpacity=".7" />
        </pattern>
        <g id={id + "-cross"} strokeWidth=".85" opacity=".85">
          <path d="M0 -11V11M-11 0H11" />
          <circle r="4" />
        </g>
        <g id={id + "-leg"} strokeWidth="1.3">
          <path d="m-6 0 6 -3 6 3 -6 3Z M-6 0v2l6 3 6-3V0" />
          <path d="M-2 0v-42h4V0l-2 1Z" fill="var(--navy-950)" />
          <path d="M0 0v-42M1 -15l18 -16" />
        </g>
        <g id={id + "-pole"} strokeWidth="1.4">
          <rect width="15" height="44" rx="1" />
          <circle cx="7.5" cy="6" r="2.2" />
          <circle cx="7.5" cy="38" r="2.2" />
          <path d="M0 11h15M0 32h15M5 17h5M5 28h5" />
        </g>
      </defs>
      <rect width="720" height="324" stroke="none" fill={`url(#${id}-grid)`} />
      <use href={`#${id}-cross`} x="22" y="26" />
      <use href={`#${id}-cross`} x="696" y="26" />
      <use href={`#${id}-cross`} x="337" y="272" />
      <use href={`#${id}-cross`} x="337" y="26" />
      <path d="M40 36h157M375 36h147" strokeWidth=".8" />
      <g fill="currentColor" stroke="none" fontSize="11" letterSpacing=".45">
        <text x="40" y="29">ARRANJO FOTOVOLTAICO</text>
        <text x="375" y="29">DIAGRAMA UNIFILAR</text>
        <text x="664" y="29" textAnchor="end">.DXF</text>
      </g>

      {/* Estrutura, perfis e módulos em projeção axonométrica */}
      <g strokeWidth="1.25">
        <path d="m18 170 131 -60 175 77 -131 65Z" fill="var(--navy-950)" />
        {Array.from({ length: 22 }, (_, i) => (
          <path key={i} d={`M${23 + i * 7.9} ${171 + i * 3.71}l129 -62`} strokeWidth=".72" opacity=".8" />
        ))}
        <path d="M18 170v7l175 82 131-65v-7M193 252v7" />
        <use href={`#${id}-leg`} x="37" y="169" />
        <use href={`#${id}-leg`} x="111" y="203" />
        <use href={`#${id}-leg`} x="185" y="237" />
        <path d="M240 207v-74h4v74l-2 1ZM296 181v-60h4v60l-2 1Z" fill="var(--navy-950)" />
        <path d="M243 186l50 -45M296 169l-33 -20M190 215l48 -43M239 201l-34 -17M291 183l7 3 7 -3 -7 -3Z" />
        <path d="M24 124v6l161 75 127-73v-6M185 199v6M64 143v6M104 161v6M145 180v6M248 163v6" strokeWidth="2" />
        <g transform="matrix(1 .46 -.88 .51 151 51)">
          <rect width="161" height="144" fill="var(--navy-950)" />
          <rect width="161" height="144" fill={`url(#${id}-cells)`} strokeWidth="2.4" />
          <path d="M40 0v144M80 0v144M120 0v144M0 72h161" strokeWidth="2.4" />
          <path d="M0 36h161M0 108h161" opacity=".85" />
        </g>
      </g>
      <g strokeWidth=".9">
        <path d="M19 186v21M183 262v22M204 260v22M324 200v22M22 199l55 26m50 23 53 25M207 272l31-16m47-24 37-19" />
        <path d="m22 199 7 1 -2 4ZM180 273l-7-1 2-4ZM207 272l5-6 2 4ZM322 213l-6 6-2-4Z" fill="currentColor" />
        <path d="M21 301h13l11 -7M34 301v-14M34 301l12 7" />
      </g>
      <g fill="currentColor" stroke="none" fontSize="10">
        <text x="82" y="240">6,80 m</text>
        <text x="244" y="249">4,40 m</text>
        <text x="62" y="304" letterSpacing=".7">POTÊNCIA FV · 10,54 kWp</text>
      </g>

      {/* Circuito CC, inversor, disjuntor tripolar e rede da distribuidora */}
      <g stroke="var(--amber-500)" strokeWidth="3">
        <path d="M277 152h56q8 0 8-8v-17q0-8 8-8h31M432 119h66M543 119h74" />
        <path d="m363 114 8 5-8 5m116-10 8 5-8 5m102-10 8 5-8 5" strokeWidth="2.5" />
        <circle cx="277" cy="152" r="4" fill="var(--amber-500)" />
        <circle cx="617" cy="119" r="3.5" fill="var(--amber-500)" />
      </g>
      <g strokeWidth="2.2">
        <rect x="380" y="93" width="52" height="52" rx="4" fill="var(--navy-950)" />
        <path d="M381 143l49-49M389 104h15m-15 5h4m4 0h5M405 132q4-9 9-1t9-1" />
        {[498, 513, 528].map(x => <use key={x} href={`#${id}-pole`} x={x} y="97" />)}
        <path d="M502 116h37v6h-37Z" fill="var(--navy-950)" />
      </g>
      <g transform="translate(654 53)" strokeWidth="1.7">
        <path d="M-23 104l15-61V25L0 0l8 25v18l15 61M-21 96l37-24-26-20L8 36-7 23M21 96l-37-24 26-20L-8 36 7 23" />
        <path d="M-30 28h60L5 16H-5ZM-37 51h74L8 40H-8ZM-30 28v9M30 28v9M-37 51v15M37 51v15" />
        <path d="M-25 28l11-7 5 7M25 28l-11-7-5 7M-31 51l12-7 9 7M31 51l-12-7-9 7M-16 72h32" strokeWidth="1" />
      </g>
      <g fill="currentColor" stroke="none" fontSize="11" textAnchor="middle">
        <text x="406" y="177">INVERSOR</text>
        <text x="406" y="194" opacity=".85">10,0 kW</text>
        <text x="520" y="177">PROTEÇÃO CA</text>
        <text x="520" y="194" opacity=".85">3P · 40 A</text>
        <text x="654" y="177">REDE</text>
        <text x="654" y="194" opacity=".85">380 V</text>
      </g>

      {/* Carimbo */}
      <g strokeWidth=".9">
        <rect x="375" y="241" width="326" height="65" />
        <path d="M375 273h326M493 241v65M627 273v33" />
      </g>
      <g fill="currentColor" stroke="none">
        <text x="387" y="262" fontSize="13" fontWeight="600">AUTOSOLAR IA</text>
        <text x="505" y="261" fontSize="11">PROJETO  AS-2026-0001</text>
        <g fontSize="10">
          <text x="387" y="293">FOLHA  01/01</text>
          <text x="505" y="293">S/ ESCALA</text>
          <text x="638" y="293">REV. 00</text>
        </g>
      </g>
    </svg>
  );
}
