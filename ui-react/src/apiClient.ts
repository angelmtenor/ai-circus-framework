import type { DataProductConfig } from "./dataApi";
/**
 * Thin fetch-based clients for the backend services.
 */

export type NumericFeatureSpec = {
  type: "numeric";
  min: number;
  max: number;
  default: number;
  step?: number;
  label: string;
  info?: string | null;
};

export type CategoricalFeatureSpec = {
  type: "categorical";
  options: string[];
  default: string;
  label: string;
  info?: string | null;
};

// Mirrors scenario_schema.py's TextFeatureUI — free text (e.g. a review) the model
// reads with TF-IDF inside its pipeline; a textarea in every form, never a chart axis.
export type TextFeatureSpec = {
  type: "text";
  default: string;
  max_length: number;
  placeholder?: string | null;
  label: string;
  info?: string | null;
};

export type FeatureSpec = NumericFeatureSpec | CategoricalFeatureSpec | TextFeatureSpec;

// Mirrors libs/shared/src/ai_circus_shared/scenario_schema.py's ChartSpec — one chart
// in a scenario's default "Data" dashboard combination (see DataView.tsx/chartBuilder.ts).
export type ChartType = "histogram" | "bar" | "line" | "scatter" | "scatter3d" | "box" | "pie" | "heatmap";
export type ChartAgg = "count" | "sum" | "mean" | "min" | "max";
export type ChartSpec = {
  type: ChartType;
  x?: string | null;
  y?: string | null;
  z?: string | null;
  color_by?: string | null;
  agg?: ChartAgg;
};

// Mirrors libs/shared/src/ai_circus_shared/scenario_schema.py's FormFieldSpec/
// FormConfig — drives ui-react's generic assisted_form renderers (FormPanel.tsx for a
// plain form, OfficialFormSheet.tsx for one with `sections`). `validation` is a small,
// reusable set of primitives; scenario-specific detail (e.g. an ID number's format) is
// plain data (`pattern`), never new UI code. Every value is a string: a checkbox is
// "true" when ticked, amounts are plain decimals, dates ISO.
export type FormFieldType = "text" | "textarea" | "email" | "tel" | "select" | "date" | "checkbox" | "number" | "currency";
export type FormFieldValidation = "none" | "email" | "phone" | "pattern" | "min_length" | "iban" | "es_nif";
export type RequiredIf = { field: string; in_values: string[] };
export type FormFieldSpec = {
  id: string;
  label: string;
  type: FormFieldType;
  required: boolean;
  required_if?: RequiredIf | null;
  options?: string[] | null;
  validation: FormFieldValidation;
  pattern?: string | null;
  min_length?: number | null;
  helper_text?: string | null;
  casilla?: string | null;
  section?: string | null;
  span?: number | null;
};
export type FormSection = { id: string; title: string; note?: string | null; placement: "before" | "after" };
export type FormVariant = {
  key: string;
  code: string;
  title: string;
  summary?: string | null;
  sections: FormSection[];
  fields: FormFieldSpec[];
};
export type SampleUpload = { file: string; label: string; description?: string | null };
export type FormConfig = {
  title: string;
  fields: FormFieldSpec[];
  classification_field?: string | null;
  classification_options?: string[] | null;
  locale?: "en" | "es";
  issuer?: string | null;
  issuer_unit?: string | null;
  code?: string | null;
  sections?: FormSection[];
  variants?: FormVariant[];
  general_variant?: string | null;
  sample_uploads?: SampleUpload[];
  applicant_fields?: string[];
};

// Mirrors libs/shared/src/ai_circus_shared/scenario_schema.py's RegionMapExtra/
// LivePlantExtra/ProcessOptimizerExtra/UiExtras — a scenario's opt-in 5th workspace
// tab (see RegionMapView.tsx/LivePlantView.tsx/ProcessOptimizerView.tsx, the three
// generic renderers for these `kind`s).
export type MapRegion = {
  key: string;
  label: string;
  lat: number;
  lon: number;
  feature_overrides: Record<string, number | string>;
};
export type RegionMapLevel = {
  key: string;
  label: string;
  group_by: string | null;
  regions: MapRegion[];
};
export type RegionMapExtra = {
  kind: "region_map";
  value_label: string;
  levels: RegionMapLevel[];
};
export type LivePlantExtra = {
  kind: "live_plant";
  machine_count: number;
  tick_seconds: number;
  machine_label_prefix: string;
  sim_minutes_per_tick: number;
  wear_feature: string | null;
};
export type CycleTimeModel = {
  fixed_minutes: number;
  work_per_unit: number;
  rate_features: string[];
  rate_scale: number;
  rate_label: string;
  rate_units: string;
};
export type ToolLifeModel = {
  feature: string;
  reference_value: number;
  reference_life_minutes: number;
  taylor_n: number;
  cost_per_edge: number;
  change_minutes: number;
};
export type OptimizerEconomics = {
  currency: string;
  unit_value: number;
  reject_cost: number;
  machine_rate_per_hour: number;
  batch_size: number;
  cycle_time: CycleTimeModel;
  tool_life: ToolLifeModel | null;
};
export type SpecOption = { label: string; value: number };
export type ProcessOptimizerExtra = {
  kind: "process_optimizer";
  controllable: string[];
  discrete_values: Record<string, number[]>;
  objective: "minimize" | "maximize";
  spec_options: SpecOption[];
  spec_default: number;
  wear_feature: string | null;
  tick_seconds: number;
  sim_minutes_per_tick: number;
  economics: OptimizerEconomics;
};
// deep_learning only (see scenario_schema.py's TriageBoardExtra/ReadingRoomExtra) —
// rendered by TriageBoardView.tsx / ReadingRoomView.tsx.
export type TriageLane = {
  key: string;
  label: string;
  description?: string | null;
  labels: string[];
  tone: "critical" | "warning" | "info" | "ok";
};
export type TriageBoardExtra = {
  kind: "triage_board";
  lanes: TriageLane[];
  review_lane_label: string;
  confidence_threshold: number;
  tick_seconds: number;
  // Domain vocabulary — a patient-message triage board or a visual-inspection line.
  tab_label: string;
  title: string;
  item_noun: string;
  reviewer_noun: string;
  critical_kpi_label: string;
  note?: string | null;
};
export type ReadingRoomExtra = {
  kind: "reading_room";
  positive_label: string;
  priority_threshold: number;
  minutes_per_read: number;
  arrival_minutes: number;
  worklist_size: number;
};
export type CameraWallExtra = {
  kind: "camera_wall";
  positive_label: string;
  event_noun: string;
  alert_threshold: number;
  consecutive_frames_to_alert: number;
  tick_ms: number;
  early_grace_seconds: number;
  control_margin_seconds: number;
  wall_size: number;
  default_cameras: string[];
  tab_label: string;
  title: string;
  note?: string | null;
};
// Mirrors scenario_schema.py's ExampleRecord — a named, complete feature record.
export type ExampleRecord = { label: string; description?: string | null; record: Record<string, number | string> };
export type VoyageZone = { key: string; label: string; description?: string | null };
export type VoyageExplorerExtra = {
  kind: "voyage_explorer";
  // The illustration: a liner's decks (titanic) or an office tower's floors (toxic_leadership).
  scene: "ocean_liner" | "office_tower";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  person_noun: string;
  zone_by: string;
  zones: VoyageZone[];
  filters: string[];
  range_filters: string[];
  name_column?: string | null;
  personas: ExampleRecord[];
  // The positive class is the bad outcome (red), e.g. "bad leadership".
  positive_is_adverse?: boolean;
};
// Mirrors scenario_schema.RiskWatchlistExtra — see RiskWatchlistView.tsx.
export type WatchlistTier = { label: string; min_probability: number; description?: string | null };
export type WatchlistPillar = { label: string; features: string[] };
export type RiskWatchlistExtra = {
  kind: "risk_watchlist";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  entity_noun: string;
  name_column?: string | null;
  detail_columns: string[];
  size_feature?: string | null;
  landscape_x: string;
  landscape_y: string;
  map?: { lat_column: string; lon_column: string; scope: "usa" | "europe" | "world" } | null;
  tiers: WatchlistTier[];
  pillars: WatchlistPillar[];
  outcome_label: string;
  positive_is_adverse: boolean;
  score_label: string;
  outcome_past: string;
  push_up: string;
  push_down: string;
  next_best_offer?: NextBestOffer | null;
};
// Mirrors scenario_schema.NextBestOffer — see NextBestOfferPanel.tsx. Model ids are extra models of the same scenario.
export type NextBestOffer = {
  propensity_model: string;
  recommender?: string | null;
  holdings: Record<string, string>;
  title: string;
  score_label: string;
  top_k: number;
  at_risk_note?: string | null;
};
// Mirrors scenario_schema.SourceLibraryExtra — see SourceLibraryView.tsx.
export type SourceLibraryExtra = { kind: "source_library"; chat_tab_label: string; tab_label: string; title: string };
// Mirrors scenario_schema.ArchitectureMapExtra — the architecture tutorial's map tab (ArchitectureView in RagView).
export type ArchitectureMapExtra = { kind: "architecture_map"; tab_label: string };
// Mirrors scenario_schema.CaseTrackerExtra — see CaseTrackerView.tsx.
export type CaseTrackerExtra = {
  kind: "case_tracker";
  form_tab_label: string;
  tab_label: string;
  title: string;
  empty_text: string;
  filed_label: string;
  receipt_label: string;
  open_pdf_label: string;
  details_label: string;
  truncated_text: string;
};
// Mirrors scenario_schema.RowTriageExtra — see RowTriageView.tsx.
export type RowTriageExtra = {
  kind: "row_triage";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  item_noun: string;
  reviewer_noun: string;
  auto_lane_label: string;
  review_lane_label: string;
  review_at: number;
  tick_seconds: number;
};
// Mirrors scenario_schema.MessageScreeningExtra — see MessageScreeningView.tsx.
export type MessageField = { tag: string; label: string; columns: string[] };
export type MessageScreeningExtra = {
  kind: "message_screening";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  item_noun: string;
  reviewer_noun: string;
  format_label: string;
  text_feature: string;
  text_tag: string;
  fields: MessageField[];
  typology_column?: string | null;
  review_at: number;
  release_label: string;
  escalate_label: string;
};
// Mirrors scenario_schema.FleetHealthExtra — see FleetHealthView.tsx.
export type FleetHealthMeasure = {
  value: "score" | "residual";
  direction: "lower_is_worse" | "higher_is_worse" | "absolute";
  warn_at: number;
  critical_at: number;
  label: string;
  unit: string;
};
export type FleetHealthExtra = {
  kind: "fleet_health";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  unit_noun: string;
  group_column?: string | null;
  order_column?: string | null;
  unit_count: number;
  tick_seconds: number;
  rows_per_tick: number;
  health: FleetHealthMeasure;
  replay_note?: string | null;
};
// Mirrors scenario_schema.NetworkExplorerExtra — see NetworkExplorerView.tsx.
export type NetworkEvent = { date: string; label: string; description?: string | null; url?: string | null };
export type NetworkTieFeatures = { contacts?: string | null; sent?: string | null; received?: string | null; clustering?: string | null; centrality?: string | null };
export type NetworkExplorerExtra = {
  kind: "network_explorer";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  entity_noun: string;
  name_column: string;
  detail_columns: string[];
  size_feature?: string | null;
  tiers: WatchlistTier[];
  pillars: WatchlistPillar[];
  facts: string[];
  outcome_label: string;
  flag_from_tier?: string | null;
  flow_edge_kind: string;
  link_noun: string;
  group_label: string;
  entity_label: string;
  context_label: string;
  events: NetworkEvent[];
  tie_features?: NetworkTieFeatures | null;
  disclaimer?: string | null;
  // Client-side only (never in a scenario.yaml): MoneyTrailView derives a network_explorer
  // config from its own extras to offer the same scored network as a graph. Several edge
  // kinds carry the flow (merged per pair into `flow_edge_kind`, labelled by
  // `flow_kind_labels`), only the rows the graph draws are listed, and an hourly replay
  // ticks faster than a monthly one.
  flow_edge_kinds?: string[] | null;
  flow_kind_labels?: Record<string, string> | null;
  graph_rows_only?: boolean | null;
  replay_tick_ms?: number | null;
  record_label?: string | null; // what the reveal shows, default "public record"
};
// Mirrors scenario_schema.py's DispatchTowerExtra — drives DispatchTowerView.tsx.
export type VehicleGlyph = "plane" | "truck" | "van" | "ship" | "bolt" | "rail";
export type DispatchHub = { key: string; label?: string | null; lat: number; lon: number };
export type DispatchTowerExtra = {
  kind: "dispatch_tower";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  shipment_noun: string;
  hub_feature: string;
  hubs: DispatchHub[];
  map_scope: "usa" | "world";
  offset_x_feature: string;
  offset_y_feature: string;
  offset_units: string;
  choice_features: string[];
  choice_icons: Record<string, VehicleGlyph>;
  grid_size: number;
};
// Mirrors scenario_schema.py's ShipmentGlobeExtra — drives ShipmentGlobeView.tsx.
export type ShipmentLever = {
  feature: string;
  label?: string | null;
  options?: string[] | null;
  deltas?: number[] | null;
  delta_units: string;
};
export type ShipmentGlobeExtra = {
  kind: "shipment_globe";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  shipment_noun: string;
  name_column: string;
  detail_columns: string[];
  origin_lat_column: string;
  origin_lon_column: string;
  origin_label_column: string;
  destination_lat_column: string;
  destination_lon_column: string;
  destination_label_column: string;
  date_column: string;
  mode_feature?: string | null;
  mode_icons: Record<string, VehicleGlyph>;
  size_feature?: string | null;
  tiers: WatchlistTier[];
  flag_from_tier?: string | null;
  levers: ShipmentLever[];
  outcome_label: string;
  outcome_detail_column?: string | null;
  outcome_detail_units: string;
  disclaimer?: string | null;
};
// Mirrors scenario_schema.py's MoneyTrailExtra — drives MoneyTrailView.tsx.
export type MoneyTrailExtra = {
  kind: "money_trail";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  entity_noun: string;
  name_column: string;
  detail_columns: string[];
  holder_type_feature: string;
  person_types: string[];
  size_feature?: string | null;
  flows: { kind: string; label: string }[];
  holding_edge_kind: string;
  countries: { key: string; lat: number; lon: number }[];
  amount_units: string;
  tiers: WatchlistTier[];
  pillars: WatchlistPillar[];
  facts: string[];
  outcome_label: string;
  flag_from_tier?: string | null;
  outcome_detail_column?: string | null;
  case_column?: string | null;
  disclaimer?: string | null;
};
// Mirrors ai_circus_shared.business_rules — the deterministic gate before a tabular model.
export type RuleOutcome = "reject" | "request_info" | "review";
export type Decision = "approve" | "deny" | "review" | "request_info" | "reject";
export type RuleOp = "missing" | "equals" | "not_equals" | "in" | "not_in" | "lt" | "lte" | "gt" | "gte" | "contains_any";
export type RuleCondition = { field: string; op: RuleOp; value?: string | number | string[] | number[] | null; value_field?: string | null };
export type BusinessRule = RuleCondition & {
  key: string;
  label: string;
  family: string;
  outcome: RuleOutcome;
  message: string;
  legal_basis?: string | null;
  when?: RuleCondition | null;
};
export type BusinessRulesConfig = {
  families: { key: string; label: string; description?: string | null }[];
  rules: BusinessRule[];
  outcome_labels: Record<RuleOutcome, string>;
};
export type DecisionPolicy = { approve_at: number; deny_at: number; labels: Record<Decision, string> };
// One rule checked against one record (prediction's /predict `rules`).
export type RuleResult = {
  key: string;
  label: string;
  family: string;
  outcome: RuleOutcome;
  applicable: boolean;
  fired: boolean;
  message: string;
  legal_basis?: string | null;
  evidence?: string | null;
};

