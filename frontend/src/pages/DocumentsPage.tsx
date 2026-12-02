import { type DragEvent, type FormEvent, Fragment, useMemo, useState } from "react";
import { fetchExtractedDocument } from "../lib/api";
import type {
  DocumentRecord,
  DocumentType,
  ExtractedDocument,
} from "../types/procurement";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState, ErrorBanner } from "../components/ui/FeedbackStates";
import { DataTableWrapper, SelectInput, Tabs, TextInput } from "../components/ui/FormControls";
import { DocumentsIcon, ExternalEyeIcon, SearchIcon, UploadIcon } from "../components/ui/Icons";
import { StatusBadge } from "../components/ui/StatusBadge";

interface DocumentsPageProps {
  projectId: string;
  documents: DocumentRecord[];
  uploading: boolean;
  loadingSample: boolean;
  loadingSampleSchedule: boolean;
  uploadMessage: string | null;
  uploadError: string | null;
  onUploadDocument: (params: {
    file: File;
    documentType: DocumentType;
    vendorId: string;
  }) => Promise<void>;
  onLoadSamplePackage: () => Promise<void>;
  onLoadSampleSchedule: () => Promise<void>;
}

const DOC_ROLES: { value: DocumentType; label: string }[] = [
  { value: "RFQ", label: "RFQ Baseline (.pdf / .xlsx)" },
  { value: "VENDOR_QUOTATION", label: "Vendor Quotation (.pdf / .xlsx / .csv)" },
  { value: "TECHNICAL_SUBMITTAL", label: "Vendor Technical Submittal (.pdf / .xlsx)" },
  { value: "PROJECT_SCHEDULE", label: "Project Schedule (.xlsx / .csv / .json)" },
  { value: "ADDENDUM", label: "Clarification / Addendum (.pdf / .xlsx)" },
  { value: "OTHER", label: "Other Procurement Document" },
];

const ALLOWED_EXT = [".pdf", ".xlsx", ".csv", ".json"];

