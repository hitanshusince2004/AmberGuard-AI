import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");
const require = createRequire(import.meta.url);
const esbuild = require(path.join(frontendRoot, "node_modules", "esbuild"));
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");

globalThis.window = {
  location: { pathname: "/", hash: "" },
  history: { pushState() {} },
  addEventListener() {},
  removeEventListener() {},
};

const tempDir = mkdtempSync(path.join(__dirname, ".tmp-ui-"));
const entryPath = path.join(tempDir, "bundle_entry.ts");
const outPath = path.join(tempDir, "bundle.cjs");

writeFileSync(
  entryPath,
  `
export * from ${JSON.stringify(path.join(frontendRoot, "src/lib/router.ts"))};
export { AppShell } from ${JSON.stringify(path.join(frontendRoot, "src/components/layout/AppShell.tsx"))};
export { AgentExplorer } from ${JSON.stringify(path.join(frontendRoot, "src/components/AgentExplorer.tsx"))};
export { MascotIllustration } from ${JSON.stringify(path.join(frontendRoot, "src/components/mascots/AgentMascots.tsx"))};
export { EvidenceDrawer } from ${JSON.stringify(path.join(frontendRoot, "src/components/EvidenceDrawer.tsx"))};
export { OverviewPage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/OverviewPage.tsx"))};
export { LandingPage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/LandingPage.tsx"))};
export { DocumentsPage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/DocumentsPage.tsx"))};
export { BidIntelligencePage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/BidIntelligencePage.tsx"))};
export { TechnicalCompliancePage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/TechnicalCompliancePage.tsx"))};
export { ScheduleRiskPage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/ScheduleRiskPage.tsx"))};
export { DecisionIntelligencePage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/DecisionIntelligencePage.tsx"))};
export { HumanReviewPage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/HumanReviewPage.tsx"))};
export { AuditTrailPage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/AuditTrailPage.tsx"))};
export { McpIntegrationPage } from ${JSON.stringify(path.join(frontendRoot, "src/pages/McpIntegrationPage.tsx"))};
`,
  "utf8"
);

await esbuild.build({
  entryPoints: [entryPath],
  outfile: outPath,
  bundle: true,
  platform: "node",
  format: "cjs",
  jsx: "automatic",
  packages: "external",
  define: { "import.meta.env": "{}" },
});

const ui = require(outPath);

test.after(() => {
  rmSync(tempDir, { recursive: true, force: true });
});

const noop = async () => {};

const sampleCitation = {
  citation_id: "cit_eval_1",
  document_id: "doc_rfq_1",
  document_name: "rfq.pdf",
  page_number: 1,
  bbox: { x0: 40, y0: 100, x1: 280, y1: 120, page_width: 612, page_height: 792, coordinate_space: "pdf_points_top_left" },
  quoted_text: "Total Quoted Price: $1,420,000.00",
  section_or_table: "Commercial Summary",
  extraction_source: "pdfplumber",
  verified: true,
  verification_score: 1.0,
};

const sampleDocs = [
  {
    document_id: "doc_rfq_1",
    project_id: "eval-ev01",
    vendor_id: null,
    vendor_name: null,
    document_type: "RFQ",
    original_filename: "rfq.pdf",
    sanitized_filename: "rfq.pdf",
    extension: ".pdf",
    file_size_bytes: 20480,
    sha256: "a".repeat(64),
    document_version: 1,
    is_active_version: true,
    page_count: 2,
    extraction_status: "completed",
    security_warnings: [],
    uploaded_at: "2026-12-01T10:00:00Z",
  },
  {
    document_id: "doc_q_1",
    project_id: "eval-ev01",
    vendor_id: "VND-H01",
    vendor_name: "Northstar Switchboard Inc",
    document_type: "VENDOR_QUOTATION",
    original_filename: "q_northstar.pdf",
    sanitized_filename: "q_northstar.pdf",
    extension: ".pdf",
    file_size_bytes: 18432,
    sha256: "b".repeat(64),
    document_version: 2,
    is_active_version: true,
    supersedes_document_id: "doc_q_0",
    page_count: 2,
    extraction_status: "completed",
    security_warnings: ["Detected 1 prompt-injection directive(s); treated strictly as untrusted data and excluded from automated extraction."],
    uploaded_at: "2026-12-01T10:05:00Z",
  },
];

