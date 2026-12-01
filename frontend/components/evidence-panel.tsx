"use client";

import { AlertTriangle, ArrowRightLeft, CircleDot, Quote, Scale } from "lucide-react";
import { useMemo, useState } from "react";

import { Badge, EmptyState, Progress, StatusPill } from "@/components/ui";
import type { Analysis, Claim } from "@/lib/types";
import { cn } from "@/lib/utils";

const FILTERS = [
  { key: "all", label: "All" },
  { key: "verified", label: "Verified" },
  { key: "partially_supported", label: "Partially supported" },
  { key: "unsupported", label: "Unsupported" },
  { key: "contradictory", label: "Contradictory" },
];

export function EvidencePanel({
  claims,
  counts,
}: {
  claims: Claim[];
  counts: Record<string, number>;
}) {
  const [filter, setFilter] = useState("all");

  const filtered = useMemo(
    () => (filter === "all" ? claims : claims.filter((claim) => claim.status === filter)),
    [claims, filter],
  );

  const total = claims.length || 1;

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { key: "verified", label: "Verified", tone: "positive" as const },
          { key: "partially_supported", label: "Partially supported", tone: "warning" as const },
          { key: "unsupported", label: "Unsupported", tone: "danger" as const },
          { key: "contradictory", label: "Contradictory", tone: "danger" as const },
        ].map((item) => {
          const count = counts[item.key] ?? 0;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => setFilter(filter === item.key ? "all" : item.key)}
              className={cn(
                "panel p-4 text-left transition hover:border-line-strong",
                filter === item.key && "border-accent/40 bg-accent/[0.04]",
              )}
            >
              <p className="text-2xs uppercase tracking-[0.14em] text-muted">{item.label}</p>
              <p className="mt-1 font-mono text-2xl font-semibold text-ink">{count}</p>
              <Progress
                value={(count / total) * 100}
                className="mt-2"
                tone={item.tone === "positive" ? "positive" : item.tone === "warning" ? "warning" : "danger"}
              />
            </button>
          );
        })}
      </div>

      <div className="panel overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
          <div>
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Claim verification</h2>
            <p className="mt-0.5 text-xs text-muted">
              Confidence reflects how strongly the cited passage supports the claim — it is an
              explained judgement, not a probability.
            </p>
          </div>
          <div className="flex flex-wrap gap-1">
            {FILTERS.map((item) => (
              <button
                key={item.key}
                type="button"
                onClick={() => setFilter(item.key)}
                className={cn(
                  "rounded-none border px-2.5 py-1.5 text-2xs transition",
                  filter === item.key
                    ? "border-accent/40 bg-accent/10 text-ink"
                    : "border-line text-muted hover:text-ink",
                )}
              >
                {item.label}
                {item.key !== "all" && ` · ${counts[item.key] ?? 0}`}
              </button>
            ))}
          </div>
        </div>

        {filtered.length === 0 ? (
          <div className="p-5">
            <EmptyState
              icon={<CircleDot className="h-5 w-5" />}
              title="No claims in this category"
              description="Verification results appear here as claims are processed."
            />
          </div>
        ) : (
          <ul className="divide-y divide-line/70">
            {filtered.map((claim) => (
              <li key={claim.id} className="px-5 py-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="max-w-3xl text-sm leading-relaxed text-ink">{claim.statement}</p>
                  <StatusPill status={claim.status} />
                </div>

                <div className="mt-2 flex flex-wrap items-center gap-2 text-2xs text-muted">
                  {claim.source_indexes.map((index) => (
                    <span key={index} className="chip font-mono text-2xs">
                      [{index}]
                    </span>
                  ))}
                  {claim.task_title && <span>{claim.task_title}</span>}
                  {claim.agent_name && (
                    <span>
                      · extracted by <span className="text-ink-soft">{claim.agent_name}</span>
                    </span>
                  )}
                  <span className="ml-auto inline-flex items-center gap-2">
                    <span className="h-1 w-16 overflow-hidden rounded-full bg-paper-card">
                      <span
                        className={cn(
                          "block h-full rounded-full",
                          claim.status === "verified"
                            ? "bg-positive"
                            : claim.status === "partially_supported"
                              ? "bg-caution"
                              : "bg-danger",
                        )}
                        style={{ width: `${Math.round(claim.confidence * 100)}%` }}
                      />
                    </span>
                    <span className="font-mono">{Math.round(claim.confidence * 100)}% support</span>
                  </span>
                </div>

                {claim.verification && (
                  <div className="mt-3 rounded-none border border-line/80 bg-paper-card px-3.5 py-3">
                    <p className="flex items-center gap-1.5 text-2xs uppercase tracking-[0.12em] text-muted">
                      <Quote className="h-3 w-3" /> Verification explanation
                    </p>
                    <p className="mt-1.5 text-xs leading-relaxed text-muted">
                      {claim.verification.explanation}
                    </p>
                    {claim.verification.contradicts.length > 0 && (
                      <p className="mt-2 flex items-center gap-1.5 text-2xs text-danger">
                        <AlertTriangle className="h-3 w-3" />
                        Conflicts with source{claim.verification.contradicts.length > 1 ? "s" : ""}{" "}
                        {claim.verification.contradicts.map((index) => `[${index}]`).join(" ")}
                      </p>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

export function AnalysisPanel({ analysis }: { analysis: Analysis | null }) {
  if (!analysis) {
    return (
      <div className="panel p-6">
        <EmptyState
          icon={<Scale className="h-5 w-5" />}
          title="Critical analysis not available yet"
          description="The analysis agent runs after verification and surfaces contradictions, bias and gaps."
        />
      </div>
    );
  }

  const sections = [
    {
      key: "contradictions",
      title: "Contradictions",
      icon: <ArrowRightLeft className="h-4 w-4 text-caution" />,
      empty: "No direct contradictions detected between retrieved sources.",
      items: (analysis.contradictions ?? []).map((item) => ({
        title: item.topic,
        body: (
          <>
            <p className="text-xs text-ink-soft">
              <span className="text-muted">A ·</span> {item.claim_a}
            </p>
            <p className="mt-1.5 text-xs text-ink-soft">
              <span className="text-muted">B ·</span> {item.claim_b}
            </p>
            <p className="mt-2 text-xs leading-relaxed text-muted">{item.assessment}</p>
            {item.source_indexes.length > 0 && (
              <div className="mt-2 flex gap-1">
                {item.source_indexes.map((index) => (
                  <span key={index} className="chip font-mono text-2xs">[{index}]</span>
                ))}
              </div>
            )}
          </>
        ),
      })),
    },
    {
      key: "gaps",
      title: "Research gaps",
      icon: <CircleDot className="h-4 w-4 text-accent" />,
      empty: "No specific gaps were flagged.",
      items: (analysis.gaps ?? []).map((item) => ({
        title: item.gap,
        body: <p className="text-xs leading-relaxed text-muted">{item.why_it_matters}</p>,
      })),
    },
    {
      key: "limitations",
      title: "Limitations",
      icon: <AlertTriangle className="h-4 w-4 text-caution" />,
      empty: "No limitations recorded.",
      items: (analysis.limitations ?? []).map((item) => ({
        title: item,
        body: null,
      })),
    },
    {
      key: "perspectives",
      title: "Competing perspectives",
      icon: <Scale className="h-4 w-4 text-accent-soft" />,
      empty: "No conflicting perspectives recorded.",
      items: (analysis.perspectives ?? []).map((item) => ({
        title: item.perspective,
        body: <p className="text-xs leading-relaxed text-muted">{item.summary}</p>,
      })),
    },
  ];

  return (
    <div className="space-y-4">
      {analysis.contradiction_summary && (
        <div className="panel p-5">
          <p className="text-2xs uppercase tracking-[0.14em] text-muted">Analyst summary</p>
          <p className="mt-1.5 text-sm leading-relaxed text-ink-soft">
            {analysis.contradiction_summary}
          </p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {sections.map((section) => (
          <section key={section.key} className="panel p-5">
            <div className="flex items-center gap-2">
              {section.icon}
              <h3 className="text-sm font-semibold text-ink">{section.title}</h3>
              <Badge className="ml-auto">{section.items.length}</Badge>
            </div>
            {section.items.length === 0 ? (
              <p className="mt-3 text-xs text-muted">{section.empty}</p>
            ) : (
              <ul className="mt-3 space-y-3">
                {section.items.map((item, index) => (
                  <li key={`${section.key}-${index}`} className="border-t border-line/60 pt-3 first:border-0 first:pt-0">
                    <p className="text-xs font-medium leading-relaxed text-ink">{item.title}</p>
                    {item.body && <div className="mt-1.5">{item.body}</div>}
                  </li>
                ))}
              </ul>
            )}
          </section>
        ))}
      </div>

      {(analysis.established?.length || analysis.speculative?.length) ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <section className="panel p-5">
            <h3 className="text-sm font-semibold text-positive">Established findings</h3>
            <ul className="mt-3 space-y-2">
              {(analysis.established ?? []).map((item, index) => (
                <li key={index} className="flex gap-2 text-xs leading-relaxed text-ink-soft">
                  <span className="text-positive">•</span> {item}
                </li>
              ))}
              {(analysis.established ?? []).length === 0 && (
                <li className="text-xs text-muted">None recorded.</li>
              )}
            </ul>
          </section>
          <section className="panel p-5">
            <h3 className="text-sm font-semibold text-caution">Speculative or single-source</h3>
            <ul className="mt-3 space-y-2">
              {(analysis.speculative ?? []).map((item, index) => (
                <li key={index} className="flex gap-2 text-xs leading-relaxed text-ink-soft">
                  <span className="text-caution">•</span> {item}
                </li>
              ))}
              {(analysis.speculative ?? []).length === 0 && (
                <li className="text-xs text-muted">None recorded.</li>
              )}
            </ul>
          </section>
        </div>
      ) : null}
    </div>
  );
}
