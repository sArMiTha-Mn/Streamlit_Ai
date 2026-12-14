// All calls to the FastAPI backend live here. The browser only ever holds a login token,
// never an AI provider key.
const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

let token = localStorage.getItem("nova_token") || "";
let onUnauthorized = () => {};

export const setToken = (t) => {
  token = t || "";
  t ? localStorage.setItem("nova_token", t) : localStorage.removeItem("nova_token");
};
export const hasToken = () => !!token;
export const setUnauthorizedHandler = (fn) => (onUnauthorized = fn);

function message(detail) {
  if (!detail) return "Something went wrong. Please try again.";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg || String(d)).join("; ");
  return JSON.stringify(detail);
}

async function request(path, { method = "GET", body, form, blob } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(BASE + path, { method, headers, body: payload });
  } catch {
    throw new Error("Cannot reach the Nova backend. Is it running on " + BASE + "?");
  }
  if (res.status === 401 && token) {
    setToken("");
    onUnauthorized();
  }
  if (!res.ok) {
    let detail;
    try { detail = (await res.json()).detail; } catch { /* not json */ }
    throw new Error(message(detail));
  }
  return blob ? res.blob() : res.json();
}

const post = (path, body) => request(path, { method: "POST", body });

export const api = {
  // auth
  registerStart: (b) => post("/auth/register/start", b),
  registerVerify: (b) => post("/auth/register/verify", b),
  loginRequest: (b) => post("/auth/login/request", b),
  loginVerify: (b) => post("/auth/login/verify", b),
  logout: () => post("/auth/logout"),
  me: () => request("/auth/me"),
  updateMe: (b) => request("/auth/me", { method: "PATCH", body: b }),
  // providers
  providers: () => request("/ai/providers"),
  liveModels: (p) => request(`/ai/providers/${p}/models`),
  saveKey: (p, api_key) => request(`/ai/keys/${p}`, { method: "PUT", body: { api_key } }),
  deleteKey: (p) => request(`/ai/keys/${p}`, { method: "DELETE" }),
  // chat
  conversations: (q = "") => request(`/chat/conversations?q=${encodeURIComponent(q)}`),
  createConversation: (b) => post("/chat/conversations", b),
  renameConversation: (id, title) => request(`/chat/conversations/${id}`, { method: "PATCH", body: { title } }),
  deleteConversation: (id) => request(`/chat/conversations/${id}`, { method: "DELETE" }),
  messages: (id) => request(`/chat/conversations/${id}/messages`),
  send: (id, b) => post(`/chat/conversations/${id}/messages`, b),
  regenerate: (id, b) => post(`/chat/conversations/${id}/regenerate`, b),
  clear: (id) => post(`/chat/conversations/${id}/clear`),
  // memory
  memory: () => request("/memory"),
  addMemory: (text) => post("/memory", { text }),
  deleteMemory: (id) => request(`/memory/${id}`, { method: "DELETE" }),
  // code
  codeOptions: () => request("/code/options"),
  // mentor
  mentorSubjects: () => request("/mentor/subjects"),
  mentorProgress: () => request("/mentor/progress"),
  mentorLesson: (b) => post("/mentor/lesson", b),
  mentorTask: (b) => post("/mentor/tasks", b),
  mentorHint: (id) => post(`/mentor/tasks/${id}/hint`),
  mentorSubmit: (id, b) => post(`/mentor/tasks/${id}/submit`, b),
  // documents
  uploadDocs: (files) => {
    const form = new FormData();
    [...files].forEach((f) => form.append("files", f));
    return request("/documents/upload", { method: "POST", form });
  },
  documents: () => request("/documents"),
  deleteDocument: (id) => request(`/documents/${id}`, { method: "DELETE" }),
  // images
  imageModels: () => request("/image/models"),
  generateImage: (b) => post("/image/generate", b),
  images: () => request("/image"),
  imageBlob: (id) => request(`/image/${id}/file`, { blob: true }),
  deleteImage: (id) => request(`/image/${id}`, { method: "DELETE" }),
  // voice
  voiceLanguages: () => request("/voice/languages"),
  transcribe: (blob, language) => {
    const form = new FormData();
    form.append("file", blob, "audio.webm");
    form.append("language", language || "auto");
    return request("/voice/transcribe", { method: "POST", form });
  },
  speak: (b) => request("/voice/speak", { method: "POST", body: b, blob: true }),
};
