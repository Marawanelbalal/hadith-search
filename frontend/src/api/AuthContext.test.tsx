import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, render, screen, waitFor } from '@testing-library/react';
import { AuthProvider } from './AuthContext';
import { useAuth } from './auth';
import { request, TOKEN_KEY } from './client';

const Who = () => {
  const { annotator, token } = useAuth();
  return <p>{token && annotator ? `signed in as ${annotator.username}` : 'signed out'}</p>;
};

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
});

describe('AuthProvider', () => {
  it('signs out when any request finds the session expired', async () => {
    localStorage.setItem(TOKEN_KEY, 'tok');
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(new Response(
      JSON.stringify({ annotator: { id: 1, username: 'worker1', role: 'annotator', pseudonym: 'A002' } })));
    render(<AuthProvider><Who /></AuthProvider>);
    expect(await screen.findByText('signed in as worker1')).toBeTruthy();

    fetchMock.mockResolvedValueOnce(new Response('{"detail":"Session expired"}', { status: 401 }));
    await act(async () => { await request('/annotate/rounds').catch(() => undefined); });
    await waitFor(() => expect(screen.getByText('signed out')).toBeTruthy());
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
  });

  it('keeps the session when a request without a token gets 401 (a failed sign-in)', async () => {
    localStorage.setItem(TOKEN_KEY, 'tok');
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(new Response(
      JSON.stringify({ annotator: { id: 1, username: 'worker1', role: 'annotator', pseudonym: 'A002' } })));
    render(<AuthProvider><Who /></AuthProvider>);
    await screen.findByText('signed in as worker1');
    fetchMock.mockResolvedValueOnce(new Response('{"detail":"Invalid username or password"}', { status: 401 }));
    await act(async () => { await request('/auth/signin', { method: 'POST', body: {}, auth: false }).catch(() => undefined); });
    expect(screen.getByText('signed in as worker1')).toBeTruthy();
  });
});
