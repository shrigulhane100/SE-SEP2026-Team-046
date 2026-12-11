import { api } from '../api/client';

export const experienceService = {
  publicList: () => api.get('/public/experiences'),
  mine: () => api.get('/experiences/me'),
  save: (data) => api.post('/experiences', data),
};
