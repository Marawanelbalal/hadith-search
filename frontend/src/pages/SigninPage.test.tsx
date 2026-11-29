import { describe, expect, it, vi } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import SigninPage from './SigninPage';
import { AuthContext, type AuthContextValue } from '../api/auth';
import { ApiError } from '../api/client';
import { renderWithProviders } from '../test/render';

const auth = (signin: AuthContextValue['signin']): AuthContextValue => ({
  token: null, annotator: null, loading: false, isAdmin: false, signin,
  signup: vi.fn(), signout: vi.fn(), authFetch: vi.fn(), refresh: vi.fn(),
});

describe('SigninPage', () => {
  it('labels its fields and shows the server reason on failure', async () => {
    const signin = vi.fn().mockRejectedValue(new ApiError('Unauthorized', 401, 'Invalid username or password'));
    renderWithProviders(<AuthContext.Provider value={auth(signin)}><SigninPage /></AuthContext.Provider>);
    await userEvent.type(screen.getByLabelText('Username'), 'worker1');
    await userEvent.type(screen.getByLabelText('Password'), 'not-the-password');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(signin).toHaveBeenCalledWith('worker1', 'not-the-password');
    expect((await screen.findByRole('alert')).textContent).toBe('Invalid username or password');
    expect(screen.queryByRole('link', { name: /sign up/i })).toBeNull();  // accounts come from the admin
  });
});
