import { useState, useRef, useMemo } from 'react';
import SearchBar from '../components/SearchBar';
import GradeFilter from '../components/GradeFilter';
import BookFilter from '../components/BookFilter';
import HadithCard from '../components/HadithCard';
import HadithModal from '../components/HadithModal';
import ErrorBanner from '../components/ErrorBanner';
import LoadingSpinner from '../components/LoadingSpinner';
import { searchHadiths } from '../api/services';
import { useLanguage } from '../i18n/useLanguage';
import { sortByGradeAndRelevance, sortByRelevance } from '../utils/sort';
import { ALGORITHMS } from '../types';
import type { Lang, SearchResult, SearchRequest } from '../types';

const DevComparePage = () => {
  const { t } = useLanguage();
  const [error, setError] = useState<string | null>(null);
  const resultsRef = useRef<HTMLDivElement>(null);

  const [query, setQuery] = useState('');
  const [lang, setLang] = useState<Lang>('en');
  const [algorithmA, setAlgorithmA] = useState('bm25-prf');
  const [algorithmB, setAlgorithmB] = useState('bm25');
  const [selectedGrade, setSelectedGrade] = useState<string | null>(null);
  const [selectedBook, setSelectedBook] = useState<string | null>(null);
  const [resultsA, setResultsA] = useState<SearchResult[]>([]);
  const [resultsB, setResultsB] = useState<SearchResult[]>([]);
  const [responseTimeA, setResponseTimeA] = useState<number | null>(null);
  const [responseTimeB, setResponseTimeB] = useState<number | null>(null);
  const [isLoadingA, setIsLoadingA] = useState(false);
  const [isLoadingB, setIsLoadingB] = useState(false);
  const [hasCompared, setHasCompared] = useState(false);
  const [selectedResult, setSelectedResult] = useState<{ result: SearchResult; rank: number } | null>(null);
  const [sortMode, setSortMode] = useState<'grade-relevance' | 'relevance'>('grade-relevance');

  const controllerRef = useRef<AbortController | null>(null);
  const runRef = useRef(0);

  // `undefined` means "use the current filter"; `null` is a real choice ("all").
  const buildRequest = (searchQuery: string, searchLang: Lang, overrideGrade?: string | null, overrideBook?: string | null): SearchRequest => ({
    query: searchQuery,
    lang: searchLang,
    grade_filter: overrideGrade === undefined ? selectedGrade : overrideGrade,
    book_filter: overrideBook === undefined ? selectedBook : overrideBook,
  });

  const runColumn = (
    run: number, algorithm: string, req: SearchRequest, signal: AbortSignal,
    setResults: (r: SearchResult[]) => void, setTime: (ms: number | null) => void, setLoading: (b: boolean) => void,
  ) => {
    searchHadiths(algorithm, req, signal).then((res) => {
      if (runRef.current !== run) return; // a newer comparison has started
      setResults(res.results);
      setTime(res.response_time_ms ?? null);
      setLoading(false);
    }).catch((err: unknown) => {
      if (runRef.current !== run) return;
      setLoading(false);
      if (!(err instanceof DOMException && err.name === 'AbortError')) {
        setError(err instanceof Error ? err.message : 'Search failed');
      }
    });
  };

  // Every input is passed explicitly, so a run never reads state from a previous render.
  const runComparison = (
    searchQuery: string, searchLang: Lang, overrideGrade?: string | null, overrideBook?: string | null,
    algoA: string = algorithmA, algoB: string = algorithmB,
  ) => {
    if (!searchQuery.trim()) return;
    if (algoA === algoB) return;

    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const run = ++runRef.current;

    setError(null);
    setResultsA([]);
    setResultsB([]);
    setResponseTimeA(null);
    setResponseTimeB(null);
    setHasCompared(true);
    setIsLoadingA(true);
    setIsLoadingB(true);

    const req = buildRequest(searchQuery, searchLang, overrideGrade, overrideBook);
    runColumn(run, algoA, req, controller.signal, setResultsA, setResponseTimeA, setIsLoadingA);
    runColumn(run, algoB, req, controller.signal, setResultsB, setResponseTimeB, setIsLoadingB);
  };

  const handleSearch = (newQuery: string, newLang: Lang) => {
    setQuery(newQuery);
    setLang(newLang);
    runComparison(newQuery, newLang);
  };

  const cancelSearch = () => {
    controllerRef.current?.abort();
    runRef.current++;
    setIsLoadingA(false);
    setIsLoadingB(false);
  };

  const handleAlgorithmChange = (column: 'A' | 'B', value: string) => {
    if (column === 'A') setAlgorithmA(value);
    else setAlgorithmB(value);
    // Results on screen must belong to the algorithms shown, so a change re-runs the comparison.
    if (hasCompared) {
      const nextA = column === 'A' ? value : algorithmA;
      const nextB = column === 'B' ? value : algorithmB;
      if (nextA !== nextB && query.trim()) {
        runComparison(query, lang, undefined, undefined, nextA, nextB);
      }
    }
  };

  const handleFilterChange = (grade: string | null, book: string | null) => {
    setSelectedGrade(grade);
    setSelectedBook(book);
    if (hasCompared && query.trim()) {
      runComparison(query, lang, grade, book);
    }
  };

  const handleSortChange = (mode: 'grade-relevance' | 'relevance') => {
    setSortMode(mode);
  };

  const sortedResultsA = useMemo(() => {
    return sortMode === 'grade-relevance' ? sortByGradeAndRelevance(resultsA) : sortByRelevance(resultsA);
  }, [resultsA, sortMode]);

  const sortedResultsB = useMemo(() => {
    return sortMode === 'grade-relevance' ? sortByGradeAndRelevance(resultsB) : sortByRelevance(resultsB);
  }, [resultsB, sortMode]);

  const algoALabel = ALGORITHMS.find((a) => a.value === algorithmA)?.label || algorithmA;
  const algoBLabel = ALGORITHMS.find((a) => a.value === algorithmB)?.label || algorithmB;
  const isLoading = isLoadingA || isLoadingB;

  return (
    <main className="flex-grow w-full max-w-[90rem] mx-auto px-4 sm:px-6 lg:px-8 py-10 lg:py-12 flex flex-col gap-8 page-enter">
      <div className="flex flex-col gap-4">
        <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">
          {t('nav.algorithmComparison')}
        </h1>
      </div>

      <div className="flex flex-col gap-6 p-5 sm:p-6 bg-surface-container-lowest dark:bg-dark-surface-container-lowest border border-outline-variant dark:border-dark-outline-variant rounded-xl">
        <div className="w-full max-w-2xl flex items-center gap-3">
          <SearchBar onSearch={handleSearch} />
          {isLoading && (
            <button
              onClick={cancelSearch}
              className="shrink-0 h-16 px-4 bg-error dark:bg-dark-error text-on-error dark:text-dark-on-error rounded-full font-ui-label text-ui-label hover:bg-error/90 dark:hover:bg-dark-error/90 transition-all duration-200 flex items-center gap-2 active:scale-95"
            >
              <span className="material-symbols-outlined text-[18px]">close</span>
            </button>
          )}
        </div>

        <div className="flex flex-col sm:flex-row gap-4 flex-wrap items-start sm:items-end">
          <GradeFilter value={selectedGrade} onChange={(g) => handleFilterChange(g, selectedBook)} />
          <BookFilter value={selectedBook} onChange={(b) => handleFilterChange(selectedGrade, b)} />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="flex flex-col gap-2">
            <label className="font-ui-label text-ui-label text-primary dark:text-dark-primary font-semibold">{t('dev.algorithmA')}</label>
            <select
              value={algorithmA}
              onChange={(e) => handleAlgorithmChange('A', e.target.value)}
              className="h-12 px-4 rounded-lg border border-outline dark:border-dark-outline bg-surface dark:bg-dark-surface text-on-surface dark:text-dark-on-surface font-ui-label text-ui-label focus:ring-2 focus:ring-primary dark:focus:ring-dark-primary cursor-pointer"
            >
              {ALGORITHMS.map((algo) => (
                <option key={algo.value} value={algo.value} disabled={algo.value === algorithmB}>{algo.label}</option>
              ))}
            </select>
          </div>
          <div className="flex flex-col gap-2">
            <label className="font-ui-label text-ui-label text-secondary dark:text-dark-secondary font-semibold">{t('dev.algorithmB')}</label>
            <select
              value={algorithmB}
              onChange={(e) => handleAlgorithmChange('B', e.target.value)}
              className="h-12 px-4 rounded-lg border border-outline dark:border-dark-outline bg-surface dark:bg-dark-surface text-on-surface dark:text-dark-on-surface font-ui-label text-ui-label focus:ring-2 focus:ring-secondary dark:focus:ring-dark-secondary cursor-pointer"
            >
              {ALGORITHMS.map((algo) => (
                <option key={algo.value} value={algo.value} disabled={algo.value === algorithmA}>{algo.label}</option>
              ))}
            </select>
          </div>
        </div>

        {error && (
          <ErrorBanner message={error} onDismiss={() => setError(null)} />
        )}

        {algorithmA === algorithmB && (
          <div className="bg-warning-container dark:bg-dark-warning-container text-on-warning-container dark:text-dark-on-warning-container rounded-lg p-4 text-center font-ui-label text-ui-label">
            {t('compare.selectTwo')}
          </div>
        )}
      </div>

      {hasCompared && (
        <div className="flex flex-col gap-4">
          <div className="flex items-center gap-4">
            <span className="font-ui-label text-ui-label text-on-surface-variant dark:text-dark-on-surface-variant">{t('sort.label')}</span>
            <select
              value={sortMode}
              onChange={(e) => handleSortChange(e.target.value as 'grade-relevance' | 'relevance')}
              className="px-3 py-2 bg-surface dark:bg-dark-surface border border-outline dark:border-dark-outline rounded-lg text-on-surface dark:text-dark-on-surface font-ui-label text-ui-label cursor-pointer"
            >
              <option value="grade-relevance">{t('sort.gradeRelevance')}</option>
              <option value="relevance">{t('sort.relevance')}</option>
            </select>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4" ref={resultsRef}>
            <div className="flex flex-col">
              <div className="bg-surface-container-low dark:bg-dark-surface-container-low border border-outline-variant dark:border-dark-outline-variant rounded-t-xl p-4 flex justify-between items-center">
                <h3 className="font-h1-hadith text-lg text-primary dark:text-dark-primary">{algoALabel}</h3>
                <span className="font-ui-caption text-ui-caption text-on-surface-variant dark:text-dark-on-surface-variant">
                  {sortedResultsA.length} results
                  {responseTimeA !== null && <span className="ml-2 text-primary/60 dark:text-dark-primary/60">({responseTimeA}ms)</span>}
                </span>
              </div>
              <div className="p-4 flex flex-col gap-4 border border-t-0 border-outline-variant dark:border-dark-outline-variant rounded-b-xl bg-surface dark:bg-dark-surface">
                {isLoadingA ? (
                  <div className="flex items-center justify-center py-12"><LoadingSpinner /></div>
                ) : sortedResultsA.length === 0 && !isLoadingA ? (
                  <p className="font-body-main text-body-main text-on-surface-variant dark:text-dark-on-surface-variant text-center py-8">{t('compare.noResults')}</p>
                ) : (
                  sortedResultsA.map((result, index) => (
                    <HadithCard key={result.hadith.hadith_id} result={result} rank={index + 1} lang={lang} onClick={() => setSelectedResult({ result, rank: index + 1 })} />
                  ))
                )}
              </div>
            </div>

            <div className="flex flex-col">
              <div className="bg-surface-container-low dark:bg-dark-surface-container-low border border-outline-variant dark:border-dark-outline-variant rounded-t-xl p-4 flex justify-between items-center">
                <h3 className="font-h1-hadith text-lg text-secondary dark:text-dark-secondary">{algoBLabel}</h3>
                <span className="font-ui-caption text-ui-caption text-on-surface-variant dark:text-dark-on-surface-variant">
                  {sortedResultsB.length} results
                  {responseTimeB !== null && <span className="ml-2 text-secondary/60 dark:text-dark-secondary/60">({responseTimeB}ms)</span>}
                </span>
              </div>
              <div className="p-4 flex flex-col gap-4 border border-t-0 border-outline-variant dark:border-dark-outline-variant rounded-b-xl bg-surface dark:bg-dark-surface">
                {isLoadingB ? (
                  <div className="flex items-center justify-center py-12"><LoadingSpinner /></div>
                ) : sortedResultsB.length === 0 && !isLoadingB ? (
                  <p className="font-body-main text-body-main text-on-surface-variant dark:text-dark-on-surface-variant text-center py-8">{t('compare.noResults')}</p>
                ) : (
                  sortedResultsB.map((result, index) => (
                    <HadithCard key={result.hadith.hadith_id} result={result} rank={index + 1} lang={lang} onClick={() => setSelectedResult({ result, rank: index + 1 })} />
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <HadithModal result={selectedResult?.result ?? null} rank={selectedResult?.rank} lang={lang} onClose={() => setSelectedResult(null)} />
    </main>
  );
};

export default DevComparePage;
