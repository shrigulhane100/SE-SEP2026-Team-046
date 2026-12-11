import { api, downloadProtectedFile } from '../api/client';

export const communicationService = {
  // Chat messages
  messages: (relId) => api.get(`/relationships/${relId}/messages`),
  sendMessage: (relId, body) => api.post(`/relationships/${relId}/messages`, body),

  // Sessions & Meet scheduling
  sessions: (relId) => api.get(`/relationships/${relId}/sessions`),
  createSession: (relId, body) => api.post(`/relationships/${relId}/sessions`, body),
  updateSession: (sessionId, body) => api.patch(`/sessions/${sessionId}`, body),
  downloadIcs: (sessionId) =>
    downloadProtectedFile(`/sessions/${sessionId}/ics`, `rockstarz-session-${sessionId}.ics`),

  // Unified calendar
  calendarEvents: () => api.get('/calendar/events'),

  // Support queries & issue tracking
  uploadSupportAttachment: (file) => api.upload('/support/attachments', file),
  createQuery: (body) => api.post('/support/queries', body),
  myQueries: () => api.get('/support/queries/me'),
  replyQuery: (queryId, body) => api.post(`/support/queries/${queryId}/messages`, body),
  adminQueries: (params) => api.get('/admin/support/queries', params),
  adminUpdateQuery: (queryId, body) => api.patch(`/admin/support/queries/${queryId}`, body),
};

export const shortlistService = {
  list: () => api.get('/shortlist'),
  add: (mentorId) => api.post(`/shortlist/${mentorId}`),
  remove: (mentorId) => api.del(`/shortlist/${mentorId}`),
};
