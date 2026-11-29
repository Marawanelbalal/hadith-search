import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../api/auth';
import { ApiError } from '../api/client';
import { describeError } from '../api/errors';
import { useLanguage } from '../i18n/useLanguage';
import { AuthField, AuthSubmit } from '../components/AuthForm';

const SigninPage = () => {
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { signin, token, loading: authLoading } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  // Return to the page that asked for sign-in (only same-app paths).
  const from = (useLocation().state as { from?: string } | null)?.from;
  const target = from && from.startsWith('/') && !from.startsWith('//') ? from : '/dev/annotate';

  useEffect(() => {
    if (!authLoading && token) navigate(target, { replace: true });
  }, [authLoading, token, navigate, target]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await signin(username, password);
      navigate(target, { replace: true });
    } catch (err) {
      // The server's reason ("Invalid username or password", "Too many attempts") is the clearest message.
      setError(err instanceof ApiError && err.detail ? err.detail : describeError(err, t));
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="flex-grow w-full max-w-md mx-auto px-4 sm:px-6 lg:px-8 py-10 lg:py-16 flex flex-col gap-8 page-enter">
      <div className="flex flex-col gap-4">
        <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('auth.signinTitle')}</h1>
        <p className="font-body-main text-body-main text-on-surface-variant dark:text-dark-on-surface-variant">
          {t('auth.signinIntro')}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        {error && <div role="alert" className="bg-error-container text-on-error-container p-4 rounded-lg text-sm">{error}</div>}
        <AuthField label={t('auth.username')} type="text" value={username} onChange={setUsername} autoComplete="username" />
        <AuthField label={t('auth.password')} type="password" value={password} onChange={setPassword}
                   autoComplete="current-password" />
        <AuthSubmit busy={loading}>{loading ? t('auth.signingIn') : t('auth.signinButton')}</AuthSubmit>
      </form>

      <p className="text-center text-sm text-on-surface-variant dark:text-dark-on-surface-variant">{t('auth.noAccount')}</p>
    </main>
  );
};

export default SigninPage;
