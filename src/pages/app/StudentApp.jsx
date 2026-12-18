import { useCallback, useEffect, useState } from "react";
import AppShell, { ShellGate, useRequireRole } from "../../components/app/AppShell";
import ChatWidget from "../../components/app/ChatWidget";
import { TrendChart } from "../../components/app/Charts";
import {
  EmptyState,
  ErrorBanner,
  Loading,
  TrendTag,
  inputClass,
  labelClass,
  selectClass,
  selectStyle,
} from "../../components/app/ui";
import { api } from "../../lib/api";
import { errorText, fmtPct, shortDate } from "../../lib/format";

function greetingSentence(summary) {
  const subjects = summary.subjects || [];
  if (subjects.length === 0) return "No grades have been recorded for you yet. Check back once your teacher enters marks.";
  const below = subjects.filter((s) => s.below_pass_mark);
  const ranked = subjects.filter((s) => s.average !== null).sort((a, b) => b.average - a.average);
  const best = ranked[0];
  const weakest = ranked[ranked.length - 1];
  if (below.length > 0) {
    const names = below.map((s) => s.subject).join(" and ");
    const lead = best && !below.includes(best) ? `You're strongest in ${best.subject} at ${fmtPct(best.average)}. ` : "";
    return `${lead}${names} ${below.length === 1 ? "is" : "are"} below the pass mark right now — that is where to put your effort next.`;
  }
  if (weakest && best && weakest.subject !== best.subject) {
    return `You're above the pass mark in every subject. ${best.subject} leads at ${fmtPct(best.average)}; ${weakest.subject} has the most room to grow at ${fmtPct(weakest.average)}.`;
  }
  return `You're above the pass mark in every subject. Keep building on ${best ? best.subject : "your progress"}.`;
}

