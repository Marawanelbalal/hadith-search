import { useEffect, useState } from 'react';
import { adminApi, type RoundDetail } from '../../api/research';
import { useLanguage } from '../../i18n/useLanguage';
import Panel from '../Panel';
import { input, primaryButton, secondaryButton } from './styles';

interface Props {
  round: RoundDetail;
  run: (action: () => Promise<RoundDetail | unknown>) => void;
}

const RoundSettingsPanel = ({ round, run }: Props) => {
  const { t } = useLanguage();
  const [guidelines, setGuidelines] = useState(round.guidelines_md);
  const [judgmentSets, setJudgmentSets] = useState<string[]>([]);

  // The parent remounts this panel (key) when a new guidelines version is saved.
  useEffect(() => {
    adminApi.judgmentSets().then((d) => setJudgmentSets(d.judgment_sets.map((s) => s.name))).catch(() => undefined);
  }, []);

  const status = (next: string) => run(() => adminApi.changeRound(round.id, { status: next }));

  return (
    <Panel title={`${round.name} · ${t(`admin.rounds.status.${round.status}`)}`} actions={
      <div className="flex gap-2">
        {round.status === 'draft' && <button type="button" className={primaryButton} onClick={() => status('open')}>{t('admin.rounds.open')}</button>}
        {round.status === 'open' && <button type="button" className={secondaryButton} onClick={() => status('closed')}>{t('admin.rounds.close')}</button>}
        {round.status === 'closed' && <button type="button" className={secondaryButton} onClick={() => status('open')}>{t('admin.rounds.reopen')}</button>}
      </div>
    }>
      <dl className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-sm">
        {[['admin.rounds.items', round.items], ['admin.rounds.overlap', round.overlap_items],
          ['admin.rounds.pilotItems', round.pilot_items], ['admin.queries', round.queries],
          ['admin.rounds.labelled', `${round.labelled} / ${round.assignments}`]].map(([key, value]) => (
          <div key={key as string}>
            <dt className="text-on-surface-variant dark:text-dark-on-surface-variant">{t(key as string)}</dt>
            <dd className="text-lg font-semibold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <label className="flex flex-col gap-1 max-w-md">
        <span>{t('admin.rounds.judgmentSet')}</span>
        <select className={input} value={round.judgment_set ?? ''}
          onChange={(e) => e.target.value && run(() => adminApi.changeRound(round.id, { judgment_set: e.target.value }))}>
          <option value="">—</option>
          {judgmentSets.map((name) => <option key={name} value={name}>{name}</option>)}
        </select>
      </label>
      <label className="flex flex-col gap-1">
        <span>{t('admin.rounds.guidelines')} (v{round.guidelines_version})</span>
        <textarea className={`${input} font-mono text-sm`} rows={10} value={guidelines} dir="auto"
          onChange={(e) => setGuidelines(e.target.value)} />
        <span className="text-sm text-on-surface-variant dark:text-dark-on-surface-variant">{t('admin.rounds.guidelinesHelp')}</span>
      </label>
      <button type="button" className={`${secondaryButton} self-start`} disabled={guidelines === round.guidelines_md}
        onClick={() => run(() => adminApi.changeRound(round.id, { guidelines_md: guidelines }))}>
        {t('admin.rounds.saveGuidelines')}
      </button>
    </Panel>
  );
};

export default RoundSettingsPanel;