// Mirrors scenario_schema.py's CaseDeskExtra — drives CaseDeskView.tsx.
export type CaseDeskExtra = {
  kind: "case_desk";
  tab_label: string;
  title: string;
  subtitle?: string | null;
  locale: "en" | "es";
  case_noun: string;
  case_noun_plural: string;
  reviewer_noun: string;
  authority: string;
  authority_unit?: string | null;
  form_title: string;
  form_code?: string | null;
  name_column?: string | null;
  sections: { title: string; fields: string[] }[];
  equity_columns: string[];
  sample_uploads: { file: string; label: string; description?: string | null }[];
  personas: { label: string; description?: string | null; record: Record<string, number | string> }[];
  computed_fields: { field: string; numerator: string; denominator: string; divisor: number; decimals: number }[];
  note?: string | null;
};

// assistant's POST /extract-record — the boxes read from a scanned application.
export type ExtractedField = { value: string | number; evidence: string; confidence: number; verified: boolean };
export type ExtractedRecord = {
  fields: Record<string, ExtractedField>;
  rejected: Record<string, string>;
  missing: string[];
  model: string;
};

// Mirrors scenario_schema.py's KnowledgeGraphExtra — drives KnowledgeGraphView.tsx.
export type KnowledgeGraphRole = "actor" | "action" | "condition" | "document";
export type KnowledgeGraphShape = "circle" | "square" | "diamond" | "triangle" | "hexagon" | "pill";
export type KnowledgeGraphExtra = {
  kind: "knowledge_graph";
  title: string;
  subtitle?: string | null;
  classes: { key: string; label: string; role: KnowledgeGraphRole; shape: KnowledgeGraphShape }[];
  disclaimer?: string | null;
};
// rag-agent's `knowledge_graph_trace` AG-UI custom event: what one answer retrieved.
export type KnowledgeGraphTrace = { seeds: string[]; nodes: string[]; edges: [string, string, string][] };

export type UiExtras =
  | ArchitectureMapExtra
  | RegionMapExtra
  | LivePlantExtra
  | ProcessOptimizerExtra
  | VoyageExplorerExtra
  | RiskWatchlistExtra
  | NetworkExplorerExtra
  | DispatchTowerExtra
  | ShipmentGlobeExtra
  | MoneyTrailExtra
  | CaseDeskExtra
  | TriageBoardExtra
  | ReadingRoomExtra
  | CameraWallExtra
  | KnowledgeGraphExtra
  | ForecastBoardExtra
  | FleetHealthExtra
  | RowTriageExtra
  | MessageScreeningExtra
  | CaseTrackerExtra
  | SourceLibraryExtra;

// Mirrors scenario_schema.ForecastBoardExtra: what-if levers shift one exogenous feature.
export type ForecastLever = {
  feature: string;
  label: string;
  min_shift: number;
  max_shift: number;
  step: number;
  unit: string;
};
export type ForecastBoardExtra = {
  kind: "forecast_board";
  tab_label: string;
  title: string;
  subtitle: string | null;
  levers: ForecastLever[];
  peak_label: string;
  summary?: "total" | "change";
  series_labels?: Record<string, string>;
  map?: ForecastBoardMap | null;
};
// A schematic map of the board's series: x right, y up, in the map's own units.
export type ForecastMapSite = {
  series: string;
  x: number;
  y: number;
  group?: string | null;
  label?: "right" | "left" | "above" | "below";
};
export type ForecastBoardMap = {
  caption: string;
  width: number;
  height: number;
  lines: [number, number][][];
  sites: ForecastMapSite[];
};

// Mirrors ai_circus_shared.network_graph.NetworkGraph — prediction's GET /graph/{slug}.
export type GraphNode = {
  id: string;
  kind: "row" | "entity" | "context";
  label?: string;
  type?: string;
  description?: string;
  citation?: string;
  group?: string;
};
export type GraphEdge = {
  source: string;
  target: string;
  kind: string;
  weight: number;
  label?: string;
  citation?: string;
  evidence?: string; // a verbatim quote of the cited source (knowledge graphs)
  series: Record<string, number>;
};
export type NetworkGraph = { version: 1; periods: string[]; nodes: GraphNode[]; edges: GraphEdge[] };

// prediction's GET /model/{slug}/out-of-fold — every row scored by a model that never saw it.
export type OutOfFoldRow = { id: string; probability: number; fold: number; contributions: Record<string, number> };
// `explained: false` (large datasets): probabilities only, every row's contributions empty.
export type OutOfFoldScores = { model_name: string; folds: number; explained?: boolean; roc_auc: number | null; rows: OutOfFoldRow[] };

// Mirrors scenario_schema.py's TutorialConfig — drives TutorialView.tsx.
export type TutorialWidget =
  | "dataset_preview"
  | "class_balance"
  | "model_card"
  | "roc_curve"
  | "confusion_matrix"
  | "feature_importance"
  | "examples"
  | "top_terms";
export type TutorialStep = {
  title: string;
  body: string;
  takeaway?: string | null;
  charts: ChartSpec[];
  widgets: TutorialWidget[];
};
export type TutorialConfig = {
  tab_label: string;
  intro: string;
  steps: TutorialStep[];
  examples: ExampleRecord[];
  positive_is_adverse?: boolean;
};

