import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

// Checklist item 17: ícone Lucide decorativo (ao lado de texto ou dentro de
// controle já nomeado) leva aria-hidden="true" explícito, para o leitor de
// tela não anunciar um gráfico sem nome. Ícone que carrega significado
// sozinho NÃO é escondido: ele tem aria-label + role="img", ou o controle
// que o contém tem aria-label. Este teste trava a regressão: ícone novo sem
// aria-hidden e sem nome quebra aqui.
//
// Dívida conhecida e pulada de propósito: ProposalBrandingPanel.tsx estava
// sendo tocado pelo PR #97 (proposta comercial) quando esta trava entrou;
// os 11 ícones dele entram quando aquele PR pousar — remover a exclusão
// abaixo nesse momento.
const PULADOS = new Map([
  ["src/components/proposal/ProposalBrandingPanel.tsx", 11],
]);

const read = (rel) => readFileSync(new URL(rel, import.meta.url), "utf8");

function fontes(dir) {
  return readdirSync(new URL(dir, import.meta.url), { withFileTypes: true })
    .flatMap((e) =>
      e.isDirectory()
        ? fontes(`${dir}${e.name}/`)
        : /\.(ts|tsx)$/.test(e.name)
          ? [`${dir}${e.name}`]
          : [],
    );
}

function nomesLucide(texto) {
  const nomes = new Set(["Icon", "SortIcon", "PolicyIcon", "StatusIcon"]);
  for (const m of texto.matchAll(
    /import\s+(?:type\s+)?\{([^}]*)\}\s+from\s+"lucide-react"/gs,
  )) {
    for (const parte of m[1].split(",")) {
      const nome = parte.trim().replace(/^type\s+/, "").split(" as ").pop().trim();
      if (nome) nomes.add(nome);
    }
  }
  return nomes;
}

function fimDaTag(texto, inicio) {
  let profundidade = 0;
  let aspas = null;
  for (let i = inicio; i < texto.length; i++) {
    const c = texto[i];
    if (aspas) {
      if (c === aspas) aspas = null;
    } else if (c === '"' || c === "'" || c === "`") aspas = c;
    else if (c === "{") profundidade++;
    else if (c === "}") profundidade--;
    else if (c === ">" && profundidade === 0) return i;
  }
  return texto.length - 1;
}

function iconesDoArquivo(rel) {
  const texto = read(rel);
  const achados = [];
  for (const nome of nomesLucide(texto)) {
    const re = new RegExp(`<${nome}(?=[\\s/>])`, "g");
    for (const m of texto.matchAll(re)) {
      const tag = texto.slice(m.index, fimDaTag(texto, m.index) + 1);
      achados.push({
        arquivo: rel.replace("../", ""),
        linha: texto.slice(0, m.index).split("\n").length,
        nome,
        tag,
      });
    }
  }
  return achados;
}

test("todo ícone Lucide é decorativo escondido ou nomeado", () => {
  const problemas = [];
  for (const arquivo of fontes("../src/")) {
    const rel = arquivo.replace("../", "");
    const semNome = iconesDoArquivo(arquivo).filter(
      (i) => !i.tag.includes("aria-hidden") && !i.tag.includes("aria-label"),
    );
    if (PULADOS.has(rel)) {
      assert.ok(
        semNome.length <= PULADOS.get(rel),
        `${rel}: dívida de ícones sem aria-hidden cresceu (${semNome.length})`,
      );
      continue;
    }
    for (const i of semNome) {
      problemas.push(`${i.arquivo}:${i.linha} <${i.nome}> sem aria-hidden nem aria-label`);
    }
  }
  assert.deepEqual(problemas, []);
});

test("ícone com aria-label próprio tem role img para o nome ser anunciado", () => {
  const problemas = [];
  for (const arquivo of fontes("../src/")) {
    for (const i of iconesDoArquivo(arquivo)) {
      if (i.tag.includes("aria-label") && !i.tag.includes("aria-hidden")) {
        if (!i.tag.includes('role="img"')) {
          problemas.push(`${i.arquivo}:${i.linha} <${i.nome}> com aria-label sem role="img"`);
        }
      }
    }
  }
  assert.deepEqual(problemas, []);
});

test("botão só-ícone de salvar protocolo tem nome acessível", () => {
  const sidebar = read("../src/components/project/UtilityDeliveryChecklistSidebar.tsx");
  assert.match(sidebar, /aria-label="Salvar número do protocolo"/);
  assert.match(sidebar, /aria-label="Revalidar checklist de entregas"/);
});
