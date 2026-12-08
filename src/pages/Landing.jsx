import { useEffect, useState } from "react";
import BrandMark from "../components/BrandMark";
import ClassPanel from "../components/ClassPanel";
import AssistantDemo from "../components/AssistantDemo";
import Reveal from "../components/Reveal";

const PILOT_MAILTO = "mailto:hello@classpulse.app?subject=ClassPulse%20pilot%20request";

const NAV = [
  { href: "#features", label: "Features" },
  { href: "#roles", label: "Roles" },
  { href: "#assistant", label: "Assistant" },
  { href: "#architecture", label: "Architecture" },
  { href: "#safety", label: "Safety" },
];

const STATS = [
  {
    value: "6 wks",
    label: "Earlier intervention window",
    icon: (
      <Icon className="h-5 w-5 text-slate-800" strokeWidth={2.5}>
        <path d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
      </Icon>
    ),
  },
  {
    value: "0.88",
    label: "Risk-model ROC-AUC target",
    icon: (
      <Icon className="h-5 w-5 text-slate-800" strokeWidth={2.5}>
        <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
      </Icon>
    ),
  },
  {
    value: "100%",
    label: "Figures computed, not generated",
    icon: (
      <Icon className="h-5 w-5 text-slate-800" strokeWidth={2.5}>
        <path d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4" />
      </Icon>
    ),
  },
  {
    value: "24/7",
    label: "Grounded study companion",
    icon: (
      <Icon className="h-5 w-5 text-slate-800" strokeWidth={2.5}>
        <path d="M8 10h.01M12 10h.01M16 10h.01M21 12a9 9 0 01-9 9 9.9 9.9 0 01-4.255-.949L3 21l1.4-3.6A9 9 0 1121 12z" />
      </Icon>
    ),
  },
];

const FEATURES = [
  {
    tag: "TEACHER ANALYTICS",
    title: "The whole class, before the term ends",
    desc: "Import a gradebook or enter marks by hand. ClassPulse computes averages, distributions and subject trends, then flags learners drifting toward failure — with the reasons attached, not just a label.",
    accent: "bg-[#3C2060]",
    textAccent: "text-purple-300",
    img: "/photos/teacher-analytics.jpg",
    imgAlt: "Teacher reviewing class analytics on a laptop in a classroom",
    href: "#architecture",
    cta: "See how flags are explained →",
    overlay: (
      <div className="absolute inset-x-4 bottom-4 rounded-xl border border-white/15 bg-slate-950/65 p-3 backdrop-blur-md">
        <div className="flex items-center gap-2">
          <span className="status-lamp bg-amber-400" />
          <span className="font-mono text-[9px] uppercase tracking-wider text-slate-300">Needs attention · Algebra</span>
          <span className="ml-auto font-mono text-[10px] text-amber-300">−12 pts</span>
        </div>
        <p className="mt-1.5 text-[11px] text-slate-200">Grade 9 · 3 of 5 recent marks below target</p>
      </div>
    ),
  },
  {
    tag: "STUDENT DASHBOARD",
    title: "Progress they can actually act on",
    desc: "Students see their own marks, subject trends, strengths and goals — framed as personal growth, never a public ranking. Clear next steps replace a bare list of numbers.",
    accent: "bg-[#0B2040]",
    textAccent: "text-blue-300",
    img: "/photos/student-study.jpg",
    imgAlt: "Student reviewing personal progress in a school library",
    href: "#assistant",
    cta: "Explore the student view →",
    overlay: (
      <div className="absolute inset-x-4 bottom-4 rounded-xl border border-white/15 bg-slate-950/65 p-3 backdrop-blur-md">
        <div className="flex items-center justify-between font-mono text-[9px] uppercase tracking-wider">
          <span className="text-slate-300">Term goal</span>
          <span className="text-[#FFCC00]">68.4 / 70%</span>
        </div>
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/15">
          <div className="h-full w-[97%] rounded-full bg-[#FFCC00]" />
        </div>
        <p className="mt-1.5 text-[11px] text-slate-200">2.1 points to a B — one assessment left.</p>
      </div>
    ),
  },
  {
    tag: "GROUNDED ASSISTANT",
    title: "An answer for every mark",
    desc: "The assistant explains results, answers “what do I need on the next test?” and suggests study actions. Every figure comes from the student's own records; every claim is retrieved, never improvised.",
    accent: "bg-[#1C2C1C]",
    textAccent: "text-emerald-300",
    img: "/photos/student-phone.jpg",
    imgAlt: "Student asking the ClassPulse assistant a question on a phone",
    href: "#assistant",
    cta: "Try the assistant →",
    overlay: (
      <div className="absolute inset-x-4 bottom-4 rounded-xl border border-white/15 bg-slate-950/65 p-3 backdrop-blur-md">
        <div className="flex items-start gap-2">
          <span className="grid h-5 w-5 flex-shrink-0 place-items-center rounded-[3px] bg-[#FFCC00] font-mono text-[9px] font-black text-slate-950">
            AI
          </span>
          <p className="text-[11px] leading-snug text-slate-200">
            “Your physics paper dropped 13 points — the written section, not the practical.”
          </p>
        </div>
        <p className="mt-2 flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-wider text-emerald-300">
          <span className="h-1 w-1 rounded-full bg-emerald-400" />
          Grounded in 6 assessments
        </p>
      </div>
    ),
  },
];