// Mirrors scenario_schema.py's DeepLearningConfig (the scenario.yaml `deep_learning`
// block, as seeded by platform-registry) — drives DeepLearningView.tsx.
export type DlLabel = { key: string; label: string; description?: string | null };
export type DlTrainBudget = {
  // classification only (anomaly_detection trains nothing — it has memory_bank_size)
  epochs?: number | null;
  batch_size: number;
  learning_rate?: number | null;
  max_train_samples?: number | null;
  trainable_layers?: number | null;
  memory_bank_size?: number | null;
};
export type DeepLearningConfig = {
  modality: "text" | "image";
  // classification = supervised fine-tune; anomaly_detection = learns "normal" only.
  task: "classification" | "anomaly_detection";
  anomaly?: { normal_label: string; top_k_fraction: number } | null;
  disclaimer?: string | null;
  labels: DlLabel[];
  base_model: string;
  base_model_revision: string;
  base_model_params: string;
  input_label: string;
  target_label: string;
  target_description?: string | null;
  max_length: number;
  input_examples: string[];
  image_size: number;
  occlusion_grid: number;
  quantize: boolean;
  training: { gpu: DlTrainBudget; cpu: DlTrainBudget; val_fraction: number; seed: number; class_weighted_loss: boolean };
  gallery_size: number;
  reference_size: number;
};

export type ScenarioSummary = {
  slug: string;
  kind: string;
  title: string;
  description: string;
  icon: string;
  // Domain taxonomy slug (see scenario_schema.Industry — industries plus "tutorial" /
  // "society_ethics") — drives ScenarioPicker's Domain filter, orthogonal to `kind`.
  industry: string;
  // Attribution for a ported public dataset (see scenario_schema.py's
  // DatasetCredits) — null for scenarios whose content is original.
  credits?: { source: string; url: string; note?: string | null } | null;
  feature_columns?: string[] | null;
  feature_schema?: Record<string, FeatureSpec> | null;
  // tabular_ml only — seeds the Data tab dashboard; empty/missing falls back to the
  // UI's own generic default (see DataView.tsx).
  default_charts?: ChartSpec[] | null;
  sample_questions: string[];
  // tabular_ml only — "regression" scenarios render a plain "value units"
  // prediction instead of the classification probability view.
  task_type?: string | null;
  target_units?: string | null;
  // tabular_ml only — the dataset column being predicted (not itself a feature).
  target?: string | null;
  // tabular_ml only — a friendly name/description for the target, and (classification
  // only) a mapping from raw class value (e.g. "0"/"1") to a friendly label (e.g.
  // {"0": "Stayed", "1": "Churned"}) — null/absent for regression scenarios and for
  // classification scenarios that don't set one.
  target_label?: string | null;
  target_description?: string | null;
  target_value_labels?: Record<string, string> | null;
  // assisted_form only — drives ui-react's generic form renderer (see FormPanel.tsx).
  form?: FormConfig | null;
  // tabular_ml only — opts this scenario into one of ui-react's three generic 5th
  // workspace tabs (see TabularView.tsx). Absent/null is the common case (the plain
  // 4-tab workspace).
  ui_extras?: UiExtras | null;
  // deep_learning only — see DeepLearningConfig above.
  deep_learning?: DeepLearningConfig | null;
  // data_product only — sources, datasets, metrics, records, access roles and simulator
  // actions driving DataProductView (see dataApi.ts / ai_circus_shared.data_product).
  data_product?: DataProductConfig | null;
  // Owner-declared AI-system metadata for external governance tooling (always carries the
  // stable ai_system_id; see ai_circus_shared.governance). Not rendered by the UI today.
  governance?: Record<string, unknown> | null;
  // tabular_ml only — a guided Tutorial tab (see TutorialView.tsx).
  tutorial?: TutorialConfig | null;
  // tabular_ml with a text feature only — an LLM rubric check over a description of
  // behaviour (see RubricCheckPanel.tsx) and the sentence-embedding challenger model.
  rubric_check?: RubricCheckConfig | null;
  text_challenger?: TextChallengerConfig | null;
  // tabular_ml with deterministic business rules before the model (see CaseDeskExtra).
  rule_columns?: Record<string, FeatureSpec> | null;
  business_rules?: BusinessRulesConfig | null;
  decision_policy?: DecisionPolicy | null;
  // tabular_ml whose assistant also searches reference documents (see DocumentTool).
  document_tool?: DocumentTool | null;
  // conversational_rag with an MCP door (docs/adr/0019): the read-only tools rag-agent serves
  // at /mcp/{slug} — see McpConnectView.
  // `consume`: scenarios whose MCP doors this chat may answer through ("Via MCP").
  mcp?: { expose: string[]; consume: string[] } | null;
  // tabular_ml with task_type "forecast" only — mirrors scenario_schema.TimeSeriesConfig.
  time_series?: TimeSeriesConfig | null;
  // More models of this scenario (docs/adr/0018): each overrides the model fields above, and its
  // `slug` is its address (`slug~id`), which is all prediction's routes need. See modelViews().
  extra_models?: (Partial<ScenarioSummary> & { id: string; title: string; slug: string })[] | null;
  main_model_title?: string | null;
  // tabular_ml only (for now) — the scenario told for someone with no context: the Overview tab.
  story?: ScenarioStory | null;
  // tabular_ml only — the assistant's closed analysis toolset; "drought_watch" also turns the forecast board into
  // the drought control room (DroughtControlRoom.tsx).
  analysis_toolset?: string | null;
  // The components this scenario uses and why, and the request flows inside them (ai_circus_shared.architecture).
  architecture?: { components: string[]; reasons: Record<string, string>; flows: string[] } | null;
};

// Mirrors scenario_schema.StoryConfig. A tab is "overview" | "data" | "assistant" | "tutorial" | "model" |
// "extra" | `model:<id>` | `extra:<id>` (an extra model and its ui_extras tab).
export type StoryFlowStep = {
  title: string;
  text: string;
  kind: "source" | "quality" | "rules" | "model" | "decision" | "person" | "output" | "assistant";
  tab?: string | null;
};
export type StoryDataSource = {
  name: string;
  kind: "table" | "series" | "stream" | "messages" | "network" | "documents" | "images";
  origin: "synthetic" | "public" | "official";
  provider: string;
  feeds: string;
  url?: string | null;
  license?: string | null;
  period?: string | null;
  size?: string | null;
};
export type StoryDemoStep = {
  title: string;
  tab: string;
  section?: "predictions" | "insights" | null;
  show: string;
  say: string;
  ask?: string | null;
};
export type ScenarioStory = {
  headline: string;
  problem: string;
  audience: string[];
  today?: string | null;
  with_ai?: string | null;
  value: { label: string; value: string; note?: string | null }[];
  flow: StoryFlowStep[];
  data_sources: StoryDataSource[];
  models: { model: string; question: string; used_by?: string | null }[];
  demo?: { minutes: number; steps: StoryDemoStep[] } | null;
  // "From the field": a fictional scenario's anonymised origin in its author's own work (StoryFieldNote).
  field_note?: StoryFieldNote | null;
};

export type StoryFieldNote = {
  author: string;
  role: string;
  sector: string;
  years?: string | null;
  text: string;
};

export type TimeSeriesConfig = {
  time_column: string;
  series_id_columns: string[];
  frequency: string;
  horizon: number;
  // The horizons a direct multi-horizon model is trained at (e.g. 7/30/90/180 days), when it has them.
  horizons?: number[] | null;
  season_length: number | null;
  static_features: string[];
  exogenous_features: string[];
  prediction_intervals: number[];
};

// Mirrors scenario_schema.py's DocumentToolConfig: the assistant's document search
// (e.g. prestaciones_sociales' regulations) — its tool name (to recognise it in a
// reply's tool calls), how answers that used it are labelled, and the suggestions
// of the chat's documents-only mode.
export type DocumentTool = {
  name: string;
  label: string;
  description: string;
  sample_questions: string[];
  max_calls_per_run: number;
};

// One of those documents, read whole (assistant's GET /documents/{slug}): `title` is
// its `# ` heading and `note` its provenance line (source, or that it is fictional).
export type ReferenceDocument = { name: string; title: string; note: string; text: string };

// Mirrors scenario_schema.py's RubricCheckConfig / TextChallenger.
export type RubricBehaviour = { key: string; name: string; description: string };
export type RubricCheckConfig = {
  title: string;
  reviewer_role?: string | null;
  intro: string;
  input_label: string;
  placeholder?: string | null;
  max_chars: number;
  text_feature: string;
  subject_noun: string;
  positive_label: string;
  negative_label: string;
  positive: RubricBehaviour[];
  negative: RubricBehaviour[];
  guidance: string;
  examples: { label: string; text: string }[];
};
export type TextChallengerConfig = { embedding_model: string; hf_model_id: string; label: string; estimator: string };
// POST assistant /rubric-check/{slug}
export type RubricCheckResult = {
  verdict: "great" | "mixed" | "toxic" | "unclear";
  verdict_label: string;
  balance: number;
  summary: string;
  behaviours: {
    key: string;
    name: string;
    polarity: "positive" | "negative";
    evidence: string;
    verified: boolean;
    strength: "weak" | "clear" | "strong";
    note: string;
  }[];
  advice: string[];
  model: string;
};

export type PredictionResult = {
  prediction: number;
  contributions: Record<string, number>;
  // Regression-only 90% prediction interval (LightGBM quantile models) — null for
  // classification scenarios or if a scenario has no interval models trained.
  prediction_lower: number | null;
  prediction_upper: number | null;
  // Only with `explainText`: per text feature, every word of the submitted text with its
  // share of that feature's contribution (the rest is words absent from it).
  text_explanations?: Record<string, DlTokenWeight[]> | null;
  // Scenarios with business rules / a decision policy only: every rule's result, the
  // gate (null = passed) and the proposal. A gated record is still scored, but the
  // decision is the gate's.
  rules?: RuleResult[] | null;
  gate?: RuleOutcome | null;
  decision?: Decision | null;
};

export type DatasetSample = {
  // Starts with id_column then display_columns (when the dataset has them) — the
  // record's identity, shown first everywhere and never a model input.
  columns: string[];
  rows: Record<string, string | number | null>[];
  total_rows: number;
  id_column?: string | null;
  display_columns?: string[];
  // Scenarios with business rules: each row's gate and fired rule keys, keyed by row id.
  gates?: Record<string, RuleOutcome | null> | null;
  fired_rules?: Record<string, string[]> | null;
};

