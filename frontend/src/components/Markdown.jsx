import { useState } from "react";
import ReactMarkdown from "react-markdown";
import { markdownProps, safeLinkProps } from "../markdownConfig";

function textOf(node) {
  if (node == null || typeof node === "boolean") return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(textOf).join("");
  return textOf(node.props?.children);
}

// A code block with a Copy button, like ChatGPT
function CodeBlock({ children }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(textOf(children).replace(/\n$/, ""));
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard blocked: ignore */
    }
  };
  return (
    <div className="codeblock">
      <button type="button" className="copy-btn" onClick={copy}>{copied ? "Copied" : "Copy"}</button>
      <pre dir="ltr">{children}</pre>
    </div>
  );
}

export default function Markdown({ children }) {
  return (
    <div className="markdown" dir="auto">
      <ReactMarkdown
        {...markdownProps}
        components={{
          a: ({ href, children: kids }) => <a {...safeLinkProps(href)}>{kids}</a>,
          pre: ({ children: kids }) => <CodeBlock>{kids}</CodeBlock>,
          table: ({ children: kids }) => <div className="table-scroll"><table>{kids}</table></div>,
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
