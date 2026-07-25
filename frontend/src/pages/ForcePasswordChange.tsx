import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { mutate, type Me } from "../lib/api";
import { useAuth } from "../lib/auth";

const INPUT =
  "mb-4 w-full rounded-lg border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus-visible:ring-2 focus-visible:ring-teal";

/** Used both for the forced first-login change and voluntary changes from the
 *  account menu. */
export function ForcePasswordChange() {
  const { me, loading, setMe } = useAuth();
  const navigate = useNavigate();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!loading && !me) return <Navigate to="/login" replace />;
  const forced = !!me?.must_change_password;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (next !== confirm) {
      setError("New passwords do not match");
      return;
    }
    if (next.length < 12) {
      setError("Password must be at least 12 characters");
      return;
    }
    setSubmitting(true);
    try {
      const updated = await mutate<Me>("/auth/change-password", "POST", {
        current_password: current,
        new_password: next,
      });
      setMe(updated);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change password");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <form
        onSubmit={onSubmit}
        className="w-full max-w-sm rounded-[var(--radius-card)] border border-border bg-surface p-6 shadow-lg shadow-black/20"
      >
        <h1 className="mb-1 text-lg font-semibold text-text">
          {forced ? "Set a new password" : "Change password"}
        </h1>
        <p className="mb-5 text-sm text-muted">
          {forced
            ? "Your account was created with a temporary password. Choose a new one to continue."
            : "Enter your current password and a new one (min 12 characters)."}
        </p>

        <label className="mb-1 block text-sm font-medium text-text">Current password</label>
        <input
          type="password"
          autoComplete="current-password"
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
          required
          className={INPUT}
        />
        <label className="mb-1 block text-sm font-medium text-text">New password</label>
        <input
          type="password"
          autoComplete="new-password"
          value={next}
          onChange={(e) => setNext(e.target.value)}
          required
          className={INPUT}
        />
        <label className="mb-1 block text-sm font-medium text-text">Confirm new password</label>
        <input
          type="password"
          autoComplete="new-password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          required
          className={INPUT}
        />

        {error && (
          <div className="mb-4 rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-400">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-lg bg-teal px-4 py-2 text-sm font-semibold text-bg transition-opacity hover:opacity-90 disabled:opacity-60"
        >
          {submitting ? "Saving…" : "Save password"}
        </button>
      </form>
    </div>
  );
}