// GET /model/{slug}/card — how the deployed model was chosen, and how it scores on
// the hold-out it never saw (scored before the final refit, so leakage-free).
export type ModelCard = {
  model_name: string;
  task_type: string;
  target: string;
  test_score: number;
  selection_metric: string | null;
  cv_folds: number | null;
  accuracy_gain_threshold_for_complexity: number | null;
  candidates: { name: string; selection_score: number; metrics: Record<string, number> }[];
  metrics: Record<string, number>;
  holdout_evaluation: {
    n: number;
    threshold: number;
    positive_rate: number;
    roc_curve: { fpr: number[]; tpr: number[] };
    confusion_matrix: { tn: number; fp: number; fn: number; tp: number };
  } | null;
  global_feature_importance: FeatureImportance[];
  training_rows: number | null;
  holdout_rows: number | null;
  // Free-text scenarios: which terms push predictions up/down, and the sentence-
  // embedding challenger scored on the same split (null until trained).
  text_columns?: string[];
  text_term_importance?: Record<string, { positive: TextTerm[]; negative: TextTerm[] }>;
  challenger?: ChallengerCard | null;
};
export type TextTerm = { term: string; weight: number; docs: number };
export type ChallengerCard = {
  name: string;
  label: string;
  embedding_model: string;
  hf_model_id: string;
  embedding_dim: number;
  selection_score: number;
  metrics: Record<string, number>;
  holdout_evaluation: ModelCard["holdout_evaluation"];
  global_feature_importance: FeatureImportance[];
  gain_over_deployed: number | null;
  would_be_adopted: boolean;
};

export type FeatureImportance = { feature: string; importance: number };
export type CategoryBreakdown = { category: string; score: number; n: number };

export type DatasetEvaluation = {
  task_type: string;
  target: string;
  n: number;
  metrics: Record<string, number>;
  breakdown_feature: string | null;
  breakdown: CategoryBreakdown[];
  actuals: number[];
  predictions: number[];
  prediction_lower: number[] | null;
  prediction_upper: number[] | null;
};

export type DatasetExplainability = {
  feature_importance: FeatureImportance[];
  sample_size: number;
};

export type LlmProviderModel = {
  model_name: string;
  label: string;
  route_exists: boolean;
  model: string | null;
  api_base: string | null;
  vision: boolean;
};

export type LlmProvider = {
  provider: string;
  label: string;
  needs_key: boolean;
  needs_base: boolean;
  env_vars: string[];
  hint: string;
  // A provider is one API key; most route a single model (one-element array), but
  // e.g. GroqCloud routes more than one model off the same key — see
  // platform_registry.core.llm_settings.PROVIDERS.
  models: LlmProviderModel[];
};

export type LlmProviderTest = {
  ok: boolean;
  error: string | null;
  latency_ms: number | null;
  reply?: string | null;
};

function headers(accessToken: string | null): HeadersInit {
  return accessToken ? { Authorization: `Bearer ${accessToken}`, "Content-Type": "application/json" } : { "Content-Type": "application/json" };
}

async function asJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status} ${await response.text()}`);
  }
  return response.json() as Promise<T>;
}

export async function listEntitledScenarios(
  baseUrl: string,
  orgId: string,
  accessToken: string | null,
): Promise<ScenarioSummary[]> {
  const response = await fetch(`${baseUrl}/entitlements/${orgId}`, { headers: headers(accessToken) });
  return asJson<ScenarioSummary[]>(response);
}

/**
 * Confirms an admin key is real before the login screen commits to it — cheap
 * fail-fast so a bad key doesn't sail through to the scenario picker only to error
 * on every scenario's own chat/predict call. `/entitlements/{org_id}` itself now also
 * enforces (server-side, see platform_registry.api.require_org_match) that the
 * caller's resolved identity actually matches the requested org, but a wrong admin
 * key would otherwise still resolve to *some* org via Keycloak/fallthrough — this check
 * confirms the key itself is real. `/llm-settings/active-model` is admin-gated: 401
 * means a bad key; 200 or 404 ("no active model set yet") both mean the bearer token
 * cleared that gate.
 */
export async function verifyAdminKey(baseUrl: string, adminKey: string): Promise<boolean> {
  const response = await fetch(`${baseUrl}/llm-settings/active-model`, { headers: headers(adminKey) });
  return response.status !== 401;
}

/**
 * Confirms an engineering-demo key is real before the login screen commits to it —
 * same reasoning as verifyAdminKey above, against platform-registry's dedicated
 * verify-engineering-demo-key endpoint (this key isn't admin-gated, so it can't use
 * /llm-settings/active-model).
 */
export async function verifyEngineeringDemoKey(baseUrl: string, demoKey: string): Promise<boolean> {
  const response = await fetch(`${baseUrl}/auth/verify-engineering-demo-key`, { headers: headers(demoKey) });
  return response.status !== 401;
}

// explain=false: probabilities only (no SHAP) — for scoring a whole dataset at once.
// explainText: per-word contributions of text features (≤ 50 records).
// model="challenger": the scenario's sentence-embedding text challenger (≤ 50 records).
export type PredictOptions = { explain?: boolean; explainText?: boolean; model?: "champion" | "challenger" };

export async function predict(
  baseUrl: string,
  scenarioSlug: string,
  records: Record<string, unknown>[],
  accessToken: string | null,
  options: PredictOptions = {},
): Promise<{ predictions: PredictionResult[] }> {
  // One consolidated prediction instance serves every tabular_ml scenario — see root
  // plan's "Consolidation mechanism" decision — routed here by scenarioSlug.
  const response = await fetch(`${baseUrl}/predict/${scenarioSlug}`, {
    method: "POST",
    headers: headers(accessToken),
    body: JSON.stringify({
      records,
      ...(options.explain === false ? { explain: false } : {}),
      ...(options.explainText ? { explain_text: true } : {}),
      ...(options.model === "challenger" ? { model: "challenger" } : {}),
    }),
  });
  return asJson(response);
}

export async function rubricCheck(
  baseUrl: string,
  scenarioSlug: string,
  text: string,
  accessToken: string | null,
): Promise<RubricCheckResult> {
  const response = await fetch(`${baseUrl}/rubric-check/${scenarioSlug}`, {
    method: "POST",
    headers: headers(accessToken),
    body: JSON.stringify({ text }),
  });
  return asJson(response);
}

export async function datasetSample(
  baseUrl: string,
  scenarioSlug: string,
  limit: number,
  accessToken: string | null,
): Promise<DatasetSample> {
  const response = await fetch(`${baseUrl}/dataset/${scenarioSlug}/sample?limit=${limit}`, {
    headers: headers(accessToken),
  });
  return asJson(response);
}

export async function modelCard(baseUrl: string, scenarioSlug: string, accessToken: string | null): Promise<ModelCard> {
  const response = await fetch(`${baseUrl}/model/${scenarioSlug}/card`, { headers: headers(accessToken) });
  return asJson(response);
}

/** Per entitled scenario: does a trained model exist for the caller's tenant? (prediction `GET /models/status`) */
export async function modelsStatus(
  baseUrl: string,
  scenarioSlugs: string[],
  accessToken: string | null,
): Promise<Record<string, boolean>> {
  const query = encodeURIComponent(scenarioSlugs.join(","));
  const response = await fetch(`${baseUrl}/models/status?scenarios=${query}`, { headers: headers(accessToken) });
  return (await asJson<{ trained: Record<string, boolean> }>(response)).trained;
}

/** Mirrors prediction's ForecastSeriesOut (docs/adr/0016-time-series-forecasting.md). */
export type ForecastSeries = {
  key: Record<string, string>;
  label: string;
  history: { ds: string[]; y: number[] };
  // bands keyed by level ("80", "95")
  forecast: { ds: string[]; mean: number[]; bands: Record<string, { lower: number[]; upper: number[] }> };
  exogenous: Record<string, number>[];
  peak: { ds: string; value: number };
};

export type Forecast = {
  model_name: string;
  frequency: string;
  horizon: number;
  levels: string[];
  // Whether a what-if re-forecasts (the selected model reads the exogenous features).
  what_if: boolean;
  series: ForecastSeries[];
};

export type ForecastBacktest = {
  selection_metric: string;
  selected: string;
  horizon: number;
  candidates: { name: string; metrics: Record<string, number> }[];
  windows: {
    cutoff: string;
    series: { key: Record<string, string>; label: string; ds: string[]; actual: number[]; forecasts: Record<string, number[]> }[];
  }[];
};

export async function fetchForecast(baseUrl: string, scenarioSlug: string, accessToken: string | null): Promise<Forecast> {
  const response = await fetch(`${baseUrl}/forecast/${scenarioSlug}`, { headers: headers(accessToken) });
  return asJson(response);
}

export async function forecastWhatIf(
  baseUrl: string,
  scenarioSlug: string,
  series: string | null,
  shifts: Record<string, number>,
  accessToken: string | null,
): Promise<{ re_forecast: boolean; series: ForecastSeries }> {
  const response = await fetch(`${baseUrl}/forecast/${scenarioSlug}/what-if`, {
    method: "POST",
    headers: headers(accessToken),
    body: JSON.stringify({ series, shifts }),
  });
  return asJson(response);
}

export async function fetchForecastBacktest(
  baseUrl: string,
  scenarioSlug: string,
  accessToken: string | null,
): Promise<ForecastBacktest> {
  const response = await fetch(`${baseUrl}/model/${scenarioSlug}/backtest`, { headers: headers(accessToken) });
  return asJson(response);
}

/** Mirrors prediction's ModelDriftOut: the caller's own recent scoring traffic vs. the training data (PSI). */
export type ModelDrift = {
  // False for a model trained before drift references existed — retraining starts the tracking.
  available: boolean;
  window_rows: number;
  min_rows: number;
  window_size: number;
  score_psi: number | null;
  features: { feature: string; psi: number }[];
  thresholds: { moderate: number; significant: number };
};

export async function modelDrift(baseUrl: string, scenarioSlug: string, accessToken: string | null): Promise<ModelDrift> {
  const response = await fetch(`${baseUrl}/model/${scenarioSlug}/drift`, { headers: headers(accessToken) });
  return asJson(response);
}

export async function networkGraph(baseUrl: string, scenarioSlug: string, accessToken: string | null): Promise<NetworkGraph> {
  const response = await fetch(`${baseUrl}/graph/${scenarioSlug}`, { headers: headers(accessToken) });
  return asJson(response);
}

// rag-agent's GET /knowledge-graph/{slug} — the tenant's knowledge graph (documents.knowledge_graph).
export async function knowledgeGraph(baseUrl: string, scenarioSlug: string, accessToken: string | null): Promise<NetworkGraph> {
  const response = await fetch(`${baseUrl}/knowledge-graph/${scenarioSlug}`, { headers: headers(accessToken) });
  return asJson(response);
}

export async function outOfFoldScores(baseUrl: string, scenarioSlug: string, accessToken: string | null): Promise<OutOfFoldScores> {
  const response = await fetch(`${baseUrl}/model/${scenarioSlug}/out-of-fold`, { headers: headers(accessToken) });
  return asJson(response);
}

export async function datasetEvaluation(
  baseUrl: string,
  scenarioSlug: string,
  limit: number,
  accessToken: string | null,
): Promise<DatasetEvaluation> {
  const response = await fetch(`${baseUrl}/dataset/${scenarioSlug}/evaluation?limit=${limit}`, {
    headers: headers(accessToken),
  });
  return asJson(response);
}

export async function datasetExplainability(
  baseUrl: string,
  scenarioSlug: string,
  limit: number,
  accessToken: string | null,
): Promise<DatasetExplainability> {
  const response = await fetch(`${baseUrl}/dataset/${scenarioSlug}/explainability?limit=${limit}`, {
    headers: headers(accessToken),
  });
  return asJson(response);
}

export async function listLlmProviders(baseUrl: string, accessToken: string | null): Promise<LlmProvider[]> {
  const response = await fetch(`${baseUrl}/llm-settings/providers`, { headers: headers(accessToken) });
  return asJson(response);
}

export async function testLlmProvider(
  baseUrl: string,
  provider: string,
  modelName: string,
  accessToken: string | null,
): Promise<LlmProviderTest> {
  const response = await fetch(`${baseUrl}/llm-settings/providers/${provider}/models/${modelName}/test`, {
    method: "POST",
    headers: headers(accessToken),
  });
  return asJson(response);
}

export async function getActiveLlmModel(baseUrl: string, accessToken: string | null): Promise<string | null> {
  const response = await fetch(`${baseUrl}/llm-settings/active-model`, { headers: headers(accessToken) });
  if (response.status === 404) return null; // no default seeded yet — not an error
  const body = await asJson<{ model_name: string }>(response);
  return body.model_name;
}

export async function setActiveLlmModel(
  baseUrl: string,
  modelName: string,
  accessToken: string | null,
): Promise<string> {
  const response = await fetch(`${baseUrl}/llm-settings/active-model`, {
    method: "PUT",
    headers: headers(accessToken),
    body: JSON.stringify({ model_name: modelName }),
  });
  const body = await asJson<{ model_name: string }>(response);
  return body.model_name;
}

export type ActiveVoiceSettings = { stt_provider: string; tts_provider: string };

/**
 * Which STT/TTS provider agui-voice should use right now — the admin Settings
 * page's voice-mode picker, mirroring getActiveLlmModel/setActiveLlmModel above.
 */
export async function getActiveVoiceSettings(
  baseUrl: string,
  accessToken: string | null,
): Promise<ActiveVoiceSettings | null> {
  const response = await fetch(`${baseUrl}/voice-settings/active`, { headers: headers(accessToken) });
  if (response.status === 404) return null; // no default seeded yet — not an error
  return asJson<ActiveVoiceSettings>(response);
}

export async function setActiveVoiceSettings(
  baseUrl: string,
  sttProvider: string,
  ttsProvider: string,
  accessToken: string | null,
): Promise<ActiveVoiceSettings> {
  const response = await fetch(`${baseUrl}/voice-settings/active`, {
    method: "PUT",
    headers: headers(accessToken),
    body: JSON.stringify({ stt_provider: sttProvider, tts_provider: ttsProvider }),
  });
  return asJson<ActiveVoiceSettings>(response);
}

export type ConversationSummary = { id: string; title: string; created_at: string; updated_at: string };
export type ConversationMessage = { id: string; role: string; content: unknown; created_at: string };

/**
 * This caller's past conversations for `scenarioSlug`, most-recently-updated
 * first — powers the chat's conversation sidebar (list + resume + delete).
 * Backed by each scenario service's own `conversations`/`messages` tables (see
 * ai_circus_shared.conversations), independent of the AG-UI/LangGraph run itself.
 */
export async function listConversations(
  baseUrl: string,
  scenarioSlug: string,
  accessToken: string | null,
): Promise<ConversationSummary[]> {
  const response = await fetch(`${baseUrl}/conversations/${scenarioSlug}`, { headers: headers(accessToken) });
  return asJson<ConversationSummary[]>(response);
}

/** Every reference document the scenario's assistant can search (`documents.tool`). */
export async function referenceDocuments(
  baseUrl: string,
  scenarioSlug: string,
  accessToken: string | null,
): Promise<ReferenceDocument[]> {
  const response = await fetch(`${baseUrl}/documents/${scenarioSlug}`, { headers: headers(accessToken) });
  return asJson<ReferenceDocument[]>(response);
}

/** The sidebar's "+ New conversation" button. */
export async function createConversation(
  baseUrl: string,
  scenarioSlug: string,
  title: string | null,
  accessToken: string | null,
): Promise<ConversationSummary> {
  const response = await fetch(`${baseUrl}/conversations/${scenarioSlug}`, {
    method: "POST",
    headers: headers(accessToken),
    body: JSON.stringify({ title }),
  });
  return asJson<ConversationSummary>(response);
}

/** Full transcript for resuming a past conversation — seeds ChatPanel's `initialMessages`. */
export async function getConversationMessages(
  baseUrl: string,
  scenarioSlug: string,
  conversationId: string,
  accessToken: string | null,
): Promise<ConversationMessage[]> {
  const response = await fetch(`${baseUrl}/conversations/${scenarioSlug}/${conversationId}/messages`, {
    headers: headers(accessToken),
  });
  return asJson<ConversationMessage[]>(response);
}

/** The sidebar's per-conversation delete button. */
export async function deleteConversation(
  baseUrl: string,
  scenarioSlug: string,
  conversationId: string,
  accessToken: string | null,
): Promise<void> {
  const response = await fetch(`${baseUrl}/conversations/${scenarioSlug}/${conversationId}`, {
    method: "DELETE",
    headers: headers(accessToken),
  });
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status} ${await response.text()}`);
  }
}

