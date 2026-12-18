import { useCallback, useEffect, useState } from "react";
import AppShell, { ShellGate, useRequireRole } from "../../components/app/AppShell";
import AuditTab from "../../components/app/admin/AuditTab";
import CatalogTab from "../../components/app/admin/CatalogTab";
import UsersTab from "../../components/app/admin/UsersTab";
import { ErrorBanner, Loading, StatCard } from "../../components/app/ui";
import { api } from "../../lib/api";
import { errorText } from "../../lib/format";

const TABS = [
  { id: "users", label: "Users" },
  { id: "catalog", label: "Classes & subjects" },
  { id: "audit", label: "Audit log" },
];

export default function AdminApp() {
  const { me, loading: authLoading } = useRequireRole("admin");
  const [tab, setTab] = useState("users");
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    setError("");
    try {
      const [ov, us, cl, su] = await Promise.all([
        api("/admin/overview"),
        api("/admin/users"),
        api("/admin/classes"),
        api("/admin/subjects"),
      ]);
      setOverview(ov);
      setUsers(us);
      setClasses(cl);
      setSubjects(su);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (me) loadAll();
  }, [me, loadAll]);

  const teachers = users.filter((u) => u.role === "teacher");

  return (
    <ShellGate loading={authLoading || !me}>
      <AppShell roleLabel="Admin" user={me}>
        <div>
          <p className="eyebrow">Admin console</p>
          <h1 className="mt-1 text-2xl font-black tracking-tight text-slate-950">School overview</h1>
        </div>

        {error && (
          <div className="mt-4">
            <ErrorBanner message={error} />
          </div>
        )}
        {loading && !overview && <Loading label="Loading school records…" />}

        {overview && (
          <>
            <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <StatCard
                label="Users"
                value={overview.users}
                caption={`${overview.admins} admin${overview.admins === 1 ? "" : "s"} · ${overview.teachers} teacher${
                  overview.teachers === 1 ? "" : "s"
                } · ${overview.students} student${overview.students === 1 ? "" : "s"}`}
              />
              <StatCard label="Classes" value={overview.classes} caption={`${overview.subjects} subject${overview.subjects === 1 ? "" : "s"}`} />
              <StatCard
                label="Assessments"
                value={overview.assessments}
                caption={`${overview.grades} grade${overview.grades === 1 ? "" : "s"} recorded`}
              />
            </div>

            <div role="tablist" aria-label="Admin sections" className="mt-6 flex gap-1 overflow-x-auto border-b border-slate-200">
              {TABS.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  role="tab"
                  aria-selected={tab === t.id}
                  onClick={() => setTab(t.id)}
                  className={`-mb-px whitespace-nowrap border-b-2 px-4 py-2 text-sm font-bold transition ${
                    tab === t.id
                      ? "border-slate-900 text-slate-950"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <div className="mt-4">
              {tab === "users" && <UsersTab users={users} classes={classes} onChanged={loadAll} />}
              {tab === "catalog" && (
                <CatalogTab classes={classes} subjects={subjects} teachers={teachers} onChanged={loadAll} />
              )}
              {tab === "audit" && <AuditTab />}
            </div>
          </>
        )}
      </AppShell>
    </ShellGate>
  );
}
