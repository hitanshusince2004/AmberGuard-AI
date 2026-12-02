import type {
  BidIntelligenceReport,
  DocumentListResponse,
  DocumentType,
  DocumentUploadResponse,
  EvidenceCitation,
  EvidenceVerificationResult,
  ExtractedDocument,
  HealthStatusResponse,
  HumanReviewDecisionRecord,
  HumanReviewSubmissionRequest,
  IntegratedEvaluationResponse,
  McpCatalogResponse,
  ProcurementDecisionReport,
  ScheduleRiskReport,
  TechnicalComplianceReport,
  WorkflowExecutionReport,
} from "../types/procurement";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "http://127.0.0.1:8000";

async function parseErrorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: string };
    return data.detail || fallback;
  } catch {
    return fallback;
  }
}

export async function fetchHealth(): Promise<HealthStatusResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/health`);
  if (!res.ok) {
    throw new Error(`Health check failed with status ${res.status}`);
  }
  return res.json() as Promise<HealthStatusResponse>;
}

export async function listDocuments(projectId?: string): Promise<DocumentListResponse> {
  const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
  const res = await fetch(`${API_BASE_URL}/api/v1/documents${query}`);
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, `Failed to load documents (${res.status})`));
  }
  return res.json() as Promise<DocumentListResponse>;
}

export async function uploadDocument(params: {
  file: File;
  projectId: string;
  documentType: DocumentType;
  vendorId?: string;
}): Promise<DocumentUploadResponse> {
  const form = new FormData();
  form.append("file", params.file);
  form.append("project_id", params.projectId);
  form.append("document_type", params.documentType);
  if (params.vendorId && params.vendorId.trim().length > 0) {
    form.append("vendor_id", params.vendorId.trim());
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/documents/upload`, {
    method: "POST",
    body: form,
  });

  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, `Upload failed with status ${res.status}`));
  }
  return res.json() as Promise<DocumentUploadResponse>;
}

export async function loadSampleSwitchgearPackage(
  projectId: string,
  includeTechnical = true,
  includeSchedule = true
): Promise<DocumentListResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(
      projectId
    )}/load-sample-switchgear?include_technical=${
      includeTechnical ? "true" : "false"
    }&include_schedule=${includeSchedule ? "true" : "false"}`,
    { method: "POST" }
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Failed to ingest sample package (${res.status})`)
    );
  }
  return res.json() as Promise<DocumentListResponse>;
}

export async function runBidIntelligenceAnalysis(
  projectId: string,
  options?: {
    rfqDocumentId?: string;
    quotationDocumentIds?: string[];
  }
): Promise<BidIntelligenceReport> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(projectId)}/bid-intelligence/analyze`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        rfq_document_id: options?.rfqDocumentId ?? null,
        quotation_document_ids: options?.quotationDocumentIds ?? null,
        use_llm_if_configured: true,
      }),
    }
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Bid Intelligence analysis failed (${res.status})`)
    );
  }
  return res.json() as Promise<BidIntelligenceReport>;
}

export async function fetchLatestBidAnalysis(
  projectId: string
): Promise<BidIntelligenceReport | null> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(projectId)}/bid-intelligence/latest`
  );
  if (res.status === 404) {
    return null;
  }
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Failed to fetch latest bid analysis (${res.status})`)
    );
  }
  return res.json() as Promise<BidIntelligenceReport>;
}

export async function fetchExtractedDocument(
  documentId: string
): Promise<ExtractedDocument> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/documents/${encodeURIComponent(documentId)}/extracted`
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Failed to fetch extracted document (${res.status})`)
    );
  }
  return res.json() as Promise<ExtractedDocument>;
}

export async function verifyEvidenceCitation(params: {
  documentId: string;
  citation: EvidenceCitation;
  expectedNumericOrKey?: string;
}): Promise<EvidenceVerificationResult> {
  const res = await fetch(`${API_BASE_URL}/api/v1/evidence/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      document_id: params.documentId,
      citation: params.citation,
      expected_numeric_or_key: params.expectedNumericOrKey ?? null,
    }),
  });
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Evidence verification failed (${res.status})`)
    );
  }
  return res.json() as Promise<EvidenceVerificationResult>;
}

export async function runTechnicalComplianceAnalysis(
  projectId: string,
  options?: {
    rfqDocumentId?: string;
    submittalDocumentIds?: string[];
  }
): Promise<TechnicalComplianceReport> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(
      projectId
    )}/technical-compliance/analyze`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        rfq_document_id: options?.rfqDocumentId ?? null,
        submittal_document_ids: options?.submittalDocumentIds ?? null,
        use_llm_if_configured: true,
      }),
    }
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Technical Compliance analysis failed (${res.status})`)
    );
  }
  return res.json() as Promise<TechnicalComplianceReport>;
}

