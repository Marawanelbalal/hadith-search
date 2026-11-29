import type { BenchmarkTable } from '../../api/research';
import { useLanguage } from '../../i18n/useLanguage';
import { formatNumber, table, td, th } from './styles';

/** Queries as rows and systems as columns for one metric; the mean is a separate footer row. */
const PerQueryTable = ({ data, metric }: { data: BenchmarkTable; metric: string }) => {
  const { t } = useLanguage();
  const names = Object.keys(data.systems).sort((a, b) =>
    (data.systems[b].mean[metric] ?? -1) - (data.systems[a].mean[metric] ?? -1));
  return (
    <div className="overflow-x-auto">
      <table className={table}>
        <thead><tr>
          <th className={th}>{t('admin.queries')}</th>
          <th className={`${th} text-end`}>{t('bench.relevant')}</th>
          {names.map((n) => <th key={n} className={`${th} text-end font-mono text-xs`}>{n.split('/').pop()}</th>)}
        </tr></thead>
        <tbody>
          {data.queries.map((q) => {
            const values = names.map((n) => data.systems[n].per_query[q.query_id]?.[metric] ?? null);
            const top = Math.max(...values.map((v) => v ?? -1));
            return (
              <tr key={q.query_id}>
                <td className={td}>
                  <span className="font-mono">{q.query_id}</span>
                  {q.text && <span dir="rtl" lang="ar" className="block max-w-xs truncate font-body-arabic" title={q.text}>{q.text}</span>}
                  {q.tags.length > 0 && <span className="block text-xs text-on-surface-variant dark:text-dark-on-surface-variant">{q.tags.join(' · ')}</span>}
                </td>
                <td className={`${td} text-end tabular-nums`}>{q.relevant} / {q.judged}</td>
                {values.map((v, i) => (
                  <td key={names[i]} className={`${td} text-end tabular-nums ${v !== null && v === top ? 'font-bold' : ''}`}>{formatNumber(v)}</td>
                ))}
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr>
            <th className={th} colSpan={2}>{t('bench.mean')}</th>
            {names.map((n) => <th key={n} className={`${th} text-end tabular-nums`}>{formatNumber(data.systems[n].mean[metric])}</th>)}
          </tr>
        </tfoot>
      </table>
    </div>
  );
};

export default PerQueryTable;
