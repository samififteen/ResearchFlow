"use client";

import { ArrowRight, Check } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { useAuth } from "@/components/providers/auth-provider";
import { InlineError, Spinner } from "@/components/ui";
import { errorMessage } from "@/lib/api";

export default function SignupPage() {
  const { signup, user, loading } = useAuth();
  const router = useRouter();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && user) router.replace("/dashboard");
  }, [loading, user, router]);

  const rules = useMemo(
    () => [
      { label: "At least 8 characters", ok: password.length >= 8 },
      { label: "Contains a letter and a number", ok: /[A-Za-z]/.test(password) && /\d/.test(password) },
    ],
    [password],
  );

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (!rules.every((rule) => rule.ok)) {
      setError("Please choose a password that meets both requirements.");
      return;
    }
    setSubmitting(true);
    try {
      await signup(email.trim(), password, fullName.trim() || "Researcher");
      router.replace("/dashboard");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">Create your workspace</h1>
      <p className="mt-2 text-sm text-muted">
        Sessions, sources and reports stay in your own account.
      </p>

      <form onSubmit={onSubmit} className="mt-8 space-y-4">
        {error && <InlineError message={error} />}
        <label className="block">
          <span className="label">Full name</span>
          <input
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            className="input"
            placeholder="Dr. Ada Lovelace"
            autoComplete="name"
          />
        </label>
        <label className="block">
          <span className="label">Email</span>
          <input
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="input"
            placeholder="you@lab.org"
            autoComplete="email"
          />
        </label>
        <label className="block">
          <span className="label">Password</span>
          <input
            type="password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="input"
            placeholder="••••••••"
            autoComplete="new-password"
          />
        </label>

        <ul className="space-y-1.5">
          {rules.map((rule) => (
            <li
              key={rule.label}
              className={`flex items-center gap-2 text-xs ${rule.ok ? "text-positive" : "text-muted"}`}
            >
              <Check className={`h-3.5 w-3.5 ${rule.ok ? "opacity-100" : "opacity-30"}`} />
              {rule.label}
            </li>
          ))}
        </ul>

        <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
          {submitting ? <Spinner /> : <>Create workspace <ArrowRight className="h-4 w-4" /></>}
        </button>
      </form>

      <p className="mt-6 text-sm text-muted">
        Already have an account?{" "}
        <Link href="/login" className="text-ink underline decoration-line-strong underline-offset-4 hover:text-ink">
          Sign in
        </Link>
      </p>
    </div>
  );
}
