export type InformationStatus = "CONFIRMED" | "ESTIMATED" | "MISSING" | "CONFLICTING";

export type ComplianceState =
  | "COMPLIANT"
  | "NON_COMPLIANT"
  | "PARTIAL"
  | "DEVIATION_NOTED"
  | "UNKNOWN";

export type RiskSeverity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export type CostClassification = "CONFIRMED" | "ESTIMATED" | "UNKNOWN";

export type RequirementClassification =
  | "COMPLIANT"
  | "NON_COMPLIANT"
  | "MISSING"
  | "CONFLICTING"
  | "UNCERTAIN"
  | "UNKNOWN";

export type DocumentType =
  | "RFQ"
  | "VENDOR_QUOTATION"
  | "TECHNICAL_SUBMITTAL"
  | "PROJECT_SCHEDULE"
  | "ADDENDUM"
  | "GROUND_TRUTH"
  | "OTHER";

export interface BoundingBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  page_width?: number | null;
  page_height?: number | null;
  coordinate_space: "pdf_points_top_left";
}

export interface EvidenceCitation {
  citation_id: string;
  document_id: string;
  document_name: string;
  page_number: number;
  bbox?: BoundingBox | null;
  quoted_text: string;
  section_or_table?: string | null;
  extraction_source: "pymupdf" | "pdfplumber" | "openpyxl" | "manual_ground_truth";
  text_sha256?: string | null;
  verified: boolean;
  verification_score: number;
}

export interface ConfidenceScore {
  score: number;
  basis: string;
  citation_coverage: number;
  confirmed_fields: number;
  estimated_fields: number;
  missing_fields: number;
  conflicting_fields: number;
}

export interface DocumentRecord {
  document_id: string;
  project_id: string;
  vendor_id?: string | null;
  vendor_name?: string | null;
  document_type: DocumentType;
  original_filename: string;
  sanitized_filename: string;
  extension: string;
  mime_type?: string | null;
  file_size_bytes: number;
  sha256: string;
  document_version?: number;
  is_active_version?: boolean;
  supersedes_document_id?: string | null;
  page_count?: number | null;
  extraction_status: string;
  security_warnings: string[];
  uploaded_at: string;
}

export interface DocumentListResponse {
  project_id?: string | null;
  count: number;
  documents: DocumentRecord[];
}

export interface ExtractionPreview {
  page_count: number;
  searchable_pages: number;
  total_spans: number;
  total_tables: number;
  spreadsheet_sheets: string[];
  untrusted_data_notice: string;
}

export interface DocumentUploadResponse {
  document: DocumentRecord;
  extraction_preview: ExtractionPreview;
}

export interface HealthStatusResponse {
  status: "ok" | "degraded";
  service: string;
  phase: string;
  version: string;
  environment: string;
  timestamp: string;
  public_demo_mode?: boolean;
  write_access_restricted?: boolean;
  allowed_demo_project_id?: string | null;
  extraction_mode?: string;
  llm_enabled?: boolean;
  checks: {
    database: string;
    upload_storage: string;
  };
  limits: {
    max_upload_bytes: number;
    allowed_extensions: string[];
  };
}

export interface ExtractedSpan {
  span_id: string;
  page_number: number;
  text: string;
  bbox: BoundingBox;
  font_name?: string | null;
  font_size?: number | null;
  block_no: number;
  line_no: number;
}

export interface ExtractedTableCell {
  row_index: number;
  col_index: number;
  text: string;
  bbox?: BoundingBox | null;
}

export interface ExtractedTable {
  table_id: string;
  page_number: number;
  bbox: BoundingBox;
  headers: string[];
  rows: string[][];
  cells: ExtractedTableCell[];
}

export interface ExtractedPage {
  page_number: number;
  width: number;
  height: number;
  full_text: string;
  is_searchable: boolean;
  span_count: number;
  table_count: number;
  spans: ExtractedSpan[];
  tables: ExtractedTable[];
}

export interface SpreadsheetSheetPreview {
  sheet_name: string;
  row_count: number;
  col_count: number;
  headers: string[];
  rows: unknown[][];
}

