import { useEffect, useState } from 'react';
import { Link, Navigate, useParams, useSearchParams } from 'react-router-dom';
import { annotateApi, type ItemSummary } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../../components/ErrorBanner';
import LoadingSpinner from '../../components/LoadingSpinner';

const FILTERS = ['all', 'todo', 'unresolved', 'skipped', 'graded'] as const;

/** The annotator's own queue for a round, filterable by status. */
export const RoundItemsPage = () => {
  const { roundId } = useParams();
  const [params, setParams] = useSearchParams();
  const { t } = useLanguage();
  const status = FILTERS.includes(params.get('status') as typeof FILTERS[number]) ? params.get('status')! : 'all';
  // Results are kept with the filter they belong to, so a stale list is never shown for a new filter.
  const [loaded, setLoaded] = useState<{ key: string; items: ItemSummary[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const key = `${roundId}:${status}`;
  const items = loaded?.key === key ? loaded.items : null;

  useEffect(() => {
    let active = true;
    annotateApi.items(Number(roundId), status)
      .then((data) => { if (active) setLoaded({ key: `${roundId}:${status}`, items: data.items }); })
      .catch((err) => { if (active) setError(describeError(err, t)); });
    return () => { active = false; };
  }, [roundId, status, t]);

  return (
    <main className="flex-grow w-full max-w-4xl mx-auto px-4 sm:px-6 py-10 flex flex-col gap-5 page-enter">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-display-lg text-3xl text-primary dark:text-dark-primary">{t('item.list')}</h1>
        <Link to="/dev/annotate" className="text-primary dark:text-dark-primary hover:underline">{t('item.backToRounds')}</Link>
      </div>
      <div role="tablist" className="flex flex-wrap gap-2">
        {FILTERS.map((filter) => (
          <button
            key={filter}
            role="tab"
            type="button"
            aria-selected={status === filter}
            onClick={() => setParams({ status: filter })}
            className={`px-3 py-1.5 rounded-full border ${status === filter ? 'bg-primary text-on-primary dark:bg-dark-primary dark:text-dark-on-primary border-transparent' : 'border-outline-variant dark:border-dark-outline-variant'}`}
          >
            {t(`filter.${filter}`)}
          </button>
        ))}
      </div>
      <ErrorBanner message={error} />
      {!items && !error && <div className="flex justify-center py-10"><LoadingSpinner /></div>}
      {items && (
        <ol className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-2">
          {items.map((item) => (
            <li key={item.assignment_id}>
              <Link
                to={`/dev/annotate/${roundId}/item/${item.assignment_id}`}
                className="flex flex-col items-center gap-1 p-2 rounded-lg border border-outline-variant dark:border-dark-outline-variant hover:border-primary dark:hover:border-dark-primary"
              >
                <span className="font-semibold">#{item.position + 1}</span>
                <span className="text-xs text-on-surface-variant dark:text-dark-on-surface-variant">
                  {item.status === 'graded' ? `${t('status.graded')} ${item.grade}` : t(`status.${item.status ?? 'todo'}`)}
                </span>
              </Link>
            </li>
          ))}
        </ol>
      )}
    </main>
  );
};

/** Jump to the first item still to do (or the first item when everything is done). */
export const NextItemRedirect = () => {
  const { roundId } = useParams();
  const [target, setTarget] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { t } = useLanguage();

  useEffect(() => {
    const id = Number(roundId);
    annotateApi.items(id, 'todo', 0, 1)
      .then((todo) => todo.items.length ? todo : annotateApi.items(id, 'all', 0, 1))
      .then((data) => setTarget(data.items.length
        ? `/dev/annotate/${id}/item/${data.items[0].assignment_id}` : `/dev/annotate/${id}/items`))
      .catch((err) => setError(describeError(err, t)));
  }, [roundId, t]);

  if (error) return <main className="max-w-3xl mx-auto w-full p-6"><ErrorBanner message={error} /></main>;
  return target ? <Navigate to={target} replace /> : <div className="flex justify-center py-16"><LoadingSpinner /></div>;
};
