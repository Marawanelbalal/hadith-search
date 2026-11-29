import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { adminApi, type Batch, type IngestReport } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../../components/ErrorBanner';
import Panel from '../../components/Panel';
import IngestReportView from '../../components/admin/IngestReportView';
import { input, primaryButton, secondaryButton, table, td, th } from '../../components/admin/styles';

const KINDS = ['queries', 'rubrics', 'pool', 'judgments', 'runs', 'validation_sample', 'assignments'];

interface Files {
  file: File | null;
  overlap: File | null;
  pilot: File | null;
  manifest: File | null;
}

const NO_FILES: Files = { file: null, overlap: null, pilot: null, manifest: null };

const AdminIngestPage = () => {
  const { t } = useLanguage();
  const [kind, setKind] = useState('queries');
  const [name, setName] = useState('');
  const [mode, setMode] = useState('merge');
  const [files, setFiles] = useState<Files>(NO_FILES);
  const [options, setOptions] = useState({ pool: '', judgment_set: '', round_kind: 'main', round: '' });
  const [report, setReport] = useState<IngestReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [batches, setBatches] = useState<Batch[]>([]);

  const loadHistory = useCallback(() => {
    adminApi.batches().then((d) => setBatches(d.batches)).catch(() => undefined);
  }, []);
  useEffect(loadHistory, [loadHistory]);

  // Any change to the inputs invalidates the previous dry-run report.
  const reset = () => setReport(null);

  const submit = async (dryRun: boolean) => {
    if (!files.file) return;
    const form = new FormData();
    form.set('kind', kind);
    form.set('name', name);
    form.set('mode', mode);
    form.set('dry_run', String(dryRun));
    form.set('file', files.file);
    if (kind === 'validation_sample') {
      if (files.overlap) form.set('overlap', files.overlap);
      if (files.pilot) form.set('pilot', files.pilot);
      if (options.pool) form.set('pool', options.pool);
      if (options.judgment_set) form.set('judgment_set', options.judgment_set);
      form.set('round_kind', options.round_kind);
    }
    if (kind === 'pool' && files.manifest) form.set('manifest', files.manifest);
    if (kind === 'assignments' && options.round) form.set('round', options.round);
    setBusy(true);
    setError(null);
    try {
      setReport(await adminApi.ingest(form));
      if (!dryRun) loadHistory();
    } catch (err) {
      setError(describeError(err, t));
    } finally {
      setBusy(false);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(true);
  };

  const fileInput = (key: keyof Files, labelKey: string, required = false) => (
    <label className="flex flex-col gap-1">
      <span>{t(labelKey)}</span>
      <input type="file" accept=".json,.jsonl,application/json" required={required} className={input}
        onChange={(e) => { setFiles({ ...files, [key]: e.target.files?.[0] ?? null }); reset(); }} />
    </label>
  );

  return (
    <div className="flex flex-col gap-6">
      <Panel title={t('admin.ingest')}>
        <p className="text-on-surface-variant dark:text-dark-on-surface-variant">{t('admin.ingest.help')}</p>
        <form onSubmit={onSubmit} className="grid sm:grid-cols-2 gap-4">
          <label className="flex flex-col gap-1">
            <span>{t('admin.ingest.kind')}</span>
            <select className={input} value={kind} onChange={(e) => { setKind(e.target.value); reset(); }}>
              {KINDS.map((k) => <option key={k} value={k}>{k}</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1">
            <span>{t('admin.ingest.name')}</span>
            <input className={input} value={name} required maxLength={120} placeholder={t('admin.ingest.nameHelp')}
              onChange={(e) => { setName(e.target.value); reset(); }} />
          </label>
          <label className="flex flex-col gap-1">
            <span>{t('admin.ingest.mode')}</span>
            <select className={input} value={mode} onChange={(e) => { setMode(e.target.value); reset(); }}>
              <option value="merge">{t('admin.ingest.mode.merge')}</option>
              <option value="replace">{t('admin.ingest.mode.replace')}</option>
            </select>
          </label>
          {fileInput('file', 'admin.ingest.file', true)}
          {kind === 'pool' && fileInput('manifest', 'admin.ingest.manifest')}
          {kind === 'validation_sample' && (
            <>
              {fileInput('overlap', 'admin.ingest.overlap')}
              {fileInput('pilot', 'admin.ingest.pilot')}
              <label className="flex flex-col gap-1">
                <span>{t('admin.ingest.pool')}</span>
                <input className={input} value={options.pool} onChange={(e) => { setOptions({ ...options, pool: e.target.value }); reset(); }} />
              </label>
              <label className="flex flex-col gap-1">
                <span>{t('admin.ingest.judgmentSet')}</span>
                <input className={input} value={options.judgment_set} onChange={(e) => { setOptions({ ...options, judgment_set: e.target.value }); reset(); }} />
              </label>
              <label className="flex flex-col gap-1">
                <span>{t('admin.ingest.roundKind')}</span>
                <select className={input} value={options.round_kind} onChange={(e) => { setOptions({ ...options, round_kind: e.target.value }); reset(); }}>
                  <option value="main">main</option>
                  <option value="pilot">pilot</option>
                </select>
              </label>
            </>
          )}
          {kind === 'assignments' && (
            <label className="flex flex-col gap-1">
              <span>{t('admin.ingest.round')}</span>
              <input className={input} value={options.round} onChange={(e) => { setOptions({ ...options, round: e.target.value }); reset(); }} />
            </label>
          )}
          <div className="sm:col-span-2 flex flex-wrap gap-3">
            <button type="submit" className={secondaryButton} disabled={busy || !files.file || !name}>{t('admin.ingest.validate')}</button>
            <button type="button" className={primaryButton} disabled={busy || report?.status !== 'dry_run'} onClick={() => submit(false)}>
              {t('admin.ingest.apply')}
            </button>
          </div>
        </form>
        <ErrorBanner message={error} onDismiss={() => setError(null)} />
        {report && <IngestReportView report={report} />}
      </Panel>
      <Panel title={t('admin.ingest.history')}>
        <div className="overflow-x-auto">
          <table className={table}>
            <thead><tr>
              <th className={th}>#</th><th className={th}>{t('admin.ingest.kind')}</th><th className={th}>{t('admin.ingest.name')}</th>
              <th className={th}>{t('admin.ingest.file')}</th><th className={th}>{t('admin.ingest.rows')}</th>
              <th className={th}>{t('admin.ingest.when')}</th><th className={th}>{t('admin.ingest.by')}</th>
            </tr></thead>
            <tbody>
              {batches.map((b) => (
                <tr key={b.id}>
                  <td className={td}>{b.id}</td><td className={td}>{b.kind}</td><td className={td}>{b.name}</td>
                  <td className={`${td} font-mono`}>{b.filename}</td>
                  <td className={`${td} tabular-nums`}>{b.row_count.toLocaleString()}</td>
                  <td className={td}>{new Date(b.uploaded_at).toLocaleString()}</td><td className={td}>{b.uploaded_by ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
};

export default AdminIngestPage;
