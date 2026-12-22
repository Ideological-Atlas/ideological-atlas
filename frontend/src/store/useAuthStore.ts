import { clearReadCache } from '@/lib/read-cache';
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { logoutAction } from '@/lib/client/auth/clean-actions';
import type { Me } from '@/lib/client/models/Me';

interface AuthState {
  user: Me | null;
  /** In memory only. The refresh token stays in its httpOnly cookie. */
  accessToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  setUser: (user: Me) => void;
  setAccessToken: (access: string) => void;
  loginSuccess: (user: Me, access: string) => void;
  /** The server ended the session. Answers it has not confirmed stay on this device. */
  expireSession: () => void;
  logout: () => Promise<void>;
  setIsLoading: (loading: boolean) => void;
}

const LOGOUT_SAVE_MS = 4_000;
const SIGNED_OUT = { user: null, accessToken: null, isAuthenticated: false };

export const useAuthStore = create<AuthState>()(
  persist(
    set => ({
      ...SIGNED_OUT,
      isLoading: false,
      setIsLoading: loading => set({ isLoading: loading }),
      setUser: user => set({ user, isAuthenticated: true }),
      setAccessToken: access => set({ accessToken: access }),
      loginSuccess: (user, access) => {
        clearReadCache();
        set({ isAuthenticated: true, user, accessToken: access });
      },
      expireSession: () => {
        clearReadCache();
        set(SIGNED_OUT);
      },
      logout: async () => {
        // Imported here because the answers store depends on this one.
        const { useAtlasStore } = await import('@/store/useAtlasStore');
        const { hasPendingAnswers } = await import('@/store/slices/syncSlice');
        if (hasPendingAnswers(useAtlasStore.getState()))
          await Promise.race([
            useAtlasStore.getState().flushPending(),
            new Promise(resolve => setTimeout(resolve, LOGOUT_SAVE_MS)),
          ]);
        // On a shared device the next person must not find them; unsaved ones wait for their owner.
        if (!hasPendingAnswers(useAtlasStore.getState())) useAtlasStore.getState().forgetAccountAnswers();
        clearReadCache();
        set(SIGNED_OUT);
        await logoutAction();
      },
    }),
    {
      name: 'auth-storage',
      storage: typeof window === 'undefined' ? undefined : createJSONStorage(() => window.localStorage),
      partialize: state => ({
        user: state.user,
        isAuthenticated: state.isAuthenticated,
      }),
    },
  ),
);
