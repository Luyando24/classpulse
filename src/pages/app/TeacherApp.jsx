import { useEffect, useMemo, useState } from "react";
import AppShell, { ShellGate, useRequireRole } from "../../components/app/AppShell";
import { DistributionChart, SubjectComparisonChart } from "../../components/app/Charts";
import GradeEntry from "../../components/app/teacher/GradeEntry";
import StudentDrawer from "../../components/app/teacher/StudentDrawer";
import { EmptyState, ErrorBanner, Loading, RiskBadge, StatCard, labelClass, selectClass, selectStyle } from "../../components/app/ui";
import { api, download } from "../../lib/api";
import { errorText, fmtPct } from "../../lib/format";

export default function TeacherApp() {
  const { me, loading: authLoading } = useRequireRole("teacher");

  const [classes, setClasses] = useState(null);
  const [classesError, setClassesError] = useState("");
  const [classId, setClassId] = useState(null);
  const [subjectId, setSubjectId] = useState("");
  const [term, setTerm] = useState(null);
  const [assessments, setAssessments] = useState([]);
  const [assessmentsClassId, setAssessmentsClassId] = useState(null);
  const [assessmentsTick, setAssessmentsTick] = useState(0);
  const [refreshKey, setRefreshKey] = useState(0);
  const [overview, setOverview] = useState(null);
  const [risk, setRisk] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const [summary, setSummary] = useState(null);
  const [drawerStudent, setDrawerStudent] = useState(null);

  useEffect(() => {
    if (!me) return;
    let active = true;
    api("/teacher/classes")
      .then((rows) => {
        if (!active) return;
        setClasses(rows);
        if (rows.length) setClassId(rows[0].id);
      })
      .catch((err) => {
        if (!active) return;
        setClasses([]);
        setClassesError(errorText(err));
      });
    return () => {
      active = false;
    };
  }, [me]);

  useEffect(() => {
    setSubjectId("");
    setTerm(null);
    setAssessments([]);
    setAssessmentsClassId(null);
    setOverview(null);
    setRisk([]);
    setSummary(null);
    setDrawerStudent(null);
    setError("");
    setActionError("");
    setNotice("");
  }, [classId]);

  useEffect(() => {
    if (!classId) return;
    let active = true;
    api(`/teacher/classes/${classId}/assessments`)
      .then((rows) => {
        if (!active) return;
        setAssessments(rows);
        setAssessmentsClassId(classId);
        const terms = [...new Set(rows.map((r) => r.term))].sort((a, b) => b - a);
        setTerm((cur) => (cur && terms.includes(cur) ? cur : terms[0] ?? 1));
      })
      .catch((err) => {
        if (!active) return;
        setAssessmentsClassId(classId);
        setTerm((cur) => cur ?? 1);
        setError(errorText(err));
      });
    return () => {
      active = false;
    };
  }, [classId, assessmentsTick]);

  useEffect(() => {
    setSummary(null);
    setActionError("");
    setNotice("");
  }, [classId, subjectId, term]);

  useEffect(() => {
    if (!classId || !term || assessmentsClassId !== classId) return;
    let active = true;
    setLoading(true);
    setError("");
    const base = `/teacher/classes/${classId}`;
    const q = new URLSearchParams({ term: String(term) });
    if (subjectId !== "") q.set("subject_id", String(subjectId));
    const rq = new URLSearchParams(q);
    rq.set("labels", "high,medium");
    Promise.all([api(`${base}/overview?${q}`), api(`${base}/risk?${rq}`)])
      .then(([ov, rows]) => {
        if (!active) return;
        setOverview(ov);
        setRisk(rows);
      })
      .catch((err) => {
        if (active) setError(errorText(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [classId, subjectId, term, assessmentsClassId, refreshKey]);

  const currentClass = useMemo(() => (classes || []).find((c) => c.id === classId) || null, [classes, classId]);

  const terms = useMemo(() => {
    const set = new Set(assessments.map((a) => a.term));
    if (term) set.add(term);
    return [...set].sort((a, b) => b - a);
  }, [assessments, term]);

  const visibleAssessments = useMemo(
    () =>
      assessments.filter(
        (a) => (subjectId === "" || a.subject_id === subjectId) && a.term === term
      ),
    [assessments, subjectId, term]
  );

  function filterQuery() {
    const q = new URLSearchParams({ term: String(term) });
    if (subjectId !== "") q.set("subject_id", String(subjectId));
    return q;
  }

  async function generateSummary() {
    if (busy) return;
    setBusy("summary");
    setActionError("");
    setNotice("");
    try {
      const data = await api(`/teacher/classes/${classId}/weekly-summary?${filterQuery()}`);
      setSummary(data);
    } catch (err) {
      setActionError(errorText(err));
    } finally {
      setBusy("");
    }
  }

  async function exportCsv() {
    if (busy) return;
    setBusy("export");
    setActionError("");
    try {
      const slug = (currentClass?.name || `class-${classId}`).replace(/[^a-z0-9]+/gi, "-").toLowerCase();
      await download(`/teacher/classes/${classId}/export?${filterQuery()}`, `${slug}-term-${term}.csv`);
    } catch (err) {
      setActionError(errorText(err));
    } finally {
      setBusy("");
    }
  }

  async function refreshPredictions() {
    if (busy) return;
    setBusy("refresh");
    setActionError("");
    setNotice("");
    try {
      const data = await api(`/teacher/classes/${classId}/predictions/refresh?term=${term}`, { method: "POST" });
      setRefreshKey((k) => k + 1);
      setNotice(`Predictions refreshed · ${data.predictions_updated} updated`);
    } catch (err) {
      setActionError(errorText(err));
    } finally {
      setBusy("");
    }
  }

  function handleAssessmentsChanged(created) {
    if (created?.term && created.term !== term) setTerm(created.term);
    setAssessmentsTick((t) => t + 1);
    setRefreshKey((k) => k + 1);
  }

  function handleGradesSaved() {
    setAssessmentsTick((t) => t + 1);
    setRefreshKey((k) => k + 1);
  }

  return (
    <ShellGate loading={authLoading || !me}>
      <AppShell roleLabel="Teacher" user={me}>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="eyebrow">Teacher dashboard</p>
            <h1 className="mt-1 text-2xl font-black tracking-tight text-slate-950">
              {currentClass ? currentClass.name : "Your classes"}
            </h1>
          </div>
          {classId && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={exportCsv}
                disabled={busy !== "" || !term}
                className="btn-secondary px-3 py-1.5 text-xs font-bold"
              >
                {busy === "export" ? "Exporting…" : "Export CSV"}
              </button>
              <button
                type="button"
                onClick={refreshPredictions}
                disabled={busy !== "" || !term}
                className="btn-secondary px-3 py-1.5 text-xs font-bold"
              >
                {busy === "refresh" ? "Refreshing…" : "Refresh predictions"}
              </button>
            </div>
          )}
        </div>

        {classesError && (
          <div className="mt-4">
            <ErrorBanner message={classesError} />
          </div>
        )}

        {classes === null && !classesError && <Loading />}

        {classes !== null && classes.length === 0 && (
          <div className="card mt-6">
            <div className="card-body">
              <EmptyState>No classes are assigned to your account yet.</EmptyState>
            </div>
          </div>
        )}

        {classId && (
          <>
            <div className="mt-5 flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3">
              <div>
                <label htmlFor="t-class" className={labelClass}>
                  Class
                </label>
                <select
                  id="t-class"
                  className={`${selectClass} w-auto min-w-[150px] py-1.5`}
                  style={selectStyle}
                  value={classId ?? ""}
                  onChange={(e) => setClassId(Number(e.target.value))}
                >
                  {classes.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="t-subject" className={labelClass}>
                  Subject
                </label>
                <select
                  id="t-subject"
                  className={`${selectClass} w-auto min-w-[150px] py-1.5`}
                  style={selectStyle}
                  value={subjectId}
                  onChange={(e) => setSubjectId(e.target.value === "" ? "" : Number(e.target.value))}
                >
                  <option value="">All subjects</option>
                  {(currentClass?.subjects || []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="t-term" className={labelClass}>
                  Term
                </label>
                <select
                  id="t-term"
                  className={`${selectClass} w-auto min-w-[110px] py-1.5`}
                  style={selectStyle}
                  value={term ?? ""}
                  disabled={!term}
                  onChange={(e) => setTerm(Number(e.target.value))}
                >
                  {terms.map((t) => (
                    <option key={t} value={t}>
                      Term {t}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {actionError && (
              <div className="mt-4">
                <ErrorBanner message={actionError} />
              </div>
            )}
            {notice && (
              <p className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-sm font-semibold text-emerald-700">
                {notice}
              </p>
            )}

            {error && (
              <div className="mt-4">
                <ErrorBanner message={error} />
              </div>
            )}

            {!overview && loading && <Loading label="Loading class figures…" />}

            {overview && (
              <>
                <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
                  <StatCard
                    label="Class average"
                    value={fmtPct(overview.average)}
                    caption={`${overview.graded_students} of ${overview.student_count} students graded`}
                  />
                  <StatCard
                    label="At-risk students"
                    value={overview.at_risk_count}
                    caption={`${overview.assessments} assessment${overview.assessments === 1 ? "" : "s"} this term`}
                  />
                  <StatCard label="Improving" value={overview.improving_students} caption="Trending upward" />
                  <StatCard label="Declining" value={overview.declining_students} caption="Trending downward" />
                </div>

                <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-5">
                  <section className="card lg:col-span-3">
                    <div className="card-header">
                      <h2 className="text-sm font-black text-slate-950">Students needing support</h2>
                      <span className="font-mono text-[10px] uppercase tracking-wider text-slate-500">
                        {risk.length} flag{risk.length === 1 ? "" : "s"}
                      </span>
                    </div>
                    {risk.length === 0 ? (
                      <div className="card-body">
                        <EmptyState>No support flags for this selection.</EmptyState>
                      </div>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                          <thead>
                            <tr className="border-b border-slate-100 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                              <th className="px-5 py-2.5">Student</th>
                              <th className="px-3 py-2.5">Subject</th>
                              <th className="px-3 py-2.5">Risk</th>
                              <th className="px-3 py-2.5">Why</th>
                              <th className="px-5 py-2.5" />
                            </tr>
                          </thead>
                          <tbody>
                            {risk.map((row) => (
                              <tr
                                key={`${row.student_id}-${row.subject_id}-${row.created_at}`}
                                onClick={() => setDrawerStudent(row.student_id)}
                                className="cursor-pointer border-b border-slate-50 transition-colors last:border-0 hover:bg-slate-50/70"
                              >
                                <td className="px-5 py-3">
                                  <p className="font-bold text-slate-900">{row.student_name}</p>
                                  <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
                                    {row.student_number}
                                  </p>
                                </td>
                                <td className="px-3 py-3 text-slate-700">{row.subject}</td>
                                <td className="px-3 py-3">
                                  <div className="flex items-center gap-2">
                                    <RiskBadge label={row.label} />
                                    <span className="font-mono text-xs text-slate-500">
                                      {Math.round(row.probability * 100)}%
                                    </span>
                                  </div>
                                </td>
                                <td className="max-w-[260px] px-3 py-3 text-xs leading-relaxed text-slate-600">
                                  {row.reasons?.length ? row.reasons.join(" · ") : "No specific reason recorded"}
                                </td>
                                <td className="px-5 py-3 text-right">
                                  <button
                                    type="button"
                                    aria-label={`Open ${row.student_name}`}
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      setDrawerStudent(row.student_id);
                                    }}
                                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-bold text-slate-700 transition hover:bg-slate-50"
                                  >
                                    View
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </section>

                  <section className="card lg:col-span-2">
                    <div className="card-header">
                      <h2 className="text-sm font-black text-slate-950">Weekly summary</h2>
                      <button
                        type="button"
                        onClick={generateSummary}
                        disabled={busy !== ""}
                        className="btn-primary px-3 py-1.5 text-xs font-bold"
                      >
                        {busy === "summary" ? "Generating…" : summary ? "Regenerate" : "Generate summary"}
                      </button>
                    </div>
                    <div className="card-body">
                      {summary ? (
                        <>
                          <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700">{summary.summary}</p>
                          <p className="mt-4 font-mono text-[10px] uppercase tracking-wider text-slate-400">
                            {summary.ai_generated ? "AI-generated from class facts" : "Generated from class records"} ·{" "}
                            {summary.flag_count} flag{summary.flag_count === 1 ? "" : "s"} · {summary.student_count} students
                          </p>
                        </>
                      ) : (
                        <EmptyState>
                          Not generated yet. Generate a short summary from this week's figures.
                        </EmptyState>
                      )}
                    </div>
                  </section>
                </div>

                <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <section className="card">
                    <div className="card-header">
                      <h2 className="text-sm font-black text-slate-950">Grade distribution</h2>
                    </div>
                    <div className="card-body">
                      <DistributionChart distribution={overview.distribution} />
                    </div>
                  </section>
                  <section className="card">
                    <div className="card-header">
                      <h2 className="text-sm font-black text-slate-950">Subject comparison</h2>
                    </div>
                    <div className="card-body">
                      <SubjectComparisonChart rows={overview.subject_comparison} />
                    </div>
                  </section>
                </div>
              </>
            )}

            {term && (
              <div className="mt-5">
                <GradeEntry
                  classId={classId}
                  term={term}
                  subjectId={subjectId}
                  subjects={currentClass?.subjects || []}
                  assessments={visibleAssessments}
                  onChanged={handleAssessmentsChanged}
                  onGradesSaved={handleGradesSaved}
                />
              </div>
            )}
          </>
        )}

        {drawerStudent !== null && term && (
          <StudentDrawer
            open={drawerStudent !== null}
            classId={classId}
            studentId={drawerStudent}
            term={term}
            onClose={() => setDrawerStudent(null)}
          />
        )}
      </AppShell>
    </ShellGate>
  );
}
