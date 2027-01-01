"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";

import * as api from "@/lib/api";

type AuthContextType = {
  user: api.User | null | undefined; // undefined while we are still asking the API
  setUser: (user: api.User | null) => void;
  logout: () => Promise<void>;
};

export const PUBLIC_PATHS = ["/login", "/register"];

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<api.User | null | undefined>(undefined);

  useEffect(() => {
    const handleLoggedOut = () => setUser(null);
    window.addEventListener(api.LOGGED_OUT_EVENT, handleLoggedOut);
    api.getCurrentUser().then(setUser, handleLoggedOut);
    return () => window.removeEventListener(api.LOGGED_OUT_EVENT, handleLoggedOut);
  }, []);

  const logout = async () => {
    await api.logout();
    setUser(null);
  };

  return <AuthContext.Provider value={{ user, setUser, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}

/**
 * Sends visitors to the right page. This is only for convenience: the API checks every request,
 * so skipping this gate shows an empty page, not someone's data.
 */
export function AuthGate({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  const isPublic = PUBLIC_PATHS.includes(pathname);
  const isAllowed = user !== undefined && isPublic === (user === null);

  useEffect(() => {
    if (user !== undefined && !isAllowed) router.replace(user ? "/" : "/login");
  }, [user, isAllowed, router]);

  return isAllowed ? children : null;
}
