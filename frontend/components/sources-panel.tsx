"use client";

import { CalendarDays, ExternalLink, Filter, Search } from "lucide-react";
import { useMemo, useState } from "react";

import { Badge, DemoBadge, EmptyState } from "@/components/ui";
import type { Source } from "@/lib/types";
import { cn, formatDate, hostOf, truncate } from "@/lib/utils";

export function SourcesPanel({ sources }: { sources: Source[] }) {
  const [query, setQuery] = useState("");
  const [agentFilter, setAgentFilter] = useState("all");
  const [sort, setSort] = useState<"relevance" | "recent">("relevance");

  const agents = useMemo(() => {
    const unique = new Map<string, string>();
    sources.forEach((source) => {
      if (source.agent_name) unique.set(source.agent_name, source.agent_name);
    });
    return Array.from(unique.keys());
  }, [sources]);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    return [...sources]
      .filter((source) => {
        const matchesQuery =
          !term ||
          source.title.toLowerCase().includes(term) ||
          source.publisher.toLowerCase().includes(term) ||
          source.url.toLowerCase().includes(term) ||
          source.snippet.toLowerCase().includes(term);
        const matchesAgent = agentFilter === "all" || source.agent_name === agentFilter;
        return matchesQuery && matchesAgent;
      })
      .sort((a, b) =>
        sort === "relevance" ? b.relevance_score - a.relevance_score : (b.index ?? 0) - (a.index ?? 0),
      );
  }, [sources, query, agentFilter, sort]);

  const demoCount = sources.filter((source) => source.is_demo).length;

  return (
    <div className="panel overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
        <div>
          <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Sources explorer</h2>
          <p className="mt-0.5 text-xs text-muted">
            {sources.length} retrieved sources
            {demoCount > 0 && ` · ${demoCount} labelled demo`}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search sources…"
              className="input h-9 w-48 pl-8 text-xs"
            />
          </div>
          <div className="relative">
            <Filter className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
            <select
              value={agentFilter}
              onChange={(event) => setAgentFilter(event.target.value)}
              className="input h-9 appearance-none pl-8 pr-6 text-xs"
              aria-label="Filter by research agent"
            >
              <option value="all">All agents</option>
              {agents.map((agent) => (
                <option key={agent} value={agent}>
                  {agent}
                </option>
              ))}
            </select>
          </div>
          <select
            value={sort}
            onChange={(event) => setSort(event.target.value as "relevance" | "recent")}
            className="input h-9 w-28 text-xs"
            aria-label="Sort sources"
          >
            <option value="relevance">Relevance</option>
            <option value="recent">Retrieved</option>
          </select>
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="p-5">
          <EmptyState
            icon={<Search className="h-5 w-5" />}
            title={sources.length ? "No sources match those filters" : "No sources yet"}
            description={
              sources.length
                ? "Try clearing the search term or choosing a different agent."
                : "Sources appear here as research agents retrieve them."
            }
          />
        </div>
      ) : (
        <ul className="divide-y divide-line/70">
          {filtered.map((source) => (
            <li key={source.id} className="px-5 py-4 transition hover:bg-paper-card">
              <div className="flex items-start gap-3">
                <span className="mt-0.5 grid h-7 min-w-9 place-items-center rounded-md border border-line bg-paper-card px-1.5 font-mono text-2xs text-accent-soft">
                  [{source.index}]
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <a
                      href={source.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="group inline-flex min-w-0 items-start gap-1.5 text-sm font-medium text-ink hover:text-ink"
                    >
                      <span className="line-clamp-2">{source.title}</span>
                      <ExternalLink className="mt-0.5 h-3 w-3 shrink-0 text-muted group-hover:text-accent" />
                    </a>
                    <div className="flex shrink-0 items-center gap-1.5">
                      {source.is_demo && <DemoBadge />}
                      {source.claim_ids.length > 0 && (
                        <Badge tone="accent">{source.claim_ids.length} claims</Badge>
                      )}
                    </div>
                  </div>

                  <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-2xs text-muted">
                    <span className="font-mono text-muted">{hostOf(source.url)}</span>
                    {source.publication_date && (
                      <span className="inline-flex items-center gap-1">
                        <CalendarDays className="h-3 w-3" /> {formatDate(source.publication_date)}
                      </span>
                    )}
                    <span>retrieved {formatDate(source.retrieval_date)}</span>
                    {source.agent_name && (
                      <span>
                        found by <span className="text-ink-soft">{source.agent_name}</span>
                      </span>
                    )}
                    {source.task_title && (
                      <span className={cn("truncate", "max-w-[260px]")}>{source.task_title}</span>
                    )}
                  </div>

                  {source.snippet && (
                    <p className="mt-2 text-xs leading-relaxed text-muted">
                      {truncate(source.snippet, 280)}
                    </p>
                  )}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