function makeDecisionReport({ partialUnknown = false, stale = false, noWinner = false } = {}) {
  const completeness = partialUnknown ? "PARTIAL_UNKNOWN_COSTS" : "ESTIMATED";
  const evalRow = {
    vendor_id: "VND-H01",
    vendor_name: "Northstar Switchboard Inc",
    currency: "USD",
    rank: 1,
    eligible: !noWinner,
    decision_status: noWinner ? "HOLD_MISSING_INFO" : "RECOMMENDED",
    disqualified_for_mandatory_non_compliance: false,
    price_override_blocked: false,
    mandatory_passed: 7,
    mandatory_failed: 0,
    mandatory_unverified: noWinner ? 1 : 0,
    technical_eligibility_status: noWinner ? "BLOCKED_UNVERIFIED_MANDATORY" : "ELIGIBLE",
    schedule_simulation_status: "SIMULATED",
    quoted_delivery_days: 90,
    predicted_site_arrival_days: 90,
    revised_project_duration_days: 130,
    schedule_margin_days: 5,
    cost_breakdown: {
      quoted_headline_total: 1420000,
      confirmed_base_cost: 1420000,
      estimated_commercial_adjustments: 0,
      normalized_landed_cost: 1420000,
      optional_adders_excluded: 0,
      unknown_commercial_cost_count: partialUnknown ? 2 : 0,
      commercial_cost_status: partialUnknown ? "ESTIMATED" : "CONFIRMED",
      baseline_delay_days: 0,
      target_overrun_days: 0,
      daily_delay_cost_usd: 20000,
      schedule_exposure_vs_baseline_usd: 0,
      schedule_exposure_vs_target_usd: 0,
      schedule_exposure_status: "CONFIRMED_ZERO_OVERRUN",
      total_estimated_procurement_exposure_usd: noWinner ? null : 1420000,
      exposure_completeness_status: noWinner ? "MISSING" : completeness,
      has_unquantified_risks: partialUnknown || noWinner,
      double_counting_guards: ["Target overrun exposure only."],
    },
    applied_review_ids: [],
    decision_reasons: ["Lowest total exposure among verified vendors."],
    rejection_reasons: noWinner ? ["Unverified mandatory rating."] : [],
    calculation_breakdown: ["Confirmed Base: USD 1,420,000.00"],
    human_review_flags: [],
    confidence: {
      score: 0.92,
      basis: "cross_agent_evidence_completeness_not_accuracy",
      citation_coverage: 1.0,
      confirmed_fields: 7,
      estimated_fields: 0,
      missing_fields: partialUnknown ? 2 : 0,
      conflicting_fields: 0,
    },
    citations: [sampleCitation],
  };
  return {
    run_id: "decrun_test01",
    project_id: "eval-ev01",
    package_fingerprint: "abc123456789",
    package_integrity_status: stale ? "STALE_NEEDS_RERUN" : "VALID",
    any_agent_stale: stale,
    stale_warnings: stale ? ["Quotation v2 uploaded after Bid run."] : [],
    partial_failure_warnings: [],
    recommendation_status: noWinner
      ? "NO_RECOMMENDATION_NO_ELIGIBLE_VENDOR"
      : stale
      ? "NO_RECOMMENDATION_STALE_OR_PARTIAL"
      : "RECOMMENDED_VENDOR_IDENTIFIED",
    recommended_vendor_id: noWinner || stale ? null : "VND-H01",
    recommended_vendor_name: noWinner || stale ? null : "Northstar Switchboard Inc",
    recommendation_summary: noWinner ? "No vendor eligible." : "Recommend Northstar Switchboard Inc.",
    daily_delay_cost_usd: 20000,
    mandatory_rule_enforced: true,
    confidence_epistemic_disclaimer: "Confidence reflects evidence completeness, not prediction accuracy.",
    agent_runs: [],
    vendor_evaluations: [evalRow],
    human_review_queue: [
      {
        queue_item_id: "q_1",
        source_agent: "bid_intelligence",
        target_type: "BID_COST_ADJUSTMENT",
        target_key: "hc_line_2",
        vendor_id: "VND-H01",
        vendor_name: "Northstar Switchboard Inc",
        severity: "HIGH",
        title: "TBD Switchboard Scope",
        reason: "Unpriced line item",
        recommended_action: "Clarify with quote",
        original_extracted_value: "UNKNOWN",
        mandatory_non_overridable: false,
        review_status: "OPEN",
        citations: [sampleCitation],
      },
      {
        queue_item_id: "q_2",
        source_agent: "technical_compliance",
        target_type: "TECHNICAL_SPEC_VERIFICATION",
        target_key: "REQ-H-03",
        vendor_id: "VND-H02",
        vendor_name: "Budget Vendor",
        severity: "CRITICAL",
        title: "REQ-H-03: Short-Circuit Rating (NON_COMPLIANT)",
        reason: "25 kA < 40 kA mandatory",
        recommended_action: "Require redesigned submittal v2",
        original_extracted_value: "25 kA",
        mandatory_non_overridable: true,
        review_status: "BLOCKED_MANDATORY",
        citations: [sampleCitation],
      },
    ],
    assumptions: ["Unknown items never defaulted to $0."],
    overall_confidence: evalRow.confidence,
    agent_result: {
      agent_name: "decision_engine",
      project_id: "eval-ev01",
      status: noWinner ? "blocked" : "completed",
      summary: "Synthesized 1 vendor.",
      findings: [],
      metrics: {},
      confidence: evalRow.confidence,
      citations: [sampleCitation],
      generated_at: "2026-12-01T10:10:00Z",
    },
    generated_at: "2026-12-01T10:10:00Z",
  };
}