export interface ExtractedDocument {
  document_id: string;
  filename: string;
  sha256: string;
  page_count: number;
  searchable_pages: number;
  untrusted_data: true;
  extraction_engine: string;
  security_warnings: string[];
  pages: ExtractedPage[];
  spreadsheet_sheets: SpreadsheetSheetPreview[];
}

export interface EvidenceVerificationResult {
  citation_id: string;
  document_id: string;
  outcome: string;
  verified: boolean;
  text_matched: boolean;
  exact_text_match: boolean;
  numeric_or_key_matched?: boolean | null;
  bbox_verified?: boolean | null;
  bbox_overlap_ratio?: number | null;
  matched_page_number?: number | null;
  matched_bbox?: BoundingBox | null;
  verification_score: number;
  reason: string;
}

export interface RFQLineRequirement {
  line_number: string;
  item_code?: string | null;
  description: string;
  quantity?: number | null;
  unit?: string | null;
  citations: EvidenceCitation[];
}

export interface RFQCommercialBaseline {
  rfq_document_id: string;
  rfq_filename: string;
  rfq_reference?: string | null;
  currency: string;
  required_incoterms?: string | null;
  max_advance_pct?: number | null;
  require_bank_guarantee: boolean;
  min_bid_validity_days?: number | null;
  min_warranty_months?: number | null;
  max_lead_time_weeks?: number | null;
  boq_items: RFQLineRequirement[];
  citations: EvidenceCitation[];
}

export interface QuotationLineItem {
  line_number: string;
  item_code?: string | null;
  description: string;
  quantity?: number | null;
  unit?: string | null;
  unit_price?: number | null;
  extended_price?: number | null;
  currency: string;
  status: InformationStatus;
  exclusion_or_note?: string | null;
  citations: EvidenceCitation[];
}

export interface CommercialTerm {
  term_name: string;
  value?: string | null;
  status: InformationStatus;
  notes?: string | null;
  citations: EvidenceCitation[];
}

export interface HiddenCostItem {
  item_id: string;
  category: string;
  title: string;
  description: string;
  cost_classification: CostClassification;
  estimated_amount?: number | null;
  currency: string;
  included_in_normalized_total: boolean;
  severity: RiskSeverity;
  flag_for_human_review: boolean;
  citations: EvidenceCitation[];
}

export interface BOQComparisonRow {
  rfq_line_number: string;
  rfq_item_code?: string | null;
  rfq_description: string;
  rfq_quantity?: number | null;
  rfq_unit?: string | null;
  vendor_line_number?: string | null;
  vendor_description?: string | null;
  vendor_quantity?: number | null;
  vendor_unit_price?: number | null;
  vendor_extended_price?: number | null;
  quantity_match?: boolean | null;
  status: InformationStatus;
  cost_classification: CostClassification;
  notes?: string | null;
  citations: EvidenceCitation[];
}

export interface PriceConflictAlert {
  conflict_id: string;
  topic: string;
  summary: string;
  severity: RiskSeverity;
  citations: EvidenceCitation[];
}

export interface HumanReviewAlert {
  alert_id: string;
  vendor_id: string;
  vendor_name: string;
  severity: RiskSeverity;
  reason: string;
  recommended_action: string;
  citations: EvidenceCitation[];
}

export interface BidVendorEvaluation {
  vendor_id: string;
  vendor_name: string;
  quotation_document_id: string;
  quotation_filename: string;
  extraction_method: string;
  currency: string;
  quoted_headline_total?: number | null;
  confirmed_base_cost?: number | null;
  arithmetic_line_sum?: number | null;
  arithmetic_consistent?: boolean | null;
  arithmetic_delta?: number | null;
  estimated_adjustments_total: number;
  optional_adders_total: number;
  normalized_total_known_and_estimated?: number | null;
  unknown_cost_item_count: number;
  has_unquantified_unknown_costs: boolean;
  cost_completeness_status: InformationStatus;
  incoterms?: string | null;
  incoterms_status: InformationStatus;
  payment_terms?: string | null;
  advance_payment_pct?: number | null;
  warranty_months?: number | null;
  warranty_status: InformationStatus;
  bid_validity_days?: number | null;
  delivery_lead_time_weeks?: number | null;
  delivery_status: InformationStatus;
  inclusions: string[];
  exclusions: string[];
  line_items: QuotationLineItem[];
  commercial_terms: CommercialTerm[];
  boq_comparison: BOQComparisonRow[];
  hidden_costs: HiddenCostItem[];
  conflicts: PriceConflictAlert[];
  missing_boq_items: string[];
  flag_for_human_review: boolean;
  human_review_reasons: string[];
  confidence: ConfidenceScore;
  citations: EvidenceCitation[];
}

