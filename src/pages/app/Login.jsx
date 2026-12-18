import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import BrandMark from "../../components/BrandMark";
import { ROLE_HOME } from "../../components/app/AppShell";
import { inputClass, labelClass, ErrorBanner, Spinner } from "../../components/app/ui";
import { api, getToken, setToken } from "../../lib/api";
import { errorText } from "../../lib/format";

export default function Login() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!getToken()) return;
    let active = true;
    api("/auth/me")
      .then((me) => {
        if (active) navigate(ROLE_HOME[me.role] || "/", { replace: true });
      })
      .catch(() => {
        setToken(null);
      });
    return () => {
      active = false;
    };
  }, [navigate]);

  async function onSubmit(event) {
    event.preventDefault();
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      const data = await api("/auth/login", {
        method: "POST",
        body: { email: email.trim(), password },
        token: null,
      });
      setToken(data.token);
      navigate(ROLE_HOME[data.role] || "/", { replace: true });
    } catch (err) {
      setError(errorText(err) || "Sign in failed");
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#f5f7fa] px-4 py-10 font-sans text-slate-800">
      <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-7 shadow-[0_1px_2px_rgba(15,23,42,0.04)] sm:p-8">
        <div className="flex items-center gap-2.5">
          <BrandMark className="h-9 w-9" />
          <span className="text-sm font-black uppercase tracking-wider text-slate-950">ClassPulse</span>
        </div>
        <h1 className="mt-6 text-2xl font-black tracking-tight text-slate-950">Sign in</h1>

        <form onSubmit={onSubmit} className="mt-6 space-y-4" noValidate>
          {error && <ErrorBanner message={error} />}
          <div>
            <label htmlFor="email" className={labelClass}>
              Email
            </label>
            <input
              id="email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={inputClass}
              placeholder="you@school.example"
            />
          </div>
          <div>
            <label htmlFor="password" className={labelClass}>
              Password
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={inputClass}
              placeholder="Your password"
            />
          </div>
          <button type="submit" disabled={busy} className="btn-primary w-full justify-center py-2.5 font-bold">
            {busy ? (
              <>
                <Spinner /> Signing in…
              </>
            ) : (
              "Sign in"
            )}
          </button>
        </form>
      </div>
      <Link to="/" className="mt-5 text-xs font-bold text-slate-500 transition hover:text-slate-900">
        ← Back to home
      </Link>
    </div>
  );
}
