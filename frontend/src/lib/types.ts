import type { Bom, Configuration, KitSelection } from "./bom";
export const UTILITY_COMPANIES = [
  "CPFL Paulista",
  "Enel SP",
  "Cemig-D",
  "Energisa MT",
  "Neoenergia Coelba",
  "Copel-DIS",
  "Celesc-DIS",
  "Equatorial GO",
  "Light",
  "EDP SP",
] as const;

export type UtilityCompany = string;

export const CONNECTION_TYPES = ["Monofásico", "Bifásico", "Trifásico"] as const;
export type ConnectionType = (typeof CONNECTION_TYPES)[number];

export const PROFESSIONAL_TITLES = [
  "Engenheiro Eletricista",
  "Técnico em Eletrotécnica",
  "Engenheiro de Energia",
  "Engenheiro de Controle e Automação",
] as const;

export const MODULE_POWER_OPTIONS = [550, 555, 585, 610] as const;

export const ROOF_STRUCTURE_TYPES = [
  "Telhado Cerâmico",
  "Telhado Metálico / Trapezoidal",
  "Telhado Fibrocimento",
  "Laje (Triângulo Alumínio)",
  "Solo / Usina",
] as const;

export type RoofStructureType = (typeof ROOF_STRUCTURE_TYPES)[number] | string;

export type InverterTopologyType = "string" | "micro" | "hybrid" | "mlpe";

export type ProposalDesignTemplate =
  | "solar_tech"
  | "executive_clean"
  | "bold_energy"
  | "technical_classic";

export type ProposalDetailMode = "simple" | "detailed";

export interface ProposalBrandingConfig {
  proposal_type: ProposalDetailMode;
  design_template: ProposalDesignTemplate;
  primary_color: string;
  accent_color: string;
  highlight_color: string;
  show_company_logo: boolean;
  default_terms?: Omit<ProposalTerms, "contract" | "downside_pct"> | null;
}