export interface AgentResult {
  agent_name: "bid_intelligence" | "technical_compliance" | "schedule_risk" | "decision_engine";
  project_id: string;
  vendor_id?: string | null;
  status: "completed" | "insufficient_evidence" | "blocked";
  summary: string;
  confidence: ConfidenceScore;
  citations: EvidenceCitation[];
  generated_at: string;
}

export interface BidIntelligenceReport {
  run_id: string;
  project_id: string;
  rfq_baseline?: RFQCommercialBaseline | null;
  vendors: BidVendorEvaluation[];
  lowest_headline_vendor_id?: string | null;
  lowest_normalized_vendor_id?: string | null;
  human_review_alerts: HumanReviewAlert[];
  overall_confidence: ConfidenceScore;
  agent_result: AgentResult;
  generated_at: string;
}

export interface NormalizedSpecValue {
  raw_text: string;
  numeric_value?: number | null;
  canonical_unit?: string | null;
  normalized_label?: string | null;
  dimension?: string | null;
}

export interface ExtractedRFQTechnicalSpec {
  requirement_id: string;
  category: string;
  title: string;
  specification_text: string;
  parameter_name: string;
  expected_operator: ">=" | "<=" | "==" | "contains" | "certified";
  expected_value: string;
  unit?: string | null;
  is_mandatory: boolean;
  normalized_expected?: NormalizedSpecValue | null;
  source_citations: EvidenceCitation[];
}

export interface TechnicalRequirementCheck {
  check_id: string;
  requirement_id: string;
  category: string;
  title: string;
  parameter_name: string;
  is_mandatory: boolean;
  expected_operator: ">=" | "<=" | "==" | "contains" | "certified";
  expected_raw: string;
  normalized_expected?: NormalizedSpecValue | null;
  proposed_raw?: string | null;
  normalized_proposed?: NormalizedSpecValue | null;
  compliance_state: ComplianceState;
  classification: RequirementClassification;
  information_status: InformationStatus;
  comparison_rule_applied: string;
  explanation: string;
  rfq_citations: EvidenceCitation[];
  vendor_citations: EvidenceCitation[];
  flag_for_human_review: boolean;
  confidence: ConfidenceScore;
}

export interface TechnicalHumanReviewAlert {
  alert_id: string;
  vendor_id: string;
  vendor_name: string;
  requirement_id?: string | null;
  severity: RiskSeverity;
  reason: string;
  recommended_action: string;
  citations: EvidenceCitation[];
}

export interface TechnicalVendorEvaluation {
  vendor_id: string;
  vendor_name: string;
  submittal_document_id: string;
  submittal_filename: string;
  extraction_method: string;
  checks: TechnicalRequirementCheck[];
  mandatory_total: number;
  mandatory_passed: number;
  mandatory_failed: number;
  mandatory_missing: number;
  mandatory_conflicting: number;
  mandatory_uncertain: number;
  optional_total: number;
  optional_passed: number;
  optional_failed: number;
  optional_uncertain: number;
  auto_recommendation_blocked: boolean;
  eligibility_status:
    | "ELIGIBLE"
    | "BLOCKED_UNVERIFIED_MANDATORY"
    | "DISQUALIFIED_MANDATORY_FAILURE";
  blocking_reasons: string[];
  flag_for_human_review: boolean;
  human_review_reasons: string[];
  confidence: ConfidenceScore;
  rfq_citations: EvidenceCitation[];
  vendor_citations: EvidenceCitation[];
}

