import type { ArtDraft, ArtAttestation } from "./types";

type Origin = "perfil" | "cliente_uc" | "equipamentos" | "proposta" | "conselho";
type MirrorField = { key: string; label: string; value: string; origin: Origin };
function field(
  origin: Origin,
  key: string,
  label: string,
  value?: string | number | null,
  unit = "",
): MirrorField {
  return { origin, key, label, value: value ? String(value) + unit : "" };
}

export function mirrorGroups(draft: ArtDraft) {
  const { responsible: rt, client_site: site, quantification: eq } = draft;
  const doc = site.client_document;
  return [
    {
      title: "Responsável técnico",
      fields: [
        field("perfil", "document_type", "Documento", draft.document_type),
        field("perfil", "council_name", "Conselho", draft.council_name),
        field("perfil", "engineer_name", "Nome do RT", rt.engineer_name),
        field("perfil", "registration_number", "Registro", rt.registration_number),
        field("perfil", "state", "UF do registro", rt.state),
        field("perfil", "professional_title", "Título profissional", rt.professional_title),
        field("perfil", "rnp", "RNP", rt.rnp),
      ],
    },
    {
      title: "Contratante e instalação",
      fields: [
        field("cliente_uc", "client_name", "Titular", site.client_name),
        field("cliente_uc", "client_document", "CPF/CNPJ", doc ? "••••••" + doc.slice(-2) : ""),
        field("cliente_uc", "uc_number", "Unidade consumidora", site.uc_number),
        field("cliente_uc", "utility_company", "Concessionária", site.utility_company),
        field("cliente_uc", "installation_address", "Endereço da obra", site.installation_address),
        field("cliente_uc", "installation_address", "Cidade", site.city),
        field("cliente_uc", "installation_address", "UF da obra", site.detected_state),
        field("cliente_uc", "installation_address", "CEP", site.postal_code),
      ],
    },
    {
      title: "Dados técnicos",
      fields: [
        field("equipamentos", "system_power_kwp", "Gerador", eq.system_power_kwp, " kWp"),
        field("equipamentos", "module_count", "Quantidade de módulos", eq.module_count),
        field("equipamentos", "module_model", "Modelo dos módulos", eq.module_model),
        field("equipamentos", "module_power_wp", "Potência por módulo", eq.module_power_wp, " Wp"),
        field("equipamentos", "inverter_power_kw", "Potência CA", eq.inverter_power_kw, " kW"),
        field("equipamentos", "inverter_quantity", "Quantidade de inversores", eq.inverter_quantity),
        field("equipamentos", "inverter_model", "Modelo dos inversores", eq.inverter_model),
        field("cliente_uc", "grid_voltage", "Tensão", eq.voltage_level),
        field("cliente_uc", "connection_type", "Ligação", eq.connection_type),
        field("equipamentos", "breaker_rating_a", "Disjuntor CA", eq.breaker_rating_a, " A"),
        field("equipamentos", "strings", "Strings", eq.strings),
      ],
    },
    {
      title: "Contrato e prazo",
      fields: [
        field(
          "proposta",
          "price",
          "Preço informado na proposta",
          draft.contract_value_brl?.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }),
        ),
        ...(draft.scheduled_installation
          ? [
              field(
                "conselho",
                "scheduled_installation",
                "Instalação agendada no CRM",
                draft.scheduled_installation,
              ),
            ]
          : []),
        field("conselho", "start_date", "Início previsto", draft.start_date),
        field("conselho", "expected_end_date", "Término previsto", draft.expected_end_date),
      ],
    },
  ];
}

export function activityText(draft: ArtDraft) {
  return draft.activity_description ?? draft.technical_observations;
}

export function allowReplacement(review: ArtDraft["review"], ask: (message: string) => boolean) {
  return (
    !review.sha256 ||
    ask(
      "Substituir este PDF? A identificação e a conferência precisarão ser refeitas. O projeto pode sair do estado pronto. Mantemos até cinco versões anteriores.",
    )
  );
}

export function confirmationReason(review: ArtDraft["review"], dirty: boolean, attested: ArtAttestation[]) {
  if (dirty) return "Salve o número ou código antes de confirmar.";
  if (!review.can_confirm) return review.message;
  if (review.required_attestations.some((key) => !attested.includes(key)))
    return "Abra o documento e marque cada item conferido antes de confirmar.";
  return "";
}

export function omittedFields(groups: ReturnType<typeof mirrorGroups>, description: string) {
  const missing = groups.flatMap((g) => g.fields.filter((f) => !f.value.trim()).map((f) => f.label));
  if (!description.trim()) missing.push("Descrição da atividade");
  return missing;
}

export function copyBlock(groups: ReturnType<typeof mirrorGroups>, description: string) {
  const missing = omittedFields(groups, description);
  return [
    ...(missing.length ? ["Campos omitidos por falta de dados — " + missing.join(", ")] : []),
    ...groups.flatMap((g) => g.fields.filter((f) => f.value).map((f) => f.label + ": " + f.value)),
    description.trim(),
  ]
    .filter(Boolean)
    .join("\n");
}

export async function copyValue(text: string, clipboard: Pick<Clipboard, "writeText">) {
  await clipboard.writeText(text);
}
