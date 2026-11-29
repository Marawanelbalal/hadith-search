import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { annotateApi } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../../components/ErrorBanner';
import LoadingSpinner from '../../components/LoadingSpinner';
import Markdown from '../../components/Markdown';
import Panel from '../../components/Panel';

type Onboarding = Awaited<ReturnType<typeof annotateApi.onboarding>>;

const OnboardingPage = () => {
  const { roundId } = useParams();
  const navigate = useNavigate();
  const { t } = useLanguage();
  const id = Number(roundId);
  const [data, setData] = useState<Onboarding | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    annotateApi.onboarding(id).then(setData).catch((err) => setError(describeError(err, t)));
  }, [id, t]);

  const acknowledge = async () => {
    setBusy(true);
    try {
      await annotateApi.acknowledge(id);
      navigate(`/dev/annotate/${id}/next`);
    } catch (err) {
      setError(describeError(err, t));
      setBusy(false);
    }
  };

  if (error) return <main className="max-w-3xl mx-auto w-full p-6"><ErrorBanner message={error} /></main>;
  if (!data) return <div className="flex justify-center py-16"><LoadingSpinner /></div>;

  return (
    <main className="flex-grow w-full max-w-3xl mx-auto px-4 sm:px-6 py-10 flex flex-col gap-6 page-enter">
      <div className="flex flex-col gap-2">
        <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('onboarding.title')}</h1>
        <p className="text-on-surface-variant dark:text-dark-on-surface-variant">{data.round.name}</p>
      </div>
      {data.guidelines_version > 1 && !data.acknowledged && <p role="status">{t('onboarding.changed')}</p>}
      {data.guidelines_md.trim() && <Panel><div dir="auto"><Markdown source={data.guidelines_md} /></div></Panel>}
      <Panel title={t('onboarding.scale')}>
        <ul className="flex flex-col gap-2">
          {['onboarding.grade0', 'onboarding.grade1', 'onboarding.grade2', 'onboarding.unresolved', 'onboarding.skip']
            .map((key) => <li key={key}>{t(key)}</li>)}
        </ul>
        <p>{t('onboarding.rubricNote')}</p>
        <p>{t('onboarding.evidence')}</p>
        <p className="text-sm text-on-surface-variant dark:text-dark-on-surface-variant">{t('onboarding.keys')}</p>
        <Link to="/dev/annotation/guidelines" className="text-primary dark:text-dark-primary hover:underline">{t('onboarding.general')}</Link>
      </Panel>
      {data.round.status === 'open' && (
        <button
          type="button"
          onClick={acknowledge}
          disabled={busy}
          className="self-start px-5 py-2.5 rounded-lg bg-primary dark:bg-dark-primary text-on-primary dark:text-dark-on-primary font-semibold disabled:opacity-50"
        >
          {t('onboarding.ack')}
        </button>
      )}
    </main>
  );
};

export default OnboardingPage;
