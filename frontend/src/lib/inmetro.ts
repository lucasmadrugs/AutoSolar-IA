export function isRegistryQuery(url?: string | null) {
  return Boolean(url?.startsWith("/equipment-assets/inmetro_consulta_"));
}

export function inmetroLabel(url?: string | null) {
  if (isRegistryQuery(url)) return "Consulta oficial do registro INMETRO";
  if (url?.startsWith("/equipment-assets/")) return "INMETRO · referência";
  return "Documento INMETRO";
}