export default function StudentApp() {
  const { me, loading: authLoading } = useRequireRole("student");

  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [chartSubjectId, setChartSubjectId] = useState(null);

  const [goalEditId, setGoalEditId] = useState(null);
  const [goalDraft, setGoalDraft] = useState("");
  const [goalSaving, setGoalSaving] = useState(false);
  const [goalError, setGoalError] = useState("");

  const [whatSubject, setWhatSubject] = useState("");
  const [whatTarget, setWhatTarget] = useState("70");
  const [whatResult, setWhatResult] = useState(null);
  const [whatError, setWhatError] = useState("");
  const [whatBusy, setWhatBusy] = useState(false);

  const loadSummary = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    setError("");
    try {
      const data = await api("/student/me/summary");
      setSummary(data);
    } catch (err) {
      setError(errorText(err));
    } finally {
      if (!quiet) setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (me) loadSummary();
  }, [me, loadSummary]);

  function startGoalEdit(subject) {
    setGoalEditId(subject.subject_id);
    setGoalDraft(String(subject.goal?.target_percent ?? 70));
    setGoalError("");
  }

  async function saveGoal(event, subject) {
    event.preventDefault();
    const target = Number(goalDraft);
    if (!Number.isFinite(target) || target <= 0 || target > 100) {
      setGoalError("Enter a target between 1 and 100.");
      return;
    }
    setGoalSaving(true);
    setGoalError("");
    try {
      await api("/student/me/goals", {
        method: "PUT",
        body: { subject_id: subject.subject_id, target_percent: target },
      });
      setGoalEditId(null);
      await loadSummary(true);
    } catch (err) {
      setGoalError(errorText(err));
    } finally {
      setGoalSaving(false);
    }
  }

  async function calculateWhatIf(event) {
    event.preventDefault();
    const subjects = summary?.subjects || [];
    const subject = whatSubject || subjects[0]?.subject || "";
    const target = Number(whatTarget);
    if (!subject) return;
    if (!Number.isFinite(target) || target <= 0 || target > 100) {
      setWhatError("Enter a target between 1 and 100.");
      setWhatResult(null);
      return;
    }
    setWhatBusy(true);
    setWhatError("");
    setWhatResult(null);
    try {
      const res = await api(`/student/me/what-if?subject=${encodeURIComponent(subject)}&target=${target}`);
      setWhatResult(res);
    } catch (err) {
      setWhatError(errorText(err));
    } finally {
      setWhatBusy(false);
    }
  }

  const subjects = summary?.subjects || [];
  const firstName = summary?.student?.name?.split(" ")[0] || "there";
  const activeSubject = subjects.find((s) => s.subject_id === chartSubjectId) || subjects[0];

  return (
    <ShellGate loading={authLoading || !me}>
      <AppShell roleLabel="Student" user={me}>
        {loading && !summary && <Loading label="Loading your records…" />}
        {error && !summary && <ErrorBanner message={error} />}

        {summary && (
          <div className="space-y-5">
            <div>
              <p className="eyebrow">Student dashboard{summary.student.class_name ? ` · ${summary.student.class_name}` : ""}</p>
              <h1 className="mt-1 text-2xl font-black tracking-tight text-slate-950 sm:text-3xl">Hi, {firstName}</h1>
              <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-slate-600">{greetingSentence(summary)}</p>
            </div>

            {subjects.length === 0 ? (
              <div className="card">
                <div className="card-body">
                  <EmptyState>No grades recorded yet. Your subjects and trends will appear here.</EmptyState>
                </div>
              </div>
            ) : (
              <>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
                  {subjects.map((s) => (
                    <article key={s.subject_id} className="card flex flex-col">
                      <div className="card-header">
                        <h2 className="text-sm font-black text-slate-950">{s.subject}</h2>
                        <TrendTag trend={s.trend} />
                      </div>
                      <div className="card-body flex flex-1 flex-col gap-3">
                        <div className="flex items-end gap-3">
                          <div>
                            <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Average</p>
                            <p className="text-3xl font-black tracking-tight text-slate-950">{fmtPct(s.average)}</p>
                          </div>
                          <p className="ml-auto text-right text-xs leading-relaxed text-slate-500">
                            Latest <span className="font-bold text-slate-800">{s.latest}%</span>
                            <br />
                            {s.assessments} assessment{s.assessments === 1 ? "" : "s"}
                          </p>
                        </div>
                        <p className={`text-xs font-semibold ${s.below_pass_mark ? "text-red-600" : "text-emerald-600"}`}>
                          {s.below_pass_mark
                            ? `Below the ${s.pass_mark}% pass mark`
                            : `Above the ${s.pass_mark}% pass mark`}
                        </p>

                        <div className="mt-auto rounded-lg border border-slate-200 bg-slate-50/60 p-3">
                          {goalEditId === s.subject_id ? (
                            <form onSubmit={(e) => saveGoal(e, s)} className="space-y-2">
                              <label htmlFor={`goal-${s.subject_id}`} className={labelClass}>
                                Target average (%)
                              </label>
                              <div className="flex gap-2">
                                <input
                                  id={`goal-${s.subject_id}`}
                                  type="number"
                                  min="1"
                                  max="100"
                                  step="0.1"
                                  value={goalDraft}
                                  onChange={(e) => setGoalDraft(e.target.value)}
                                  className={`${inputClass} py-1.5`}
                                />
                                <button type="submit" disabled={goalSaving} className="btn-primary flex-shrink-0 px-3 py-1.5 text-xs font-bold">
                                  {goalSaving ? "Saving…" : "Save"}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setGoalEditId(null)}
                                  className="btn-secondary flex-shrink-0 px-3 py-1.5 text-xs font-bold"
                                >
                                  Cancel
                                </button>
                              </div>
                              {goalError && <p className="text-xs font-semibold text-red-600">{goalError}</p>}
                            </form>
                          ) : s.goal ? (
                            <>
                              <div className="flex items-center justify-between gap-2">
                                <p className="text-xs font-bold text-slate-700">Goal {s.goal.target_percent}%</p>
                                <span className={`text-xs font-bold ${s.goal.on_track ? "text-emerald-600" : "text-amber-600"}`}>
                                  {s.goal.on_track ? "On track" : `${s.goal.gap} points to go`}
                                </span>
                              </div>
                              <div className="relative mt-2 h-1.5 rounded-full bg-slate-200">
                                <div
                                  className="h-full rounded-full bg-[#FFCC00]"
                                  style={{ width: `${Math.max(0, Math.min(100, s.average ?? 0))}%` }}
                                />
                                <span
                                  className="absolute -top-1 h-3.5 w-0.5 rounded bg-slate-900"
                                  style={{ left: `calc(${Math.max(0, Math.min(100, s.goal.target_percent))}% - 1px)` }}
                                />
                              </div>
                              <button
                                type="button"
                                onClick={() => startGoalEdit(s)}
                                className="mt-2 text-xs font-bold text-slate-600 underline underline-offset-2 hover:text-slate-950"
                              >
                                Change goal
                              </button>
                            </>
                          ) : (
                            <div className="flex items-center justify-between gap-2">
                              <p className="text-xs text-slate-500">No goal set for this subject.</p>
                              <button
                                type="button"
                                onClick={() => startGoalEdit(s)}
                                className="text-xs font-bold text-slate-700 underline underline-offset-2 hover:text-slate-950"
                              >
                                Set goal
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                    </article>
                  ))}
                </div>

                <div className="grid grid-cols-1 gap-4 lg:grid-cols-5">
                  <section className="card lg:col-span-3">
                    <div className="card-header flex-wrap">
                      <h2 className="text-sm font-black text-slate-950">Progress over time</h2>
                      <div className="flex flex-wrap gap-1.5">
                        {subjects.map((s) => (
                          <button
                            key={s.subject_id}
                            type="button"
                            onClick={() => setChartSubjectId(s.subject_id)}
                            className={`rounded-full border px-3 py-1 text-xs font-bold transition ${
                              activeSubject?.subject_id === s.subject_id
                                ? "border-slate-900 bg-slate-900 text-white"
                                : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                            }`}
                          >
                            {s.subject}
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="card-body">
                      {activeSubject && <TrendChart series={activeSubject.series} passMark={activeSubject.pass_mark} />}
                      {activeSubject && (
                        <p className="mt-3 font-mono text-[10px] uppercase tracking-wider text-slate-400">
                          Latest {activeSubject.latest}% · Highest {activeSubject.highest}% · Lowest {activeSubject.lowest}% ·
                          dashed line is the {activeSubject.pass_mark}% pass mark
                        </p>
                      )}
                    </div>
                  </section>

                  <section className="card lg:col-span-2">
                    <div className="card-header">
                      <h2 className="text-sm font-black text-slate-950">Score calculator</h2>
                    </div>
                    <div className="card-body space-y-4">
                      <form onSubmit={calculateWhatIf} className="space-y-3">
                        <div>
                          <label htmlFor="what-subject" className={labelClass}>
                            Subject
                          </label>
                          <select
                            id="what-subject"
                            className={selectClass}
                            style={selectStyle}
                            value={whatSubject || subjects[0]?.subject || ""}
                            onChange={(e) => setWhatSubject(e.target.value)}
                          >
                            {subjects.map((s) => (
                              <option key={s.subject_id} value={s.subject}>
                                {s.subject}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div>
                          <label htmlFor="what-target" className={labelClass}>
                            Target average (%)
                          </label>
                          <div className="flex gap-2">
                            <input
                              id="what-target"
                              type="number"
                              min="1"
                              max="100"
                              step="0.5"
                              className={inputClass}
                              value={whatTarget}
                              onChange={(e) => setWhatTarget(e.target.value)}
                            />
                            <button type="submit" disabled={whatBusy} className="btn-primary flex-shrink-0 px-4 py-2 text-xs font-bold">
                              {whatBusy ? "Calculating…" : "Calculate"}
                            </button>
                          </div>
                        </div>
                      </form>
                      {whatError && <ErrorBanner message={whatError} />}
                      {whatResult &&
                        (whatResult.ok ? (
                          <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3.5">
                            <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                              To reach {whatResult.target_percent}% in {whatResult.subject}
                            </p>
                            {typeof whatResult.needed === "number" ? (
                              <p
                                className={`mt-1 text-2xl font-black tracking-tight ${
                                  whatResult.reachable ? "text-slate-950" : "text-amber-700"
                                }`}
                              >
                                {whatResult.needed}%
                              </p>
                            ) : (
                              <p className="mt-1 text-sm font-bold text-slate-900">
                                {whatResult.reachable ? "Reachable" : "Not reachable"}
                              </p>
                            )}
                            <p className="mt-1 text-xs leading-relaxed text-slate-600">
                              needed on{" "}
                              <span className="font-bold text-slate-800">{whatResult.next_assessment.title}</span> (
                              {shortDate(whatResult.next_assessment.held_on)}, weight {whatResult.next_assessment.weight}).
                            </p>
                            {(whatResult.note || (!whatResult.reachable && typeof whatResult.needed === "number")) && (
                              <p
                                className={`mt-2 text-xs leading-relaxed ${
                                  whatResult.reachable ? "text-slate-600" : "text-amber-700"
                                }`}
                              >
                                {whatResult.note ||
                                  "That is more than a perfect score, so this target is out of reach from the next assessment alone."}
                              </p>
                            )}
                          </div>
                        ) : (
                          <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3.5 text-xs leading-relaxed text-slate-600">
                            {whatResult.message}
                          </div>
                        ))}
                    </div>
                  </section>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <section className="card">
                    <div className="card-header">
                      <h2 className="text-sm font-black text-slate-950">Strengths</h2>
                    </div>
                    <div className="card-body">
                      {summary.strengths.length > 0 ? (
                        <ul className="space-y-1.5 text-sm text-slate-700">
                          {summary.strengths.map((name) => (
                            <li key={name} className="flex items-center gap-2">
                              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" aria-hidden="true" />
                              {name}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <EmptyState>Strengths will appear here once a subject rises above its pass mark.</EmptyState>
                      )}
                    </div>
                  </section>
                  <section className="card">
                    <div className="card-header">
                      <h2 className="text-sm font-black text-slate-950">Areas to improve</h2>
                    </div>
                    <div className="card-body">
                      {summary.areas_to_improve.length > 0 ? (
                        <ul className="space-y-1.5 text-sm text-slate-700">
                          {summary.areas_to_improve.map((name) => (
                            <li key={name} className="flex items-center gap-2">
                              <span className="h-1.5 w-1.5 rounded-full bg-amber-500" aria-hidden="true" />
                              {name}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <EmptyState>No subjects below the pass mark right now.</EmptyState>
                      )}
                    </div>
                  </section>
                </div>

                <div className="h-12" aria-hidden="true" />
              </>
            )}
          </div>
        )}

        <ChatWidget
          firstName={firstName}
          chatConsent={!!me?.student?.chat_consent}
          subjectName={activeSubject?.subject || subjects[0]?.subject || ""}
        />
      </AppShell>
    </ShellGate>
  );
}
