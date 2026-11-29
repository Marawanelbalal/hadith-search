import { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../api/auth';
import { ApiError } from '../api/client';
import { describeError } from '../api/errors';
import { useLanguage } from '../i18n/useLanguage';
import { AuthField, AuthSubmit } from '../components/AuthForm';

const SignupPage = () => {
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { signup, token, loading: authLoading } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!authLoading && token) navigate('/dev/annotate');
  }, [authLoading, token, navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (username.length < 3) return setError(t('auth.usernameTooShort'));
    if (password.length < 10) return setError(t('auth.passwordTooShort'));
    if (password !== confirmPassword) return setError(t('auth.passwordMismatch'));

    setLoading(true);
    try {
      await signup(username, password);
      navigate('/dev/annotation/guidelines');
    } catch (err) {
      // Open signup is disabled unless the server enables it; accounts come from the admin.
      setError(err instanceof ApiError && err.status === 404 ? t('auth.signupClosed') : describeError(err, t));
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="flex-grow w-full max-w-md mx-auto px-4 sm:px-6 lg:px-8 py-10 lg:py-16 flex flex-col gap-8 page-enter">
      <div className="flex flex-col gap-4">
        <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('auth.signupTitle')}</h1>
        <p className="font-body-main text-body-main text-on-surface-variant dark:text-dark-on-surface-variant">
          {t('auth.signupIntro')}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        {error && <div role="alert" className="bg-error-container text-on-error-container p-4 rounded-lg text-sm">{error}</div>}
        <AuthField label={t('auth.username')} type="text" value={username} onChange={setUsername} autoComplete="username" />
        <AuthField label={t('auth.password')} type="password" value={password} onChange={setPassword}
                   autoComplete="new-password" hint={t('auth.passwordHint')} />
        <AuthField label={t('auth.confirmPassword')} type="password" value={confirmPassword}
                   onChange={setConfirmPassword} autoComplete="new-password" />
        <AuthSubmit busy={loading}>{loading ? t('auth.creatingAccount') : t('auth.signupButton')}</AuthSubmit>
      </form>

      <div className="text-center text-sm text-on-surface-variant dark:text-dark-on-surface-variant">
        {t('auth.haveAccount')}{' '}
        <Link to="/dev/annotation/signin" className="text-primary dark:text-dark-primary hover:underline">
          {t('auth.signinButton')}
        </Link>
      </div>
    </main>
  );
};

export default SignupPage;
