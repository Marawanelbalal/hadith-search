import { useEffect, useState } from 'react';
import { adminApi, type AssignResult, type RoundDetail, type User } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../ErrorBanner';
import Panel from '../Panel';
import { input, primaryButton, secondaryButton, table, td, th } from './styles';

interface Props {
  round: RoundDetail;
  onChanged: () => void;
}

const AssignPanel = ({ round, onChanged }: Props) => {
  const { t } = useLanguage();
  const [users, setUsers] = useState<User[]>([]);
  const [chosen, setChosen] = useState<string[]>([]);
  const [overlapK, setOverlapK] = useState(2);
  const [seed, setSeed] = useState(0);
  const [subset, setSubset] = useState('all');
  const [preview, setPreview] = useState<AssignResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi.users().then((d) => setUsers(d.users.filter((u) => u.is_active && u.role === 'annotator'))).catch(() => undefined);
  }, []);

  const request = (dryRun: boolean) => {
    setError(null);
    adminApi.assign(round.id, { annotators: chosen, overlap_k: overlapK, seed, subset, dry_run: dryRun })
      .then((result) => {
        setPreview(dryRun ? result : null);
        if (!dryRun) onChanged();
      })
      .catch((err) => setError(describeError(err, t)));
  };

  if (round.assignments > 0) {
    return (
      <Panel title={t('admin.rounds.assign')}>
        <p>{round.assignments} / {round.annotators} {t('admin.rounds.annotators')}</p>
        {round.labelled === 0 && (
          <button type="button" className={`${secondaryButton} self-start`}
            onClick={() => adminApi.clearAssignments(round.id).then(onChanged).catch((err) => setError(describeError(err, t)))}>
            {t('admin.rounds.clearAssignments')}
          </button>
        )}
        <ErrorBanner message={error} />
      </Panel>
    );
  }

  const strata = preview ? [...new Set(Object.values(preview.per_annotator).flatMap((a) => Object.keys(a.by_stratum)))].sort() : [];

  return (
    <Panel title={t('admin.rounds.assign')}>
      <p className="text-sm text-on-surface-variant dark:text-dark-on-surface-variant">{t('admin.rounds.assignHelp')}</p>
      <fieldset className="flex flex-wrap gap-3">
        <legend className="sr-only">{t('admin.rounds.annotators')}</legend>
        {users.map((u) => {
          const key = u.pseudonym ?? u.username;
          return (
            <label key={u.id} className="flex items-center gap-2">
              <input type="checkbox" checked={chosen.includes(key)}
                onChange={(e) => { setPreview(null); setChosen(e.target.checked ? [...chosen, key] : chosen.filter((c) => c !== key)); }} />
              <span>{u.pseudonym} · {u.username}</span>
            </label>
          );
        })}
      </fieldset>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1">
          <span>{t('admin.rounds.overlapK')}</span>
          <input className={`${input} w-24`} type="number" min={2} max={20} value={overlapK}
            onChange={(e) => { setPreview(null); setOverlapK(Number(e.target.value)); }} />
        </label>
        <label className="flex flex-col gap-1">
          <span>{t('admin.rounds.seed')}</span>
          <input className={`${input} w-28`} type="number" value={seed} onChange={(e) => { setPreview(null); setSeed(Number(e.target.value)); }} />
        </label>
        <label className="flex flex-col gap-1">
          <span>{t('admin.rounds.subset')}</span>
          <select className={input} value={subset} onChange={(e) => { setPreview(null); setSubset(e.target.value); }}>
            {['all', 'pilot', 'main'].map((s) => <option key={s} value={s}>{t(`admin.rounds.subset.${s}`)}</option>)}
          </select>
        </label>
        <button type="button" className={secondaryButton} disabled={!chosen.length} onClick={() => request(true)}>{t('admin.rounds.preview')}</button>
        <button type="button" className={primaryButton} disabled={!preview} onClick={() => request(false)}>{t('admin.rounds.assignApply')}</button>
      </div>
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {preview && (
        <div className="overflow-x-auto">
          <p className="mb-2">{preview.items} {t('admin.rounds.items')} → {preview.assignments}</p>
          <table className={table}>
            <thead><tr>
              <th className={th}>{t('admin.rounds.annotators')}</th><th className={`${th} text-end`}>{t('admin.rounds.items')}</th>
              {strata.map((s) => <th key={s} className={`${th} text-end font-mono text-xs`}>{s}</th>)}
            </tr></thead>
            <tbody>
              {Object.entries(preview.per_annotator).map(([name, row]) => (
                <tr key={name}>
                  <td className={td}>{name}</td>
                  <td className={`${td} text-end tabular-nums`}>{row.items}</td>
                  {strata.map((s) => <td key={s} className={`${td} text-end tabular-nums`}>{row.by_stratum[s] ?? 0}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
};

export default AssignPanel;