export interface IntegratedBidTechnicalVendorRow {
  vendor_id: string;
  vendor_name: string;
  currency: string;
  quoted_headline_total?: number | null;
  normalized_total_known_and_estimated?: number | null;
  unknown_cost_item_count: number;
  bid_flag_for_human_review?: boolean | null;
  bid_confidence_score?: number | null;
  mandatory_passed: number;
  mandatory_failed: number;
  mandatory_unverified: number;
  eligibility_status: string;
  auto_recommendation_blocked: boolean;
  price_override_blocked: boolean;
  integrated_status:
    | "ELIGIBLE_COMMERCIAL_AND_TECHNICAL"
    | "DISQUALIFIED_LOW_PRICE_CANNOT_OVERRIDE_MANDATORY_FAILURE"
    | "BLOCKED_MANDATORY_FAILURE"
    | "BLOCKED_UNVERIFIED_MANDATORY_SPECS";
  technical_confidence_score: number;
  summary_note: string;
}

export interface TechnicalComplianceReport {
  run_id: string;
  project_id: string;
  rfq_document_id?: string | null;
  rfq_filename?: string | null;
  requirements: ExtractedRFQTechnicalSpec[];
  vendors: TechnicalVendorEvaluation[];
  integrated_summary: IntegratedBidTechnicalVendorRow[];
  linked_bid_run_id?: string | null;
  eligible_vendor_ids: string[];
  blocked_vendor_ids: string[];
  human_review_alerts: TechnicalHumanReviewAlert[];
  overall_confidence: ConfidenceScore;
  agent_result: AgentResult;
  generated_at: string;
}

export interface ScheduleDependency {
  predecessor_id: string;
  successor_id: string;
  dependency_type: "FS" | "SS" | "FF" | "SF";
  lag_days: number;
}

export interface ScheduleValidationIssue {
  issue_id: string;
  issue_type:
    | "CYCLIC_DEPENDENCY"
    | "MISSING_PREDECESSOR"
    | "INVALID_DURATION"
    | "INCOMPLETE_SCHEDULE"
    | "DUPLICATE_TASK_ID"
    | "UNPARSEABLE_FILE";
  severity: RiskSeverity;
  message: string;
  affected_task_ids: string[];
}

export interface ScheduleActivityResult {
  task_id: string;
  wbs_code: string;
  name: string;
  equipment_ref?: string | null;
  is_delivery_milestone: boolean;
  duration_days: number;
  early_start_day: number;
  early_finish_day: number;
  late_start_day: number;
  late_finish_day: number;
  total_float_days: number;
  free_float_days: number;
  is_critical: boolean;
  predecessors: ScheduleDependency[];
}

export interface AffectedDownstreamActivity {
  task_id: string;
  name: string;
  baseline_early_start_day: number;
  baseline_early_finish_day: number;
  revised_early_start_day: number;
  revised_early_finish_day: number;
  start_slip_days: number;
  finish_slip_days: number;
  baseline_is_critical: boolean;
  revised_is_critical: boolean;
  became_critical: boolean;
}

export interface ScheduleMitigationOption {
  mitigation_id: string;
  title: string;
  description: string;
  target_task_ids: string[];
  potential_days_recoverable?: number | null;
  evidence_basis: string;
  citations: EvidenceCitation[];
}

export interface VendorDeliveryCommitment {
  vendor_id: string;
  vendor_name: string;
  quotation_document_id: string;
  quotation_filename: string;
  incoterms?: string | null;
  quoted_delivery_weeks?: number | null;
  quoted_delivery_days?: number | null;
  quoted_delivery_basis: string;
  predicted_site_arrival_days?: number | null;
  predicted_is_estimated: boolean;
  delivery_status: InformationStatus;
  citations: EvidenceCitation[];
}

