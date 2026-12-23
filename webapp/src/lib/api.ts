// The installed desktop app has its own backend port (WEBAPP_PORTS kicad-mcp-native),
// so it can run next to the dev server. Must match BACKEND_PORT in native/src/backend.rs.
const TAURI_BACKEND = "http://127.0.0.1:11280";
const isTauri = "__TAURI_INTERNALS__" in window;

export const API_BASE: string =
  import.meta.env.VITE_API_BASE ||
  (isTauri
    ? TAURI_BACKEND
    : import.meta.env.DEV
      ? ""
      : "http://127.0.0.1:11016");

/** Absolute address of a generated file, for <img>, <object> and the 3D loader. */
export const outputUrl = (name: string) =>
  `${API_BASE}/api/v1/download/${encodeURIComponent(name)}?dir=outputs&t=${Date.now()}`;

export const wsUrl = (path: string) =>
  (API_BASE || window.location.origin).replace(/^http/, "ws") + path;

export async function apiGet(path: string) {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export async function apiPost(path: string, body?: unknown) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export async function apiUpload(file: File) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE}/api/v1/upload`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}
