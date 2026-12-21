"use client";

import { useRef, useState } from "react";
import { ArrowDown, Search, X } from "lucide-react";

import { distribuidoras } from "./distribuidoras";
import s from "./landing.module.css";

const groups = ["CPFL", "Cemig", "Copel", "Celesc", "Energisa", "Neoenergia", "Enel", "Light", "EDP", "Equatorial"];
const states = [...new Set(distribuidoras.flatMap(item => item.ufs))].sort();

function normalize(value: string) {
  return value.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "")
    .replace(/[^a-z0-9]+/g, " ").trim();
}

const catalog = distribuidoras.map(item => ({
  ...item,
  search: normalize([item.nome, item.razao, item.grupo].join(" ")),
  reference: normalize(item.norma),
}));

export function UtilitySearch() {
  const input = useRef<HTMLInputElement>(null);
  const resultsToggle = useRef<HTMLButtonElement>(null);
  const [query, setQuery] = useState("");
  const [uf, setUf] = useState("");
  const [showAll, setShowAll] = useState(false);

  const term = normalize(query);
  const words = term.split(" ");
  const last = words.at(-1)?.toUpperCase() ?? "";
  const stateQuery = states.includes(last) ? last : "";
  const name = stateQuery ? words.slice(0, -1).join(" ") : term;
  const searching = Boolean(term || uf || showAll);
  const matches = catalog.filter(item =>
    (!uf || item.ufs.includes(uf)) &&
    (!stateQuery || item.ufs.includes(stateQuery)) &&
    (item.search.includes(name) || (/\d/.test(name) && item.reference.includes(name)))
  );

  function clearQuery() {
    setQuery("");
    input.current?.focus({ preventScroll: true });
  }

  function reset() {
    setQuery("");
    setUf("");
    setShowAll(false);
    input.current?.focus({ preventScroll: true });
  }

  return (
    <search aria-label="Cobertura por concessionária">
      <span className={s.searchLabel} id="busca-concessionaria-rotulo">Buscar concessionária</span>
      <div className={s.filters}>
        <label>
          <Search aria-hidden />
          <input
            ref={input}
            type="search"
            aria-labelledby="busca-concessionaria-rotulo"
            placeholder="Buscar concessionária"
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
          {query && (
            <button type="button" className={s.clearSearch} aria-label="Limpar busca" onClick={clearQuery}>
              <X aria-hidden />
            </button>
          )}
        </label>
        <select aria-label="Filtrar por estado" value={uf} onChange={e => setUf(e.target.value)}>
          <option value="">UF</option>
          {states.map(state => <option key={state}>{state}</option>)}
        </select>
      </div>
      <div className={s.resultBar}>
        <span role="status">
          {searching
            ? matches.length === 1 ? "1 resultado" : `${matches.length} resultados`
            : "Principais grupos"}
        </span>
        <button ref={resultsToggle} type="button" onClick={searching ? reset : () => setShowAll(true)}>
          {searching ? <>Limpar busca <X aria-hidden /></> : <>Ver todas <ArrowDown aria-hidden /></>}
        </button>
      </div>
      {searching ? (
        <ul key="resultados" className={s.results} tabIndex={0} aria-label="Distribuidoras e referências técnicas">
          {matches.map(item => (
            <li key={item.nome}>
              <strong>{item.nome}</strong> <span>{item.ufs.join(" · ")}</span>
              <div>{item.norma}</div>
            </li>
          ))}
          {!matches.length && <li>Tente outro nome ou remova o filtro de estado.</li>}
        </ul>
      ) : (
        <ul className={s.groups}>
          {groups.map(group => (
            <li key={group}>
              <button type="button" onClick={() => {
                setQuery(group);
                resultsToggle.current?.focus({ preventScroll: true });
              }}>{group}</button>
            </li>
          ))}
        </ul>
      )}
    </search>
  );
}
