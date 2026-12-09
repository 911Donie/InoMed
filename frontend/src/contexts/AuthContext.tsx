import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';
import { TokenResponse, UserProfile } from '../types/api';

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<TokenResponse>;
  verifyMfa: (mfaToken: string, code: string) => Promise<TokenResponse>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refreshProfile = async () => {
    const token = localStorage.getItem('uc_access_token');
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.get<UserProfile>('/auth/me');
      setUser(res.data);
    } catch {
      localStorage.removeItem('uc_access_token');
      localStorage.removeItem('uc_refresh_token');
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshProfile();
  }, []);

  const persistSession = (data: TokenResponse) => {
    if (data.access_token) {
      localStorage.setItem('uc_access_token', data.access_token);
    }
    if (data.refresh_token) {
      localStorage.setItem('uc_refresh_token', data.refresh_token);
    }
    if (data.user) {
      setUser(data.user);
    }
  };

  const login = async (email: string, password: string): Promise<TokenResponse> => {
    const res = await api.post<TokenResponse>('/auth/login', { email, password });
    if (!res.data.mfa_required) {
      persistSession(res.data);
    }
    return res.data;
  };

  const verifyMfa = async (mfaToken: string, code: string): Promise<TokenResponse> => {
    const res = await api.post<TokenResponse>('/auth/mfa/verify', { mfa_token: mfaToken, code });
    persistSession(res.data);
    return res.data;
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } catch {
      // ignore network error on logout
    }
    localStorage.removeItem('uc_access_token');
    localStorage.removeItem('uc_refresh_token');
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, verifyMfa, logout, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
};

export function roleHomePath(role: string): string {
  switch (role) {
    case 'patient':
      return '/patient';
    case 'doctor':
      return '/doctor';
    case 'admin':
      return '/admin';
    case 'hospital_admin':
      return '/hospital';
    default:
      return '/login';
  }
}

