import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useServerMode } from '../hooks/useServerMode';
import { ThemeToggle } from './ThemeToggle';
import { LanguageToggle } from './LanguageToggle';
import { useLanguage } from '../i18n/useLanguage';
import { useAuth } from '../api/auth';
import type { AppMode } from '../utils/appMode';

interface NavbarProps {
  mode: AppMode;
  onModeChange: (mode: AppMode) => void;
}

const Navbar = ({ mode, onModeChange }: NavbarProps) => {
  const location = useLocation();
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { isAdmin } = useAuth();
  const serverMode = useServerMode();
  const [menuOpen, setMenuOpen] = useState(false);
  const [menuPath, setMenuPath] = useState(location.pathname);
  // Close the mobile menu after navigating (derived during render, no effect needed).
  if (menuPath !== location.pathname) {
    setMenuPath(location.pathname);
    setMenuOpen(false);
  }
  const isDev = mode === 'dev';
  // The annotation deployment serves no search endpoints.
  const canSearch = serverMode !== 'annotation';

  // Admin-only tools are listed for admins only; the backend refuses them for everyone else anyway.
  const navLinks = isDev
    ? [
        ...(canSearch ? [
          { labelKey: 'nav.search', path: '/dev/search', icon: 'search' },
          { labelKey: 'nav.algorithmComparison', path: '/dev/compare', icon: 'compare_arrows' },
        ] : []),
        { labelKey: 'nav.annotate', path: '/dev/annotate', icon: 'edit_note' },
        ...(isAdmin ? [
          { labelKey: 'nav.benchmarks', path: '/dev/admin/benchmark', icon: 'analytics' },
          { labelKey: 'nav.kvPairs', path: '/dev/kv-pairs', icon: 'fact_check' },
          { labelKey: 'nav.admin', path: '/dev/admin', icon: 'admin_panel_settings' },
        ] : []),
      ]
    : canSearch
      ? [{ labelKey: 'nav.search', path: '/user/search', icon: 'search' }]
      : [{ labelKey: 'nav.annotate', path: '/dev/annotate', icon: 'edit_note' }];
  const isActive = (path: string) => location.pathname === path || location.pathname.startsWith(`${path}/`);

  const handleModeToggle = () => {
    const path = location.pathname;
    const isSearch = path === '/user/search' || path === '/dev/search';

    if (isDev) {
      navigate(isSearch && canSearch ? '/user/search' : '/user/');
    } else {
      navigate(canSearch ? '/dev/search' : '/dev/annotate');
    }
    onModeChange(isDev ? 'user' : 'dev');
  };

  return (
    <header className="bg-surface dark:bg-dark-surface font-newsreader text-on-surface dark:text-dark-on-surface sticky top-0 border-b border-outline dark:border-dark-outline z-50">
      <div className="flex justify-between items-center w-full px-6 py-4 max-w-[1200px] mx-auto">
        <div className="flex items-center gap-4">
          <Link
            to={isDev ? '/dev/search' : '/user/'}
            className="text-2xl font-bold tracking-tight text-primary dark:text-dark-primary flex items-center gap-2 group"
          >
            <span className="material-symbols-outlined fill text-primary dark:text-dark-primary group-hover:rotate-90 transition-transform duration-500">
              star
            </span>
            <span className="font-display-lg text-[24px]">{t('home.title')}</span>
          </Link>
          {isDev && (
            <span className="px-2 py-0.5 rounded-full bg-primary-container dark:bg-dark-primary-container text-on-primary-container dark:text-dark-on-primary-container font-ui-caption text-ui-caption uppercase tracking-wider font-bold">
              {t('mode.dev')}
            </span>
          )}
        </div>
        <nav className="hidden md:flex gap-1 items-center font-ui-label text-ui-label">
          {navLinks.map((item) => {
            const active = isActive(item.path);
            return (
              <Link
                key={item.path}
                to={item.path}
                aria-current={active ? 'page' : undefined}
                className={`relative flex items-center gap-1.5 py-2 px-3 rounded-lg transition-colors duration-200 ${
                  active
                    ? 'text-primary dark:text-dark-primary bg-primary/5 dark:bg-dark-primary/5 font-semibold'
                    : 'text-on-surface-variant dark:text-dark-on-surface-variant hover:text-primary dark:hover:text-dark-primary hover:bg-surface-container dark:hover:bg-dark-surface-container'
                }`}
              >
                <span
                  aria-hidden="true"
                  className={`material-symbols-outlined text-[18px] transition-colors duration-200 ${
                    active ? 'fill text-primary dark:text-dark-primary' : ''
                  }`}
                >
                  {item.icon}
                </span>
                {t(item.labelKey)}
                {active && (
                  <span className="absolute bottom-0 left-1/2 -translate-x-1/2 w-1 h-1 bg-primary dark:bg-dark-primary rounded-full" />
                )}
              </Link>
            );
          })}
        </nav>
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="md:hidden w-10 h-10 flex items-center justify-center rounded-full hover:bg-surface-container dark:hover:bg-dark-surface-container"
            aria-label={t('nav.menu')}
            aria-expanded={menuOpen}
            aria-controls="mobile-nav"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            <span aria-hidden="true" className="material-symbols-outlined">{menuOpen ? 'close' : 'menu'}</span>
          </button>
          <LanguageToggle />
          <ThemeToggle />
          <button
            onClick={handleModeToggle}
            className="flex items-center gap-2 px-3 py-1.5 rounded-full border border-outline-variant dark:border-dark-outline-variant text-on-surface-variant dark:text-dark-on-surface-variant hover:bg-surface-container dark:hover:bg-dark-surface-container transition-colors duration-200 font-ui-caption text-ui-caption"
            title={isDev ? t('mode.switchToUser') : t('mode.switchToDev')}
          >
            <span className="material-symbols-outlined text-[16px]">
              {isDev ? 'person' : 'code'}
            </span>
            {isDev ? t('mode.user') : t('mode.dev')}
          </button>
        </div>
      </div>
      {menuOpen && (
        <nav id="mobile-nav" className="md:hidden flex flex-col gap-1 px-6 pb-4 font-ui-label text-ui-label">
          {navLinks.map((item) => (
            <Link
              key={item.path}
              to={item.path}
              aria-current={isActive(item.path) ? 'page' : undefined}
              className={`flex items-center gap-2 py-2 px-3 rounded-lg ${isActive(item.path)
                ? 'text-primary dark:text-dark-primary bg-primary/5 font-semibold'
                : 'text-on-surface-variant dark:text-dark-on-surface-variant hover:bg-surface-container dark:hover:bg-dark-surface-container'}`}
            >
              <span aria-hidden="true" className="material-symbols-outlined text-[18px]">{item.icon}</span>
              {t(item.labelKey)}
            </Link>
          ))}
        </nav>
      )}
    </header>
  );
};

export default Navbar;