export type ChatModel = { model: string; provider: string | null; vision: boolean };

/**
 * The model (and its provider) that would answer this scenario's next chat message —
 * lets the UI show it before the first reply, not just alongside each answer.
 * `vision` tells ChatPanel's attach flow whether an attached image can go straight
 * to this model or needs OCR text-extraction first (see extractDocument below).
 */
export async function chatModel(baseUrl: string, scenarioSlug: string, accessToken: string | null): Promise<ChatModel> {
  const response = await fetch(`${baseUrl}/model/${scenarioSlug}`, { headers: headers(accessToken) });
  return asJson<ChatModel>(response);
}

export type DocumentExtract = {
  filename: string;
  kind: "text" | "markdown" | "docx" | "pdf" | "image";
  text: string;
  truncated: boolean;
  page_count: number | null;
  used_ocr: boolean;
};

/**
 * Best-effort text extraction for a session-only chat attachment — platform-registry
 * never persists the file (see platform_registry.core.document_extraction's module
 * docstring); the extracted text is folded into the next chat message as plain text
 * by ChatPanel's `send()` and then discarded along with the `File` object itself.
 * Called for every non-image attachment (pdf/docx/md/txt), and for an image
 * attachment when the scenario's active model has no vision support (ChatModel.vision).
 */
export async function extractDocument(
  platformRegistryUrl: string,
  file: File,
  accessToken: string | null,
): Promise<DocumentExtract> {
  const body = new FormData();
  body.append("file", file, file.name);
  const response = await fetch(`${platformRegistryUrl}/documents/extract`, {
    method: "POST",
    // No Content-Type header here: the browser sets multipart/form-data with the
    // right boundary itself — setting it manually (as headers() would, via its
    // "application/json" default) breaks the multipart parse server-side.
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    body,
  });
  return asJson<DocumentExtract>(response);
}

export type SubmissionError = { errors: Record<string, string> };

/**
 * Submit an assisted_form scenario's form. The backend (form-agent) is the final
 * validation authority — see ai_circus_shared.form_validation — so a 422 here can
 * happen even though FormPanel's own client-side check already passed; that's a
 * feedback bug in the client-side mirror, not something to paper over.
 */
export async function submitForm(
  baseUrl: string,
  scenarioSlug: string,
  fields: Record<string, string>,
  accessToken: string | null,
): Promise<{ case_number: string } | SubmissionError> {
  const response = await fetch(`${baseUrl}/submissions/${scenarioSlug}`, {
    method: "POST",
    headers: headers(accessToken),
    body: JSON.stringify({ fields }),
  });
  if (response.status === 422) {
    const body = await asJson<{ detail: SubmissionError }>(response);
    return body.detail;
  }
  return asJson<{ case_number: string }>(response);
}

async function asBlob(response: Response): Promise<Blob> {
  if (!response.ok) throw new Error(`Request failed: ${response.status} ${await response.text()}`);
  return response.blob();
}

/** The form as filled so far, as a watermarked draft PDF (never persisted). */
export async function draftFormPdf(
  baseUrl: string,
  scenarioSlug: string,
  fields: Record<string, string>,
  accessToken: string | null,
): Promise<Blob> {
  const response = await fetch(`${baseUrl}/forms/${scenarioSlug}/pdf`, {
    method: "POST",
    headers: headers(accessToken),
    body: JSON.stringify({ fields }),
  });
  return asBlob(response);
}

/** The filed copy of one of the caller's own submissions — stamp, signature, receipt page. */
/** Mirrors rag-agent's SourcesOut: what the caller's tenant's agent can search. */
export type IndexedSources = { sources: { source: string; passages: number }[]; truncated: boolean };

export async function indexedSources(baseUrl: string, scenarioSlug: string, accessToken: string | null): Promise<IndexedSources> {
  const response = await fetch(`${baseUrl}/documents/${scenarioSlug}`, { headers: headers(accessToken) });
  return asJson(response);
}

export async function sourcePassages(baseUrl: string, scenarioSlug: string, source: string, accessToken: string | null): Promise<{ source: string; passages: string[] }> {
  const response = await fetch(`${baseUrl}/documents/${scenarioSlug}/passages?source=${encodeURIComponent(source)}`, { headers: headers(accessToken) });
  return asJson(response);
}

/** Mirrors form-agent's CasesOut: the caller's own filed cases, newest first. */
export type FiledCase = { case_number: string; submitted_at: string | null; verification_code: string | null; fields: Record<string, string> };
export type FiledCases = { cases: FiledCase[]; truncated: boolean };

export async function filedCases(baseUrl: string, scenarioSlug: string, accessToken: string | null): Promise<FiledCases> {
  const response = await fetch(`${baseUrl}/submissions/${scenarioSlug}`, { headers: headers(accessToken) });
  return asJson(response);
}

