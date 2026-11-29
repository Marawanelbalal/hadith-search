import { Suspense } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import Navbar from '../components/Navbar';
import ErrorBoundary from '../components/ErrorBoundary';
import LoadingSpinner from '../components/LoadingSpinner';
import { useLanguage } from '../i18n/useLanguage';
import type { AppMode } from '../utils/appMode';

const Layout = ({ mode, setMode }: { mode: AppMode; setMode: (mode: AppMode) => void }) => {
  const { t } = useLanguage();
  const location = useLocation();
  return (
    <div className="flex flex-col min-h-screen bg-background dark:bg-dark-background text-on-background dark:text-dark-on-background font-body-main text-body-main antialiased">
      <Navbar mode={mode} onModeChange={setMode} />
      {/* Keyed by path so a crash on one page clears when the user navigates away. */}
      <ErrorBoundary key={location.pathname} title={t('errors.boundaryTitle')} reloadLabel={t('errors.reload')}>
        <Suspense fallback={<div className="flex justify-center py-16" role="status" aria-label={t('common.loading')}><LoadingSpinner /></div>}>
          <Outlet />
        </Suspense>
      </ErrorBoundary>
    </div>
  );
};

export default Layout;
