import { useState } from 'react';
import { useLanguage } from '../../i18n/useLanguage';
import { formatNumber, table, td, th } from './styles';

interface Row {
  query_id: string;
  a: number;
  b: number;
  difference: number;
}

interface Props {
  rows: Row[];
  nameA: string;
  nameB: string;
  metric: string;
}

const ROW = 22;
const LABEL = 64;
const WIDTH = 640;
const PLOT = WIDTH - LABEL - 16;

/**
 * Per-query difference A − B as a diverging bar chart: blue bars where A is better, red where B is.
 * Colours are the validated diverging pair (light and dark steps); identity is also carried by the
 * legend, the bar direction from the zero line and the hover/table values.
 */
const DeltaChart = ({ rows, nameA, nameB, metric }: Props) => {
  const { t } = useLanguage();
  const [hover, setHover] = useState<Row | null>(null);
  const [asTable, setAsTable] = useState(false);
  const sorted = [...rows].sort((x, y) => y.difference - x.difference);
  const extent = Math.max(0.05, ...sorted.map((r) => Math.abs(r.difference)));
  const half = PLOT / 2;
  const zero = LABEL + half;
  const height = sorted.length * ROW + 28;

  return (
    <figure className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-4 text-sm">
        <span className="flex items-center gap-2"><span className="inline-block w-3 h-3 rounded-sm bg-[#2a78d6] dark:bg-[#3987e5]" />{t('bench.aBetter', { name: nameA })}</span>
        <span className="flex items-center gap-2"><span className="inline-block w-3 h-3 rounded-sm bg-[#e34948] dark:bg-[#e66767]" />{t('bench.bBetter', { name: nameB })}</span>
        <button type="button" className="ms-auto text-primary dark:text-dark-primary hover:underline" onClick={() => setAsTable(!asTable)}>
          {asTable ? t('bench.showChart') : t('bench.showTable')}
        </button>
      </div>
      {asTable ? (
        <div className="overflow-x-auto">
          <table className={table}>
            <thead><tr><th className={th}>{t('admin.queries')}</th><th className={`${th} text-end`}>{nameA}</th>
              <th className={`${th} text-end`}>{nameB}</th><th className={`${th} text-end`}>{t('bench.difference')}</th></tr></thead>
            <tbody>{sorted.map((r) => (
              <tr key={r.query_id}><td className={td}>{r.query_id}</td><td className={`${td} text-end tabular-nums`}>{formatNumber(r.a)}</td>
                <td className={`${td} text-end tabular-nums`}>{formatNumber(r.b)}</td><td className={`${td} text-end tabular-nums`}>{formatNumber(r.difference)}</td></tr>
            ))}</tbody>
          </table>
        </div>
      ) : (
        <div className="relative overflow-x-auto" dir="ltr">
          <svg width={WIDTH} height={height} role="img" aria-label={t('bench.chartLabel', { metric, a: nameA, b: nameB })} className="max-w-full h-auto">
            <line x1={zero} x2={zero} y1={4} y2={height - 20} className="stroke-outline dark:stroke-dark-outline" strokeWidth={1} />
            {sorted.map((r, i) => {
              const y = i * ROW + 6;
              const w = (Math.abs(r.difference) / extent) * (half - 4);
              const positive = r.difference >= 0;
              return (
                <g key={r.query_id} onMouseEnter={() => setHover(r)} onMouseLeave={() => setHover(null)}>
                  <rect x={0} y={y - 3} width={WIDTH} height={ROW} fill="transparent" />
                  <text x={LABEL - 8} y={y + 11} textAnchor="end" className="fill-on-surface-variant dark:fill-dark-on-surface-variant text-[11px] font-mono">{r.query_id}</text>
                  {w > 0 && (
                    <rect x={positive ? zero + 1 : zero - 1 - w} y={y} width={w} height={ROW - 8} rx={4}
                      className={positive ? 'fill-[#2a78d6] dark:fill-[#3987e5]' : 'fill-[#e34948] dark:fill-[#e66767]'} />
                  )}
                </g>
              );
            })}
            <text x={LABEL} y={height - 4} className="fill-on-surface-variant dark:fill-dark-on-surface-variant text-[11px]">−{formatNumber(extent, 2)}</text>
            <text x={zero} y={height - 4} textAnchor="middle" className="fill-on-surface-variant dark:fill-dark-on-surface-variant text-[11px]">0</text>
            <text x={LABEL + PLOT} y={height - 4} textAnchor="end" className="fill-on-surface-variant dark:fill-dark-on-surface-variant text-[11px]">+{formatNumber(extent, 2)}</text>
          </svg>
          {hover && (
            <div role="tooltip" className="absolute top-2 end-2 p-2 rounded-lg text-sm shadow bg-surface-container-lowest dark:bg-dark-surface-container border border-outline-variant dark:border-dark-outline-variant">
              <div className="font-semibold">{hover.query_id}</div>
              <div>{nameA}: {formatNumber(hover.a)}</div>
              <div>{nameB}: {formatNumber(hover.b)}</div>
              <div>{t('bench.difference')}: {formatNumber(hover.difference)}</div>
            </div>
          )}
        </div>
      )}
      <figcaption className="text-sm text-on-surface-variant dark:text-dark-on-surface-variant">{t('bench.chartCaption', { metric })}</figcaption>
    </figure>
  );
};

export default DeltaChart;
