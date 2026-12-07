import { create } from 'zustand';
import { api } from './api';

export interface AuthUser {
  id: number | string;
  email: string;
  full_name: string;
  role: string;
  is_active?: boolean;
}

interface AuthState {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (token: string, userData: AuthUser) => void;
  logout: () => Promise<void>;
  checkAuth: () => Promise<void>;
}

const clearStoredAuth = () => {
  localStorage.removeItem('access_token');
  localStorage.removeItem('user_role');
  localStorage.removeItem('user_email');
};

export const useAuth = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: Boolean(localStorage.getItem('access_token')),
  isLoading: Boolean(localStorage.getItem('access_token')),

  login: (token, userData) => {
    localStorage.setItem('access_token', token);
    localStorage.setItem('user_role', userData.role);
    localStorage.setItem('user_email', userData.email);
    set({ user: userData, isAuthenticated: true, isLoading: false });
  },

  logout: async () => {
    try {
      if (localStorage.getItem('access_token')) {
        await api.post('/auth/logout');
      }
    } catch (error) {
      console.warn('Backend logout could not be confirmed; clearing the local session.', error);
    } finally {
      clearStoredAuth();
      set({ user: null, isAuthenticated: false, isLoading: false });
      window.location.assign('/login');
    }
  },

  checkAuth: async () => {
    const token = localStorage.getItem('access_token');
    if (!token) {
      clearStoredAuth();
      set({ user: null, isAuthenticated: false, isLoading: false });
      return;
    }

    try {
      const response = await api.get('/auth/me');
      const user = response.data as AuthUser;
      if (!user?.id || !user?.role || user.is_active === false) {
        throw Object.assign(new Error('The backend returned an incomplete or inactive user profile.'), {
          response: { status: user?.is_active === false ? 403 : 502 },
        });
      }
      localStorage.setItem('user_role', user.role);
      localStorage.setItem('user_email', user.email);
      set({ user, isAuthenticated: true, isLoading: false });
    } catch (error: any) {
      const status = error?.response?.status;
      if (status === 401 || status === 403) {
        clearStoredAuth();
        set({ user: null, isAuthenticated: false, isLoading: false });
        return;
      }

      // A transient API/network failure must not be treated as an invalid login.
      // Keep the stored token so the next protected request can retry normally.
      console.warn('Could not refresh the HR profile; preserving the current session.', error);
      set({ isAuthenticated: true, isLoading: false });
    }
  },
}));
