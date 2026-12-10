import { createContext, useContext, useState, useCallback } from 'react';
import { api } from '../lib/api';

const AuthContext = createContext(null);

const TOKEN_KEY = 'talentnode_token';
const COMPANY_KEY = 'talentnode_company';
const CANDIDATE_KEY = 'talentnode_candidate';
const ROLE_KEY = 'talentnode_role';

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [role, setRole] = useState(() => localStorage.getItem(ROLE_KEY) || (localStorage.getItem(COMPANY_KEY) ? 'company' : null));
  const [company, setCompany] = useState(() => {
    const raw = localStorage.getItem(COMPANY_KEY);
    return raw ? JSON.parse(raw) : null;
  });
  const [candidate, setCandidate] = useState(() => {
    const raw = localStorage.getItem(CANDIDATE_KEY);
    return raw ? JSON.parse(raw) : null;
  });

  const login = useCallback(async (email, password) => {
    const data = await api.login({ email, password });
    if (data.access_token) {
      localStorage.setItem(TOKEN_KEY, data.access_token);
      setToken(data.access_token);
    }
    if (data.role) {
      localStorage.setItem(ROLE_KEY, data.role);
      setRole(data.role);
    }
    if (data.role === 'candidate' || data.candidate_id) {
      const candInfo = {
        candidate_id: data.candidate_id,
        candidate_name: data.candidate_name,
        candidate_email: data.candidate_email || email,
      };
      localStorage.setItem(CANDIDATE_KEY, JSON.stringify(candInfo));
      setCandidate(candInfo);
      localStorage.removeItem(COMPANY_KEY);
      setCompany(null);
    } else if (data.company_id) {
      const companyInfo = { company_id: data.company_id, company_name: data.company_name };
      localStorage.setItem(COMPANY_KEY, JSON.stringify(companyInfo));
      setCompany(companyInfo);
      localStorage.removeItem(CANDIDATE_KEY);
      setCandidate(null);
    }
    return data;
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(COMPANY_KEY);
    localStorage.removeItem(CANDIDATE_KEY);
    localStorage.removeItem(ROLE_KEY);
    setToken(null);
    setCompany(null);
    setCandidate(null);
    setRole(null);
  }, []);

  const value = {
    token,
    company,
    candidate,
    role,
    isAuthenticated: !!token,
    isCandidate: role === 'candidate',
    isCompany: role === 'company',
    login,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
