import { useLanguage } from '../i18n/useLanguage';

interface ErrorBannerProps {
  /** A message, or a translation key such as "errors.network". */
  message: string | null;
  onDismiss?: () => void;
}

const ErrorBanner = ({ message, onDismiss }: ErrorBannerProps) => {
  const { t } = useLanguage();
  if (!message) return null;
  const text = message.startsWith('errors.') ? t(message) : message;

  return (
    <div role="alert" className="flex items-center justify-between bg-error-container dark:bg-dark-error-container text-on-error-container dark:text-dark-on-error-container rounded-lg p-4 animate-fade-in">
      <div className="flex items-center gap-3">
        <span className="material-symbols-outlined text-[20px]" aria-hidden="true">error</span>
        <span className="font-ui-label text-ui-label">{text}</span>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label={t('errors.dismiss')}
          className="material-symbols-outlined text-[20px] hover:opacity-70 transition-opacity"
        >
          close
        </button>
      )}
    </div>
  );
};

export default ErrorBanner;
