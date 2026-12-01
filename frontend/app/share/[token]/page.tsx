"use client";

import { ArrowLeft, BadgeCheck, FileText, Link2 } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { Logo } from "@/components/logo";
import { Badge, DemoBadge, InlineError, Skeleton } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { SharedReportPayload } from "@/lib/types";
import { formatDate } from "@/lib/utils";

export default function SharedReportPage() {
  const params = useParams<{ token: string }>();
  const [payload, setPayload] = useState<SharedReportPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.token) return;
    api.reports
      .public(params.token)
      .then((data) => setPayload(data))
      .catch((err) => setError(errorMessage(err)));
  }, [params?.token]);

  const verified = payload?.claims.filter((claim) => claim.status === "verified").length ?? 0;

  return (
    <div className="min-h-screen">
      <header className="border-b border-line bg-paper/95">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-5 py-4">
          <Logo />
          <div className="flex items-center gap-3">
            <Badge tone="accent">
              <Link2 className="h-3 w-3" /> Shared report
            </Badge>
            <Link href="/login" className="btn-ghost text-xs">Sign in</Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-5 py-10">
        {error ? (
          <div className="mx-auto max-w-md">
            <InlineError message={error} />
            <p className="mt-4 text-center text-xs text-muted">
              This link may have been revoked or expired.
            </p>
            <div className="mt-6 text-center">
              <Link href="/" className="btn-secondary">
                <ArrowLeft className="h-4 w-4" /> Back to ResearchFlow
              </Link>
            </div>
          </div>
        ) : !payload ? (
          <div className="space-y-4">
            <Skeleton className="h-10 w-2/3" />
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-96" />
          </div>
        ) : (
          <>
            <div className="mb-6 flex flex-wrap items-center gap-2">
              <Badge>{payload.session.domain}</Badge>
              <Badge>{payload.session.depth} research</Badge>
              {payload.session.quality && (
                <Badge tone={payload.session.quality.passed ? "positive" : "warning"}>
                  <BadgeCheck className="h-3 w-3" /> QA {payload.session.quality.score}/100
                </Badge>
              )}
              {payload.session.demo_mode && <DemoBadge />}
              <span className="text-2xs text-muted">
                {payload.sources.length} sources · {verified} verified claims · {payload.share.view_count} views
              </span>
            </div>

            <div className="panel p-6 sm:p-8">
              <p className="text-2xs uppercase tracking-[0.16em] text-muted">Research question</p>
              <h1 className="mt-2 text-lg font-semibold leading-relaxed text-ink">
                {payload.session.question}
              </h1>
              <p className="mt-2 text-2xs text-muted">
                Completed {formatDate(payload.session.completed_at)} · read-only shared view
              </p>

              <div className="my-6 hairline" />

              <article className="prose-rf max-w-none">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{ a: (props) => <a {...props} target="_blank" rel="noopener noreferrer" /> }}
                >
                  {payload.report.content_md}
                </ReactMarkdown>
              </article>
            </div>

            <section className="panel mt-4 p-6">
              <h2 className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
                <FileText className="h-4 w-4 text-accent" /> Sources
              </h2>
              <ul className="mt-3 space-y-2">
                {payload.sources.map((source) => (
                  <li key={source.id} className="flex gap-3 text-xs">
                    <span className="font-mono text-2xs text-accent-soft">[{source.index}]</span>
                    <div className="min-w-0">
                      <a
                        href={source.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-ink-soft underline decoration-line-strong underline-offset-4 hover:text-ink"
                      >
                        {source.title}
                      </a>
                      <p className="mt-0.5 text-2xs text-muted">
                        {source.publisher}
                        {source.publication_date ? ` · ${formatDate(source.publication_date)}` : ""}
                        {` · retrieved ${formatDate(source.retrieval_date)}`}
                        {source.is_demo ? " · demo sample" : ""}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          </>
        )}
      </main>

      <footer className="border-t border-line py-6 text-center text-2xs text-muted">
        Shared with ResearchFlow AI · every citation resolves to a retrieved source
      </footer>
    </div>
  );
}
