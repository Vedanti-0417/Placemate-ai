import { useState } from "react";
import Markdown from "./Markdown";

// Where did this answer come from?
function Origin({ message }) {
  if (message.mode === "ai") {
    return message.sources?.length > 0
      ? <span className="badge ai">From your notes + AI</span>
      : <span className="badge general">AI general knowledge (not from your notes)</span>;
  }
  if (message.mode === "extractive") return <span className="badge rule_based">Matching passages from your notes</span>;
  return null;
}

// The AI's answer is rendered as Markdown through a safe renderer (no raw HTML, no images).
// Never use dangerouslySetInnerHTML for model output: it is untrusted.
export default function ChatMessage({ message }) {
  const [open, setOpen] = useState(false);
  const isUser = message.role === "user";
  const asMarkdown = !isUser && message.mode === "ai";
  return (
    <div className={`msg ${isUser ? "user" : "bot"}`}>
      {/* dir="auto": right-to-left languages (Arabic, Urdu...) are laid out correctly */}
      <div className={`bubble ${asMarkdown ? "rich" : ""}`} dir={asMarkdown ? undefined : "auto"}>
        {asMarkdown ? <Markdown>{message.content}</Markdown> : message.content}
      </div>
      {!isUser && <Origin message={message} />}
      {!isUser && message.notice && <div className="notice small">{message.notice}</div>}
      {!isUser && message.timing && (
        <div className="timing muted">
          {(message.timing.total / 1000).toFixed(1)}s total (notes search {message.timing.search} ms, AI {(message.timing.ai / 1000).toFixed(1)}s)
        </div>
      )}
      {!isUser && message.sources?.length > 0 && (
        <div className="sources">
          <button className="link" onClick={() => setOpen(!open)}>
            {open ? "Hide" : "Show"} sources ({message.sources.length})
          </button>
          {open && (
            <ol>
              {message.sources.map((s) => (
                <li key={s.ref} value={s.ref} dir="auto">
                  <strong>{s.title}</strong>: <span className="muted">{s.snippet}...</span>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </div>
  );
}
