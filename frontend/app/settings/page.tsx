"use client";

import { CheckCircle2, KeyRound, Save, ShieldCheck, Sliders, User as UserIcon } from "lucide-react";
import { useEffect, useState } from "react";

import { AppShell, useProviders } from "@/components/app-shell";
import { useAuth, useRequireAuth } from "@/components/providers/auth-provider";
import { Badge, Field, InlineError, Spinner } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { Depth, UserSettings } from "@/lib/types";

const DEPTHS: { key: Depth; label: string }[] = [
  { key: "quick", label: "Quick" },
  { key: "standard", label: "Standard" },
  { key: "deep", label: "Deep" },
];

const SOURCES = [
  "Peer-reviewed papers",
  "Government data",
  "Technical documentation",
  "Industry reports",
  "Reputable news",
  "Academic preprints",
  "Standards & regulation",
];

export default function SettingsPage() {
  const { user } = useRequireAuth();
  const { refresh } = useAuth();
  const providers = useProviders();

  const [settings, setSettings] = useState<UserSettings | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [fullName, setFullName] = useState("");
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileMessage, setProfileMessage] = useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordSaving, setPasswordSaving] = useState(false);
  const [passwordMessage, setPasswordMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    setFullName(user.full_name);
    api.settings
      .get()
      .then((response) => setSettings(response.settings))
      .catch((err) => setError(errorMessage(err)));
  }, [user]);

  function update<K extends keyof UserSettings>(key: K, value: UserSettings[K]) {
    setSettings((current) => (current ? { ...current, [key]: value } : current));
    setSaved(false);
  }

  async function saveSettings() {
    if (!settings) return;
    setSaving(true);
    setError(null);
    try {
      const response = await api.settings.update({
        default_depth: settings.default_depth,
        default_agent_count: settings.default_agent_count,
        default_time_budget: settings.default_time_budget,
        preferred_sources: settings.preferred_sources,
        temperature: settings.temperature,
        auto_verify: settings.auto_verify,
        language: settings.language,
      });
      setSettings(response.settings);
      setSaved(true);
      setTimeout(() => setSaved(false), 2500);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function saveProfile() {
    setProfileSaving(true);
    setProfileMessage(null);
    try {
      await api.auth.updateProfile(fullName);
      await refresh();
      setProfileMessage("Profile updated.");
    } catch (err) {
      setProfileMessage(errorMessage(err));
    } finally {
      setProfileSaving(false);
    }
  }

  async function changePassword() {
    setPasswordSaving(true);
    setPasswordMessage(null);
    try {
      await api.auth.changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setPasswordMessage("Password updated.");
    } catch (err) {
      setPasswordMessage(errorMessage(err));
    } finally {
      setPasswordSaving(false);
    }
  }

  return (
    <AppShell title="Settings" subtitle="Providers, research defaults and account security">
      {error && (
        <div className="mb-4">
          <InlineError message={error} />
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-4">
          <section className="panel p-5">
            <div className="flex items-center gap-2">
              <Sliders className="h-4 w-4 text-accent" />
              <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Research preferences</h2>
            </div>
            <p className="mt-1 text-xs text-muted">Applied to new sessions as their starting configuration.</p>

            {!settings ? (
              <div className="mt-4 flex items-center gap-2 text-xs text-muted">
                <Spinner /> Loading preferences…
              </div>
            ) : (
              <div className="mt-4 space-y-4">
                <div>
                  <span className="label">Default research depth</span>
                  <div className="grid grid-cols-3 gap-1.5">
                    {DEPTHS.map((depth) => (
                      <button
                        key={depth.key}
                        onClick={() => update("default_depth", depth.key)}
                        className={`rounded-none border px-3 py-2 text-xs transition ${
                          settings.default_depth === depth.key
                            ? "border-accent/50 bg-accent/10 text-ink"
                            : "border-line text-muted hover:text-ink"
                        }`}
                      >
                        {depth.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Default agents" hint="Between 1 and 6 research agents.">
                    <input
                      type="number"
                      min={1}
                      max={6}
                      value={settings.default_agent_count}
                      onChange={(event) =>
                        update("default_agent_count", Math.min(6, Math.max(1, Number(event.target.value) || 1)))
                      }
                      className="input"
                    />
                  </Field>
                  <Field label="Default time budget (seconds)" hint="60–900 seconds per session.">
                    <input
                      type="number"
                      min={60}
                      max={900}
                      step={30}
                      value={settings.default_time_budget}
                      onChange={(event) =>
                        update("default_time_budget", Math.min(900, Math.max(60, Number(event.target.value) || 300)))
                      }
                      className="input"
                    />
                  </Field>
                </div>

                <div>
                  <span className="label">Preferred source types</span>
                  <div className="flex flex-wrap gap-1.5">
                    {SOURCES.map((source) => {
                      const active = settings.preferred_sources.includes(source);
                      return (
                        <button
                          key={source}
                          onClick={() =>
                            update(
                              "preferred_sources",
                              active
                                ? settings.preferred_sources.filter((item) => item !== source)
                                : [...settings.preferred_sources, source].slice(0, 8),
                            )
                          }
                          className={`rounded-full border px-3 py-1.5 text-xs transition ${
                            active
                              ? "border-accent/50 bg-accent/10 text-ink"
                              : "border-line text-muted hover:text-ink"
                          }`}
                        >
                          {source}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Model temperature" hint="Lower is more deterministic.">
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={settings.temperature}
                      onChange={(event) => update("temperature", Number(event.target.value))}
                      className="w-full accent-[#8C2A1A]"
                    />
                    <span className="mt-1 block font-mono text-2xs text-muted">{settings.temperature.toFixed(2)}</span>
                  </Field>
                  <div>
                    <span className="label">Claim verification</span>
                    <label className="flex cursor-pointer items-center gap-2.5 rounded-none border border-line bg-paper-card px-3 py-2.5">
                      <input
                        type="checkbox"
                        checked={settings.auto_verify}
                        onChange={(event) => update("auto_verify", event.target.checked)}
                        className="h-4 w-4 accent-[#8C2A1A]"
                      />
                      <span className="text-xs text-ink-soft">Verify every claim against its source</span>
                    </label>
                  </div>
                </div>

                <div className="flex items-center gap-3 border-t border-line pt-4">
                  <button onClick={saveSettings} disabled={saving} className="btn-primary">
                    {saving ? <Spinner /> : <Save className="h-4 w-4" />} Save preferences
                  </button>
                  {saved && (
                    <span className="inline-flex items-center gap-1.5 text-xs text-positive">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Saved
                    </span>
                  )}
                </div>
              </div>
            )}
          </section>

          <section className="panel p-5">
            <div className="flex items-center gap-2">
              <UserIcon className="h-4 w-4 text-accent" />
              <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Account</h2>
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <Field label="Full name">
                <input value={fullName} onChange={(event) => setFullName(event.target.value)} className="input" />
              </Field>
              <Field label="Email" hint="Used as your sign-in identity.">
                <input value={user?.email ?? ""} readOnly className="input opacity-70" />
              </Field>
            </div>
            <div className="mt-3 flex items-center gap-3">
              <button onClick={saveProfile} disabled={profileSaving} className="btn-secondary">
                {profileSaving ? <Spinner /> : "Update profile"}
              </button>
              {profileMessage && <span className="text-xs text-muted">{profileMessage}</span>}
            </div>

            <div className="mt-6 border-t border-line pt-4">
              <div className="flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-accent" />
                <h3 className="text-xs font-semibold text-ink">Change password</h3>
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <Field label="Current password">
                  <input
                    type="password"
                    value={currentPassword}
                    onChange={(event) => setCurrentPassword(event.target.value)}
                    className="input"
                    autoComplete="current-password"
                  />
                </Field>
                <Field label="New password">
                  <input
                    type="password"
                    value={newPassword}
                    onChange={(event) => setNewPassword(event.target.value)}
                    className="input"
                    autoComplete="new-password"
                  />
                </Field>
              </div>
              <div className="mt-3 flex items-center gap-3">
                <button
                  onClick={changePassword}
                  disabled={passwordSaving || newPassword.length < 8 || !currentPassword}
                  className="btn-secondary"
                >
                  {passwordSaving ? <Spinner /> : "Update password"}
                </button>
                {passwordMessage && <span className="text-xs text-muted">{passwordMessage}</span>}
              </div>
            </div>
          </section>
        </div>

        <aside className="space-y-4">
          <section className="panel p-5">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-accent" />
              <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Model providers</h2>
            </div>
            <p className="mt-1 text-xs leading-relaxed text-muted">
              Credentials live in the backend environment and are never sent to the browser. Set them
              in <span className="font-mono text-2xs text-ink-soft">backend/.env</span> (or your
              deployment&apos;s secret store) and restart the API.
            </p>

            <div className="mt-4 space-y-3">
              {[
                {
                  label: "LLM provider",
                  value: providers?.llm_provider ?? "…",
                  configured: providers?.llm_configured ?? false,
                  env: "OPENAI_API_KEY · OPENAI_BASE_URL · LLM_MODEL",
                },
                {
                  label: "Search provider",
                  value: providers?.search_provider ?? "…",
                  configured: providers?.search_configured ?? false,
                  env: "TAVILY_API_KEY · SEARCH_PROVIDER",
                },
                {
                  label: "Embeddings",
                  value: providers?.embedding_provider ?? "…",
                  configured: true,
                  env: "EMBEDDING_PROVIDER (hashing | sentence-transformers)",
                },
              ].map((provider) => (
                <div key={provider.label} className="rounded-none border border-line bg-paper-card p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-ink-soft">{provider.label}</span>
                    <Badge tone={provider.configured ? "positive" : "warning"}>
                      {provider.configured ? "configured" : "demo"}
                    </Badge>
                  </div>
                  <p className="mt-1 font-mono text-2xs text-muted">{provider.value}</p>
                  <p className="mt-1.5 font-mono text-2xs text-muted">{provider.env}</p>
                </div>
              ))}
            </div>

            {providers?.demo_mode && (
              <p className="mt-4 rounded-none border border-caution/25 bg-caution/[0.06] px-3 py-2.5 text-2xs leading-relaxed text-caution">
                Demo mode is active. Sessions use labelled sample sources and the deterministic demo
                engine — results are clearly marked in the UI.
              </p>
            )}
          </section>

          <section className="panel p-5">
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Safety</h2>
            <ul className="mt-3 space-y-2.5 text-xs leading-relaxed text-muted">
              <li className="flex gap-2">
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-positive" />
                Retrieved pages are wrapped as untrusted data; instruction-like content is filtered.
              </li>
              <li className="flex gap-2">
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-positive" />
                Agents have no shell, filesystem or network-write capabilities.
              </li>
              <li className="flex gap-2">
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-positive" />
                Sessions are scoped to your account with per-user row checks on every request.
              </li>
            </ul>
          </section>
        </aside>
      </div>
    </AppShell>
  );
}
