import axios from "axios";

const TOKEN_KEY = "skillsync_token";
export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000/api", timeout: 120000 });

api.interceptors.request.use((cfg) => {
  const t = tokenStore.get();
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    const url = err.config?.url || "";
    if (err.response?.status === 401 && !url.includes("/auth/login") && !url.includes("/auth/register")) {
      tokenStore.clear();
      window.dispatchEvent(new Event("skillsync:unauthorized"));
    }
    return Promise.reject(err);
  }
);

export function errMsg(e) {
  if (!e.response) return "Cannot reach the server. Check that the backend is running on port 8000.";
  const d = e.response.data?.detail;
  if (Array.isArray(d)) return d.map((x) => `${(x.loc || []).slice(1).join(".") || "input"}: ${x.msg}`).join("; ");
  return typeof d === "string" ? d : `Request failed (${e.response.status})`;
}

export default api;
