import { api, getToken, setToken, USE_MOCK } from '../api/client';
export const authService = {
  async login(email, password) { const r = await api.post('/auth/login', { email, password }); setToken(r.access_token); return r.user; },
  async register(data) { const r = await api.post('/auth/register', data); setToken(r.access_token); return r.user; },
  me: () => api.get('/auth/me'),
  logout() { if (!USE_MOCK && getToken()) api.post('/auth/logout').catch(() => {}); setToken(null); },
  updateMe: (data) => api.patch('/auth/me', data),
  changePassword: (current_password, new_password) => api.post('/auth/change-password', { current_password, new_password }),
  sendVerification: () => api.post('/auth/send-verification'),
  verifyEmail: (code) => api.post('/auth/verify-email', { code }),
  requestVerificationCode: (email) => api.post('/auth/request-verification-code', { email }),
  async verifyEmailCode(email, code) { const r = await api.post('/auth/verify-email-code', { email, code }); setToken(r.access_token); return r.user; },
  forgotPassword: (email) => api.post('/auth/forgot-password', { email }),
  resetPassword: (token, new_password) => api.post('/auth/reset-password', { token, new_password }),
  resetDemo: () => api.post('/dev/reset'),
};
