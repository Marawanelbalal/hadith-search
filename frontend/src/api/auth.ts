import { createContext, useContext } from 'react';

export type Role = 'admin' | 'annotator';

export interface Annotator {
  id: number;
  username: string;
  role: Role;
  pseudonym: string | null;
}

export interface Assignment {
  query_id: string;
  query: string;
}

export interface AuthState {
  token: string | null;
  annotator: Annotator | null;
  assignments: Assignment[];
  loading: boolean;
}

export interface AuthContextValue extends AuthState {
  isAdmin: boolean;
  signup: (username: string, password: string) => Promise<void>;
  signin: (username: string, password: string) => Promise<void>;
  signout: () => Promise<void>;
  /** fetch with the sign-in token; a 401 response signs the user out. */
  authFetch: (url: string, options?: RequestInit) => Promise<Response>;
  refresh: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export const useAuth = (): AuthContextValue => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
};
