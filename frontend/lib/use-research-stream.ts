"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import type { ActivityEvent, Claim, ResearchSession, SessionSnapshot, Source, StreamEvent } from "@/lib/types";

const TERMINAL = new Set(["completed", "failed", "cancelled"]);

/**
 * Subscribes to the server-sent event stream for a session.
 *
 * Live events patch the snapshot optimistically (session progress, activity,
 * new sources, verified claims) and a debounced refetch reconciles the full
 * state so nothing on screen is ever simulated.
 */
export function useResearchStream(sessionId: string | null) {
  const [snapshot, setSnapshot] = useState<SessionSnapshot | null>(null);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [streamClosed, setStreamClosed] = useState(false);

  const sourceRef = useRef<EventSource | null>(null);
  const refreshTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const mounted = useRef(true);

  const load = useCallback(
    async (id: string) => {
      const data = await api.research.get(id);
      if (mounted.current) {
        setSnapshot(data);
        setError(null);
      }
      return data;
    },
    [],
  );

  const scheduleRefresh = useCallback(
    (id: string) => {
      if (refreshTimer.current) clearTimeout(refreshTimer.current);
      refreshTimer.current = setTimeout(() => {
        void load(id).catch(() => undefined);
      }, 550);
    },
    [load],
  );

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      if (refreshTimer.current) clearTimeout(refreshTimer.current);
    };
  }, []);

  useEffect(() => {
    if (!sessionId) return;
    const activeId = sessionId;
    let disposed = false;

    setSnapshot(null);
    setError(null);
    setStreamClosed(false);

    if (!api.research.streamUrl) return;

    void load(activeId).catch((err: Error) => {
      if (!disposed) setError(err.message);
    });

    const eventSource = new EventSource(api.research.streamUrl(activeId));
    sourceRef.current = eventSource;

    eventSource.onopen = () => {
      if (!disposed) setConnected(true);
    };

    eventSource.onerror = () => {
      if (disposed) return;
      setConnected(false);
      // EventSource retries automatically; if the stream is closed after a
      // terminal state we simply stop listening.
      if (eventSource.readyState === EventSource.CLOSED) {
        setStreamClosed(true);
        void load(sessionId).catch(() => undefined);
      }
    };

    function handle(event: StreamEvent) {
      if (disposed) return;
      const { type, data } = event;

      if (type === "session_snapshot") {
        setSnapshot(data as unknown as SessionSnapshot);
        return;
      }

      if (type === "stream_end") {
        setStreamClosed(true);
        setConnected(false);
        eventSource.close();
        void load(activeId).catch(() => undefined);
        return;
      }

      if (type === "session_update") {
        setSnapshot((current) =>
          current
            ? {
                ...current,
                session: {
                  ...current.session,
                  ...(data as Partial<ResearchSession>),
                },
              }
            : current,
        );
        if (TERMINAL.has(String((data as { status?: string }).status))) {
          scheduleRefresh(activeId);
        }
      }

      const message = typeof data.message === "string" ? data.message : null;
      const eventAgentId = (data.agent_id as string | null) ?? null;
      const eventAgentName = (data.agent_name as string | null) ?? null;
      if (message) {
        const activity: ActivityEvent = {
          id: String(data.log_id ?? `${type}-${Date.now()}-${Math.random()}`),
          level: String(data.level ?? "info"),
          event_type: type,
          message,
          payload: (data.payload as Record<string, unknown>) ?? {},
          agent_id: eventAgentId,
          agent_name: eventAgentName,
          agent_role: (data.agent_role as string | null) ?? null,
          created_at: (data.created_at as string | null) ?? new Date().toISOString(),
        };
        setSnapshot((current) => {
          if (!current) return current;
          if (current.activity.some((entry) => entry.id === activity.id)) return current;
          return { ...current, activity: [...current.activity, activity].slice(-200) };
        });
      }

      if (type === "source_found") {
        const payload = data.payload as Record<string, unknown> | undefined;
        const sourceId = String(payload?.source_id ?? "");
        if (sourceId) {
          setSnapshot((current) => {
            if (!current || current.sources.some((source) => source.id === sourceId)) return current;
            const source: Source = {
              id: sourceId,
              index: Number(payload?.index ?? current.sources.length + 1),
              title: String(payload?.title ?? "Untitled source"),
              url: String(payload?.url ?? ""),
              publisher: String(payload?.publisher ?? ""),
              publication_date: (payload?.publication_date as string | null) ?? null,
              retrieval_date: new Date().toISOString().slice(0, 10),
              snippet: "",
              relevance_score: 0,
              is_demo: Boolean(payload?.is_demo),
              agent_id: eventAgentId,
              agent_name: eventAgentName,
              claim_ids: [],
              created_at: new Date().toISOString(),
            };
            return { ...current, sources: [...current.sources, source] };
          });
        }
      }

      if (type === "claim_verified") {
        setSnapshot((current) => {
          if (!current) return current;
          const claims: Claim[] = current.claims.map((claim) =>
            claim.id === data.claim_id
              ? {
                  ...claim,
                  status: data.verdict as Claim["status"],
                  confidence: Number(data.confidence ?? claim.confidence),
                  verification: {
                    verdict: String(data.verdict),
                    confidence: Number(data.confidence ?? 0),
                    explanation: String(data.explanation ?? ""),
                    supported_by: claim.verification?.supported_by ?? [],
                    contradicts: claim.verification?.contradicts ?? [],
                  },
                }
              : claim,
          );
          return { ...current, claims };
        });
      }

      scheduleRefresh(activeId);
    }

    const eventNames = [
      "session_snapshot",
      "session_update",
      "stream_end",
      "agent_started",
      "task_created",
      "task_completed",
      "plan_created",
      "source_found",
      "claim_extracted",
      "claim_verified",
      "verification_progress",
      "analysis_completed",
      "report_generated",
      "qa_completed",
      "revision_requested",
      "session_started",
      "session_completed",
      "session_cancelled",
      "activity",
      "warning",
      "error",
    ];

    const listeners = eventNames.map((name) => {
      const listener = (event: MessageEvent) => {
        try {
          const parsed = JSON.parse(event.data) as StreamEvent;
          handle(parsed);
        } catch {
          // Ignore malformed keep-alives.
        }
      };
      eventSource.addEventListener(name, listener as EventListener);
      return { name, listener };
    });

    return () => {
      disposed = true;
      listeners.forEach(({ name, listener }) =>
        eventSource.removeEventListener(name, listener as EventListener),
      );
      eventSource.close();
      sourceRef.current = null;
      setConnected(false);
    };
  }, [sessionId, load, scheduleRefresh]);

  const refresh = useCallback(async () => {
    if (sessionId) await load(sessionId);
  }, [sessionId, load]);

  return { snapshot, setSnapshot, connected, error, streamClosed, refresh };
}
