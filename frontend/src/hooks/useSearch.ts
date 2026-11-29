import { useCallback, useEffect, useRef, useState } from 'react';
import { searchHadiths } from '../api/services';
import { isAbort } from '../api/client';
import { errorKey } from '../api/errors';
import type { SearchRequest, SearchResult } from '../types';

export interface SearchState {
  results: SearchResult[];
  responseTime: number | null;
  loading: boolean;
  /** Translation key of the last failure (see api/errors.ts), or null. */
  error: string | null;
  /** True once a search has finished (so "no results" is shown only after one). */
  searched: boolean;
}

/**
 * One page's search requests. A new search aborts the previous one, and only the latest
 * request may update the state, so a slow old response can never replace newer results.
 * Leaving the page aborts the request in flight.
 */
export const useSearch = () => {
  const [state, setState] = useState<SearchState>({ results: [], responseTime: null, loading: false, error: null, searched: false });
  const controller = useRef<AbortController | null>(null);
  const sequence = useRef(0);

  useEffect(() => () => controller.current?.abort(), []);

  const run = useCallback(async (algorithm: string, request: SearchRequest) => {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    const id = ++sequence.current;
    setState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const response = await searchHadiths(algorithm, request, current.signal);
      if (id !== sequence.current) return;
      setState({ results: response.results, responseTime: response.response_time_ms ?? null, loading: false,
        error: null, searched: true });
    } catch (err) {
      if (id !== sequence.current || isAbort(err)) return;
      setState({ results: [], responseTime: null, loading: false, error: errorKey(err), searched: true });
    }
  }, []);

  const cancel = useCallback(() => {
    controller.current?.abort();
    sequence.current += 1;
    setState((prev) => ({ ...prev, loading: false }));
  }, []);

  const clearError = useCallback(() => setState((prev) => ({ ...prev, error: null })), []);

  return { ...state, run, cancel, clearError };
};
