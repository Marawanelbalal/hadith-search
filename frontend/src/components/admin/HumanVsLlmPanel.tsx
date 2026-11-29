import { useState } from 'react';
import { benchmarkApi, type HumanVsLlm } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../ErrorBanner';
import Panel from '../Panel';
import { formatNumber, input, secondaryButton, table, td, th } from './styles';

interface Props {
  rounds: { id: number; name: string }[];
  metric: string;
  depths: string;
  judgmentSet: string;
}

/** Sensitivity check: does the system ordering survive replacing LLM grades with human grades? */
const HumanVsLlmPanel = ({ rounds, metric, depths, judgmentSet }: Props) => {
  const { t } = useLanguage();
  const [roundId, setRoundId] = useState(rounds[0]?.id ?? 0);
  const [result, setResult] = useState<HumanVsLlm | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (!rounds.length) return null;

  const run = () => {
    setError(null);
    benchmarkApi.humanVsLlm({ round_id: roundId, metric, depths, judgment_set: judgmentSet })
      .then(setResult).catch((err) => setError(describeError(err, t)));
  };

  return (
    <Panel title={t('bench.humanVsLlm')}>
      <p className="text-sm text-on-surface-variant dark:text-dark-on-surface-variant">{t('bench.humanVsLlmHelp')}</p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1">
          <span>{t('admin.ingest.round')}</span>
          <select className={input} value={roundId} onChange={(e) => { setRoundId(Number(e.target.value)); setResult(null); }}>
            {rounds.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </label>
        <button type="button" className={secondaryButton} onClick={run}>{t('bench.runCompare')}</button>
      </div>
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {result && (
        <>
          <p>{t('bench.humanVsLlmSummary', { items: result.items_with_human_grades, tau: formatNumber(result.kendall_tau) })}</p>
          <div className="overflow-x-auto">
            <table className={table}>
              <thead><tr>
                <th className={th}>{t('bench.system')}</th><th className={`${th} text-end`}>{t('bench.llmLabels')}</th>
                <th className={`${th} text-end`}>{t('bench.humanLabels')}</th><th className={`${th} text-end`}>{t('bench.rankChange')}</th>
              </tr></thead>
              <tbody>{result.systems.map((s) => (
                <tr key={s.system}>
                  <td className={`${td} font-mono`}>{s.system}</td>
                  <td className={`${td} text-end tabular-nums`}>{formatNumber(s.llm)} (#{s.llm_rank})</td>
                  <td className={`${td} text-end tabular-nums`}>{formatNumber(s.human)} (#{s.human_rank})</td>
                  <td className={`${td} text-end tabular-nums`}>{s.llm_rank === s.human_rank ? '=' : s.human_rank < s.llm_rank ? `↑${s.llm_rank - s.human_rank}` : `↓${s.human_rank - s.llm_rank}`}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </>
      )}
    </Panel>
  );
};

export default HumanVsLlmPanel;
