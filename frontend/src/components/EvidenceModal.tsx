import { useEffect, useState } from "react";
import { fetchExtractedDocument, verifyEvidenceCitation } from "../lib/api";
import type {
  EvidenceCitation,
  EvidenceVerificationResult,
  ExtractedDocument,
} from "../types/procurement";

interface EvidenceModalProps {
  citation: EvidenceCitation | null;
  onClose: () => void;
}

export function EvidenceModal({ citation, onClose }: EvidenceModalProps) {
  const [extracted, setExtracted] = useState<ExtractedDocument | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [verificationResult, setVerificationResult] =
    useState<EvidenceVerificationResult | null>(null);

  useEffect(() => {
    if (!citation) {
      setExtracted(null);
      setVerificationResult(null);
      return;
    }
    setLoading(true);
    setLoadError(null);
    setVerificationResult(null);
    fetchExtractedDocument(citation.document_id)
      .then((doc) => {
        setExtracted(doc);
      })
      .catch((err: unknown) => {
        setLoadError(
          err instanceof Error ? err.message : "Failed to load extracted artifact."
        );
      })
      .finally(() => setLoading(false));
  }, [citation]);

  if (!citation) return null;

  const activePage = extracted?.pages.find(
    (p) => p.page_number === citation.page_number
  );
  const activeSheet =
    !extracted?.pages.length && extracted?.spreadsheet_sheets.length
      ? extracted.spreadsheet_sheets[citation.page_number - 1]
      : undefined;

  async function handleReverify() {
    if (!citation) return;
    setVerifying(true);
    try {
      const res = await verifyEvidenceCitation({
        documentId: citation.document_id,
        citation,
      });
      setVerificationResult(res);
    } catch (err: unknown) {
      setLoadError(err instanceof Error ? err.message : "Verification failed.");
    } finally {
      setVerifying(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Source Evidence Inspector"
    >
      <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-xl border border-slate-700 bg-slate-900 shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-800 px-6 py-4">
          <div>
            <p className="text-xs font-semibold tracking-wider text-amber-400 uppercase">
              Source Evidence Verification
            </p>
            <h3 className="mt-0.5 text-lg font-semibold text-white">
              {citation.document_name} —{" "}
              {activeSheet
                ? `Sheet ${citation.page_number} (${activeSheet.sheet_name})`
                : `Page ${citation.page_number}`}
            </h3>
            {citation.section_or_table && (
              <p className="text-xs text-slate-400">{citation.section_or_table}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            Close
          </button>
        </div>

        <div className="space-y-4 overflow-y-auto p-6">
          <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-amber-300 uppercase">
                Cited Excerpt ({citation.extraction_source})
              </span>
              <div className="flex items-center gap-2">
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                    citation.verified
                      ? "bg-emerald-500/20 text-emerald-300"
                      : "bg-rose-500/20 text-rose-300"
                  }`}
                >
                  {citation.verified
                    ? `Verified (${Math.round(citation.verification_score * 100)}%)`
                    : "Unverified"}
                </span>
                <button
                  type="button"
                  onClick={handleReverify}
                  disabled={verifying}
                  className="rounded-md bg-amber-500 px-2.5 py-1 text-xs font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-50"
                >
                  {verifying ? "Verifying..." : "Verify Against Source"}
                </button>
              </div>
            </div>
            <p className="mt-2 font-mono text-sm text-white break-words">
              &ldquo;{citation.quoted_text}&rdquo;
            </p>
            {citation.bbox && (
              <p className="mt-2 text-xs text-slate-300">
                Bounding Box (PDF pts): x0={citation.bbox.x0}, y0={citation.bbox.y0},
                x1={citation.bbox.x1}, y1={citation.bbox.y1}
              </p>
            )}
            {verificationResult && (
              <div
                className={`mt-3 rounded-md border p-2.5 text-xs ${
                  verificationResult.verified
                    ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                    : "border-rose-500/40 bg-rose-500/10 text-rose-200"
                }`}
              >
                <span className="font-semibold">{verificationResult.outcome}:</span>{" "}
                {verificationResult.reason}
                {verificationResult.bbox_overlap_ratio !== null &&
                  verificationResult.bbox_overlap_ratio !== undefined && (
                    <span className="ml-2">
                      (BBox overlap: {(verificationResult.bbox_overlap_ratio * 100).toFixed(0)}%)
                    </span>
                  )}
              </div>
            )}
          </div>

          {loading && (
            <div className="py-6 text-center text-sm text-slate-400">
              Loading extracted page &amp; bounding-box geometry...
            </div>
          )}
          {loadError && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
              {loadError}
            </div>
          )}

          {activePage && (
            <div className="grid gap-4 lg:grid-cols-2">
              <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                <div className="mb-2 text-xs font-semibold text-slate-300">
                  Spatial Bounding-Box Map (Page {activePage.page_number})
                </div>
                <svg
                  viewBox={`0 0 ${activePage.width} ${activePage.height}`}
                  className="max-h-80 w-full rounded border border-slate-800 bg-slate-900"
                >
                  {activePage.tables.map((tbl) => (
                    <rect
                      key={tbl.table_id}
                      x={tbl.bbox.x0}
                      y={tbl.bbox.y0}
                      width={Math.max(1, tbl.bbox.x1 - tbl.bbox.x0)}
                      height={Math.max(1, tbl.bbox.y1 - tbl.bbox.y0)}
                      fill="rgba(56, 189, 248, 0.06)"
                      stroke="rgba(56, 189, 248, 0.35)"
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
                  {citation.bbox && (
                    <rect
                      x={citation.bbox.x0}
                      y={citation.bbox.y0}
                      width={Math.max(4, citation.bbox.x1 - citation.bbox.x0)}
                      height={Math.max(4, citation.bbox.y1 - citation.bbox.y0)}
                      fill="rgba(245, 158, 11, 0.28)"
                      stroke="#f59e0b"
                      strokeWidth={2.5}
                    />
                  )}
                </svg>
              </div>

              <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                <div className="mb-2 flex items-center justify-between text-xs font-semibold text-slate-300">
                  <span>Extracted Untrusted Text (Page {activePage.page_number})</span>
                  <span className="text-slate-500">
                    {activePage.span_count} spans • {activePage.table_count} tables
                  </span>
                </div>
                <pre className="max-h-80 overflow-y-auto whitespace-pre-wrap font-mono text-xs leading-relaxed text-slate-300">
                  {activePage.full_text}
                </pre>
              </div>
            </div>
          )}

          {activeSheet && (
            <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
              <div className="mb-2 text-xs font-semibold text-slate-300">
                Extracted Spreadsheet Preview — {activeSheet.sheet_name}
              </div>
              <div className="max-h-72 overflow-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      {activeSheet.headers.map((h, i) => (
                        <th key={i} className="px-2 py-1.5 font-medium">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {activeSheet.rows.slice(0, 40).map((row, rIdx) => (
                      <tr key={rIdx} className="border-b border-slate-900 text-slate-300">
                        {row.map((cell, cIdx) => (
                          <td key={cIdx} className="px-2 py-1">
                            {cell === null || cell === undefined ? "" : String(cell)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
