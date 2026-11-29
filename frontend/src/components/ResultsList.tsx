import { useMemo, useRef, useState } from 'react';
import HadithCard from './HadithCard';
import HadithModal from './HadithModal';
import ErrorBanner from './ErrorBanner';
import LoadingSpinner from './LoadingSpinner';
import Pagination from './Pagination';
import { useLanguage } from '../i18n/useLanguage';
import { sortByGradeAndRelevance, sortByRelevance } from '../utils/sort';
import type { SearchState } from '../hooks/useSearch';
import type { Lang, SearchResult } from '../types';

export type SortMode = 'grade-relevance' | 'relevance';
const PAGE_SIZE = 20;

interface ResultsListProps {
  search: SearchState & { clearError: () => void };
  query: string;
  lang: Lang;
  /** Dev pages default to the algorithm's own order; the public page to grade first. */
  defaultSort: SortMode;
}

/** Results with sorting, pagination, the detail dialog, and loading/empty/error states. */
const ResultsList = ({ search, query, lang, defaultSort }: ResultsListProps) => {
  const { t } = useLanguage();
  const resultsRef = useRef<HTMLDivElement>(null);
  const [sortMode, setSortMode] = useState<SortMode>(defaultSort);
  const [page, setPage] = useState({ results: search.results, number: 1 });
  const [selected, setSelected] = useState<{ result: SearchResult; rank: number } | null>(null);
  // A new result set starts on page 1 (derived, so no effect is needed).
  const currentPage = page.results === search.results ? page.number : 1;

  const sorted = useMemo(() => (sortMode === 'grade-relevance'
    ? sortByGradeAndRelevance(search.results) : sortByRelevance(search.results)), [search.results, sortMode]);
  const shown = sorted.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  const goToPage = (number: number) => {
    setPage({ results: search.results, number });
    resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  if (search.loading) {
    return (
      <div className="flex flex-col items-center justify-center py-16 gap-4" role="status">
        <LoadingSpinner />
        <p className="font-body-main text-body-main text-on-surface-variant dark:text-dark-on-surface-variant">{t('loading.subtitle')}</p>
      </div>
    );
  }

  return (
    <>
      <ErrorBanner message={search.error} onDismiss={search.clearError} />
      {sorted.length > 0 && (
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 border-b border-surface-variant dark:border-dark-surface-variant pb-4">
          <p className="font-ui-caption text-ui-caption text-on-surface-variant dark:text-dark-on-surface-variant uppercase tracking-wider">
            {t(sorted.length === 1 ? 'results.showingOne' : 'results.showing', { count: sorted.length })} &ldquo;<bdi>{query}</bdi>&rdquo;
            {search.responseTime !== null && <span className="ms-2 text-primary/60 dark:text-dark-primary/60">({search.responseTime}ms)</span>}
          </p>
          <label className="flex items-center gap-2">
            <span className="font-ui-label text-ui-label text-on-surface-variant dark:text-dark-on-surface-variant">{t('sort.label')}</span>
            <select
              value={sortMode}
              onChange={(e) => { setSortMode(e.target.value as SortMode); setPage({ results: search.results, number: 1 }); }}
              className="px-3 py-2 bg-surface dark:bg-dark-surface border border-outline dark:border-dark-outline rounded-lg text-on-surface dark:text-dark-on-surface font-ui-label text-ui-label cursor-pointer"
            >
              <option value="grade-relevance">{t('sort.gradeRelevance')}</option>
              <option value="relevance">{t('sort.relevance')}</option>
            </select>
          </label>
        </div>
      )}
      <div ref={resultsRef} className="flex flex-col gap-5">
        {shown.map((result, index) => {
          const rank = (currentPage - 1) * PAGE_SIZE + index + 1;
          return (
            <HadithCard key={result.hadith.hadith_id} result={result} rank={rank} lang={lang}
              onClick={() => setSelected({ result, rank })} />
          );
        })}
        {search.searched && sorted.length === 0 && !search.error && (
          <div className="flex flex-col items-center justify-center py-16 gap-4">
            <span aria-hidden="true" className="material-symbols-outlined text-[48px] text-outline-variant dark:text-dark-outline-variant">search_off</span>
            <p className="font-body-main text-body-main text-on-surface-variant dark:text-dark-on-surface-variant text-center">{t('results.noResults')}</p>
          </div>
        )}
      </div>
      {sorted.length > PAGE_SIZE && (
        <Pagination currentPage={currentPage} totalResults={sorted.length} pageSize={PAGE_SIZE} onPageChange={goToPage} />
      )}
      <HadithModal result={selected?.result ?? null} rank={selected?.rank} lang={lang} onClose={() => setSelected(null)} />
    </>
  );
};

export default ResultsList;
