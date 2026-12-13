import { useState } from "react";
import { safeLinkProps } from "../markdownConfig";
import Markdown from "./Markdown";

// Where did this answer come from? (shown only once the answer is complete)
function Origin({ message }) {
  const notes = message.sources?.length > 0;
  const web = message.web_sources?.length > 0;
  if (message.mode === "ai") {
    if (notes && web) return <span className="badge ai">From your notes + web sources + AI</span>;
    if (notes) return <span className="badge ai">From your notes + AI</span>;
    if (web) return <span className="badge web">From web sources + AI</span>;
    return <span className="badge general">AI general knowledge (not from your notes)</span>;
  }
  if (message.mode === "web") return <span className="badge web">Web excerpts (AI is switched off)</span>;
  if (message.mode === "extractive") return <span className="badge rule_based">Matching passages from your notes</span>;
  return null;
}

function WebSources({ items }) {
  const anyCited = items.some((w) => w.cited);
  return (
    <div className="web-sources">
      <strong>{anyCited ? "Web sources" : "Sources consulted"}</strong>
      <ol>
        {items.map((w) => (
          <li key={w.url}>
            {/* only real http(s) links become clickable, and they open in a new tab */}
            <a {...safeLinkProps(w.url)}>{w.title}</a>
            {w.site && w.site !== w.title && <span className="muted"> ({w.site})</span>}
          </li>
        ))}
      </ol>
    </div>
  );
}

// The AI's answer is rendered as Markdown through a safe renderer (no raw HTML, no images).
// Never use dangerouslySetInnerHTML for model output: it is untrusted.
export default function ChatMessage({ message }) {
  const [open, setOpen] = useState(false);
  const isUser = message.role === "user";
  const streaming = Boolean(message.streaming);
  const asMarkdown = !isUser && message.mode === "ai" && message.content;

  // Waiting for the first words
  if (streaming && !message.content) {
    return (
      <div className="msg bot">
        <div className="bubble typing">
          {message.status || "Thinking"}
          <span className="dots" />
        </div>
      </div>
    );
  }

  return (
    <div className={`msg ${isUser ? "user" : "bot"}`}>
      {/* dir="auto": right-to-left languages (Arabic, Urdu...) are laid out correctly */}
      <div className={`bubble ${asMarkdown ? "rich" : ""}`} dir={asMarkdown ? undefined : "auto"}>
        {asMarkdown ? <Markdown>{message.content}</Markdown> : message.content}
        {streaming && <span className="cursor" aria-hidden="true" />}
      </div>
      {!isUser && !streaming && <Origin message={message} />}
      {!isUser && !streaming && message.notice && <div className="notice small">{message.notice}</div>}
      {!isUser && !streaming && message.timing && (
        <div className="timing muted">
          {(message.timing.total / 1000).toFixed(1)}s total
          {message.timing.firstWord != null && ` (first words after ${(message.timing.firstWord / 1000).toFixed(1)}s)`}
        </div>
      )}
      {!isUser && !streaming && message.web_sources?.length > 0 && <WebSources items={message.web_sources} />}
      {!isUser && !streaming && message.search_suggestions && (
        // Google requires its "Search Suggestions" to be shown when its Search was used. Sandboxed: no scripts.
        <iframe
          className="search-suggestions"
          title="Google Search suggestions"
          sandbox="allow-popups allow-popups-to-escape-sandbox"
          srcDoc={`<base target="_blank">${message.search_suggestions}`}
        />
      )}
      {!isUser && !streaming && message.sources?.length > 0 && (
        <div className="sources">
          <button className="link" onClick={() => setOpen(!open)}>
            {open ? "Hide" : "Show"} notes used ({message.sources.length})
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
