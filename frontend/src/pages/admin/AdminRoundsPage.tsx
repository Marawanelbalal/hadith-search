import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { adminApi, type RoundSummary } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../../components/ErrorBanner';
import LoadingSpinner from '../../components/LoadingSpinner';
import Panel from '../../components/Panel';
import { table, td, th } from '../../components/admin/styles';

const AdminRoundsPage = () => {
  const { t } = useLanguage();
  const [rounds, setRounds] = useState<RoundSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi.rounds().then((d) => setRounds(d.rounds)).catch((err) => setError(describeError(err, t)));
  }, [t]);

  if (error) return <ErrorBanner message={error} />;
  if (!rounds) return <div className="flex justify-center py-10"><LoadingSpinner /></div>;
  if (!rounds.length) return <p>{t('admin.rounds.empty')}</p>;

  return (
    <Panel title={t('admin.rounds')}>
      <div className="overflow-x-auto">
        <table className={table}>
          <thead><tr>
            <th className={th}>{t('admin.ingest.name')}</th><th className={th}>{t('admin.rounds.status')}</th>
            <th className={th}>{t('admin.rounds.items')}</th><th className={th}>{t('admin.rounds.overlap')}</th>
            <th className={th}>{t('admin.rounds.annotators')}</th><th className={th}>{t('admin.rounds.labelled')}</th>
          </tr></thead>
          <tbody>
            {rounds.map((r) => (
              <tr key={r.id}>
                <td className={td}>
                  <Link className="text-primary dark:text-dark-primary hover:underline" to={`/dev/admin/rounds/${r.id}`}>{r.name}</Link>
                  {r.kind === 'pilot' && <span className="ms-2 text-xs">({t('annotate.pilot')})</span>}
                </td>
                <td className={td}>{t(`admin.rounds.status.${r.status}`)}</td>
                <td className={`${td} tabular-nums`}>{r.items}</td>
                <td className={`${td} tabular-nums`}>{r.overlap_items}</td>
                <td className={`${td} tabular-nums`}>{r.annotators}</td>
                <td className={`${td} tabular-nums`}>{r.labelled} / {r.assignments}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
};

export default AdminRoundsPage;
