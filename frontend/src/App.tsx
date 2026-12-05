import { useCallback, useEffect, useMemo, useState } from "react";
import {
  EvidenceDrawer,
  type EvidenceInspectionTarget,
} from "./components/EvidenceDrawer";
import { AppShell } from "./components/layout/AppShell";
import { ToastBanner } from "./components/ui/FeedbackStates";
import {
  evaluateProcurementDecision,
  fetchHealth,
  fetchIntegratedEvaluation,
  fetchMcpTools,
  listDocuments,
  loadSampleSchedule,
  loadSampleSwitchgearPackage,
  runBidIntelligenceAnalysis,
  runCompleteProcurementWorkflow,
  runScheduleRiskAnalysis,
  runTechnicalComplianceAnalysis,
  simulateScheduleWhatIf,
  submitHumanReviewDecision,
  uploadDocument,
} from "./lib/api";
import {
  type AppRouteKey,
  getRouteMeta,
  resolveRouteFromLocation,
} from "./lib/router";
import { AuditTrailPage } from "./pages/AuditTrailPage";
import { BidIntelligencePage } from "./pages/BidIntelligencePage";
import { DecisionIntelligencePage } from "./pages/DecisionIntelligencePage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { HumanReviewPage } from "./pages/HumanReviewPage";
import { LandingPage } from "./pages/LandingPage";
import { McpIntegrationPage } from "./pages/McpIntegrationPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ScheduleRiskPage } from "./pages/ScheduleRiskPage";
import { TechnicalCompliancePage } from "./pages/TechnicalCompliancePage";
import type {
  AuditLogEntry,
  BidIntelligenceReport,
  DocumentRecord,
  DocumentType,
  HealthStatusResponse,
  HumanReviewDecisionRecord,
  HumanReviewSubmissionRequest,
  McpCatalogResponse,
  ProcurementDecisionReport,
  ScheduleRiskReport,
  TechnicalComplianceReport,
  WorkflowExecutionReport,
} from "./types/procurement";

