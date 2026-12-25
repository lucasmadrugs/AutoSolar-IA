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

function record(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}
const text = (value: unknown) => (typeof value === "string" ? value : "");
const positive = (value: unknown) =>
  typeof value === "number" && Number.isFinite(value) && value > 0 ? value : null;
const date = (value: unknown) => (Number.isFinite(Date.parse(text(value))) ? text(value) : null);
const digest = (value: unknown) => (/^[a-f0-9]{64}$/i.test(text(value)) ? text(value) : null);
const attestations: ArtAttestation[] = [
  "document_type",
  "identifier",
  "client_name",
  "engineer_name",
  "system_power_kwp",
];

function mirrorData(input: unknown) {
  const raw = record(input);
  const rt = record(raw.responsible);
  const site = record(raw.client_site);
  const eq = record(raw.quantification);
  return {
    document_type: raw.document_type === "ART" || raw.document_type === "TRT" ? raw.document_type : "",
    council_name: text(raw.council_name),
    protocol_number: text(raw.protocol_number),
    validation_code: text(raw.validation_code),
    activity_description: text(raw.activity_description),
    technical_observations: text(raw.technical_observations),
    contract_value_brl: positive(raw.contract_value_brl),
    scheduled_installation: text(raw.scheduled_installation),
    start_date: text(raw.start_date),
    expected_end_date: text(raw.expected_end_date),
    responsible: {
      engineer_name: text(rt.engineer_name),
      registration_number: text(rt.registration_number),
      professional_title: text(rt.professional_title),
      state: text(rt.state),
      rnp: text(rt.rnp),
    },
    client_site: {
      client_name: text(site.client_name),
      client_document: text(site.client_document),
      uc_number: text(site.uc_number),
      installation_address: text(site.installation_address),
      city: text(site.city),
      detected_state: text(site.detected_state),
      postal_code: text(site.postal_code),
      utility_company: text(site.utility_company),
    },
    quantification: {
      system_power_kwp: positive(eq.system_power_kwp),
      inverter_power_kw: positive(eq.inverter_power_kw),
      module_count: positive(eq.module_count),
      module_power_wp: positive(eq.module_power_wp),
      module_model: text(eq.module_model),
      inverter_model: text(eq.inverter_model),
      inverter_quantity: positive(eq.inverter_quantity),
      voltage_level: text(eq.voltage_level),
      connection_type: text(eq.connection_type),
      breaker_rating_a: positive(eq.breaker_rating_a),
      strings: positive(eq.strings),
    },
  };
}

type Review = ArtDraft["review"];

function readAttestations(value: unknown): ArtAttestation[] | null {
  if (!Array.isArray(value) || !value.every((item) => attestations.includes(item))) return null;
  return new Set(value).size === value.length ? value : null;
}

function comparisonText(key: string, value: string) {
  if (!value) return "";
  if (key === "client_document") return "••••••" + value.slice(-2);
  if (key === "validation_code") return "••••";
  return value;
}

function readRows(value: unknown) {
  const rows: Review["rows"] = [];
  const keys = new Set<string>();
  if (Array.isArray(value)) {
    for (const item of value) {
      const { key, label, project, document, state } = record(item);
      if (
        typeof key !== "string" ||
        !key ||
        keys.has(key) ||
        typeof label !== "string" ||
        !label ||
        typeof project !== "string" ||
        typeof document !== "string" ||
        (state !== "confere" && state !== "divergente" && state !== "nao_verificado")
      )
        continue;
      keys.add(key);
      rows.push({
        key,
        label,
        state,
        project: comparisonText(key, project),
        document: comparisonText(key, document),
      });
    }
  }
  return { rows, complete: Array.isArray(value) && rows.length > 0 && rows.length === value.length };
}

