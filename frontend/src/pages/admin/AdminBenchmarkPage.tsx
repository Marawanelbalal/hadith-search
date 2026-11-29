import { useEffect, useState } from 'react';
import { benchmarkApi, type BenchmarkTable } from '../../api/research';
import { isAbort } from '../../api/client';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../../components/ErrorBanner';
import LoadingSpinner from '../../components/LoadingSpinner';
import Panel from '../../components/Panel';
import SummaryTable from '../../components/admin/SummaryTable';
import PerQueryTable from '../../components/admin/PerQueryTable';
import ComparePanel from '../../components/admin/ComparePanel';
import HumanVsLlmPanel from '../../components/admin/HumanVsLlmPanel';
import { input } from '../../components/admin/styles';

const DEPTHS = '10,50,100';
type Options = Awaited<ReturnType<typeof benchmarkApi.options>>;

const AdminBenchmarkPage = () => {
  const { t } = useLanguage();
  const [options, setOptions] = useState<Options | null>(null);
  const [judgmentSet, setJudgmentSet] = useState('');
  const [tag, setTag] = useState('');
  const [depth, setDepth] = useState(50);
  const [result, setResult] = useState<{ key: string; data: BenchmarkTable } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const key = `${judgmentSet}|${tag}`;
  const data = result?.key === key ? result.data : null;

  useEffect(() => {
    benchmarkApi.options().then(setOptions).catch((err) => setError(describeError(err, t)));
  }, [t]);

  useEffect(() => {
    if (!options || !options.judgment_sets.length || !options.runs.length) return;
    const controller = new AbortController();
    benchmarkApi.table({ judgment_set: judgmentSet, depths: DEPTHS, tag, bootstrap: 1000 }, controller.signal)
      .then((table) => setResult({ key: `${judgmentSet}|${tag}`, data: table }))
      .catch((err) => { if (!isAbort(err)) setError(describeError(err, t)); });
    return () => controller.abort();
  }, [options, judgmentSet, tag, t]);

  if (error) return <ErrorBanner message={error} onDismiss={() => setError(null)} />;
  if (!options) return <div className="flex justify-center py-10"><LoadingSpinner /></div>;
  if (!options.judgment_sets.length || !options.runs.length) return <p>{t('bench.empty')}</p>;

  const metric = `ndcg@${depth}`;
  const systems = data ? Object.keys(data.systems) : [];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end gap-3" role="group" aria-label={t('bench.filters')}>
        <label className="flex flex-col gap-1">
          <span>{t('bench.judgmentSet')}</span>
          <select className={input} value={judgmentSet} onChange={(e) => setJudgmentSet(e.target.value)}>
            <option value="">{t('bench.latest')}</option>
            {options.judgment_sets.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span>{t('bench.tag')}</span>
          <select className={input} value={tag} onChange={(e) => setTag(e.target.value)}>
            <option value="">{t('filter.all')}</option>
            {options.tags.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span>{t('bench.cutoff')}</span>
          <select className={input} value={depth} onChange={(e) => setDepth(Number(e.target.value))}>
            {DEPTHS.split(',').map((d) => <option key={d} value={d}>@{d}</option>)}
          </select>
        </label>
      </div>
      {!data && <div className="flex justify-center py-10"><LoadingSpinner /></div>}
      {data && (
        <>
          <Panel title={t('bench.summary')}><SummaryTable data={data} depth={depth} /></Panel>
          <ComparePanel key={systems.join(',')} systems={systems} metric={metric} depths={DEPTHS} judgmentSet={judgmentSet} tag={tag} />
          <HumanVsLlmPanel rounds={options.rounds} metric={metric} depths={DEPTHS} judgmentSet={judgmentSet} />
          <Panel title={t('bench.perQuery', { metric })}><PerQueryTable data={data} metric={metric} /></Panel>
        </>
      )}
    </div>
  );
};

export default AdminBenchmarkPage;
