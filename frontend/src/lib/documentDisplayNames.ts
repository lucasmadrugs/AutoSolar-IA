const KNOWN_DOCUMENT_LABELS: Record<string, string> = {
  "Formul_rio__Anexo_E_-_GED_15303.docx": "Anexo E oficial (GED 15303)",
  "Formul_rio_Anexo_F_-_GED_15303.xlsx": "Anexo F oficial (GED 15303)",
  "Anexo_G.1_-_Formulário_de_Cadastro_de_Beneficiárias_participantes_do_SCEE.xlsx":
    "Anexo G.1 oficial — Beneficiárias SCEE (GED 15303)",
  "Anexo_G.1_-_Formul_rio_de_Cadastro_de_Benefici_rias_participantes_do_SCEE.xlsx":
    "Anexo G.1 oficial — Beneficiárias SCEE (GED 15303)",
  "GED15303_Anexo_G.2.docx":
    "Anexo G.2 oficial — Alteração de beneficiárias (GED 15303)",
  "08_Espelho_Portal_Servico60_CPFL.pdf": "Espelho do Portal Serviço 60 (CPFL)",
  "01_Formulario_Solicitacao_Acesso.pdf": "Formulário de Solicitação de Acesso",
  "02_Memorial_Descritivo_Tecnico.pdf": "Memorial Descritivo Técnico",
  "02_Memorial_Generico.xlsx": "Memorial Técnico (Planilha Excel)",
  "03_Diagrama_Unifilar.pdf": "Diagrama Unifilar (PDF)",
  "03_Diagrama_Unifilar.dxf": "Diagrama Unifilar editável (DXF)",
  "03C_Trifilar.pdf": "Diagrama Trifilar de Estudo (PDF)",
  "03C_Trifilar.dxf": "Diagrama Trifilar de Estudo (DXF)",
  "05_Datasheets_e_Inmetro.pdf": "Datasheets e Certificados INMETRO",
  "06_Procuracao_Cliente.pdf": "Procuração do Titular",
  "07_Placa_Advertencia_Padrao.pdf": "Placa de Advertência",
  "08_Anexo_III_Compensacao.pdf": "Anexo III — Compensação de Créditos",
  "Localizacao_SIRGAS2000_Estudo.dxf": "Croqui de Localização (SIRGAS 2000)",
  "00_Pendencias.txt": "Resumo de Pendências do Pacote",
  "00_Manifesto_Dossie.json": "Manifesto de Integridade do Dossiê",
};

const KNOWN_CHECKLIST_BY_KIND: Record<string, string> = {
  cpfl_anexo_e: "Anexo E oficial (GED 15303)",
  cpfl_anexo_f: "Anexo F oficial (GED 15303)",
  cpfl_anexo_g1: "Anexo G.1 oficial — Beneficiárias SCEE (GED 15303)",
  cpfl_anexo_g2: "Anexo G.2 oficial — Alteração de beneficiárias (GED 15303)",
};

const ANEXO_UPLOAD_LABELS: Record<string, string> = {
  neo_formulario: "Formulário Neoenergia (anexado)",
  neo_beneficiarias: "Planilha de beneficiárias (anexada)",
  neo_contrato: "Contrato social PJ (anexado)",
  identificacao_titular: "Identificação do titular (anexada)",
  procuracao_assinada: "Procuração assinada (anexada)",
  art_assinada: "ART/TRT emitida no conselho",
  entrance_photo: "Foto do padrão de entrada",
  breaker_photo: "Foto do disjuntor geral",
};

function looksTechnical(value: string): boolean {
  return (
    value.includes("_") ||
    value.includes("/") ||
    /\.(docx?|xlsx?|xlsm|pdf|dxf|csv|txt|json|zip)$/i.test(value) ||
    /Formul_rio/i.test(value)
  );
}

function humanizeFilename(raw: string): string {
  const base = raw.split("/").pop() || raw;
  const withoutExt = base.replace(/\.(docx?|xlsx?|xlsm|pdf|dxf|csv|txt|json|zip)$/i, "");
  const withoutPrefix = withoutExt.replace(/^\d+[A-Z]?_/, "");
  return withoutPrefix.replace(/[_]+/g, " ").replace(/\s*-\s*/g, " — ").replace(/\s+/g, " ").trim() || raw;
}

export function formatDocumentDisplayName(
  filename: string,
  fallbackTitle?: string | null,
): string {
  const cleanName = (filename || "").trim();
  const base = cleanName.split("/").pop() || cleanName;

  if (cleanName in KNOWN_DOCUMENT_LABELS) return KNOWN_DOCUMENT_LABELS[cleanName];
  if (base in KNOWN_DOCUMENT_LABELS) return KNOWN_DOCUMENT_LABELS[base];

  if (/^04_ART/i.test(base)) {
    return "ART/TRT do Responsável Técnico";
  }

  const anexoMatch = /^Anexos\/([^/]+)\//i.exec(cleanName);
  if (anexoMatch) {
    const kind = anexoMatch[1];
    return ANEXO_UPLOAD_LABELS[kind] ?? `Anexo ${humanizeFilename(kind)}`;
  }

  if (fallbackTitle && fallbackTitle.trim() && !looksTechnical(fallbackTitle.trim())) {
    return fallbackTitle.trim();
  }

  return humanizeFilename(cleanName);
}

export function cleanChecklistLabel(label: string, docKind?: string): string {
  if (docKind && docKind in KNOWN_CHECKLIST_BY_KIND) {
    return KNOWN_CHECKLIST_BY_KIND[docKind];
  }
  const trimmed = (label || "").trim();
  if (!trimmed) return "";

  const parenMatch = /^(.+?)\s*\(([^)]+)\)\s*$/.exec(trimmed);
  if (parenMatch) {
    const inside = parenMatch[2].trim();
    if (looksTechnical(inside)) {
      const mapped = KNOWN_DOCUMENT_LABELS[inside];
      if (mapped) return mapped;
      return parenMatch[1].trim();
    }
  }

  if (trimmed in KNOWN_DOCUMENT_LABELS) {
    return KNOWN_DOCUMENT_LABELS[trimmed];
  }

  return looksTechnical(trimmed) && /\.(docx?|xlsx?|xlsm|pdf|dxf)$/i.test(trimmed)
    ? formatDocumentDisplayName(trimmed)
    : trimmed;
}
