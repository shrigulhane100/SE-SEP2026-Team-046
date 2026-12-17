import { api } from '../api/client';
export const notificationService = {
  list: () => api.get('/notifications'),
  checkSessionReminders: () => api.post('/notifications/session-reminders'),
  read: (id) => api.post(`/notifications/${id}/read`),
  readAll: () => api.post('/notifications/read-all'),
  broadcast: (data) => api.post('/notifications/broadcast', data),
};
