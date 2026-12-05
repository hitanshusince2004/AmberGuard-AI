export interface HumanLabelInfo {
  label: string;
  code: string;
}

const WORKFLOW_STATUS_MAP: Record<string, string> = {
  COMPLETED: "Analysis complete — ready for award review",
  COMPLETED_WITH_BLOCKERS: "Analysis complete — review required",
  PARTIAL_FAILURE: "Partial completion — specialist error detected",
  FAILED: "Pipeline failed",
  RUNNING: "Analyzing procurement package",
};

const RECOMMENDATION_STATUS_MAP: Record<string, string> = {
  RECOMMENDED_VENDOR_IDENTIFIED: "Award Candidate Identified (Pending Buyer Approval)",
  NO_RECOMMENDATION_NO_ELIGIBLE_VENDOR: "No Eligible Award Candidate",
  NO_RECOMMENDATION_STALE_OR_PARTIAL: "Held — Stale Documents or Incomplete Inputs",
  NO_RECOMMENDATION_INSUFFICIENT_EVIDENCE: "Held — Insufficient Verified Evidence",
};

const VENDOR_DECISION_MAP: Record<string, string> = {
  RECOMMENDED: "Award Candidate",
  ELIGIBLE_ALTERNATIVE: "Eligible Alternative",
  DISQUALIFIED: "Disqualified",
  HOLD_MISSING_INFO: "Hold — Missing Information",
};

const EXPOSURE_COMPLETENESS_MAP: Record<string, string> = {
  CONFIRMED: "Verified Complete Exposure",
  ESTIMATED: "Includes Commercial / Delay Estimates",
  PARTIAL_UNKNOWN_COSTS: "Conditional / Incomplete (Unknown costs excluded)",
  MISSING: "Incomplete — Missing Pricing or Schedule Data",
};

const SCHEDULE_EXPOSURE_MAP: Record<string, string> = {
  CONFIRMED_ZERO_OVERRUN: "$0 (On schedule target)",
  ESTIMATED_FROM_USER_RATE: "Estimated from delay rate",
  UNKNOWN_DAILY_DELAY_COST: "Conditional — Daily delay rate missing",
  UNKNOWN_DELIVERY_COMMITMENT: "Incomplete — Lead time missing",
};

const TECH_ELIGIBILITY_MAP: Record<string, string> = {
  ELIGIBLE: "Technically Eligible",
  DISQUALIFIED_MANDATORY_FAILURE: "Disqualified — Mandatory Spec Failed",
  BLOCKED_UNVERIFIED_MANDATORY: "Held — Mandatory Spec Unverified",
};

const REVIEW_STATUS_MAP: Record<string, string> = {
  OPEN: "Needs Review",
  RESOLVED_VERIFIED: "Clarified & Verified",
  BLOCKED_MANDATORY: "Safety Policy Lock",
  REJECTED_BY_REVIEWER: "Formally Rejected",
  APPLIED: "Applied",
  REJECTED_POLICY_BLOCK: "Override Blocked",
};

export function formatWorkflowStatus(raw: string | null | undefined): HumanLabelInfo {
  const code = raw || "NOT_RUN";
  return {
    label: WORKFLOW_STATUS_MAP[code] || code.replace(/_/g, " "),
    code,
  };
}

export function formatRecommendationStatus(raw: string | null | undefined): HumanLabelInfo {
  const code = raw || "NOT_RUN";
  return {
    label: RECOMMENDATION_STATUS_MAP[code] || code.replace(/_/g, " "),
    code,
  };
}

export function formatVendorDecision(raw: string | null | undefined): HumanLabelInfo {
  const code = raw || "UNKNOWN";
  return {
    label: VENDOR_DECISION_MAP[code] || code.replace(/_/g, " "),
    code,
  };
}

export function formatExposureCompleteness(raw: string | null | undefined): HumanLabelInfo {
  const code = raw || "UNKNOWN";
  return {
    label: EXPOSURE_COMPLETENESS_MAP[code] || code.replace(/_/g, " "),
    code,
  };
}

export function formatScheduleExposure(raw: string | null | undefined): HumanLabelInfo {
  const code = raw || "UNKNOWN";
  return {
    label: SCHEDULE_EXPOSURE_MAP[code] || code.replace(/_/g, " "),
    code,
  };
}

export function formatTechEligibility(raw: string | null | undefined): HumanLabelInfo {
  const code = raw || "UNKNOWN";
  return {
    label: TECH_ELIGIBILITY_MAP[code] || code.replace(/_/g, " "),
    code,
  };
}

export function formatReviewStatus(raw: string | null | undefined): HumanLabelInfo {
  const code = raw || "OPEN";
  return {
    label: REVIEW_STATUS_MAP[code] || code.replace(/_/g, " "),
    code,
  };
}
