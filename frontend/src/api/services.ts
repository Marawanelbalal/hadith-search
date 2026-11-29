import { request } from './client';
import { validateSearchResponse } from './validators';
import type { SearchResponse, SearchRequest } from '../types';

export { ApiError } from './client';

export const searchHadiths = async (algorithm: string, body: SearchRequest, signal?: AbortSignal): Promise<SearchResponse> =>
  validateSearchResponse(await request<unknown>(`/search/${algorithm}`, { method: 'POST', body, signal, auth: false }));

export const getHadithById = (id: number | 'random', signal?: AbortSignal) =>
  request<Record<string, unknown>>(`/hadith/${id}`, { signal });
