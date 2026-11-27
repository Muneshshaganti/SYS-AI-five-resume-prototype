import { create } from 'zustand';
import { api } from './api';

interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
}

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (token: string, userData: User) => void;
  logout: () => void;
  checkAuth: () => Promise<void>;
}

export const useAuth = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: !!localStorage.getItem('access_token'),
  isLoading: !!localStorage.getItem('access_token'),
  login: (token, userData) => {
    localStorage.setItem('access_token', token);
    localStorage.setItem('user_role', userData.role);
    set({ user: userData, isAuthenticated: true });
  },
  logout: () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('user_role');
    set({ user: null, isAuthenticated: false });
    window.location.href = '/login';
  },
  checkAuth: async () => {
    const token = localStorage.getItem('access_token');
    if (!token) {
      set({ isLoading: false, isAuthenticated: false });
      return;
    }

    try {
      // Fix: Now hitting the real backend /auth/me endpoint!
      const response = await api.get('/auth/me');
      set({
        user: response.data,
        isAuthenticated: true,
        isLoading: false
      });
    } catch {
      localStorage.removeItem('access_token');
      localStorage.removeItem('user_role');
      set({ user: null, isAuthenticated: false, isLoading: false });
    }
  }
}));