export async function submissionPdf(
  baseUrl: string,
  scenarioSlug: string,
  caseNumber: string,
  accessToken: string | null,
): Promise<Blob> {
  const response = await fetch(`${baseUrl}/submissions/${scenarioSlug}/${encodeURIComponent(caseNumber)}/pdf`, {
    headers: headers(accessToken),
  });
  return asBlob(response);
}

/** The boxes of a scanned application, read from its OCR text by the assistant's LLM. */
export async function extractRecord(
  baseUrl: string,
  scenarioSlug: string,
  text: string,
  accessToken: string | null,
): Promise<ExtractedRecord> {
  const response = await fetch(`${baseUrl}/extract-record/${scenarioSlug}`, {
    method: "POST",
    headers: headers(accessToken),
    body: JSON.stringify({ text }),
  });
  return asJson(response);
}

/** One of a case desk's fictional scanned applications, as a File ready to read. */
export async function intakeSample(
  baseUrl: string,
  scenarioSlug: string,
  filename: string,
  accessToken: string | null,
): Promise<File> {
  const response = await fetch(`${baseUrl}/intake-samples/${scenarioSlug}/${encodeURIComponent(filename)}`, {
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
  });
  const blob = await asBlob(response);
  return new File([blob], filename, { type: blob.type || "application/pdf" });
}

/** One of the scenario's fictional sample documents, as a File ready to attach to the chat. */
export async function sampleUpload(
  baseUrl: string,
  scenarioSlug: string,
  filename: string,
  accessToken: string | null,
): Promise<File> {
  const response = await fetch(`${baseUrl}/samples/${scenarioSlug}/${encodeURIComponent(filename)}`, {
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
  });
  const blob = await asBlob(response);
  return new File([blob], filename, { type: blob.type || "application/octet-stream" });
}

/**
 * The chat panel's loudspeaker icon: synthesizes `text` as speech via agui-voice's
 * one-shot `POST /tts/{scenario_slug}` (see SpeakerButton.tsx) — a plain WAV blob,
 * decoupled from the live voice WebSocket session (useVoiceSession.ts).
 */