export interface TechnicalProfile {
  id: string;
  company_name: string;
  cnpj: string;
  logo_url: string | null;
  phone: string;
  address: string;
  engineer_name: string;
  professional_title: string;
  registration_number: string;
  rnp: string;
  signature_url: string | null;
  proposal_branding?: ProposalBrandingConfig;
  is_complete: boolean;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface TechnicalProfileInput {
  company_name: string;
  cnpj: string;
  logo_url: string | null;
  phone: string;
  address: string;
  engineer_name: string;
  professional_title: string;
  registration_number: string;
  rnp: string;
  signature_url: string | null;
  proposal_branding?: ProposalBrandingConfig;
}

export interface AssetUploadResponse {
  asset_type: "logo" | "signature";
  file_url: string;
  original_filename: string;
  content_type: string;
  file_size: number;
  has_transparency: boolean | null;
  warning: string | null;
}

export interface MonthlyConsumptionItem {
  month: string;
  kwh: number;
  origin?: "lido" | "estimado" | "ausente";
}

export interface UploadedFileRef {
  category: "invoice" | "complementary";
  original_filename: string;
  stored_filename: string;
  content_type: string;
  file_size: number;
  file_url: string;
  storage_provider?: string;
  storage_key?: string;
}

export interface QuickSizingRequest {
  installation_address?: string;
  utility_company: UtilityCompany;
  connection_type: ConnectionType;
  tariff_brl_kwh: number;
  consumption_history: MonthlyConsumptionItem[];
  average_consumption_kwh?: number;
  module_power_wp: number;
  performance_ratio?: number;
  cable_distance_m?: number;
  module_doc_id?: string | null;
  inverter_doc_id?: string | null;
  module_count_override?: number | null;
  inverter_quantity?: number | null;
  dc_cable_distance_m?: number;
  min_ambient_temp_c?: number;
  structure_type?: RoofStructureType;
}

export interface QuickSizingResponse {
  irradiation_detail?: string | null;
  irradiation_source?: string;
  bom?: Bom;
  utility_company: string;
  connection_type: string;
  nominal_voltage_v: number;
  hsp_kwh_m2_day: number;
  performance_ratio: number;
  availability_cost_kwh: number;
  average_consumption_kwh: number;
  compensable_consumption_kwh: number;
  system_power_kwp: number;
  module_power_wp: number;
  module_model: string;
  module_brand?: string;
  module_technology?: string;
  module_count: number;
  estimated_roof_area_m2: number;
  estimated_monthly_generation_kwh: number;
  estimated_annual_generation_kwh: number;
  energy_offset_percent: number;
  selected_module_doc_id?: string | null;
  module_voc_v?: number;
  module_vmpp_v?: number;
  module_isc_a?: number;
  module_imp_a?: number;
  module_beta_voc?: number;
  module_efficiency_pct?: number;
  module_inmetro_registry?: string;
  module_datasheet_url?: string | null;
  module_inmetro_url?: string | null;
  selected_inverter_doc_id?: string | null;
  inverter_model: string;
  inverter_brand: string;
  inverter_type?: InverterTopologyType | string;
  inverter_quantity?: number;
  inverter_unit_power_kw?: number;
  inverter_power_kw: number;
  inverter_phase: string;
  inverter_mppt_count: number;
  inverter_max_dc_v?: number;
  dc_voltage_limit_v?: number;
  inverter_mppt_range_v?: string;
  inverter_max_input_current_a?: number;
  inverter_inmetro_registry?: string;
  inverter_datasheet_url?: string | null;
  inverter_inmetro_url?: string | null;
  fdi_percent: number;
  fdi_status?: "ok" | "warning" | "error";
  string_configuration: string;
  voc_max_corrected_v?: number;
  voc_within_limit?: boolean;
  mppt_current_compatible?: boolean;
  phase_compatible?: boolean;
  dc_voltage_drop_percent?: number;
  dc_cable_distance_m?: number;
  ac_cable_distance_m?: number;
  min_ambient_temp_c?: number;
  structure_type?: string;
  nominal_ac_current_a: number;
  design_ac_current_a: number;
  breaker_rating_a: number;
  breaker_poles: string;
  breaker_specification: string;
  ac_cable_section_mm2: number;
  ac_cable_specification: string;
  voltage_drop_percent: number;
  dc_cable_section_mm2: number;
  dc_cable_specification: string;
  dps_specification: string;
  tariff_brl_kwh: number;
  estimated_monthly_savings_brl: number;
  estimated_annual_savings_brl: number;
  estimated_25y_savings_brl: number;
  estimated_capex_brl: number;
  estimated_payback_years: number | null;
  co2_avoided_kg_year: number;
  engineering_notes: string[];
}

export interface StructuredAddress {
  street: string;
  number: string;
  complement: string;
  district: string;
  city: string;
  state: string;
  postal_code: string;
}

export type FieldOrigin = "fatura" | "manual" | "cliente_existente" | "calculo" | "padrao" | "importacao" | "legado";
export type FieldState = "candidato" | "confirmado" | "estimado" | "divergente" | "bloqueado";

export interface FieldProvenance {
  valor: unknown;
  origem: FieldOrigin;
  estado: FieldState;
  confianca: number;
  anexo_id?: string | null;
  evidencia?: string | null;
  versao_extrator?: string | null;
  extraido_em?: string | null;
  confirmado_por?: string | null;
  confirmado_em?: string | null;
  valor_anterior?: unknown;
}

export interface ExtractedInvoiceData {
  due_date?: string;
  current_consumption_kwh?: number | null;
  codes?: string[];
  fields?: Record<string, {
    state: "lido" | "revisar" | "nao_localizado" | "estimado";
    engine: string;
    alternative?: unknown;
    confidence?: number | null;
    reason: string;
  }>;
  mailing_address?: string;
  client_name: string;
  client_document: string;
  uc_number?: string;
  uc_valid?: boolean | null;
  uc_validation_error?: string | null;
  consumer_class?: string;
  subgroup?: string;
  nominal_voltage?: string;
  reference_month?: string;
  installation_address: string;
  installation_address_structured?: StructuredAddress | null;
  mailing_address_structured?: StructuredAddress | null;
  utility_company: UtilityCompany;
  connection_type: ConnectionType | null;
  connection_type_is_default?: boolean;
  tariff_brl_kwh: number;
  tariff_type?: "lida" | "calculada" | "padrao";
  consumption_history: MonthlyConsumptionItem[];
  average_consumption_kwh: number;
  manual_reading_required?: boolean;
  extractor_version?: string;
}

export interface InvoiceExtractionResponse {
  extraction_status: "success" | "partial" | "fallback";
  extraction_method: "pdf_text" | "ocr_hybrid" | "ocr_tesseract" | "ai_vision" | "manual_fallback";
  confidence_score: number;
  warnings: string[];
  raw_text_preview?: string | null;
  attachment: UploadedFileRef;
  extracted: ExtractedInvoiceData;
  field_provenance?: Record<string, FieldProvenance>;
  quick_sizing: QuickSizingResponse | null;
}

export interface FieldDiffItem {
  campo: string;
  rotulo: string;
  valor_atual: unknown;
  origem_atual?: FieldOrigin | null;
  estado_atual?: FieldState | null;
  valor_lido: unknown;
  confianca_lida: number;
  acao_sugerida:
    | "preencher_candidato"
    | "sugerir_baixa_confianca"
    | "manter_atual_confirmado"
    | "exigir_escolha"
    | "ignorar_estimativa";
  motivo: string;
  bloqueante: boolean;
}

export interface WrongBillAlert {
  codigo: "UC_DIVERGENTE" | "DOCUMENTO_DIVERGENTE" | "DISTRIBUIDORA_DIVERGENTE";
  severidade: "critico";
  campo: string;
  valor_atual: string;
  valor_lido: string;
  mensagem: string;
}

export interface InvoiceMergePreviewResponse {
  project_id: string;
  attachment?: UploadedFileRef | null;
  extracted: ExtractedInvoiceData;
  field_provenance: Record<string, FieldProvenance>;
  diffs: FieldDiffItem[];
  wrong_bill_alerts: WrongBillAlert[];
  auto_fillable_fields: string[];
  requires_confirmation: boolean;
}

export interface InvoiceMergeDecision {
  campo: string;
  escolha: "usar_lido" | "manter_atual" | "confirmar_candidato";
}

export interface InvoiceMergeApplyRequest {
  extracted: ExtractedInvoiceData;
  field_provenance: Record<string, FieldProvenance>;
  attachment?: UploadedFileRef | null;
  decisions: InvoiceMergeDecision[];
  confirmar_fatura_divergente: boolean;
}

export interface InvoiceMergeApplyResponse {
  project_id: string;
  project_versao?: number;
  updated_fields: string[];
  kept_fields: string[];
  pending_divergences: string[];
  wrong_bill_alerts: WrongBillAlert[];
  field_provenance: Record<string, FieldProvenance>;
}

export interface ProjectAttachment {
  id: string;
  integrador_id?: string | null;
  category: string;
  original_filename: string;
  stored_filename: string;
  content_type: string;
  file_size: number;
  storage_provider?: string;
  storage_key?: string;
  file_url: string;
  created_at: string;
}

export const CRM_STAGES = [
  "Dimensionado", "Contato", "Aceite", "Contrato", "Pagamento",
  "Instalação Agendada", "Instalado", "Concluído",
] as const;
export type CrmStage = (typeof CRM_STAGES)[number];

export interface CrmUpdate {
  data_contato: string | null;
  data_aceite: string | null;
  data_contrato: string | null;
  data_pagamento: string | null;
  data_instalacao: string | null;
  data_concluido: string | null;
  instalado: boolean;
  aceite: boolean;
  contrato: boolean;
  pagamento: boolean;
  concluido: boolean;
  observacoes: string | null;
}

export interface ProjectCrm extends CrmUpdate {
  projeto_id: string;
  project_versao?: number;
  etapa_atual: CrmStage;
}

export type ProjectListItem = Pick<Project,
  | "id"
  | "code"
  | "status"
  | "client_name"
  | "client_document"
  | "installation_address"
  | "utility_company"
  | "connection_type"
  | "crm_etapa"
  | "data_instalacao"
  | "system_power_kwp"
  | "module_count"
  | "module_power_wp"
  | "inverter_power_kw"
  | "inverter_model"
  | "estimated_monthly_savings_brl"
  | "project_price_brl"
  | "project_price_is_estimate"
  | "created_at"
> & { attachment_count: number };

export interface Project {
  location: SavedLocation;
  revisao_distribuidora_pendente: boolean;
  id: string;
  integrador_id: string;
  cliente_id: string | null;
  anonimizado_lgpd: boolean;
  code: string;
  status: string;
  versao: number;
  updated_by?: string | null;
  updated_by_name?: string | null;
  last_saved_section?: string | null;
  draft_etapa?: EtapaFluxoId | null;
  draft_subetapa?: string | null;
  crm_etapa: CrmStage;
  data_instalacao: string | null;
  project_price_brl: number;
  project_price_is_estimate: boolean;
  technical_profile_id: string | null;
  client_name: string;
  client_document: string;
  client_phone?: string;
  client_email?: string;
  installation_address: string;
  utility_company: UtilityCompany;
  connection_type: ConnectionType;
  tariff_brl_kwh: number;
  consumption_history: MonthlyConsumptionItem[];
  average_consumption_kwh: number;
  module_power_wp: number;
  system_power_kwp: number;
  module_count: number;
  inverter_model: string;
  inverter_power_kw: number;
  breaker_rating_a: number;
  ac_cable_section_mm2: number;
  dc_cable_section_mm2: number;
  estimated_monthly_generation_kwh: number;
  estimated_monthly_savings_brl: number;
  estimated_annual_savings_brl: number;
  sizing_details: QuickSizingResponse;
  homologation_config?: Record<string, unknown>;
  notes: string | null;
  attachments: ProjectAttachment[];
  created_at: string;
  updated_at: string;
}

export type KitSite = Pick<ProjectCreateInput,
  "installation_address" | "utility_company" | "connection_type" | "tariff_brl_kwh" |
  "consumption_history" | "module_power_wp"
>;

export interface ProjectCreateInput {
  location?: SiteLocation;
  kit?: KitSelection & { revisao: string };
  client_name: string;
  client_document: string;
  client_phone?: string;
  client_email?: string;
  uc_number?: string;
  consumer_class?: string;
  subgroup?: string;
  grid_voltage?: string;
  reference_month?: string;
  mailing_address?: string;
  installation_address_structured?: StructuredAddress | null;
  mailing_address_structured?: StructuredAddress | null;
  invoice_acceptances?: string[];
  field_provenance?: Record<string, FieldProvenance>;
  installation_address: string;
  utility_company: UtilityCompany;
  connection_type: ConnectionType;
  tariff_brl_kwh: number;
  consumption_history: MonthlyConsumptionItem[];
  module_power_wp: number;
  module_doc_id?: string | null;
  inverter_doc_id?: string | null;
  module_count_override?: number | null;
  inverter_quantity?: number | null;
  performance_ratio?: number;
  cable_distance_m?: number;
  dc_cable_distance_m?: number;
  min_ambient_temp_c?: number;
  structure_type?: RoofStructureType;
  notes?: string;
  attachments: UploadedFileRef[];
}

export type SolarSource = "regional" | "nasa";

export interface SolarSeries {
  monthly: number[];
  inclined: number[];
  hsp: number;
  inclined_hsp: number;
  temperatures: number[] | null;
  revision: string;
}

export interface SolarHistoryData {
  city: string;
  state: string;
  cep: string | null;
  regional_scope: "municipal" | "estadual";
  regional_area: string;
  region: string;
  nasa_status: "fetched" | "cached" | "saved" | "previous" | "error" | "no_point";
  nasa_issue: string | null;
  nasa_period: string | null;
  nasa_queried_on: string | null;
  nasa_url: string | null;
  lat: number | null;
  lon: number | null;
  origin: "confirmado" | "cep" | "municipio" | "uf";
  warnings: string[];
  tilt: number;
  azimuth: number;
  regional: SolarSeries;
  nasa: SolarSeries | null;
  active: SolarSource;
}

export interface ProjectUpdateInput {
  irradiation?: { source: SolarSource; revision: string };
  location?: SiteLocation;
  invoice?: UploadedFileRef;
  bom?: Configuration;
  client_name?: string;
  client_document?: string;
  client_phone?: string;
  client_email?: string;
  uc_number?: string;
  consumer_class?: string;
  subgroup?: string;
  installation_address?: string;
  utility_company?: UtilityCompany;
  connection_type?: ConnectionType;
  tariff_brl_kwh?: number;
  consumption_history?: MonthlyConsumptionItem[];
  module_power_wp?: number;
  module_doc_id?: string | null;
  inverter_doc_id?: string | null;
  module_count_override?: number | null;
  inverter_quantity?: number | null;
  performance_ratio?: number;
  cable_distance_m?: number;
  dc_cable_distance_m?: number;
  min_ambient_temp_c?: number;
  structure_type?: RoofStructureType;
  status?: string;
  notes?: string;
  draft_mode?: boolean;
  versao_base?: number;
  mutation_id?: string;
}

export interface MonthlyFinancialSummary {
  month: string;
  revenue_brl: number;
  gross_profit_brl: number;
  paid_projects: number;
  estimated_projects: number;
}

export interface DashboardSummary {
  total_projects: number;
  total_power_kwp: number;
  total_modules: number;
  total_monthly_savings_brl: number;
  total_annual_savings_brl: number;
  average_system_kwp: number;
  profile_complete: boolean;
  profile_company_name: string | null;
  profile_engineer_name: string | null;
  recent_projects: Project[];
  monthly_financials: MonthlyFinancialSummary[];
}

export type ContractKind = "contract" | "mandate" | "delivery" | "amendment";

export interface ContractTerms {
  mode?: "cash" | "direct" | "bank" | "services" | null;
  representative?: string;
  authority?: string;
  client_representative?: string;
  client_authority?: string;
  payment_method?: string;
  first_due?: string;
  installments?: number | null;
  bank?: string;
  service_price_brl?: number | null;
  suppliers?: string;
  venue?: string;
  witness_one?: string;
  witness_two?: string;
  battery_warranty_months?: number | null;
  battery_limits?: string;
  priority_loads?: string;
  excluded_loads?: string;
  battery_location?: string;
  mandate_days?: number | null;
  original_revision?: number | null;
  change?: string;
  new_price_brl?: number | null;
  new_days?: number | null;
}

export interface ProposalTerms {
  contract: ContractTerms;
  sales_consultant: string;
  included_services: string;
  exclusions: string;
  price_adjustment: string;
  installation_days: number | null;
  workmanship_months: number | null;
  offer_cash: boolean;
  finance_months: number | null;
  card_terms: string;
  downside_pct: number | null;
}

export interface ProposalConfigInput extends Partial<ProposalTerms> {
  base_cost_brl?: number;
  margin_percent?: number;
  final_price_brl?: number;
  cash_discount_percent?: number;
  validity_days?: number;
  cip_monthly_brl?: number;
  energy_inflation_annual_pct?: number;
  discount_rate_annual_pct?: number;
  simultaneity_pct?: number;
  system_losses_pct?: number;
  financing_monthly_rate_pct?: number;
  proposal_title?: string;
  commercial_notes?: string;
  proposal_type?: ProposalDetailMode;
  design_template?: ProposalDesignTemplate;
  primary_color?: string;
  accent_color?: string;
  highlight_color?: string;
  show_company_logo?: boolean;
}

export interface MonthlyEnergyComparison {
  month: string;
  consumption_kwh: number;
  generation_kwh: number;
  bill_without_solar_brl: number;
  bill_with_solar_brl: number;
  monthly_savings_brl: number;
}

export interface CashFlowYearRow {
  year_index: number;
  calendar_year: number;
  fio_b_transition_pct: number;
  generation_kwh: number;
  tariff_brl_kwh: number;
  annual_savings_brl: number;
  om_cost_brl: number;
  net_cash_flow_brl: number;
  cumulative_simple_brl: number;
  cumulative_discounted_brl: number;
}

export interface FinancingOption {
  months: number;
  monthly_rate_pct: number;
  installment_brl: number;
  total_paid_brl: number;
  monthly_net_delta_brl: number;
}

export interface EquipmentScopeItem {
  category: string;
  brand: string;
  model: string;
  quantity: string;
  warranty: string;
}

export interface ProposalAnalysis extends ProposalTerms {
  export_issues: string[];
  export_warnings?: string[];
  price_entered: boolean;
  irradiation_detail?: string | null;
  irradiation_source: string;
  zero_export: boolean;
  partial_budget: boolean;
  project_id: string;
  project_versao?: number;
  project_code: string;
  proposal_title: string;
  generated_at_br: string;
  valid_until_br: string;
  detected_location: string;
  detected_state: string;
  hsp_annual_avg: number;
  system_losses_pct: number;
  performance_ratio: number;
  base_cost_brl: number;
  margin_percent: number;
  final_price_brl: number;
  price_per_wp_brl: number;
  cash_discount_percent: number;
  cash_price_brl: number;
  validity_days: number;
  base_year: number;
  fio_b_share_pct: number;
  fio_b_year1_transition_pct: number;
  simultaneity_pct: number;
  availability_cost_kwh: number;
  cip_monthly_brl: number;
  energy_inflation_annual_pct: number;
  discount_rate_annual_pct: number;
  avg_monthly_consumption_kwh: number;
  avg_monthly_generation_kwh: number;
  annual_generation_year1_kwh: number;
  avg_bill_without_solar_brl: number;
  avg_bill_with_solar_brl: number;
  bill_reduction_pct: number;
  avg_monthly_savings_brl: number;
  annual_savings_year1_brl: number;
  total_25y_savings_brl: number;
  net_profit_25y_brl: number | null;
  simple_payback_years: number | null;
  simple_payback_label: string;
  discounted_payback_years: number | null;
  discounted_payback_label: string;
  irr_annual_pct: number | null;
  npv_brl: number | null;
  co2_avoided_25y_tons: number;
  trees_equivalent_25y: number;
  monthly_comparison: MonthlyEnergyComparison[];
  cash_flow_25y: CashFlowYearRow[];
  equipment_scope: EquipmentScopeItem[];
  financing_options: FinancingOption[];
  commercial_notes: string;
  branding: ProposalBrandingConfig;
  legal_references: string[];
}

export type ArtAttestation = "document_type" | "identifier" | "client_name" | "engineer_name" | "system_power_kwp";

export interface ArtConfigInput {
  activity_description?: string;
  attested_items?: ArtAttestation[];
  protocol_number?: string;
  validation_code?: string;
  confirm_review?: boolean;
  review_fingerprint?: string;
  review_sha256?: string;
  draft_mode?: boolean;
}

export interface ArtDraft {
  activity_description: string | null;
  project_id: string;
  project_versao?: number;
  document_type: "ART" | "TRT" | "";
  council_name: string;
  protocol_number: string;
  validation_code: string;
  contract_value_brl: number | null;
  scheduled_installation: string;
  start_date: string;
  expected_end_date: string;
  technical_observations: string;
  responsible: {
    engineer_name: string;
    professional_title: string;
    registration_number: string;
    state: string;
    rnp: string;
  };
  client_site: {
    client_name: string;
    client_document: string;
    uc_number: string;
    installation_address: string;
    city: string;
    detected_state: string;
    postal_code: string;
    utility_company: string;
  };
  quantification: {
    system_power_kwp: number;
    inverter_power_kw: number;
    module_count: number;
    module_power_wp: number;
    module_model: string;
    inverter_model: string;
    inverter_quantity: number;
    voltage_level: string;
    connection_type: string;
    breaker_rating_a: number | null;
    strings: number;
  };
  review: {
    state: "conferido" | "divergente" | "manual" | "revisar" | "ausente" | "indisponivel";
    required: boolean;
    blocked: boolean;
    can_confirm: boolean;
    required_attestations: ArtAttestation[];
    attested_items: ArtAttestation[];
    message: string;
    fingerprint: string;
    sha256: string | null;
    file_url: string | null;
    original_filename: string | null;
    uploaded_at: string | null;
    file_size: number | null;
    reviewed_at: string | null;
    rows: Array<{
      key: string;
      label: string;
      project: string;
      document: string;
      state: "confere" | "divergente" | "nao_verificado";
    }>;
  };
}

export type UnifilarMode = "simplified" | "complete" | "multifilar";
export type SheetFormat = "A1" | "A2" | "A3" | "A4";

export interface UnifilarRequest {
  orientacao?: "paisagem" | "retrato";
  mode?: UnifilarMode;
  sheet_format?: SheetFormat;
  utility_override?: UtilityCompany | null;
  include_string_box?: boolean;
  force_visible_ac_disconnect?: boolean | null;
}

export interface ZoneEdit {
  ativo?: boolean | null;
  desbloqueado?: boolean;
  values?: Record<string, string>;
}

export type DiagramEdits = Record<string, ZoneEdit>;

export interface DiagramZone {
  zone_id: string;
  zone_type: string;
  label: string;
  group: string;
  bbox: { x: number; y: number; w: number; h: number };
  z_index: number;
  state: "ativo" | "opcional_oculto" | "slot_insercao";
  removable: boolean;
  locked_by_norm: boolean;
  required_fields: string[];
  values: Record<string, string>;
  fields_schema: {
    key: string;
    label: string;
    type: "text" | "select";
    options: string[];
    max_length: number;
  }[];
}

export interface EditorManifest {
  schema_version: 1;
  revisao: number;
  variante: string;
  projeto_id: string;
  project_versao?: number;
  concessionaria_slug: string;
  modelo_id: string;
  origem_layout: "modelo_oficial_reproduzido" | "conforme_texto_norma" | "universal_fallback";
  personalizado: boolean;
  preview_watermark_applied?: boolean;
  canvas: {
    formato: SheetFormat;
    orientacao: "paisagem" | "retrato";
    width_mm: number;
    height_mm: number;
    aspect_ratio: number;
    dxf_version: string;
    entity_count: number;
  };
  capabilities: Record<string, boolean>;
  zones: DiagramZone[];
  insert_slots: {
    slot_id: string;
    zone_type: string;
    label: string;
    anchor: { x: number; y: number };
    default_position_option: string;
    allowed_positions: string[];
  }[];
  preview: { format: "svg"; data: string };
  alertas_normativos: string[];
  overrides_ativos: DiagramEdits;
}

export interface UnifilarStringDetail {
  string_index: number;
  mppt_index: number;
  modules_in_series: number;
  estimated_vmpp_v: number;
  estimated_voc_v: number;
  estimated_imp_a: number;
  dc_cable_spec: string;
  fuse_spec: string;
}

export interface UnifilarLayerInfo {
  name: string;
  color_hex: string;
  aci_color: number;
  description: string;
}

export interface UnifilarTitleBlockData {
  stamp_header: string;
  stamp_layout: string;
  company_name: string;
  company_cnpj: string;
  engineer_name: string;
  professional_title: string;
  registration_number: string;
  rnp: string;
  client_name: string;
  client_document: string;
  installation_address: string;
  system_power_label: string;
  utility_label: string;
  norm_code: string;
  scale_label: string;
  sheet_format: SheetFormat;
  board_number: string;
  project_code: string;
  issue_date_br: string;
}

export type SheetZone = Pick<DiagramZone, "zone_id" | "label" | "bbox" | "z_index" | "state">;
export type SheetManifest = Pick<EditorManifest,
  "projeto_id" | "concessionaria_slug" | "modelo_id" | "variante" | "revisao" | "canvas"
> & { mode: UnifilarMode; zones: SheetZone[] };

export interface UnifilarPreview {
  concessionaria_slug: string;
  manifest?: SheetManifest;
  status_desenho: string;
  bloqueios_exportacao: string[];
  pendencias_entrada: string[];
  usa_base_universal?: boolean;
  motivo_base_universal?: string | null;
  campos_carimbo: [string, string][];
  personalizado: boolean;
  revisao: number;
  project_id: string;
  project_code: string;
  mode: UnifilarMode;
  mode_label: string;
  sheet_format: SheetFormat;
  dxf_version: string;
  utility_company: string;
  utility_display_name: string;
  utility_group?: string;
  utility_states?: string[];
  norm_code: string;
  diagram_model_id?: string;
  diagram_model_title?: string;
  abnt_norms?: string[];
  requires_visible_ac_disconnect: boolean;
  warning_plaque_text: string;
  mandatory_notes: string[];
  strings: UnifilarStringDetail[];
  layers: UnifilarLayerInfo[];
  title_block: UnifilarTitleBlockData;
  svg_preview: string;
  preview_watermark_applied?: boolean;
  dxf_entity_count: number;
  dxf_filename: string;
}

export interface FreeProjectConfirmationDetail {
  code: "FREE_PROJECT_CONFIRMATION_REQUIRED";
  message: string;
  project_id?: string;
  designated_project_id?: string | null;
  is_extra_free_project?: boolean;
}

export interface ProjectEntitlementStatus {
  project_id: string;
  cnpj_status: "verified" | "missing" | "divergent" | "invalid";
  cnpj_verified: boolean;
  cnpj_locked?: boolean;
  base_free_total: number;
  extra_free_granted: number;
  free_slots_total: number;
  free_slots_used: number;
  free_slots_remaining: number;
  has_active_access_window: boolean;
  active_access_window_expires_at: string | null;
  has_active_dxf_grant?: boolean;
  active_dxf_grant_expires_at?: string | null;
  has_paid_project_right?: boolean;
  can_extract_dxf?: boolean;
  is_consumed_project: boolean;
  is_designated_project: boolean;
  designated_project_id: string | null;
  can_designate_here: boolean;
  can_extract_now: boolean;
  requires_free_confirmation: boolean;
  preview_watermark_required: boolean;
  missing_identity_fields?: string[];
  identity_snapshot_exists: boolean;
  identity_drift_fields: string[];
  identity_drift_blocked: boolean;
  suspension_scope: "login" | "extraction" | null;
  suspension_reason_public: string | null;
  blocked_code: string | null;
  blocked_message: string | null;
}

export type EquipmentCategory = "module" | "inverter";
export type ComplianceStatus = "ok" | "warning" | "error";
export type OfficialForms = Partial<{
  street: string; number: string; district: string; state: string; city: string; postal_code: string;
  email: string; phone: string; mobile: string; business_phone: string; service: string; applicant: string;
  applicant_phone: string; applicant_email: string;
  loads: Partial<{name: string; quantity: number; watts: number; factor: number}>[];
  contracted_load_kw: number; contracted_generation_kw: number;
  power_factor: number; conductors: number; phase_mm2: number; neutral_mm2: number; earth_mm2: number;
  entry_latitude: number; entry_longitude: number; planned_month: number; planned_year: number;
  array_area: number; spd_rating: string; existing_gd: boolean; exclusive_transformer: boolean;
  inspection: boolean; declarations: number[]; modality: string; request: string;
  same_area: boolean; solidarity: boolean; signing_city: string; signing_date: string;
}>;

export type HomologationDocumentKey =
  | "official_print" | "official_sheet" | "official_compensation"
  | "cpfl_anexo_e" | "cpfl_anexo_f" | "cpfl_anexo_g1" | "cpfl_anexo_g2" | "cpfl_portal_mirror"
  | "cad_pdf" | "cad_dxf" | "site_pdf" | "site_dxf" | "tri_pdf" | "tri_dxf"
  | "memorial"
  | "access_form"
  | "procuracao"
  | "plaque"
  | "datasheets";

export interface CreditAllocationItem {
  document?: string;
  uc_number: string;
  holder_name: string;
  address: string;
  percentage: number;
}

export type SiteSurvey = Partial<{
  uc:string; latitude:string; longitude:string; boundaries:string; derivation:string;
  delivery:string; pole:string; overhead:boolean; conduit:string;
  height:number|null; attachment:number|null; diameter:number|null; meter_top:number|null;
  meter_width:number|null; meter_height:number|null; sign_base:number|null;
  rods:number|null; earth_mm2:number|null; resistance:number|null;
}>;

interface EntryData {
  ac_spd_side?: "rede" | "inversor" | null;
  include_trifilar?: boolean;
  site_survey?: SiteSurvey | null;
  existing_generation?: boolean;
  multiple_units?: boolean;
  off_grid?: boolean;
  indirect_metering?: boolean;
  coupling_transformer?: boolean;
  scrpi?: boolean;
  inverter_phases?: "L1" | "L2" | "L3" | "L1-L2" | "L1-L3" | "L2-L3" | "L1-L2-L3" | null;
  grid_voltage?: "127/220" | "220/380" | "120/240" | "127/254" | "115/230" | "220/440" | null;
  zero_grid?: boolean;
  bess?: boolean;
  power_reduction?: boolean;
  emuc?: boolean;
  mono_fv_single_pole?: boolean;
  entrance_environment?: "urbano_sem_pda" | "urbano_com_pda" | "rural" | null;
  generation_installed?: boolean | null;
}

export interface HomologationConfigInput extends EntryData {
  official_forms_draft?: OfficialForms | null;
  official_forms?: OfficialForms | null;
  uc_number: string;
  consumer_class: string;
  subgroup: string;
  entrance_breaker_a?: number | null;
  dc_cable_distance_m: number;
  ac_cable_distance_m: number;
  min_ambient_temp_c: number;
  remote_self_consumption: boolean;
  credit_allocations: CreditAllocationItem[];
  entrance_photo_url?: string | null;
  breaker_photo_url?: string | null;
  module_doc_id?: string | null;
  inverter_doc_id?: string | null;
}

export interface EquipmentSpecs {
  inmetro_warning?: string;
  // Campos de módulo FV
  power_wp?: number;
  technology?: string;
  bifacial?: boolean;
  voc_v?: number;
  vmpp_v?: number;
  isc_a?: number;
  imp_a?: number;
  voc?: number;
  vmpp?: number;
  isc?: number;
  imp?: number;
  efficiency_pct?: number;
  area_m2?: number;
  beta_voc?: number;
  warranty_product_years?: number;
  warranty_linear_years?: number;
  // Campos de inversor / microinversor / híbrido
  power_kw?: number;
  inverter_type?: InverterTopologyType | string;
  phase?: string;
  voltage_v?: number;
  mppt_count?: number;
  strings_per_mppt?: number;
  max_dc_voltage_v?: number;
  mppt_min_v?: number;
  mppt_max_v?: number;
  max_dc_kwp?: number;
  max_input_current_a?: number;
  ip_rating?: string;
  warranty_years?: number;
  [key: string]: unknown;
}

export interface EquipmentDocument {
  id: string;
  integrador_id?: string | null;
  category: EquipmentCategory;
  brand: string;
  model_name: string;
  power_label: string;
  inmetro_registry: string;
  datasheet_filename: string | null;
  datasheet_url: string | null;
  inmetro_filename: string | null;
  inmetro_url: string | null;
  specs_json?: EquipmentSpecs;
  suppliers_json?: string[];
  is_popular?: boolean;
  popularity_rank?: number;
  datasheet_source_type?: "official_pdf" | "reference" | "custom_upload" | string;
  official_source_url?: string | null;
  created_at: string;
}

export interface SupplierInfo {
  id: string;
  name: string;
  segment: string;
  top_brands: string[];
  website: string;
}

export interface EquipmentSyncResponse {
  total_synced: number;
  total_modules: number;
  total_inverters: number;
  official_datasheets_count: number;
  newly_added: number;
  updated: number;
  suppliers_count: number;
  suppliers: SupplierInfo[];
}

export interface EquipmentLibraryQuery {
  category?: EquipmentCategory;
  search?: string;
  brand?: string;
  supplier?: string;
  inverter_type?: InverterTopologyType | string;
  popular_only?: boolean;
}

export type AuditBucket =
  | "bloqueia_exportacao"
  | "bloqueia_protocolo"
  | "confirmacao_rt"
  | "informacao";

export interface ComplianceCheckItem {
  code: string;
  title: string;
  status: ComplianceStatus;
  detail: string;
  recommendation: string | null;
  bucket: AuditBucket;
  action_label?: string | null;
  target_etapa?: EtapaDestinoId | null;
  target_subetapa?: string | null;
  target_field?: string | null;
}

export interface EntrySummary {
  connection_type?: string | null;
  grid_voltage?: string | null;
  voltage_label?: string | null;
  entrance_breaker_a?: number | null;
  available_power_kw?: number | null;
  inverter_phases?: string | null;
  consumer_class?: string | null;
  subgroup?: string | null;
  entrance_environment?: string | null;
  comparison?: string | null;
  entrance_spd?: string | null;
  errors?: string[];
  warnings?: string[];
}

export interface ModalityOption {
  id: string;
  rotulo: string;
  aplicavel: boolean;
  nota?: string | null;
}

export interface HonestStatus {
  codigo: string;
  rotulo: string;
  tom: "error" | "ok" | "warning";
}

export interface EngineeringCalculationSummary {
  nominal_voltage_v: number;
  voltage_label: string;
  entrance_breaker_a: number;
  available_power_kw: number;
  inverter_power_kw: number;
  power_within_limit: boolean;
  recommended_min_breaker_a: number;

