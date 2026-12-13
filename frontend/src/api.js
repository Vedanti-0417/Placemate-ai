// All backend calls live here, so components stay simple.
// ?? (not ||): an EMPTY value means "same site" (used behind nginx); only a missing value uses the dev default
const BASE_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
const TOKEN_KEY = "placemate_token";

import { createSSEParser } from "./sse";
import { createWaker } from "./serverWake";

// Waits patiently for a sleeping free-tier backend instead of failing straight away
const waker = createWaker({ baseUrl: BASE_URL });
export const serverStatus = {
  subscribe: waker.subscribe,
  get: waker.getStatus,
  wake: waker.ensureAwake,
};

const DEFAULT_TIMEOUT_MS = 60_000;
const SLOW_TIMEOUT_MS = 150_000; // AI answers and uploads can legitimately take a while

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t) => localStorage.setItem(TOKEN_KEY, t);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

async function request(path, { method = "GET", body, timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
  await waker.ensureAwake(); // if the server was asleep we wait here, and the banner explains why
  const headers = {};
  const isForm = body instanceof FormData;
  // For FormData the browser sets Content-Type (with boundary) automatically
  if (body && !isForm) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      method,
      headers,
      body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
      signal: controller.signal,
    });
  } catch (e) {
    // fetch only throws when no usable response arrived at all
    waker.invalidate(); // check the server again before the next request
    const timedOut = e?.name === "AbortError";
    const err = new Error(
      timedOut
        ? "This is taking too long. The server may be busy or restarting; please try again in a minute."
        : "Could not reach the server. It may be restarting, so please wait a minute and try again."
    );
    err.status = 0;
    throw err;
  } finally {
    clearTimeout(timer);
  }

  if (res.status < 500) waker.markOk();
  if (res.status === 204) return null;

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    // FastAPI returns detail as a string, or a list for validation errors
    let detail = Array.isArray(data.detail)
      ? data.detail.map((d) => d.msg).join(", ")
      : data.detail || "Something went wrong";
    // A reference the owner can search for in the server logs
    if (res.status >= 500 && data.request_id) detail += ` (ref ${data.request_id})`;
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return data;
}

// Streaming chat: the answer arrives piece by piece. onEvent(name, data) is called for each server event
// ("status", "delta", "final", "error"). Resolves with the final response.
async function chatStream(message, { web = true, onEvent = () => {} } = {}) {
  await waker.ensureAwake();
  const headers = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const controller = new AbortController();
  let idle;
  const resetIdle = () => {
    clearTimeout(idle); // if the server goes silent for too long, give up instead of waiting forever
    idle = setTimeout(() => controller.abort(), SLOW_TIMEOUT_MS);
  };

  let final = null;
  let failure = null;
  const parser = createSSEParser((name, data) => {
    if (name === "final") final = data;
    if (name === "error") failure = data.detail || "Something went wrong";
    onEvent(name, data);
  });

  try {
    resetIdle();
    let res;
    try {
      res = await fetch(`${BASE_URL}/api/chat/stream`, {
        method: "POST", headers, body: JSON.stringify({ message, web }), signal: controller.signal,
      });
    } catch {
      waker.invalidate();
      const err = new Error("Could not reach the server. It may be restarting, so please wait a minute and try again.");
      err.status = 0;
      throw err;
    }
    if (!res.ok || !res.body) {
      const data = await res.json().catch(() => ({}));
      const err = new Error(Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join(", ") : data.detail || "Something went wrong");
      err.status = res.status;
      throw err;
    }
    waker.markOk();
    const reader = res.body.getReader();
    const decoder = new TextDecoder("utf-8");
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      resetIdle();
      parser.push(decoder.decode(value, { stream: true }));
    }
  } catch (e) {
    if (e.name === "AbortError") {
      const err = new Error("This is taking too long. The server may be busy; please try again in a minute.");
      err.status = 0;
      throw err;
    }
    throw e;
  } finally {
    clearTimeout(idle);
  }
  if (failure) throw new Error(failure);
  if (!final) {
    const err = new Error("The connection was interrupted before the answer finished. Please try again.");
    err.status = 0;
    throw err;
  }
  return final;
}

export const api = {
  register: (payload) => request("/api/auth/register", { method: "POST", body: payload }),
  login: (payload) => request("/api/auth/login", { method: "POST", body: payload }),
  me: () => request("/api/auth/me"),
  listTests: () => request("/api/mock-tests"),
  summary: () => request("/api/mock-tests/summary"),
  createTest: (payload) => request("/api/mock-tests", { method: "POST", body: payload }),
  updateTest: (id, payload) => request(`/api/mock-tests/${id}`, { method: "PUT", body: payload }),
  deleteTest: (id) => request(`/api/mock-tests/${id}`, { method: "DELETE" }),
  analyzeResume: (file, targetRole) => {
    const form = new FormData();
    form.append("file", file);
    if (targetRole) form.append("target_role", targetRole);
    return request("/api/resumes/analyze", { method: "POST", body: form, timeoutMs: SLOW_TIMEOUT_MS });
  },
  listResumes: () => request("/api/resumes"),
  getResume: (id) => request(`/api/resumes/${id}`),
  deleteResume: (id) => request(`/api/resumes/${id}`, { method: "DELETE" }),
  getReminder: () => request("/api/reminders"),
  saveReminder: (payload) => request("/api/reminders", { method: "PUT", body: payload }),
  previewReminder: () => request("/api/reminders/preview"),
  uploadDocument: (file, title) => {
    const form = new FormData();
    form.append("file", file);
    if (title) form.append("title", title);
    return request("/api/documents", { method: "POST", body: form, timeoutMs: SLOW_TIMEOUT_MS });
  },
  listDocuments: () => request("/api/documents"),
  deleteDocument: (id) => request(`/api/documents/${id}`, { method: "DELETE" }),
  chat: (message, web = true) => request("/api/chat", { method: "POST", body: { message, web }, timeoutMs: SLOW_TIMEOUT_MS }),
  chatStream,
  chatHistory: () => request("/api/chat/history"),
  clearChat: () => request("/api/chat/history", { method: "DELETE" }),
};
