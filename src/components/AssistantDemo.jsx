import { useEffect, useMemo, useRef, useState } from "react";
import BrandMark from "./BrandMark";

const CONVERSATIONS = [
  {
    q: "Which subject should I focus on?",
    a: "Your **Mathematics** average is 62%, nine points below your other subjects. **Algebra** carries 38% of the next paper, so two 30-minute sessions a week would close most of the gap.",
    source: "From 6 assessments · Term 2",
  },
  {
    q: "What mark do I need to reach a B?",
    a: "You are at **68.4%** overall and a B needs **70%**. The next biology test is worth 25% of the term, so a **74%** on it puts you at 70.2%.",
    source: "Computed from term weightings",
  },
  {
    q: "Why did my physics grade drop?",
    a: "Physics fell from **81%** to **68%** between Test 1 and Test 2. Your practical held at 78%, but the written section dropped 19 points. That is where the marks went.",
    source: "From 4 physics assessments",
  },
];

function tokenize(text) {
  const chunks = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).filter(Boolean);
  const tokens = [];
  for (const chunk of chunks) {
    const strong = chunk.startsWith("**");
    const code = chunk.startsWith("`");
    const raw = strong ? chunk.slice(2, -2) : code ? chunk.slice(1, -1) : chunk;
    for (const piece of raw.split(/(\s+)/)) {
      if (piece) tokens.push({ text: piece, strong, code });
    }
  }
  return tokens;
}

function TypedAnswer({ text, start }) {
  const tokens = useMemo(() => tokenize(text), [text]);
  const [count, setCount] = useState(0);

  useEffect(() => {
    if (!start) {
      setCount(0);
      return;
    }
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      setCount(tokens.length);
      return;
    }
    let i = 0;
    const timer = setInterval(() => {
      i += 1;
      setCount(i);
      if (i >= tokens.length) clearInterval(timer);
    }, 34);
    return () => clearInterval(timer);
  }, [start, tokens.length]);

  return (
    <p className="text-[13px] leading-relaxed text-slate-200">
      {tokens.slice(0, count).map((token, i) =>
        token.strong ? (
          <strong key={i} className="font-semibold text-white">
            {token.text}
          </strong>
        ) : token.code ? (
          <code key={i} className="rounded bg-white/10 px-1 font-mono text-[12px] text-[#FFCC00]">
            {token.text}
          </code>
        ) : (
          <span key={i}>{token.text}</span>
        )
      )}
      {count < tokens.length && start && <span className="typing-caret" aria-hidden="true" />}
    </p>
  );
}

