import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { annotateApi, type MyRound } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../../components/ErrorBanner';
import LoadingSpinner from '../../components/LoadingSpinner';
import Panel from '../../components/Panel';
import ProgressBar from '../../components/ProgressBar';

const link = 'px-4 py-2 rounded-lg bg-primary dark:bg-dark-primary text-on-primary dark:text-dark-on-primary font-semibold';
const secondary = 'px-4 py-2 rounded-lg border border-outline-variant dark:border-dark-outline-variant';

const AnnotateHomePage = () => {
  const { t } = useLanguage();
  const [rounds, setRounds] = useState<MyRound[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    annotateApi.rounds().then((data) => setRounds(data.rounds)).catch((err) => setError(describeError(err, t)));
  }, [t]);

  return (
    <main className="flex-grow w-full max-w-4xl mx-auto px-4 sm:px-6 py-10 flex flex-col gap-6 page-enter">
      <div className="flex flex-col gap-2">
        <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('annotate.title')}</h1>
        <p className="text-on-surface-variant dark:text-dark-on-surface-variant">{t('annotate.subtitle')}</p>
      </div>
      <ErrorBanner message={error} />
      {!rounds && !error && <div className="flex justify-center py-10"><LoadingSpinner /></div>}
      {rounds?.length === 0 && <p>{t('annotate.empty')}</p>}
      {rounds?.map((round) => {
        const done = round.graded + round.unresolved + round.skipped;
        return (
          <Panel key={round.id} title={round.name} actions={
            <div className="flex gap-2 text-sm">
              {round.kind === 'pilot' && <span className="px-2 py-0.5 rounded-full bg-secondary-container dark:bg-dark-secondary-container">{t('annotate.pilot')}</span>}
              {round.status === 'closed' && <span className="px-2 py-0.5 rounded-full bg-surface-container dark:bg-dark-surface-container">{t('annotate.closed')}</span>}
            </div>
          }>
            <ProgressBar done={done} total={round.assigned} label={t('annotate.progress', { done, total: round.assigned })} />
            <div className="flex flex-wrap gap-3">
              {round.status === 'open' && !round.onboarded && (
                <Link className={link} to={`/dev/annotate/${round.id}/onboarding`}>{t('annotate.readGuidelines')}</Link>
              )}
              {round.status === 'open' && round.onboarded && done < round.assigned && (
                <Link className={link} to={`/dev/annotate/${round.id}/next`}>{done ? t('annotate.continue') : t('annotate.start')}</Link>
              )}
              <Link className={secondary} to={`/dev/annotate/${round.id}/items`}>{t('annotate.review')}</Link>
            </div>
          </Panel>
        );
      })}
    </main>
  );
};

export default AnnotateHomePage;