export async function speakText(
  voiceUrl: string,
  scenarioSlug: string,
  text: string,
  accessToken: string | null,
): Promise<Blob> {
  const response = await fetch(`${voiceUrl}/tts/${scenarioSlug}`, {
    method: "POST",
    headers: headers(accessToken),
    body: JSON.stringify({ text }),
  });
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status} ${await response.text()}`);
  }
  return response.blob();
}

/** What agui-voice heard in a recording; `reason` says why there is no text (`silent`, `no-speech`). */
export type HeardSpeech = { text: string; language: string | null; reason: "silent" | "no-speech" | null };

/** The chat's dictation mic: a recording (16 kHz mono WAV) as text, via agui-voice's `POST /stt/{scenario_slug}`. */
export async function transcribeSpeech(
  voiceUrl: string,
  scenarioSlug: string,
  recording: Blob,
  accessToken: string | null,
  signal?: AbortSignal,
): Promise<HeardSpeech> {
  const response = await fetch(`${voiceUrl}/stt/${scenarioSlug}`, {
    method: "POST",
    headers: { ...headers(accessToken), "Content-Type": "audio/wav" },
    body: recording,
    signal,
  });
  return asJson<HeardSpeech>(response);
}

export type VoiceProviderOption = {
  id: string;
  label: string;
  available: boolean;
  reason: string | null;
};

export type VoiceProviderGroup = {
  active: string;
  options: VoiceProviderOption[];
};

export type VoiceProviders = {
  stt: VoiceProviderGroup;
  tts: VoiceProviderGroup;
};

/**
 * Which STT/TTS provider agui-voice would actually use for this scenario's next
 * voice turn, plus every provider it knows how to construct (self-hosted always
 * available; a cloud one only if its API key is configured on this instance) —
 * powers both the voice button's tooltip (MicButton.tsx) and
 * the admin Settings page's voice-mode picker.
 */
export async function voiceProviders(
  voiceUrl: string,
  scenarioSlug: string,
  accessToken: string | null,
): Promise<VoiceProviders> {
  const response = await fetch(`${voiceUrl}/providers/${scenarioSlug}`, { headers: headers(accessToken) });
  return asJson<VoiceProviders>(response);
}

// ── Data platform manager (admin-only) ──────────────────────────────────────
// Mirrors services/data-platform-manager/src/data_platform_manager/api.py and
// core/roadmap.py. Every call here is gated server-side on ADMIN_API_KEY, same
// as the LLM/voice settings calls above — this section of the Settings page is
// only ever rendered when `isAdmin` is true (see Settings.tsx).

export type DataPlatformStatus = "live" | "partial" | "planned";
export type CapabilityPillar = "data" | "ai-bi-ml" | "governance";

export type Capability = {
  pillar: CapabilityPillar;
  name: string;
  status: DataPlatformStatus;
  note: string;
};

export async function getRoadmap(baseUrl: string, accessToken: string | null): Promise<Capability[]> {
  const response = await fetch(`${baseUrl}/roadmap`, { headers: headers(accessToken) });
  return asJson<Capability[]>(response);
}

// ── Governance overview (platform-registry GET /governance/overview, admin-only) ─
// Mirrors platform_registry.core.governance_overview's models.

export type GovernanceSwitch = { env: string; label: string; enabled: boolean };
export type GovernanceAiSystem = {
  slug: string;
  ai_system_id: string;
  kind: string;
  title: string;
  declared: boolean;
  owner: string | null;
  risk_category: string;
  oversight: string | null;
  personal_data: boolean | null;
};
export type GovernanceAuditEntry = {
  id: number;
  ts: string;
  actor: string;
  action: string;
  target_type: string;
  target_id: string;
  org_id: string | null;
};
export type GovernanceOverview = {
  switches: GovernanceSwitch[];
  event_sink: string | null;
  inventory_path: string | null;
  ai_systems: {
    total: number;
    declared: number;
    by_risk: Record<string, number>;
    by_oversight: Record<string, number>;
    items: GovernanceAiSystem[];
  };
  audit: {
    enabled: boolean;
    entries: number;
    verification: { ok: boolean; checked: number; first_invalid_id: number | null; reason: string | null } | null;
    recent: GovernanceAuditEntry[];
  };
};

export async function getGovernanceOverview(platformRegistryUrl: string, accessToken: string | null): Promise<GovernanceOverview> {
  const response = await fetch(`${platformRegistryUrl}/governance/overview`, { headers: headers(accessToken) });
  return asJson<GovernanceOverview>(response);
}

/** The AI-BOM (CycloneDX 1.6) as a Blob, for the dashboard's download button. */
export async function downloadGovernanceInventory(platformRegistryUrl: string, accessToken: string | null): Promise<Blob> {
  const response = await fetch(`${platformRegistryUrl}/governance/inventory`, { headers: headers(accessToken) });
  if (!response.ok) throw new Error(`Request failed: ${response.status} ${await response.text()}`);
  return response.blob();
}

// ── Admin platform dashboard (data-platform-manager GET /platform/status) ────────
// Mirrors data_platform_manager.core.platform_status's dataclasses exactly.

export type ComponentGroup = "services" | "infra" | "observability";
export type ComponentHealth = "up" | "degraded" | "down" | "stopped" | "not_deployed";

export type PodInfo = {
  ready: boolean;
  restarts: number;
  phase: string;
  age_seconds: number | null;
};

export type ServiceState = "running" | "starting" | "stopping" | "stopped" | "partial" | "not_deployed";

/** Start/Stop state of an optional component (data_platform_manager.core.workloads). */
export type ServiceControl = {
  state: ServiceState;
  deploy_hint: string;
  stop_effect: string;
  /** The most a Start may add: one replica of each workload now at 0, by memory limit (null: one sets no limit). */
  memory_limit_bytes?: number | null;
};

export type ComponentStatus = {
  name: string;
  group: ComponentGroup;
  status: ComponentHealth;
  latency_ms: number | null;
  detail: string;
  description: string;
  /** Browser-facing admin console for this component (Langfuse, MLflow, ...), if any. */
  console_url: string | null;
  /** Only populated when data-platform-manager itself runs inside k8s. */
  pod: PodInfo | null;
  /** Only for optional components, and only inside k8s — drives the Start/Stop button. */
  control: ServiceControl | null;
  /** The `app` labels of its workloads — what GET /platform/resources reports its usage under. */
  workloads?: string[];
};

export type PlatformStatus = {
  checked_at: string;
  in_cluster: boolean;
  components: ComponentStatus[];
};

export async function getPlatformStatus(baseUrl: string, accessToken: string | null): Promise<PlatformStatus> {
  const response = await fetch(`${baseUrl}/platform/status`, { headers: headers(accessToken) });
  return asJson<PlatformStatus>(response);
}

export type PingResult = { ok: boolean; latency_ms: number | null; detail: string };

/** Probe one component a few times in a row, server-side (the browser can't reach most of them). */
export async function pingComponent(
  baseUrl: string,
  name: string,
  accessToken: string | null,
): Promise<{ name: string; results: PingResult[] }> {
  const response = await fetch(`${baseUrl}/platform/components/${encodeURIComponent(name)}/ping`, {
    method: "POST",
    headers: headers(accessToken),
  });
  return asJson(response);
}

/** Start (scale to 1) or stop (scale to 0) an optional component — k3s only. */
export async function setComponentRunning(
  baseUrl: string,
  name: string,
  running: boolean,
  accessToken: string | null,
): Promise<{ name: string; action: string; requested_at: string }> {
  const action = running ? "start" : "stop";
  const response = await fetch(`${baseUrl}/platform/components/${encodeURIComponent(name)}/${action}`, {
    method: "POST",
    headers: headers(accessToken),
  });
  return asJson(response);
}

// ── Admin resource monitor (GET /platform/resources) ─────────────────────────
// Mirrors data_platform_manager.core.resources' dataclasses exactly.

export type NodeUsage = {
  name: string;
  cpu_cores: number;
  cpu_allocatable_cores: number;
  memory_bytes: number;
  memory_allocatable_bytes: number;
  /** The kubelet's MemoryPressure condition — it is evicting pods. */
  memory_pressure: boolean;
};

/** The machine the node runs on (on k3d: the Linux/WSL host) — the real memory headroom. */
export type HostMemory = {
  total_bytes: number;
  available_bytes: number;
  swap_total_bytes: number;
  swap_used_bytes: number;
};

export type WorkloadUsage = {
  name: string;
  pods: number;
  cpu_cores: number;
  memory_bytes: number;
  memory_limit_bytes: number | null;
};

export type GpuDevice = {
  index: number;
  name: string;
  utilization_pct: number | null;
  memory_used_bytes: number | null;
  memory_total_bytes: number | null;
  temperature_c: number | null;
  power_w: number | null;
  power_limit_w: number | null;
};

export type GpuReport = {
  available: boolean;
  reason: string | null;
  driver_version: string | null;
  devices: GpuDevice[];
};

export type ResourceReport = {
  checked_at: string;
  /** CPU/memory (Kubernetes Metrics API) — false outside k3s, with `reason`. */
  available: boolean;
  reason: string | null;
  gpu: GpuReport;
  host: HostMemory | null;
  nodes: NodeUsage[];
  workloads: WorkloadUsage[];
};

export async function getPlatformResources(baseUrl: string, accessToken: string | null): Promise<ResourceReport> {
  const response = await fetch(`${baseUrl}/platform/resources`, { headers: headers(accessToken) });
  return asJson<ResourceReport>(response);
}

export type RateLimit = {
  model_name: string | null;
  rpm: number | null;
  tpm: number | null;
};

export async function getGatewayRateLimits(baseUrl: string, accessToken: string | null): Promise<RateLimit[]> {
  const response = await fetch(`${baseUrl}/gateway/rate-limits`, { headers: headers(accessToken) });
  return asJson<RateLimit[]>(response);
}

export type PipelineJobState = "not_run" | "running" | "succeeded" | "failed";

export type PipelineJob = {
  name: string;
  state: PipelineJobState;
  started_at: string | null;
  completed_at: string | null;
};

export type PipelineJobsResult = {
  available: boolean;
  reason: string | null;
  jobs: PipelineJob[];
};

export async function getPipelineJobs(baseUrl: string, accessToken: string | null): Promise<PipelineJobsResult> {
  const response = await fetch(`${baseUrl}/pipeline/jobs`, { headers: headers(accessToken) });
  return asJson<PipelineJobsResult>(response);
}

/** Delete-and-recreate one pipeline Job (k3s only — see api.py's docstring). */
export async function triggerPipelineJob(
  baseUrl: string,
  jobName: string,
  accessToken: string | null,
): Promise<{ job: string; triggered_at: string }> {
  const response = await fetch(`${baseUrl}/pipeline/jobs/${jobName}/trigger`, {
    method: "POST",
    headers: headers(accessToken),
  });
  return asJson(response);
}

export type PipelineTriggerEvent = { job: string; triggered_at: string };

/**
 * Recent pipeline-trigger events read directly off the optional Data
 * Platform profile's Kafka topic — empty if that profile isn't running (see
 * api.py's docstring), not an error.
 */
export async function getRecentPipelineTriggerEvents(
  baseUrl: string,
  accessToken: string | null,
): Promise<PipelineTriggerEvent[]> {
  const response = await fetch(`${baseUrl}/events/pipeline-triggers`, { headers: headers(accessToken) });
  return asJson<PipelineTriggerEvent[]>(response);
}

export type CdcStatus = { slot_exists: boolean; active: boolean | null; confirmed_flush_lsn: string | null };

/** Whether the CDC replication slot exists yet, and its current WAL position. */
export async function getCdcStatus(baseUrl: string, accessToken: string | null): Promise<CdcStatus> {
  const response = await fetch(`${baseUrl}/cdc/status`, { headers: headers(accessToken) });
  return asJson<CdcStatus>(response);
}

export type CdcChange = { schema: string; table: string; operation: string; columns: Record<string, string> };
export type CdcPollResult = { slot_created: boolean; changes_captured: number; changes: CdcChange[] };

/**
 * Change-data-capture, on demand: reads real changes off Postgres's logical
 * replication slot and forwards each to Kafka (see api.py's docstring) —
 * unlike the pipeline-trigger events above, this is a genuine WAL read, not
 * the app re-publishing its own writes.
 */
export async function pollCdc(baseUrl: string, accessToken: string | null): Promise<CdcPollResult> {
  const response = await fetch(`${baseUrl}/cdc/poll`, { method: "POST", headers: headers(accessToken) });
  return asJson<CdcPollResult>(response);
}

export type LakehouseTableInfo = { table: string; rows_ingested?: number; total_rows: number; snapshot_count: number };

/**
 * Snapshot the demo collection's current rows into a real, versioned Apache
 * Iceberg table (see api.py's docstring) — every call appends a new
 * snapshot, so total_rows/snapshot_count both grow run over run.
 */
export async function ingestLakehouse(baseUrl: string, accessToken: string | null): Promise<LakehouseTableInfo> {
  const response = await fetch(`${baseUrl}/lakehouse/ingest`, { method: "POST", headers: headers(accessToken) });
  return asJson<LakehouseTableInfo>(response);
}

/** Every Iceberg table under the lakehouse namespace — [] before the first ingest. */
export async function getLakehouseTables(baseUrl: string, accessToken: string | null): Promise<string[]> {
  const response = await fetch(`${baseUrl}/lakehouse/tables`, { headers: headers(accessToken) });
  return asJson<string[]>(response);
}

/** Row/snapshot counts for one lakehouse table. */
export async function getLakehouseTableInfo(
  baseUrl: string,
  tableName: string,
  accessToken: string | null,
): Promise<LakehouseTableInfo> {
  const response = await fetch(`${baseUrl}/lakehouse/tables/${tableName}`, { headers: headers(accessToken) });
  return asJson<LakehouseTableInfo>(response);
}

export type SemanticView = { name: string; description: string; sql: string };
export type SemanticQueryResult = { view: string; columns: string[]; rows: Record<string, unknown>[] };

/** The semantic model: every named, federated query data-platform-manager can run. */
export async function getSemanticViews(baseUrl: string, accessToken: string | null): Promise<SemanticView[]> {
  const response = await fetch(`${baseUrl}/semantic/views`, { headers: headers(accessToken) });
  return asJson<SemanticView[]>(response);
}

/**
 * Run one semantic view — federates the lakehouse's Iceberg table with
 * platform-registry's real entitlements/scenarios tables through an embedded
 * DuckDB engine (see api.py's docstring); a genuine cross-source SQL join,
 * not a mock.
 */
export async function runSemanticQuery(
  baseUrl: string,
  viewName: string,
  accessToken: string | null,
): Promise<SemanticQueryResult> {
  const response = await fetch(`${baseUrl}/semantic/views/${viewName}/query`, {
    method: "POST",
    headers: headers(accessToken),
  });
  return asJson<SemanticQueryResult>(response);
}

// ── deep_learning (dl-inference + data-platform-manager's admin DL endpoints) ──

export type DlEpoch = {
  epoch: number;
  train_loss: number;
  val_loss: number;
  val_accuracy: number;
  val_macro_f1: number;
  seconds: number;
};
export type DlEvaluation = {
  n: number;
  metrics: Record<string, number>;
  per_class: { key: string; precision: number; recall: number; f1: number; support: number }[];
  confusion_matrix: number[][];
  reliability: { confidence: number; accuracy: number; count: number }[];
  coverage_curve: { threshold: number; coverage: number; accuracy: number }[];
  roc_curve?: { fpr: number; tpr: number; threshold: number }[];
};
/** The deployed model's manifest (dl-training's metadata.json, minus checksums). */
export type DlModelInfo = {
  scenario_slug: string;
  modality: "text" | "image";
  base_model: string;
  base_model_revision: string;
  base_model_params: string;
  labels: { key: string; label: string }[];
  device: { kind: "cuda" | "cpu"; name: string; torch_version: string; cuda_version: string | null; memory_gb: number | null };
  budget_kind: "gpu" | "cpu";
  budget: DlTrainBudget;
  trainable_params: number;
  total_params: number;
  train_size: number;
  train_size_available: number;
  val_size: number;
  test_size: number;
  history: DlEpoch[];
  evaluation: DlEvaluation;
  // task=anomaly_detection only (dl-training's core/anomaly.py summary).
  task?: "classification" | "anomaly_detection";
  anomaly?: DlAnomalySummary | null;
  quantized: boolean;
  // Post-hoc calibration (dl-training's core/calibration.py): logits are divided by this
  // before every softmax; absent on models trained before calibration existed.
  temperature?: number;
  label_smoothing?: number;
  latency_ms: number;
  model_size_mb: number;
  training_seconds: number;
  total_seconds: number;
  trained_at: string;
  served_from_org: string;
  runtime: string;
};
export type DlAnomalySummary = {
  method: string;
  patch_grid: number;
  patch_size_px: number;
  top_k: number;
  feature_dim: number;
  normal_images: number;
  patches_seen: number;
  memory_bank_size: number;
  map_floor: number;
  map_ceiling: number;
  fit_seconds: number;
  decision_score: number | null;
};
// has_mask: a ground-truth defect mask is published for it (dlMaskBlob).
// group / seq: frame-sequence scenarios only — the camera feed and the frame's offset in seconds
// from the recorded event (see ai_circus_shared.deep_learning, the camera_wall extra).
export type DlSample = { id: string; label: string; probs: number[]; text?: string; has_mask?: boolean; group?: string; seq?: number };
export type DlTokenWeight = { text: string; start: number; end: number; weight: number | null };
export type DlExplanation =
  | { type: "tokens"; method: string; tokens: DlTokenWeight[] }
  // vmax: a fixed scale (anomaly maps: 1 = a typical defect) instead of the grid's own max.
  | { type: "heatmap"; method: string; grid: number[][]; vmax?: number };
export type DlSimilarCase = { id: string; label: string; similarity: number; text?: string };
export type DlPrediction = {
  predicted: string;
  confidence: number;
  probabilities: { key: string; label: string; probability: number }[];
  explained_class: string | null;
  explanation: DlExplanation | null;
  similar: DlSimilarCase[];
  input_image_png: string | null;
  latency_ms: number;
};
export type DlPredictBody = {
  text?: string;
  image_base64?: string;
  sample_id?: string;
  explain?: boolean;
  target?: string;
  similar?: number;
};

export async function dlModelInfo(baseUrl: string, slug: string, accessToken: string | null): Promise<DlModelInfo> {
  return asJson(await fetch(`${baseUrl}/models/${slug}`, { headers: headers(accessToken) }));
}

export async function dlSamples(
  baseUrl: string,
  slug: string,
  accessToken: string | null,
): Promise<{ samples: DlSample[]; total: number }> {
  return asJson(await fetch(`${baseUrl}/dataset/${slug}/samples?limit=2000`, { headers: headers(accessToken) }));
}

/** A published sample's PNG as a Blob — fetched with the bearer token (an <img src>
 * can't send one), then shown through an object URL (see dlShared.tsx's useDlImage). */
export async function dlImageBlob(
  baseUrl: string,
  slug: string,
  sampleId: string,
  accessToken: string | null,
  kind: "images" | "masks" = "images",
): Promise<Blob> {
  const response = await fetch(`${baseUrl}/dataset/${slug}/${kind}/${sampleId}`, {
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
  });
  if (!response.ok) throw new Error(`Image ${sampleId} failed: ${response.status}`);
  return response.blob();
}

export async function dlPredict(
  baseUrl: string,
  slug: string,
  body: DlPredictBody,
  accessToken: string | null,
): Promise<DlPrediction> {
  return asJson(
    await fetch(`${baseUrl}/predict/${slug}`, { method: "POST", headers: headers(accessToken), body: JSON.stringify(body) }),
  );
}

export type DlRuntime = {
  onnxruntime_version: string;
  execution_providers: string[];
  available_providers: string[];
  cpu_count: number;
  threads_per_session: number;
  rss_mb: number;
  scenarios: string[];
  cached_models: { org_id: string; scenario_slug: string }[];
};

export async function dlRuntime(baseUrl: string, accessToken: string | null): Promise<DlRuntime> {
  return asJson(await fetch(`${baseUrl}/admin/runtime`, { headers: headers(accessToken) }));
}

export type DlTrainingJob = {
  scenario_slug: string;
  title: string;
  modality: string;
  job_name: string;
  state: "not_run" | "running" | "succeeded" | "failed";
  started_at: string | null;
  completed_at: string | null;
};
export type DlClusterStatus = {
  available: boolean;
  reason: string | null;
  cluster_gpus: number;
  gpu_nodes: { name: string; gpus: number }[];
  jobs: DlTrainingJob[];
};

export async function getDeepLearningStatus(baseUrl: string, accessToken: string | null): Promise<DlClusterStatus> {
  return asJson(await fetch(`${baseUrl}/deep-learning/status`, { headers: headers(accessToken) }));
}

export async function trainDeepLearningScenario(
  baseUrl: string,
  slug: string,
  accessToken: string | null,
): Promise<{ job: string; scenario_slug: string; gpu: boolean; triggered_at: string }> {
  return asJson(await fetch(`${baseUrl}/deep-learning/${slug}/train`, { method: "POST", headers: headers(accessToken) }));
}

/** Every model of a scenario as a scenario of its own: the main one first, then its extra models. */
export function modelViews(scenario: ScenarioSummary): ScenarioSummary[] {
  return [
    scenario,
    ...(scenario.extra_models ?? []).map((extra) => ({
      ...scenario,
      ...extra,
      extra_models: null,
      tutorial: null,
      rubric_check: null,
      document_tool: null,
    })),
  ];
}

// prediction's GET /recommend/{slug} — what goes with an item, per candidate (docs/adr/0018).
export type RecommendedItem = { item: string; label: string; score: number };
export type Recommendations = {
  item: string;
  label: string;
  selected: string;
  candidates: Record<string, RecommendedItem[]>;
};
export type RecommendableItem = { item: string; label: string; baskets: number };

export async function fetchRecommendableItems(
  baseUrl: string,
  scenarioSlug: string,
  accessToken: string | null,
): Promise<RecommendableItem[]> {
  return asJson(await fetch(`${baseUrl}/recommend/${scenarioSlug}/items`, { headers: headers(accessToken) }));
}

export async function fetchRecommendations(
  baseUrl: string,
  scenarioSlug: string,
  item: string,
  accessToken: string | null,
): Promise<Recommendations> {
  const query = encodeURIComponent(item);
  return asJson(await fetch(`${baseUrl}/recommend/${scenarioSlug}?item=${query}`, { headers: headers(accessToken) }));
}

// rag-agent's MCP door (docs/adr/0019): one JSON-RPC `tools/list` with the caller's token, the
// same check any MCP client's first request goes through. Stateless, so no session to open.
export type McpTool = { name: string; description?: string };
export async function listMcpTools(
  baseUrl: string,
  slug: string,
  accessToken: string | null,
  extraHeaders: Record<string, string> = {},
): Promise<McpTool[]> {
  const response = await fetch(`${baseUrl}/mcp/${slug}`, {
    method: "POST",
    headers: {
      ...headers(accessToken),
      Accept: "application/json, text/event-stream",
      "MCP-Protocol-Version": "2025-11-25",
      ...extraHeaders,
    },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list", params: {} }),
  });
  const body = await asJson<{ result?: { tools: McpTool[] }; error?: { message: string } }>(response);
  if (!body.result) throw new Error(body.error?.message ?? "Unexpected MCP response.");
  return body.result.tools;
}

// ── The drought control room (assistant's /drought/{slug}/… routes, analysis_toolset: drought_watch) ──────────────

export type DroughtStateSpec = {
  id: string;
  label: string;
  min_pct: number | null;
  savings_pct: number;
  measures: { agriculture_pct: number; industry_pct: number; urban_cap_lpd: number | null; actions: Record<string, string[]> };
};
export type DroughtCrossing = {
  state_below: string;
  threshold_pct: number;
  optimistic: number | null;
  median: number | null;
  pessimistic: number | null;
};
export type DroughtSystem = {
  id: string;
  name: string;
  members: string[];
  current_pct: number;
  state: string;
  days_in_state: number;
  change_7d_pp: number;
  change_30d_pp: number;
  forecast_states: Record<string, Record<"p10" | "p50" | "p90", string>>;
  crossings: DroughtCrossing[];
  recent_transitions: { day: string; from: string; to: string }[];
};
export type DroughtReservoir = { id: string; name: string; system: string; current_pct: number; state: string; flags_30d: number };
export type DroughtControlRoom = {
  as_of: string;
  plan_title: string;
  hysteresis_days: number;
  // The long drought the replay jumps to, when the scenario names one (config/data_sources.yaml).
  drought_years?: [number, number] | null;
  states: DroughtStateSpec[];
  systems: DroughtSystem[];
  reservoirs: DroughtReservoir[];
  drivers: Record<string, Record<string, Record<string, number>>>;
  attribution: string[];
  /** Which forecast the outlook, what-if and bulletin use: the caller's trained model, or the committed reference. */
  forecast_source?: { kind: "tenant" | "reference"; text: string };
  note: string;
};
export type DroughtHistory = {
  dates: string[];
  step_days: number;
  series: Record<string, (number | null)[]>;
  states: Record<string, (string | null)[]>;
  note: string;
};
export type DroughtQualityOverview = {
  as_of: string;
  reservoirs: { id: string; name: string; score_pct: number | null; flags_by_code: Record<string, number>; flags_by_year: Record<string, number> }[];
  cleaning_applied: Record<string, number>;
  meaning: Record<string, string>;
  note: string;
};
export type DroughtQualitySeries = {
  reservoir: string;
  name: string;
  period: [string, string];
  days_flagged: number;
  missing_days: number;
  score_pct: number;
  flags_by_code: Record<string, number>;
  flags: { day: string; code: string; detail: string }[];
  meaning: Record<string, string>;
  published: { day: string; pct: number | null }[];
  cleaned: { day: string; pct: number }[];
};
export type DroughtScenario = "dry" | "normal" | "wet";
export type DroughtWhatIf = {
  system: string;
  current_pct: number;
  current_state: string;
  scenario: DroughtScenario;
  savings_pct: number;
  horizon_days: number;
  end_of_horizon_pct: Record<"p10" | "p50" | "p90", number>;
  end_of_horizon_state: Record<"p10" | "p50" | "p90", string>;
  thresholds: {
    state_below: string;
    threshold_pct: number;
    days_pessimistic_p10: number | null;
    days_median_p50: number | null;
    days_optimistic_p90: number | null;
    probability_below_within_horizon: number;
  }[];
  method: string;
};
export type DroughtOptimise = {
  system: string;
  scenario: DroughtScenario;
  horizon_days: number;
  emergency_threshold_pct: number;
  target_probability_pct: number;
  meets_target: boolean;
  least_restrictive_package: string | null;
  packages: { package: string; label: string; savings_pct: number; probability_below_pct: number }[];
  note: string;
};

async function droughtGet<T>(baseUrl: string, slug: string, path: string, accessToken: string | null): Promise<T> {
  const response = await fetch(`${baseUrl}/drought/${slug}/${path}`, { headers: headers(accessToken) });
  return asJson<T>(response);
}

async function droughtPost<T>(baseUrl: string, slug: string, path: string, body: unknown, accessToken: string | null): Promise<T> {
  const response = await fetch(`${baseUrl}/drought/${slug}/${path}`, {
    method: "POST",
    headers: { ...headers(accessToken), "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return asJson<T>(response);
}

export const droughtControlRoom = (baseUrl: string, slug: string, token: string | null) =>
  droughtGet<DroughtControlRoom>(baseUrl, slug, "control-room", token);
export const droughtHistory = (baseUrl: string, slug: string, token: string | null) => droughtGet<DroughtHistory>(baseUrl, slug, "history", token);
export const droughtQuality = (baseUrl: string, slug: string, token: string | null) =>
  droughtGet<DroughtQualityOverview>(baseUrl, slug, "quality", token);
export const droughtQualitySeries = (baseUrl: string, slug: string, reservoir: string, code: string | null, token: string | null) =>
  droughtGet<DroughtQualitySeries>(baseUrl, slug, `quality/${encodeURIComponent(reservoir)}${code ? `?code=${encodeURIComponent(code)}` : ""}`, token);
export const droughtBulletin = (baseUrl: string, slug: string, lang: string, token: string | null) =>
  droughtGet<{ week_of: string; language: string; markdown: string }>(baseUrl, slug, `bulletin?lang=${encodeURIComponent(lang)}`, token);
export const droughtWhatIf = (
  baseUrl: string,
  slug: string,
  body: { system: string; scenario: DroughtScenario; savings_pct: number; horizon: number },
  token: string | null,
) => droughtPost<DroughtWhatIf>(baseUrl, slug, "what-if", body, token);
export const droughtOptimise = (
  baseUrl: string,
  slug: string,
  body: { system: string; target_probability_pct: number; horizon: number; scenario: DroughtScenario },
  token: string | null,
) => droughtPost<DroughtOptimise>(baseUrl, slug, "optimise", body, token);

// platform-registry's semantic ranking of the tenant's scenarios (core/scenario_search.py); `semantic` is false while
// its index is not ready, and the gallery then ranks by words alone.
export async function searchScenarios(
  baseUrl: string,
  orgId: string,
  query: string,
  accessToken: string | null,
): Promise<{ semantic: boolean; results: { slug: string; score: number }[] }> {
  const response = await fetch(`${baseUrl}/scenario-search/${encodeURIComponent(orgId)}?q=${encodeURIComponent(query)}`, {
    headers: headers(accessToken),
  });
  return asJson(response);
}