const ROLES = [
  {
    title: "Teacher",
    icon: (
      <Icon className="mb-4 h-6 w-6 text-white">
        <path d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
      </Icon>
    ),
    points: ["Class and subject analytics", "Explained at-risk alerts", "Interventions and exports"],
  },
  {
    title: "Student",
    icon: (
      <Icon className="mb-4 h-6 w-6 text-white">
        <path d="M12 14l9-5-9-5-9 5 9 5z" />
        <path d="M12 14v7m-6-4l6 3 6-3" />
      </Icon>
    ),
    points: ["Personal grades and trends", "Goals, strengths, next steps", "Private AI study companion"],
  },
  {
    title: "Administrator",
    icon: (
      <Icon className="mb-4 h-6 w-6 text-white">
        <path d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4" />
      </Icon>
    ),
    points: ["Users, classes and subjects", "Grading scales and terms", "Retention and audit policy"],
  },
];

const SAFETY = [
  {
    title: "Role-based access",
    desc: "Teachers, students and administrators each see only what their role permits — enforced on every query, not just the interface.",
    icon: (
      <Icon className="mb-3 h-6 w-6 text-slate-500">
        <path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 11-7.778 7.778 5.5 5.5 0 017.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4" />
      </Icon>
    ),
  },
  {
    title: "Strict data isolation",
    desc: "The assistant can read the authenticated student's records and nothing else. Other learners are never in scope, even indirectly.",
    icon: (
      <Icon className="mb-3 h-6 w-6 text-slate-500">
        <path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2" />
        <circle cx="9" cy="7" r="4" />
        <path d="M17 8l5 5m0-5l-5 5" />
      </Icon>
    ),
  },
  {
    title: "Retrieval-grounded",
    desc: "Answers are built from stored assessments and approved resources, with numeric results computed by the system — not recalled by the model.",
    icon: (
      <Icon className="mb-3 h-6 w-6 text-slate-500">
        <ellipse cx="12" cy="5" rx="8" ry="3" />
        <path d="M4 5v6c0 1.66 3.58 3 8 3s8-1.34 8-3V5M4 11v6c0 1.66 3.58 3 8 3s8-1.34 8-3v-6" />
      </Icon>
    ),
  },
  {
    title: "Guardrails and escalation",
    desc: "Off-topic, harmful or out-of-scope requests are declined. Wellbeing concerns are routed to a teacher or counsellor, with the student told why.",
    icon: (
      <Icon className="mb-3 h-6 w-6 text-slate-500">
        <path d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10z" />
        <path d="M9.5 12l1.8 1.8L15 10" />
      </Icon>
    ),
  },
  {
    title: "Explainable flags",
    desc: "Every at-risk flag lists its contributing factors and is framed constructively for the student, so it reads as support rather than a verdict.",
    icon: (
      <Icon className="mb-3 h-6 w-6 text-slate-500">
        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
        <circle cx="12" cy="12" r="3" />
      </Icon>
    ),
  },
  {
    title: "Human oversight",
    desc: "Promotion, grading and discipline remain staff decisions. ClassPulse advises, explains and prompts — it never decides.",
    icon: (
      <Icon className="mb-3 h-6 w-6 text-slate-500">
        <path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2" />
        <circle cx="9" cy="7" r="4" />
        <path d="M16 11l2 2 4-4" />
      </Icon>
    ),
  },
];

