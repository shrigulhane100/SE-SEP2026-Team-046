import { api, downloadProtectedFile } from '../api/client';

export const profileService = {
  get: () => api.get('/profile/me'),
  save: (data) => api.put('/profile/me', data),
  dashboard: () => api.get('/dashboard'),
  uploadAvatar: (file) => api.upload('/profile/avatar', file),
  deleteAvatar: () => api.del('/profile/avatar'),
  uploadResume: (file) => api.upload('/profile/resume', file),
  deleteResume: () => api.del('/profile/resume'),
  exportMentoring: () => downloadProtectedFile('/exports/mentoring', 'rockstarz-my-mentoring.csv'),
};