export interface VendorScheduleSimulation {
  vendor_id: string;
  vendor_name: string;
  commitment: VendorDeliveryCommitment;
  simulation_status: "SIMULATED" | "MISSING_DELIVERY_COMMITMENT" | "BLOCKED_INVALID_SCHEDULE";
  risk_level: RiskSeverity;
  target_delivery_task_id?: string | null;
  baseline_delivery_finish_day?: number | null;
  revised_delivery_finish_day?: number | null;
  delivery_delta_vs_baseline_days?: number | null;
  available_branch_float_days?: number | null;
  delay_absorbed_by_float_days?: number | null;
  baseline_project_duration_days: number;
  revised_project_duration_days?: number | null;
  project_delay_vs_baseline_days?: number | null;
  project_delay_vs_target_days?: number | null;
  target_completion_day?: number | null;
  revised_schedule_margin_days?: number | null;
  has_negative_float: boolean;
  critical_path_shifted: boolean;
  baseline_critical_path_ids: string[];
  revised_critical_path_ids: string[];
  revised_tasks: ScheduleActivityResult[];
  affected_downstream_activities: AffectedDownstreamActivity[];
  daily_delay_cost_usd?: number | null;
  estimated_financial_exposure_vs_target_usd?: number | null;
  estimated_financial_exposure_vs_baseline_usd?: number | null;
  financial_exposure_is_estimate: boolean;
  financial_exposure_note: string;
  mitigation_options: ScheduleMitigationOption[];
  flag_for_human_review: boolean;
  human_review_reasons: string[];
  confidence: ConfidenceScore;
}

export interface ScheduleHumanReviewAlert {
  alert_id: string;
  vendor_id: string;
  vendor_name: string;
  severity: RiskSeverity;
  reason: string;
  recommended_action: string;
  citations: EvidenceCitation[];
}

export interface UnifiedProcurementVendorSummary {
  vendor_id: string;
  vendor_name: string;
  currency: string;
  quoted_headline_total?: number | null;
  normalized_total_known_and_estimated?: number | null;
  unknown_cost_item_count: number;
  mandatory_passed: number;
  mandatory_failed: number;
  mandatory_unverified: number;
  technical_eligibility_status: string;
  auto_recommendation_blocked: boolean;
  price_override_blocked: boolean;
  quoted_delivery_days?: number | null;
  predicted_site_arrival_days?: number | null;
  revised_project_duration_days?: number | null;
  project_delay_vs_target_days?: number | null;
  schedule_margin_days?: number | null;
  schedule_risk_level?: RiskSeverity | null;
  estimated_financial_exposure_vs_target_usd?: number | null;
  unified_status:
    | "ELIGIBLE_ON_SCHEDULE"
    | "ELIGIBLE_TECH_WITH_SCHEDULE_DELAY"
    | "DISQUALIFIED_MANDATORY_TECH_FAILURE"
    | "BLOCKED_UNVERIFIED_SPECS_OR_DELIVERY";
  summary_note: string;
}

export interface ScheduleRiskReport {
  run_id: string;
  project_id: string;
  schedule_document_id: string;
  schedule_filename: string;
  source_format: "xlsx" | "csv" | "json";
  calendar_unit: "calendar_days";
  assumptions: string[];
  graph_valid: boolean;
  validation_issues: ScheduleValidationIssue[];
  target_completion_day?: number | null;
  baseline_project_duration_days?: number | null;
  baseline_schedule_margin_days?: number | null;
  baseline_critical_path_ids: string[];
  baseline_tasks: ScheduleActivityResult[];
  dependencies: ScheduleDependency[];
  vendor_simulations: VendorScheduleSimulation[];
  unified_summary: UnifiedProcurementVendorSummary[];
  linked_bid_run_id?: string | null;
  linked_tech_run_id?: string | null;
  daily_delay_cost_usd?: number | null;
  what_if_delay_days_applied: number;
  human_review_alerts: ScheduleHumanReviewAlert[];
  overall_confidence: ConfidenceScore;
  agent_result: AgentResult;
  generated_at: string;
}

export interface AgentRunIntegrityRef {
  agent_name: "bid_intelligence" | "technical_compliance" | "schedule_risk" | "decision_engine";
  run_id?: string | null;
  status: "completed" | "insufficient_evidence" | "blocked" | "missing" | "failed";
  generated_at?: string | null;
  referenced_document_ids: string[];
  referenced_document_versions: Record<string, number>;
  is_stale: boolean;
  stale_reasons: string[];
  error_message?: string | null;
}

