import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import ChatMessage from "../components/ChatMessage";
import DocumentPanel from "../components/DocumentPanel";
import Header from "../components/Header";

// The coach answers in whatever language the question is written in
const STARTERS = [
  "Explain deadlock and how to prevent it",
  "डेडलॉक क्या है और इसे कैसे रोकें?",
  "नॉर्मलायझेशन म्हणजे काय? उदाहरणासह सांगा",
  "Process vs thread: give me an interview-ready answer",
];

export default function Coach() {
  const { logout } = useAuth();
  const [documents, setDocuments] = useState([]);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [web, setWeb] = useState(true); // may the coach look at web sources when the notes do not cover a question?
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  const loadDocs = useCallback(async () => {
    try {
      setDocuments(await api.listDocuments());
    } catch (err) {
      if (err.status === 401) logout();
    }
  }, [logout]);

  useEffect(() => {
    loadDocs();
    api.chatHistory().then(setMessages).catch(() => {});
  }, [loadDocs]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  const send = async (text) => {
    const message = text.trim();
    if (!message || busy) return;
    setError("");
    setInput("");
    setBusy(true);
    const id = `bot-${Date.now()}`;
    setMessages((m) => [
      ...m,
      { id: `tmp-${Date.now()}`, role: "user", content: message },
      { id, role: "assistant", content: "", mode: "ai", streaming: true, status: "", sources: [], web_sources: [] },
    ]);
    const update = (patch) => setMessages((m) => m.map((x) => (x.id === id ? { ...x, ...patch } : x)));
    const started = performance.now();
    let shown = "";
    let firstWord = null;
    const finish = (res) =>
      update({
        content: res.answer, sources: res.sources, web_sources: res.web_sources, search_suggestions: res.search_suggestions,
        notice: res.notice, mode: res.mode, streaming: false, status: "",
        timing: { total: performance.now() - started, firstWord },
      });
    try {
      // Words appear as the AI writes them, instead of one long wait
      const res = await api.chatStream(message, {
        web,
        onEvent: (name, data) => {
          if (name === "status") update({ status: data.message });
          if (name === "delta") {
            if (firstWord === null) firstWord = performance.now() - started;
            shown += data.text;
            update({ content: shown });
          }
        },
      });
      finish(res);
    } catch (err) {
      if (err.status === 401) {
        logout();
      } else if (err.status === 0 && !shown) {
        // streaming could not start (for example a proxy blocking it): ask for the whole answer instead
        try {
          finish(await api.chat(message, web));
        } catch (err2) {
          setMessages((m) => m.filter((x) => x.id !== id));
          setError(err2.message);
        }
      } else if (shown) {
        update({ streaming: false, status: "", notice: err.message }); // keep what already arrived
      } else {
        setMessages((m) => m.filter((x) => x.id !== id));
        setError(err.message);
      }
    } finally {
      setBusy(false);
    }
  };

  const clear = async () => {
    if (!window.confirm("Clear the whole conversation?")) return;
    await api.clearChat();
    setMessages([]);
  };

  return (
    <div className="container">
      <Header />
      <div className="coach-layout">
        <DocumentPanel documents={documents} onChanged={loadDocs} />

        <div className="card chat">
          <div className="chat-head">
            <h2>Interview coach</h2>
            {messages.length > 0 && <button className="link danger" onClick={clear}>Clear chat</button>}
          </div>

          <div className="messages">
            {messages.length === 0 && (
              <div className="empty">
                <p className="muted">
                  {documents.length === 0
                    ? "Upload your notes on the left for answers based on them, or just ask any question."
                    : "Ask anything, in any language. Answers use your notes when they are relevant. Try one:"}
                </p>
                <div className="chips">
                  {STARTERS.map((s) => (
                    <button key={s} className="chip-btn" onClick={() => send(s)} disabled={busy}>{s}</button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((m) => <ChatMessage key={m.id} message={m} />)}
            <div ref={bottomRef} />
          </div>

          {error && <div className="error">{error}</div>}
          <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(input); }}>
            <input value={input} onChange={(e) => setInput(e.target.value)} maxLength={2000} placeholder="Ask in any language..." dir="auto" lang="" />
            <button disabled={busy || !input.trim()}>Send</button>
          </form>
          <label className="web-toggle">
            <input type="checkbox" checked={web} onChange={(e) => setWeb(e.target.checked)} />
            Search the web (Wikipedia, Stack Overflow) when my notes don&apos;t cover the question
          </label>
        </div>
      </div>
    </div>
  );
}