function normalizeReview(input: unknown, draft: ReturnType<typeof mirrorData>): Review {
  const raw = record(input);
  const { rows, complete } = readRows(raw.rows);
  const required = readAttestations(raw.required_attestations);
  const attested = readAttestations(raw.attested_items);
  const hash = digest(raw.sha256);
  const fingerprint = digest(raw.fingerprint) ?? "";
  const fileUrl = text(raw.file_url);
  const attachment = {
    sha256: hash,
    fingerprint,
    file_url: fileUrl.startsWith("/api/v1/storage/asset?") ? fileUrl : null,
    original_filename: text(raw.original_filename) || null,
    uploaded_at: date(raw.uploaded_at),
    file_size: positive(raw.file_size),
  };
  // Começa pendente. Nenhum campo ausente pode equivaler a uma dispensa ou aceite.
  const pending: Review = {
    ...attachment,
    rows,
    required: raw.required !== false,
    blocked: true,
    can_confirm: false,
    state: "revisar",
    reviewed_at: null,
    required_attestations: required ?? [],
    attested_items: [],
    message: "Dados de conferência incompletos. Reabra a etapa RT e confira o documento.",
  };
  const message = text(raw.message);
  if (!Object.keys(raw).length) return pending;
  if (raw.state === "divergente" || rows.some((row) => row.state === "divergente")) {
    return {
      ...pending,
      state: "divergente",
      message: "Há divergência entre o PDF e o projeto. Corrija a origem ou substitua o PDF.",
    };
  }
  if (raw.state === "ausente" && !raw.sha256 && !raw.original_filename && !raw.file_url) {
    return {
      ...pending,
      state: "ausente",
      blocked: raw.required !== false || raw.blocked !== false,
      message: message || "Anexe a ART/TRT emitida no conselho.",
    };
  }
  if (
    raw.state === "indisponivel" ||
    (!hash && (raw.original_filename || raw.file_url || raw.sha256 || raw.state === "conferido"))
  ) {
    return {
      ...pending,
      state: "indisponivel",
      message: "O PDF está indisponível ou sem hash de conferência. Anexe novamente o documento emitido.",
    };
  }
  if (
    !hash ||
    !fingerprint ||
    !attachment.original_filename ||
    !attachment.file_url ||
    !attachment.uploaded_at ||
    !attachment.file_size
  ) {
    return {
      ...pending,
      message: "Dados do anexo incompletos. Reabra a etapa RT ou anexe novamente o PDF emitido.",
    };
  }
  const typeRead = rows.some(
    (row) => row.key === "document_type" && row.state === "confere" && row.document.trim(),
  );
  if (
    !complete ||
    !required ||
    !attested ||
    ((!typeRead || required.length > 0) && required.length !== attestations.length) ||
    typeof raw.required !== "boolean" ||
    typeof raw.can_confirm !== "boolean" ||
    typeof raw.blocked !== "boolean" ||
    !message.trim()
  )
    return pending;

  const sourceComplete =
    draft.document_type &&
    draft.responsible.engineer_name.trim() &&
    draft.responsible.registration_number.trim() &&
    draft.client_site.client_name.trim() &&
    draft.client_site.installation_address.trim() &&
    draft.quantification.system_power_kwp;
  if (!sourceComplete)
    return {
      ...pending,
      message: "Complete os dados do responsável, titular, instalação e potência antes da conferência.",
    };
  if (!draft.protocol_number.trim() && !draft.validation_code.trim())
    return { ...pending, message: "Salve o número ou código antes de confirmar." };

  const reviewed = date(raw.reviewed_at);
  if (
    raw.state === "conferido" &&
    !raw.blocked &&
    !raw.can_confirm &&
    reviewed &&
    required.every((item) => attested.includes(item))
  ) {
    return {
      ...pending,
      state: "conferido",
      message,
      blocked: false,
      reviewed_at: reviewed,
      attested_items: attested,
    };
  }
  if ((raw.state === "manual" || raw.state === "revisar") && raw.blocked) {
    return { ...pending, state: raw.state, message, can_confirm: raw.can_confirm };
  }
  return pending;
}

// Projeta apenas o contrato exibido. Histórico e outros metadados internos não
// são necessários para editar a versão atual e nunca são reenviados pelo espelho.
export function normalizeArtDraft(input: unknown) {
  const draft = mirrorData(input);
  return { ...draft, review: normalizeReview(record(input).review, draft) };
}

export function mirrorGroups(input: unknown) {
  const draft = mirrorData(input);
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
        field("cliente_uc", "client_document", "CPF/CNPJ", comparisonText("client_document", doc)),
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

export function activityText(input: unknown) {
  const draft = record(input);
  return text(draft.activity_description ?? draft.technical_observations);
}

export function allowReplacement(review: ArtDraft["review"], ask: (message: string) => boolean) {
  return (
    (!review?.sha256 && !review?.original_filename && !review?.file_url) ||
    ask(
      "Substituir este PDF? A identificação e a conferência precisarão ser refeitas. O projeto pode sair do estado pronto. Mantemos até cinco versões anteriores.",
    )
  );
}

export function confirmationReason(review: ArtDraft["review"], dirty: boolean, attested: ArtAttestation[]) {
  if (dirty) return "Salve o número ou código antes de confirmar.";
  if (!review?.can_confirm || !Array.isArray(review.required_attestations) || review.state === "divergente")
    return text(review?.message) || "Conferência pendente. Reabra a etapa RT.";
  if (review.required_attestations.some((key) => !attested.includes(key)))
    return "Abra o documento e marque cada item conferido antes de confirmar.";
  return "";
}

export function omittedFields(groups: ReturnType<typeof mirrorGroups>, description: string) {
  const missing = groups.flatMap((g) => g.fields.filter((f) => !f.value.trim()).map((f) => f.label));
  if (!text(description).trim()) missing.push("Descrição da atividade");
  return missing;
}

export function copyBlock(groups: ReturnType<typeof mirrorGroups>, description: string) {
  const missing = omittedFields(groups, description);
  return [
    ...(missing.length ? ["Campos omitidos por falta de dados — " + missing.join(", ")] : []),
    ...groups.flatMap((g) => g.fields.filter((f) => f.value).map((f) => f.label + ": " + f.value)),
    text(description).trim(),
  ]
    .filter(Boolean)
    .join("\n");
}

export async function copyValue(text: string, clipboard: Pick<Clipboard, "writeText">) {
  await clipboard.writeText(text);
}
