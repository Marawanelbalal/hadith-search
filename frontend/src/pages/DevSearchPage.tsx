import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import SearchBar from '../components/SearchBar';
import GradeFilter from '../components/GradeFilter';
import BookFilter from '../components/BookFilter';
import ResultsList from '../components/ResultsList';
import { useSearch } from '../hooks/useSearch';
import { useLanguage } from '../i18n/useLanguage';
import { ALGORITHMS } from '../types';
import type { Lang } from '../types';

interface Criteria {
  query: string;
  lang: Lang;
  grade: string | null;
  book: string | null;
  algorithm: string;
}

const parseLang = (value: string | null): Lang => (value === 'ar' ? 'ar' : 'en');
const parseAlgorithm = (value: string | null): string =>
  ALGORITHMS.some((a) => a.value === value) ? value! : 'bm25-prf';

const DevSearchPage = () => {
  const { t } = useLanguage();
  const search = useSearch();
  const [searchParams, setSearchParams] = useSearchParams();
  const [criteria, setCriteria] = useState<Criteria>(() => ({
    query: searchParams.get('q') || '',
    lang: parseLang(searchParams.get('lang')),
    grade: searchParams.get('grade') || null,
    book: searchParams.get('book') || null,
    algorithm: parseAlgorithm(searchParams.get('algorithm')),
  }));

  // Every change (query, filter or algorithm) re-runs with the complete next criteria,
  // so the results on screen always belong to what the controls show.
  const runSearch = (next: Criteria) => {
    setCriteria(next);
    if (!next.query.trim()) return;
    const params = new URLSearchParams({ q: next.query, lang: next.lang, algorithm: next.algorithm });
    if (next.grade) params.set('grade', next.grade);
    if (next.book) params.set('book', next.book);
    setSearchParams(params, { replace: true });
    search.run(next.algorithm, { query: next.query, lang: next.lang, grade_filter: next.grade, book_filter: next.book });
  };

  useEffect(() => {
    if (criteria.query.trim()) runSearch(criteria);
    // Run once for a query that arrived in the URL.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <main className="flex-grow w-full max-w-[90rem] mx-auto px-4 sm:px-6 lg:px-8 py-8 flex flex-col gap-6 page-enter">
      <div className="flex flex-col gap-6">
        <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('nav.search')}</h1>
        <SearchBar onSearch={(query, lang) => runSearch({ ...criteria, query, lang })} initialQuery={criteria.query} />
      </div>

      <div className="flex flex-col sm:flex-row gap-4 flex-wrap items-start sm:items-end">
        <GradeFilter value={criteria.grade} onChange={(grade) => runSearch({ ...criteria, grade })} />
        <BookFilter value={criteria.book} onChange={(book) => runSearch({ ...criteria, book })} />
        <label className="flex flex-col gap-1">
          <span className="font-ui-label text-ui-label text-on-surface-variant dark:text-dark-on-surface-variant">{t('algorithm.label')}</span>
          <select
            value={criteria.algorithm}
            onChange={(e) => runSearch({ ...criteria, algorithm: e.target.value })}
            className="w-full sm:w-auto px-4 py-2.5 bg-surface dark:bg-dark-surface border border-outline dark:border-dark-outline rounded-lg text-on-surface dark:text-dark-on-surface font-ui-label text-ui-label focus:ring-2 focus:ring-primary dark:focus:ring-dark-primary cursor-pointer"
          >
            {ALGORITHMS.map((algo) => <option key={algo.value} value={algo.value}>{algo.label}</option>)}
          </select>
        </label>
      </div>

      <ResultsList search={search} query={criteria.query} lang={criteria.lang} defaultSort="relevance" />
    </main>
  );
};

export default DevSearchPage;
