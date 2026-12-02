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
      // Ignore clipboard failures in restricted frames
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
        <mark className="rounded bg-amber-500/30 px-0.5 text-amber-100 ring-1 ring-amber-400/50">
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
            <div className="rounded-lg border border-slate-800 bg-[#090d16] p-3">
              <div className="text-[10px] font-medium text-slate-400 uppercase">
                Document &amp; Version
              </div>
              <div className="mt-1 truncate text-xs font-semibold text-white">
                {citation.document_name}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-amber-300">
                v{docMeta?.document_version ?? 1} •{" "}
                {activeSheet
                  ? activeSheet.sheet_name
                  : `Page ${citation.page_number}`}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-[#090d16] p-3">
              <div className="text-[10px] font-medium text-slate-400 uppercase">
                Procurement Requirement
              </div>
              <div className="mt-1 truncate text-xs font-semibold text-white">
                {target?.requirementContext || citation.section_or_table || "General Clause"}
              </div>
              <div className="mt-0.5 text-[11px] text-slate-400">
                Extractor: {citation.extraction_source}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-[#090d16] p-3">
              <div className="text-[10px] font-medium text-slate-400 uppercase">
                Extracted Value
              </div>
              <div className="mt-1 truncate font-mono text-xs font-semibold text-slate-100">
                {target?.extractedValue || "Verbatim Quote Anchor"}
              </div>
              <div className="mt-0.5 font-mono text-[10px] text-slate-500">
                {citation.bbox
                  ? `PDF BBox (${Math.round(citation.bbox.x0)}, ${Math.round(
                      citation.bbox.y0
                    )})`
                  : "No PDF bbox (tabular/text)"}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-[#090d16] p-3">
              <div className="text-[10px] font-medium text-slate-400 uppercase">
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
              <div className="mt-1 text-[10px] text-slate-500">
                Grounded source check only
              </div>
            </div>
          </div>

          {/* Exact Quoted Snippet */}
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-semibold tracking-wider text-amber-400 uppercase">
                Exact Source Snippet
              </span>
              <Button
                variant="ghost"
                size="xs"
                icon={copiedQuote ? <CheckIcon className="h-3.5 w-3.5 text-emerald-400" /> : <CopyIcon className="h-3.5 w-3.5" />}
                onClick={handleCopyQuote}
              >
                {copiedQuote ? "Copied" : "Copy Quote"}
              </Button>
            </div>
            <blockquote className="mt-2 rounded-lg border border-slate-800/80 bg-[#090d16] p-3 font-mono text-xs leading-relaxed break-words text-white">
              &ldquo;{citation.quoted_text}&rdquo;
            </blockquote>
            {citation.bbox && (
              <div className="mt-2 font-mono text-[11px] text-slate-400">
                Coordinates (PDF pts top-left): x0={citation.bbox.x0}, y0={citation.bbox.y0},
                x1={citation.bbox.x1}, y1={citation.bbox.y1}
              </div>
            )}
            {verificationResult && (
              <div
                className={`mt-3 rounded-lg border px-3 py-2 text-xs ${
                  verificationResult.verified
                    ? "border-emerald-500/35 bg-emerald-950/30 text-emerald-200"
                    : "border-rose-500/40 bg-rose-950/30 text-rose-200"
                }`}
              >
                <span className="font-semibold">{verificationResult.outcome}:</span>{" "}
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
            <div className="rounded-xl border border-slate-800 bg-[#090d16] p-8 text-center text-xs text-slate-400">
              Loading extracted document geometry and source spans...
            </div>
          )}

          {loadError && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-950/20 p-4 text-xs text-rose-200">
              {loadError}
            </div>
          )}

          {/* Split-Screen PDF Geometry + Text / Spreadsheet Viewer */}
          {extracted && (activePage || activeSheet) && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#090d16] px-3 py-2 text-xs">
                <div className="flex items-center gap-2">
                  <span className="text-slate-400">
                    Viewing {activeSheet ? "Sheet" : "Page"} {viewPageNumber} of{" "}
                    {totalPagesOrSheets}
                  </span>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      disabled={viewPageNumber <= 1}
                      onClick={() => setViewPageNumber((p) => Math.max(1, p - 1))}
                      className="inline-flex h-6 w-6 items-center justify-center rounded border border-slate-700 text-slate-300 hover:bg-slate-800 disabled:opacity-40"
                    >
                      <ChevronLeftIcon className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={viewPageNumber >= totalPagesOrSheets}
                      onClick={() =>
                        setViewPageNumber((p) => Math.min(totalPagesOrSheets, p + 1))
                      }
                      className="inline-flex h-6 w-6 items-center justify-center rounded border border-slate-700 text-slate-300 hover:bg-slate-800 disabled:opacity-40"
                    >
                      <ChevronRightIcon className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {activePage && (
                  <div className="flex items-center gap-1.5">
                    <span className="text-[11px] text-slate-400">Map Zoom:</span>
                    {[1, 1.5, 2].map((lvl) => (
                      <button
                        key={lvl}
                        type="button"
                        onClick={() => setZoom(lvl)}
                        className={`rounded px-2 py-0.5 font-mono text-[11px] ${
                          zoom === lvl
                            ? "bg-amber-500 font-semibold text-slate-950"
                            : "bg-slate-800 text-slate-300 hover:bg-slate-700"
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
                  <div className="overflow-auto rounded-xl border border-slate-800 bg-[#090d16] p-3">
                    <div className="mb-2 flex items-center justify-between text-[11px] text-slate-400">
                      <span className="font-semibold text-slate-200">
                        PDF Coordinate Bounding-Box Map
                      </span>
                      <span>Amber = Cited Region • Blue = Tables</span>
                    </div>
                    <div
                      style={{
                        width: `${zoom * 100}%`,
                        minWidth: "100%",
                      }}
                    >
                      <svg
                        viewBox={`0 0 ${activePage.width} ${activePage.height}`}
                        className="max-h-[420px] w-full rounded border border-slate-800 bg-[#0d1422]"
                      >
                        {activePage.tables.map((tbl) => (
                          <rect
                            key={tbl.table_id}
                            x={tbl.bbox.x0}
                            y={tbl.bbox.y0}
                            width={Math.max(1, tbl.bbox.x1 - tbl.bbox.x0)}
                            height={Math.max(1, tbl.bbox.y1 - tbl.bbox.y0)}
                            fill="rgba(56, 189, 248, 0.05)"
                            stroke="rgba(56, 189, 248, 0.3)"
                            strokeWidth={1}
                          />
                        ))}
                        {activePage.spans.map((sp) => (
                          <rect
                            key={sp.span_id}
                            x={sp.bbox.x0}
                            y={sp.bbox.y0}
                            width={Math.max(1, sp.bbox.x1 - sp.bbox.x0)}
                            height={Math.max(1, sp.bbox.y1 - sp.bbox.y0)}
                            fill="rgba(148, 163, 184, 0.10)"
                          />
                        ))}
                        {citation.bbox && viewPageNumber === citation.page_number && (
                          <rect
                            x={citation.bbox.x0}
                            y={citation.bbox.y0}
                            width={Math.max(4, citation.bbox.x1 - citation.bbox.x0)}
                            height={Math.max(4, citation.bbox.y1 - citation.bbox.y0)}
                            fill="rgba(245, 158, 11, 0.25)"
                            stroke="#f59e0b"
                            strokeWidth={2.5}
                          />
                        )}
                      </svg>
                    </div>
                  </div>

                  <div className="rounded-xl border border-slate-800 bg-[#090d16] p-3">
                    <div className="mb-2 flex items-center justify-between text-[11px] text-slate-400">
                      <span className="font-semibold text-slate-200">
                        Extracted Text (Page {activePage.page_number})
                      </span>
                      <span>
                        {activePage.span_count} spans • {activePage.table_count} tables
                      </span>
                    </div>
                    <pre className="max-h-[420px] overflow-y-auto whitespace-pre-wrap rounded-lg bg-[#0b101b] p-3 font-mono text-[11px] leading-relaxed text-slate-300">
                      {renderHighlightedText(activePage.full_text, citation.quoted_text)}
                    </pre>
                  </div>
                </div>
              )}

              {activeSheet && (
                <div className="overflow-x-auto rounded-xl border border-slate-800 bg-[#090d16] p-3">
                  <div className="mb-2 text-xs font-semibold text-slate-200">
                    Spreadsheet Sheet: {activeSheet.sheet_name} ({activeSheet.row_count} rows)
                  </div>
                  <table className="w-full border-collapse text-left font-mono text-[11px]">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400">
                        {activeSheet.headers.map((h, idx) => (
                          <th key={idx} className="px-2.5 py-1.5 font-medium">
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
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
                            className={rowHit ? "bg-amber-500/15 text-amber-100" : "text-slate-300"}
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
