import axios from "axios";

const API = axios.create({
  baseURL: import.meta.env?.VITE_API_URL || "http://127.0.0.1:8000",
});

API.interceptors.request.use((config) => {
  const token = sessionStorage.getItem("token");

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

function expireSession(authorization) {
  const current = sessionStorage.getItem("token");
  if (current && authorization === "Bearer " + current) {
    sessionStorage.removeItem("token");
    window.dispatchEvent(new Event("session-ended"));
  }
}

API.interceptors.response.use(response => response, error => {
  if (error.response?.status === 401 && error.config?.url !== "/auth/login") {
    expireSession(error.config?.headers?.Authorization);
  }
  return Promise.reject(error);
});

export const uploadDocument = async (file, onProgress) => {
  const formData = new FormData();
  formData.append("file", file);

  // Let the browser set the multipart boundary. Setting this header manually
  // can leave the request without the boundary FastAPI needs to parse the file.
  const response = await API.post("/upload", formData, {
    onUploadProgress: (event) => {
      if (event.total) onProgress?.(Math.round((event.loaded / event.total) * 100));
    },
  });

  return response.data;
};

export const askQuestion = async (question) => {
  const response = await API.post("/ask", {
    question,
  });

  return response.data;
};

export const signup = async (user) => (await API.post("/auth/signup", user)).data;
export const login = async (email, password) => {
  const formData = new URLSearchParams({ username: email, password });
  return (await API.post("/auth/login", formData)).data;
};
export const getDocuments = async () => (await API.get("/documents")).data.documents;
export const deleteDocument = async (filename) => (await API.delete(`/documents/${encodeURIComponent(filename)}`)).data;
export const getChatHistory = async () => (await API.get("/history")).data.history;
export const getProfile = async () => (await API.get("/auth/me")).data;
export const retryDocument = filename => API.post(`/documents/${encodeURIComponent(filename)}/retry`);
export const getDocumentFile = async (filename, page = 1) =>
  (await API.get(`/documents/${encodeURIComponent(filename)}/file`, { responseType: "blob", params: { page } })).data;

export const listConversations = async offset =>
  (await API.get("/conversations", { params: { offset, limit: 10 } })).data;
export const createConversation = async (document_id, history_id) =>
  (await API.post("/conversations", { document_id, history_id })).data;
export const updateConversation = async (id, fields) =>
  (await API.patch(`/conversations/${id}`, fields)).data;
export const deleteConversation = id => API.delete(`/conversations/${id}`);
export const readMessages = async (id, before) =>
  (await API.get(`/conversations/${id}/messages`, { params: { before } })).data;

export async function askQuestionStream(question, { onToken, onSources, conversation }) {
  const path = conversation ? `/conversations/${conversation.id}/messages/stream` : "/ask/stream";
  const token = sessionStorage.getItem("token");
  const response = await fetch(`${API.defaults.baseURL}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ question, revision: conversation?.revision }),
  });

  if (!response.ok) {
    if (response.status === 401) expireSession("Bearer " + token);
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail || "Could not get an answer.");
  }
  if (!response.body) throw new Error("Streaming is not available in this browser.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finished = false;
  while (!finished) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const event = block.split("\n").find((line) => line.startsWith("event: "))?.slice(7) || "message";
      const data = block.split("\n").filter((line) => line.startsWith("data: ")).map((line) => line.slice(6)).join("\n");
      if (event === "sources") onSources?.(JSON.parse(data));
      if (event === "token") onToken?.(JSON.parse(data));
      if (event === "error") throw new Error(JSON.parse(data).detail || "The AI stream failed.");
      if (event === "done") finished = true;
      boundary = buffer.indexOf("\n\n");
    }
    if (done && !finished) throw new Error("The answer stream was interrupted. Please retry.");
  }
}

export default API;
