import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../api/auth';
import { useLanguage } from '../i18n/useLanguage';
import LoadingSpinner from './LoadingSpinner';

const SIGNIN_PATH = '/dev/annotation/signin';

/** Render children only for a signed-in account; otherwise go to sign-in and come back after. */
export const RequireAuth = ({ children }: { children: ReactNode }) => {
  const { token, annotator, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="flex justify-center py-16"><LoadingSpinner /></div>;
  if (!token || !annotator) {
    return <Navigate to={SIGNIN_PATH} replace state={{ from: location.pathname + location.search }} />;
  }
  return <>{children}</>;
};

/** Render children only for admins. The backend enforces the same rule on every admin endpoint. */
export const RequireAdmin = ({ children }: { children: ReactNode }) => {
  const { isAdmin } = useAuth();
  const { t } = useLanguage();
  return (
    <RequireAuth>
      {isAdmin ? children : (
        <main className="flex-grow w-full max-w-xl mx-auto px-4 py-16 text-center">
          <p role="alert" className="font-body-main text-body-main text-on-surface-variant dark:text-dark-on-surface-variant">
            {t('auth.adminOnly')}
          </p>
        </main>
      )}
    </RequireAuth>
  );
};