  module_model: string;
  module_power_wp: number;
  module_count: number;
  system_power_kwp: number;
  module_voc_stc_v: number;
  module_vmpp_stc_v: number;
  module_isc_stc_a: number;
  module_imp_stc_a: number;
  beta_voc_pct_c: number;
  min_ambient_temp_c: number;
  max_modules_in_series: number;
  voc_max_corrected_v: number;
  inverter_max_dc_v: number;
  dc_voltage_limit_v: number;
  voc_within_limit: boolean;
  dc_design_current_a: number;

  dc_cable_section_mm2: number;
  dc_cable_distance_m: number;
  dc_ampacity_corrected_a: number;
  dc_voltage_drop_v: number;
  dc_voltage_drop_pct: number;
  dc_formula_text: string;

  ac_cable_section_mm2: number;
  ac_cable_distance_m: number;
  ac_nominal_current_a: number;
  ac_design_current_a: number;
  ac_breaker_rating_a: number;
  ac_breaker_specification: string;
  ac_ampacity_base_a: number;
  ac_correction_factor: number;
  ac_ampacity_corrected_a: number;
  ac_voltage_drop_v: number;
  ac_voltage_drop_pct: number;
  ac_formula_text: string;

  dps_specification: string;
  grounding_specification: string;
  irradiation_detail?: string | null;
  irradiation_source: string;
  hsp_annual_avg: number;
  detected_location: string;
  annual_generation_kwh: number;
  avg_monthly_generation_kwh: number;
}

export interface DossierPackageFileItem {
  filename: string;
  title: string;
  file_type: "PDF" | "DXF" | "XLSX" | "XLSM" | "DOCX";
  status: "ready" | "warning";
  note: string;
}

export interface HomologationDossier extends EntryData {
  preview_watermark_applied?: boolean;
  official_forms?: OfficialForms | null;
  official_forms_draft?: OfficialForms | null;
  form_options?: { declarations: Record<string,string>; filenames: Record<string,string> } | null;
  revisao_distribuidora_pendente: boolean;
  apto_para_protocolo: boolean;
  honest_status?: HonestStatus | null;
  portal_gd_url?: string | null;
  entry_summary?: EntrySummary | null;
  available_modalities?: ModalityOption[];
  status_desenho: string;
  status_assinatura: string | null;
  modulo_normativo: string | null;
  sigla_distribuidora: string | null;
  bloqueios_exportacao: string[];
  alertas_normativos: string[];
  entregaveis: Record<string, string>;
  redes_disponiveis: string[];
  generation_centroid?: { latitude: string; longitude: string } | null;
  utm: { datum: string; fuso: number; hemisferio: string; easting: number; northing: number } | null;
  declared_entrance_breaker_a?: number | null;
  project_id: string;
  project_versao?: number;
  project_code: string;
  utility_company: string;
  utility_display_name: string;
  norm_code: string;
  uc_number: string;
  consumer_class: string;
  subgroup: string;
  latitude: string;
  longitude: string;
  remote_self_consumption: boolean;
  credit_allocations: CreditAllocationItem[];
  credit_allocation_sum_pct: number;
  entrance_photo_url: string | null;
  breaker_photo_url: string | null;
  linked_module_doc: EquipmentDocument | null;
  linked_inverter_doc: EquipmentDocument | null;
  calculations: EngineeringCalculationSummary;
  checklist: ComplianceCheckItem[];
  checklist_passed: number;
  checklist_total: number;
  has_blocking_errors: boolean;
  package_files: DossierPackageFileItem[];
  applicable_norms: string[];
}

export interface LegalConfirmation {
  document: keyof typeof import("@/legal/documents.json");
  version: string;
  sha256: string;
  accepted: boolean;
}

export interface AuthUserInfo {
  admin_mfa_pending?: boolean;
  pending_legal: LegalConfirmation["document"][] | null;
  usuario_id: string;
  nome: string;
  email: string;
  role: string;
  platform_role?: string | null;
  platform_permissions?: string[];
  integrador_id: string;
  nome_empresa: string;
  cnpj: string;
  plano: string;
  profile_complete: boolean;
}

export interface AuthSessionResponse {
  authenticated: boolean;
  user: AuthUserInfo;
}

export interface RegisterIntegradorInput {
  acceptances: LegalConfirmation[];
  marketing_email: boolean;
  nome_empresa: string;
  cnpj?: string;
  nome_usuario: string;
  email: string;
  password: string;
}

export interface LoginInput {
  code?: string;
  email: string;
  password: string;
}

export interface DocumentDownloadUrlResponse {
  document_id: string;
  original_filename: string;
  content_type: string;
  storage_provider: string;
  storage_key: string;
  download_url: string;
  expires_in_seconds: number;
  expires_at: string;
}

export interface ClienteAnonymizeResponse {
  cliente_id: string;
  anonimizado_lgpd: boolean;
  anonimizado_em: string;
  projetos_afetados: number;
  arquivos_excluidos: number;
  mensagem: string;
}

export interface AuditLogEntry {
  id: string;
  integrador_id: string;
  usuario_id: string | null;
  acao: string;
  entidade: string;
  entidade_id: string | null;
  timestamp: string;
  ip: string;
  detalhes: Record<string, unknown>;
}

// ==================== CONCESSIONÁRIAS BRASIL, BIBLIOTECA DE DIAGRAMAS & CHECKLIST DE ENTREGAS ====================

export type DeliveryRequirementLevel = "obrigatorio" | "condicional" | "recomendado";
export type DeliveryCategory =
  | "projeto_cad"
  | "documentacao_tecnica"
  | "registro_profissional"
  | "campo_vistoria"
  | "documentos_cliente"
  | "protocolo";
export type DeliveryActionTab = "tecnico" | "proposta" | "art" | "cad" | "homologacao" | "perfil";

export type OfficialDiagramDocType =
  | "diagram_template"
  | "norm_with_diagrams"
  | "project_model"
  | "technical_guide";

export type OfficialDiagramFileFormat = "PDF" | "PNG" | "XLSM" | "DWG/PDF" | "PORTAL";

export interface OfficialDiagramDocument {
  doc_id: string;
  title: string;
  doc_type: OfficialDiagramDocType;
  doc_type_label: string;
  norm_ref: string;
  file_format: OfficialDiagramFileFormat;
  url: string;
  includes_drawings: string;
  verified_year: string;
}

export interface DiagramModelTemplate {
  model_id: string;
  utility_key: string;
  utility_name: string;
  diagram_type: UnifilarMode;
  diagram_type_label: string;
  title: string;
  norm_reference: string;
  abnt_norms: string[];
  sheet_format: SheetFormat;
  stamp_layout: string;
  recommended_for: string;
  requires_visible_ac_disconnect: boolean;
  required_elements: string[];
  utility_specific_notes: string;
}

export interface UtilityDeliveryRequirement {
  code: string;
  title: string;
  category: DeliveryCategory;
  requirement_level: DeliveryRequirementLevel;
  norm_ref: string;
  description: string;
  action_tab: DeliveryActionTab | null;
  auto_check_source: string;
}

export interface ConcessionariaSummary {
  enabled?: boolean;
  modelo_norma?: {
    filename: string;
    pages: number;
    sources: string[];
    table?: number | null;
    description: string;
  } | null;
  utility_key: string;
  short_name: string;
  sigla?: string | null;
  display_name: string;
  group_name: string;
  states: string[];
  region: string;
  aneel_type: "Concessionária" | "Permissionária";
  norm_code: string;
  norm_title: string;
  stamp_layout: string;
  default_sheet: SheetFormat;
  hsp: number;
  v_mono: number;
  v_tri: number;
  default_tariff_brl_kwh: number;
  fio_b_share: number;
  requires_visible_ac_disconnect: boolean;
  portal_name: string;
  portal_url: string;
  budget_deadline_days: number;
  inspection_deadline_days: number;
  diagram_models_count: number;
  mandatory_deliverables_count: number;
  total_deliverables_count: number;
  official_documents?: OfficialDiagramDocument[];
}

export interface ConcessionariaDetail extends ConcessionariaSummary {
  meter_label: string;
  main_breaker_label: string;
  entrance_pattern_label: string;
  visible_disconnect_label: string;
  warning_plaque_text: string;
  mandatory_notes: string[];
  diagram_models: DiagramModelTemplate[];
  delivery_requirements: UtilityDeliveryRequirement[];
}

export interface ConcessionariasListResponse {
  total: number;
  states_covered: number;
  groups: string[];
  states: string[];
  items: ConcessionariaSummary[];
}

export interface AbntReferenceStandard {
  code: string;
  title: string;
  scope: string;
}

export interface DiagramLibraryResponse {
  total_utilities: number;
  total_models: number;
  official_documents_count?: number;
  utilities_with_official_docs?: number;
  abnt_reference_standards: AbntReferenceStandard[];
  universal_models?: DiagramModelTemplate[];
  models: DiagramModelTemplate[];
}

export interface ProjectDeliveryChecklistItem {
  code: string;
  title: string;
  category: DeliveryCategory;
  requirement_level: DeliveryRequirementLevel;
  norm_ref: string;
  description: string;
  action_tab: DeliveryActionTab | null;
  auto_check_source: string;
  is_auto_verified: boolean;
  auto_status: "ok" | "warning" | "pending";
  auto_detail: string;
  manual_checked: boolean;
  completed: boolean;
}

export interface ProjectDeliveryChecklist {
  project_id: string;
  project_code: string;
  utility_key: string;
  utility_display_name: string;
  utility_group: string;
  states: string[];
  norm_code: string;
  norm_title: string;
  portal_name: string;
  portal_url: string;
  budget_deadline_days: number;
  inspection_deadline_days: number;
  requires_visible_ac_disconnect: boolean;
  mandatory_completed: number;
  mandatory_total: number;
  total_completed: number;
  total_items: number;
  progress_percent: number;
  protocol_number: string;
  items: ProjectDeliveryChecklistItem[];
}

export interface ProjectDeliveryChecklistUpdate {
  manual_checked_codes?: string[];
  toggle_code?: string;
  checked?: boolean;
  protocol_number?: string;
}

// ==================== NORMAS & CONCESSIONÁRIAS (BIBLIOTECA TÉCNICA) ====================

export type NormaCategoria =
  | "norma_mmgd"
  | "padrao_entrada"
  | "memorial"
  | "formularios"
  | "procuracao"
  | "cad_unifilar"
  | "termos_vistoria"
  | "portal_canal";

export type NormaStatusVerificacao =
  | "oficial_verificado"
  | "link_portal_sem_pdf"
  | "pendente_upload_manual"
  | "arquivo_proprio"
  | "revisao_antiga";

export type NormaEscopo = "global" | "privado";

export interface RegrasProjeto {
  formatos_aceitos: string[];
  assinatura_aceita: string;
  exige_modelo_memorial_proprio: boolean;
  exige_modelo_procuracao_proprio: boolean;
  exige_reconhecimento_firma: boolean | null;
  exige_dwg_dxf: boolean;
  exige_dsv_ca: boolean;
  atencao_inversao_fluxo: boolean;
  regras_inversao_fluxo: string;
  obs_padrao_entrada: string;
  pegadinhas_reprovacao: string[];
  notas_personalizadas: string;
}

export interface RegrasProjetoUpdatePayload extends RegrasProjeto {
  escopo: NormaEscopo;
}

export interface NormaDocumento {
  id: string;
  tenant_id?: string | null;
  escopo: NormaEscopo;
  concessionaria_id?: string | null;
  concessionaria_sigla?: string | null;
  concessionaria_utility_key?: string | null;
  categoria: NormaCategoria;
  categoria_label: string;
  titulo: string;
  codigo_norma: string;
  revisao: string;
  data_publicacao: string;
  formato: string;
  url_oficial?: string | null;
  has_uploaded_file: boolean;
  arquivo_url?: string | null;
  original_filename?: string | null;
  file_size: number;
  resumo_exigencias: string;
  notas_praticas: string;
  status_verificacao: NormaStatusVerificacao;
  status_label: string;
  nivel_tensao?: "BT" | "MT" | "BT/MT" | "todos";
  potencia_max_kw?: number | null;
  aplicabilidade?: string;
  versao_hash?: string | null;
  ultima_verificacao_em?: string | null;
  observacao_verificacao: string;
  pode_editar: boolean;
  pode_excluir: boolean;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface ConcessionariaNormasSummary {
  id: string;
  utility_key: string;
  sigla: string;
  nome_oficial: string;
  grupo_economico: string;
  ufs: string[];
  regiao: string;
  tipo_agente: string;
  url_portal_gd: string;
  url_pagina_normas: string;
  canal_tecnico: string;
  ultima_verificacao_em?: string | null;
  total_docs: number;
  verificados_count: number;
  links_oficiais_count: number;
  pendentes_count: number;
  proprios_count: number;
  arquivos_locais_count?: number;
  categorias_cobertas: number;
  total_categorias: number;
  has_regras_personalizadas: boolean;
  regras_projeto: RegrasProjeto;
  documentos: NormaDocumento[];
}

export interface NormasKpiResumo {
  total_concessionarias: number;
  total_documentos: number;
  documentos_nacionais: number;
  verificados: number;
  links_oficiais: number;
  pendentes_pdf: number;
  arquivos_proprios: number;
  revisao_antiga: number;
  concessionarias_com_pdf_oficial: number;
  arquivos_no_cofre?: number;
  concessionarias_com_arquivo_local?: number;
}

export interface NormasConcessionariasListResponse {
  kpis: NormasKpiResumo;
  grupos: string[];
  ufs: string[];
  base_nacional: NormaDocumento[];
  concessionarias: ConcessionariaNormasSummary[];
}

export interface NormasDocumentosListResponse {
  total: number;
  items: NormaDocumento[];
}


export type PointRole = "entrada" | "centroide";
export type LocationPoint = {
  accuracy_m?: number|null;
  lat: number;
  lon: number;
  source: "fatura" | "busca" | "ajuste" | "manual" | "gps";
};
export type VerifiedPoint = LocationPoint & {
  confirm: true;
  justification: string;
};
export interface SiteLocation {
  version: string;
  mailing: string | null;
  uc: string;
  points: Partial<Record<PointRole, VerifiedPoint | null>>;
}
export type PointDetails = LocationPoint & {
  city_reference:boolean;
  warnings: string[];
  city: string;
  distance: number | null;
  dms: string;
  utm: NonNullable<HomologationDossier["utm"]> & { epsg: number };
};
export type SavedLocation = Omit<SiteLocation,"points"> & {
  points: Partial<Record<PointRole, PointDetails & {confirmed_at: string; confirmed_by: string; justification: string}>>;
};
export type LocationPreview = {
  matches: { title: string; lat: number; lon: number; source: "cep" | "municipio" }[];
  point: PointDetails | null;
  warnings: string[];
};
export type MapContext = { rings: [number,number][][][]; labels: [number,number,string][] };
// ==================== FLUXO GUIADO UNIVERSAL & MANIFESTO DECLARATIVO ====================

export type EtapaFluxoId =
  | "visao_geral"
  | "cliente_uc"
  | "equipamentos"
  | "rt_art"
  | "documentos_concessionaria"
  | "diagramas"
  | "revisao_final"
  | "dossie"
  | "proposta";

export type EtapaDestinoId =
  | "cliente_uc"
  | "equipamentos"
  | "rt_art"
  | "documentos_concessionaria"
  | "diagramas"
  | "revisao_final";

export type EstadoEtapa =
  | "bloqueada"
  | "disponivel"
  | "em_andamento"
  | "concluida"
  | "incompleta"
  | "desatualizada";

export type EstadoProntidao =
  | "bloqueado_erro_grave"
  | "fora_do_escopo"
  | "pendente_revisao"
  | "estudo_com_pendencias"
  | "apto_para_protocolo";

export type SeveridadePendencia = "erro_grave" | "pendencia";

export type GuidedUploadKind =
  | "procuracao_assinada"
  | "neo_formulario"
  | "neo_memorial"
  | "neo_simplificado"
  | "neo_lista"
  | "neo_contrato"
  | "neo_ficha_modulo"
  | "neo_ficha_inversor"
  | "neo_registro_modulo"
  | "neo_registro_inversor"
  | "art_assinada"
  | "identificacao_titular"
  | "vista_frontal_padrao"
  | "planta_situacao"
  | "ess_ensaio" | "ess_certificado" | "ess_prancha" | "ess_assinatura"
  | "cpfl_certidao_rt" | "cpfl_certificado_inversor" | "cpfl_contrato_social_pj";

export interface NormaCitada {
  codigo: string;
  titulo: string;
  revisao: string;
  vigencia: string;
  vigencia_confirmada: boolean;
  evidencia: string;
  divergencia: string | null;
}

export interface IdentidadeModulo {
  id: string;
  grupo: string;
  distribuidoras: Record<string, string>;
  normas: NormaCitada[];
  fontes: string[];
  status_modulo: "referencia" | "ativo_sp" | "estacionado" | "generico";
  promessa_honesta: string;
  divergencias_registradas: Record<string, string>;
}

export interface ForaDeEscopoItem {
  codigo: string;
  descricao: string;
  acao_bloqueio: "bloquear_exportacao" | "marcar_fora_do_escopo";
  norma_ref: string;
}

export interface EscopoModulo {
  resumo_suportado: string;
  ligacoes_suportadas: string[];
  tensoes_suportadas: Record<string, string[]>;
  potencia_min_kw: number;
  potencia_max_kw: number;
  topologias_suportadas: string[];
  fora_de_escopo: ForaDeEscopoItem[];
}

export interface TemplateOficialRef {
  arquivo: string;
  versao: string;
  hash_sha256: string;
  origem: string;
}

export interface DocumentoManifesto {
  id: string;
  nome_oficial: string;
  anexo_correspondente: string;
  aplicabilidade: string;
  status_template: "oficial_preenchido" | "generico_estudo" | "portal_externo" | "ausente";
  template_oficial: TemplateOficialRef | null;
  declaracao_ausencia: string | null;
  adapter_gerador: string | null;
  nome_arquivo_saida: string;
  preservar_nome_oficial: boolean;
  assinatura_exigida: string;
  substitui: string[];
  nao_substitui: string[];
  norma_ref: string;
}

export interface PlacaAdvertenciaSpec {
  dimensoes_mm: string;
  texto: string;
  material: string;
  quantidade_minima: number;
  fixacao: string;
  proibicoes: string[];
  exige_endereco: boolean;
  norma_ref: string;
  confirmada: boolean;
}

export interface RequisitosDiagramas {
  tipos_exigidos: string[];
  tipos_condicionais: Record<string, string>;
  formato_folha_padrao: "A1" | "A2" | "A3" | "A4";
  versao_dxf: "AC1024" | "AC1021";
  regra_cor: "padrao_cad" | "somente_preto";
  dsv_obrigatorio_bt_com_inversor: boolean;
  dsv_regra: string;
  placa_advertencia: PlacaAdvertenciaSpec;
  renderer_adapter: string | null;
  regras_graficas: string[];
}

export interface ProtocoloModulo {
  canal_portal: string;
  portal_url: string | null;
  ordem_upload: string[];
  nomes_esperados: string[];
  passos_externos_integrador: string[];
  prazos_criticos: string[];
  procuracao_regra: string;
  procuracao_exige_cartorio_ou_icp: string;
}

export interface ManifestoModulo {
  identidade: IdentidadeModulo;
  escopo: EscopoModulo;
  documentos: DocumentoManifesto[];
  diagramas: RequisitosDiagramas;
  protocolo: ProtocoloModulo;
}

export interface EtapaResumo {
  id: EtapaFluxoId;
  numero: number | null;
  titulo: string;
  descricao_curta: string;
  estado: EstadoEtapa;
  desbloqueada: boolean;
  visitada: boolean;
  concluida?: boolean;
  opcional: boolean;
}

export interface CampoResolvido {
  id: string;
  canonico: boolean;
  rotulo: string;
  tipo: string;
  origem: string;
  editavel: boolean;
  valor: unknown;
  preenchido: boolean;
  obrigatorio: boolean;
  opcoes: Array<{ valor: string; rotulo: string }>;
  validacao_formato: string | null;
  norma_ref: string;
  etapa_origem: EtapaDestinoId;
  dica: string | null;
}

export interface DocumentoAvaliado {
  documento: DocumentoManifesto;
  aplicavel: boolean;
  motivo_nao_aplicavel: string | null;
  desatualizado: boolean;
  pode_gerar_previa: boolean;
}

export interface UploadStatusItem {
  doc_kind: string;
  rotulo: string;
  enviado: boolean;
  aplicavel?: boolean;
  motivo_nao_aplicavel?: string | null;
  original_filename: string | null;
  file_url: string | null;
  uploaded_at: string | null;
}

export interface SubetapaAvaliada {
  id: string;
  ordem: number;
  codigo: string;
  titulo: string;
  descricao: string;
  quando_se_aplica: string;
  aplicavel: boolean;
  motivo_nao_aplicavel: string | null;
  campos: CampoResolvido[];
  documentos: DocumentoAvaliado[];
  uploads: UploadStatusItem[];
  observacoes_norma: string[];
}

export interface PendenciaItem {
  codigo: string;
  titulo: string;
  o_que_falta: string;
  por_que_exigido: string;
  norma_ref: string;
  severidade: SeveridadePendencia;
  etapa_destino: EtapaDestinoId;
  subetapa_destino: string | null;
  campo_destino: string | null;
  grupo_etapa: string;
}

export interface RevisaoFinalPayload {
  avisos_equipamentos?: string[];
  estado_prontidao: EstadoProntidao;
  rotulo_prontidao: string;
  apto_para_protocolo: boolean;
  fora_do_escopo: boolean;
  bloqueado_exportacao_estudo: boolean;
  bloqueado_exportacao_pronto: boolean;
  bloqueios_exportacao: string[];
  total_erros_graves: number;
  total_pendencias: number;
  pendencias: PendenciaItem[];
  artefatos_desatualizados: string[];
  revisao_concluida: boolean;
}

export interface AvisoTrocaConcessionaria {
  anterior: string;
  atual: string;
  campos_descartados: string[];
  mensagem: string;
  ocorrido_em: string;
}

export interface InvalidationStatus {
  base_fingerprint: string;
  generated_fingerprints: Record<string, string>;
  desatualizados: string[];
}

export interface CoordenadasSirgasPayload {
  datum: string;
  confirmada: boolean;
  source: string;
  latitude_str: string;
  longitude_str: string;
  decimal: { latitude: number; longitude: number } | null;
  gms: { latitude: string; longitude: string } | null;
  utm: { datum: string; fuso: number; hemisferio: string; easting: number; northing: number } | null;
  erro: string | null;
}

export type EstadoFluxo =
  | "rascunho"
  | "estudo_com_pendencias"
  | "pronto_para_conferencia"
  | "conferido_escopo_validado"
  | "exportado_assinatura_protocolo";

export interface ProximaAcaoPayload {
  titulo: string;
  descricao: string;
  etapa_destino: EtapaFluxoId;
  subetapa_destino?: string | null;
  campo_destino?: string | null;
}

export interface BeneficiaryFromInvoiceCandidate {
  uc_number: string;
  holder_name: string;
  document: string;
  address: string;
  percentage: number | null;
  extraction_method: string;
  manual_reading_required: boolean;
  warnings: string[];
}

export interface EssReviewReport {
  fingerprint: string;
  revision_changed: boolean;
  sources: { norm: string; policy: string; vigencia: string; vigencia_confirmada: boolean };
  notice: string;
  study_only: boolean;
  scope_notice: string;
  allocation_errors: string[];
  notices: string[];
  items: {
    id: string;
    code: string;
    title: string;
    text: string;
    level: string;
    choices: Record<string, string>;
    choice: string | null;
    confirmed: boolean;
    stale: boolean;
    at: string | null;
    by: string | null;
    actor_name: string | null;
    role: string | null;
    reference: string | null;
    evidence: {kind: GuidedUploadKind; sha256: string | null; present: boolean; stored_sha256: string | null} | null;
  }[];
}

export interface NeoPortalSheet {
  distribuidora: string;
  portal_url: string;
  aviso: string;
  sections: Array<{
    id: string;
    titulo: string;
    campos: Array<{ id: string; rotulo: string; valor: string }>;
  }>;
  beneficiarias?: Array<{
    uc_number: string;
    holder_name: string;
    document: string;
    address: string;
    percentage: number;
  }>;
  lembretes_portal: Array<{ id: string; titulo: string; detalhe: string }>;
  checklist_anexos: Array<{
    doc_kind: string;
    rotulo: string;
    aplicavel: boolean;
    status: "pronto" | "pendente" | "nao_aplicavel";
    safe_filename?: string | null;
    sha256_short?: string | null;
  }>;
  acompanhamento: {
    etapa: string;
    protocolo: string;
    devolutiva: string;
    correcao: string;
    eventos: Array<{ id: string; etapa: string; protocolo: string; at: string }>;
  };
}

export interface CpflPortalSheet {
  distribuidora: string;
  distribuidora_nome: string;
  portal_url: string;
  g2_email: string;
  aviso: string;
  g2_vigencia_alerta?: string | null;
  sections: Array<{
    id: string;
    titulo: string;
    campos: Array<{ id: string; rotulo: string; valor: string }>;
  }>;
  beneficiarias: Array<{
    uc_number: string;
    holder_name: string;
    percentage: number;
  }>;
  anexo_h: {
    category: string | null;
    inv_conn_kind: string | null;
    limit_kw: number | null;
    total_inv_kw: number;
    ok: boolean;
    error: string | null;
  };
  checklist_anexos: Array<{
    doc_kind: string;
    rotulo: string;
    aplicavel: boolean;
    status: "pronto" | "pendente" | "nao_aplicavel";
    nota?: string;
  }>;
  is_alteration: boolean;
  pendencias_externas_servico60: string[];
}

export interface GuidedFlowResponse {
  ess_review?: EssReviewReport | null;
  project_id: string;
  project_code: string;
  project_versao?: number;
  utility_company: string;
  revisao_distribuidora_pendente: boolean;
  etapa_atual: EtapaFluxoId;
  subetapa_atual: string | null;
  maior_etapa_desbloqueada: number;
  etapas: EtapaResumo[];
  manifesto: ManifestoModulo;
  subetapas_avaliadas: SubetapaAvaliada[];
  coordenadas_sirgas: CoordenadasSirgasPayload;
  applicant_is_holder: boolean;
  credit_change_requested: boolean;
  neo_portal?: NeoPortalSheet | null;
  cpfl_portal?: CpflPortalSheet | null;
  neo_review?: {
    digest: string;
    installed_kw: number;
    band: string;
    documents: Record<string, string>;
    meter_breaker_evidence?: {
      confirmed: boolean;
      disposicao: string | null;
      canal: string | null;
      referencia: string | null;
      data: string | null;
      errors: string[];
    };
    record: { at: string; actor: string; name?: string | null } | null;
    events: Array<{ id: string; neo_etapa: string; at: string; neo_protocolo?: string; neo_devolutiva?: string; neo_correcao?: string }>;
  } | null;
  module_fields: Record<string, unknown>;
  uploads: Record<string, UploadStatusItem>;
  invalidation: InvalidationStatus;
  aviso_troca_concessionaria: AvisoTrocaConcessionaria | null;
  revisao_final: RevisaoFinalPayload;
  estado_fluxo?: EstadoFluxo;
  rotulo_estado_fluxo?: string;
  honest_status?: {
    codigo: string;
    rotulo: string;
    tom: "ok" | "warning" | "error";
  };
  proxima_acao?: ProximaAcaoPayload | null;
  consequencia_estado?: string;
  pendencias_por_etapa?: Record<string, PendenciaItem[]>;
}

export interface GuidedFlowStateUpdate {
  etapa_atual?: EtapaFluxoId;
  subetapa_atual?: string;
  avancar?: boolean;
  marcar_revisao_concluida?: boolean;
  applicant_is_holder?: boolean;
  credit_change_requested?: boolean;
  neo_confirm_hash?: string;
  module_fields?: Record<string, unknown>;
  latitude?: string;
  longitude?: string;
  coordenada_confirmada?: boolean;
  dispensar_aviso_troca?: boolean;
  versao_base?: number;
  mutation_id?: string;
  draft_mode?: boolean;
}



export interface ProjectReviewEvent {
  id: string;
  kind: "comment" | "approval" | "CREATE_PROJECT" | "UPDATE_PROJECT" | "DUPLICATE_PROJECT" | "UPDATE_PROJECT_CRM" | "DOWNLOAD_PROPOSAL_PDF";
  author: string;
  created_at: string;
  version: number | null;
  body: string | null;
}

export interface ProjectReviewTimeline {
  version: number;
  latest_approval: ProjectReviewEvent | null;
  events: ProjectReviewEvent[];
  next_cursor: string | null;
}

export type FaseExigenciaId = "antes_comprar_instalar" | "instalacao" | "vistoria";
export type NivelExigencia = "obrigatorio" | "recomendado" | "condicional";
export type CategoriaExigencia =
  | "equipamento"
  | "documentacao"
  | "padrao_entrada"
  | "sinalizacao"
  | "protecao"
  | "vistoria"
  | "seguranca";
export type StatusGuiaExigencias = "validado_norma_oficial" | "pendente_levantamento";
export type ModeloPlacaVisual = "cpfl_quadrada_13x13" | "enel_adesivo_ou_retangular";

export interface FonteOficialNorma {
  norma: string;
  versao: string;
  item: string;
  pagina: string;
  url_oficial?: string | null;
}

export interface ItemExigenciaConcessionaria {
  id: string;
  fase: FaseExigenciaId;
  titulo: string;
  resumo: string;
  obrigatoriedade: NivelExigencia;
  quando_aplica: string;
  categoria: CategoriaExigencia;
  fontes: FonteOficialNorma[];
}

export interface PlacaAdvertenciaGuia {
  titulo: string;
  modelo_visual: ModeloPlacaVisual;
  texto_linhas: string[];
  dimensoes: string;
  material: string;
  quantidade_minima: number;
  fixacao: string;
  proibicoes: string[];
  observacao_divergencia?: string | null;
  fontes: FonteOficialNorma[];
}

export interface PontoAusenteNaNorma {
  topico: string;
  constatacao: string;
  normas_verificadas: string[];
}

export interface CanalEmailExigencias {
  disponivel: boolean;
  status: "pendente" | "disponivel";
  motivo: string;
}

export interface GuiaExigenciasConcessionaria {
  status: StatusGuiaExigencias;
  modulo_id: string;
  distribuidora_chave: string;
  distribuidora_codigo: string;
  distribuidora_nome: string;
  escopo_validado: string;
  aviso_honesto: string;
  data_validacao?: string | null;
  normas_base: FonteOficialNorma[];
  placa_advertencia?: PlacaAdvertenciaGuia | null;
  itens: ItemExigenciaConcessionaria[];
  pontos_nao_previstos_na_norma: PontoAusenteNaNorma[];
  envio_email: CanalEmailExigencias;
}

export interface ExigenciasCatalogItem {
  utility_key: string;
  code: string;
  display_name: string;
  norma_principal: string;
  escopo_validado: string;
  total_itens: number;
}

export interface ExigenciasCatalogResponse {
  itens: ExigenciasCatalogItem[];
  envio_email_disponivel: boolean;
  envio_email_status: "pendente" | "disponivel";
  envio_email_motivo: string;
}

