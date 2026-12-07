// All backend calls live here, so components stay simple.
const BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const TOKEN_KEY = "placemate_token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t) => localStorage.setItem(TOKEN_KEY, t);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

async function request(path, { method = "GET", body } = {}) {
  const headers = {};
  const isForm = body instanceof FormData;
  // For FormData the browser sets Content-Type (with boundary) automatically
  if (body && !isForm) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
  });

  if (res.status === 204) return null;

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    // FastAPI returns detail as a string, or a list for validation errors
    const detail = Array.isArray(data.detail)
      ? data.detail.map((d) => d.msg).join(", ")
      : data.detail || "Something went wrong";
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return data;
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
    return request("/api/resumes/analyze", { method: "POST", body: form });
  },
  listResumes: () => request("/api/resumes"),
  getResume: (id) => request(`/api/resumes/${id}`),
  deleteResume: (id) => request(`/api/resumes/${id}`, { method: "DELETE" }),
  uploadDocument: (file, title) => {
    const form = new FormData();
    form.append("file", file);
    if (title) form.append("title", title);
    return request("/api/documents", { method: "POST", body: form });
  },
  listDocuments: () => request("/api/documents"),
  deleteDocument: (id) => request(`/api/documents/${id}`, { method: "DELETE" }),
  chat: (message) => request("/api/chat", { method: "POST", body: { message } }),
  chatHistory: () => request("/api/chat/history"),
  clearChat: () => request("/api/chat/history", { method: "DELETE" }),
};
