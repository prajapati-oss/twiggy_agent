import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import type { Cart, User } from "../types";

interface AuthContextValue {
  user: User | null;
  cart: Cart | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    name: string;
    email: string;
    password: string;
    city: string;
    address: string;
    diet: string;
    allergens: string[];
    default_budget?: number;
  }) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  refreshCart: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshCart = useCallback(async () => {
    const token = localStorage.getItem("twiggy_token");
    if (!token) {
      setCart(null);
      return;
    }
    try {
      const res = await api.get<Cart>("/api/cart");
      setCart(res.data);
    } catch {
      setCart(null);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const token = localStorage.getItem("twiggy_token");
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.get<User>("/api/auth/me");
      setUser(res.data);
      await refreshCart();
    } catch {
      localStorage.removeItem("twiggy_token");
      setUser(null);
      setCart(null);
    } finally {
      setLoading(false);
    }
  }, [refreshCart]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (email: string, password: string) => {
    const res = await api.post<{ access_token: string }>("/api/auth/login", { email, password });
    localStorage.setItem("twiggy_token", res.data.access_token);
    await refreshUser();
  };

  const register = async (payload: {
    name: string;
    email: string;
    password: string;
    city: string;
    address: string;
    diet: string;
    allergens: string[];
    default_budget?: number;
  }) => {
    const res = await api.post<{ access_token: string }>("/api/auth/register", payload);
    localStorage.setItem("twiggy_token", res.data.access_token);
    await refreshUser();
  };

  const logout = () => {
    localStorage.removeItem("twiggy_token");
    setUser(null);
    setCart(null);
  };

  return (
    <AuthContext.Provider value={{ user, cart, loading, login, register, logout, refreshUser, refreshCart }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
