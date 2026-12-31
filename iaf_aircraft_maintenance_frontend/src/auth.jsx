import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api, endpoints, tokenStore } from "./api";
import { PROFILE_ENDPOINT, ROLE_CLAIM } from "./config";

const AuthContext = createContext(null);

function decodeJwt(token) {
  try {
    const part = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(decodeURIComponent(atob(part).split("").map(c =>
      "%" + c.charCodeAt(0).toString(16).padStart(2, "0")).join("")));
  } catch { return {}; }
}

function roleFromClaims(claims) {
  const raw = claims[ROLE_CLAIM] || claims.user_role || claims.role_name ||
    claims.role || claims.groups?.[0] || "";
  if (Array.isArray(raw)) return String(raw[0] || "").toUpperCase();
  if (typeof raw === "object" && raw) return String(raw.name || raw.role || "").toUpperCase();
  return String(raw).toUpperCase();
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const hydrate = async () => {
    const access = tokenStore.access();
    if (!access) { setUser(null); setLoading(false); return; }
    const claims = decodeJwt(access);
    let profile = {};
    if (PROFILE_ENDPOINT) {
      try { profile = (await api.get(PROFILE_ENDPOINT)).data || {}; } catch { /* optional endpoint */ }
    }
    setUser({
      username: profile.username || profile.user?.username || claims.username || claims.user_name || "Signed-in user",
      id: profile.id || profile.user?.id || claims.user_id || claims.sub,
      role: String(profile.role?.name || profile.role || profile.user?.role || roleFromClaims(claims) || "UNKNOWN").toUpperCase(),
      claims
    });
    setLoading(false);
  };

  useEffect(() => {
    hydrate();
    const logout = () => { setUser(null); setLoading(false); };
    window.addEventListener("vayu:unauthorized", logout);
    return () => window.removeEventListener("vayu:unauthorized", logout);
  }, []);

  const login = async (username, password) => {
    const response = await api.post(endpoints.login, { username, password });
    tokenStore.save(response.data);
    await hydrate();
    return response.data;
  };

  const logout = () => { tokenStore.clear(); setUser(null); };

  const value = useMemo(() => ({ user, loading, login, logout, refreshUser: hydrate }), [user, loading]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
