import { createContext } from 'react';

export interface ApiState {
  loading: { hadith: boolean };
  errors: { hadith: string | null };
}

/** Shared state for the single-hadith lookup. Searches use the `useSearch` hook instead. */
export interface ApiContextValue extends ApiState {
  getHadith: (id: number | 'random') => Promise<Record<string, unknown> | null>;
  cancelHadith: () => void;
  clearError: (operation: keyof ApiState['errors']) => void;
}

export const ApiContext = createContext<ApiContextValue | null>(null);