export default function AssistantDemo() {
  const [active, setActive] = useState(0);
  const [nonce, setNonce] = useState(0);
  const [inView, setInView] = useState(false);
  const [phase, setPhase] = useState("idle");
  const sectionRef = useRef(null);

  useEffect(() => {
    const el = sectionRef.current;
    if (!el) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setInView(true);
          observer.disconnect();
        }
      },
      { threshold: 0.3 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!inView) return;
    setPhase("thinking");
    const timer = setTimeout(() => setPhase("typing"), 620);
    return () => clearTimeout(timer);
  }, [inView, active, nonce]);

  const ask = (index) => {
    setActive(index);
    setNonce((n) => n + 1);
  };

  const conversation = CONVERSATIONS[active];
  const isThinking = phase === "thinking" || phase === "idle";

  return (
    <section id="assistant" className="scroll-mt-24 bg-[#F4F5F9] px-4 py-16 sm:px-6 sm:py-24">
      <div ref={sectionRef} className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-12 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <span className="eyebrow">The student assistant</span>
          <h2 className="mt-2 text-3xl font-black tracking-tight text-slate-950">Ask your own data.</h2>
          <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-500">
            Every answer is grounded in the student's own assessments. Figures are computed by the system; the
            model only explains them. Ask about a mark, a trend, or the next test.
          </p>

          <div className="mt-7 space-y-2.5">
            {CONVERSATIONS.map((c, i) => (
              <button
                key={c.q}
                type="button"
                onClick={() => ask(i)}
                className={`group flex w-full items-center gap-3 rounded-xl border px-4 py-3.5 text-left text-sm font-semibold transition-all ${
                  active === i
                    ? "border-slate-900 bg-white text-slate-950 shadow-sm"
                    : "border-slate-200 bg-white/70 text-slate-600 hover:border-slate-300 hover:bg-white"
                }`}
              >
                <span
                  className={`h-2 w-2 flex-shrink-0 rounded-[1px] transition-colors ${
                    active === i ? "bg-[#FFCC00]" : "bg-slate-300 group-hover:bg-slate-400"
                  }`}
                />
                <span className="flex-1">{c.q}</span>
                <svg
                  className={`h-3.5 w-3.5 flex-shrink-0 transition-transform ${
                    active === i ? "translate-x-0 text-slate-900" : "-translate-x-1 text-slate-300 group-hover:translate-x-0"
                  }`}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.5"
                  aria-hidden="true"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
                </svg>
              </button>
            ))}
          </div>

          <p className="mt-6 flex max-w-md items-start gap-2 text-[11px] leading-relaxed text-slate-500">
            <svg className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m5.6-4.02A11.96 11.96 0 0112 2.94a11.96 11.96 0 01-8.6 3.04A12.02 12.02 0 003 9c0 5.59 3.82 10.29 9 11.62C17.18 19.29 21 14.59 21 9c0-1.04-.13-2.05-.38-3.02z" />
            </svg>
            Sample conversation on a fictional record. AI guidance, not an official decision; wellbeing concerns
            are routed to a teacher.
          </p>
        </div>

        <div className="lg:col-span-7">
          <div className="mx-auto w-full max-w-[560px] overflow-hidden rounded-3xl border border-slate-200 bg-[#0B0F1A] shadow-2xl shadow-slate-900/20">
            <div className="flex items-center justify-between gap-3 border-b border-white/10 px-5 py-4">
              <div className="flex items-center gap-2.5">
                <BrandMark className="h-8 w-8" inverse />
                <div>
                  <p className="text-xs font-black text-white">ClassPulse Assistant</p>
                  <p className="mt-0.5 flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-wider text-slate-500">
                    <span className="h-1 w-1 rounded-full bg-emerald-400" />
                    Grounded · Year 11 · Term 2
                  </p>
                </div>
              </div>
              <span className="rounded border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-wider text-slate-400">
                RAG
              </span>
            </div>

            <div className="min-h-[270px] space-y-4 bg-[#080C15] px-5 py-5 sm:min-h-[330px]">
              <div className="flex gap-2.5">
                <BrandMark className="mt-0.5 h-6 w-6 flex-shrink-0" />
                <div className="max-w-[88%] rounded-2xl rounded-tl-md border border-white/10 bg-white/[0.05] px-4 py-3 text-[13px] leading-relaxed text-slate-300">
                  Hi Amina — ask me about your marks, trends, or what to study next. I can only see your own
                  records.
                </div>
              </div>

              <div className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl rounded-tr-md bg-[#FFCC00] px-4 py-2.5 text-[13px] font-semibold leading-snug text-slate-950">
                  {conversation.q}
                </div>
              </div>

              <div className="flex gap-2.5">
                <BrandMark className="mt-0.5 h-6 w-6 flex-shrink-0" />
                <div className="min-w-0 max-w-[88%]">
                  <div className="rounded-2xl rounded-tl-md border border-white/10 bg-white/[0.05] px-4 py-3">
                    {isThinking ? (
                      <div className="flex items-center gap-1.5 py-1" aria-label="Assistant is typing">
                        <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[#FFCC00]" />
                        <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[#FFCC00]" style={{ animationDelay: "0.15s" }} />
                        <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[#FFCC00]" style={{ animationDelay: "0.3s" }} />
                      </div>
                    ) : (
                      <TypedAnswer key={`${active}-${nonce}`} text={conversation.a} start={phase === "typing"} />
                    )}
                  </div>
                  {!isThinking && (
                    <p className="mt-2 flex items-center gap-1.5 px-1 font-mono text-[9px] uppercase tracking-wider text-slate-500">
                      <svg className="h-3 w-3 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m5.6-4.02A11.96 11.96 0 0112 2.94a11.96 11.96 0 01-8.6 3.04A12.02 12.02 0 003 9c0 5.59 3.82 10.29 9 11.62C17.18 19.29 21 14.59 21 9c0-1.04-.13-2.05-.38-3.02z" />
                      </svg>
                      {conversation.source} · computed by ClassPulse
                    </p>
                  )}
                </div>
              </div>
            </div>

            <div className="border-t border-white/10 bg-[#0B0F1A] p-3">
              <div className="flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.04] py-2 pl-4 pr-2">
                <span className="flex-1 truncate text-xs text-slate-500">Ask about a subject, a mark, or a goal…</span>
                <span className="grid h-7 w-7 place-items-center rounded-full bg-[#FFCC00] text-slate-950">
                  <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" aria-hidden="true">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 12h14m-6-6l6 6-6 6" />
                  </svg>
                </span>
              </div>
              <p className="mt-2 text-center font-mono text-[8px] uppercase tracking-[0.14em] text-slate-600">
                AI responses may be imperfect · verify with your teacher
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