const FAQ = [
  {
    q: "How is a student flagged at risk?",
    a: "A supervised classifier reads prior scores, the current trajectory and, where available, attendance. It is tuned to favour recall, so borderline cases surface early. Every flag opens with the factors behind it — never a bare label.",
  },
  {
    q: "Can the chatbot see other students' data?",
    a: "No. It is scoped to the signed-in student. Numeric answers are calculated by the system from those records; the language model only phrases them, and it is instructed to answer from retrieved data alone.",
  },
  {
    q: "What grade data can we import?",
    a: "CSV and Excel gradebooks, or manual entry. Subjects, terms, weightings and grading scales are configurable; attendance is optional. Missing values and differing scales are standardised during import.",
  },
  {
    q: "Does ClassPulse decide who passes or is promoted?",
    a: "No. It is decision support. ClassPulse surfaces signals, explanations and suggested interventions; teachers and administrators make every formal decision.",
  },
  {
    q: "How will the pilot be evaluated?",
    a: "Through the design-science study: held-out accuracy and fairness checks for the risk model, teacher-rated chatbot accuracy, the System Usability Scale, and perceived-usefulness surveys with staff and students.",
  },
];

function Icon({ className = "h-5 w-5", strokeWidth = 2, children }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

function ArchZone({ step, title, badge, children }) {
  return (
    <div className="flex h-full flex-col rounded-2xl border border-white/10 bg-white/[0.03] p-4 sm:p-5">
      <div className="flex items-center justify-between gap-3 border-b border-white/10 pb-3">
        <div className="flex items-center gap-2.5">
          <span className="font-mono text-[10px] text-[#FFCC00]">{step}</span>
          <h3 className="text-sm font-bold text-white">{title}</h3>
        </div>
        {badge && (
          <span className="rounded border border-white/10 px-1.5 py-0.5 font-mono text-[10px] text-slate-400">
            {badge}
          </span>
        )}
      </div>
      <div className="divide-y divide-white/5">{children}</div>
    </div>
  );
}

function ArchItem({ icon, title, badge, children }) {
  return (
    <div className="flex gap-3 py-3">
      <span className="mt-0.5 flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-md border border-white/10 bg-white/[0.04] text-slate-400">
        {icon}
      </span>
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-2 text-xs font-semibold text-slate-100">
          {title}
          {badge && <span className="font-mono text-[10px] font-normal text-slate-500">{badge}</span>}
        </p>
        <p className="mt-1 text-[11px] leading-relaxed text-slate-400">{children}</p>
      </div>
    </div>
  );
}

function ArchLink({ label, detail }) {
  return (
    <div className="flex flex-col items-center justify-center gap-1.5 py-2 lg:py-0">
      <span className="text-[9px] font-medium uppercase tracking-[0.14em] text-slate-500">{label}</span>
      <svg
        aria-hidden="true"
        viewBox="0 0 72 16"
        className="h-4 w-14 rotate-90 text-slate-600 lg:rotate-0"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.2"
      >
        <path d="M2 8h64" />
        <path d="M60 3l8 5-8 5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span className="text-center text-[10px] leading-tight text-slate-500">{detail}</span>
    </div>
  );
}

function SectionHead({ eyebrow, title, sub, center = false, action }) {
  return (
    <div className={`mb-10 flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between ${center ? "text-center lg:text-left" : ""}`}>
      <div>
        <span className={center ? "text-xs font-bold uppercase tracking-widest text-slate-500" : "eyebrow"}>{eyebrow}</span>
        <h2 className="mt-2 text-2xl font-black tracking-tight text-slate-950 sm:text-3xl">{title}</h2>
        {sub && (
          <p className={`mt-3 max-w-2xl text-sm leading-relaxed text-slate-500 ${center ? "lg:mx-0 mx-auto" : ""}`}>
            {sub}
          </p>
        )}
      </div>
      {action}
    </div>
  );
}

export default function Landing() {
  const [scrolled, setScrolled] = useState(false);
  const [activeFaq, setActiveFaq] = useState(null);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 20);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="min-h-screen bg-[#F4F5F9] font-sans text-slate-800 selection:bg-[#FFCC00] selection:text-slate-950">
      {/* ── Floating yellow navbar ─────────────────────────────────────────── */}
      <header
        className={`left-0 right-0 z-50 transition-all duration-300 ${
          scrolled
            ? "fixed top-0 border-b border-yellow-500/20 bg-[#FFCC00] px-4 py-3 shadow-lg sm:px-6"
            : "absolute top-0 px-4 py-5 sm:px-6"
        }`}
      >
        <nav
          className={`mx-auto flex max-w-6xl items-center justify-between transition-all duration-300 ${
            scrolled
              ? "py-0.5"
              : "rounded-2xl border border-yellow-500/40 bg-[#FFCC00] px-6 py-4 shadow-md shadow-yellow-500/10 sm:rounded-full sm:px-8"
          }`}
        >
          <a href="#top" className="flex items-center gap-3">
            <BrandMark className="h-10 w-10" />
            <span className="text-sm font-black uppercase tracking-wider text-slate-950">ClassPulse</span>
          </a>

          <div className="hidden items-center gap-7 text-sm font-bold text-slate-900 lg:flex">
            {NAV.map((item) => (
              <a key={item.href} href={item.href} className="transition-colors hover:text-slate-600">
                {item.label}
              </a>
            ))}
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <a
              href="#assistant"
              className="hidden px-3 py-2 text-sm font-bold text-slate-800 transition-colors hover:text-slate-950 sm:block"
            >
              Live demo
            </a>
            <a
              href={PILOT_MAILTO}
              className="flex items-center gap-2 rounded-full bg-slate-950 px-4 py-2.5 text-[10px] font-bold text-white shadow-md transition-all hover:scale-[1.02] hover:bg-slate-900 sm:px-6 sm:text-xs"
            >
              Request<span className="hidden sm:inline"> a</span> pilot
              <svg className="h-3.5 w-3.5 text-[#FFCC00]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" aria-hidden="true">
                <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
              </svg>
            </a>
          </div>
        </nav>
      </header>

      {/* ── Hero ───────────────────────────────────────────────────────────── */}
      <section id="top" className="relative w-full overflow-hidden border-b border-slate-900 bg-[#030712] text-white" style={{ minHeight: "580px" }}>
        <div className="bg-grid bg-fade-grid pointer-events-none absolute inset-0" aria-hidden="true" />
        <div className="pointer-events-none absolute right-0 top-0 h-[420px] w-[420px] rounded-full bg-yellow-500/[0.06] blur-[130px]" aria-hidden="true" />
        <div className="pointer-events-none absolute bottom-0 left-0 h-[300px] w-[420px] rounded-full bg-slate-900/50 blur-[110px]" aria-hidden="true" />

        <div className="relative z-10 mx-auto grid min-h-[580px] w-full max-w-6xl grid-cols-1 items-center gap-12 px-6 pb-20 pt-32 sm:px-12 sm:pb-24 sm:pt-40 lg:grid-cols-12">
          <div className="flex flex-col justify-center text-left lg:col-span-7">
            <div className="mb-6 inline-flex w-fit items-center gap-2 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1.5">
              <span className="h-1.5 w-1.5 rounded-[1px] bg-[#FFCC00]" />
              <span className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-300">
                AI performance analytics for schools
              </span>
            </div>

            <h1 className="mb-6 text-4xl font-black leading-[1.06] tracking-tight sm:text-5xl md:text-6xl">
              Every mark.
              <br />
              Every student.
              <br />
              <span className="text-[#FFCC00]">Ahead of the exam.</span>
            </h1>

            <p className="mb-8 max-w-lg text-sm font-medium leading-relaxed text-slate-300 sm:text-base">
              ClassPulse turns routine grade data into early, explainable insight for teachers and personal,
              grounded guidance for students — weeks before the term ends, not after it.
            </p>

            <div className="flex flex-row items-center gap-2 sm:gap-3">
              <a
                href="#assistant"
                className="whitespace-nowrap rounded-full bg-[#FFCC00] px-4 py-2.5 text-[10px] font-black text-slate-950 shadow-md shadow-yellow-500/20 transition-all hover:scale-[1.02] hover:bg-[#FFD200] sm:px-7 sm:py-3 sm:text-xs"
              >
                SEE THE DEMO
              </a>
              <a
                href="#architecture"
                className="whitespace-nowrap rounded-full border border-white/20 bg-white/10 px-4 py-2.5 text-[10px] font-bold text-white backdrop-blur-sm transition-all hover:bg-white/20 sm:px-7 sm:py-3 sm:text-xs"
              >
                HOW IT WORKS
              </a>
            </div>

            <p className="mt-6 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-500">
              Grade import · Early flags · Grounded chat · Exportable reports
            </p>
          </div>

          <div className="flex items-center justify-center lg:col-span-5 lg:justify-end">
            <ClassPanel />
          </div>
        </div>
      </section>

      {/* ── Stats ──────────────────────────────────────────────────────────── */}
      <section className="mx-auto max-w-6xl px-4 pb-10 pt-8 sm:px-6">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {STATS.map((s, i) => (
            <Reveal key={s.label} delay={i * 70}>
              <div className="flex h-full items-start gap-3 rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm">
                <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-xl bg-[#FFCC00]/15">
                  {s.icon}
                </div>
                <div>
                  <p className="text-2xl font-black leading-tight text-slate-950 tabular-nums">{s.value}</p>
                  <p className="mt-0.5 text-[10px] font-semibold leading-tight text-slate-500">{s.label}</p>
                </div>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      {/* ── Features ───────────────────────────────────────────────────────── */}
      <section id="features" className="mx-auto max-w-6xl scroll-mt-24 px-4 pb-16 sm:px-6">
        <Reveal>
          <div className="mb-8 flex items-end justify-between gap-6">
            <div>
              <span className="eyebrow">Core features</span>
              <h2 className="mt-2 text-2xl font-black tracking-tight text-slate-950 sm:text-3xl">
                From raw marks to next steps
              </h2>
            </div>
            <a
              href="#architecture"
              className="hidden items-center gap-1 rounded-full border border-slate-300 px-4 py-2 text-xs font-bold text-slate-700 transition-colors hover:bg-slate-50 sm:flex"
            >
              VIEW ARCHITECTURE →
            </a>
          </div>
        </Reveal>

        <div className="space-y-6">
          {FEATURES.map((f, i) => (
            <Reveal key={f.tag} delay={i * 60}>
              <div
                className={`${f.accent} flex min-h-[280px] flex-col overflow-hidden rounded-3xl shadow-md lg:flex-row ${
                  i % 2 === 1 ? "lg:flex-row-reverse" : ""
                }`}
              >
                <div className="flex flex-1 flex-col justify-between p-8 sm:p-10">
                  <div>
                    <span className={`text-[10px] font-black uppercase tracking-widest ${f.textAccent}`}>{f.tag}</span>
                    <h3 className="mb-3 mt-3 text-xl font-black text-white sm:text-2xl">{f.title}</h3>
                    <p className="max-w-md text-sm leading-relaxed text-slate-300">{f.desc}</p>
                  </div>
                  <a
                    href={f.href}
                    className="mt-6 self-start rounded-full border border-white/20 bg-white/10 px-5 py-2 text-xs font-bold text-white transition-all hover:scale-[1.02] hover:bg-white/20"
                  >
                    {f.cta}
                  </a>
                </div>

                <div className="relative min-h-[240px] overflow-hidden lg:w-[45%]">
                  <img src={f.img} alt={f.imgAlt} loading="lazy" className="absolute inset-0 h-full w-full object-cover" />
                  <div className="absolute inset-0 bg-gradient-to-t from-slate-950/70 via-slate-950/10 to-transparent" />
                  {f.overlay}
                </div>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      {/* ── Roles ──────────────────────────────────────────────────────────── */}
      <section id="roles" className="relative mx-4 mb-16 scroll-mt-24 overflow-hidden rounded-3xl sm:mx-6">
        <img
          src="/photos/campus-dusk.jpg"
          alt="School campus walkway at golden hour"
          loading="lazy"
          className="absolute inset-0 h-full w-full object-cover object-center"
        />
        <div className="absolute inset-0 bg-gradient-to-b from-slate-950/85 via-slate-950/75 to-slate-950/90" />
        <div className="relative z-10 mx-auto max-w-5xl px-6 py-16 sm:px-12 sm:py-20">
          <Reveal>
            <div className="text-center">
              <span className="block text-[10px] font-black uppercase tracking-[0.2em] text-[#FFCC00]">
                Role-aware by design
              </span>
              <h2 className="mt-3 text-3xl font-black tracking-tight text-white">
                Three roles. One shared source of truth.
              </h2>
              <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-slate-300">
                Every role sees only what it needs — and every formal decision stays with staff.
              </p>
            </div>
          </Reveal>

          <div className="mt-10 grid grid-cols-1 gap-5 md:grid-cols-3">
            {ROLES.map((role, i) => (
              <Reveal key={role.title} delay={i * 70} className="h-full">
                <div className="h-full rounded-2xl border border-white/10 bg-slate-950/60 p-6 text-left backdrop-blur-md transition-all duration-200 hover:-translate-y-1 hover:border-[#FFCC00]/40">
                  {role.icon}
                  <h3 className="text-sm font-black text-[#FFCC00]">{role.title}</h3>
                  <ul className="mt-3 space-y-1.5">
                    {role.points.map((point) => (
                      <li key={point} className="flex gap-2 text-[11px] leading-relaxed text-slate-300">
                        <span className="text-[#FFCC00]">–</span>
                        <span>{point}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* ── Assistant demo ─────────────────────────────────────────────────── */}
      <AssistantDemo />

      {/* ── Architecture ───────────────────────────────────────────────────── */}
      <section id="architecture" className="scroll-mt-24 border-y border-slate-900 bg-[#05080F] px-4 py-16 sm:px-6 sm:py-24">
        <div className="mx-auto max-w-6xl">
          <div className="mb-10 flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <span className="text-xs font-bold uppercase tracking-widest text-slate-500">System architecture</span>
              <h2 className="mt-2 text-3xl font-black tracking-tight text-white">From gradebook to grounded guidance</h2>
              <p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-400">
                One secure store of grade data feeds an explainable analytics layer, which serves role-specific
                dashboards and a student-facing assistant. A three-tier build: React presentation, a Python API, and
                an AI layer that explains what the numbers already say.
              </p>
            </div>
            <a
              href="#roles"
              className="hidden flex-shrink-0 items-center gap-1.5 rounded-full border border-white/15 px-4 py-2 text-xs font-bold text-slate-300 transition-colors hover:border-white/30 hover:text-white lg:inline-flex"
            >
              Role permissions →
            </a>
          </div>

          <div className="rounded-3xl border border-white/10 bg-[#0A0F1C] p-4 sm:p-6">
            <div className="grid grid-cols-1 items-stretch gap-2 lg:grid-cols-[1fr_76px_1fr_76px_1fr] lg:gap-0">
              <ArchZone step="01" title="Class data" badge="Per school">
                <ArchItem
                  title="Grade entry"
                  badge="Forms + CSV"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6M9 8h6M5 21h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v14a2 2 0 002 2z" />
                    </svg>
                  }
                >
                  Manual entry or validated CSV/Excel import, with missing values and scale differences caught at
                  the door.
                </ArchItem>
                <ArchItem
                  title="Subjects & terms"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4" />
                    </svg>
                  }
                >
                  Configurable grading scales, weightings and reporting periods, set once per class and reused
                  across terms.
                </ArchItem>
                <ArchItem
                  title="Attendance"
                  badge="Optional"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M8 7V3m8 4V3M4 11h16M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                    </svg>
                  }
                >
                  A second engagement signal where records allow it, folded into the risk model without becoming a
                  predictor of its own.
                </ArchItem>
                <ArchItem
                  title="Secure storage"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <ellipse cx="12" cy="5" rx="8" ry="3" />
                      <path d="M4 5v6c0 1.66 3.58 3 8 3s8-1.34 8-3V5M4 11v6c0 1.66 3.58 3 8 3s8-1.34 8-3v-6" />
                    </svg>
                  }
                >
                  Encrypted relational storage, role-scoped access and an audit trail for every change to a record.
                </ArchItem>
                <ArchItem
                  title="Data quality"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-3 9l1.8 1.8L16 11" />
                    </svg>
                  }
                >
                  Duplicate rows, absent marks and mismatched scales are flagged at import, so analytics never run
                  on silent errors.
                </ArchItem>
              </ArchZone>

              <ArchLink label="Grade feed" detail="Validated · encrypted" />

              <ArchZone step="02" title="AI analytics core" badge="Python">
                <ArchItem
                  title="Descriptive analytics"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M3 3v18h18M7 15l4-4 3 3 5-6" />
                    </svg>
                  }
                >
                  Means, medians, spread, grade distributions and subject or term comparisons — recomputed as marks
                  arrive.
                </ArchItem>
                <ArchItem
                  title="Trend detection"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
                    </svg>
                  }
                >
                  Rolling averages and simple regression flag improving or declining trajectories per learner and
                  subject.
                </ArchItem>
                <ArchItem
                  title="Risk model"
                  badge="Recall-first"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v4m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z" />
                    </svg>
                  }
                >
                  Logistic regression baseline through tree ensembles, compared against a current-average-only
                  baseline.
                </ArchItem>
                <ArchItem
                  title="Explainability"
                  badge="SHAP"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                      <circle cx="12" cy="12" r="3" />
                    </svg>
                  }
                >
                  Feature importance and per-student contributing factors, translated into plain language for staff.
                </ArchItem>
                <ArchItem
                  title="Insight layer"
                  badge="LLM"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M12 3a9 9 0 019 9 9 9 0 01-9 9 9 9 0 01-9-9 4.5 4.5 0 009 0 4.5 4.5 0 00-9 0" />
                    </svg>
                  }
                >
                  Short, role-aware summaries generated from computed results — never the source of the numbers.
                </ArchItem>
              </ArchZone>

              <ArchLink label="Insights" detail="RAG-grounded" />

              <ArchZone step="03" title="Operator surfaces" badge="Web + mobile">
                <ArchItem
                  title="Teacher console"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M4 5h7v6H4zm9 0h7v10h-7zM4 13h7v6H4zm9 4h7v2h-7z" />
                    </svg>
                  }
                >
                  Class overview, subject comparison and individual drill-down, with interventions and exportable
                  reports.
                </ArchItem>
                <ArchItem
                  title="Student dashboard"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M12 14l9-5-9-5-9 5 9 5zM12 14v7m-6-4l6 3 6-3" />
                    </svg>
                  }
                >
                  Personal progress, goals, strengths and next actions — personal growth framed without peer
                  ranking.
                </ArchItem>
                <ArchItem
                  title="Grounded chatbot"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M8 10h.01M12 10h.01M16 10h.01M21 12a9 9 0 01-9 9 9.9 9.9 0 01-4.255-.949L3 21l1.4-3.6A9 9 0 1121 12z" />
                    </svg>
                  }
                >
                  RAG over the student's own records, numbers computed by the system, guardrails for anything
                  outside academic support.
                </ArchItem>
                <ArchItem
                  title="Alerts & reports"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2c0 .5-.2 1-.6 1.4L4 17h5m6 0a3 3 0 11-6 0" />
                    </svg>
                  }
                >
                  Notifications for new grades, at-risk alerts and recommendations, plus term-end reports.
                </ArchItem>
                <ArchItem
                  title="Mobile access"
                  icon={
                    <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M7 4h10a2 2 0 012 2v12a2 2 0 01-2 2H7a2 2 0 01-2-2V6a2 2 0 012-2zm5 13h.01" />
                    </svg>
                  }
                >
                  Responsive screens for staff on laptops and students on phones, with lightweight charts for
                  low-bandwidth use.
                </ArchItem>
              </ArchZone>
            </div>

            <div className="mt-5 grid grid-cols-1 gap-4 border-t border-white/10 pt-5 sm:grid-cols-3">
              <div>
                <p className="text-[11px] font-semibold text-slate-200">Strict isolation</p>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                  Every chatbot retrieval is scoped to the authenticated student; other records are never in reach.
                </p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-slate-200">Computed, not generated</p>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                  Averages, gaps and required marks come from calculation; the model only puts them into words.
                </p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-slate-200">Human oversight</p>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                  Flags are support signals with reasons attached. Staff keep every decision about a learner.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── Safety & ethics ────────────────────────────────────────────────── */}
      <section id="safety" className="scroll-mt-24 border-y border-slate-200 bg-white px-4 py-16 sm:px-6 sm:py-24">
        <div className="mx-auto max-w-5xl">
          <div className="mb-12 text-center">
            <span className="text-xs font-bold uppercase tracking-widest text-slate-500">Safety & ethics</span>
            <h2 className="mt-2 text-3xl font-black tracking-tight text-slate-950">
              Built to support, not to label.
            </h2>
            <p className="mx-auto mt-2 max-w-md text-sm text-slate-500">
              The design follows the study's ethical framework: explainable flags, strict data isolation, and
              humans in charge.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
            {SAFETY.map((item, i) => (
              <Reveal key={item.title} delay={i * 50}>
                <div className="flex h-full flex-col justify-between rounded-2xl border border-slate-200/80 bg-slate-50 p-6 transition-all hover:border-yellow-500 hover:scale-[1.01]">
                  <div>
                    {item.icon}
                    <h3 className="mb-2 text-base font-black text-slate-900">{item.title}</h3>
                    <p className="text-xs leading-relaxed text-slate-500">{item.desc}</p>
                  </div>
                </div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* ── FAQ ────────────────────────────────────────────────────────────── */}
      <section id="faq" className="mx-auto max-w-3xl scroll-mt-24 px-4 py-16 sm:px-6 sm:py-24">
        <div className="mb-12 text-center">
          <span className="text-xs font-bold uppercase tracking-widest text-slate-500">FAQ</span>
          <h2 className="mt-2 text-3xl font-black tracking-tight text-slate-950">Common questions</h2>
        </div>
        <div className="space-y-3">
          {FAQ.map((item, idx) => (
            <div key={item.q} className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
              <button
                type="button"
                onClick={() => setActiveFaq(activeFaq === idx ? null : idx)}
                aria-expanded={activeFaq === idx}
                className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left text-sm font-bold text-slate-900 transition-colors hover:bg-slate-50"
              >
                <span>{item.q}</span>
                <span
                  className={`flex-shrink-0 text-lg font-black text-[#eab308] transition-transform duration-200 ${
                    activeFaq === idx ? "rotate-45" : ""
                  }`}
                >
                  +
                </span>
              </button>
              {activeFaq === idx && (
                <div className="border-t border-slate-100 bg-slate-50/60 px-5 pb-5 pt-3 text-sm leading-relaxed text-slate-500">
                  {item.a}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* ── CTA ────────────────────────────────────────────────────────────── */}
      <section className="relative mx-4 mb-10 overflow-hidden rounded-3xl sm:mx-6">
        <img
          src="/photos/campus-dusk.jpg"
          alt="School campus at golden hour"
          loading="lazy"
          className="absolute inset-0 h-full w-full object-cover"
        />
        <div className="absolute inset-0 bg-[#FFCC00]/90" />
        <div className="relative z-10 px-6 py-16 text-center">
          <h2 className="text-3xl font-black tracking-tight text-slate-950">Bring every mark into focus.</h2>
          <p className="mx-auto mt-3 max-w-md text-sm font-medium text-slate-800">
            Pilot ClassPulse with one department for a term — early alerts for staff, grounded guidance for
            students, and a full evaluation at the end.
          </p>
          <a
            href={PILOT_MAILTO}
            className="mt-8 inline-block rounded-full bg-slate-950 px-10 py-4 text-sm font-black text-white shadow-xl transition-all hover:scale-[1.02] hover:bg-slate-900"
          >
            Request a pilot →
          </a>
        </div>
      </section>

      {/* ── Footer ─────────────────────────────────────────────────────────── */}
      <footer className="bg-[#1C1C1C] px-4 py-10 sm:px-6">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-8 md:flex-row">
          <div>
            <div className="mb-3 flex items-center gap-3">
              <BrandMark className="h-10 w-10" inverse />
              <span className="text-sm font-black uppercase tracking-wider text-white">ClassPulse</span>
            </div>
            <p className="max-w-[220px] text-xs leading-relaxed text-slate-400">
              AI-supported performance analysis for schools. Decision support, not decision making.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-8 text-xs font-bold text-slate-400">
            <div className="space-y-2">
              <p className="mb-3 text-[10px] uppercase tracking-widest text-[#FFCC00]">Platform</p>
              <a href="#features" className="block transition-colors hover:text-white">Teacher analytics</a>
              <a href="#features" className="block transition-colors hover:text-white">Student dashboard</a>
              <a href="#assistant" className="block transition-colors hover:text-white">Grounded assistant</a>
              <a href="#architecture" className="block transition-colors hover:text-white">Architecture</a>
            </div>
            <div className="space-y-2">
              <p className="mb-3 text-[10px] uppercase tracking-widest text-[#FFCC00]">Research</p>
              <a href="#safety" className="block transition-colors hover:text-white">Safety & ethics</a>
              <a href="#architecture" className="block transition-colors hover:text-white">Analytics layer</a>
              <a href="#faq" className="block transition-colors hover:text-white">FAQ</a>
              <a href={PILOT_MAILTO} className="block transition-colors hover:text-white">Contact</a>
            </div>
          </div>
        </div>

        <div className="mx-auto mt-8 flex max-w-6xl flex-col items-center justify-between gap-3 border-t border-slate-800 pt-6 sm:flex-row">
          <p className="font-mono text-[10px] uppercase tracking-wider text-slate-500">
            Decision support · Not decision making
          </p>
          <p className="text-[10px] text-slate-500">© 2026 CLASSPULSE. ALL RIGHTS RESERVED.</p>
        </div>
      </footer>
    </div>
  );
}
