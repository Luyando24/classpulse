import { cloneElement, useCallback, useEffect, useMemo, useRef, useState } from "react";
import BrandMark from "../BrandMark";
import { api } from "../../lib/api";

function inlineTokens(text) {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`]+`)/g).filter(Boolean);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={i} className="font-semibold text-white">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code key={i} className="rounded bg-white/10 px-1 font-mono text-[12px] text-[#FFCC00]">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={i}>{part.slice(1, -1)}</em>;
    }
    return <span key={i}>{part}</span>;
  });
}

const TABLE_SEP = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;

function tableRow(line) {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

function Markdown({ content, caret }) {
  const lines = content.replace(/\r/g, "").split("\n");
  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i += 1;
      continue;
    }
    if (line.includes("|") && i + 1 < lines.length && TABLE_SEP.test(lines[i + 1])) {
      const header = tableRow(line);
      const rows = [];
      let j = i + 2;
      while (j < lines.length && lines[j].includes("|") && lines[j].trim()) {
        rows.push(tableRow(lines[j]));
        j += 1;
      }
      blocks.push(
        <div key={blocks.length} className="my-2 overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr>
                {header.map((h, k) => (
                  <th key={k} className="border-b border-white/15 px-2 py-1 font-bold text-slate-200">
                    {inlineTokens(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, ri) => (
                <tr key={ri}>
                  {r.map((c, ci) => (
                    <td key={ci} className="border-b border-white/5 px-2 py-1 text-slate-300">
                      {inlineTokens(c)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      i = j;
      continue;
    }
    if (/^\s*[-*]\s+/.test(line)) {
      const items = [];
      let j = i;
      while (j < lines.length && /^\s*[-*]\s+/.test(lines[j])) {
        items.push(lines[j].replace(/^\s*[-*]\s+/, ""));
        j += 1;
      }
      blocks.push(
        <ul key={blocks.length} className="my-1.5 list-disc space-y-0.5 pl-4">
          {items.map((t, k) => (
            <li key={k}>{inlineTokens(t)}</li>
          ))}
        </ul>
      );
      i = j;
      continue;
    }
    if (/^\s*\d+[.)]\s+/.test(line)) {
      const items = [];
      let j = i;
      while (j < lines.length && /^\s*\d+[.)]\s+/.test(lines[j])) {
        items.push(lines[j].replace(/^\s*\d+[.)]\s+/, ""));
        j += 1;
      }
      blocks.push(
        <ol key={blocks.length} className="my-1.5 list-decimal space-y-0.5 pl-4">
          {items.map((t, k) => (
            <li key={k}>{inlineTokens(t)}</li>
          ))}
        </ol>
      );
      i = j;
      continue;
    }
    if (/^#{1,4}\s+/.test(line)) {
      blocks.push(
        <p key={blocks.length} className="mt-2 font-bold first:mt-0 text-white">
          {inlineTokens(line.replace(/^#{1,4}\s+/, ""))}
        </p>
      );
      i += 1;
      continue;
    }
    blocks.push(
      <p key={blocks.length} className="my-1 first:mt-0 last:mb-0">
        {inlineTokens(line)}
      </p>
    );
    i += 1;
  }
  if (caret && blocks.length) {
    const last = blocks[blocks.length - 1];
    blocks[blocks.length - 1] = cloneElement(last, {}, ...[].concat(last.props.children, <span key="caret" className="typing-caret" aria-hidden="true" />));
  }
  return <div className="text-[13px] leading-relaxed text-slate-200">{blocks}</div>;
}

function cleanPartial(text) {
  let out = text;
  if ((out.match(/\*\*/g) || []).length % 2 === 1) {
    const idx = out.lastIndexOf("**");
    out = out.slice(0, idx) + out.slice(idx + 2);
  }
  const singles = (out.replace(/\*\*/g, "").match(/\*/g) || []).length;
  if (singles % 2 === 1) {
    const idx = out.lastIndexOf("*");
    out = out.slice(0, idx) + out.slice(idx + 1);
  }
  if ((out.match(/`/g) || []).length % 2 === 1) {
    const idx = out.lastIndexOf("`");
    out = out.slice(0, idx) + out.slice(idx + 1);
  }
  return out;
}

function TypedText({ content, onProgress }) {
  const words = useMemo(() => content.split(/(\s+)/).filter(Boolean), [content]);
  const [count, setCount] = useState(0);

  useEffect(() => {
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      setCount(words.length);
      onProgress?.();
      return;
    }
    let i = 0;
    setCount(0);
    const timer = setInterval(() => {
      i += 1;
      setCount(i);
      onProgress?.();
      if (i >= words.length) clearInterval(timer);
    }, 26);
    return () => clearInterval(timer);
  }, [words, onProgress]);

  const typing = count < words.length;
  const visible = typing ? cleanPartial(words.slice(0, count).join("")) : content;
  return <Markdown content={visible} caret={typing} />;
}

function ChatIcon({ closed }) {
  if (!closed) {
    return (
      <svg className="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" aria-hidden="true">
        <path strokeLinecap="round" d="M6 6l12 12M18 6L6 18" />
      </svg>
    );
  }
  return (
    <svg className="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M8 10h.01M12 10h.01M16 10h.01M21 12a9 9 0 01-9 9 9.9 9.9 0 01-4.255-.949L3 21l1.4-3.6A9 9 0 1121 12z"
      />
    </svg>
  );
}

export default function ChatWidget({ firstName = "there", chatConsent = false, subjectName = "" }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [consent, setConsent] = useState(!!chatConsent);
  const [consentBusy, setConsentBusy] = useState(false);
  const idRef = useRef(0);
  const scrollRef = useRef(null);
  const inputRef = useRef(null);

  const scrollToBottom = useCallback(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, []);

  useEffect(() => {
    if (open) {
      scrollToBottom();
      inputRef.current?.focus();
    }
  }, [open, scrollToBottom]);

  useEffect(() => {
    scrollToBottom();
  }, [messages.length, sending, scrollToBottom]);

  const nextId = () => {
    idRef.current += 1;
    return idRef.current;
  };

  async function send(text) {
    const message = (text ?? input).trim();
    if (!message || sending) return;
    setInput("");
    setMessages((list) => [...list, { id: nextId(), role: "user", content: message }]);
    setSending(true);
    try {
      const res = await api("/student/me/chat", { method: "POST", body: { message } });
      setMessages((list) => [
        ...list,
        { id: nextId(), role: "assistant", content: res.reply || "", sources: res.sources || [], animate: true },
      ]);
    } catch (err) {
      const content =
        err.status === 429 ? err.message : "Sorry, I could not reach the assistant just now. Please try again.";
      setMessages((list) => [...list, { id: nextId(), role: "assistant", content, sources: [], animate: true }]);
    } finally {
      setSending(false);
    }
  }

  async function toggleConsent(next) {
    setConsent(next);
    setConsentBusy(true);
    try {
      await api("/student/me/consent", { method: "PUT", body: { chat_consent: next } });
    } catch {
      setConsent(!next);
    } finally {
      setConsentBusy(false);
    }
  }

  const suggestions = [
    subjectName ? `How am I doing in ${subjectName}?` : "How am I doing overall?",
    "Where should I focus this week?",
    "What do I need on my next test to get 70%?",
  ];

  return (
    <div className="fixed bottom-5 right-5 z-40 flex flex-col items-end gap-3">
      <section
        aria-label="Study assistant"
        className={`${open ? "flex" : "hidden"} h-[540px] max-h-[calc(100vh-7rem)] w-[min(380px,calc(100vw-2.5rem))] flex-col overflow-hidden rounded-2xl border border-slate-800 bg-[#0B0F1A] text-white shadow-2xl shadow-slate-900/30`}
      >
        <div className="flex items-center gap-2.5 border-b border-white/10 px-4 py-3">
          <BrandMark className="h-7 w-7" inverse />
          <div className="min-w-0 flex-1">
            <p className="text-xs font-black text-white">Study assistant</p>
            <p className="mt-0.5 flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-wider text-slate-500">
              <span className="h-1 w-1 rounded-full bg-emerald-400" aria-hidden="true" />
              Grounded in your records
            </p>
          </div>
          <button
            type="button"
            onClick={() => setOpen(false)}
            aria-label="Close assistant"
            className="grid h-7 w-7 place-items-center rounded-lg text-slate-400 transition hover:bg-white/10 hover:text-white"
          >
            <ChatIcon closed={false} />
          </button>
        </div>

        <p className="border-b border-white/10 bg-white/[0.03] px-4 py-2 text-[10px] leading-relaxed text-slate-400">
          You are chatting with an AI study assistant. It can make mistakes, so check important things with your teacher.
        </p>

        <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto bg-[#080C15] px-4 py-4">
          <div className="flex gap-2">
            <BrandMark className="mt-0.5 h-5 w-5 flex-shrink-0" />
            <div className="max-w-[88%] rounded-2xl rounded-tl-md border border-white/10 bg-white/[0.05] px-3.5 py-2.5 text-[13px] leading-relaxed text-slate-300">
              Hi {firstName} — ask me about your marks, trends, or what to study next. I can only see your own records.
            </div>
          </div>

          {messages.length === 0 && (
            <div className="flex flex-col items-end gap-1.5 pt-1">
              {suggestions.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => send(s)}
                  className="max-w-[92%] rounded-full border border-white/15 bg-white/[0.04] px-3.5 py-1.5 text-left text-[12px] text-slate-200 transition hover:border-[#FFCC00]/50 hover:text-white"
                >
                  {s}
                </button>
              ))}
            </div>
          )}

          {messages.map((msg) =>
            msg.role === "user" ? (
              <div key={msg.id} className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl rounded-tr-md bg-[#FFCC00] px-3.5 py-2 text-[13px] font-semibold leading-snug text-slate-950">
                  {msg.content}
                </div>
              </div>
            ) : (
              <div key={msg.id} className="flex gap-2">
                <BrandMark className="mt-0.5 h-5 w-5 flex-shrink-0" />
                <div className="min-w-0 max-w-[88%]">
                  <div className="rounded-2xl rounded-tl-md border border-white/10 bg-white/[0.05] px-3.5 py-2.5">
                    <TypedText content={msg.content} onProgress={scrollToBottom} />
                  </div>
                  {msg.sources?.length > 0 && (
                    <div className="mt-1.5 space-y-1">
                      {msg.sources.map((s, i) => (
                        <a
                          key={i}
                          href={s.url}
                          target="_blank"
                          rel="noreferrer"
                          className="block rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5 text-[11px] leading-snug text-slate-300 transition hover:border-[#FFCC00]/40 hover:text-white"
                        >
                          <span className="font-semibold text-[#FFCC00]">{s.title || s.url}</span>
                          {s.snippet && (
                            <span className="mt-0.5 block text-slate-400">
                              {s.snippet.length > 130 ? `${s.snippet.slice(0, 130)}…` : s.snippet}
                            </span>
                          )}
                        </a>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )
          )}

          {sending && (
            <div className="flex gap-2">
              <BrandMark className="mt-0.5 h-5 w-5 flex-shrink-0" />
              <div className="rounded-2xl rounded-tl-md border border-white/10 bg-white/[0.05] px-3.5 py-3" aria-label="Assistant is typing">
                <div className="flex items-center gap-1.5">
                  <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[#FFCC00]" />
                  <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[#FFCC00]" style={{ animationDelay: "0.15s" }} />
                  <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[#FFCC00]" style={{ animationDelay: "0.3s" }} />
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="border-t border-white/10 bg-[#0B0F1A] p-3">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
            className="flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.05] py-1.5 pl-4 pr-1.5"
          >
            <input
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              maxLength={1000}
              aria-label="Message the study assistant"
              placeholder="Ask about a subject or a mark…"
              className="min-w-0 flex-1 bg-transparent text-[13px] text-white placeholder-slate-500 outline-none"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              aria-label="Send message"
              className="grid h-8 w-8 flex-shrink-0 place-items-center rounded-full bg-[#FFCC00] text-slate-950 transition hover:bg-[#FFD200] disabled:opacity-40"
            >
              <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" aria-hidden="true">
                <path strokeLinecap="round" strokeLinejoin="round" d="M5 12h14m-6-6l6 6-6 6" />
              </svg>
            </button>
          </form>
          <label className="mt-2 flex cursor-pointer items-center gap-2 px-1 text-[11px] text-slate-400">
            <input
              type="checkbox"
              checked={consent}
              disabled={consentBusy}
              onChange={(e) => toggleConsent(e.target.checked)}
              className="h-3.5 w-3.5 accent-[#FFCC00]"
            />
            Save my chat history
            <span className="ml-auto font-mono text-[9px] uppercase tracking-wider text-slate-600">
              {consent ? "History on" : "Not saved"}
            </span>
          </label>
        </div>
      </section>

      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-label={open ? "Close study assistant" : "Open study assistant"}
        aria-expanded={open}
        className="grid h-14 w-14 place-items-center rounded-full bg-[#0B0F1A] text-[#FFCC00] shadow-xl shadow-slate-900/30 ring-1 ring-white/10 transition-transform hover:scale-105"
      >
        <ChatIcon closed={!open} />
      </button>
    </div>
  );
}