export function DocumentsPage({
  projectId,
  documents,
  uploading,
  loadingSample,
  loadingSampleSchedule,
  uploadMessage,
  uploadError,
  onUploadDocument,
  onLoadSamplePackage,
  onLoadSampleSchedule,
}: DocumentsPageProps) {
  const [docType, setDocType] = useState<DocumentType>("VENDOR_QUOTATION");
  const [vendorId, setVendorId] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [localValidationError, setLocalValidationError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<string>("ALL");
  const [versionScope, setVersionScope] = useState<"ALL" | "ACTIVE">("ALL");
  const [expandedMetaId, setExpandedMetaId] = useState<string | null>(null);

  const [previewDoc, setPreviewDoc] = useState<DocumentRecord | null>(null);
  const [previewExtracted, setPreviewExtracted] = useState<ExtractedDocument | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewPageIdx, setPreviewPageIdx] = useState(0);

  function validateAndPickFile(file: File | null) {
    setLocalValidationError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const lower = file.name.toLowerCase();
    if (!ALLOWED_EXT.some((ext) => lower.endsWith(ext))) {
      setLocalValidationError(
        `Unsupported file extension for "${file.name}". Allowed: .pdf, .xlsx, .csv, .json.`
      );
      setSelectedFile(null);
      return;
    }
    if (file.size === 0) {
      setLocalValidationError("Cannot upload an empty file (0 bytes).");
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
    const f = e.dataTransfer.files?.[0] ?? null;
    validateAndPickFile(f);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!selectedFile) {
      setLocalValidationError("Select or drop a valid procurement document first.");
      return;
    }
    await onUploadDocument({
      file: selectedFile,
      documentType: docType,
      vendorId:
        docType === "RFQ" || docType === "PROJECT_SCHEDULE" ? "" : vendorId,
    });
    setSelectedFile(null);
    setVendorId("");
  }

  async function handlePreview(doc: DocumentRecord) {
    setPreviewDoc(doc);
    setPreviewPageIdx(0);
    setPreviewLoading(true);
    setPreviewError(null);
    try {
      const ext = await fetchExtractedDocument(doc.document_id);
      setPreviewExtracted(ext);
    } catch (err: unknown) {
      setPreviewError(
        err instanceof Error ? err.message : "Failed to load document preview."
      );
      setPreviewExtracted(null);
    } finally {
      setPreviewLoading(false);
    }
  }

  const filteredDocs = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return documents.filter((d) => {
      if (versionScope === "ACTIVE" && d.is_active_version === false) return false;
      if (roleFilter !== "ALL" && d.document_type !== roleFilter) return false;
      if (!q) return true;
      return (
        d.sanitized_filename.toLowerCase().includes(q) ||
        (d.vendor_name || "").toLowerCase().includes(q) ||
        (d.vendor_id || "").toLowerCase().includes(q) ||
        d.document_id.toLowerCase().includes(q)
      );
    });
  }, [documents, searchQuery, roleFilter, versionScope]);

  return (
    <div className="space-y-5">
      {/* Quick Dataset Bar + Drag & Drop Upload */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader
            eyebrow="Ingestion Pipeline"
            title="Upload Procurement Document"
            subtitle="Validates file signatures, extracts text & bounding boxes, and auto-links vendor IDs."
          />

          <form onSubmit={handleSubmit} className="mt-4 space-y-3">
            <SelectInput
              label="Document Role"
              value={docType}
              onChange={(e) => setDocType(e.target.value as DocumentType)}
            >
              {DOC_ROLES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </SelectInput>

            {docType !== "RFQ" && docType !== "PROJECT_SCHEDULE" && (
              <TextInput
                label="Vendor ID (Optional — auto-detected from document if blank)"
                value={vendorId}
                onChange={(e) => setVendorId(e.target.value)}
                placeholder="e.g. VND-001"
              />
            )}

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
              className={`rounded-xl border border-dashed p-5 text-center transition-colors ${
                dragActive
                  ? "border-amber-400 bg-amber-500/10"
                  : "border-slate-700/80 bg-[#090d16] hover:border-slate-600"
              }`}
            >
              <UploadIcon className="mx-auto h-6 w-6 text-amber-400" />
              <p className="mt-2 text-xs font-medium text-slate-200">
                {selectedFile
                  ? `${selectedFile.name} (${Math.max(1, Math.round(selectedFile.size / 1024))} KB)`
                  : "Drag and drop a file here, or browse below"}
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">
                PDF, XLSX, CSV, or JSON • Untrusted input sanitized before parsing
              </p>
              <label className="mt-3 inline-flex cursor-pointer items-center rounded-lg border border-slate-700 bg-[#151e30] px-3 py-1.5 text-xs font-medium text-amber-300 hover:bg-[#1b263d]">
                Choose File
                <input
                  type="file"
                  accept=".pdf,.xlsx,.csv,.json"
                  className="sr-only"
                  onChange={(e) => validateAndPickFile(e.target.files?.[0] ?? null)}
                />
              </label>
            </div>

            {uploading && (
              <div className="space-y-1 text-[11px] text-amber-300">
                <div>Uploading, hashing SHA-256, and extracting structure...</div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div className="h-full w-2/3 animate-pulse rounded-full bg-amber-400" />
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2 pt-1">
              <Button
                type="submit"
                variant="primary"
                size="sm"
                loading={uploading}
                disabled={!selectedFile}
                className="flex-1"
              >
                {uploading ? "Processing..." : "Ingest Document"}
              </Button>
            </div>
          </form>

          {(localValidationError || uploadError) && (
            <div className="mt-3">
              <ErrorBanner message={localValidationError || uploadError || ""} />
            </div>
          )}

          {uploadMessage && (
            <div className="mt-3 rounded-lg border border-emerald-500/30 bg-emerald-950/25 px-3 py-2 text-xs text-emerald-200">
              {uploadMessage}
            </div>
          )}

          <div className="mt-4 border-t border-slate-800/80 pt-3">
            <div className="mb-2 text-[11px] font-medium text-slate-400">
              Built-in Synthetic Switchgear Dataset
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                size="xs"
                loading={loadingSample}
                onClick={onLoadSamplePackage}
              >
                Load Sample Switchgear Data
              </Button>
              <Button
                variant="secondary"
                size="xs"
                loading={loadingSampleSchedule}
                onClick={onLoadSampleSchedule}
              >
                Load Sample Schedule (.xlsx)
              </Button>
            </div>
          </div>
        </Card>

        {/* Search, Filtering & Inventory Table */}
        <Card className="lg:col-span-7">
          <CardHeader
            eyebrow="Versioned Artifact Store"
            title={`Project Documents (${filteredDocs.length} of ${documents.length})`}
            subtitle={`Stored for package ${projectId}. Superseded versions trigger stale-analysis alerts automatically.`}
            actions={
              <Tabs
                value={versionScope}
                onChange={setVersionScope}
                options={[
                  { key: "ALL", label: "All Revisions", count: documents.length },
                  {
                    key: "ACTIVE",
                    label: "Active Only",
                    count: documents.filter((d) => d.is_active_version !== false).length,
                  },
                ]}
              />
            }
          />

          <div className="mt-4 flex flex-wrap items-center gap-2.5">
            <div className="relative min-w-[200px] flex-1">
              <SearchIcon className="pointer-events-none absolute top-2 left-2.5 h-3.5 w-3.5 text-slate-500" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search filename, vendor name, vendor ID..."
                className="h-8 w-full rounded-lg border border-slate-700/80 bg-[#090d16] pr-3 pl-8 text-xs text-slate-100 placeholder:text-slate-500 focus:border-amber-400 focus:outline-none"
              />
            </div>

            <select
              aria-label="Filter by document role"
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              className="h-8 rounded-lg border border-slate-700/80 bg-[#090d16] px-2.5 text-xs text-slate-200 focus:border-amber-400 focus:outline-none"
            >
              <option value="ALL">All Document Roles</option>
              {DOC_ROLES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.value}
                </option>
              ))}
            </select>
          </div>

          {filteredDocs.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                icon={<DocumentsIcon className="h-5 w-5" />}
                title="No matching documents"
                description={
                  documents.length === 0
                    ? "Upload procurement documents on the left or click Load Sample Switchgear Data."
                    : "Adjust your search filter or version toggle to inspect documents."
                }
              />
            </div>
          ) : (
            <DataTableWrapper className="mt-4">
              <table className="w-full min-w-[660px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 bg-[#0b101b] text-[11px] text-slate-400 uppercase">
                    <th className="px-3 py-2.5">Document &amp; Version</th>
                    <th className="px-3 py-2.5">Role</th>
                    <th className="px-3 py-2.5">Vendor Link</th>
                    <th className="px-3 py-2.5">Status</th>
                    <th className="px-3 py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {filteredDocs.map((doc) => {
                    const expanded = expandedMetaId === doc.document_id;
                    const isActive = doc.is_active_version !== false;
                    return (
                      <Fragment key={doc.document_id}>
                        <tr
                          className={`hover:bg-slate-800/30 ${
                            isActive ? "" : "opacity-60"
                          }`}
                        >
                          <td className="px-3 py-2.5 align-top">
                            <div className="font-medium text-white">
                              {doc.sanitized_filename}
                            </div>
                            <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px]">
                              <span className="font-mono text-slate-400">
                                v{doc.document_version ?? 1}
                              </span>
                              <StatusBadge
                                tone={isActive ? "emerald" : "slate"}
                                label={isActive ? "Active" : "Superseded"}
                              />
                              <span className="text-slate-500">
                                {doc.page_count ?? 0} pg/sheet
                              </span>
                            </div>
                          </td>

                          <td className="px-3 py-2.5 align-top">
                            <StatusBadge tone="amber" label={doc.document_type} />
                          </td>

                          <td className="px-3 py-2.5 align-top">
                            {doc.vendor_id || doc.vendor_name ? (
                              <div>
                                {doc.vendor_name && (
                                  <div className="font-medium text-slate-200">
                                    {doc.vendor_name}
                                  </div>
                                )}
                                {doc.vendor_id && (
                                  <div className="font-mono text-[11px] text-amber-300">
                                    {doc.vendor_id}
                                  </div>
                                )}
                              </div>
                            ) : doc.document_type === "RFQ" ||
                              doc.document_type === "PROJECT_SCHEDULE" ? (
                              <span className="text-[11px] text-slate-500">
                                Project Baseline
                              </span>
                            ) : (
                              <span className="text-[11px] text-rose-300">Unlinked</span>
                            )}
                          </td>

                          <td className="px-3 py-2.5 align-top">
                            <StatusBadge
                              dot
                              tone={
                                doc.extraction_status === "completed" ? "emerald" : "amber"
                              }
                              label={doc.extraction_status}
                            />
                            {doc.security_warnings.length > 0 && (
                              <div className="mt-1">
                                <StatusBadge
                                  tone="amber"
                                  label={`${doc.security_warnings.length} Security Notice`}
                                />
                              </div>
                            )}
                          </td>

                          <td className="px-3 py-2.5 text-right align-top">
                            <div className="inline-flex items-center gap-1.5">
                              <Button
                                variant="secondary"
                                size="xs"
                                icon={<ExternalEyeIcon className="h-3 w-3" />}
                                onClick={() => handlePreview(doc)}
                              >
                                Preview
                              </Button>
                              <Button
                                variant="ghost"
                                size="xs"
                                onClick={() =>
                                  setExpandedMetaId(expanded ? null : doc.document_id)
                                }
                              >
                                {expanded ? "Less" : "Metadata"}
                              </Button>
                            </div>
                          </td>
                        </tr>

                        {expanded && (
                          <tr key={`${doc.document_id}-meta`} className="bg-[#090d16]">
                            <td colSpan={5} className="px-4 py-3 text-[11px] text-slate-400">
                              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                                <div>
                                  <span className="text-slate-500">Document ID: </span>
                                  <span className="font-mono text-slate-200">
                                    {doc.document_id}
                                  </span>
                                </div>
                                <div>
                                  <span className="text-slate-500">SHA-256: </span>
                                  <span className="font-mono text-slate-200">
                                    {doc.sha256}
                                  </span>
                                </div>
                                <div>
                                  <span className="text-slate-500">Size / MIME: </span>
                                  <span className="font-mono text-slate-200">
                                    {doc.file_size_bytes.toLocaleString()} B ({doc.extension})
                                  </span>
                                </div>
                                <div>
                                  <span className="text-slate-500">Uploaded: </span>
                                  <span className="text-slate-200">
                                    {new Date(doc.uploaded_at).toLocaleString()}
                                  </span>
                                </div>
                                {doc.supersedes_document_id && (
                                  <div>
                                    <span className="text-slate-500">Supersedes: </span>
                                    <span className="font-mono text-amber-300">
                                      {doc.supersedes_document_id}
                                    </span>
                                  </div>
                                )}
                                {doc.security_warnings.length > 0 && (
                                  <div className="sm:col-span-3 text-amber-300">
                                    Security Notices: {doc.security_warnings.join(" | ")}
                                  </div>
                                )}
                              </div>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
            </DataTableWrapper>
          )}
        </Card>
      </div>

      {/* Extracted Document Preview Panel */}
      {previewDoc && (
        <Card>
          <CardHeader
            eyebrow="Extracted Document Preview"
            title={`${previewDoc.sanitized_filename} (v${previewDoc.document_version ?? 1})`}
            subtitle={`Document ID ${previewDoc.document_id} • Treated strictly as untrusted data`}
            actions={
              <Button variant="ghost" size="xs" onClick={() => setPreviewDoc(null)}>
                Close Preview
              </Button>
            }
          />

          {previewLoading ? (
            <div className="mt-4 py-6 text-center text-xs text-slate-400">
              Loading extracted structure...
            </div>
          ) : previewError ? (
            <div className="mt-4">
              <ErrorBanner message={previewError} />
            </div>
          ) : previewExtracted ? (
            <div className="mt-4 space-y-3">
              {previewExtracted.pages.length > 0 ? (
                <>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {previewExtracted.pages.map((p, idx) => (
                      <button
                        key={p.page_number}
                        type="button"
                        onClick={() => setPreviewPageIdx(idx)}
                        className={`rounded-md px-2.5 py-1 font-mono text-xs ${
                          previewPageIdx === idx
                            ? "bg-amber-500 font-semibold text-slate-950"
                            : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                        }`}
                      >
                        Page {p.page_number}
                      </button>
                    ))}
                  </div>
                  {(() => {
                    const pg =
                      previewExtracted.pages[previewPageIdx] ?? previewExtracted.pages[0];
                    if (!pg) return null;
                    return (
                      <pre className="max-h-96 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-800 bg-[#090d16] p-4 font-mono text-[11px] leading-relaxed text-slate-300">
                        {pg.full_text}
                      </pre>
                    );
                  })()}
                </>
              ) : (
                previewExtracted.spreadsheet_sheets.length > 0 && (
                  <>
                    <div className="flex flex-wrap items-center gap-1.5">
                      {previewExtracted.spreadsheet_sheets.map((sh, idx) => (
                        <button
                          key={sh.sheet_name}
                          type="button"
                          onClick={() => setPreviewPageIdx(idx)}
                          className={`rounded-md px-2.5 py-1 text-xs ${
                            previewPageIdx === idx
                              ? "bg-amber-500 font-semibold text-slate-950"
                              : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                          }`}
                        >
                          {sh.sheet_name}
                        </button>
                      ))}
                    </div>
                    {(() => {
                      const sh =
                        previewExtracted.spreadsheet_sheets[previewPageIdx] ??
                        previewExtracted.spreadsheet_sheets[0];
                      if (!sh) return null;
                      return (
                        <DataTableWrapper>
                          <table className="w-full border-collapse text-left font-mono text-[11px]">
                            <thead>
                              <tr className="border-b border-slate-800 bg-[#0b101b] text-slate-400">
                                {sh.headers.map((h, i) => (
                                  <th key={i} className="px-2.5 py-1.5">
                                    {h}
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-800/60">
                              {sh.rows.slice(0, 35).map((r, ri) => (
                                <tr key={ri}>
                                  {r.map((cell, ci) => (
                                    <td key={ci} className="px-2.5 py-1.5 text-slate-300">
                                      {cell === null || cell === undefined ? "" : String(cell)}
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </DataTableWrapper>
                      );
                    })()}
                  </>
                )
              )}
            </div>
          ) : null}
        </Card>
      )}
    </div>
  );
}
