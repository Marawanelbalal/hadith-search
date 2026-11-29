import { NavLink } from 'react-router-dom';
import { useLanguage } from '../../i18n/useLanguage';

const LINKS = [
  { to: '/dev/admin', key: 'admin.overview', end: true },
  { to: '/dev/admin/ingest', key: 'admin.ingest', end: false },
  { to: '/dev/admin/rounds', key: 'admin.rounds', end: false },
  { to: '/dev/admin/benchmark', key: 'admin.benchmark', end: false },
  { to: '/dev/admin/users', key: 'admin.users', end: false },
];

const AdminNav = () => {
  const { t } = useLanguage();
  return (
    <nav aria-label={t('admin.title')} className="flex flex-wrap gap-2 border-b border-outline-variant dark:border-dark-outline-variant pb-3">
      {LINKS.map((link) => (
        <NavLink
          key={link.to}
          to={link.to}
          end={link.end}
          className={({ isActive }) => `px-3 py-1.5 rounded-lg font-ui-label ${isActive
            ? 'bg-primary/10 text-primary dark:text-dark-primary font-semibold'
            : 'text-on-surface-variant dark:text-dark-on-surface-variant hover:bg-surface-container dark:hover:bg-dark-surface-container'}`}
        >
          {t(link.key)}
        </NavLink>
      ))}
    </nav>
  );
};

export default AdminNav;
