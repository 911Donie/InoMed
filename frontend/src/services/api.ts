import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1';

export const api = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('uc_access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    const original = err.config;
    if (err.response?.status === 401 && !original?._retry && !original?.url?.includes('/auth/login')) {
      const refresh = localStorage.getItem('uc_refresh_token');
      if (refresh) {
        original._retry = true;
        try {
          const resp = await axios.post(`${API_BASE}/auth/refresh`, { refresh_token: refresh });
          if (resp.data?.access_token) {
            localStorage.setItem('uc_access_token', resp.data.access_token);
            if (resp.data.refresh_token) {
              localStorage.setItem('uc_refresh_token', resp.data.refresh_token);
            }
            original.headers.Authorization = `Bearer ${resp.data.access_token}`;
            return api(original);
          }
        } catch {
          localStorage.removeItem('uc_access_token');
          localStorage.removeItem('uc_refresh_token');
        }
      }
    }
    return Promise.reject(err);
  }
);