test("router resolves all 9 application routes cleanly", () => {
  assert.equal(ui.APP_ROUTES.length, 9);
  for (const r of ui.APP_ROUTES) {
    globalThis.window.location = { pathname: r.path, hash: "" };
    assert.equal(ui.resolveRouteFromLocation(), r.key);
  }
  globalThis.window.location = { pathname: "/", hash: "" };
  assert.equal(ui.resolveRouteFromLocation(), "landing");
  globalThis.window.location = { pathname: "/nonexistent", hash: "" };
  assert.equal(ui.resolveRouteFromLocation(), "overview");
});

test("AppShell renders loading, error, stale, and human-friendly workflow statuses cleanly", () => {
  const html = renderToStaticMarkup(
    React.createElement(ui.AppShell, {
      activeRoute: "decision",
      onNavigate: () => {},
      projectId: "eval-ev01",
      onSelectProject: () => {},
      knownProjects: ["eval-ev01"],
      dailyDelayCostInput: "20000",
      onDailyDelayCostChange: () => {},
      health: { status: "ok", service: "amberguard", phase: "phase-7", allowed_extensions: [".pdf"], database_ok: true },
      healthError: null,
      openReviewCount: 3,
      runningWorkflow: true,
      workflowPhase: "Running Specialist Agents...",
      globalError: "Simulated upstream timeout",
      staleBannerWarnings: ["Document v2 uploaded"],
      workflowStatusBadge: "COMPLETED_WITH_BLOCKERS",
      onRunCompleteAnalysis: noop,
      onDismissError: () => {},
      children: React.createElement("div", null, "Workspace Child"),
    })
  );
  assert.match(html, /API Healthy/);
  assert.match(html, /Analysis complete — review required/);
  assert.match(html, /Multi-Agent Procurement Pipeline Executing/);
  assert.match(html, /Stale Agent Outputs Detected/);
  assert.match(html, /Simulated upstream timeout/);
});

