import { pathToFileURL } from 'url';
const store = {}; globalThis.localStorage = { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } };
globalThis.window = { dispatchEvent() {} };
const { handle } = await import(pathToFileURL(process.argv[2] + '/mockServer.js'));
const shape = (v) => Array.isArray(v) ? (v.length ? [shape(v[0])] : []) : v && typeof v === 'object' ? Object.fromEntries(Object.keys(v).sort().map(k => [k, shape(v[k])])) : typeof v === 'object' ? 'null' : typeof v;
const call = (token, method, path, params = {}, data = {}) => { try { return handle({ method, path, params, data, token }); } catch (e) { return { __error: e.status + ' ' + e.message }; } };
const login = (e) => call(null, 'POST', '/auth/login', {}, { email: e, password: 'demo123' }).access_token;
const out = {};
for (const [role, email, paths] of [['student', process.argv[3], ['/auth/me', '/profile/me', '/dashboard', '/mentors', '/requests', '/relationships', '/notifications', '/feedback', '/guidance-areas', '/meta']], ['mentor', process.argv[4], ['/dashboard', '/requests', '/relationships', '/profile/me', '/feedback']], ['admin', process.argv[5], ['/admin/stats', '/admin/activity', '/admin/users', '/admin/mentor-verifications', '/admin/requests', '/admin/relationships', '/admin/reports', '/admin/guidance-areas']]]) {
  const t = login(email); for (const p of paths) out[role + ' ' + p] = shape(call(t, 'GET', p));
}
console.log(JSON.stringify(out));
