import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import SearchBar from '../components/SearchBar';
import GradeFilter from '../components/GradeFilter';
import BookFilter from '../components/BookFilter';
import ResultsList from '../components/ResultsList';
import { useSearch } from '../hooks/useSearch';
import { useLanguage } from '../i18n/useLanguage';
import type { Lang } from '../types';

const DEFAULT_ALGORITHM = 'bm25-prf';
const ADVANCED_ALGORITHM = 'final-pipeline';

interface Criteria {
  query: string;
  lang: Lang;
  grade: string | null;
  book: string | null;
  advanced: boolean;
}

const parseLang = (value: string | null): Lang => (value === 'ar' ? 'ar' : 'en');

const UserSearchPage = () => {
  const { t } = useLanguage();
  const search = useSearch();
  const [searchParams, setSearchParams] = useSearchParams();
  const [criteria, setCriteria] = useState<Criteria>(() => ({
    query: searchParams.get('q') || '',
    lang: parseLang(searchParams.get('lang')),
    grade: searchParams.get('grade') || null,
    book: searchParams.get('book') || null,
    advanced: searchParams.get('advanced') === 'true',
  }));

  // Every search takes the complete next criteria, so nothing is read from a previous render.
  const runSearch = (next: Criteria) => {
    setCriteria(next);
    if (!next.query.trim()) return;
    const params = new URLSearchParams({ q: next.query, lang: next.lang });
    if (next.grade) params.set('grade', next.grade);
    if (next.book) params.set('book', next.book);
    if (next.advanced) params.set('advanced', 'true');
    setSearchParams(params, { replace: true });
    search.run(next.advanced ? ADVANCED_ALGORITHM : DEFAULT_ALGORITHM,
      { query: next.query, lang: next.lang, grade_filter: next.grade, book_filter: next.book });
  };

  useEffect(() => {
    if (criteria.query.trim()) runSearch(criteria);
    // Run once for a query that arrived in the URL.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <main className="flex-grow w-full max-w-[90rem] mx-auto px-4 sm:px-6 lg:px-8 py-8 flex flex-col gap-6 page-enter">
      <div className="flex flex-col gap-2">
        <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('user.searchTitle')}</h1>
        <p className="font-body-main text-body-main text-on-surface-variant dark:text-dark-on-surface-variant">{t('user.searchSubtitle')}</p>
      </div>

      <div className="w-full max-w-4xl">
        <SearchBar onSearch={(query, lang) => runSearch({ ...criteria, query, lang })} initialQuery={criteria.query} />
      </div>

      <div className="flex flex-col sm:flex-row gap-4 flex-wrap items-start sm:items-end">
        <GradeFilter value={criteria.grade} onChange={(grade) => runSearch({ ...criteria, grade })} />
        <BookFilter value={criteria.book} onChange={(book) => runSearch({ ...criteria, book })} />
        <button
          type="button"
          aria-pressed={criteria.advanced}
          onClick={() => runSearch({ ...criteria, advanced: !criteria.advanced })}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-lg font-ui-label text-ui-label transition-all border ${
            criteria.advanced
              ? 'bg-primary dark:bg-dark-primary text-on-primary dark:text-dark-on-primary border-primary dark:border-dark-primary'
              : 'bg-surface dark:bg-dark-surface text-on-surface-variant dark:text-dark-on-surface-variant border-outline dark:border-dark-outline hover:border-primary dark:hover:border-dark-primary'
          }`}
          title={t('user.advancedSearchDesc')}
        >
          <span aria-hidden="true" className="material-symbols-outlined text-[18px]">{criteria.advanced ? 'auto_awesome' : 'psychology'}</span>
          {t('user.advancedSearch')}
        </button>
      </div>

      <ResultsList search={search} query={criteria.query} lang={criteria.lang} defaultSort="grade-relevance" />
    </main>
  );
};

export default UserSearchPage;
