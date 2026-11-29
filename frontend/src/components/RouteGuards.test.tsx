import type { ReactElement } from 'react';
import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AuthContext, type AuthContextValue } from '../api/auth';
import { LanguageProvider } from '../i18n/LanguageProvider';
import { RequireAdmin, RequireAuth } from './RouteGuards';

const auth = (overrides: Partial<AuthContextValue>): AuthContextValue => ({
  token: null, annotator: null, assignments: [], loading: false, isAdmin: false,
  signup: async () => {}, signin: async () => {}, signout: async () => {},
  authFetch: async () => new Response(), refresh: async () => {}, ...overrides,
});

const signedIn = (role: 'admin' | 'annotator') => auth({
  token: 't', annotator: { id: 1, username: 'u', role, pseudonym: 'A001' }, isAdmin: role === 'admin',
});

const renderAt = (value: AuthContextValue, element: ReactElement) => render(
  <AuthContext.Provider value={value}>
    <LanguageProvider>
      <MemoryRouter initialEntries={['/private']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="/private" element={element} />
          <Route path="/dev/annotation/signin" element={<p>sign-in page</p>} />
        </Routes>
      </MemoryRouter>
    </LanguageProvider>
  </AuthContext.Provider>,
);

describe('route guards', () => {
  it('sends signed-out visitors to sign-in', () => {
    renderAt(auth({}), <RequireAuth><p>secret</p></RequireAuth>);
    expect(screen.getByText('sign-in page')).toBeTruthy();
  });

  it('shows the page to signed-in users', () => {
    renderAt(signedIn('annotator'), <RequireAuth><p>secret</p></RequireAuth>);
    expect(screen.getByText('secret')).toBeTruthy();
  });

  it('keeps annotators out of admin pages', () => {
    renderAt(signedIn('annotator'), <RequireAdmin><p>admin tools</p></RequireAdmin>);
    expect(screen.queryByText('admin tools')).toBeNull();
    expect(screen.getByRole('alert')).toBeTruthy();
  });

  it('lets admins in', () => {
    renderAt(signedIn('admin'), <RequireAdmin><p>admin tools</p></RequireAdmin>);
    expect(screen.getByText('admin tools')).toBeTruthy();
  });
});
