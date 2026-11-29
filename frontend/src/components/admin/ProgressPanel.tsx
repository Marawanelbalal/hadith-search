import { useEffect, useState } from 'react';
import { adminApi, type AnnotatorProgress } from '../../api/research';
import { useLanguage } from '../../i18n/useLanguage';
import Panel from '../Panel';
import { table, td, th } from './styles';

const seconds = (ms: number | null) => (ms === null ? '—' : `${Math.round(ms / 1000)} s`);

const ProgressPanel = ({ roundId, refreshKey }: { roundId: number; refreshKey: unknown }) => {
  const { t } = useLanguage();
  const [rows, setRows] = useState<AnnotatorProgress[]>([]);

  useEffect(() => {
    adminApi.progress(roundId).then((d) => setRows(d.annotators)).catch(() => undefined);
  }, [roundId, refreshKey]);

  if (!rows.length) return null;
  return (
    <Panel title={t('admin.rounds.progress')}>
      <div className="overflow-x-auto">
        <table className={table}>
          <thead><tr>
            {['admin.users.pseudonym', 'status.graded', 'status.unresolved', 'status.skipped', 'admin.rounds.remaining',
              'admin.rounds.medianTime', 'admin.rounds.onboarded', 'admin.rounds.lastActivity']
              .map((key) => <th key={key} className={th}>{t(key)}</th>)}
          </tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td className={`${td} font-mono`}>{r.pseudonym} <span className="font-sans text-xs">({r.username})</span></td>
                <td className={`${td} tabular-nums`}>{r.graded} / {r.assigned}</td>
                <td className={`${td} tabular-nums`}>{r.unresolved}</td>
                <td className={`${td} tabular-nums`}>{r.skipped}</td>
                <td className={`${td} tabular-nums`}>{r.remaining}</td>
                <td className={`${td} tabular-nums`}>{seconds(r.median_ms_per_item)}</td>
                <td className={td}>{r.acked_version ? `v${r.acked_version}` : t('common.no')}</td>
                <td className={td}>{r.last_activity ? new Date(r.last_activity).toLocaleString() : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
};

export default ProgressPanel;
