import { createContext, useCallback, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import { authService } from '../services/authService';
import { api, getToken, setToken } from '../api/client';

export const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(!!getToken());
  const [networkError, setNetworkError] = useState(null);
  const [emailVerificationRequired, setEmailVerificationRequired] = useState(false);
  const expiredNotifiedRef = useRef(false);

  useEffect(() => {
    api.get('/meta').then((m) => setEmailVerificationRequired(Boolean(m?.email_verification_required))).catch(() => {});
  }, []);

  const refresh = useCallback(async () => {
    const activeToken = getToken();
    if (!activeToken) {
      setUser(null);
      setNetworkError(null);
      return null;
    }
    try {
      const u = await authService.me();
      setUser(u);
      setNetworkError(null);
      expiredNotifiedRef.current = false;
      return u;
    } catch (err) {
      if (err?.status === 401 || err?.status === 403) {
        setToken(null);
        setUser(null);
        setNetworkError(null);
      } else {
        setNetworkError(err?.message || 'Unable to verify your session.');
      }
      return null;
    }
  }, []);

  useEffect(() => {
    if (getToken()) {
      refresh().finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, [refresh]);

  useEffect(() => {
    const onExpired = () => {
      setToken(null);
      setUser(null);
      setNetworkError(null);
      if (!expiredNotifiedRef.current) {
        expiredNotifiedRef.current = true;
        toast.error('Your session has expired. Please sign in again.');
      }
    };
    const onStorage = (e) => {
      if (e.key !== 'rockstarz.token') return;
      if (!e.newValue) {
        setUser(null);
        setNetworkError(null);
      } else {
        refresh();
      }
    };
    window.addEventListener('auth:expired', onExpired);
    window.addEventListener('storage', onStorage);
    return () => {
      window.removeEventListener('auth:expired', onExpired);
      window.removeEventListener('storage', onStorage);
    };
  }, [refresh]);

  const login = async (email, password) => {
    const u = await authService.login(email, password);
    expiredNotifiedRef.current = false;
    setNetworkError(null);
    setUser(u);
    return u;
  };
  const register = async (data) => {
    const u = await authService.register(data);
    expiredNotifiedRef.current = false;
    setNetworkError(null);
    setUser(u);
    return u;
  };
  const verifyEmailCode = async (email, code) => {
    const u = await authService.verifyEmailCode(email, code);
    expiredNotifiedRef.current = false;
    setNetworkError(null);
    setUser(u);
    return u;
  };
  const logout = () => {
    authService.logout();
    setUser(null);
    setNetworkError(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, networkError, emailVerificationRequired, login, register, verifyEmailCode, logout, refresh }}
    >
      {children}
    </AuthContext.Provider>
  );
}
