"use client";

import {
  Download,
  FileJson,
  FileText,
  History as HistoryIcon,
  Link2,
  Loader2,
  Pencil,
  RefreshCw,
  Save,
  Share2,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { CopyButton, Modal } from "@/components/interactive";
import { Badge, EmptyState, InlineError, Spinner } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { Report, ReportVersion } from "@/lib/types";
import { formatDateTime } from "@/lib/utils";

const REGENERABLE = [
  "Executive Summary",
  "Introduction",
  "Research Objectives",
  "Methodology",
  "Detailed Findings",
  "Comparative Analysis",
  "Evidence and Verification",
  "Contradictions and Limitations",
  "Research Gaps",
  "Conclusion",
  "Future Research Directions",
];

export function ReportPanel({
  report,
  onReportChange,
  running,
}: {
  report: Report | null;
  onReportChange: (report: Report) => void;
  running: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [draftTitle, setDraftTitle] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const [shareOpen, setShareOpen] = useState(false);
  const [versionsOpen, setVersionsOpen] = useState(false);
  const [regenOpen, setRegenOpen] = useState(false);

  const [versions, setVersions] = useState<ReportVersion[] | null>(null);
  const [regenSection, setRegenSection] = useState(REGENERABLE[0]);
  const [regenInstructions, setRegenInstructions] = useState("");
  const [shareError, setShareError] = useState<string | null>(null);

  useEffect(() => {
    if (report && !editing) {
      setDraft(report.content_md);
      setDraftTitle(report.title);
    }
  }, [report, editing]);

  const handleExport = useCallback(
    async (format: "markdown" | "json" | "pdf") => {
      if (!report) return;
      setError(null);
      setBusy(format);
      try {
        await api.reports.export(report.id, format);
      } catch (err) {
        setError(errorMessage(err));
      } finally {
        setBusy(null);
      }
    },
    [report],
  );

  async function save() {
    if (!report) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await api.reports.update(report.id, {
        title: draftTitle,
        content_md: draft,
        change_note: "Manual edit in workspace",
      });
      onReportChange({ ...report, ...updated });
      setEditing(false);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function regenerate() {
    if (!report) return;
    setBusy("regenerate");
    setError(null);
    try {
      const updated = await api.reports.regenerate(report.id, {
        section: regenSection ? `## ${regenSection}` : null,
        instructions: regenInstructions || null,
      });
      onReportChange(updated);
      setRegenOpen(false);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  async function loadVersions() {
    if (!report) return;
    setVersionsOpen(true);
    setVersions(null);
    try {
      const response = await api.reports.versions(report.id);
      setVersions(response.versions);
    } catch (err) {
      setError(errorMessage(err));
      setVersions([]);
    }
  }

  async function createShare() {
    if (!report) return;
    setShareError(null);
    setBusy("share");
    try {
      const share = await api.reports.share(report.id, "link");
      onReportChange({ ...report, shares: [...(report.shares ?? []), share] });
    } catch (err) {
      setShareError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  async function revokeShare(shareId: string) {
    if (!report) return;
    setShareError(null);
    try {
      await api.reports.revokeShare(report.id, shareId);
      onReportChange({
        ...report,
        shares: (report.shares ?? []).filter((share) => share.id !== shareId),
      });
    } catch (err) {
      setShareError(errorMessage(err));
    }
  }

  if (!report) {
    return (
      <div className="panel p-6">
        <EmptyState
          icon={<FileText className="h-5 w-5" />}
          title={running ? "The report is being written" : "No report for this session yet"}
          description={
            running
              ? "The report agent writes only after verification and critical analysis complete. This panel updates automatically."
              : "Run the pipeline to completion, or resume a failed session, to generate a citation-grounded report."
          }
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="panel overflow-hidden">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4">
          <div className="min-w-0">
            {editing ? (
              <input
                value={draftTitle}
                onChange={(event) => setDraftTitle(event.target.value)}
                className="input w-full max-w-2xl text-base font-semibold"
              />
            ) : (
              <h2 className="truncate text-base font-semibold text-ink">{report.title}</h2>
            )}
            <div className="mt-1.5 flex flex-wrap items-center gap-2 text-2xs text-muted">
              <Badge tone="accent">v{report.version}</Badge>
              <span>{report.word_count.toLocaleString()} words</span>
              <span>·</span>
              <span>updated {formatDateTime(report.updated_at)}</span>
              {report.status === "edited" && <Badge tone="warning">Edited</Badge>}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {editing ? (
              <>
                <button onClick={save} disabled={saving} className="btn-primary h-9">
                  {saving ? <Spinner /> : <Save className="h-3.5 w-3.5" />} Save
                </button>
                <button
                  onClick={() => {
                    setEditing(false);
                    setDraft(report.content_md);
                    setDraftTitle(report.title);
                  }}
                  className="btn-ghost h-9"
                >
                  <X className="h-3.5 w-3.5" /> Cancel
                </button>
              </>
            ) : (
              <>
                <button onClick={() => setEditing(true)} className="btn-secondary h-9">
                  <Pencil className="h-3.5 w-3.5" /> Edit
                </button>
                <CopyButton value={report.content_md} label="Copy" className="h-9" />
                <button onClick={() => setRegenOpen(true)} className="btn-secondary h-9">
                  <RefreshCw className="h-3.5 w-3.5" /> Regenerate
                </button>
                <button onClick={() => setShareOpen(true)} className="btn-secondary h-9">
                  <Share2 className="h-3.5 w-3.5" /> Share
                </button>
                <button onClick={loadVersions} className="btn-ghost h-9">
                  <HistoryIcon className="h-3.5 w-3.5" /> Versions
                </button>
              </>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 border-b border-line px-5 py-2.5">
          <span className="mr-1 text-2xs uppercase tracking-[0.14em] text-muted">Export</span>
          <button onClick={() => handleExport("markdown")} className="btn-ghost h-8 px-2.5 text-xs" disabled={busy === "markdown"}>
            {busy === "markdown" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
            Markdown
          </button>
          <button onClick={() => handleExport("pdf")} className="btn-ghost h-8 px-2.5 text-xs" disabled={busy === "pdf"}>
            {busy === "pdf" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileText className="h-3.5 w-3.5" />}
            PDF
          </button>
          <button onClick={() => handleExport("json")} className="btn-ghost h-8 px-2.5 text-xs" disabled={busy === "json"}>
            {busy === "json" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileJson className="h-3.5 w-3.5" />}
            Structured JSON
          </button>
          {(report.shares?.length ?? 0) > 0 && (
            <Badge tone="positive" className="ml-auto">
              <Link2 className="h-3 w-3" /> {report.shares?.length} share link
              {(report.shares?.length ?? 0) > 1 ? "s" : ""}
            </Badge>
          )}
        </div>

        <div className="px-5 py-6 sm:px-8">
          {error && (
            <div className="mb-4">
              <InlineError message={error} />
            </div>
          )}
          {editing ? (
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              rows={28}
              spellCheck={false}
              className="input min-h-[60vh] resize-y font-mono text-xs leading-relaxed"
            />
          ) : (
            <article className="prose-rf max-w-none">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  a: (props) => (
                    <a {...props} target="_blank" rel="noopener noreferrer" />
                  ),
                }}
              >
                {report.content_md}
              </ReactMarkdown>
            </article>
          )}
        </div>
      </div>

      {/* share */}
      <Modal open={shareOpen} onClose={() => setShareOpen(false)} title="Share this report">
        <p className="text-sm text-muted">
          Anyone with a link can read this report and its evidence. Revoke a link at any time.
        </p>
        {shareError && (
          <div className="mt-3">
            <InlineError message={shareError} />
          </div>
        )}
        <div className="mt-4 space-y-2">
          {(report.shares ?? []).length === 0 && (
            <p className="rounded-none border border-dashed border-line px-3 py-3 text-xs text-muted">
              No active share links.
            </p>
          )}
          {(report.shares ?? []).map((share) => (
            <div key={share.id} className="flex items-center gap-2 rounded-none border border-line bg-paper-card px-3 py-2">
              <Link2 className="h-3.5 w-3.5 shrink-0 text-accent" />
              <input readOnly value={share.url} className="min-w-0 flex-1 bg-transparent font-mono text-2xs text-ink-soft" />
              <CopyButton value={share.url} label="Copy" className="h-8 px-2 text-2xs" />
              <button
                onClick={() => revokeShare(share.id)}
                className="btn-ghost h-8 px-2 text-2xs text-danger hover:bg-danger/10"
                aria-label="Revoke link"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
        <button onClick={createShare} disabled={busy === "share"} className="btn-primary mt-4 w-full">
          {busy === "share" ? <Spinner /> : <><Share2 className="h-3.5 w-3.5" /> Create read-only link</>}
        </button>
      </Modal>

      {/* versions */}
      <Modal open={versionsOpen} onClose={() => setVersionsOpen(false)} title="Report versions" width="max-w-2xl">
        {versions === null ? (
          <div className="flex items-center gap-2 py-6 text-sm text-muted">
            <Spinner /> Loading versions…
          </div>
        ) : versions.length === 0 ? (
          <p className="py-4 text-sm text-muted">No versions recorded.</p>
        ) : (
          <ul className="max-h-[60vh] space-y-2 overflow-y-auto pr-1">
            {versions.map((version) => (
              <li key={version.id} className="rounded-none border border-line bg-paper-card px-3.5 py-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge tone="accent">v{version.version}</Badge>
                    <Badge>{version.created_by}</Badge>
                  </div>
                  <span className="font-mono text-2xs text-muted">{formatDateTime(version.created_at)}</span>
                </div>
                <p className="mt-1.5 truncate text-xs text-ink-soft">{version.title}</p>
                <p className="mt-0.5 text-2xs text-muted">{version.change_note}</p>
              </li>
            ))}
          </ul>
        )}
      </Modal>

      {/* regenerate */}
      <Modal
        open={regenOpen}
        onClose={() => setRegenOpen(false)}
        title="Regenerate a section"
        footer={
          <>
            <button onClick={() => setRegenOpen(false)} className="btn-ghost">
              Cancel
            </button>
            <button onClick={regenerate} disabled={busy === "regenerate"} className="btn-primary">
              {busy === "regenerate" ? <Spinner /> : <><RefreshCw className="h-3.5 w-3.5" /> Regenerate</>}
            </button>
          </>
        }
      >
        <p className="text-sm text-muted">
          The agent rewrites this section from the verified claims and stores a new version. Citations
          outside the retrieved source list are stripped automatically.
        </p>
        <label className="mt-4 block">
          <span className="label">Section</span>
          <select
            value={regenSection}
            onChange={(event) => setRegenSection(event.target.value)}
            className="input"
          >
            {REGENERABLE.map((section) => (
              <option key={section} value={section}>
                {section}
              </option>
            ))}
          </select>
        </label>
        <label className="mt-3 block">
          <span className="label">Extra instructions (optional)</span>
          <textarea
            value={regenInstructions}
            onChange={(event) => setRegenInstructions(event.target.value)}
            rows={3}
            className="input resize-none"
            placeholder="e.g. Emphasise disagreement between sources"
          />
        </label>
      </Modal>
    </div>
  );
}
