"use client";

import { ArrowLeft, ArrowRight, KeyRound } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { InlineError, Spinner } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [resetDone, setResetDone] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);

  async function requestReset(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const response = await api.auth.forgotPassword(email.trim());
      setMessage(response.message);
      if (response.detail?.reset_token) {
        setDevToken(response.detail.reset_token);
        setToken(response.detail.reset_token);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function submitReset(event: React.FormEvent) {
    event.preventDefault();
    setResetError(null);
    setResetting(true);
    try {
      await api.auth.resetPassword(token.trim(), password);
      setResetDone(true);
    } catch (err) {
      setResetError(errorMessage(err));
    } finally {
      setResetting(false);
    }
  }

  return (
    <div>
      <Link href="/login" className="inline-flex items-center gap-1.5 text-xs text-muted hover:text-ink">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to sign in
      </Link>
      <h1 className="mt-5 text-2xl font-semibold tracking-tight text-ink">Recover your account</h1>
      <p className="mt-2 text-sm text-muted">
        Enter your email and we&apos;ll create a single-use reset link valid for 30 minutes.
      </p>

      <form onSubmit={requestReset} className="mt-8 space-y-4">
        {error && <InlineError message={error} />}
        <label className="block">
          <span className="label">Email</span>
          <input
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="input"
            placeholder="you@lab.org"
          />
        </label>
        <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
          {submitting ? <Spinner /> : <>Send reset link <ArrowRight className="h-4 w-4" /></>}
        </button>
      </form>

      {message && (
        <div className="mt-5 rounded-none border border-positive/25 bg-positive/[0.07] px-4 py-3 text-sm text-positive">
          {message}
        </div>
      )}

      {devToken && (
        <div className="mt-4 rounded-none border border-caution/25 bg-caution/[0.06] p-4">
          <p className="flex items-center gap-2 text-xs font-medium text-caution">
            <KeyRound className="h-3.5 w-3.5" /> Development mode
          </p>
          <p className="mt-1.5 text-xs leading-relaxed text-muted">
            No email provider is configured, so the reset token is returned directly. In production
            this would be emailed.
          </p>
        </div>
      )}

      {resetDone ? (
        <div className="mt-5 rounded-none border border-line bg-paper-card px-4 py-4 text-sm text-ink-soft">
          Password updated.{" "}
          <Link href="/login" className="text-accent-soft underline underline-offset-4">
            Sign in
          </Link>
        </div>
      ) : (
        <form onSubmit={submitReset} className="mt-6 space-y-4 border-t border-line pt-6">
          <p className="text-xs uppercase tracking-[0.14em] text-muted">Have a reset token?</p>
          {resetError && <InlineError message={resetError} />}
          <label className="block">
            <span className="label">Reset token</span>
            <input
              required
              value={token}
              onChange={(event) => setToken(event.target.value)}
              className="input font-mono text-xs"
              placeholder="Paste the token from your email"
            />
          </label>
          <label className="block">
            <span className="label">New password</span>
            <input
              type="password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="input"
              placeholder="At least 8 characters with a number"
            />
          </label>
          <button type="submit" disabled={resetting} className="btn-secondary w-full">
            {resetting ? <Spinner /> : "Set new password"}
          </button>
        </form>
      )}
    </div>
  );
}
