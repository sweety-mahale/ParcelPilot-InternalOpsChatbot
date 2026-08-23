import React, { createContext, useContext, useState, useCallback, useEffect, ReactNode } from 'react';
import type { User } from './types';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

interface AuthState {
  token: string | null;
  user: User | null;
  isAuthenticated: boolean;
  isOps: boolean;
}

interface AuthContextType extends AuthState {
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | null>(null);

function parseUserFromToken(token: string): User | null {
  try {
    const payload = JSON.parse(atob(token.split('.')[1]));
    return { email: payload.email, name: payload.name, role: payload.role };
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('pp_token'));
  const [user, setUser] = useState<User | null>(() => {
    const t = localStorage.getItem('pp_token');
    return t ? parseUserFromToken(t) : null;
  });

  const login = useCallback(async (email: string, password: string) => {
    const res = await fetch(`${API_URL}/api/v1/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || 'Login failed');
    }
    const data = await res.json();
    localStorage.setItem('pp_token', data.access_token);
    setToken(data.access_token);
    setUser(data.user);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem('pp_token');
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => {
      logout();
    };
    window.addEventListener('pp_unauthorized', handleUnauthorized);
    return () => {
      window.removeEventListener('pp_unauthorized', handleUnauthorized);
    };
  }, [logout]);

  return (
    <AuthContext.Provider value={{
      token, user,
      isAuthenticated: !!token && !!user,
      isOps:
        user?.role === 'support_agent' ||
        user?.role === 'operations' ||
        user?.role === 'admin' ||
        user?.role === 'ops_staff',
      login, logout,
    }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
