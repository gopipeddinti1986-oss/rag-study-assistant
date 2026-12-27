import axios from "axios";

const API = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8000",
});

API.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

export const uploadPDF = async (file, onProgress) => {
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
export const getDocumentFile = async (filename) =>
  (await API.get(`/documents/${encodeURIComponent(filename)}/file`, { responseType: "blob" })).data;

export async function askQuestionStream(question, { onToken, onSources }) {
  const token = localStorage.getItem("token");
  const response = await fetch(`${API.defaults.baseURL}/ask/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ question }),
  });

  if (!response.ok) {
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
    if (done) break;
  }
}

export default API;
