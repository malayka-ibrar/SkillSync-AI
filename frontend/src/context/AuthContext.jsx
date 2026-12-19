import { createContext, useContext, useEffect, useState, useCallback } from "react";
import api, { tokenStore } from "../services/api";

const Ctx = createContext(null);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(!!tokenStore.get());

  const loadMe = useCallback(async () => {
    if (!tokenStore.get()) { setUser(null); setLoading(false); return; }
    try { setUser((await api.get("/auth/me")).data); } catch { tokenStore.clear(); setUser(null); }
    setLoading(false);
  }, []);

  useEffect(() => { loadMe(); }, [loadMe]);
  useEffect(() => {
    const h = () => setUser(null);
    window.addEventListener("skillsync:unauthorized", h);
    return () => window.removeEventListener("skillsync:unauthorized", h);
  }, []);

  const login = async (email, password) => {
    const { data } = await api.post("/auth/login", { email, password });
    tokenStore.set(data.access_token); setUser(data.user); return data.user;
  };
  const register = async (payload) => {
    const { data } = await api.post("/auth/register", payload);
    tokenStore.set(data.access_token); setUser(data.user); return data.user;
  };
  const logout = async () => {
    try { await api.post("/auth/logout"); } catch { /* token may already be invalid */ }
    tokenStore.clear(); setUser(null);
  };
  return <Ctx.Provider value={{ user, loading, login, register, logout }}>{children}</Ctx.Provider>;
}
