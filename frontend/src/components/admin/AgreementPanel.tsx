import { useEffect, useState } from 'react';
import { adminApi, downloadExport, type AgreementReport, type AgreementSummary } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../ErrorBanner';
import Panel from '../Panel';
import { formatNumber, secondaryButton, table, td, th } from './styles';

const Stats = ({ title, stats, alpha }: { title: string; stats: AgreementSummary; alpha?: number | null }) => {
  const { t } = useLanguage();
  const rows: [string, number | null][] = [
    ['admin.rounds.n', stats.n], ['admin.rounds.kappa', stats.weighted_kappa],
    ['admin.rounds.raw', stats.raw_agreement], ['admin.rounds.binary', stats.binary_agreement],
  ];
  if (alpha !== undefined) rows.splice(2, 0, ['admin.rounds.alpha', alpha]);
  return (
    <div className="flex flex-col gap-2">
      <h3 className="font-semibold">{title}</h3>
      <dl className="grid grid-cols-[auto_auto] gap-x-4 gap-y-1 text-sm w-fit">
        {rows.map(([key, value]) => (
          <div key={key} className="contents">
            <dt>{t(key)}</dt><dd className="tabular-nums text-end">{formatNumber(value)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
};

const AgreementPanel = ({ roundId, refreshKey }: { roundId: number; refreshKey: unknown }) => {
  const { t } = useLanguage();
  const [report, setReport] = useState<AgreementReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi.agreement(roundId).then(setReport).catch((err) => setError(describeError(err, t)));
  }, [roundId, refreshKey, t]);

  const download = (unblind: boolean) => downloadExport(roundId, unblind).catch((err) => setError(describeError(err, t)));
  const llm = report?.llm_vs_human;

  return (
    <Panel title={t('admin.rounds.agreement')} actions={
      <div className="flex flex-wrap gap-2">
        <button type="button" className={secondaryButton} onClick={() => download(false)}>{t('admin.rounds.exportBlind')}</button>
        <button type="button" className={secondaryButton} onClick={() => download(true)}>{t('admin.rounds.exportUnblind')}</button>
      </div>
    }>
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {report && (
        <>
          <p className="text-sm text-on-surface-variant dark:text-dark-on-surface-variant">
            {Object.entries(report.labels).map(([status, n]) => `${t(`status.${status}`)}: ${n}`).join(' · ') || t('admin.rounds.noLabels')}
          </p>
          <div className="grid md:grid-cols-3 gap-6">
            <Stats title={t('admin.rounds.humanHuman')} stats={report.human_vs_human} alpha={report.human_vs_human.krippendorff_alpha} />
            {llm && <Stats title={`${t('admin.rounds.llmHuman')} · ${t('admin.rounds.weighted')}`} stats={llm.design_weighted} />}
            {llm && <Stats title={`${t('admin.rounds.llmHuman')} · ${t('admin.rounds.unweighted')}`} stats={llm.unweighted} />}
          </div>
          {llm && Object.keys(llm.per_annotator).length > 0 && (
            <div className="overflow-x-auto">
              <h3 className="font-semibold mb-2">{t('admin.rounds.perAnnotator')}</h3>
              <table className={table}>
                <thead><tr>
                  <th className={th}>{t('admin.users.pseudonym')}</th><th className={`${th} text-end`}>{t('admin.rounds.n')}</th>
                  <th className={`${th} text-end`}>{t('admin.rounds.kappa')}</th><th className={`${th} text-end`}>{t('admin.rounds.raw')}</th>
                </tr></thead>
                <tbody>
                  {Object.entries(llm.per_annotator).map(([name, s]) => (
                    <tr key={name}>
                      <td className={`${td} font-mono`}>{name}</td><td className={`${td} text-end tabular-nums`}>{s.n}</td>
                      <td className={`${td} text-end tabular-nums`}>{formatNumber(s.weighted_kappa)}</td>
                      <td className={`${td} text-end tabular-nums`}>{formatNumber(s.raw_agreement)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </Panel>
  );
};

export default AgreementPanel;
