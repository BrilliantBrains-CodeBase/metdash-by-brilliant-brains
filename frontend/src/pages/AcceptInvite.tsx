import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { mutate, type Me } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Icon } from "../components/ui/Icon";

const INPUT =
  "mb-4 w-full rounded-lg border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus-visible:ring-2 focus-visible:ring-teal";

export function AcceptInvite() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const { setMe } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (password !== confirm) {
      setError("Passwords do not match");
      return;
    }
    if (password.length < 12) {
      setError("Password must be at least 12 characters");
      return;
    }
    setSubmitting(true);
    try {
      const me = await mutate<Me>("/auth/accept-invite", "POST", {
        token,
        name: name.trim(),
        password,
      });
      setMe(me);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not accept invitation");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center gap-3 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-gradient-to-br from-teal to-c2 text-bg">
            <Icon name="chart" size={24} />
          </div>
          <h1 className="text-xl font-semibold text-text">Accept your invitation</h1>
        </div>

        {!token ? (
          <div className="rounded-[var(--radius-card)] border border-red-500/40 bg-red-500/10 p-6 text-sm text-red-400">
            This invitation link is missing its token. Ask your administrator for
            a new invite.
          </div>
        ) : (
          <form
            onSubmit={onSubmit}
            className="rounded-[var(--radius-card)] border border-border bg-surface p-6 shadow-lg shadow-black/20"
          >
            <label className="mb-1 block text-sm font-medium text-text">Your name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              className={INPUT}
            />
            <label className="mb-1 block text-sm font-medium text-text">Password</label>
            <input
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className={INPUT}
            />
            <label className="mb-1 block text-sm font-medium text-text">Confirm password</label>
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
              {submitting ? "Creating account…" : "Create account"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
