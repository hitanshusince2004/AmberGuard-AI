import { useEffect, useState } from "react";
import { fetchExtractedDocument, verifyEvidenceCitation } from "../lib/api";
import type {
  DocumentRecord,
  EvidenceCitation,
  EvidenceVerificationResult,
  ExtractedDocument,
} from "../types/procurement";
import { Button } from "./ui/Button";
import { CheckIcon, ChevronLeftIcon, ChevronRightIcon, CopyIcon } from "./ui/Icons";
import { Drawer } from "./ui/Overlays";
import { StatusBadge } from "./ui/StatusBadge";

export interface EvidenceInspectionTarget {
  citation: EvidenceCitation;
  extractedValue?: string | null;
  requirementContext?: string | null;
  confidenceScore?: number | null;
}

interface EvidenceDrawerProps {
  target: EvidenceInspectionTarget | null;
  documents: DocumentRecord[];
  onClose: () => void;
}

export function EvidenceDrawer({ target, documents, onClose }: EvidenceDrawerProps) {
  const citation = target?.citation ?? null;
  const [extracted, setExtracted] = useState<ExtractedDocument | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [verificationResult, setVerificationResult] =
    useState<EvidenceVerificationResult | null>(null);
  const [viewPageNumber, setViewPageNumber] = useState<number>(1);
  const [zoom, setZoom] = useState<number>(1);
  const [copiedQuote, setCopiedQuote] = useState(false);

  useEffect(() => {
    if (!citation) {
      setExtracted(null);
      setVerificationResult(null);
      setLoadError(null);
      return;
    }
    setViewPageNumber(citation.page_number);
    setZoom(1);
    setLoading(true);
    setLoadError(null);
    setVerificationResult(null);

    fetchExtractedDocument(citation.document_id)
      .then((doc) => setExtracted(doc))
      .catch((err: unknown) => {
        setLoadError(
          err instanceof Error ? err.message : "Failed to load extracted source document."
        );
      })
      .finally(() => setLoading(false));
  }, [citation]);

  const docMeta = citation
    ? documents.find((d) => d.document_id === citation.document_id)
    : undefined;

  const activePage = extracted?.pages.find((p) => p.page_number === viewPageNumber);
  const activeSheet =
    !extracted?.pages.length && extracted?.spreadsheet_sheets.length
      ? extracted.spreadsheet_sheets[Math.max(0, viewPageNumber - 1)]
      : undefined;

  const totalPagesOrSheets =
    extracted?.pages.length || extracted?.spreadsheet_sheets.length || 1;

  async function handleVerify() {
    if (!citation) return;
    setVerifying(true);
    try {
      const res = await verifyEvidenceCitation({
        documentId: citation.document_id,
        citation,
        expectedNumericOrKey: target?.extractedValue ?? undefined,
      });
      setVerificationResult(res);
    } catch (err: unknown) {
      setLoadError(err instanceof Error ? err.message : "Verification request failed.");
    } finally {
      setVerifying(false);
    }
  }

  async function handleCopyQuote() {
    if (!citation) return;
    try {
      await navigator.clipboard.writeText(citation.quoted_text);
      setCopiedQuote(true);
      setTimeout(() => setCopiedQuote(false), 1800);
    } catch {
      // Ignore clipboard failures
    }
  }

  function renderHighlightedText(fullText: string, needle: string) {
    const clean = needle.trim();
    if (!clean || clean.length < 3) return fullText;
    const idx = fullText.toLowerCase().indexOf(clean.toLowerCase());
    if (idx === -1) return fullText;
    return (
      <>
        {fullText.slice(0, idx)}
        <mark className="rounded border border-[#202020] bg-[#FFCC00] px-1 font-bold text-[#202020]">
          {fullText.slice(idx, idx + clean.length)}
        </mark>
        {fullText.slice(idx + clean.length)}
      </>
    );
  }

  const displayConfidence =
    verificationResult?.verification_score ??
    target?.confidenceScore ??
    citation?.verification_score ??
    0;

  return (
    <Drawer
      open={Boolean(citation)}
      onClose={onClose}
      widthClass="max-w-5xl"
      eyebrow="Source Evidence Inspector"
      title={citation ? `${citation.document_name}` : ""}
      subtitle={
        citation
          ? `Document ID ${citation.document_id} • Version v${
              docMeta?.document_version ?? 1
            }${docMeta?.is_active_version === false ? " (Superseded)" : " (Active)"} • ${
              activeSheet
                ? `Sheet ${citation.page_number} (${activeSheet.sheet_name})`
                : `Page ${citation.page_number}`
            }`
          : undefined
      }
      headerActions={
        citation ? (
          <Button
            variant="primary"
            size="xs"
            loading={verifying}
            onClick={handleVerify}
          >
            {verifying ? "Verifying..." : "Verify Against Source"}
          </Button>
        ) : null
      }
    >
      {citation && (
        <div className="space-y-5">
          {/* Structured Evidence Context Cards */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="ag-card p-3">
              <div className="text-[10px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                Document &amp; Version
              </div>
              <div className="font-display mt-1 truncate text-xs font-bold text-[var(--ag-ink)]">
                {citation.document_name}
              </div>
              <div className="mt-0.5 font-mono text-[11px] font-bold text-[#2563A6]">
                v{docMeta?.document_version ?? 1} •{" "}
                {activeSheet
                  ? activeSheet.sheet_name
                  : `Page ${citation.page_number}`}
              </div>
            </div>

            <div className="ag-card p-3">
              <div className="text-[10px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                Procurement Requirement
              </div>
              <div className="font-display mt-1 truncate text-xs font-bold text-[var(--ag-ink)]">
                {target?.requirementContext || citation.section_or_table || "General Clause"}
              </div>
              <div className="mt-0.5 text-[11px] text-[var(--ag-ink-muted)]">
                Extractor: {citation.extraction_source}
              </div>
            </div>

            <div className="ag-card p-3">
              <div className="text-[10px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                Extracted Value
              </div>
              <div className="mt-1 truncate font-mono text-xs font-bold text-[var(--ag-ink)]">
                {target?.extractedValue || "Verbatim Quote Anchor"}
              </div>
              <div className="mt-0.5 font-mono text-[10px] text-[var(--ag-ink-subtle)]">
                {citation.bbox
                  ? `PDF BBox (${Math.round(citation.bbox.x0)}, ${Math.round(
                      citation.bbox.y0
                    )})`
                  : "No PDF bbox (tabular/text)"}
              </div>
            </div>

            <div className="ag-card p-3">
              <div className="text-[10px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                Verification Score
              </div>
              <div className="mt-1 flex items-center gap-2">
                <StatusBadge
                  dot
                  tone={citation.verified || verificationResult?.verified ? "emerald" : "amber"}
                  label={
                    citation.verified || verificationResult?.verified
                      ? `Verified ${Math.round(displayConfidence * 100)}%`
                      : `Unverified (${Math.round(displayConfidence * 100)}%)`
                  }
                />
              </div>
              <div className="mt-1 text-[10px] text-[var(--ag-ink-subtle)]">
                Grounded source check only
              </div>
            </div>
          </div>

          {/* Exact Quoted Snippet */}
          <div className="ag-card bg-[var(--ag-yellow-tint)] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="rounded border border-[var(--ag-border)] bg-[#FFCC00] px-2 py-0.5 font-mono text-[10px] font-bold tracking-wider uppercase text-[#202020]">
                Exact Source Snippet
              </span>
              <Button
                variant="secondary"
                size="xs"
                icon={
                  copiedQuote ? (
                    <CheckIcon className="h-3.5 w-3.5 text-[var(--ag-emerald-text)]" />
                  ) : (
                    <CopyIcon className="h-3.5 w-3.5" />
                  )
                }
                onClick={handleCopyQuote}
              >
                {copiedQuote ? "Copied" : "Copy Quote"}
              </Button>
            </div>
            <blockquote className="mt-2 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] p-3 font-mono text-xs font-semibold leading-relaxed break-words text-[var(--ag-ink)]">
              &ldquo;{citation.quoted_text}&rdquo;
            </blockquote>
            {citation.bbox && (
              <div className="mt-2 font-mono text-[11px] font-semibold text-[var(--ag-ink)]">
                Coordinates (PDF pts top-left): x0={citation.bbox.x0}, y0={citation.bbox.y0},
                x1={citation.bbox.x1}, y1={citation.bbox.y1}
              </div>
            )}
            {verificationResult && (
              <div
                className={`mt-3 rounded-xl border-2 border-[var(--ag-border)] px-3 py-2 text-xs font-semibold ${
                  verificationResult.verified
                    ? "bg-[var(--ag-emerald-bg)] text-[var(--ag-emerald-text)]"
                    : "bg-[var(--ag-rose-bg)] text-[var(--ag-rose-text)]"
                }`}
              >
                <span className="font-bold">{verificationResult.outcome}:</span>{" "}
                {verificationResult.reason}
                {verificationResult.bbox_overlap_ratio !== null &&
                  verificationResult.bbox_overlap_ratio !== undefined && (
                    <span className="ml-2 font-mono">
                      (BBox overlap:{" "}
                      {(verificationResult.bbox_overlap_ratio * 100).toFixed(0)}%)
                    </span>
                  )}
              </div>
            )}
          </div>

          {loading && (
            <div className="ag-card p-8 text-center text-xs font-semibold text-[var(--ag-ink-muted)]">
              Loading extracted document geometry and source spans...
            </div>
          )}

          {loadError && (
            <div className="rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-rose-bg)] p-4 text-xs font-bold text-[var(--ag-rose-text)]">
              {loadError}
            </div>
          )}

          {/* Split-Screen PDF Geometry + Text / Spreadsheet Viewer */}
          {extracted && (activePage || activeSheet) && (
            <div className="space-y-3">
              <div className="ag-card flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-[var(--ag-ink)]">
                    Viewing {activeSheet ? "Sheet" : "Page"} {viewPageNumber} of{" "}
                    {totalPagesOrSheets}
                  </span>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      disabled={viewPageNumber <= 1}
                      onClick={() => setViewPageNumber((p) => Math.max(1, p - 1))}
                      className="ag-btn inline-flex h-6 w-6 cursor-pointer items-center justify-center rounded-md bg-[var(--ag-surface)] text-[var(--ag-ink)] disabled:opacity-40"
                    >
                      <ChevronLeftIcon className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={viewPageNumber >= totalPagesOrSheets}
                      onClick={() =>
                        setViewPageNumber((p) => Math.min(totalPagesOrSheets, p + 1))
                      }
                      className="ag-btn inline-flex h-6 w-6 cursor-pointer items-center justify-center rounded-md bg-[var(--ag-surface)] text-[var(--ag-ink)] disabled:opacity-40"
                    >
                      <ChevronRightIcon className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {activePage && (
                  <div className="flex items-center gap-1.5">
                    <span className="text-[11px] font-bold text-[var(--ag-ink-muted)]">
                      Map Zoom:
                    </span>
                    {[1, 1.5, 2].map((lvl) => (
                      <button
                        key={lvl}
                        type="button"
                        onClick={() => setZoom(lvl)}
                        className={`cursor-pointer rounded-md border-2 border-[var(--ag-border)] px-2 py-0.5 font-mono text-[11px] font-bold ${
                          zoom === lvl
                            ? "bg-[#FFCC00] text-[#202020]"
                            : "bg-[var(--ag-surface)] text-[var(--ag-ink)]"
                        }`}
                      >
                        {lvl}x
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {activePage && (
                <div className="grid gap-4 lg:grid-cols-2">
                  <div className="ag-card overflow-auto p-3">
                    <div className="mb-2 flex items-center justify-between text-[11px] text-[var(--ag-ink-muted)]">
                      <span className="font-bold text-[var(--ag-ink)]">
                        PDF Coordinate Bounding-Box Map
                      </span>
                      <span className="font-semibold">
                        Yellow = Cited • Blue = Tables
                      </span>
                    </div>
                    <div
                      style={{
                        width: `${zoom * 100}%`,
                        minWidth: "100%",
                      }}
                    >
                      <svg
                        viewBox={`0 0 ${activePage.width} ${activePage.height}`}
                        className="max-h-[420px] w-full rounded-xl border-2 border-[var(--ag-border)] bg-[#FFFEF8]"
                      >
                        {activePage.tables.map((tbl) => (
                          <rect
                            key={tbl.table_id}
                            x={tbl.bbox.x0}
                            y={tbl.bbox.y0}
                            width={Math.max(1, tbl.bbox.x1 - tbl.bbox.x0)}
                            height={Math.max(1, tbl.bbox.y1 - tbl.bbox.y0)}
                            fill="rgba(37, 99, 166, 0.08)"
                            stroke="#2563A6"
                            strokeWidth={1.2}
                          />
                        ))}
                        {activePage.spans.map((sp) => (
                          <rect
                            key={sp.span_id}
                            x={sp.bbox.x0}
                            y={sp.bbox.y0}
                            width={Math.max(1, sp.bbox.x1 - sp.bbox.x0)}
                            height={Math.max(1, sp.bbox.y1 - sp.bbox.y0)}
                            fill="rgba(32, 32, 32, 0.09)"
                          />
                        ))}
                        {citation.bbox && viewPageNumber === citation.page_number && (
                          <rect
                            x={citation.bbox.x0}
                            y={citation.bbox.y0}
                            width={Math.max(4, citation.bbox.x1 - citation.bbox.x0)}
                            height={Math.max(4, citation.bbox.y1 - citation.bbox.y0)}
                            fill="rgba(255, 204, 0, 0.45)"
                            stroke="#202020"
                            strokeWidth={2.5}
                          />
                        )}
                      </svg>
                    </div>
                  </div>

                  <div className="ag-card p-3">
                    <div className="mb-2 flex items-center justify-between text-[11px] text-[var(--ag-ink-muted)]">
                      <span className="font-bold text-[var(--ag-ink)]">
                        Extracted Text (Page {activePage.page_number})
                      </span>
                      <span className="font-mono font-semibold">
                        {activePage.span_count} spans • {activePage.table_count} tables
                      </span>
                    </div>
                    <pre className="max-h-[420px] overflow-y-auto whitespace-pre-wrap rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-3 font-mono text-[11px] leading-relaxed text-[var(--ag-ink)]">
                      {renderHighlightedText(activePage.full_text, citation.quoted_text)}
                    </pre>
                  </div>
                </div>
              )}

              {activeSheet && (
                <div className="ag-card overflow-x-auto p-3">
                  <div className="mb-2 text-xs font-bold text-[var(--ag-ink)]">
                    Spreadsheet Sheet: {activeSheet.sheet_name} ({activeSheet.row_count} rows)
                  </div>
                  <table className="w-full border-collapse text-left font-mono text-[11px]">
                    <thead>
                      <tr className="border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] font-bold text-[var(--ag-ink)]">
                        {activeSheet.headers.map((h, idx) => (
                          <th key={idx} className="px-2.5 py-1.5">
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--ag-border-soft)]">
                      {activeSheet.rows.slice(0, 60).map((row, rIdx) => {
                        const rowJoined = row
                          .map((c) => (c === null || c === undefined ? "" : String(c)))
                          .join(" ")
                          .toLowerCase();
                        const rowHit =
                          citation.quoted_text.trim().length > 2 &&
                          rowJoined.includes(citation.quoted_text.trim().toLowerCase());
                        return (
                          <tr
                            key={rIdx}
                            className={
                              rowHit
                                ? "bg-[#FFCC00]/50 font-bold text-[#202020]"
                                : "text-[var(--ag-ink)]"
                            }
                          >
                            {row.map((cell, cIdx) => (
                              <td key={cIdx} className="px-2.5 py-1.5">
                                {cell === null || cell === undefined ? "" : String(cell)}
                              </td>
                            ))}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </Drawer>
  );
}
