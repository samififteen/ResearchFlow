import type {
  AuthResponse,
  Claim,
  DashboardStats,
  MetaInfo,
  PaginatedSessions,
  Report,
  ReportVersion,
  ResearchSession,
  SessionSnapshot,
  ShareLink,
  Source,
  User,
  UserSettings,
  ProviderStatus,
  ActivityEvent,
  ResearchTask,
  Agent,
  SharedReportPayload,
} from "./types";

export const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

const TOKEN_KEY = "researchflow.token";
export const AUTH_CHANGED_EVENT = "researchflow:auth-changed";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) window.localStorage.setItem(TOKEN_KEY, token);
  else window.localStorage.removeItem(TOKEN_KEY);
  window.dispatchEvent(new Event(AUTH_CHANGED_EVENT));
}

export class ApiError extends Error {
  status: number;
  detail?: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

type RequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
  auth?: boolean;
};

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, signal, auth = true } = options;
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = auth ? getToken() : null;
  if (token) headers.Authorization = `Bearer ${token}`;

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
      cache: "no-store",
    });
  } catch (error) {
    if ((error as Error).name === "AbortError") throw error;
    throw new ApiError(
      `Cannot reach the ResearchFlow API at ${API_BASE}. Is the backend running?`,
      0,
    );
  }

  if (response.status === 204) return undefined as T;

  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : await response.text();

  if (!response.ok) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? (payload as { detail: unknown }).detail
        : payload;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((item) => (item as { msg?: string }).msg ?? "").join(", ")
          : `Request failed (${response.status})`;
    if (response.status === 401 && typeof window !== "undefined") {
      setToken(null);
    }
    throw new ApiError(message || `Request failed (${response.status})`, response.status, detail);
  }

  return payload as T;
}

async function download(path: string, fallbackName: string): Promise<void> {
  const token = getToken();
  const response = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new ApiError(
      (payload as { detail?: string } | null)?.detail || "Export failed.",
      response.status,
    );
  }
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") || "";
  const match = /filename="([^"]+)"/.exec(disposition);
  const filename = match?.[1] || fallbackName;
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  meta: () => request<MetaInfo>("/api/meta", { auth: false }),
  health: () => request<{ status: string; demo_mode: boolean }>("/health", { auth: false }),

  auth: {
    register: (body: { email: string; password: string; full_name: string }) =>
      request<AuthResponse>("/api/auth/register", { method: "POST", body, auth: false }),
    login: (body: { email: string; password: string }) =>
      request<AuthResponse>("/api/auth/login", { method: "POST", body, auth: false }),
    me: () => request<User>("/api/auth/me"),
    logout: () => request<{ message: string }>("/api/auth/logout", { method: "POST" }),
    forgotPassword: (email: string) =>
      request<{ message: string; detail?: { reset_token?: string; note?: string } | null }>(
        "/api/auth/forgot-password",
        { method: "POST", body: { email }, auth: false },
      ),
    resetPassword: (token: string, password: string) =>
      request<{ message: string }>("/api/auth/reset-password", {
        method: "POST",
        body: { token, password },
        auth: false,
      }),
    updateProfile: (full_name: string) =>
      request<User>("/api/auth/me", { method: "PATCH", body: { full_name } }),
    changePassword: (current_password: string, new_password: string) =>
      request<{ message: string }>("/api/auth/password", {
        method: "POST",
        body: { current_password, new_password },
      }),
  },

  research: {
    start: (body: {
      question: string;
      depth: string;
      agent_count: number;
      preferred_sources: string[];
      time_budget_seconds: number;
      llm_model?: string | null;
    }) => request<ResearchSession>("/api/research/start", { method: "POST", body }),
    list: (params: { q?: string; status?: string; page?: number; page_size?: number } = {}) => {
      const search = new URLSearchParams();
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
      });
      const query = search.toString();
      return request<PaginatedSessions>(`/api/research${query ? `?${query}` : ""}`);
    },
    get: (id: string) => request<SessionSnapshot>(`/api/research/${id}`),
    agents: (id: string) => request<{ session_id: string; agents: Agent[] }>(`/api/research/${id}/agents`),
    tasks: (id: string) => request<{ session_id: string; tasks: ResearchTask[] }>(`/api/research/${id}/tasks`),
    activity: (id: string, limit = 150) =>
      request<{ session_id: string; activity: ActivityEvent[] }>(`/api/research/${id}/activity?limit=${limit}`),
    sources: (id: string) => request<{ session_id: string; sources: Source[] }>(`/api/research/${id}/sources`),
    claims: (id: string, verdict?: string) =>
      request<{ session_id: string; claims: Claim[]; counts: Record<string, number> }>(
        `/api/research/${id}/claims${verdict && verdict !== "all" ? `?verdict=${verdict}` : ""}`,
      ),
    cancel: (id: string) => request<ResearchSession>(`/api/research/${id}/cancel`, { method: "POST" }),
    resume: (id: string) => request<ResearchSession>(`/api/research/${id}/resume`, { method: "POST" }),
    remove: (id: string) => request<void>(`/api/research/${id}`, { method: "DELETE" }),
    streamUrl: (id: string) => {
      const token = getToken() ?? "";
      return `${API_BASE}/api/research/${id}/stream?token=${encodeURIComponent(token)}`;
    },
  },

  reports: {
    get: (sessionId: string) => request<Report>(`/api/research/${sessionId}/report`),
    update: (reportId: string, body: { title?: string; content_md?: string; executive_summary?: string; change_note?: string }) =>
      request<Report>(`/api/reports/${reportId}`, { method: "PUT", body }),
    regenerate: (reportId: string, body: { section?: string | null; instructions?: string | null }) =>
      request<Report>(`/api/reports/${reportId}/regenerate`, { method: "POST", body }),
    versions: (reportId: string) =>
      request<{ report_id: string; versions: ReportVersion[] }>(`/api/reports/${reportId}/versions`),
    export: (reportId: string, format: "markdown" | "json" | "pdf") =>
      download(`/api/reports/${reportId}/export?format=${format}`, `research-report.${format === "markdown" ? "md" : format}`),
    share: (reportId: string, access: "link" | "private") =>
      request<ShareLink>(`/api/reports/${reportId}/share`, { method: "POST", body: { access } }),
    revokeShare: (reportId: string, shareId: string) =>
      request<{ message: string }>(`/api/reports/${reportId}/share/${shareId}`, { method: "DELETE" }),
    public: (token: string) =>
      request<SharedReportPayload>(`/api/share/${token}`, { auth: false }),
  },

  settings: {
    get: () => request<{ settings: UserSettings; providers: ProviderStatus }>("/api/settings"),
    update: (body: Partial<UserSettings>) =>
      request<{ settings: UserSettings; providers: ProviderStatus }>("/api/settings", {
        method: "PUT",
        body,
      }),
  },

  dashboard: {
    stats: () => request<DashboardStats>("/api/dashboard/stats"),
  },
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong.";
}