export interface DecisionVendorCostBreakdown {
  quoted_headline_total?: number | null;
  confirmed_base_cost?: number | null;
  estimated_commercial_adjustments: number;
  normalized_landed_cost?: number | null;
  optional_adders_excluded: number;
  unknown_commercial_cost_count: number;
  commercial_cost_status: InformationStatus;
  baseline_delay_days?: number | null;
  target_overrun_days?: number | null;
  daily_delay_cost_usd?: number | null;
  schedule_exposure_vs_baseline_usd?: number | null;
  schedule_exposure_vs_target_usd?: number | null;
  schedule_exposure_status:
    | "CONFIRMED_ZERO_OVERRUN"
    | "ESTIMATED_FROM_USER_RATE"
    | "UNKNOWN_DAILY_DELAY_COST"
    | "UNKNOWN_DELIVERY_COMMITMENT"
    | "NOT_EVALUATED";
  total_estimated_procurement_exposure_usd?: number | null;
  exposure_completeness_status:
    | "CONFIRMED"
    | "ESTIMATED"
    | "PARTIAL_UNKNOWN_COSTS"
    | "MISSING";
  has_unquantified_risks: boolean;
  double_counting_guards: string[];
}

export interface DecisionVendorEvaluation {
  vendor_id: string;
  vendor_name: string;
  currency: string;
  rank?: number | null;
  eligible: boolean;
  decision_status:
    | "RECOMMENDED"
    | "ELIGIBLE_ALTERNATIVE"
    | "CONDITIONAL_REVIEW"
    | "HOLD_MISSING_INFO"
    | "DISQUALIFIED";
  disqualified_for_mandatory_non_compliance: boolean;
  price_override_blocked: boolean;
  mandatory_passed: number;
  mandatory_failed: number;
  mandatory_unverified: number;
  technical_eligibility_status: string;
  schedule_simulation_status: string;
  quoted_delivery_days?: number | null;
  predicted_site_arrival_days?: number | null;
  revised_project_duration_days?: number | null;
  schedule_margin_days?: number | null;
  cost_breakdown: DecisionVendorCostBreakdown;
  applied_review_ids: string[];
  decision_reasons: string[];
  rejection_reasons: string[];
  calculation_breakdown: string[];
  human_review_flags: string[];
  confidence: ConfidenceScore;
  citations: EvidenceCitation[];
}

export type HumanReviewTargetType =
  | "BID_COST_ADJUSTMENT"
  | "DELIVERY_COMMITMENT"
  | "TECHNICAL_SPEC_VERIFICATION"
  | "GENERAL_RISK_REVIEW";

export type HumanReviewAction =
  | "VERIFY_CORRECTION"
  | "CONFIRM_HOLD"
  | "CONFIRM_REJECT"
  | "APPROVE_OVERRIDE";

export interface HumanReviewQueueItem {
  queue_item_id: string;
  source_agent: "bid_intelligence" | "technical_compliance" | "schedule_risk" | "decision_engine";
  target_type: HumanReviewTargetType;
  target_key: string;
  vendor_id: string;
  vendor_name: string;
  severity: RiskSeverity;
  title: string;
  reason: string;
  recommended_action: string;
  original_extracted_value?: string | null;
  mandatory_non_overridable: boolean;
  review_status: "OPEN" | "RESOLVED_VERIFIED" | "REJECTED_BY_REVIEWER" | "BLOCKED_MANDATORY";
  latest_review_id?: string | null;
  citations: EvidenceCitation[];
}

export interface HumanReviewSubmissionRequest {
  vendor_id: string;
  target_type: HumanReviewTargetType;
  target_key: string;
  decision_action: HumanReviewAction;
  reviewer_name: string;
  reviewer_role: string;
  corrected_value?: string | null;
  corrected_numeric_value?: number | null;
  currency?: string | null;
  reason: string;
  supporting_document_id?: string | null;
  supporting_page_number?: number | null;
  supporting_quote?: string | null;
  recalculate?: boolean;
}

