import { Link } from 'react-router-dom';
import { useLanguage } from '../i18n/useLanguage';

const NotFoundPage = () => {
  const { t } = useLanguage();
  return (
    <main className="flex-grow w-full max-w-xl mx-auto px-4 py-16 flex flex-col items-center gap-4 text-center">
      <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('notFound.title')}</h1>
      <p className="font-body-main text-body-main text-on-surface-variant dark:text-dark-on-surface-variant">{t('notFound.body')}</p>
      <Link to="/" className="text-primary dark:text-dark-primary hover:underline">{t('notFound.home')}</Link>
    </main>
  );
};

export default NotFoundPage;
