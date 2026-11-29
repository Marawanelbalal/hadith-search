import { createContext } from 'react';
import type { SearchResponse, BenchmarkResults, SearchRequest } from '../types';

export interface ApiState {
  loading: {
    search: boolean;
    benchmarks: boolean;
    hadith: boolean;
  };
  errors: {
    search: string | null;
    benchmarks: string | null;
    hadith: string | null;
  };
}

export interface ApiContextValue extends ApiState {
  search: (algorithm: string, request: SearchRequest, externalSignal?: AbortSignal) => Promise<SearchResponse>;
  getBenchmarks: () => Promise<BenchmarkResults>;
  getQrels: () => Promise<{ qrels: Record<string, { query: string; grades: Record<string, unknown> }> }>;
  getHadith: (id: number | 'random') => Promise<Record<string, unknown> | null>;
  cancelSearch: () => void;
  cancelBenchmarks: () => void;
  cancelHadith: () => void;
  clearError: (operation: keyof ApiState['errors']) => void;
}

export const ApiContext = createContext<ApiContextValue | null>(null);
