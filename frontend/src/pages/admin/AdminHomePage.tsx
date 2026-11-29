import { useEffect, useState } from 'react';
import { adminApi, type Overview } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../../components/ErrorBanner';
import LoadingSpinner from '../../components/LoadingSpinner';
import Panel from '../../components/Panel';
import { table, td, th } from '../../components/admin/styles';

const AdminHomePage = () => {
  const { t } = useLanguage();
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi.overview().then(setData).catch((err) => setError(describeError(err, t)));
  }, [t]);

  if (error) return <ErrorBanner message={error} />;
  if (!data) return <div className="flex justify-center py-10"><LoadingSpinner /></div>;

  const tiles = [
    ['admin.queries', data.queries], ['admin.judgments', data.judgments], ['admin.runs', data.runs],
    ['admin.pools', data.pools], ['admin.rounds', Object.values(data.rounds).reduce((a, b) => a + b, 0)],
    ['admin.users', Object.values(data.users).reduce((a, b) => a + b, 0)],
  ] as const;

  return (
    <div className="flex flex-col gap-6">
      <dl className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {tiles.map(([key, value]) => (
          <div key={key} className="p-4 rounded-xl border border-outline-variant dark:border-dark-outline-variant">
            <dt className="text-sm text-on-surface-variant dark:text-dark-on-surface-variant">{t(key)}</dt>
            <dd className="text-2xl font-semibold tabular-nums">{value.toLocaleString()}</dd>
          </div>
        ))}
      </dl>
      <Panel title={t('admin.recent')}>
        <div className="overflow-x-auto">
          <table className={table}>
            <thead><tr>
              <th className={th}>{t('admin.ingest.kind')}</th><th className={th}>{t('admin.ingest.name')}</th>
              <th className={th}>{t('admin.ingest.rows')}</th><th className={th}>{t('admin.ingest.when')}</th>
              <th className={th}>{t('admin.ingest.by')}</th>
            </tr></thead>
            <tbody>
              {data.recent_batches.map((b) => (
                <tr key={b.id}>
                  <td className={td}>{b.kind}</td><td className={td}>{b.name}</td>
                  <td className={`${td} tabular-nums`}>{b.row_count.toLocaleString()}</td>
                  <td className={td}>{new Date(b.uploaded_at).toLocaleString()}</td><td className={td}>{b.uploaded_by ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
};

export default AdminHomePage;