export function App() {
  const [activeRoute, setActiveRoute] = useState<AppRouteKey>(() =>
    resolveRouteFromLocation()
  );
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    if (typeof window === "undefined") return "light";
    try {
      const saved = window.localStorage?.getItem("amberguard-theme");
      return saved === "dark" ? "dark" : "light";
    } catch {
      return "light";
    }
  });
  const [projectId, setProjectId] = useState<string>("dc-ph2-swg-2026");
  const [knownProjects, setKnownProjects] = useState<string[]>(["dc-ph2-swg-2026"]);
  const [dailyDelayCostInput, setDailyDelayCostInput] = useState<string>("");

  const [health, setHealth] = useState<HealthStatusResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [mcpCatalog, setMcpCatalog] = useState<McpCatalogResponse | null>(null);

  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [bidReport, setBidReport] = useState<BidIntelligenceReport | null>(null);
  const [techReport, setTechReport] = useState<TechnicalComplianceReport | null>(null);
  const [scheduleReport, setScheduleReport] = useState<ScheduleRiskReport | null>(null);
  const [decisionReport, setDecisionReport] = useState<ProcurementDecisionReport | null>(null);
  const [workflowReport, setWorkflowReport] = useState<WorkflowExecutionReport | null>(null);
  const [reviews, setReviews] = useState<HumanReviewDecisionRecord[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);

  const [workspaceLoading, setWorkspaceLoading] = useState<boolean>(false);
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadingSchedule, setUploadingSchedule] = useState<boolean>(false);
  const [loadingSample, setLoadingSample] = useState<boolean>(false);
  const [loadingSampleSchedule, setLoadingSampleSchedule] = useState<boolean>(false);
  const [analyzingBid, setAnalyzingBid] = useState<boolean>(false);
  const [analyzingTech, setAnalyzingTech] = useState<boolean>(false);
  const [analyzingSchedule, setAnalyzingSchedule] = useState<boolean>(false);
  const [runningWorkflow, setRunningWorkflow] = useState<boolean>(false);
  const [reEvaluatingDecision, setReEvaluatingDecision] = useState<boolean>(false);
  const [submittingReview, setSubmittingReview] = useState<boolean>(false);

  const [workflowPhase, setWorkflowPhase] = useState<string | null>(null);
  const [globalError, setGlobalError] = useState<string | null>(null);
  const [uploadMessage, setUploadMessage] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [reviewNotice, setReviewNotice] = useState<string | null>(null);
  const [toast, setToast] = useState<{ tone: "emerald" | "rose" | "amber"; text: string } | null>(
    null
  );

  const [evidenceTarget, setEvidenceTarget] = useState<EvidenceInspectionTarget | null>(
    null
  );

  const navigate = useCallback((route: AppRouteKey) => {
    const meta = getRouteMeta(route);
    if (window.location.pathname !== meta.path) {
      window.history.pushState({ route }, "", meta.path);
    }
    setActiveRoute(route);
  }, []);

  useEffect(() => {
    function onPopState() {
      setActiveRoute(resolveRouteFromLocation());
    }
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const loadMcpCatalog = useCallback(async () => {
    try {
      const cat = await fetchMcpTools();
      setMcpCatalog(cat);
    } catch {
      // Keep non-fatal if backend still initializing
    }
  }, []);

  const refreshProjectState = useCallback(async (pid: string) => {
    const cleanPid = pid.trim();
    if (!cleanPid) return;
    setWorkspaceLoading(true);
    try {
      const [docRes, integrated] = await Promise.all([
        listDocuments(cleanPid),
        fetchIntegratedEvaluation(cleanPid),
      ]);
      setDocuments(docRes.documents);
      setBidReport(integrated.bid_report);
      setTechReport(integrated.technical_report);
      setScheduleReport(integrated.schedule_report);
      setDecisionReport(integrated.decision_report);
      setWorkflowReport(integrated.workflow_report);
      setReviews(integrated.reviews ?? []);
      setAuditLogs(integrated.audit_logs ?? []);
      setGlobalError(null);
    } catch (err: unknown) {
      setGlobalError(
        err instanceof Error ? err.message : "Failed to load procurement workspace."
      );
    } finally {
      setWorkspaceLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchHealth()
      .then((res) => {
        setHealth(res);
        setHealthError(null);
      })
      .catch((err: unknown) => {
        setHealthError(err instanceof Error ? err.message : "Backend unavailable");
      });
    loadMcpCatalog();
  }, [loadMcpCatalog]);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.setAttribute("data-theme", theme);
    }
    if (typeof window !== "undefined") {
      try {
        window.localStorage?.setItem("amberguard-theme", theme);
      } catch {
        // Ignore storage write restriction
      }
    }
  }, [theme]);

  useEffect(() => {
    refreshProjectState(projectId);
  }, [projectId, refreshProjectState]);

  function handleSelectProject(nextProjectId: string) {
    const cleaned = nextProjectId.trim();
    if (!cleaned || cleaned === projectId) return;
    setDocuments([]);
    setBidReport(null);
    setTechReport(null);
    setScheduleReport(null);
    setDecisionReport(null);
    setWorkflowReport(null);
    setReviews([]);
    setAuditLogs([]);
    setGlobalError(null);
    setUploadError(null);
    setUploadMessage(null);
    setReviewError(null);
    setReviewNotice(null);
    setEvidenceTarget(null);
    setProjectId(cleaned);
    setKnownProjects((prev) =>
      prev.includes(cleaned) ? prev : [...prev, cleaned]
    );
  }

  const parsedDailyCost = useMemo(() => {
    const trimmed = dailyDelayCostInput.trim();
    if (!trimmed) return null;
    const val = Number(trimmed);
    return Number.isFinite(val) && val >= 0 ? val : null;
  }, [dailyDelayCostInput]);

  const rfqDocs = useMemo(
    () => documents.filter((d) => d.document_type === "RFQ" && d.is_active_version !== false),
    [documents]
  );
  const quotationDocs = useMemo(
    () =>
      documents.filter(
        (d) => d.document_type === "VENDOR_QUOTATION" && d.is_active_version !== false
      ),
    [documents]
  );
  const submittalDocs = useMemo(
    () =>
      documents.filter(
        (d) => d.document_type === "TECHNICAL_SUBMITTAL" && d.is_active_version !== false
      ),
    [documents]
  );
  const scheduleDocs = useMemo(
    () =>
      documents.filter(
        (d) => d.document_type === "PROJECT_SCHEDULE" && d.is_active_version !== false
      ),
    [documents]
  );

  const openReviewCount = useMemo(() => {
    if (decisionReport) {
      return decisionReport.human_review_queue.filter((q) => q.review_status === "OPEN")
        .length;
    }
    return (
      (bidReport?.human_review_alerts.length ?? 0) +
      (techReport?.human_review_alerts.length ?? 0) +
      (scheduleReport?.human_review_alerts.length ?? 0)
    );
  }, [decisionReport, bidReport, techReport, scheduleReport]);

  async function handleUploadDocument(params: {
    file: File;
    documentType: DocumentType;
    vendorId: string;
  }) {
    setUploading(true);
    setUploadError(null);
    setUploadMessage(null);
    try {
      const resp = await uploadDocument({
        file: params.file,
        projectId,
        documentType: params.documentType,
        vendorId: params.vendorId,
      });
      const msg = `Ingested ${resp.document.sanitized_filename} (v${
        resp.document.document_version ?? 1
      }) • ${resp.extraction_preview.page_count} page/sheet(s).`;
      setUploadMessage(msg);
      setToast({ tone: "emerald", text: msg });
      await refreshProjectState(projectId);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Document upload failed.";
      setUploadError(msg);
      setToast({ tone: "rose", text: msg });
    } finally {
      setUploading(false);
    }
  }

  async function handleUploadScheduleFile(file: File) {
    setUploadingSchedule(true);
    setUploadError(null);
    try {
      const resp = await uploadDocument({
        file,
        projectId,
        documentType: "PROJECT_SCHEDULE",
      });
      const msg = `Uploaded schedule ${resp.document.sanitized_filename} (v${
        resp.document.document_version ?? 1
      }).`;
      setUploadMessage(msg);
      setToast({ tone: "emerald", text: msg });
      await refreshProjectState(projectId);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Schedule upload failed.";
      setGlobalError(msg);
    } finally {
      setUploadingSchedule(false);
    }
  }

  async function handleLoadSamplePackage() {
    setLoadingSample(true);
    setUploadError(null);
    try {
      const res = await loadSampleSwitchgearPackage(projectId, true, true);
      setDocuments(res.documents);
      const msg = `Loaded ${res.count} switchgear procurement artifact(s) into ${projectId}.`;
      setUploadMessage(msg);
      setToast({ tone: "emerald", text: msg });
      await refreshProjectState(projectId);
    } catch (err: unknown) {
      const msg =
        err instanceof Error ? err.message : "Failed to load sample switchgear data.";
      setGlobalError(msg);
    } finally {
      setLoadingSample(false);
    }
  }

  async function handleLoadSampleSchedule() {
    setLoadingSampleSchedule(true);
    try {
      const res = await loadSampleSchedule(projectId);
      setDocuments(res.documents);
      setToast({ tone: "emerald", text: "Loaded Master Switchgear Schedule (.xlsx)." });
      await refreshProjectState(projectId);
    } catch (err: unknown) {
      setGlobalError(
        err instanceof Error ? err.message : "Failed to load sample schedule."
      );
    } finally {
      setLoadingSampleSchedule(false);
    }
  }

  async function handleRunCompleteAnalysis() {
    setRunningWorkflow(true);
    setGlobalError(null);
    setWorkflowPhase(
      "Executing Document Verification -> Bid Intelligence -> Technical Compliance -> Schedule Risk -> Decision Engine -> Review Queue..."
    );
    try {
      const wf = await runCompleteProcurementWorkflow(projectId, {
        dailyDelayCostUsd: parsedDailyCost,
      });
      await refreshProjectState(projectId);
      setWorkflowReport(wf);
      if (wf.decision_report) setDecisionReport(wf.decision_report);
      setAuditLogs(wf.audit_logs);
      setToast({
        tone:
          wf.status === "COMPLETED"
            ? "emerald"
            : wf.status === "FAILED"
            ? "rose"
            : "amber",
        text:
          wf.status === "COMPLETED_WITH_BLOCKERS"
            ? "Analysis complete — review required (open items/blockers remain)."
            : wf.status === "COMPLETED"
            ? "Analysis complete — ready for award review."
            : `Analysis update (${wf.status}).`,
      });
    } catch (err: unknown) {
      setGlobalError(
        err instanceof Error ? err.message : "Complete procurement analysis failed."
      );
    } finally {
      setRunningWorkflow(false);
      setWorkflowPhase(null);
    }
  }

  async function handleRunBidAnalysis() {
    setAnalyzingBid(true);
    setGlobalError(null);
    try {
      await runBidIntelligenceAnalysis(projectId);
      await refreshProjectState(projectId);
      setToast({ tone: "emerald", text: "Bid Intelligence analysis completed." });
    } catch (err: unknown) {
      setGlobalError(
        err instanceof Error ? err.message : "Bid Intelligence execution failed."
      );
    } finally {
      setAnalyzingBid(false);
    }
  }

  async function handleRunTechnicalAnalysis() {
    setAnalyzingTech(true);
    setGlobalError(null);
    try {
      await runTechnicalComplianceAnalysis(projectId);
      await refreshProjectState(projectId);
      setToast({ tone: "emerald", text: "Technical Compliance audit completed." });
    } catch (err: unknown) {
      setGlobalError(
        err instanceof Error ? err.message : "Technical Compliance audit failed."
      );
    } finally {
      setAnalyzingTech(false);
    }
  }

  async function handleRunScheduleAnalysis(params?: {
    scheduleDocumentId?: string;
    dailyDelayCostUsd: number | null;
    whatIfDelayDays: number;
    whatIfVendorId?: string;
  }) {
    setAnalyzingSchedule(true);
    setGlobalError(null);
    try {
      const rep = await runScheduleRiskAnalysis(projectId, params);
      await refreshProjectState(projectId);
      setScheduleReport(rep);
      setToast({ tone: "emerald", text: "Schedule Risk CPM analysis completed." });
    } catch (err: unknown) {
      setGlobalError(
        err instanceof Error ? err.message : "Schedule Risk analysis failed."
      );
    } finally {
      setAnalyzingSchedule(false);
    }
  }

  async function handleSimulateWhatIf(params: {
    scheduleDocumentId?: string;
    dailyDelayCostUsd: number | null;
    whatIfDelayDays: number;
    whatIfVendorId?: string;
  }) {
    setAnalyzingSchedule(true);
    setGlobalError(null);
    try {
      const simRep = await simulateScheduleWhatIf(projectId, params);
      setScheduleReport(simRep);
      setToast({
        tone: "amber",
        text: `What-if scenario (+${params.whatIfDelayDays}d) computed via NetworkX CPM.`,
      });
    } catch (err: unknown) {
      setGlobalError(
        err instanceof Error ? err.message : "What-if schedule simulation failed."
      );
    } finally {
      setAnalyzingSchedule(false);
    }
  }

  async function handleReevaluateDecision(dailyDelayCostUsd: number | null) {
    setReEvaluatingDecision(true);
    setGlobalError(null);
    try {
      const dec = await evaluateProcurementDecision(projectId, {
        dailyDelayCostUsd,
        clearDailyDelayCost: dailyDelayCostUsd === null,
      });
      setDecisionReport(dec);
      setDailyDelayCostInput(
        dailyDelayCostUsd !== null ? String(dailyDelayCostUsd) : ""
      );
      await refreshProjectState(projectId);
      setToast({ tone: "emerald", text: "Decision Engine re-evaluated cleanly." });
    } catch (err: unknown) {
      setGlobalError(
        err instanceof Error ? err.message : "Decision re-evaluation failed."
      );
    } finally {
      setReEvaluatingDecision(false);
    }
  }

  async function handleSubmitReview(submission: HumanReviewSubmissionRequest) {
    setSubmittingReview(true);
    setReviewError(null);
    setReviewNotice(null);
    try {
      const res = await submitHumanReviewDecision(projectId, submission);
      const notice = `Recorded review ${res.review.review_id} (${res.review.status}).${
        res.workflow ? ` Pipeline recalculated (${res.workflow.workflow_id}).` : ""
      }`;
      setReviewNotice(notice);
      setToast({ tone: "emerald", text: notice });
      await refreshProjectState(projectId);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Review submission blocked.";
      setReviewError(msg);
      setToast({ tone: "rose", text: msg });
      await refreshProjectState(projectId);
    } finally {
      setSubmittingReview(false);
    }
  }

  function renderActivePage() {
    switch (activeRoute) {
      case "landing":
      case "overview":
        return (
          <OverviewPage
            projectId={projectId}
            loading={workspaceLoading}
            runningWorkflow={runningWorkflow}
            loadingSample={loadingSample}
            analyzingBid={analyzingBid}
            analyzingTech={analyzingTech}
            analyzingSchedule={analyzingSchedule}
            documents={documents}
            bidReport={bidReport}
            techReport={techReport}
            scheduleReport={scheduleReport}
            decisionReport={decisionReport}
            workflowReport={workflowReport}
            onNavigate={navigate}
            onLoadSamplePackage={handleLoadSamplePackage}
            onRunCompleteAnalysis={handleRunCompleteAnalysis}
            onRunBidAnalysis={handleRunBidAnalysis}
            onRunTechnicalAnalysis={handleRunTechnicalAnalysis}
            onRunScheduleAnalysis={() =>
              handleRunScheduleAnalysis({
                dailyDelayCostUsd: parsedDailyCost,
                whatIfDelayDays: 0,
              })
            }
            onInspectEvidence={setEvidenceTarget}
          />
        );
      case "documents":
        return (
          <DocumentsPage
            projectId={projectId}
            documents={documents}
            uploading={uploading}
            loadingSample={loadingSample}
            loadingSampleSchedule={loadingSampleSchedule}
            uploadMessage={uploadMessage}
            uploadError={uploadError}
            onUploadDocument={handleUploadDocument}
            onLoadSamplePackage={handleLoadSamplePackage}
            onLoadSampleSchedule={handleLoadSampleSchedule}
            publicDemoRestricted={Boolean(health?.public_demo_mode)}
          />
        );
      case "bid":
        return (
          <BidIntelligencePage
            report={bidReport}
            quotationCount={quotationDocs.length}
            documents={documents}
            analyzing={analyzingBid}
            onRunBidAnalysis={handleRunBidAnalysis}
            onInspectEvidence={setEvidenceTarget}
          />
        );
      case "technical":
        return (
          <TechnicalCompliancePage
            report={techReport}
            rfqCount={rfqDocs.length}
            submittalCount={submittalDocs.length}
            analyzing={analyzingTech}
            onRunTechnicalAnalysis={handleRunTechnicalAnalysis}
            onInspectEvidence={setEvidenceTarget}
          />
        );
      case "schedule":
        return (
          <ScheduleRiskPage
            projectId={projectId}
            scheduleDocs={scheduleDocs}
            quotationCount={quotationDocs.length}
            report={scheduleReport}
            analyzing={analyzingSchedule}
            loadingSampleSchedule={loadingSampleSchedule}
            uploadingSchedule={uploadingSchedule}
            dailyDelayCostInput={dailyDelayCostInput}
            onDailyDelayCostChange={setDailyDelayCostInput}
            onUploadScheduleFile={handleUploadScheduleFile}
            onLoadSampleSchedule={handleLoadSampleSchedule}
            onRunAnalysis={handleRunScheduleAnalysis}
            onSimulateWhatIf={handleSimulateWhatIf}
            onInspectEvidence={setEvidenceTarget}
            publicDemoRestricted={Boolean(health?.public_demo_mode)}
          />
        );
      case "decision":
        return (
          <DecisionIntelligencePage
            report={decisionReport}
            runningWorkflow={runningWorkflow}
            reEvaluating={reEvaluatingDecision}
            dailyDelayCostInput={dailyDelayCostInput}
            onDailyDelayCostChange={setDailyDelayCostInput}
            onRunCompleteAnalysis={handleRunCompleteAnalysis}
            onReevaluateDecision={handleReevaluateDecision}
            onNavigate={navigate}
            onInspectEvidence={setEvidenceTarget}
          />
        );
      case "review":
        return (
          <HumanReviewPage
            queue={decisionReport?.human_review_queue ?? []}
            reviews={reviews}
            documents={documents}
            submitting={submittingReview}
            reviewError={reviewError}
            reviewNotice={reviewNotice}
            onSubmitReview={handleSubmitReview}
            onInspectEvidence={setEvidenceTarget}
            publicDemoRestricted={Boolean(health?.public_demo_mode)}
          />
        );
      case "audit":
        return (
          <AuditTrailPage
            workflowReport={workflowReport}
            auditLogs={auditLogs}
            documents={documents}
          />
        );
      case "mcp":
        return (
          <McpIntegrationPage
            mcpCatalog={mcpCatalog}
            auditLogs={auditLogs}
            onRefreshCatalog={loadMcpCatalog}
          />
        );
    }
  }

  if (activeRoute === "landing") {
    return (
      <>
        <LandingPage
          projectId={projectId}
          health={health}
          documentCount={documents.filter((d) => d.is_active_version !== false).length}
          bidReport={bidReport}
          techReport={techReport}
          scheduleReport={scheduleReport}
          decisionReport={decisionReport}
          theme={theme}
          onToggleTheme={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
          onLaunchWorkspace={(target = "overview") => navigate(target)}
        />
        <ToastBanner
          tone={toast?.tone ?? "emerald"}
          message={toast?.text ?? null}
          onDismiss={() => setToast(null)}
        />
      </>
    );
  }

  return (
    <>
      <AppShell
        activeRoute={activeRoute}
        onNavigate={navigate}
        projectId={projectId}
        onSelectProject={handleSelectProject}
        knownProjects={knownProjects}
        dailyDelayCostInput={dailyDelayCostInput}
        onDailyDelayCostChange={setDailyDelayCostInput}
        health={health}
        healthError={healthError}
        openReviewCount={openReviewCount}
        runningWorkflow={runningWorkflow}
        workflowPhase={workflowPhase}
        globalError={globalError}
        staleBannerWarnings={
          decisionReport?.any_agent_stale ? decisionReport.stale_warnings : []
        }
        workflowStatusBadge={workflowReport?.status ?? null}
        onRunCompleteAnalysis={handleRunCompleteAnalysis}
        onDismissError={() => setGlobalError(null)}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
      >
        {renderActivePage()}
      </AppShell>

      <EvidenceDrawer
        target={evidenceTarget}
        documents={documents}
        onClose={() => setEvidenceTarget(null)}
      />

      <ToastBanner
        tone={toast?.tone ?? "emerald"}
        message={toast?.text ?? null}
        onDismiss={() => setToast(null)}
      />
    </>
  );
}

export default App;
