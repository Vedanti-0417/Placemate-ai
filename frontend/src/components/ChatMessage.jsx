import { useState } from "react";

// NOTE: we render the AI's text as plain text (React escapes it). Never use dangerouslySetInnerHTML
// for model output: it is untrusted and could contain HTML/script.
export default function ChatMessage({ message }) {
  const [open, setOpen] = useState(false);
  const isUser = message.role === "user";
  return (
    <div className={`msg ${isUser ? "user" : "bot"}`}>
      <div className="bubble">{message.content}</div>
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
                <li key={s.ref} value={s.ref}>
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