export interface HumanReviewDecisionRecord {
  review_id: string;
  project_id: string;
  vendor_id: string;
  target_type: HumanReviewTargetType;
  target_key: string;
  decision_action: HumanReviewAction;
  reviewer_name: string;
  reviewer_role: string;
  original_value_json: Record<string, unknown>;
  corrected_value_json: Record<string, unknown>;
  reason: string;
  supporting_evidence: EvidenceCitation[];
  status: "APPLIED" | "REJECTED_POLICY_BLOCK" | "RECORDED_HOLD" | "RECORDED_REJECTION";
  policy_block_reason?: string | null;
  recalculated_workflow_id?: string | null;
  created_at: string;
}

export interface ProcurementDecisionReport {
  run_id: string;
  project_id: string;
  package_fingerprint: string;
  package_integrity_status:
    | "VALID"
    | "STALE_NEEDS_RERUN"
    | "PARTIAL_AGENT_FAILURE"
    | "INSUFFICIENT_EVIDENCE";
  any_agent_stale: boolean;
  stale_warnings: string[];
  partial_failure_warnings: string[];
  recommendation_status:
    | "RECOMMENDED_VENDOR_IDENTIFIED"
    | "NO_RECOMMENDATION_NO_ELIGIBLE_VENDOR"
    | "NO_RECOMMENDATION_INSUFFICIENT_EVIDENCE"
    | "NO_RECOMMENDATION_STALE_OR_PARTIAL";
  recommended_vendor_id?: string | null;
  recommended_vendor_name?: string | null;
  recommendation_summary: string;
  daily_delay_cost_usd?: number | null;
  mandatory_rule_enforced: true;
  confidence_epistemic_disclaimer: string;
  agent_runs: AgentRunIntegrityRef[];
  vendor_evaluations: DecisionVendorEvaluation[];
  human_review_queue: HumanReviewQueueItem[];
  assumptions: string[];
  overall_confidence: ConfidenceScore;
  agent_result: AgentResult;
  generated_at: string;
}

export interface WorkflowStepRecord {
  step_name:
    | "document_verification"
    | "bid_intelligence"
    | "technical_compliance"
    | "schedule_risk"
    | "decision_engine"
    | "human_review_queue";
  status: "completed" | "insufficient_evidence" | "blocked" | "failed" | "skipped";
  run_id?: string | null;
  duration_ms: number;
  summary: string;
  error_detail?: string | null;
  started_at: string;
  completed_at: string;
}

export interface AuditLogEntry {
  log_id: string;
  project_id: string;
  workflow_id?: string | null;
  actor: string;
  actor_type: "agent" | "orchestrator" | "human_reviewer" | "mcp_client";
  action: string;
  status: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface WorkflowExecutionReport {
  workflow_id: string;
  project_id: string;
  status: "COMPLETED" | "COMPLETED_WITH_BLOCKERS" | "PARTIAL_FAILURE" | "FAILED";
  package_fingerprint: string;
  daily_delay_cost_usd?: number | null;
  steps: WorkflowStepRecord[];
  bid_report?: BidIntelligenceReport | null;
  technical_report?: TechnicalComplianceReport | null;
  schedule_report?: ScheduleRiskReport | null;
  decision_report?: ProcurementDecisionReport | null;
  audit_logs: AuditLogEntry[];
  created_at: string;
  updated_at: string;
}

export interface McpToolInfo {
  name: string;
  canonical_phase5: boolean;
  description: string;
  parameters: Record<string, unknown>;
}

export interface McpCatalogResponse {
  server_name: string;
  transport_modes: string[];
  command: string;
  cwd: string;
  tools: McpToolInfo[];
}

export interface IntegratedEvaluationResponse {
  project_id: string;
  bid_report: BidIntelligenceReport | null;
  technical_report: TechnicalComplianceReport | null;
  schedule_report: ScheduleRiskReport | null;
  decision_report: ProcurementDecisionReport | null;
  workflow_report: WorkflowExecutionReport | null;
  reviews: HumanReviewDecisionRecord[];
  audit_logs: AuditLogEntry[];
  integrated_summary: IntegratedBidTechnicalVendorRow[];
  unified_summary: UnifiedProcurementVendorSummary[];
}
