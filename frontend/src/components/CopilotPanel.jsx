import { useEffect, useRef, useState } from "react";
import * as api from "../api.js";

const PERSONAS = {
  general: {
    label: "General Q&A",
    suggestions: [
      "What equipment has been ingested so far?",
      "Summarize everything known about P-104.",
    ],
  },
  maint: {
    label: "Maintenance & RCA",
    suggestions: [
      "Why does P-104 keep failing?",
      "Build an RCA hypothesis from the work order history.",
    ],
  },
  compliance: {
    label: "Compliance",
    suggestions: [
      "Are there any documented compliance gaps?",
      "Is there a root cause analysis on file for the last failure?",
    ],
  },
};

function renderAnswer(html) {
  // The backend returns <cite data-doc="..." data-page="..."> tags already
  // resolved to real page numbers -- render as-is, citations are styled via CSS.
  return { __html: html };
}

export default function CopilotPanel({ pendingQuestion }) {
  const [persona, setPersona] = useState("general");
  const [messages, setMessages] = useState([
    {
      role: "bot",
      html: "Ask me anything about the documents you've ingested — I'll answer with citations that point to the exact source and page. Try a suggestion below, or upload a PDF first in the Documents tab.",
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const chatRef = useRef(null);

  useEffect(() => {
    if (chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight;
  }, [messages]);

  useEffect(() => {
    if (pendingQuestion) {
      setPersona(pendingQuestion.persona);
      send(pendingQuestion.question, pendingQuestion.persona);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingQuestion]);

  async function send(text, personaOverride) {
    const q = (text ?? input).trim();
    if (!q || busy) return;
    const p = personaOverride ?? persona;
    setMessages((m) => [...m, { role: "user", text: q }]);
    setInput("");
    setBusy(true);
    setMessages((m) => [...m, { role: "loading", text: "Retrieving context + generating answer…" }]);

    try {
      const data = await api.ask(q, p);
      setMessages((m) => {
        const withoutLoading = m.filter((x) => x.role !== "loading");
        return [
          ...withoutLoading,
          {
            role: "bot",
            html: data.answer,
            confidence: data.confidence,
            retrieved: data.retrieved,
          },
        ];
      });
    } catch (e) {
      setMessages((m) => {
        const withoutLoading = m.filter((x) => x.role !== "loading");
        return [...withoutLoading, { role: "error", text: "Could not reach the API. Is the backend running?" }];
      });
    }
    setBusy(false);
  }

  const confColor = { High: "teal", Medium: "amber", Low: "coral" };

  return (
    <div className="card">
      <div className="personas">
        {Object.entries(PERSONAS).map(([key, p]) => (
          <button
            key={key}
            className={"persona" + (persona === key ? " sel " + key : "")}
            onClick={() => setPersona(key)}
          >
            {p.label}
          </button>
        ))}
      </div>

      <div className="suggestions">
        {PERSONAS[persona].suggestions.map((s) => (
          <button key={s} className="sugg" onClick={() => send(s)}>
            {s}
          </button>
        ))}
      </div>

      <div className="chat" ref={chatRef}>
        {messages.map((m, i) => {
          if (m.role === "user") return <div key={i} className="msg user">{m.text}</div>;
          if (m.role === "loading") return <div key={i} className="msg bot loading">{m.text}</div>;
          if (m.role === "error") return <div key={i} className="msg bot error">{m.text}</div>;
          return (
            <div key={i} className="msg bot">
              <div dangerouslySetInnerHTML={renderAnswer(m.html)} />
              {m.confidence && (
                <span
                  className="conf"
                  style={{
                    background: `var(--${confColor[m.confidence] || "amber"}-dim)`,
                    color: `var(--${confColor[m.confidence] || "amber"})`,
                  }}
                >
                  Confidence: {m.confidence}
                </span>
              )}
              {m.retrieved && m.retrieved.length > 0 && (
                <div className="retrieved">
                  Retrieved: {m.retrieved.map((r) => `${r.doc} p.${r.page} (${r.score})`).join(" · ")}
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="inputRow">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder={`Ask a question (${PERSONAS[persona].label})…`}
        />
        <button disabled={busy} onClick={() => send()}>
          Ask
        </button>
      </div>
    </div>
  );
}