test("OverviewPage renders skeleton loading, empty state, and partial exposure warnings", () => {
  const loadingHtml = renderToStaticMarkup(
    React.createElement(ui.OverviewPage, {
      projectId: "eval-ev01",
      loading: true,
      runningWorkflow: false,
      loadingSample: false,
      documents: [],
      bidReport: null,
      techReport: null,
      scheduleReport: null,
      decisionReport: null,
      workflowReport: null,
      onNavigate: () => {},
      onLoadSamplePackage: noop,
      onRunCompleteAnalysis: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(loadingHtml, /animate-pulse/);

  const emptyHtml = renderToStaticMarkup(
    React.createElement(ui.OverviewPage, {
      projectId: "eval-empty",
      loading: false,
      runningWorkflow: false,
      loadingSample: false,
      documents: [],
      bidReport: null,
      techReport: null,
      scheduleReport: null,
      decisionReport: null,
      workflowReport: null,
      onNavigate: () => {},
      onLoadSamplePackage: noop,
      onRunCompleteAnalysis: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(emptyHtml, /No procurement artifacts in package eval-empty/);

  const partialHtml = renderToStaticMarkup(
    React.createElement(ui.OverviewPage, {
      projectId: "eval-ev01",
      loading: false,
      runningWorkflow: false,
      loadingSample: false,
      documents: sampleDocs,
      bidReport: null,
      techReport: null,
      scheduleReport: null,
      decisionReport: makeDecisionReport({ partialUnknown: true }),
      workflowReport: {
        workflow_id: "wf_1",
        project_id: "eval-ev01",
        status: "COMPLETED_WITH_BLOCKERS",
        package_fingerprint: "abc",
        steps: [],
        audit_logs: [],
        created_at: "2026-12-01T10:10:00Z",
        updated_at: "2026-12-01T10:10:00Z",
      },
      onNavigate: () => {},
      onLoadSamplePackage: noop,
      onRunCompleteAnalysis: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(partialHtml, /Lowest Partial Exposure \(Incomplete\)/);
  assert.match(partialHtml, /Analysis complete — review required/);
  assert.match(partialHtml, /Workflow: COMPLETED_WITH_BLOCKERS/);
});

test("DecisionIntelligencePage distinguishes partial exposure, stale states, and zero eligible vendor", () => {
  const emptyHtml = renderToStaticMarkup(
    React.createElement(ui.DecisionIntelligencePage, {
      report: null,
      runningWorkflow: false,
      reEvaluating: false,
      dailyDelayCostInput: "",
      onDailyDelayCostChange: () => {},
      onRunCompleteAnalysis: noop,
      onReevaluateDecision: noop,
      onNavigate: () => {},
      onInspectEvidence: () => {},
    })
  );
  assert.match(emptyHtml, /Decision Intelligence has not been generated/);

  const partialDecHtml = renderToStaticMarkup(
    React.createElement(ui.DecisionIntelligencePage, {
      report: makeDecisionReport({ partialUnknown: true }),
      runningWorkflow: false,
      reEvaluating: false,
      dailyDelayCostInput: "20000",
      onDailyDelayCostChange: () => {},
      onRunCompleteAnalysis: noop,
      onReevaluateDecision: noop,
      onNavigate: () => {},
      onInspectEvidence: () => {},
    })
  );
  assert.match(partialDecHtml, /Partial Landed Cost/);
  assert.match(partialDecHtml, /Partial \/ Conditional Exposure/);
  assert.match(partialDecHtml, /Conditional Award Candidate/);
  assert.match(partialDecHtml, /INCOMPLETE \(Unknown costs omitted\)/);

  const staleHtml = renderToStaticMarkup(
    React.createElement(ui.DecisionIntelligencePage, {
      report: makeDecisionReport({ stale: true }),
      runningWorkflow: false,
      reEvaluating: false,
      dailyDelayCostInput: "20000",
      onDailyDelayCostChange: () => {},
      onRunCompleteAnalysis: noop,
      onReevaluateDecision: noop,
      onNavigate: () => {},
      onInspectEvidence: () => {},
    })
  );
  assert.match(staleHtml, /Stale Inputs — Automatic Award Suspended/);
  assert.match(staleHtml, /No Vendor Recommended for Award/);
});

test("Documents, Bid, Technical, Schedule, HumanReview, Audit, MCP & EvidenceDrawer render cleanly", () => {
  const docsHtml = renderToStaticMarkup(
    React.createElement(ui.DocumentsPage, {
      projectId: "eval-ev01",
      documents: sampleDocs,
      uploading: false,
      loadingSample: false,
      loadingSampleSchedule: false,
      uploadMessage: "Ingested q_northstar.pdf",
      uploadError: null,
      onUploadDocument: noop,
      onLoadSamplePackage: noop,
      onLoadSampleSchedule: noop,
    })
  );
  assert.match(docsHtml, /q_northstar\.pdf/);
  assert.match(docsHtml, /1 Security Notice/);

  const bidEmptyHtml = renderToStaticMarkup(
    React.createElement(ui.BidIntelligencePage, {
      report: null,
      quotationCount: 1,
      documents: sampleDocs,
      analyzing: false,
      onRunBidAnalysis: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(bidEmptyHtml, /Bid Intelligence has not been executed/);

  const techEmptyHtml = renderToStaticMarkup(
    React.createElement(ui.TechnicalCompliancePage, {
      report: null,
      rfqCount: 1,
      submittalCount: 1,
      analyzing: false,
      onRunTechnicalAnalysis: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(techEmptyHtml, /Technical Compliance has not been audited/);

  const schedInvalidHtml = renderToStaticMarkup(
    React.createElement(ui.ScheduleRiskPage, {
      projectId: "eval-ev19",
      scheduleDocs: sampleDocs,
      quotationCount: 1,
      report: {
        run_id: "schedrun_bad",
        project_id: "eval-ev19",
        schedule_document_id: "doc_s1",
        schedule_filename: "cyclic.csv",
        source_format: "csv",
        calendar_unit: "calendar_days",
        assumptions: [],
        graph_valid: false,
        validation_issues: [
          {
            issue_id: "i1",
            issue_type: "CYCLIC_DEPENDENCY",
            severity: "CRITICAL",
            message: "Cycle detected C1 -> C2 -> C3 -> C1",
            affected_task_ids: ["C1", "C2", "C3"],
          },
        ],
        baseline_critical_path_ids: [],
        baseline_tasks: [],
        dependencies: [],
        vendor_simulations: [],
        unified_summary: [],
        what_if_delay_days_applied: 0,
        human_review_alerts: [],
        overall_confidence: { score: 0.1, basis: "invalid", citation_coverage: 0, confirmed_fields: 0, estimated_fields: 0, missing_fields: 0, conflicting_fields: 1 },
        agent_result: { agent_name: "schedule_risk", project_id: "eval-ev19", status: "blocked", summary: "Cycle detected", findings: [], metrics: {}, confidence: { score: 0.1, basis: "invalid", citation_coverage: 0, confirmed_fields: 0, estimated_fields: 0, missing_fields: 0, conflicting_fields: 1 }, citations: [], generated_at: "2026-12-01T10:10:00Z" },
        generated_at: "2026-12-01T10:10:00Z",
      },
      analyzing: false,
      loadingSampleSchedule: false,
      uploadingSchedule: false,
      dailyDelayCostInput: "",
      onDailyDelayCostChange: () => {},
      onUploadScheduleFile: noop,
      onLoadSampleSchedule: noop,
      onRunAnalysis: noop,
      onSimulateWhatIf: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(schedInvalidHtml, /Schedule Graph Validation Failed/);
  assert.match(schedInvalidHtml, /Cycle detected C1/);

  const dec = makeDecisionReport();
  const hrHtml = renderToStaticMarkup(
    React.createElement(ui.HumanReviewPage, {
      queue: dec.human_review_queue,
      reviews: [],
      documents: sampleDocs,
      submitting: false,
      reviewError: "Policy block enforced",
      reviewNotice: null,
      onSubmitReview: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(hrHtml, /TBD Switchboard Scope/);
  assert.match(hrHtml, /Policy block enforced/);
  assert.match(hrHtml, /Total Quoted Price: \$1,420,000\.00/);

  const auditHtml = renderToStaticMarkup(
    React.createElement(ui.AuditTrailPage, {
      workflowReport: null,
      auditLogs: [
        {
          log_id: "aud_1",
          project_id: "eval-ev01",
          actor: "fastmcp:analyze_vendor_bids",
          actor_type: "mcp_client",
          action: "MCP_BID_ANALYSIS",
          status: "completed",
          details: {},
          created_at: "2026-12-01T10:00:00Z",
        },
      ],
      documents: sampleDocs,
    })
  );
  assert.match(auditHtml, /fastmcp:analyze_vendor_bids/);

  const mcpHtml = renderToStaticMarkup(
    React.createElement(ui.McpIntegrationPage, {
      mcpCatalog: {
        server_name: "amberguard-ai",
        transport_modes: ["stdio", "streamable-http"],
        command: "python -m app.mcp.server",
        cwd: "/backend",
        tools: [
          { name: "analyze_vendor_bids", canonical_phase5: true, description: "Normalize bids", parameters: {} },
        ],
      },
      auditLogs: [],
      onRefreshCatalog: noop,
    })
  );
  assert.match(mcpHtml, /amberguard-ai/);
  assert.match(mcpHtml, /analyze_vendor_bids/);

  const drawerHtml = renderToStaticMarkup(
    React.createElement(ui.EvidenceDrawer, {
      target: { citation: sampleCitation, extractedValue: "$1,420,000.00", requirementContext: "Commercial Total", confidenceScore: 0.95 },
      documents: sampleDocs,
      onClose: () => {},
    })
  );
  assert.match(drawerHtml, /Total Quoted Price: \$1,420,000\.00/);
  assert.match(drawerHtml, /rfq\.pdf/);
});

test("AgentExplorer, industrial robot mascots, and theme switcher reflect real backend states cleanly", () => {
  const explorerHtml = renderToStaticMarkup(
    React.createElement(ui.AgentExplorer, {
      bidReport: null,
      techReport: null,
      scheduleReport: null,
      runningWorkflow: false,
      hasDocs: true,
      hasQuotations: true,
      onNavigate: () => {},
      onRunBidAnalysis: noop,
    })
  );
  assert.match(explorerHtml, /Bolt/);
  assert.match(explorerHtml, /Atlas/);
  assert.match(explorerHtml, /Chrono/);
  assert.match(explorerHtml, /Standby/);
  assert.doesNotMatch(explorerHtml, /ag-scan-beam/);

  const runningBoltHtml = renderToStaticMarkup(
    React.createElement(ui.MascotIllustration, { agent: "bolt", state: "running", size: "xl" })
  );
  assert.match(runningBoltHtml, /ag-mascot-running/);
  assert.match(runningBoltHtml, /ag-mascot-interactive/);
  assert.match(runningBoltHtml, /ag-eye-blink/);
  assert.match(runningBoltHtml, /ag-scan-beam/);
  assert.match(runningBoltHtml, /ag-doc-scan-line/);

  const landingHtml = renderToStaticMarkup(
    React.createElement(ui.LandingPage, {
      projectId: "dc-ph2-swg-2026",
      health: { status: "ok", service: "amberguard", phase: "phase-7", allowed_extensions: [".pdf"], database_ok: true },
      documentCount: 8,
      bidReport: null,
      techReport: null,
      scheduleReport: null,
      decisionReport: null,
      theme: "light",
      onToggleTheme: () => {},
      onLaunchWorkspace: () => {},
    })
  );
  assert.match(landingHtml, /Meet your smartest construction crew\./);
  assert.match(landingHtml, /Three intelligent specialists\. One evidence-backed procurement decision\./);
  assert.match(landingHtml, /Launch Workspace/);
  assert.match(landingHtml, /Meet the Agents/);
  assert.match(landingHtml, /How AmberGuard Works/);
  assert.match(landingHtml, /Explore the 4-Stage Evidence Pipeline/);
  assert.match(landingHtml, /Kaya AI Grand Challenge 2026/);

  const completedAtlasHtml = renderToStaticMarkup(
    React.createElement(ui.MascotIllustration, { agent: "atlas", state: "completed", size: "md" })
  );
  assert.match(completedAtlasHtml, /Atlas mascot \(Verified\)/);

  const failedChronoHtml = renderToStaticMarkup(
    React.createElement(ui.MascotIllustration, { agent: "chrono", state: "failed", size: "md" })
  );
  assert.match(failedChronoHtml, /Chrono mascot \(Blocked \/ Alert\)/);

  const themedShellHtml = renderToStaticMarkup(
    React.createElement(ui.AppShell, {
      activeRoute: "overview",
      onNavigate: () => {},
      projectId: "dc-ph2-swg-2026",
      onSelectProject: () => {},
      knownProjects: ["dc-ph2-swg-2026"],
      dailyDelayCostInput: "",
      onDailyDelayCostChange: () => {},
      health: null,
      healthError: null,
      openReviewCount: 0,
      runningWorkflow: false,
      workflowPhase: null,
      globalError: null,
      staleBannerWarnings: [],
      onRunCompleteAnalysis: noop,
      onDismissError: () => {},
      theme: "light",
      onToggleTheme: () => {},
      children: React.createElement("div", null, "Body"),
    })
  );
  assert.match(themedShellHtml, /Switch to dark theme/);
});

test("Populated specialist workspaces, DAG graph, and executive pipeline render cleanly", () => {
  const conf = {
    score: 0.9,
    basis: "evidence_completeness",
    citation_coverage: 1,
    confirmed_fields: 5,
    estimated_fields: 1,
    missing_fields: 0,
    conflicting_fields: 0,
  };

  const bidRep = {
    run_id: "bidrun_ui_1",
    project_id: "eval-ev01",
    rfq_baseline: {
      rfq_document_id: "doc_rfq_1",
      rfq_filename: "rfq.pdf",
      currency: "USD",
      boq_items: [{ line_number: "10", description: "13.8kV Switchgear", quantity: 2, unit: "Lot", citations: [sampleCitation] }],
    },
    vendors: [
      {
        vendor_id: "VND-H01",
        vendor_name: "Northstar Switchboard Inc",
        quotation_document_id: "doc_q_1",
        quotation_filename: "q_northstar.pdf",
        currency: "USD",
        quoted_headline_total: 1420000,
        arithmetic_line_sum: 1420000,
        arithmetic_consistent: true,
        confirmed_base_cost: 1420000,
        estimated_adjustments_total: 35000,
        optional_adders_total: 10000,
        normalized_total_known_and_estimated: 1455000,
        unknown_cost_item_count: 0,
        has_unquantified_unknown_costs: false,
        cost_completeness_status: "ESTIMATED",
        incoterms: "DDP",
        incoterms_status: "CONFIRMED",
        payment_terms: "Net 30",
        warranty_months: 24,
        warranty_status: "CONFIRMED",
        inclusions: ["Line 10 Switchgear"],
        exclusions: ["FAT travel est. $35,000"],
        line_items: [{ line_number: "10", description: "Switchgear", extended_price: 1420000, currency: "USD", status: "CONFIRMED", citations: [sampleCitation] }],
        commercial_terms: [],
        boq_comparison: [
          {
            rfq_line_number: "10",
            rfq_description: "13.8kV Switchgear",
            vendor_description: "Switchgear",
            rfq_quantity: 2,
            vendor_quantity: 2,
            vendor_extended_price: 1420000,
            status: "CONFIRMED",
            citations: [sampleCitation],
          },
        ],
        hidden_costs: [
          {
            item_id: "hc_1",
            category: "excluded_scope",
            title: "FAT Travel Excluded",
            description: "Witness travel estimated at $35,000",
            cost_classification: "ESTIMATED",
            estimated_amount: 35000,
            currency: "USD",
            included_in_normalized_total: true,
            severity: "MEDIUM",
            flag_for_human_review: true,
            citations: [sampleCitation],
          },
        ],
        conflicts: [],
        missing_boq_items: [],
        flag_for_human_review: true,
        human_review_reasons: ["Excluded FAT allowance"],
        confidence: conf,
        citations: [sampleCitation],
      },
    ],
    lowest_headline_vendor_id: "VND-H01",
    lowest_normalized_vendor_id: "VND-H01",
    human_review_alerts: [],
    overall_confidence: conf,
    agent_result: { agent_name: "bid_intelligence", project_id: "eval-ev01", status: "completed", summary: "Analyzed 1 bid.", confidence: conf, citations: [sampleCitation], generated_at: "2026-12-01T10:10:00Z" },
    generated_at: "2026-12-01T10:10:00Z",
  };

  const bidPopHtml = renderToStaticMarkup(
    React.createElement(ui.BidIntelligencePage, {
      report: bidRep,
      quotationCount: 1,
      documents: sampleDocs,
      analyzing: false,
      onRunBidAnalysis: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(bidPopHtml, /BID-01 • Bolt/);
  assert.match(bidPopHtml, /FAT Travel Excluded/);
  assert.match(bidPopHtml, /BOQ Matching/);

  const techRep = {
    run_id: "techrun_ui_1",
    project_id: "eval-ev01",
    rfq_document_id: "doc_rfq_1",
    rfq_filename: "rfq.pdf",
    requirements: [
      {
        requirement_id: "REQ-01",
        category: "electrical",
        title: "Rated Short-Circuit Current",
        specification_text: "40 kA minimum",
        parameter_name: "short_circuit_ka",
        expected_operator: ">=",
        expected_value: "40 kA",
        is_mandatory: true,
        source_citations: [sampleCitation],
      },
    ],
    vendors: [
      {
        vendor_id: "VND-H01",
        vendor_name: "Northstar Switchboard Inc",
        submittal_document_id: "doc_t_1",
        submittal_filename: "t_northstar.pdf",
        eligible: true,
        eligibility_status: "ELIGIBLE",
        auto_recommendation_blocked: false,
        mandatory_passed: 1,
        mandatory_failed: 0,
        mandatory_missing: 0,
        mandatory_conflicting: 0,
        mandatory_uncertain: 0,
        optional_passed: 0,
        optional_failed: 0,
        checks: [
          {
            check_id: "chk_1",
            requirement_id: "REQ-01",
            category: "electrical",
            title: "Rated Short-Circuit Current",
            parameter_name: "short_circuit_ka",
            is_mandatory: true,
            expected_operator: ">=",
            expected_raw: "40 kA",
            proposed_raw: "50 kA",
            classification: "COMPLIANT",
            compliance_state: "COMPLIANT",
            explanation: "50 kA >= 40 kA verified.",
            rfq_citations: [sampleCitation],
            vendor_citations: [sampleCitation],
            confidence: conf,
          },
        ],
        confidence: conf,
      },
    ],
    eligible_vendor_ids: ["VND-H01"],
    blocked_vendor_ids: [],
    human_review_alerts: [],
    overall_confidence: conf,
    agent_result: { agent_name: "technical_compliance", project_id: "eval-ev01", status: "completed", summary: "1/1 vendor eligible.", confidence: conf, citations: [sampleCitation], generated_at: "2026-12-01T10:10:00Z" },
    generated_at: "2026-12-01T10:10:00Z",
  };

  const techPopHtml = renderToStaticMarkup(
    React.createElement(ui.TechnicalCompliancePage, {
      report: techRep,
      rfqCount: 1,
      submittalCount: 1,
      analyzing: false,
      onRunTechnicalAnalysis: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(techPopHtml, /TEC-02 • Atlas/);
  assert.match(techPopHtml, /Gate Open/);
  assert.match(techPopHtml, /Rated Short-Circuit Current/);

  const schedRep = {
    run_id: "schedrun_ui_1",
    project_id: "eval-ev01",
    schedule_document_id: "doc_s_1",
    schedule_filename: "schedule.csv",
    source_format: "csv",
    calendar_unit: "calendar_days",
    target_completion_day: 135,
    baseline_project_duration_days: 130,
    baseline_schedule_margin_days: 5,
    baseline_critical_path_ids: ["T1", "T2"],
    graph_valid: true,
    validation_issues: [],
    baseline_tasks: [
      { task_id: "T1", wbs_code: "1.1", name: "Switchgear Fab", duration_days: 90, early_start_day: 0, early_finish_day: 90, late_start_day: 0, late_finish_day: 90, total_float_days: 0, free_float_days: 0, is_critical: true, is_delivery_milestone: true, equipment_ref: "SWG-15KV", predecessors: [] },
      { task_id: "T2", wbs_code: "1.2", name: "Site Commissioning", duration_days: 40, early_start_day: 90, early_finish_day: 130, late_start_day: 90, late_finish_day: 130, total_float_days: 0, free_float_days: 0, is_critical: true, is_delivery_milestone: false, predecessors: ["T1"] },
    ],
    dependencies: [{ predecessor_id: "T1", successor_id: "T2", dependency_type: "FS", lag_days: 0 }],
    vendor_simulations: [
      {
        vendor_id: "VND-H01",
        vendor_name: "Northstar Switchboard Inc",
        commitment: { quoted_delivery_days: 90, predicted_site_arrival_days: 90, incoterms: "DDP", delivery_status: "CONFIRMED", citations: [sampleCitation] },
        target_delivery_task_id: "T1",
        available_branch_float_days: 0,
        delay_absorbed_by_float_days: 0,
        baseline_project_duration_days: 130,
        revised_project_duration_days: 130,
        project_delay_vs_baseline_days: 0,
        project_delay_vs_target_days: 0,
        revised_schedule_margin_days: 5,
        critical_path_shifted: false,
        revised_critical_path_ids: ["T1", "T2"],
        revised_tasks: [],
        affected_downstream_activities: [],
        mitigation_options: [],
        risk_level: "LOW",
        financial_exposure_note: "On target",
        simulation_status: "SIMULATED",
      },
    ],
    unified_summary: [],
    what_if_delay_days_applied: 0,
    human_review_alerts: [],
    overall_confidence: conf,
    agent_result: { agent_name: "schedule_risk", project_id: "eval-ev01", status: "completed", summary: "CPM valid (130d).", confidence: conf, citations: [sampleCitation], generated_at: "2026-12-01T10:10:00Z" },
    generated_at: "2026-12-01T10:10:00Z",
  };

  const schedPopHtml = renderToStaticMarkup(
    React.createElement(ui.ScheduleRiskPage, {
      projectId: "eval-ev01",
      scheduleDocs: sampleDocs,
      quotationCount: 1,
      report: schedRep,
      analyzing: false,
      loadingSampleSchedule: false,
      uploadingSchedule: false,
      dailyDelayCostInput: "20000",
      onDailyDelayCostChange: () => {},
      onUploadScheduleFile: noop,
      onLoadSampleSchedule: noop,
      onRunAnalysis: noop,
      onSimulateWhatIf: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(schedPopHtml, /SCH-03 • Chrono/);
  assert.match(schedPopHtml, /Switchgear Fab/);
  assert.match(schedPopHtml, /DAG Network/);

  const overviewFullHtml = renderToStaticMarkup(
    React.createElement(ui.OverviewPage, {
      projectId: "eval-ev01",
      loading: false,
      runningWorkflow: false,
      loadingSample: false,
      documents: sampleDocs,
      bidReport: bidRep,
      techReport: techRep,
      scheduleReport: schedRep,
      decisionReport: makeDecisionReport(),
      workflowReport: null,
      onNavigate: () => {},
      onLoadSamplePackage: noop,
      onRunCompleteAnalysis: noop,
      onInspectEvidence: () => {},
    })
  );
  assert.match(overviewFullHtml, /Multi-Agent Verification Pipeline/);
  assert.match(overviewFullHtml, /Interactive Agent Explorer/);
  assert.match(overviewFullHtml, /Vendor Completion vs\. Contractual Target/);
  assert.match(overviewFullHtml, /Conditional award candidate/);
});

test("Public demo mode renders synthetic-only warnings and restricts uploads/review mutations", () => {
  const shellHtml = renderToStaticMarkup(
    React.createElement(
      ui.AppShell,
      {
        activeRoute: "documents",
        onNavigate: () => {},
        projectId: "dc-ph2-swg-2026",
        onSelectProject: () => {},
        knownProjects: ["dc-ph2-swg-2026"],
        dailyDelayCostInput: "",
        onDailyDelayCostChange: () => {},
        health: {
          status: "ok",
          service: "amberguard-ai",
          phase: "phase-1-foundation",
          version: "0.1.0",
          environment: "production",
          timestamp: "2026-12-05T00:00:00Z",
          public_demo_mode: true,
          write_access_restricted: true,
          allowed_demo_project_id: "dc-ph2-swg-2026",
          extraction_mode: "deterministic_structural",
          llm_enabled: false,
          checks: { database: "ok", upload_storage: "ok" },
          limits: { max_upload_bytes: 26214400, allowed_extensions: [".pdf"] },
        },
        healthError: null,
        openReviewCount: 0,
        runningWorkflow: false,
        workflowPhase: null,
        globalError: null,
        staleBannerWarnings: [],
        onRunCompleteAnalysis: noop,
        onDismissError: () => {},
      },
      React.createElement("div", null, "Child")
    )
  );
  assert.match(shellHtml, /Public Demo Mode — Synthetic Procurement Documents Only/);
  assert.match(shellHtml, /Do not upload confidential/);

  const docsHtml = renderToStaticMarkup(
    React.createElement(ui.DocumentsPage, {
      projectId: "dc-ph2-swg-2026",
      documents: sampleDocs,
      uploading: false,
      loadingSample: false,
      loadingSampleSchedule: false,
      uploadMessage: null,
      uploadError: null,
      onUploadDocument: noop,
      onLoadSamplePackage: noop,
      onLoadSampleSchedule: noop,
      publicDemoRestricted: true,
    })
  );
  assert.match(docsHtml, /Custom Uploads Disabled in Public Demo/);
  assert.match(docsHtml, /Load Sample Switchgear Data/);
});
