import { Outlet } from 'react-router-dom';
import { useLanguage } from '../../i18n/useLanguage';
import AdminNav from './AdminNav';

const AdminLayout = () => {
  const { t } = useLanguage();
  return (
    <main className="flex-grow w-full max-w-6xl mx-auto px-4 sm:px-6 py-8 flex flex-col gap-6 page-enter">
      <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('admin.title')}</h1>
      <AdminNav />
      <Outlet />
    </main>
  );
};

export default AdminLayout;
