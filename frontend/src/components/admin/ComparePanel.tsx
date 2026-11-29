import { useState } from 'react';
import { benchmarkApi, type Comparison } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../ErrorBanner';
import Panel from '../Panel';
import DeltaChart from './DeltaChart';
import { formatNumber, input, secondaryButton } from './styles';

interface Props {
  systems: string[];
  metric: string;
  depths: string;
  judgmentSet: string;
  tag: string;
}

const ComparePanel = ({ systems, metric, depths, judgmentSet, tag }: Props) => {
  const { t } = useLanguage();
  const [a, setA] = useState(systems[0] ?? '');
  const [b, setB] = useState(systems[1] ?? '');
  const [result, setResult] = useState<Comparison | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = () => {
    setError(null);
    benchmarkApi.compare({ a, b, metric, depths, judgment_set: judgmentSet, tag })
      .then(setResult).catch((err) => setError(describeError(err, t)));
  };

  return (
    <Panel title={t('bench.compare')}>
      <div className="flex flex-wrap items-end gap-3">
        {[['A', a, setA], ['B', b, setB]].map(([label, value, set]) => (
          <label key={label as string} className="flex flex-col gap-1">
            <span>{label as string}</span>
            <select className={input} value={value as string} onChange={(e) => { (set as (v: string) => void)(e.target.value); setResult(null); }}>
              {systems.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
        ))}
        <button type="button" className={secondaryButton} disabled={!a || !b || a === b} onClick={run}>{t('bench.runCompare')}</button>
      </div>
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {result && result.metric === metric && (
        <>
          <p>
            {t('bench.compareSummary', {
              metric, diff: formatNumber(result.mean_difference),
              low: formatNumber(result.ci?.[0]), high: formatNumber(result.ci?.[1]),
              p: formatNumber(result.p_greater, 2), wins: result.wins, losses: result.losses, ties: result.ties,
            })}
          </p>
          <DeltaChart rows={result.per_query} nameA={result.a} nameB={result.b} metric={metric} />
        </>
      )}
    </Panel>
  );
};

export default ComparePanel;
