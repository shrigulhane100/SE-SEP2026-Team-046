import { ApiError } from './errors';

export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';
const PRIMARY_BASE = (import.meta.env.VITE_API_URL || '/api/v1').replace(/\/$/, '');
const FALLBACK_BASE = (import.meta.env.VITE_FALLBACK_API_URL || '').replace(/\/$/, '');
let activeBase = PRIMARY_BASE;
const toOrigin = (base) => base.replace(/\/api\/v1$/, '');
export const getActiveApiBase = () => activeBase;
const TOKEN_KEY = 'rockstarz.token';
let token = null;
try { token = localStorage.getItem(TOKEN_KEY); } catch { /* ignore */ }
export const getToken = () => {
  try {
    const stored = localStorage.getItem(TOKEN_KEY);
    if (stored !== token) token = stored;
  } catch { /* ignore */ }
  return token;
};
export const setToken = (t) => { token = t; try { t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ } };
const clean = (o = {}) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== '' && v !== undefined && v !== null && v !== 'all'));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const buildTargetUrl = (base, path, qs = '') => {
  const origin = toOrigin(base);
  const full = path.startsWith('/api/v1') ? `${origin}${path}` : `${base}${path.startsWith('/') ? path : '/' + path}`;
  return `${full}${qs ? '?' + qs : ''}`;
};

async function fetchWithFallback(path, qs, init, offlineMessage) {
  const canFallback = Boolean(FALLBACK_BASE && FALLBACK_BASE !== PRIMARY_BASE);
  const candidates = canFallback
    ? (activeBase === FALLBACK_BASE ? [FALLBACK_BASE, PRIMARY_BASE] : [PRIMARY_BASE, FALLBACK_BASE])
    : [PRIMARY_BASE];

  let lastError = null;
  for (let i = 0; i < candidates.length; i += 1) {
    const base = candidates[i];
    const hasNext = i < candidates.length - 1;
    const reqInit =
      hasNext && !init?.signal && typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function'
        ? { ...init, signal: AbortSignal.timeout(5000) }
        : init;
    try {
      const res = await fetch(buildTargetUrl(base, path, qs), reqInit);
      if (hasNext && res.status >= 502) continue;
      activeBase = base;
      return res;
    } catch (err) {
      lastError = err;
      if (!hasNext) throw new ApiError(0, offlineMessage);
    }
  }
  throw new ApiError(0, lastError?.message || offlineMessage);
}

export const resolveMediaUrl = (url) => {
  if (!url) return null;
  if (url.startsWith('http://') || url.startsWith('https://') || url.startsWith('data:') || url.startsWith('blob:')) return url;
  if (url.startsWith('/api/v1')) return `${toOrigin(activeBase)}${url}`;
  return `${activeBase}${url.startsWith('/') ? url : '/' + url}`;
};

export async function openProtectedFile(url, filename = 'document.pdf') {
  if (!url) return;
  if (url.startsWith('http://') || url.startsWith('https://')) {
    window.open(url, '_blank', 'noopener,noreferrer');
    return;
  }
  const activeToken = getToken();
  const res = await fetchWithFallback(
    url,
    '',
    { headers: activeToken ? { Authorization: `Bearer ${activeToken}` } : {} },
    'Cannot reach the server to open file.',
  );
  if (!res.ok) {
    const b = await res.json().catch(() => ({}));
    throw new ApiError(res.status, typeof b.detail === 'string' ? b.detail : 'Unable to open file');
  }
  const blob = await res.blob();
  const blobUrl = URL.createObjectURL(blob);
  const w = window.open(blobUrl, '_blank', 'noopener,noreferrer');
  if (!w) {
    const a = document.createElement('a');
    a.href = blobUrl;
    a.download = filename;
    a.click();
  }
  setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
}

export async function downloadProtectedFile(path, filename, { params } = {}) {
  const qs = new URLSearchParams(clean(params)).toString();
  const activeToken = getToken();
  const res = await fetchWithFallback(
    path,
    qs,
    { headers: activeToken ? { Authorization: `Bearer ${activeToken}` } : {} },
    'Cannot reach the server to export file.',
  );
  if (!res.ok) {
    const b = await res.json().catch(() => ({}));
    if (res.status === 401) window.dispatchEvent(new Event('auth:expired'));
    throw new ApiError(res.status, typeof b.detail === 'string' ? b.detail : 'Export failed');
  }
  const blob = await res.blob();
  const blobUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = blobUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 15000);
}

async function request(method, path, { params, data, file } = {}) {
  let out;
  if (USE_MOCK) {
    await wait(120 + Math.random() * 180);
    const { handle } = await import('./mockServer');
    try { out = structuredClone(handle({ method, path, params: clean(params), data: file ? { file } : (data || {}), token })); } catch (e) { out = e; }
    if (out instanceof Error) { if (out.status === 401) window.dispatchEvent(new Event('auth:expired')); throw out instanceof ApiError ? out : new ApiError(500, out.message); }
    return out;
  }
  const qs = new URLSearchParams(clean(params)).toString();
  const activeToken = getToken();
  const headers = activeToken ? { Authorization: `Bearer ${activeToken}` } : {};
  let body;
  if (file) {
    const form = new FormData();
    form.append('file', file);
    body = form;
  } else if (data !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(data);
  }
  const res = await fetchWithFallback(
    path,
    qs,
    { method, headers, body },
    'Cannot reach the server. Check your connection.',
  );
  if (!res.ok) {
    const b = await res.json().catch(() => ({}));
    if (res.status === 401) window.dispatchEvent(new Event('auth:expired'));
    // FastAPI returns {detail: "..."} or {detail: [{msg}]} for validation errors
    throw new ApiError(res.status, typeof b.detail === 'string' ? b.detail : b.detail?.[0]?.msg || 'Request failed');
  }
  return res.status === 204 ? null : res.json();
}
export const api = {
  get: (p, params) => request('GET', p, { params }),
  post: (p, data) => request('POST', p, { data }),
  put: (p, data) => request('PUT', p, { data }),
  patch: (p, data) => request('PATCH', p, { data }),
  del: (p) => request('DELETE', p),
  upload: (p, file) => request('POST', p, { file }),
};
