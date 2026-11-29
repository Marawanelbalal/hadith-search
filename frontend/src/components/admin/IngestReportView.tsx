import type { IngestReport } from '../../api/research';
import { useLanguage } from '../../i18n/useLanguage';
import { table, td, th } from './styles';

const COUNTS = ['inserted', 'updated', 'unchanged', 'deleted'] as const;

const IngestReportView = ({ report }: { report: IngestReport }) => {
  const { t } = useLanguage();
  const tone = report.status === 'invalid' ? 'bg-error-container dark:bg-dark-error-container' : 'bg-surface-container dark:bg-dark-surface-container';
  return (
    <div className="flex flex-col gap-4">
      <p role="status" className={`p-3 rounded-lg ${tone}`}>
        {t(`admin.ingest.status.${report.status}`)} {t('admin.ingest.rows')}: {report.rows.toLocaleString()}
      </p>
      {report.errors.length > 0 && (
        <div>
          <h3 className="font-semibold mb-2">{t('admin.ingest.errors')} ({report.errors.length})</h3>
          <ul className="flex flex-col gap-1 max-h-72 overflow-auto font-mono text-sm">
            {report.errors.map((e, i) => <li key={i}><strong>{e.at}</strong>: {e.message}</li>)}
          </ul>
        </div>
      )}
      {report.warnings.length > 0 && (
        <div>
          <h3 className="font-semibold mb-2">{t('admin.ingest.warnings')} ({report.warnings.length})</h3>
          <ul className="list-disc ps-6 flex flex-col gap-1 text-sm max-h-48 overflow-auto">
            {report.warnings.map((w, i) => <li key={i}>{w}</li>)}
          </ul>
        </div>
      )}
      {Object.keys(report.changes).length > 0 && (
        <div className="overflow-x-auto">
          <h3 className="font-semibold mb-2">{t('admin.ingest.changes')}</h3>
          <table className={table}>
            <thead><tr>
              <th className={th}>{t('admin.ingest.table')}</th>
              {COUNTS.map((c) => <th key={c} className={`${th} text-end`}>{t(`admin.ingest.${c}`)}</th>)}
            </tr></thead>
            <tbody>
              {Object.entries(report.changes).map(([name, counts]) => (
                <tr key={name}>
                  <td className={`${td} font-mono`}>{name}</td>
                  {COUNTS.map((c) => <td key={c} className={`${td} text-end tabular-nums`}>{(counts[c] ?? 0).toLocaleString()}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default IngestReportView;
