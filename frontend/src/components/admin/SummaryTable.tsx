import { useState } from 'react';
import type { BenchmarkTable } from '../../api/research';
import { useLanguage } from '../../i18n/useLanguage';
import { formatNumber, table, td, th } from './styles';

/** One row per system: mean metrics with bootstrap CIs; click a column to sort; best value in bold. */
const SummaryTable = ({ data, depth }: { data: BenchmarkTable; depth: number }) => {
  const { t } = useLanguage();
  const columns = [`ndcg@${depth}`, `recall@${depth}`, `precision@${depth}`, 'rr', `judged@${depth}`];
  const [sortKey, setSortKey] = useState(columns[0]);
  const key = columns.includes(sortKey) ? sortKey : columns[0];
  const names = Object.keys(data.systems).sort((a, b) =>
    (data.systems[b].mean[key] ?? -1) - (data.systems[a].mean[key] ?? -1));
  const best = Object.fromEntries(columns.map((c) => [c, Math.max(...names.map((n) => data.systems[n].mean[c] ?? -1))]));
  const incomplete = names.filter((n) => (data.systems[n].mean[`judged@${depth}`] ?? 1) < 1);

  return (
    <div className="flex flex-col gap-3">
      <div className="overflow-x-auto">
        <table className={table}>
          <thead><tr>
            <th className={th}>{t('bench.system')}</th>
            {columns.map((c) => (
              <th key={c} className={`${th} text-end`} aria-sort={key === c ? 'descending' : 'none'}>
                <button type="button" onClick={() => setSortKey(c)} className="hover:underline">{c}{key === c ? ' ↓' : ''}</button>
              </th>
            ))}
          </tr></thead>
          <tbody>
            {names.map((name) => {
              const system = data.systems[name];
              return (
                <tr key={name}>
                  <td className={`${td} font-mono`}>{name}</td>
                  {columns.map((c) => {
                    const value = system.mean[c];
                    const ci = system.ci[c];
                    return (
                      <td key={c} className={`${td} text-end tabular-nums ${value !== null && value === best[c] ? 'font-bold' : ''}`}>
                        {formatNumber(value)}
                        {ci && <span className="block text-xs font-normal text-on-surface-variant dark:text-dark-on-surface-variant">[{formatNumber(ci[0])}, {formatNumber(ci[1])}]</span>}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-sm text-on-surface-variant dark:text-dark-on-surface-variant">
        {t('bench.summaryNote', { queries: data.queries.length })}
      </p>
      {incomplete.length > 0 && (
        <p role="status" className="text-sm p-2 rounded bg-surface-container dark:bg-dark-surface-container">
          {t('bench.coverageWarning', { depth, systems: incomplete.join(', ') })}
        </p>
      )}
    </div>
  );
};

export default SummaryTable;
