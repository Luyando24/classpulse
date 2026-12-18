import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import BrandMark from "../BrandMark";
import { api, getToken, setToken } from "../../lib/api";
import { Loading } from "./ui";

export const ROLE_HOME = { teacher: "/teacher", student: "/student", admin: "/admin" };

export function useRequireRole(role) {
  const navigate = useNavigate();
  const [me, setMe] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    if (!getToken()) {
      navigate("/login", { replace: true });
      return;
    }
    api("/auth/me")
      .then((data) => {
        if (!active) return;
        if (data.role !== role) {
          navigate(ROLE_HOME[data.role] || "/login", { replace: true });
          return;
        }
        setMe(data);
      })
      .catch(() => {
        if (!active) return;
        setToken(null);
        navigate("/login", { replace: true });
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [role, navigate]);

  return { me, loading };
}

export default function AppShell({ roleLabel, user, children }) {
  const navigate = useNavigate();

  function logout() {
    setToken(null);
    navigate("/login", { replace: true });
  }

  return (
    <div className="min-h-screen bg-[#f5f7fa] font-sans text-slate-800">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-6xl items-center gap-3 px-4 sm:px-6">
          <Link to={ROLE_HOME[user?.role] || "/"} className="flex items-center gap-2.5">
            <BrandMark className="h-7 w-7" />
            <span className="text-sm font-black uppercase tracking-wider text-slate-950">ClassPulse</span>
            <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wider text-slate-500">
              {roleLabel}
            </span>
          </Link>
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden text-sm font-semibold text-slate-700 sm:block">{user?.display_name}</span>
            <button
              type="button"
              onClick={logout}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold text-slate-700 transition hover:bg-slate-50"
            >
              Log out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">{children}</main>
      <footer className="mx-auto max-w-6xl px-4 pb-6 sm:px-6">
        <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
          Decision support · Not decision making
        </p>
      </footer>
    </div>
  );
}

export function ShellGate({ loading, children }) {
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#f5f7fa] text-slate-500">
        <Loading />
      </div>
    );
  }
  return children;
}
