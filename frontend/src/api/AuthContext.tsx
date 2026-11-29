import { useState, useCallback, useEffect, useMemo, type ReactNode } from 'react';
import { AuthContext, type AuthContextValue, type AuthState } from './auth';
import { ApiError, readToken, request, SESSION_EXPIRED_EVENT, TOKEN_KEY } from './client';

interface SessionResponse {
  token?: string;
  annotator: AuthState['annotator'];
}

const SIGNED_OUT: AuthState = { token: null, annotator: null, loading: false };

const storeToken = (token: string | null) => {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    // storage unavailable: the session lasts until the tab closes
  }
};

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [state, setState] = useState<AuthState>(() => {
    const token = readToken();
    return { token, annotator: null, loading: token !== null };
  });

  const signOutLocally = useCallback(() => {
    storeToken(null);
    setState(SIGNED_OUT);
  }, []);

  // Any request that finds the session expired ends it here, so route guards send the user to sign in.
  useEffect(() => {
    window.addEventListener(SESSION_EXPIRED_EVENT, signOutLocally);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, signOutLocally);
  }, [signOutLocally]);

  const authFetch = useCallback(async (url: string, options?: RequestInit): Promise<Response> => {
    const token = readToken();
    const headers = new Headers(options?.headers);
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const response = await fetch(url, { ...options, headers });
    if (response.status === 401) signOutLocally();
    return response;
  }, [signOutLocally]);

  const loadSession = useCallback(async (token: string) => {
    try {
      const data = await request<SessionResponse>('/auth/me');
      setState({ token, annotator: data.annotator, loading: false });
    } catch (err) {
      // Only a rejected token signs the user out; a network blip keeps the session.
      if (err instanceof ApiError && err.status === 401) signOutLocally();
      else setState((prev) => ({ ...prev, loading: false }));
    }
  }, [signOutLocally]);

  useEffect(() => {
    const token = readToken();
    if (!token) return;
    let active = true;
    request<SessionResponse>('/auth/me')
      .then((data) => {
        if (active) setState({ token, annotator: data.annotator, loading: false });
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) signOutLocally();
        else setState((prev) => ({ ...prev, loading: false }));
      });
    return () => {
      active = false;
    };
  }, [signOutLocally]);

  const startSession = useCallback((data: SessionResponse) => {
    if (!data.token) throw new ApiError('No session token returned', 500);
    storeToken(data.token);
    setState({ token: data.token, annotator: data.annotator, loading: false });
  }, []);

  const signup = useCallback(async (username: string, password: string) => {
    startSession(await request<SessionResponse>('/auth/signup', { method: 'POST', body: { username, password }, auth: false }));
  }, [startSession]);

  const signin = useCallback(async (username: string, password: string) => {
    startSession(await request<SessionResponse>('/auth/signin', { method: 'POST', body: { username, password }, auth: false }));
  }, [startSession]);

  const signout = useCallback(async () => {
    try {
      await request('/auth/signout', { method: 'POST' });
    } catch {
      // the local session ends regardless
    }
    signOutLocally();
  }, [signOutLocally]);

  const refresh = useCallback(async () => {
    const token = readToken();
    if (token) await loadSession(token);
  }, [loadSession]);

  const value = useMemo<AuthContextValue>(() => ({
    ...state,
    isAdmin: state.annotator?.role === 'admin',
    signup,
    signin,
    signout,
    authFetch,
    refresh,
  }), [state, signup, signin, signout, authFetch, refresh]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