export async function fetchLatestTechnicalCompliance(
  projectId: string
): Promise<TechnicalComplianceReport | null> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(
      projectId
    )}/technical-compliance/latest`
  );
  if (res.status === 404) {
    return null;
  }
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(
        res,
        `Failed to fetch latest technical compliance (${res.status})`
      )
    );
  }
  return res.json() as Promise<TechnicalComplianceReport>;
}

export async function fetchIntegratedEvaluation(
  projectId: string
): Promise<IntegratedEvaluationResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(
      projectId
    )}/integrated-evaluation`
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Failed to load integrated evaluation (${res.status})`)
    );
  }
  return res.json() as Promise<IntegratedEvaluationResponse>;
}

export async function loadSampleSchedule(
  projectId: string
): Promise<DocumentListResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(
      projectId
    )}/load-sample-schedule`,
    { method: "POST" }
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Failed to load sample schedule (${res.status})`)
    );
  }
  return res.json() as Promise<DocumentListResponse>;
}

export interface ScheduleRunParams {
  scheduleDocumentId?: string | null;
  dailyDelayCostUsd?: number | null;
  targetCompletionDayOverride?: number | null;
  whatIfDelayDays?: number;
  whatIfVendorId?: string | null;
}

export async function runScheduleRiskAnalysis(
  projectId: string,
  params?: ScheduleRunParams
): Promise<ScheduleRiskReport> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(
      projectId
    )}/schedule-risk/analyze`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        schedule_document_id: params?.scheduleDocumentId ?? null,
        daily_delay_cost_usd: params?.dailyDelayCostUsd ?? null,
        target_completion_day_override: params?.targetCompletionDayOverride ?? null,
        what_if_delay_days: params?.whatIfDelayDays ?? 0,
        what_if_vendor_id: params?.whatIfVendorId ?? null,
      }),
    }
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Schedule Risk analysis failed (${res.status})`)
    );
  }
  return res.json() as Promise<ScheduleRiskReport>;
}

export async function simulateScheduleWhatIf(
  projectId: string,
  params: ScheduleRunParams
): Promise<ScheduleRiskReport> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(
      projectId
    )}/schedule-risk/simulate`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        schedule_document_id: params.scheduleDocumentId ?? null,
        daily_delay_cost_usd: params.dailyDelayCostUsd ?? null,
        target_completion_day_override: params.targetCompletionDayOverride ?? null,
        what_if_delay_days: params.whatIfDelayDays ?? 0,
        what_if_vendor_id: params.whatIfVendorId ?? null,
      }),
    }
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `What-if simulation failed (${res.status})`)
    );
  }
  return res.json() as Promise<ScheduleRiskReport>;
}


export interface CompleteWorkflowParams {
  dailyDelayCostUsd?: number | null;
  targetCompletionDayOverride?: number | null;
  whatIfDelayDays?: number;
  whatIfVendorId?: string | null;
  rfqDocumentId?: string | null;
  scheduleDocumentId?: string | null;
}

export async function runCompleteProcurementWorkflow(
  projectId: string,
  params?: CompleteWorkflowParams
): Promise<WorkflowExecutionReport> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(projectId)}/workflow/run`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        daily_delay_cost_usd: params?.dailyDelayCostUsd ?? null,
        target_completion_day_override: params?.targetCompletionDayOverride ?? null,
        what_if_delay_days: params?.whatIfDelayDays ?? 0,
        what_if_vendor_id: params?.whatIfVendorId ?? null,
        rfq_document_id: params?.rfqDocumentId ?? null,
        schedule_document_id: params?.scheduleDocumentId ?? null,
        use_llm_if_configured: true,
      }),
    }
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Complete workflow execution failed (${res.status})`)
    );
  }
  return res.json() as Promise<WorkflowExecutionReport>;
}

export async function evaluateProcurementDecision(
  projectId: string,
  params?: { dailyDelayCostUsd?: number | null; clearDailyDelayCost?: boolean }
): Promise<ProcurementDecisionReport> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(projectId)}/decision/evaluate`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        daily_delay_cost_usd: params?.dailyDelayCostUsd ?? null,
        clear_daily_delay_cost: params?.clearDailyDelayCost ?? false,
      }),
    }
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Decision evaluation failed (${res.status})`)
    );
  }
  return res.json() as Promise<ProcurementDecisionReport>;
}

export async function submitHumanReviewDecision(
  projectId: string,
  submission: HumanReviewSubmissionRequest
): Promise<{
  review: HumanReviewDecisionRecord;
  workflow: WorkflowExecutionReport | null;
}> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/projects/${encodeURIComponent(projectId)}/reviews`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(submission),
    }
  );
  if (!res.ok) {
    throw new Error(
      await parseErrorDetail(res, `Review submission rejected (${res.status})`)
    );
  }
  return res.json() as Promise<{
    review: HumanReviewDecisionRecord;
    workflow: WorkflowExecutionReport | null;
  }>;
}

export async function fetchMcpTools(): Promise<McpCatalogResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/mcp/tools`);
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, `Failed to load MCP tools (${res.status})`));
  }
  return res.json() as Promise<McpCatalogResponse>;
}
